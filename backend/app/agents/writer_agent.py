import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor

from app.agents.base import BaseAgent
from app.agents.context_packager import build_batch_context, maybe_split_batch
from app.config.constants import format_currency, resolve_currency
from app.config.settings import settings
from app.export.normalize import scrub_internal_jargon
from app.llm.models import WRITER_PROVIDER_CHAIN
from app.llm.prompts import WRITER_SYSTEM_PROMPT, WRITER_BATCHES, build_writer_template
from app.llm.tokenizer import estimate_tokens

logger = logging.getLogger("proposalcraft.agents.writer")

# Token budget per writer batch.  Driven by the configurable setting; the
# constant is kept as a fallback default if the setting is somehow unset.
MAX_PROMPT_TOKENS = getattr(settings, "WRITER_TARGET_INPUT_TOKENS", 5000)

# Writer-owned sections, used to decide whether a rubric retry can actually
# help (sections owned by the finalizer, e.g. about_company, never get fixed by
# re-running the writer).
WRITER_SECTIONS = {s for batch in WRITER_BATCHES for s in batch}

# Failover across fast providers eliminates artificial inter-batch sleep.
WRITER_BATCH_PACING_SECONDS = 0

# Keys of business_context the writer actually needs for grounding. Everything
# else (diagram SVGs, template config, raw engine internals) is dropped to keep
# each batch's prompt small and focused.  Kept for backward-compatible
# pre-filtering before the context packager handles per-batch selection.
WRITER_CONTEXT_ALLOWLIST = [
    "module_data",
    "pricing_data",
    "timeline_data",
    "tech_stack_data",
    "team_data",
    "roi_data",
    "industry_data",
    "risk_data",
    "support_data",
    "sla_data",
    "proposal_summary",
]


def _filter_business_context(business_context: dict) -> dict:
    return {k: business_context[k] for k in WRITER_CONTEXT_ALLOWLIST if k in business_context}


def _format_rubric_issues(rubric_issues: list) -> str:
    if not rubric_issues:
        return ""
    issues = "\n".join(f"- {i}" for i in rubric_issues)
    return (
        "The following issues were found in the previous draft — fix them specifically:\n"
        f"{issues}"
    )


def extract_flagged_sections(rubric_issues: list) -> set:
    """Pull the section names out of rubric finding messages, e.g.
    "Missing sections: ['conclusion']" -> {'conclusion'}."""
    names: set = set()
    for issue in rubric_issues or []:
        names.update(re.findall(r"['\"]([A-Za-z_]+)['\"]", str(issue)))
    return names


# High-impact narrative sections keep the stronger model tier; structural or
# single-section closing batches route to the cheaper fast tier.
_HIGH_IMPACT_SECTIONS = frozenset({"executive_summary", "proposed_solution"})


def _batch_complexity(batch_keys: tuple[str, ...]) -> str:
    return "medium" if any(k in _HIGH_IMPACT_SECTIONS for k in batch_keys) else "simple"


def _batch_max_tokens(batch_keys: tuple[str, ...]) -> int:
    return 1536 if set(batch_keys) == {"conclusion"} else 3072


def batches_to_rerun(rubric_issues: list) -> list | None:
    """Which writer batches need regenerating given the rubric findings.

    Returns None when nothing writer-owned was flagged, meaning the caller
    should not re-run the writer at all."""
    flagged = extract_flagged_sections(rubric_issues)
    if not flagged & WRITER_SECTIONS:
        return None
    return [batch for batch in WRITER_BATCHES if flagged & set(batch)]


