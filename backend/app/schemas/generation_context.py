"""Phase 4: unified proposal-generation context schemas.

Both input paths (manual requirements, RFP document) normalize into a
``NormalizedGenerationContext`` that feeds the existing LangGraph workflow. The
intelligence layer (requirement validation, conflict detection, missing-info
questions) is exposed as structured analysis responses that the frontend review
step consumes before hand-off to the existing generation pipeline.
"""

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.intelligence import (
    ConstraintIntelligence,
    DeliverableIntelligence,
    EvaluationCriterion,
    GenerationReadiness,
    InformationGap,
    IntelligenceScore,
    OpportunityIntelligence,
    RequirementConflict,
    RequirementIntelligence,
    RiskIntelligence,
    SourceReference,
    TimelineIntelligence,
    WinStrategy,
)

SourceType = Literal["user_input", "rfp", "knowledge_base", "past_proposal", "ai_inference"]
ConfidenceLevel = Literal["explicit", "inferred", "missing", "conflicting"]


class RequirementTrace(BaseModel):
    field: str
    value: Any = None
    source: SourceType = "user_input"
    confidence: ConfidenceLevel = "inferred"
    note: str = ""


class MissingInfoQuestion(BaseModel):
    id: str
    field: str
    question: str
    reason: str
    priority: Literal["high", "medium", "low"] = "medium"
    # Phase 5: tie the question to a requirement and track its review status so
    # the intelligence dashboard can show answered/dismissed questions.
    related_requirement: Optional[str] = None
    status: Literal["open", "answered", "dismissed"] = "open"


class ConfidenceSummary(BaseModel):
    explicit: int = 0
    inferred: int = 0
    missing: int = 0
    conflicting: int = 0
    total: int = 0


class NormalizedGenerationContext(BaseModel):
    """The single common context both paths produce. Wheels the existing
    graph: ``requirements`` is in the exact shape ``RequirementAgent`` outputs,
    ``client_input`` is canonical prose the graph can re-read, and the
    intelligence fields are persisted for traceability."""

    source: Literal["manual", "rfp"]
    client_input: str
    requirements: dict[str, Any]
    domain: Optional[str] = None
    project_type: Optional[str] = None
    project_id: Optional[str] = None
    rfp_id: Optional[str] = None
    client_id: Optional[str] = None
    traceability: list[RequirementTrace] = Field(default_factory=list)
    conflicts: list[RequirementConflict] = Field(default_factory=list)
    missing_information: list[MissingInfoQuestion] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    # Phase 5: the intelligence layer rides on the SAME normalized context (no
    # V2 model). These fields are populated by the requirement-intelligence
    # engine and consumed by the intelligence dashboard + readiness gate.
    requirements_detail: list[RequirementIntelligence] = Field(default_factory=list)
    gaps: list[InformationGap] = Field(default_factory=list)
    risks: list[RiskIntelligence] = Field(default_factory=list)
    evaluation_criteria: list[EvaluationCriterion] = Field(default_factory=list)
    constraints: list[ConstraintIntelligence] = Field(default_factory=list)
    deliverables: list[DeliverableIntelligence] = Field(default_factory=list)
    timeline: TimelineIntelligence = Field(default_factory=TimelineIntelligence)
    win_strategy: WinStrategy = Field(default_factory=WinStrategy)
    knowledge_context: dict[str, Any] = Field(default_factory=dict)
    intelligence_score: IntelligenceScore = Field(default_factory=IntelligenceScore)
    readiness: GenerationReadiness = Field(default_factory=GenerationReadiness)
    analysis_version: int = 1
    source_references: list[SourceReference] = Field(default_factory=list)
    updated_at: Optional[str] = None


class RequirementAnalysisRequest(BaseModel):
    client_input: str = Field(..., min_length=1, max_length=20000)
    domain: Optional[str] = None
    project_type: Optional[str] = None
    project_id: Optional[str] = None


class RequirementAnalysisResponse(BaseModel):
    source: Literal["manual"] = "manual"
    requirements: dict[str, Any]
    domain: Optional[str] = None
    project_type: Optional[str] = None
    traceability: list[RequirementTrace]
    conflicts: list[RequirementConflict]
    missing_information: list[MissingInfoQuestion]
    confidence_summary: ConfidenceSummary
    recommendations: list[str]
    normalized_context: NormalizedGenerationContext
    intelligence: Optional[OpportunityIntelligence] = None


class AnalyzeRfpRequest(BaseModel):
    rfp_id: Optional[str] = None


class RfpAnalysisResponse(BaseModel):
    source: Literal["rfp"] = "rfp"
    rfp_id: str
    project_id: str
    filename: str
    requirements: dict[str, Any]
    extraction: dict[str, Any]
    compliance_matrix: dict[str, Any]
    traceability: list[RequirementTrace]
    conflicts: list[RequirementConflict]
    missing_information: list[MissingInfoQuestion]
    confidence_summary: ConfidenceSummary
    recommendations: list[str]
    normalized_context: NormalizedGenerationContext
    intelligence: Optional[OpportunityIntelligence] = None


class RfpAnalysisUpdateRequest(BaseModel):
    """User review decisions over an RFP analysis. These are persisted on the
    RFP document so the analysis survives page refresh and re-analysis keeps
    the user's intent (readiness recalculated deterministically)."""

    dismissed_gap_ids: list[str] = Field(default_factory=list)
    resolved_conflict_ids: list[str] = Field(default_factory=list)
    accepted_conflict_ids: list[str] = Field(default_factory=list)
    answered_questions: dict[str, str] = Field(default_factory=dict)