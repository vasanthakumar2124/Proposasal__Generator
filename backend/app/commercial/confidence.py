"""Phase 8: confidence in the commercial numbers.

Deterministic rules only. High confidence requires explicit inputs; anything
derived from requirements is medium/low; unknown revenue always drags overall
confidence to low so the UI never implies certainty about an estimate.
"""

from app.schemas.commercial import CommercialConfidence, RevenueEstimate

_RANK = {"high": 3, "medium": 2, "low": 1}
_LEVEL = {3: "high", 2: "medium", 1: "low"}


def _cost_level(cost_basis: str, explicit_inputs: bool, requirement_count: int) -> str:
    if cost_basis == "user_provided" or explicit_inputs:
        return "high"
    if requirement_count >= 3:
        return "medium"
    return "low"


def compute_confidence(
    *,
    cost_basis: str,
    explicit_inputs: bool,
    requirement_count: int,
    revenue: RevenueEstimate,
) -> CommercialConfidence:
    cost_level = _cost_level(cost_basis, explicit_inputs, requirement_count)
    if revenue.status == "known":
        revenue_level = "high"
    elif revenue.status == "estimated":
        revenue_level = "medium"
    else:
        revenue_level = "low"
    overall = _LEVEL[min(_RANK[cost_level], _RANK[revenue_level])]
    return CommercialConfidence(
        cost_level=cost_level,
        cost_basis=cost_basis,
        revenue_level=revenue_level,
        overall_level=overall,
    )