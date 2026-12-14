"""Phase 8: revenue resolution & margin math.

Rules (deterministic, no invented figures):
* Explicit user-declared revenue => ``REVENUE_KNOWN``, margin exact.
* Revenue band => ``REVENUE_ESTIMATED``; margin uses the *documented lower
  bound* of the band as a conservative estimate (never a midpoint guess).
  ``under_25k`` has a 0 floor so it is treated as unknown revenue.
* No signal => ``REVENUE_UNKNOWN`` and margin ``NOT_AVAILABLE`` (no division
  by zero, no fabricated number).
"""

from typing import Optional

from app.schemas.commercial import (
    REVENUE_BANDS,
    CommercialUserInput,
    MarginEstimate,
    RevenueEstimate,
)


def resolve_revenue(user_input: CommercialUserInput) -> RevenueEstimate:
    if user_input.revenue is not None and user_input.revenue > 0:
        return RevenueEstimate(
            status="known",
            amount=round(user_input.revenue, 2),
            band=None,
            band_label="",
            lower_bound=round(user_input.revenue, 2),
            source="user_input",
        )
    if user_input.revenue_band:
        band = REVENUE_BANDS[user_input.revenue_band]
        floor = band["floor"]
        if floor <= 0:
            return RevenueEstimate(
                status="unknown",
                amount=None,
                band=user_input.revenue_band,
                band_label=band["label"],
                lower_bound=None,
                source="revenue_band",
            )
        return RevenueEstimate(
            status="estimated",
            amount=float(floor),
            band=user_input.revenue_band,
            band_label=band["label"],
            lower_bound=float(floor),
            source="revenue_band_lower_bound",
        )
    return RevenueEstimate(status="unknown", amount=None, source="")


def compute_margin(
    revenue: RevenueEstimate,
    total_cost: int,
    floor_pct: float,
) -> MarginEstimate:
    if revenue.amount is None or total_cost <= 0:
        return MarginEstimate(
            status="not_available",
            percentage=None,
            gross_profit=None,
            below_floor=False,
            floor_pct=floor_pct,
            reason=(
                "Margin cannot be computed when revenue is unknown."
                if revenue.amount is None
                else "Cost could not be estimated."
            ),
        )
    gross_profit = int(round(revenue.amount - total_cost))
    percentage = round(gross_profit / revenue.amount * 100, 1)
    return MarginEstimate(
        status="exact" if revenue.status == "known" else "estimated",
        percentage=percentage,
        gross_profit=gross_profit,
        below_floor=percentage < floor_pct,
        floor_pct=floor_pct,
        reason="",
    )