"""Phase 8: commercial intelligence & bid/no-bid analysis schemas.

This layer is a deterministic, explainable orchestration on top of the
existing pricing engine (``PricingEngine``) and the Phase 5 opportunity
intelligence — it does NOT re-implement pricing, risk or scoring. It computes
an internal cost estimate (never shown to clients), a revenue view, margin,
cost confidence, a weighted bid score and a bid/no-bid recommendation that is
explicitly labeled as an estimate.

Hard rules:
* No invented revenue/costs: revenue is either user-declared or a band that
  uses its *documented lower bound* as a conservative estimate.
* ``REVENUE_UNKNOWN`` when no revenue signal exists; margin is
  ``NOT_AVAILABLE`` in that case (never a fabricated number, never division
  by zero).
* The internal cost/profit/margin/rates are internal analysis — they must
  never leak into a published proposal or anonymous share link.
* Every number is an *estimate* and carries ``is_estimate=True``.
"""

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, model_validator

# Revenue bands. The engine only ever uses the documented ``floor`` (lower
# bound) as a conservative revenue value for margin math; the ceil is
# informational. ``under_25k`` has floor 0 => treated as unknown revenue.
RevenueBand = Literal[
    "under_25k",
    "25k_50k",
    "50k_100k",
    "100k_250k",
    "250k_500k",
    "500k_1m",
    "1m_plus",
]

REVENUE_BANDS: dict[str, dict[str, Any]] = {
    "under_25k": {"label": "Under ₹5 Lakhs", "floor": 0, "ceil": 500_000},
    "25k_50k": {"label": "₹5L–₹15L", "floor": 500_000, "ceil": 1_500_000},
    "50k_100k": {"label": "₹15L–₹30L", "floor": 1_500_000, "ceil": 3_000_000},
    "100k_250k": {"label": "₹30L–₹75L", "floor": 3_000_000, "ceil": 7_500_000},
    "250k_500k": {"label": "₹75L–₹1.5 Cr", "floor": 7_500_000, "ceil": 15_000_000},
    "500k_1m": {"label": "₹1.5 Cr–₹5 Cr", "floor": 15_000_000, "ceil": 50_000_000},
    "1m_plus": {"label": "₹5 Cr+", "floor": 50_000_000, "ceil": None},
}

ComplexityLevel = Literal["low", "medium", "high", "very_high"]
ConfidenceLevel = Literal["high", "medium", "low"]
RevenueStatus = Literal["known", "estimated", "unknown"]
MarginStatus = Literal["exact", "estimated", "not_available"]
BidRecommendation = Literal["bid", "conditional", "no_bid"]

# Default weights (weighted-scoring model). Documented here as the single
# source of truth so any custom config is a diff against this.
DEFAULT_COMMERCIAL_WEIGHTS: dict[str, float] = {
    "commercial_attractiveness": 0.25,
    "margin": 0.20,
    "delivery_feasibility": 0.15,
    "risk": 0.15,
    "completeness": 0.10,
    "strategic_fit": 0.10,
    "win_potential": 0.05,
}

DEFAULT_MARGIN_FLOOR_PCT: float = 15.0
DEFAULT_BID_THRESHOLD: float = 70.0
DEFAULT_NO_BID_THRESHOLD: float = 45.0


class CommercialConfig(BaseModel):
    """Serializable, versioned weight/threshold configuration. Each decision
    records the config version so re-analysis is reproducible."""

    weights: dict[str, float] = Field(default_factory=lambda: dict(DEFAULT_COMMERCIAL_WEIGHTS))
    margin_floor_pct: float = DEFAULT_MARGIN_FLOOR_PCT
    bid_threshold: float = DEFAULT_BID_THRESHOLD
    no_bid_threshold: float = DEFAULT_NO_BID_THRESHOLD
    version: int = 1

    @model_validator(mode="after")
    def _validate_weights(self) -> "CommercialConfig":
        if any(w < 0 for w in self.weights.values()):
            raise ValueError("weights must be non-negative")
        if self.no_bid_threshold >= self.bid_threshold:
            raise ValueError("no_bid_threshold must be below bid_threshold")
        total = sum(self.weights.values())
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"weights must sum to 1.0, got {total:.4f}")
        return self


