import json
import logging

from app.agents.base import BaseAgent
from app.engines.constraint_parser import (
    derive_project_scale,
    extract_constraints_from_text,
    parse_core_features_answer,
)
from app.llm.prompts import (
    REQUIREMENT_SYSTEM_PROMPT,
    REQUIREMENT_EXTRACTION_TEMPLATE,
    REQUIREMENT_ENRICHMENT_TEMPLATE,
)

logger = logging.getLogger("proposalcraft.agents.requirement")

# Thin-input thresholds: below these the requirements are too sparse to write
# a grounded proposal, so we infer clearly-labeled assumptions instead of
# silently proceeding with vague prose.
MIN_DESCRIPTION_WORDS = 15
MIN_CORE_FEATURES = 2


class RequirementAgent(BaseAgent):
    name = "requirement_agent"

    def run(self, state: dict) -> dict:
        # Phase 4: when the normalization layer already extracted reviewed
        # requirements, honor them instead of re-extracting (avoids drift
        # between what the user approved and what feeds the writer).
        normalized = state.get("normalized_requirements")
        if isinstance(normalized, dict) and normalized.get("project_name"):
            logger.info(
                "Using pre-extracted normalized requirements (%s)",
                normalized.get("project_name"),
            )
            requirements = self._merge_normalized(normalized, state)
            return {
                **state,
                "requirements": requirements,
                "normalized_requirements": None,
            }

        client_input = state.get("raw_client_input", "")
        if not client_input:
            logger.warning("No client input provided, using defaults")
            return self._defaults(state)

        prompt = f"{REQUIREMENT_SYSTEM_PROMPT}\n\n{REQUIREMENT_EXTRACTION_TEMPLATE.format(client_input=client_input)}"
        try:
            result = self._llm_json(prompt, complexity="simple")
        except Exception as e:
            logger.error("LLM call failed, using defaults: %s", e)
            return self._defaults(state, client_input)

        if "_parse_error" in result:
            logger.error("Failed to parse requirements: %s", result["_parse_error"])
            return self._defaults(state, result.get("raw_response", ""))

        result = self._apply_parsed_constraints(result, client_input)
        result = self._enrich_thin_input(result)

        return {
            **state,
            "requirements": result,
        }

    def extract(
        self,
        client_input: str,
        domain: str | None = None,
        project_type: str | None = None,
    ) -> dict:
        """Stateless extraction for the pre-graph/manual analysis path.

        Returns the raw requirements dict (or a fallback dict on error)
        without the graph-state envelope, so the normalization service
        can enrich it. Reuses the same prompt constants as ``run()``."""
        if not client_input or not client_input.strip():
            logger.warning("No client input provided, using fallback requirements")
            return self._fallback(domain, project_type)

        prompt = f"{REQUIREMENT_SYSTEM_PROMPT}\n\n{REQUIREMENT_EXTRACTION_TEMPLATE.format(client_input=client_input)}"
        try:
            result = self._llm_json(prompt, complexity="simple")
        except Exception as e:
            logger.error("Requirement analysis LLM call failed, using fallback: %s", e)
            return self._fallback(domain, project_type, client_input)

        if "_parse_error" in result:
            logger.error("Requirement analysis parse failed: %s", result["_parse_error"])
            return self._fallback(domain, project_type, result.get("raw_response") or client_input)

        return self._apply_parsed_constraints(result, client_input)

    def _fallback(
        self,
        domain: str | None = None,
        project_type: str | None = None,
        raw_hint: str = "",
    ) -> dict:
        base = {
            "project_name": "Software Project",
            "domain": domain or "custom",
            "project_domain_description": raw_hint,
            "project_type": project_type or "web_app",
            "description": raw_hint or "Custom software development project",
            "core_features": [],
            "target_audience": "",
            "timeline_constraint": "",
            "target_duration_weeks": None,
            "budget_range": "",
            "budget_amount": None,
            "budget_currency": None,
            "technical_context": "",
            "additional_notes": "",
            "_fallback": True,
        }
        return self._apply_parsed_constraints(base, raw_hint)

    @staticmethod
    def _coerce_positive_int(value) -> int | None:
        if value in (None, "", False):
            return None
        try:
            num = int(round(float(str(value).replace(",", "").strip())))
            return num if num > 0 else None
        except (TypeError, ValueError):
            return None

    def _apply_parsed_constraints(self, result: dict, client_input: str) -> dict:
        """Backfill & reconcile domain, client_name, budget, timeline, and project_scale from text."""
        from app.services.generation_context_service import detect_domain, extract_client_name

        out = dict(result or {})
        out["core_features"] = parse_core_features_answer(out.get("core_features"))
        combined_text = " ".join(
            part
            for part in (
                str(client_input or ""),
                str(out.get("project_name") or ""),
                str(out.get("description") or ""),
            )
            if part
        )
        detected_domain = detect_domain(combined_text, out.get("domain"))
        if detected_domain:
            out["domain"] = detected_domain
        if not out.get("client_name"):
            inferred_client = extract_client_name(
                project_name=out.get("project_name"),
                raw_text=client_input,
            )
            if inferred_client:
                out["client_name"] = inferred_client
        parsed = extract_constraints_from_text(
            client_input,
            core_features=out["core_features"],
            domain=str(out.get("domain") or "custom"),
        )

        # Normalize null/None strings from LLM
        for k in ("timeline_constraint", "budget_range", "target_audience", "technical_context"):
            if out.get(k) in (None, "null", "None"):
                out[k] = ""

        # Clear ungrounded LLM guesses when client input gave no budget/timeline clue.
        lowered = str(client_input or "").lower()
        has_budget_cue = any(
            tok in lowered
            for tok in ("$", "₹", "inr", "usd", "rs.", "rs ", "lakh", "lak ", "laks", "lac", "crore", "budget", "cost", "price")
        )
        has_timeline_cue = any(
            tok in lowered
            for tok in ("urgent", "asap", "immediately", "soon", "rush", "flexible", "week", "month", "day", "deadline", "quarter", "timeline", "duration")
        )

        # Prefer explicit deterministic budget when LLM missed it or left default "mid"
        llm_budget_amt = self._coerce_positive_int(out.get("budget_amount"))
        if parsed["budget_amount"] is not None:
            out["budget_amount"] = parsed["budget_amount"]
            out["budget_currency"] = parsed["budget_currency"] or out.get("budget_currency") or "INR"
            out["budget_range"] = parsed["budget_range"]
        elif llm_budget_amt is not None:
            out["budget_amount"] = llm_budget_amt
        else:
            out["budget_amount"] = None
            if parsed["budget_range"]:
                out["budget_range"] = parsed["budget_range"]
            elif not has_budget_cue:
                out["budget_range"] = ""

        if parsed["budget_currency"] and not out.get("budget_currency"):
            out["budget_currency"] = parsed["budget_currency"]

        llm_weeks = self._coerce_positive_int(out.get("target_duration_weeks"))
        if parsed["target_duration_weeks"] is not None:
            out["target_duration_weeks"] = parsed["target_duration_weeks"]
            if parsed.get("target_duration_months") is not None:
                out["target_duration_months"] = parsed["target_duration_months"]
            out["timeline_constraint"] = parsed["timeline_constraint"]
        elif llm_weeks is not None:
            out["target_duration_weeks"] = llm_weeks
            if not out.get("timeline_constraint"):
                out["timeline_constraint"] = "urgent" if llm_weeks <= 10 else ("normal" if llm_weeks <= 26 else "flexible")
        else:
            out["target_duration_weeks"] = None
            if parsed["timeline_constraint"]:
                out["timeline_constraint"] = parsed["timeline_constraint"]
            elif not has_timeline_cue:
                out["timeline_constraint"] = ""

        out["project_scale"] = derive_project_scale(
            budget_amount=out.get("budget_amount"),
            budget_currency=out.get("budget_currency"),
            budget_range=out.get("budget_range"),
            target_duration_weeks=out.get("target_duration_weeks"),
            core_features=out["core_features"],
            domain=str(out.get("domain") or "custom"),
        )
        return out

    def _merge_normalized(self, normalized: dict, state: dict) -> dict:
        """Merge reviewed normalized requirements into the canonical
        RequirementAgent output shape. Safe defaults are preserved for any key
        the analysis pass omitted, and thin input still triggers assumption
        enrichment exactly like the extraction path."""
        base = self._defaults(state, "")["requirements"]
        base["timeline_constraint"] = ""
        base["budget_range"] = ""
        for key, value in normalized.items():
            if key.startswith("_") or value in (None, ""):
                continue
            if key == "core_features":
                parsed_features = parse_core_features_answer(value)
                if parsed_features:
                    base["core_features"] = parsed_features
                continue
            base[key] = value
        raw_hint = str(state.get("raw_client_input") or "")
        if raw_hint or base.get("budget_range") or base.get("timeline_constraint"):
            hint_text = "\n".join(
                part
                for part in (
                    raw_hint,
                    str(base.get("budget_range") or ""),
                    str(base.get("timeline_constraint") or ""),
                )
                if part
            )
            base = self._apply_parsed_constraints(base, hint_text)
        return self._enrich_thin_input(base)

    def _enrich_thin_input(self, requirements: dict) -> dict:
        description = str(requirements.get("description", "") or "").strip()
        features = requirements.get("core_features") or []
        desc_words = len(description.split())

        if desc_words >= MIN_DESCRIPTION_WORDS and len(features) >= MIN_CORE_FEATURES:
            return requirements

        domain = requirements.get("domain", "custom")
        project_type = requirements.get("project_type", "web_app")
        try:
            enrich_prompt = REQUIREMENT_ENRICHMENT_TEMPLATE.format(
                project_type=project_type,
                domain=domain,
                description=description or "not stated",
                core_features=", ".join(str(f) for f in features) or "not stated",
            )
            enriched = self._llm_json(enrich_prompt, complexity="simple", max_tokens=800)
            assumptions = enriched.get("assumptions") if "_parse_error" not in enriched else []
            if isinstance(assumptions, list) and assumptions:
                existing = requirements.get("assumptions") or []
                requirements["assumptions"] = [*existing, *assumptions]
                requirements["additional_notes"] = (
                    "Client input was thin; assumptions above were inferred from the "
                    "stated domain and should be confirmed with the client."
                )
                logger.info(
                    "Inferred %d assumptions for thin client input (%d words, %d features)",
                    len(assumptions), desc_words, len(features),
                )
        except Exception as e:
            logger.error("Assumption enrichment failed: %s", e)

        return requirements

    def _defaults(self, state: dict, raw_hint: str = "") -> dict:
        return {
            **state,
            "requirements": {
                "project_name": state.get("project_name", "Software Project"),
                "domain": state.get("domain", "custom"),
                "project_domain_description": raw_hint or state.get("description", ""),
                "project_type": state.get("project_type", "web_app"),
                "description": raw_hint or state.get("description", "Custom software development project"),
                "core_features": state.get("features", []),
                "target_audience": state.get("target_audience", "End users"),
                "timeline_constraint": state.get("timeline", "normal"),
                "budget_range": state.get("budget", "mid"),
                "technical_context": "",
                "additional_notes": "",
            },
        }