class WriterAgent(BaseAgent):
    name = "writer_agent"

    def run(self, state: dict) -> dict:
        requirements = state.get("requirements", {}) or {}
        business_context = _filter_business_context(state.get("business_context", {}) or {})
        company_profile = state.get("company_profile") or None
        rubric_issues = state.get("rubric_issues") or []
        retry_count = state.get("rubric_retries", 0) or 0
        source_type = (
            state.get("source_type")
            or (state.get("normalized_context") or {}).get("source")
            or ("rfp" if (requirements.get("compliance_matrix") or requirements.get("compliance_clauses")) else "manual")
        )

        # Compute the data budget once, accounting for template overhead.
        # This is used by both maybe_split_batch (to decide whether to split)
        # and _run_batch (to truncate context).
        #
        # The 0.75 multiplier balances Groq's 8K TPM limit against proposal
        # quality: with a 1666-token prefix, data_budget = 3750 - 1666 = 2084
        # tokens of context — enough for meaningful RFP grounding while staying
        # safely under Groq's per-request and rate limits.
        effective_budget = int(MAX_PROMPT_TOKENS * 0.75)
        sample_prefix = f"{WRITER_SYSTEM_PROMPT}\n\n{build_writer_template(WRITER_BATCHES[0])}"
        sample_prefix_tokens = estimate_tokens(sample_prefix)
        data_budget = max(0, effective_budget - sample_prefix_tokens)
        logger.info(
            "Writer data budget: effective=%d, prefix=%d, data_budget=%d",
            effective_budget, sample_prefix_tokens, data_budget,
        )

        # On a rubric retry, only regenerate the batches whose sections were
        # flagged; keep the rest of the existing draft verbatim.
        batch_plan = WRITER_BATCHES
        if retry_count:
            selected = batches_to_rerun(rubric_issues)
            if selected is None:
                logger.info(
                    "No writer-owned sections flagged; keeping existing draft "
                    "(%s)", rubric_issues,
                )
                return state
            logger.info(
                "Writer retry #%d with rubric findings: %s — rerunning batches %s",
                retry_count, rubric_issues,
                ["/".join(b) for b in selected],
            )
            batch_plan = selected

        draft = dict(state.get("proposal_draft", {}) or {})
        work_items: list[tuple[tuple[str, ...], dict]] = []
        for batch_keys in batch_plan:
            sub_batches = maybe_split_batch(
                batch_keys, requirements, business_context, data_budget,
                company_profile=company_profile,
            )
            work_items.extend(sub_batches)

        def _execute_item(sub_keys: tuple[str, ...], context_payload: dict) -> dict:
            return self._run_batch(
                sub_keys,
                context_payload["requirements_json"],
                context_payload["business_context_json"],
                rubric_issues,
                company_profile_json=context_payload.get("company_profile_json", "{}"),
                source=source_type,
            )

        if len(work_items) <= 1:
            results = [_execute_item(sk, cp) for sk, cp in work_items]
        else:
            with ThreadPoolExecutor(max_workers=min(2, len(work_items))) as pool:
                futures = [pool.submit(_execute_item, sk, cp) for sk, cp in work_items]
                results = []
                for sk, fut in zip([item[0] for item in work_items], futures):
                    try:
                        results.append(fut.result())
                    except Exception as exc:
                        logger.error("Writer sub-batch %s raised error: %s", sk, exc)
                        results.append({"_parse_error": str(exc)})

        errors = []
        for (sub_keys, _), result in zip(work_items, results):
            if "_parse_error" in result:
                errors.append(f"{','.join(sub_keys)}: {result['_parse_error']}")
                logger.error("Writer batch %s failed: %s", sub_keys, result["_parse_error"])
                continue
            draft.update(result)

        if not draft and errors:
            return {
                **state,
                "proposal_draft": {
                    "_parse_error": "; ".join(errors),
                    "raw_response": "",
                },
                "error": state.get("error") or f"Writer failed: {'; '.join(errors)}",
            }

        # If some batches succeeded but others failed, record the errors
        # but still return the partial draft (better than nothing).
        if errors:
            logger.warning(
                "Writer partial failure — %d/%d batches failed: %s",
                len(errors), len(batch_plan) + len(draft), "; ".join(errors),
            )

        draft = _reconcile_writer_numbers(draft, business_context)
        draft = _clean_writer_output(draft, source=source_type)
        draft = _sanitize_grounded_prose(draft, business_context)

        return {
            **state,
            "proposal_draft": draft,
        }

    def _run_batch(
        self,
        batch_keys: tuple[str, ...],
        req_json: str,
        ctx_json: str,
        rubric_issues: list,
        company_profile_json: str = "{}",
        source: str = "rfp",
    ) -> dict:
        template_prefix = f"{WRITER_SYSTEM_PROMPT}\n\n{build_writer_template(batch_keys, source=source)}"

        rubric_section = _format_rubric_issues(rubric_issues)

        prompt = template_prefix.format(
            requirements_json=req_json,
            business_context_json=ctx_json,
            company_profile_json=company_profile_json,
            rubric_issues_section=rubric_section,
        )

        complexity = _batch_complexity(batch_keys)
        max_tokens = _batch_max_tokens(batch_keys)
        estimated_input = estimate_tokens(prompt)
        logger.info(
            "Writer batch %s: estimated input tokens %d (complexity=%s, max_tokens=%d)",
            "/".join(batch_keys), estimated_input, complexity, max_tokens,
        )

        result = self._llm_json(
            prompt,
            complexity=complexity,
            max_tokens=max_tokens,
            preferred_providers=WRITER_PROVIDER_CHAIN,
        )
        if "_parse_error" in result:
            logger.warning(
                "Writer batch %s parse failure (%s), retrying once with strict JSON instruction",
                batch_keys,
                result["_parse_error"],
            )
            strict_prompt = (
                prompt
                + "\n\nCRITICAL: The previous output was not valid JSON. Output ONLY a single "
                + "valid JSON object with exactly the batch section names as top-level keys and "
                + "exactly the listed fields. No markdown fences, no commentary, no trailing text."
            )
            result = self._llm_json(
                strict_prompt,
                complexity=complexity,
                max_tokens=max_tokens,
                preferred_providers=WRITER_PROVIDER_CHAIN,
            )
        return _scrub_draft_value(result)


