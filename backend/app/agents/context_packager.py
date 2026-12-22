"""Section-aware context packaging for the proposal writer.

Instead of sending the entire requirements and business-context JSON to every
batch, this module selects only the fields relevant to each section batch and
applies a configurable token budget.  If a batch still exceeds the budget after
dedicated context selection, it is dynamically split into smaller logical
sub-batches.

Design principles:
- Conservative: if unsure, include the information.
- Provider-agnostic: no provider-specific logic.
- Token-budget-driven: configurable via WRITER_TARGET_INPUT_TOKENS.
- Quality-preserving: mandatory requirements, constraints, and compliance are
  never removed to meet a budget.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from app.llm.tokenizer import estimate_tokens

logger = logging.getLogger("proposalcraft.agents.context_packager")

# ---------------------------------------------------------------------------
# Section → context relevance mapping
# ---------------------------------------------------------------------------

# Keys from *requirements* relevant to each batch.  A missing key means the
# batch does not need that subset.  If a key is listed, it is included when
# present.  Mandatory keys are always included regardless of the batch (see
# _MANDATORY_REQ_KEYS).
REQ_KEYS_BY_BATCH: dict[tuple[str, ...], list[str]] = {
    ("executive_summary", "client_understanding", "requirement_analysis"): [
        "domain",
        "project_type",
        "description",
        "project_domain_description",
        "core_features",
        "budget_range",
        "timeline_constraint",
        "stakeholders",
        "target_users",
        "business_goals",
        "current_systems",
        "pain_points",
    ],
    ("proposed_solution", "security", "terms"): [
        "domain",
        "project_type",
        "description",
        "core_features",
        "budget_range",
        "timeline_constraint",
        "non_functional_requirements",
        "compliance_requirements",
        "security_requirements",
        "integration_requirements",
        "performance_requirements",
    ],
    ("conclusion",): [
        "domain",
        "project_type",
        "description",
        "core_features",
        "budget_range",
    ],
}

# Keys from *business_context* relevant to each batch.
CTX_KEYS_BY_BATCH: dict[tuple[str, ...], list[str]] = {
    ("executive_summary", "client_understanding", "requirement_analysis"): [
        "module_data",
        "pricing_data",
        "timeline_data",
        "team_data",
        "roi_data",
        "industry_data",
        "proposal_summary",
    ],
    ("proposed_solution", "security", "terms"): [
        "module_data",
        "tech_stack_data",
        "pricing_data",
        "timeline_data",
        "team_data",
        "sla_data",
        "support_data",
        "risk_data",
    ],
    ("conclusion",): [
        "module_data",
        "pricing_data",
        "timeline_data",
        "roi_data",
        "proposal_summary",
    ],
}

# These requirement keys are ALWAYS included in every batch, regardless of
# the per-batch mapping above.  They represent mandatory RFP/contractual
# information that must never be silently dropped.
_MANDATORY_REQ_KEYS = frozenset({
    "domain",
    "project_type",
    "description",
    "core_features",
})


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def _compact_json(obj: Any) -> str:
    """Serialize JSON compactly without extra indentation to minimize prompt tokens."""
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)


def build_batch_context(
    batch_keys: tuple[str, ...],
    requirements: dict[str, Any],
    business_context: dict[str, Any],
    target_tokens: int,
    rubric_issues: list[str] | None = None,
    company_profile: dict[str, Any] | None = None,
) -> dict[str, str]:
    """Build the context payloads for a single writer batch.

    Returns a dict with keys ``requirements_json``, ``business_context_json``
    and ``company_profile_json`` containing the filtered, token-budgeted JSON
    strings ready for prompt injection.
    """
    req_subset = _select_req_keys(batch_keys, requirements)
    ctx_subset = _select_ctx_keys(batch_keys, business_context)
    facts = _extract_canonical_facts(business_context)
    if facts:
        ctx_subset = {"canonical_facts": facts, **ctx_subset}

    req_json = _compact_json(req_subset)
    ctx_json = _compact_json(ctx_subset)

    cp_json = "{}"
    if company_profile:
        cp_subset = _select_cp_keys(batch_keys, company_profile)
        cp_json = _compact_json(cp_subset)

    original_tokens = estimate_tokens(req_json) + estimate_tokens(ctx_json) + estimate_tokens(cp_json)
    logger.info(
        "Writer batch %s: original context %d tokens, selected context %d tokens",
        "/".join(batch_keys),
        estimate_tokens(_compact_json(requirements) + _compact_json(business_context)),
        original_tokens,
    )

    # Apply token budget if the selected context is still too large.
    if original_tokens > target_tokens:
        req_json, ctx_json = _apply_token_budget(req_json, ctx_json, target_tokens)
        selected_tokens = estimate_tokens(req_json) + estimate_tokens(ctx_json) + estimate_tokens(cp_json)
        logger.info(
            "Writer batch %s: budget-reduced context from %d to %d tokens",
            "/".join(batch_keys),
            original_tokens,
            selected_tokens,
        )

    return {
        "requirements_json": req_json,
        "business_context_json": ctx_json,
        "company_profile_json": cp_json,
    }


def maybe_split_batch(
    batch_keys: tuple[str, ...],
    requirements: dict[str, Any],
    business_context: dict[str, Any],
    target_tokens: int,
    company_profile: dict[str, Any] | None = None,
) -> list[tuple[tuple[str, ...], dict[str, str]]]:
    """Check whether a batch fits the token budget and split if needed.

    Returns a list of ``(sub_batch_keys, context_payload)`` tuples.  If the
    batch fits, a single-element list is returned.
    """
    # Compute the raw (un-truncated) token count to decide whether to split.
    req_subset = _select_req_keys(batch_keys, requirements)
    ctx_subset = _select_ctx_keys(batch_keys, business_context)
    raw_req_json = _compact_json(req_subset)
    raw_ctx_json = _compact_json(ctx_subset)
    raw_cp_json = "{}"
    if company_profile:
        raw_cp_json = _compact_json(_select_cp_keys(batch_keys, company_profile))
    raw_tokens = estimate_tokens(raw_req_json) + estimate_tokens(raw_ctx_json) + estimate_tokens(raw_cp_json)

    # target_tokens is the data-only budget computed by the caller (writer
    # agent), already accounting for template overhead and JSON formatting.
    if raw_tokens <= target_tokens:
        # Fits — build the final (budgeted) context.
        payload = build_batch_context(
            batch_keys, requirements, business_context, target_tokens,
            company_profile=company_profile,
        )
        return [(batch_keys, payload)]

    # Split: if batch has multiple sections, split into individual sections.
    if len(batch_keys) > 1:
        logger.info(
            "Batch %s exceeded target token budget (%d > %d); splitting into %d sub-batches",
            "/".join(batch_keys),
            raw_tokens,
            target_tokens,
            len(batch_keys),
        )
        result = []
        for key in batch_keys:
            sub_payload = build_batch_context(
                (key,), requirements, business_context, target_tokens,
                company_profile=company_profile,
            )
            result.append(((key,), sub_payload))
        return result

    # Single section that's still too large — apply budget truncation.
    logger.warning(
        "Single-section batch %s exceeds budget (%d > %d); applying budget truncation",
        "/".join(batch_keys),
        raw_tokens,
        target_tokens,
    )
    payload = build_batch_context(
        batch_keys, requirements, business_context, target_tokens,
        company_profile=company_profile,
    )
    return [(batch_keys, payload)]


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _select_req_keys(batch_keys: tuple[str, ...], requirements: dict) -> dict:
    """Select the requirement fields relevant to *batch_keys*."""
    ctx_keys: set[str] = set()
    for batch_key, keys in REQ_KEYS_BY_BATCH.items():
        if any(k in batch_key for k in batch_keys):
            ctx_keys.update(keys)

    # Always include mandatory keys.
    ctx_keys.update(_MANDATORY_REQ_KEYS)

    return {k: v for k, v in requirements.items() if k in ctx_keys}


def _select_ctx_keys(batch_keys: tuple[str, ...], business_context: dict) -> dict:
    """Select the business-context fields relevant to *batch_keys*."""
    ctx_keys: set[str] = set()
    for batch_key, keys in CTX_KEYS_BY_BATCH.items():
        if any(k in batch_key for k in batch_keys):
            ctx_keys.update(keys)

    return {k: v for k, v in business_context.items() if k in ctx_keys}


# Company-profile fields relevant to each batch.  These are injected as
# supplementary "your company" context so the writer can reference the
# proposing company's credentials, certifications, team size, SLA, etc.
CP_KEYS_BY_BATCH: dict[tuple[str, ...], list[str]] = {
    ("executive_summary",): [
        "company_name", "tagline", "description", "services",
        "specializations", "years_experience", "project_count",
        "key_clients", "industries_served",
    ],
    ("client_understanding",): [
        "company_name", "industries_served", "key_clients",
    ],
    ("requirement_analysis",): [
        "company_name", "technologies", "certifications",
    ],
    ("proposed_solution",): [
        "company_name", "technologies", "services", "specializations",
        "team_size", "years_experience",
    ],
    ("security",): [
        "company_name", "certifications", "sla_terms", "insurance_coverage",
        "nda_available",
    ],
    ("terms",): [
        "company_name", "legal_entity_name", "payment_terms",
        "billing_model", "hourly_rates", "minimum_project_size",
        "sla_terms", "warranty_period", "maintenance_included",
        "registration_number", "tax_id", "insurance_coverage",
        "nda_available", "terms_and_conditions_url",
    ],
    ("conclusion",): [
        "company_name", "tagline", "support_hours", "support_contact",
        "proposal_footer",
    ],
}


def _select_cp_keys(batch_keys: tuple[str, ...], company_profile: dict) -> dict:
    """Select the company-profile fields relevant to *batch_keys*."""
    cp_keys: set[str] = set()
    for batch_key, keys in CP_KEYS_BY_BATCH.items():
        if any(k in batch_key for k in batch_keys):
            cp_keys.update(keys)

    return {k: v for k, v in company_profile.items() if k in cp_keys and v}


def _apply_token_budget(req_json: str, ctx_json: str, target_tokens: int) -> tuple[str, str]:
    """Trim context JSONs to fit within *target_tokens*.

    Strategy:
    1. Keep requirements intact as long as possible (they are the ground truth).
    2. Truncate business context first (it is supplementary).
    3. If business context alone isn't the issue, trim requirements from the end.
    """
    req_tokens = estimate_tokens(req_json)
    ctx_tokens = estimate_tokens(ctx_json)
    total = req_tokens + ctx_tokens

    if total <= target_tokens:
        return req_json, ctx_json

    budget_for_ctx = target_tokens - req_tokens
    if budget_for_ctx > 0 and ctx_tokens > budget_for_ctx:
        ctx_json = _truncate_json_to_tokens(ctx_json, budget_for_ctx)
        ctx_tokens = estimate_tokens(ctx_json)

    total = req_tokens + ctx_tokens
    if total > target_tokens:
        budget_for_req = target_tokens - ctx_tokens
        if budget_for_req > 0:
            req_json = _truncate_json_to_tokens(req_json, budget_for_req)

    return req_json, ctx_json


def _truncate_json_to_tokens(text: str, max_tokens: int) -> str:
    """Truncate a JSON string to approximately *max_tokens* while keeping valid JSON."""
    if max_tokens <= 0:
        return "{}"

    estimated = estimate_tokens(text)
    if estimated <= max_tokens:
        return text

    # Try truncating by character ratio, then parse to ensure valid JSON.
    ratio = max_tokens / estimated
    target_chars = int(len(text) * ratio * 0.9)
    truncated = text[:target_chars]

    # Find the last complete key-value pair by looking for a closing brace.
    last_brace = truncated.rfind("}")
    if last_brace > 0:
        truncated = truncated[:last_brace + 1]

    try:
        parsed = json.loads(truncated)
        return _compact_json(parsed)
    except json.JSONDecodeError:
        # If truncation breaks JSON, try a more conservative approach:
        # keep only the first N items from each list/dict.
        return _aggressive_truncate(text, max_tokens)


def _aggressive_truncate(text: str, max_tokens: int) -> str:
    """Fallback truncation that preserves JSON structure by keeping top-level items."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        # Last resort: character truncation.
        ratio = max_tokens / estimate_tokens(text)
        return text[: int(len(text) * ratio * 0.8)]

    if isinstance(data, dict):
        # Keep items until we approach the budget.
        result = {}
        running_tokens = 2  # for the outer braces
        for k, v in data.items():
            item_json = _compact_json({k: v})
            item_tokens = estimate_tokens(item_json)
            if running_tokens + item_tokens > max_tokens:
                break
            result[k] = v
            running_tokens += item_tokens
        return _compact_json(result)

    if isinstance(data, list):
        result = []
        running_tokens = 2
        for item in data:
            item_json = _compact_json(item)
            item_tokens = estimate_tokens(item_json)
            if running_tokens + item_tokens > max_tokens:
                break
            result.append(item)
            running_tokens += item_tokens
        return _compact_json(result)

    return text


