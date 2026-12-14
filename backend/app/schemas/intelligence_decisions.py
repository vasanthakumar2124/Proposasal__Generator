"""Phase 6: intelligence review decisions.

A user review decision is a durable, tenant-scoped fact over the intelligence
analysis (e.g. "this gap is dismissed", "this conflict is resolved"). Decisions
are NOT edits to the source RFP extraction - they are review intent persisted
separately and re-applied deterministically on every re-analysis.

Decision types follow the project's existing engine terminology instead of
inventing new vocabulary:

* ``GAP_DISMISSED``      -> engine ``dismissed_gap_ids``
* ``GAP_MARKED_KNOWN``   -> engine ``known_gap_ids``
* ``GAP_ANSWERED``       -> engine gap ``answers`` (value carries the answer)
* ``CONFLICT_RESOLVED``  -> engine ``resolved_conflict_ids``
* ``CONFLICT_ACCEPTED``  -> engine ``accepted_conflict_ids``
* ``CONFLICT_REJECTED``  -> engine ``rejected_conflict_ids``

Requirement accept/reject and AI-suggestion accept/reject are intentionally
NOT separate types here: the engine expresses those through the conflict
accepted/rejected states, and inventing extra types with no engine behavior
would create dead storage.
"""

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from app.schemas.generation_context import MissingInfoQuestion
from app.schemas.intelligence import GenerationReadiness, OpportunityIntelligence

IntelligenceDecisionType = Literal[
    "GAP_DISMISSED",
    "GAP_MARKED_KNOWN",
    "GAP_ANSWERED",
    "CONFLICT_RESOLVED",
    "CONFLICT_ACCEPTED",
    "CONFLICT_REJECTED",
]

DecisionSource = Literal["rfp", "manual"]

MAX_DECISIONS_PER_BATCH = 100


class IntelligenceDecisionCreate(BaseModel):
    """A single decision the client wants to persist (batch-able)."""

    decision_type: IntelligenceDecisionType
    target_id: str = Field(..., min_length=1, max_length=200)
    # Free-form payload - for GAP_ANSWERED expect {"answer": "..."}; other
    # types may keep it empty. Never trusted for tenant scoping.
    value: dict[str, Any] = Field(default_factory=dict)
    reason: str = Field(default="", max_length=2000)


class IntelligenceDecisionsBatchRequest(BaseModel):
    """Batch-save decisions for a project (and, when RFP-sourced, an RFP).

    ``source=manual`` decisions have no persisted source document, so the
    client must resubmit the analyzed ``client_input`` - the server re-runs the
    deterministic analysis to validate targets and report honest readiness
    before/after."""

    source: DecisionSource = "rfp"
    rfp_id: Optional[str] = None
    client_input: Optional[str] = Field(default=None, max_length=20000)
    decisions: list[IntelligenceDecisionCreate] = Field(
        ..., min_length=1, max_length=MAX_DECISIONS_PER_BATCH
    )

    @model_validator(mode="after")
    def _require_input_for_manual(self) -> "IntelligenceDecisionsBatchRequest":
        if self.source == "manual" and not (self.client_input or "").strip():
            raise ValueError("client_input is required when source is 'manual'")
        return self


class IntelligenceDecisionRecord(BaseModel):
    """A persisted decision. Idempotency key is the semantic identity
    (organization + project + rfp + decision_type + target_id), so re-saving
    the same decision updates it instead of duplicating. Audit fields are only
    meaningful to members of the tenant that owns the row."""

    id: str
    organization_id: str
    project_id: str
    rfp_id: Optional[str] = None
    user_id: str
    source: DecisionSource = "rfp"
    decision_type: IntelligenceDecisionType
    target_id: str
    value: dict[str, Any] = Field(default_factory=dict)
    reason: str = ""
    created_by: str = ""
    created_at: str = ""
    updated_by: str = ""
    updated_at: str = ""


class IntelligenceReviewResponse(BaseModel):
    """The full review payload for the future dashboard: current intelligence
    (decision-applied), the persisted decisions, review questions, and the
    readiness before/after so the UI can show the effect of a decision."""

    intelligence: OpportunityIntelligence
    decisions: list[IntelligenceDecisionRecord] = Field(default_factory=list)
    questions: list[MissingInfoQuestion] = Field(default_factory=list)
    readiness_before: GenerationReadiness = Field(default_factory=GenerationReadiness)
    readiness_after: GenerationReadiness = Field(default_factory=GenerationReadiness)