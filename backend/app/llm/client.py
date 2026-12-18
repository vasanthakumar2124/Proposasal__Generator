import json
import logging
import random
import re
import time
from dataclasses import dataclass, field
from typing import Optional

from app.config.settings import settings
from app.llm.cache import llm_cache
from app.llm.models import TASK_MODEL_MAP, MODEL_REGISTRY, RFP_PROVIDER_CHAIN, TaskComplexity, ModelConfig
from app.llm.tokenizer import estimate_tokens, truncate_to_max_tokens
from app.infrastructure.usage.meter import record_llm_call_sync

logger = logging.getLogger("proposalcraft.llm")


@dataclass
class LLMResponse:
    content: str
    model_used: str
    provider: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost: float = 0.0
    latency_ms: int = 0


class LLMClient:
    def __init__(self):
        self.cache = llm_cache

    def generate(
        self,
        prompt: str,
        complexity: TaskComplexity = "medium",
        max_tokens: int = 2048,
        temperature: float = 0.3,
        use_cache: bool = True,
        model_override: Optional[str] = None,
        preferred_providers: Optional[list[tuple[str, str]]] = None,
        json_mode: bool = False,
    ) -> LLMResponse:
        if model_override:
            chain = [(model_override, "default")]
        elif preferred_providers:
            chain = preferred_providers
        else:
            chain = TASK_MODEL_MAP.get(complexity, TASK_MODEL_MAP["medium"])

        if use_cache:
            for provider_key, model_tier in chain:
                model_key = f"{provider_key}:{model_tier}"
                cached = self.cache.get(prompt, model_key)
                if cached:
                    return LLMResponse(content=cached, model_used=model_key, provider=provider_key)

        errors = []
        for provider_key, model_tier in chain:
            model_config = MODEL_REGISTRY.get(provider_key, {}).get(model_tier)
            if not model_config:
                continue
            try:
                return self._call_provider(model_config, prompt, max_tokens, temperature, complexity, json_mode=json_mode)
            except Exception as e:
                errors.append(f"{provider_key}/{model_tier}: {e}")
                logger.warning("Provider %s failed: %s", provider_key, e)
                continue

        raise RuntimeError(f"All LLM providers failed: {'; '.join(errors)}")

    def generate_json(
        self,
        prompt: str,
        complexity: TaskComplexity = "medium",
        max_tokens: int = 2048,
        preferred_providers: Optional[list[tuple[str, str]]] = None,
    ) -> dict:
        response = self.generate(
            prompt, complexity=complexity, max_tokens=max_tokens,
            preferred_providers=preferred_providers, json_mode=True,
        )
        return self._parse_json(response.content)

    def _call_provider(
        self, config: ModelConfig, prompt: str, max_tokens: int, temperature: float, complexity: str,
        json_mode: bool = False,
    ) -> LLMResponse:
        start = time.time()

        # Provider-specific context windows and prompt limits:
        # Gemini 2.5 Flash: 1M tokens — no practical truncation needed
        # Cerebras gpt-oss-120b: large context — no truncation needed
        # Groq / NVIDIA: ~8K TPM rate limit, ~12K per-request limit.
        # The context packager (writer agent) already truncates to a safe
        # budget.  This limit is a final safety backstop only — it should
        # NOT be tighter than the writer's data budget + prefix, or it will
        # double-truncate and starve the model of context.
        if config.provider == "gemini":
            prompt_limit = max(500, 1_000_000 - max_tokens)
        elif config.provider in ("cerebras", "nvidia"):
            prompt_limit = max(500, 128_000 - max_tokens)
        else:
            # Conservative backstop for Groq's ~8K TPM limit.
            prompt_limit = max(500, int(8000 * 0.6))
        truncated = truncate_to_max_tokens(prompt, prompt_limit)
        char_limit = prompt_limit * 5
        if len(truncated) > char_limit:
            truncated = truncated[:char_limit]
        actual_max = min(max_tokens, 8192)

        if config.provider == "gemini":
            content, in_tokens, out_tokens = self._call_gemini(config.model, truncated, actual_max, temperature, json_mode=json_mode)
        elif config.provider == "cerebras":
            content, in_tokens, out_tokens = self._call_cerebras(config.model, truncated, actual_max, temperature)
        elif config.provider == "groq":
            content, in_tokens, out_tokens = self._call_groq(config.model, truncated, actual_max, temperature)
        elif config.provider == "nvidia":
            content, in_tokens, out_tokens = self._call_nvidia(config.model, truncated, actual_max, temperature)
        else:
            raise ValueError(f"Unknown provider: {config.provider}")

        latency_ms = int((time.time() - start) * 1000)
        # Use provider-reported token counts when available; fall back to estimate
        input_tokens = in_tokens if in_tokens else estimate_tokens(prompt)
        output_tokens = out_tokens if out_tokens else estimate_tokens(content)
        cost = (input_tokens * config.cost_per_input_token) + (output_tokens * config.cost_per_output_token)

        model_key = f"{config.provider}:{config.model}"
        self.cache.set(prompt, model_key, content)

        record_llm_call_sync(config.provider, config.model, input_tokens, output_tokens, cost)

        logger.info(
            "LLM call: provider=%s model=%s input_tokens=%d output_tokens=%d cost=%.6f latency=%dms",
            config.provider, config.model, input_tokens, output_tokens, cost, latency_ms,
        )

        return LLMResponse(
            content=content,
            model_used=config.model,
            provider=config.provider,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost=cost,
            latency_ms=latency_ms,
        )

    def _call_groq(self, model: str, prompt: str, max_tokens: int, temperature: float) -> tuple[str, int, int]:
        from groq import Groq
        try:
            client = Groq(api_key=settings.GROQ_API_KEY, timeout=35.0, max_retries=0)
        except TypeError:
            client = Groq(api_key=settings.GROQ_API_KEY)
        extra_body = None
        if "gpt-oss" in model:
            # Cap reasoning tokens on OSS models so completion budget goes to JSON output.
            extra_body = {"reasoning_effort": "low"}
        elif "qwen" in model:
            extra_body = {"reasoning_effort": "none"}
        try:
            kwargs = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            if extra_body is not None:
                kwargs["extra_body"] = extra_body
            response = client.chat.completions.create(**kwargs)
        except Exception as e:
            # Detect413 request-too-large errors — these should NOT be retried
            # with the same payload (the provider tokenizer counts more tokens
            # than our local estimate).  Raise as a non-transient error so the
            # provider chain falls through to the next provider instead of
            # retrying the same oversized request.
            status = getattr(e, "status_code", None)
            msg = str(e).lower()
            if status == 413 or "request too large" in msg or "tokens exceeds" in msg:
                raise RuntimeError(
                    f"Groq request too large (model={model}): {e}"
                ) from e
            raise
        choice = response.choices[0]
        content = choice.message.content
        finish_reason = getattr(choice, "finish_reason", None)
        usage = getattr(response, "usage", None)
        in_tokens = getattr(usage, "prompt_tokens", 0) if usage else 0
        out_tokens = getattr(usage, "completion_tokens", 0) if usage else 0
        if not content or not content.strip():
            raise RuntimeError(
                f"Groq returned empty content (model={model}, finish={finish_reason})"
            )
        if finish_reason == "length":
            raise RuntimeError(
                f"Groq returned truncated response (model={model}, finish=length, "
                f"tokens={out_tokens}/{max_tokens})"
            )
        return content, in_tokens, out_tokens

    def _call_gemini(self, model: str, prompt: str, max_tokens: int, temperature: float, json_mode: bool = False) -> tuple[str, int, int]:
        from google import genai
        from google.genai import types

        http_opts = types.HttpOptions(timeout=45_000) if hasattr(types, "HttpOptions") else None
        client = (
            genai.Client(api_key=settings.GEMINI_API_KEY, http_options=http_opts)
            if http_opts is not None
            else genai.Client(api_key=settings.GEMINI_API_KEY)
        )

        # Gemini 3.6 Flash uses "thinking" tokens that count against
        # max_output_tokens.  Pad generously so the actual response text is
        # not starved.  The caller's max_tokens is the desired *output*
        # budget; we add headroom for internal reasoning.
        padded_max = max_tokens if json_mode else max_tokens + 1024

        config_kwargs = {
            "temperature": temperature,
            "max_output_tokens": padded_max,
        }
        if json_mode:
            config_kwargs["response_mime_type"] = "application/json"
            if hasattr(types, "ThinkingConfig"):
                # Disable chain-of-thought reasoning on structured JSON calls to keep latency low.
                config_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=0)

        config = types.GenerateContentConfig(**config_kwargs)

        chat = client.chats.create(model=model)
        response = chat.send_message(prompt, config=config)

        # .text can be None when thinking tokens consumed the entire budget
        # (finish_reason=MAX_TOKENS).  Fall back to extracting from
        # candidates.
        text = response.text
        if not text and response.candidates:
            content = response.candidates[0].content
            parts = content.parts if content and content.parts else []
            text = "".join(p.text for p in parts if p.text)

        if not text:
            raise RuntimeError(
                f"Gemini returned no content "
                f"(finish={response.candidates[0].finish_reason if response.candidates else 'none'})"
            )
        usage = getattr(response, "usage_metadata", None)
        in_tokens = getattr(usage, "prompt_token_count", 0) if usage else 0
        out_tokens = getattr(usage, "candidates_token_count", 0) if usage else 0
        return text, in_tokens, out_tokens

    def _call_cerebras(self, model: str, prompt: str, max_tokens: int, temperature: float) -> tuple[str, int, int]:
        from openai import OpenAI
        client = OpenAI(
            api_key=settings.CEREBRAS_API_KEY,
            base_url=settings.CEREBRAS_BASE_URL,
        )
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        choice = response.choices[0]
        content = choice.message.content
        finish_reason = getattr(choice, "finish_reason", None)
        usage = getattr(response, "usage", None)
        in_tokens = getattr(usage, "prompt_tokens", 0) if usage else 0
        out_tokens = getattr(usage, "completion_tokens", 0) if usage else 0
        if not content or not content.strip():
            raise RuntimeError(
                f"Cerebras returned empty content (model={model}, finish={finish_reason})"
            )
        if finish_reason == "length":
            raise RuntimeError(
                f"Cerebras returned truncated response (model={model}, finish=length, "
                f"tokens={out_tokens}/{max_tokens})"
            )
        return content, in_tokens, out_tokens

    def _call_nvidia(self, model: str, prompt: str, max_tokens: int, temperature: float) -> tuple[str, int, int]:
        from openai import OpenAI
        # Free-tier NIM requests can sit in a shared queue for minutes; the SDK
        # default 600s timeout killed writer calls mid-flight. NVIDIA is the last
        # resort in the provider chain, so the timeout is generous but bounded so
        # a single stalled call cannot blow past the frontend generation deadline.
        try:
            client = OpenAI(
                api_key=settings.NVIDIA_API_KEY,
                base_url=settings.NVIDIA_BASE_URL,
                timeout=45,
                max_retries=0,
            )
        except TypeError:
            client = OpenAI(
                api_key=settings.NVIDIA_API_KEY,
                base_url=settings.NVIDIA_BASE_URL,
                timeout=45,
            )
        last_error = None
        for attempt in range(1, 3):
            try:
                kwargs = {
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                }
                low_model = model.lower()
                if "nemotron" in low_model or "qwen" in low_model:
                    # Disable extended chain-of-thought on NIM reasoning models so
                    # max_tokens goes to the JSON output instead of hidden <think> tokens.
                    kwargs["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}
                response = client.chat.completions.create(**kwargs)
                content = response.choices[0].message.content
                if content is None:
                    # Reasoning-class NIM models can exhaust small token budgets on
                    # chain-of-thought and return no final content. Treat that as a
                    # provider failure so the chain falls through cleanly instead of
                    # silently returning an unusable response.
                    raise RuntimeError(
                        f"NVIDIA returned no content (finish={response.choices[0].finish_reason})"
                    )
                if not content.strip():
                    raise RuntimeError(
                        f"NVIDIA returned empty content (model={model}, finish={response.choices[0].finish_reason})"
                    )
                usage = getattr(response, "usage", None)
                in_tokens = getattr(usage, "prompt_tokens", 0) if usage else 0
                out_tokens = getattr(usage, "completion_tokens", 0) if usage else 0
                finish_reason = getattr(response.choices[0], "finish_reason", None)
                if finish_reason == "length":
                    raise RuntimeError(
                        f"NVIDIA returned truncated response (model={model}, finish=length, "
                        f"tokens={out_tokens}/{max_tokens})"
                    )
                return content, in_tokens, out_tokens
            except Exception as e:
                last_error = e
                if not self._is_transient_nvidia(e):
                    raise
                wait = 2 * attempt + random.uniform(0, 1)
                logger.warning(
                    "NVIDIA transient failure (attempt %d/2): %s — retrying in %.1fs",
                    attempt, e, wait,
                )
                time.sleep(wait)
        raise last_error

    @staticmethod
    def _is_transient_nvidia(e: Exception) -> bool:
        # "Worker local total request limit reached (33/32)" is a free-tier
        # concurrency cap that clears within seconds; the SDK's quick retries
        # don't wait long enough, so treat it (and 429/503/504) as retryable.
        if getattr(e, "status_code", None) in (429, 503, 504):
            return True
        msg = str(e)
        low = msg.lower()
        return (
            "resourceexhausted" in low
            or "rate limit" in low
            or "too many requests" in low
            or "overloaded" in low
        )

    def _parse_json(self, text: str) -> dict:
        if not text or not text.strip():
            return {"raw_response": text or "", "_parse_error": "Empty model response"}
        candidates = self._json_candidates(text)
        for candidate in candidates:
            parsed = self._try_load(candidate)
            if parsed is not None:
                return parsed
        return {"raw_response": text, "_parse_error": "Could not parse JSON"}

    @staticmethod
    def _json_candidates(text: str) -> list[str]:
        """Return progressively more-normalized versions of the raw model text
        to feed to the JSON parser.

        1. the raw text (exact JSON)
        2. markdown code fences stripped (models commonly wrap output in ```json)
        3. the largest brace-delimited block (when the model pads prose around it)
        """
        candidates = [text]

        stripped = re.sub(r"```(?:[a-zA-Z0-9_+-]*)?\s*", "", text).strip()
        if stripped != text:
            candidates.append(stripped)

        match = re.search(r"\{.*\}", stripped, re.DOTALL)
        if match:
            candidates.append(match.group())

        return candidates

    def _try_load(self, candidate: str) -> dict | None:
        try:
            loaded = json.loads(candidate)
            return loaded if isinstance(loaded, dict) else None
        except json.JSONDecodeError:
            pass
        # Try removing trailing commas (common model output error)
        decommad = re.sub(r",\s*([}\]])", r"\1", candidate)
        if decommad != candidate:
            try:
                loaded = json.loads(decommad)
                return loaded if isinstance(loaded, dict) else None
            except json.JSONDecodeError:
                pass
        repaired = self._repair_json(candidate)
        if repaired != candidate:
            try:
                loaded = json.loads(repaired)
                return loaded if isinstance(loaded, dict) else None
            except json.JSONDecodeError:
                return None
        return None

    @staticmethod
    def _repair_json(text: str) -> str:
        """Lightweight structural repair for recurring model output quirks
        without touching content: values in a JSON array that the model emitted
        as objects wrapping a single string, e.g.  [ { "text..." } ]  ->  [ "text..." ]."""
        if not text:
            return text

        def as_string(m: re.Match) -> str:
            return m.group(1)

        # [ { "some sentence ... " } ]  ->  [ "some sentence ... " ]
        pattern = re.compile(r"\{\s*(\"(?:[^\"\\]|\\.)*\")\s*\}")
        return pattern.sub(as_string, text)


llm_client = LLMClient()