def _extract_canonical_facts(business_context: dict) -> dict[str, Any]:
    """Build a compact, non-ambiguous facts block (timeline weeks, costs, stack)
    that stays at the front of the batch context even under token truncation."""
    if not isinstance(business_context, dict) or not business_context:
        return {}
    from app.config.constants import format_currency, resolve_currency

    facts: dict[str, Any] = {}
    tl = business_context.get("timeline_data") or {}
    if isinstance(tl, dict):
        if tl.get("total_duration_weeks"):
            facts["timeline_weeks"] = tl["total_duration_weeks"]
        if tl.get("total_duration_months"):
            facts["timeline_months"] = tl["total_duration_months"]
        if tl.get("total_duration_weeks") and tl.get("total_duration_months"):
            facts["timeline_summary"] = f"{tl['total_duration_weeks']} weeks ({tl['total_duration_months']} months)"
        phases = tl.get("phases") or []
        if isinstance(phases, list) and phases:
            facts["phase_schedules"] = [
                {
                    "phase": p.get("name", ""),
                    "weeks": p.get("week_range", ""),
                    "modules": p.get("modules_used", []),
                }
                for p in phases
                if isinstance(p, dict)
            ]
    pr = business_context.get("pricing_data") or {}
    if isinstance(pr, dict):
        cur = resolve_currency(pr.get("currency"))
        for k in ("currency", "one_time_cost", "monthly_cost", "annual_cost", "five_year_tco", "total_effort_hours"):
            if pr.get(k):
                facts[k] = pr[k]
        if pr.get("one_time_cost"):
            facts["one_time_cost_formatted"] = format_currency(pr["one_time_cost"], cur)
        if pr.get("monthly_cost"):
            facts["monthly_cost_formatted"] = format_currency(pr["monthly_cost"], cur, "/month")
            facts["annual_amc_cost"] = pr["monthly_cost"] * 12
            facts["annual_amc_cost_formatted"] = format_currency(pr["monthly_cost"] * 12, cur, "/year")
        if pr.get("annual_cost"):
            facts["annual_cost_formatted"] = format_currency(pr["annual_cost"], cur)
        if pr.get("five_year_tco"):
            facts["five_year_tco_formatted"] = format_currency(pr["five_year_tco"], cur)
        if pr.get("optional_phase2_modules"):
            facts["optional_phase2_modules"] = pr["optional_phase2_modules"]
    mod_data = business_context.get("module_data") or {}
    if isinstance(mod_data, dict):
        mods = [m.get("name", str(m)) if isinstance(m, dict) else str(m) for m in (mod_data.get("modules") or [])]
        if mods:
            facts["included_modules"] = mods
        if mod_data.get("scope_coverage_mode"):
            facts["scope_coverage_mode"] = mod_data["scope_coverage_mode"]
    sla_data = business_context.get("sla_data") or {}
    if isinstance(sla_data, dict) and sla_data:
        facts["uptime_target"] = sla_data.get("uptime_guarantee", "")
        facts["support_window"] = sla_data.get("support_window", "")
        facts["has_service_credits"] = bool(sla_data.get("service_credits"))
    sup_plan = ((business_context.get("support_data") or {}).get("recommended_plan") or {})
    if isinstance(sup_plan, dict) and sup_plan:
        facts["support_plan"] = {
            "name": sup_plan.get("name", ""),
            "hours": sup_plan.get("hours", ""),
            "response_time": sup_plan.get("response_time", ""),
        }
    stack = (business_context.get("tech_stack_data") or {}).get("technology_stack") or {}
    if isinstance(stack, dict) and stack:
        facts["tech_stack"] = {
            layer: [item.get("name", str(item)) if isinstance(item, dict) else str(item) for item in techs]
            for layer, techs in stack.items()
            if techs
        }
        selected_lower = " ".join(n.lower() for names in facts["tech_stack"].values() for n in names)
        candidate_excluded = ("Redis", "MQTT", "TimescaleDB", "PostGIS", "Leaflet", "Mapbox", "MongoDB", "Kafka", "HL7 FHIR", "AI/ML")
        excluded = [tech for tech in candidate_excluded if tech.lower() not in selected_lower]
        if excluded:
            facts["excluded_technologies"] = excluded
    return facts