class CommercialUserInput(BaseModel):
    """User-declared commercial inputs. Everything here is optional - the
    engine derives missing signals deterministically and labels them."""

    modules: list[str] = Field(default_factory=list, max_length=30)
    features: list[str] = Field(default_factory=list, max_length=30)
    complexity: Optional[ComplexityLevel] = None
    revenue: Optional[float] = Field(default=None, ge=0, le=1_000_000_000)
    revenue_band: Optional[RevenueBand] = None
    effort_hours: Optional[float] = Field(default=None, ge=0, le=1_000_000)
    team_size: Optional[int] = Field(default=None, ge=1, le=1000)
    timeline_days: Optional[int] = Field(default=None, ge=1, le=3650)
    extra_costs: float = Field(default=0, ge=0, le=1_000_000_000)
    contingency_pct: float = Field(default=0, ge=0, le=100)
    strategic_fit: Optional[int] = Field(default=None, ge=1, le=5)


class CommercialUpdateRequest(BaseModel):
    """PUT body: the user input to analyze + optional intelligence gates."""

    user_input: CommercialUserInput = Field(default_factory=CommercialUserInput)
    rfp_id: Optional[str] = None
    client_input: Optional[str] = Field(default=None, max_length=20000)


class CostEstimate(BaseModel):
    """Internal cost estimate from the existing PricingEngine (orchestrated,
    not re-implemented) plus user-declared extra costs/contingency."""

    currency: str = "INR"
    one_time_cost: int = 0
    monthly_cost: int = 0
    extra_costs: float = 0
    contingency_pct: float = 0
    contingency_cost: float = 0
    total_cost: int = 0
    total_effort_hours: int = 0
    effort_breakdown: dict[str, Any] = Field(default_factory=dict)
    tier: str = "basic"
    tier_label: str = "Basic"
    basis: Literal["user_provided", "derived"] = "derived"


class RevenueEstimate(BaseModel):
    status: RevenueStatus = "unknown"
    amount: Optional[float] = None
    band: Optional[str] = None
    band_label: str = ""
    lower_bound: Optional[float] = Field(default=None, description="Documented conservative floor used for margin math")
    source: str = ""
    currency: str = "INR"


class MarginEstimate(BaseModel):
    status: MarginStatus = "not_available"
    percentage: Optional[float] = None
    gross_profit: Optional[int] = None
    below_floor: bool = False
    floor_pct: float = DEFAULT_MARGIN_FLOOR_PCT
    reason: str = ""


class CommercialConfidence(BaseModel):
    cost_level: ConfidenceLevel = "low"
    cost_basis: str = "derived"
    revenue_level: ConfidenceLevel = "low"
    overall_level: ConfidenceLevel = "low"


class BidDimension(BaseModel):
    """One weighted scoring dimension with its human-readable explanation."""

    key: str
    name: str
    weight: float
    score: int
    max: int = 100
    explanation: str = ""
    source: str = ""


class BidDecision(BaseModel):
    recommendation: BidRecommendation = "no_bid"
    overall_score: float = 0.0
    dimensions: list[BidDimension] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    conditions: list[str] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)
    is_estimate: bool = True


class CommercialSnapshot(BaseModel):
    """Reproducibility snapshot: versions + a canonical input signature."""

    analysis_version: int = 1
    config_version: int = 1
    engine_version: str = "commercial-engine-1"
    pricing_version: str = "pricing-engine-1"
    input_signature: str = ""
    computed_at: str = ""


class CommercialInputsSummary(BaseModel):
    """What actually drove the analysis so the UI can show 'based on'."""

    requirements_count: int = 0
    complexity: str = "medium"
    complexity_source: str = "user_input"
    cost_basis: str = "derived"
    modules_count: int = 0
    features_count: int = 0
    has_revenue: bool = False
    has_effort: bool = False
    has_team: bool = False
    has_timeline: bool = False
    has_strategic_fit: bool = False
    input_provided_count: int = 0


class CommercialAnalysis(BaseModel):
    is_estimate: bool = True
    version: int = 1
    config: CommercialConfig = Field(default_factory=CommercialConfig)
    inputs: CommercialInputsSummary = Field(default_factory=CommercialInputsSummary)
    cost: CostEstimate = Field(default_factory=CostEstimate)
    revenue: RevenueEstimate = Field(default_factory=RevenueEstimate)
    margin: MarginEstimate = Field(default_factory=MarginEstimate)
    confidence: CommercialConfidence = Field(default_factory=CommercialConfidence)
    bid: BidDecision = Field(default_factory=BidDecision)
    snapshot: CommercialSnapshot = Field(default_factory=CommercialSnapshot)
    gaps: list[str] = Field(default_factory=list)


class CommercialReviewResponse(BaseModel):
    """Response for GET/PUT: the analysis + an echo of the stored input."""

    analysis: CommercialAnalysis
    user_input: CommercialUserInput
    saved: bool = False
    stored_at: str = ""