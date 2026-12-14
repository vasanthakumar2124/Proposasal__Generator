"""Typed schemas for tenant analytics responses."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class DateRange(BaseModel):
    """Optional date range filter."""
    start: Optional[datetime] = None
    end: Optional[datetime] = None


class ProposalValueStats(BaseModel):
    """Aggregated proposal value metrics."""
    total_proposals: int = 0
    won_proposals: int = 0
    lost_proposals: int = 0
    no_decision_proposals: int = 0
    pending_proposals: int = 0
    win_rate: float = 0.0
    total_value: Optional[float] = None
    average_value: Optional[float] = None


class ProposalStatusBreakdown(BaseModel):
    """Proposals grouped by status."""
    status: str
    count: int
    percentage: float = 0.0


class ProposalActivityPoint(BaseModel):
    """A single data point for time-series charts."""
    date: str
    count: int


class OutcomeBreakdown(BaseModel):
    """Outcome aggregation."""
    won: int = 0
    lost: int = 0
    no_decision: int = 0
    pending: int = 0
    win_rate: float = 0.0
    by_client: list[dict] = Field(default_factory=list)
    by_industry: list[dict] = Field(default_factory=list)


class BidNoBidSummary(BaseModel):
    """Commercial intelligence bid recommendation summary."""
    bid: int = 0
    conditional: int = 0
    no_bid: int = 0
    total_score: float = 0.0
    average_score: float = 0.0
    average_margin_pct: Optional[float] = None


class GenerationStats(BaseModel):
    """Proposal generation statistics."""
    total_generated: int = 0
    successful: int = 0
    failed: int = 0
    success_rate: float = 0.0
    total_llm_calls: int = 0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost: float = 0.0


class UsageMetrics(BaseModel):
    """Current period usage vs plan limits."""
    plan: str = "free"
    proposals_used: int = 0
    proposals_limit: int = 3
    proposals_remaining: int = 3
    usage_percentage: float = 0.0
    llm_calls: int = 0
    total_tokens: int = 0
    total_cost: float = 0.0
    period: str = ""


class RecentActivity(BaseModel):
    """A recent proposal activity item."""
    id: str
    title: str
    status: str
    created_at: Optional[str] = None
    outcome: Optional[str] = None


class AnalyticsOverview(BaseModel):
    """Complete analytics overview response."""
    stats: ProposalValueStats = Field(default_factory=ProposalValueStats)
    proposals_by_status: list[ProposalStatusBreakdown] = Field(default_factory=list)
    outcome: OutcomeBreakdown = Field(default_factory=OutcomeBreakdown)
    proposals_over_time: list[ProposalActivityPoint] = Field(default_factory=list)
    bid_no_bid: BidNoBidSummary = Field(default_factory=BidNoBidSummary)
    generation: GenerationStats = Field(default_factory=GenerationStats)
    usage: UsageMetrics = Field(default_factory=UsageMetrics)
    recent_proposals: list[RecentActivity] = Field(default_factory=list)
    date_range: Optional[DateRange] = None
    timestamp: str = ""
