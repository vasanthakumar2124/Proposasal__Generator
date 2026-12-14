"""Phase 8: weighted bid score + bid/no-bid recommendation.

Deterministic, explainable scoring across seven dimensions with documented
weights. Every dimension returns an integer 0-100 plus a human explanation so
a decision can always be traced back to the inputs that produced it.

Rules:
* Unknown revenue neutralizes attractiveness; unknown margin is never
  fabricated and cannot push a score up.
* A margin below the configured floor always blocks an unconditional "bid".
* Unknown revenue always downgrades "bid" to "conditional".
* The final number is an *estimate*, never a probability of winning.
"""

from typing import Optional

from app.schemas.commercial import (
    BidDecision,
    BidDimension,
    CommercialConfig,
    CommercialInputsSummary,
    CommercialUserInput,
    CostEstimate,
    MarginEstimate,
    RevenueEstimate,
)
from app.schemas.intelligence import OpportunityIntelligence


def _clamp(value: int, low: int = 0, high: int = 100) -> int:
    return max(low, min(high, value))


def _timeline_days_from_intelligence(intelligence: Optional[OpportunityIntelligence]) -> Optional[int]:
    if not intelligence:
        return None
    import datetime as _dt

    start = intelligence.timeline.project_start
    deadline = intelligence.timeline.rfp_deadline
    for raw in (start, deadline):
        if not raw:
            return None
    try:
        a = _dt.date.fromisoformat(str(start)[:10])
        b = _dt.date.fromisoformat(str(deadline)[:10])
        days = (b - a).days
        return days if days > 0 else None
    except ValueError:
        return None


def _dimension(name: str, key: str, weight: float, score: int, explanation: str, source: str) -> BidDimension:
    return BidDimension(key=key, name=name, weight=weight, score=score, explanation=explanation, source=source)


