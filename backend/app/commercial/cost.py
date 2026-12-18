"""Phase 8: internal cost estimate.

Orchestrates the existing ``PricingEngine`` — never re-implements pricing —
by building the exact context shape it expects (``module_data`` /
``feature_data`` / ``industry_data``). When the user provides modules/features
those are used verbatim (``basis="user_provided"``); otherwise deterministic,
documented derivation rules from the opportunity intelligence produce a
conservative *estimate* marked ``basis="derived"``.

This number is internal analysis. It must never be shown in a client-facing
proposal or anonymous share link.
"""

from typing import Optional

from app.engines.pricing_engine import PricingEngine
from app.schemas.commercial import (
    CommercialConfig,
    CommercialInputsSummary,
    CommercialUserInput,
    CostEstimate,
)
from app.schemas.intelligence import OpportunityIntelligence

# Derivation constants (documented): module/feature names produced only from
# real requirement categories, never invented text.
_DERIVED_MODULES_BY_CATEGORY = {
    "integration": "System Integrations",
    ("ai", "data"): "AI & Data",
}
_DERIVED_FEATURE_CATEGORIES = {
    ("ai", "data"): ["AI Automation", "Advanced Analytics"],
    ("security", "compliance"): ["Enterprise Compliance"],
}

_COMPLEXITY_RANGES = [
    (40, "very_high"),
    (25, "high"),
    (10, "medium"),
]
_DEFAULT_COMPLEXITY = "low"

_engine = PricingEngine()


def _requirement_count(intelligence: Optional[OpportunityIntelligence]) -> int:
    if not intelligence:
        return 0
    return len(intelligence.requirements_detail or [])


def _category_set(intelligence: Optional[OpportunityIntelligence]) -> set:
    if not intelligence:
        return set()
    return {r.category for r in intelligence.requirements_detail or []}


def resolve_complexity(user_input: CommercialUserInput, intelligence: Optional[OpportunityIntelligence]) -> tuple[str, str]:
    """Confirmed or derived complexity. Derived rule: from the number of
    requirements (40+/25+/10+ => very_high/high/medium), else low."""
    if user_input.complexity:
        return user_input.complexity, "user_input"
    count = _requirement_count(intelligence)
    for threshold, level in _COMPLEXITY_RANGES:
        if count >= threshold:
            return level, "derived_requirement_count"
    return _DEFAULT_COMPLEXITY, "derived_requirement_count"


def resolve_modules(
    user_input: CommercialUserInput, intelligence: Optional[OpportunityIntelligence], complexity: str
) -> tuple[list[dict], str]:
    """Modules for the pricing engine. User modules win; otherwise one module
    per present requirement category (traceable, low-bound estimate)."""
    basis = "user_provided"
    if user_input.modules:
        return [{"name": m} for m in user_input.modules if m and m.strip()], basis

    basis = "derived"
    cats = _category_set(intelligence)
    names: list[str] = []
    for cat in ("integration",):
        if cat in cats:
            names.append(_DERIVED_MODULES_BY_CATEGORY[cat])
    if cats & {"ai", "data"}:
        names.append(_DERIVED_MODULES_BY_CATEGORY[("ai", "data")])
    if not names:
        names.append("Core Platform")
    # Deterministic complexity scaling already happens inside PricingEngine
    # via COMPLEXITY_MULTIPLIER; keep the derived name set stable regardless
    # so the estimate is conservative.
    return [{"name": n} for n in names], basis


def resolve_features(
    user_input: CommercialUserInput, intelligence: Optional[OpportunityIntelligence]
) -> tuple[list[dict], str]:
    """Features for tier determination (PricingEngine keyword matching).
    Conservative: derived features only appear when the matching requirement
    category is actually present in the analysis."""
    if user_input.features:
        return [{"name": f} for f in user_input.features if f and f.strip()], "user_provided"

    cats = _category_set(intelligence)
    feature_names: list[str] = []
    for cats_group, names in _DERIVED_FEATURE_CATEGORIES.items():
        if cats & set(cats_group):
            feature_names.extend(names)
    return [{"name": n} for n in feature_names], "derived"


def estimate_cost(
    user_input: CommercialUserInput,
    intelligence: Optional[OpportunityIntelligence],
    config: Optional[CommercialConfig] = None,
) -> tuple[CostEstimate, CommercialInputsSummary]:
    """Compute the internal cost estimate. ``config`` is not used for cost but
    kept in the signature for future org cost-config extensions; cost math is
    always the PricingEngine's deterministic currency totals."""
    del config
    complexity, complexity_source = resolve_complexity(user_input, intelligence)
    modules, cost_basis = resolve_modules(user_input, intelligence, complexity)
    features, _ = resolve_features(user_input, intelligence)

    context = {
        "module_data": {"modules": modules},
        "feature_data": {"recommended_features": features},
        "industry_data": {"complexity": complexity},
    }
    pricing = _engine.run(context)

    one_time_cost = int(pricing.get("one_time_cost", 0))
    monthly_cost = int(pricing.get("monthly_cost", 0))
    base = one_time_cost + user_input.extra_costs
    contingency_cost = round(base * user_input.contingency_pct / 100)
    total_cost = int(base) + int(contingency_cost)

    cost = CostEstimate(
        currency=str(pricing.get("currency") or "INR"),
        one_time_cost=one_time_cost,
        monthly_cost=monthly_cost,
        extra_costs=user_input.extra_costs,
        contingency_pct=user_input.contingency_pct,
        contingency_cost=contingency_cost,
        total_cost=total_cost,
        total_effort_hours=int(pricing.get("total_effort_hours", 0)),
        effort_breakdown=pricing.get("effort_breakdown", {}),
        tier=pricing.get("pricing_tier", "basic"),
        tier_label=pricing.get("tier_label", "Basic"),
        basis=cost_basis,
    )

    inputs = CommercialInputsSummary(
        requirements_count=_requirement_count(intelligence),
        complexity=complexity,
        complexity_source=complexity_source,
        cost_basis=cost_basis,
        modules_count=len(modules),
        features_count=len(features),
        has_revenue=user_input.revenue is not None or bool(user_input.revenue_band),
        has_effort=user_input.effort_hours is not None,
        has_team=user_input.team_size is not None,
        has_timeline=user_input.timeline_days is not None,
        has_strategic_fit=user_input.strategic_fit is not None,
    )
    inputs.input_provided_count = sum(
        1
        for flag in (
            inputs.has_revenue,
            inputs.has_effort,
            inputs.has_team,
            inputs.has_timeline,
            inputs.has_strategic_fit,
            bool(user_input.modules) or bool(user_input.features),
            bool(user_input.complexity),
        )
        if flag
    )
    return cost, inputs