"""Phase 8: commercial intelligence engine.

Deterministic orchestration entry point. Takes the user-declared commercial
input plus the existing opportunity intelligence (optional) and produces the
full ``CommercialAnalysis``: cost estimate (via the existing PricingEngine),
revenue view, margin, confidence, weighted bid score and decision, plus a
reproducibility snapshot.

The engine is a pure function of its inputs - no randomness, no LLM, no
external state. Every number is labeled an estimate.
"""

from typing import Optional

from app.commercial.bid import compute_bid_decision
from app.commercial.config import load_config
from app.commercial.confidence import compute_confidence
from app.commercial.cost import estimate_cost
from app.commercial.revenue import compute_margin, resolve_revenue
from app.commercial.snapshot import make_snapshot
from app.schemas.commercial import (
    CommercialAnalysis,
    CommercialUserInput,
)
from app.schemas.intelligence import OpportunityIntelligence


def run_commercial_analysis(
    *,
    user_input: Optional[CommercialUserInput] = None,
    intelligence: Optional[OpportunityIntelligence] = None,
    config: Optional[dict] = None,
) -> CommercialAnalysis:
    user_input = user_input or CommercialUserInput()
    cfg = load_config(config)

    cost, inputs = estimate_cost(user_input, intelligence)
    revenue = resolve_revenue(user_input)
    margin = compute_margin(revenue, cost.total_cost, floor_pct=cfg.margin_floor_pct)
    confidence = compute_confidence(
        cost_basis=inputs.cost_basis,
        explicit_inputs=user_input.effort_hours is not None,
        requirement_count=inputs.requirements_count,
        revenue=revenue,
    )
    bid = compute_bid_decision(
        cost=cost,
        revenue=revenue,
        margin=margin,
        inputs=inputs,
        user_input=user_input,
        intelligence=intelligence,
        config=cfg,
    )

    gaps: list[str] = []
    if revenue.status == "unknown":
        gaps.append("No revenue or budget signal was provided.")
    if not inputs.has_timeline:
        gaps.append("No delivery timeline provided.")
    if not inputs.has_effort and not user_input.modules:
        gaps.append("No user scope (modules/effort) provided - cost is a low-bound derived estimate.")

    snapshot = make_snapshot(user_input=user_input.model_dump(), config_version=cfg.version)

    return CommercialAnalysis(
        config=cfg,
        inputs=inputs,
        cost=cost,
        revenue=revenue,
        margin=margin,
        confidence=confidence,
        bid=bid,
        snapshot=snapshot,
        gaps=gaps,
    )