def compute_bid_decision(
    *,
    cost: CostEstimate,
    revenue: RevenueEstimate,
    margin: MarginEstimate,
    inputs: CommercialInputsSummary,
    user_input: CommercialUserInput,
    intelligence: Optional[OpportunityIntelligence],
    config: CommercialConfig,
) -> BidDecision:
    weights = config.weights
    dimensions: list[BidDimension] = []

    # 1. commercial_attractiveness
    if revenue.amount is not None:
        ratio = revenue.amount / max(cost.total_cost, 1)
        att_score = _clamp(round(ratio / 2 * 100))
        dimensions.append(
            _dimension(
                "Commercial attractiveness",
                "commercial_attractiveness",
                weights["commercial_attractiveness"],
                att_score,
                f"Declared {revenue.band_label or 'budget'} is {ratio:.2f}x the estimated internal cost (score scales to 100 at 2x).",
                "revenue_and_cost",
            )
        )
    else:
        dimensions.append(
            _dimension(
                "Commercial attractiveness",
                "commercial_attractiveness",
                weights["commercial_attractiveness"],
                50,
                "Revenue/budget is unknown - neutral score, no fabricated value.",
                "no_revenue",
            )
        )

    # 2. margin
    if margin.percentage is not None:
        margin_score = _clamp(round(margin.percentage / 30 * 100))
        extra = " below the floor" if margin.below_floor else ""
        dimensions.append(
            _dimension(
                "Margin",
                "margin",
                weights["margin"],
                margin_score,
                f"Estimated margin {margin.percentage}% of revenue{extra} (target for a full mark: 30%).",
                "cost_and_revenue",
            )
        )
    else:
        dimensions.append(
            _dimension(
                "Margin",
                "margin",
                weights["margin"],
                50,
                "Margin is not computable because revenue is unknown - neutral score, no fabricated number.",
                "no_margin",
            )
        )

    # 3. delivery_feasibility
    effort_hours = cost.total_effort_hours or 0
    team = user_input.team_size
    available_days = user_input.timeline_days or _timeline_days_from_intelligence(intelligence)
    feasibility_note = ""
    if team is None and effort_hours > 0:
        feasibility_note = " (1 FTE assumed because no team size was provided - an assumption, not a fact)"
    if available_days and effort_hours > 0:
        assumed_team = team or 1
        needed_days = max(effort_hours / (assumed_team * 8), 1)
        feasibility = available_days / needed_days
        feas_score = 100 if feasibility >= 2 else _clamp(round(100 * feasibility))
        dimensions.append(
            _dimension(
                "Delivery feasibility",
                "delivery_feasibility",
                weights["delivery_feasibility"],
                feas_score,
                f"{available_days} available days vs ~{round(needed_days)} estimated effort days at {assumed_team} FTE{feasibility_note}.",
                "timeline_and_effort",
            )
        )
    else:
        dimensions.append(
            _dimension(
                "Delivery feasibility",
                "delivery_feasibility",
                weights["delivery_feasibility"],
                50,
                "Timeline is unknown - feasibility is neutral pending a delivery date.",
                "no_timeline",
            )
        )

    # 4. risk (reuses the opportunity intelligence risk list - not re-scored)
    if intelligence is not None:
        risks = intelligence.risks or []
        high = sum(1 for r in risks if r.severity == "high")
        medium = sum(1 for r in risks if r.severity == "medium")
        low = sum(1 for r in risks if r.severity == "low")
        risk_score = _clamp(100 - high * 25 - medium * 10 - low * 5)
        dimensions.append(
            _dimension(
                "Risk",
                "risk",
                weights["risk"],
                risk_score,
                f"{len(risks)} opportunity risks identified ({high} high, {medium} medium, {low} low); score subtracts 25/10/5 each.",
                "opportunity_intelligence",
            )
        )
    else:
        dimensions.append(
            _dimension(
                "Risk",
                "risk",
                weights["risk"],
                50,
                "No opportunity intelligence available for this input - neutral score.",
                "no_intelligence",
            )
        )

    # 5. completeness
    completeness = _clamp(round(inputs.input_provided_count / 7 * 100))
    dimensions.append(
        _dimension(
            "Input completeness",
            "completeness",
            weights["completeness"],
            completeness,
            f"{inputs.input_provided_count} of 7 key commercial inputs provided (revenue, effort, team, timeline, strategic fit, scope modules/features, complexity).",
            "user_inputs",
        )
    )

    # 6. strategic_fit
    if user_input.strategic_fit is not None:
        fit_score = user_input.strategic_fit * 20
        dimensions.append(
            _dimension(
                "Strategic fit",
                "strategic_fit",
                weights["strategic_fit"],
                fit_score,
                f"User-rated strategic fit {user_input.strategic_fit}/5 ({fit_score}/100).",
                "user_input",
            )
        )
    else:
        dimensions.append(
            _dimension(
                "Strategic fit",
                "strategic_fit",
                weights["strategic_fit"],
                50,
                "No strategic fit rating provided - neutral score.",
                "no_rating",
            )
        )

    # 7. win_potential (orchestrates the existing readiness heuristic)
    if intelligence is not None:
        raw = getattr(intelligence.score, "overall", 0) or 0
        win_score = _clamp(int(raw))
        dimensions.append(
            _dimension(
                "Win potential",
                "win_potential",
                weights["win_potential"],
                win_score,
                f"Reuses the opportunity readiness heuristic score ({win_score}/100) - not a probability of winning.",
                "opportunity_intelligence",
            )
        )
    else:
        dimensions.append(
            _dimension(
                "Win potential",
                "win_potential",
                weights["win_potential"],
                50,
                "No opportunity score available - neutral score.",
                "no_intelligence",
            )
        )

    overall = round(sum(d.weight * d.score for d in dimensions), 1)

    revenue_known = revenue.status in ("known", "estimated")
    conditions: list[str] = []
    blockers: list[str] = []

    if not revenue_known:
        conditions.append("Revenue/budget is unknown - confirm the client budget before any final pricing.")
    if margin.status != "not_available" and margin.below_floor:
        blockers.append(
            f"Estimated margin {margin.percentage}% is below the {config.margin_floor_pct:.0f}% floor."
        )

    if overall >= config.bid_threshold:
        level = "bid"
    elif overall >= config.no_bid_threshold:
        level = "conditional"
    else:
        level = "no_bid"

    if (not revenue_known) or blockers:
        if level == "bid":
            level = "conditional"

    top = sorted(dimensions, key=lambda d: d.weight * d.score, reverse=True)[:3]
    reasons = [f"{d.name}: {d.score}/100" for d in top]
    lead = {
        "bid": "Bid - the weighted score clears the bid threshold.",
        "conditional": "Conditional - proceed only after addressing the conditions/blockers listed.",
        "no_bid": "No-bid - the weighted score is below the no-bid threshold.",
    }[level]
    if blockers:
        lead = f"Internal review recommended as {level} with blockers to resolve before deciding."

    return BidDecision(
        recommendation=level,
        overall_score=overall,
        dimensions=dimensions,
        reasons=[lead, *reasons],
        conditions=conditions,
        blockers=blockers,
        is_estimate=True,
    )