def _scrub_draft_value(val):
    if isinstance(val, str):
        return scrub_internal_jargon(val)
    if isinstance(val, list):
        return [_scrub_draft_value(item) for item in val]
    if isinstance(val, dict):
        return {k: _scrub_draft_value(v) for k, v in val.items()}
    return val


_PROSE_CURRENCY_RE = re.compile(r"(₹|INR\s*|Rs\.?\s*|\$)([\d,]+(?:\.\d+)?)", re.I)


def _reconcile_writer_numbers(draft: dict, business_context: dict) -> dict:
    """Fix 10x / 0.1x LLM digit-shift typos on canonical pricing totals (e.g. ₹8,47,02,000 -> ₹84,70,200)."""
    pr = (business_context or {}).get("pricing_data") or {}
    if not isinstance(pr, dict):
        return draft
    currency = resolve_currency(pr.get("currency") or settings.DEFAULT_CURRENCY)
    canonical_values = []
    for k in ("five_year_tco", "annual_cost", "one_time_cost", "monthly_cost"):
        val = pr.get(k)
        if isinstance(val, (int, float)) and val >= 1000:
            canonical_values.append(int(round(val)))
    if not canonical_values:
        return draft

    # Map every erroneous 10x or 0.1x figure back to its canonical formatted value
    bad_to_good: dict[int, str] = {}
    canonical_set = set(canonical_values)
    for canon in canonical_values:
        formatted = format_currency(canon, currency)
        for bad in (canon * 10, canon // 10):
            if bad >= 1000 and bad not in canonical_set:
                bad_to_good[bad] = formatted

    if not bad_to_good:
        return draft

    def _fix_str(text: str) -> str:
        def _repl(match: re.Match) -> str:
            raw_num = match.group(2).replace(",", "").strip()
            try:
                parsed = int(round(float(raw_num)))
            except ValueError:
                return match.group(0)
            if parsed in bad_to_good:
                return bad_to_good[parsed]
            return match.group(0)

        return _PROSE_CURRENCY_RE.sub(_repl, text)

    def _walk(node):
        if isinstance(node, str):
            return _fix_str(node)
        if isinstance(node, list):
            return [_walk(x) for x in node]
        if isinstance(node, dict):
            return {k: _walk(v) for k, v in node.items()}
        return node

    return _walk(draft)


_NEXT_STEP_PREFIX_RE = re.compile(r"^(?:\d+[.)]\s+|step\s*\d+\s*[:—\-–.]\s+)+", re.I)
_MANUAL_TENDER_REPLACEMENTS: tuple[tuple[re.Pattern, str], ...] = (
    (re.compile(r"\bstated in this rfp\b", re.I), "defined in the project scope"),
    (re.compile(r"\bthe rfp delivery deadline\b", re.I), "the target delivery deadline"),
    (re.compile(r"\bthe tender mandates\b", re.I), "the project scope calls for"),
    (re.compile(r"\bthis tender\b", re.I), "this proposal"),
    (re.compile(r"\btender scope\b", re.I), "project scope"),
    (re.compile(r"\bthis rfp\b", re.I), "this project brief"),
)


def _clean_writer_output(draft: dict, *, source: str = "rfp") -> dict:
    """Clean redundant 'Step N —' labels and remove tender jargon on manual proposals."""
    out = dict(draft or {})
    conc = out.get("conclusion")
    if isinstance(conc, dict) and isinstance(conc.get("next_steps"), list):
        conc = dict(conc)
        conc["next_steps"] = [
            _NEXT_STEP_PREFIX_RE.sub("", str(s)).strip() for s in conc["next_steps"]
        ]
        out["conclusion"] = conc

    if source != "manual":
        return out

    terms = out.get("terms")
    if isinstance(terms, dict) and "declaration" in terms:
        terms = dict(terms)
        terms.pop("declaration", None)
        out["terms"] = terms

    def _scrub_manual(node):
        if isinstance(node, str):
            text = node
            for pattern, repl in _MANUAL_TENDER_REPLACEMENTS:
                text = pattern.sub(repl, text)
            return text
        if isinstance(node, list):
            return [_scrub_manual(x) for x in node]
        if isinstance(node, dict):
            return {k: _scrub_manual(v) for k, v in node.items()}
        return node

    return _scrub_manual(out)


_REDIS_STYLE_RE = re.compile(r"\bredis[- ]style caching\b|\bredis[- ]based caching\b|\bredis cache\b", re.I)
_SLA_CREDITS_EXCL_RE = re.compile(r"\bexcluded from sla credits\b|\bexcluded from service credits\b", re.I)
_SUPPORT_HOURS_INVENTED_RE = re.compile(
    r"\b(?:with|including)\s+10\s+support\s+hours\s+included\b|\b10\s+support\s+hours\s+included\b",
    re.I,
)
_EXCLUDED_TECH_META_RE = re.compile(
    r"(?:,\s*)?\b(?:without requiring|per the|as listed in the)\s+excluded technologies(?:\s+list)?(?:\s+such as[^.;]+)?",
    re.I,
)


def _sanitize_grounded_prose(proposal: dict, business_context: dict | None = None) -> dict:
    """Enforce deterministic cross-section alignment between prose and selected engines."""
    ctx = business_context or {}
    tech_stack = ((ctx.get("tech_stack_data") or {}).get("technology_stack") or {})
    selected_tech_blob = " ".join(
        str(item.get("name", item) if isinstance(item, dict) else item).lower()
        for items in (tech_stack.values() if isinstance(tech_stack, dict) else ())
        for item in (items or ())
    )
    has_redis = "redis" in selected_tech_blob
    sla_data = ctx.get("sla_data") or {}
    has_credits = bool(isinstance(sla_data, dict) and sla_data.get("service_credits"))
    support_plan = ((ctx.get("support_data") or {}).get("recommended_plan") or {})
    support_hours = str(support_plan.get("hours") or "").strip() if isinstance(support_plan, dict) else ""
    pr_support_cap = (ctx.get("pricing_data") or {}).get("support_hours_included") if isinstance(ctx.get("pricing_data"), dict) else None

    def _clean_text(text: str) -> str:
        t = scrub_internal_jargon(text)
        t = _EXCLUDED_TECH_META_RE.sub("", t).replace(" .", ".").strip()
        if not has_redis and tech_stack:
            t = _REDIS_STYLE_RE.sub("application-level caching", t)
        if sla_data and not has_credits:
            t = _SLA_CREDITS_EXCL_RE.sub("outside standard support coverage", t)
        if support_hours and pr_support_cap is None:
            t = _SUPPORT_HOURS_INVENTED_RE.sub(f"within {support_hours} support", t)
        return t

    def _walk(node):
        if isinstance(node, str):
            return _clean_text(node)
        if isinstance(node, list):
            return [_walk(item) for item in node]
        if isinstance(node, dict):
            return {k: _walk(v) for k, v in node.items()}
        return node

    return _walk(proposal)
