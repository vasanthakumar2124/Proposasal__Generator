"""Phase 5: RFP & requirement intelligence schemas.

A structured understanding of an opportunity produced BEFORE proposal
generation. These models layer over the existing extraction + compliance
matrix rather than replacing them:

* ``RequirementIntelligence`` enriches each extracted requirement with
  category, priority, confidence, status, source traceability, evidence and
  duplicate hints.
* ``OpportunityIntelligence`` is the full analysis: compliance intelligence,
  evaluation criteria, gaps, conflicts, risks, constraints, deliverables,
  timeline, win strategy, knowledge grounding, a heuristic readiness score and
  the generation gate.

Everything here is deterministic and source-supported. The engine never
invents page numbers, RFP references, evaluation weights, budgets or
competitor facts.
"""

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

# Source types: where a piece of intelligence came from.
SourceType = Literal["rfp", "user_input", "ai_inference", "knowledge_base", "past_proposal"]

# Confidence levels the UI shows (high/medium/low) plus the basis that
# produced the level (explicit / inferred / uncertain) so AI inference is
# never presented as a client-confirmed fact.
ConfidenceLevel = Literal["high", "medium", "low"]
ConfidenceBasis = Literal["explicit", "inferred", "uncertain"]

# Requirement priority: mandatory is reserved for "shall/must/required/mandatory".
RequirementPriority = Literal["mandatory", "high", "medium", "low"]

# Requirement status mirrors the existing compliance terminology
# (covered/partial/not_covered) and extends it with the review states.
RequirementStatus = Literal[
    "identified",
    "covered",
    "partially_covered",
    "not_covered",
    "needs_clarification",
    "conflict",
]

# Canonical display labels for the requirement taxonomy. Existing extraction
# categories (functional, security, performance, integration, compliance,
# support, deliverable) are kept as the canonical values and extended with the
# broader intelligence taxonomy. ``CATEGORY_LABELS`` maps both onto human
# readable uppercase names.
REQUIREMENT_CATEGORIES = {
    "business", "functional", "non_functional", "technical", "security",
    "compliance", "integration", "data", "ux", "delivery", "support",
    "pricing", "legal", "submission",
}

CATEGORY_LABELS: dict[str, str] = {
    "business": "Business",
    "functional": "Functional",
    "non_functional": "Non-Functional",
    "technical": "Technical",
    "security": "Security",
    "compliance": "Compliance",
    "integration": "Integration",
    "data": "Data",
    "ux": "UX",
    "delivery": "Delivery",
    "support": "Support",
    "pricing": "Pricing",
    "legal": "Legal",
    "submission": "Submission",
}

RISK_CATEGORIES = {
    "scope", "technical", "timeline", "resource", "compliance",
    "security", "integration", "commercial",
}

CONSTRAINT_TYPES = {
    "technology", "deployment", "timeline", "budget", "geographic",
    "security", "certification", "vendor", "submission_format",
    "page_limit", "deadline", "other",
}

CONFLICT_RESOLUTION_STATES = {"open", "resolved", "accepted", "rejected"}


class RequirementConflict(BaseModel):
    """A requirement-level conflict surfaced to the user. Conflicts are never
    auto-resolved - the review UI offers resolve / keep-open / accept."""

    conflict_type: str
    source_a: str
    source_b: str
    description: str
    severity: Literal["high", "medium", "low"] = "medium"
    requirement_a: Optional[str] = None
    requirement_b: Optional[str] = None
    # "unresolved" kept as a legacy alias for backward compatibility.
    resolution_status: Literal[
        "open", "resolved", "accepted", "rejected", "unresolved"
    ] = "open"


class SourceReference(BaseModel):
    """Traceability for a piece of intelligence. Page/section/reference are
    only populated when the parser actually found them - never invented."""

    source_type: SourceType = "ai_inference"
    source_document_id: Optional[str] = None
    page: Optional[int] = None
    section: Optional[str] = None
    reference: Optional[str] = None
    label: str = ""


class DuplicateHint(BaseModel):
    """A semantically similar requirement pair. The system flags duplicates but
    never auto-merges when uncertain - both are preserved with full source
    traceability."""

    requirement_id: str
    similarity: float
    reason: str
    sources: list[str] = Field(default_factory=list)


class RequirementIntelligence(BaseModel):
    """The strongly typed requirement representation used across the
    intelligence pipeline (RFP path)."""

    id: str
    title: str = ""
    description: str
    category: str = "functional"
    priority: RequirementPriority = "medium"
    mandatory: bool = False
    status: RequirementStatus = "identified"
    confidence: ConfidenceLevel = "medium"
    confidence_basis: ConfidenceBasis = "inferred"
    source: SourceReference = Field(default_factory=SourceReference)
    source_reference: str = ""
    dependencies: list[str] = Field(default_factory=list)
    evidence: str = "pending"
    evidence_status: Literal["pending", "referenced"] = "pending"
    proposal_section: Optional[str] = None
    related_risks: list[str] = Field(default_factory=list)
    possible_duplicate: Optional[DuplicateHint] = None
    notes: str = ""


class ComplianceIntelligence(BaseModel):
    """Compliance coverage with the evidence traceability the final proposal
    will answer ("where did we address this requirement?")."""

    requirement_id: str
    requirement: str = ""
    proposal_response: str = ""
    coverage: Literal["covered", "partial", "not_covered"] = "not_covered"
    evidence: str = "pending"
    gap: str = ""
    risk: str = ""
    status: RequirementStatus = "identified"
    proposal_section: Optional[str] = None
    proposal_content_reference: Optional[str] = None


class InformationGap(BaseModel):
    """Missing information required (or nice-to-have) for a strong proposal."""

    id: str
    kind: Literal["required", "nice_to_have"] = "required"
    field: str
    description: str
    priority: Literal["high", "medium", "low"] = "medium"
    status: Literal["open", "answered", "known", "dismissed"] = "open"
    related_requirement: Optional[str] = None


class EvaluationCriterion(BaseModel):
    """A scoring criterion from the RFP. Weight is only populated when the RFP
    actually states it; otherwise it stays None (unknown)."""

    criterion: str
    weight: Optional[str] = None
    description: str = ""
    evidence_required: list[str] = Field(default_factory=list)
    proposal_implication: str = ""


class RiskIntelligence(BaseModel):
    """A proposal risk. Severity/probability/impact/mitigation are heuristic
    but derived from source-supported signals - never overstated."""

    id: str
    title: str
    description: str
    category: Literal[
        "scope", "technical", "timeline", "resource", "compliance",
        "security", "integration", "commercial",
    ] = "scope"
    severity: Literal["high", "medium", "low"] = "medium"
    probability: Literal["high", "medium", "low", "unknown"] = "medium"
    impact: Optional[str] = None
    mitigation: str = ""
    source: SourceReference = Field(default_factory=SourceReference)


class ConstraintIntelligence(BaseModel):
    """A constraint found in the RFP (never invented)."""

    id: str
    type: Literal[
        "technology", "deployment", "timeline", "budget", "geographic",
        "security", "certification", "vendor", "submission_format",
        "page_limit", "deadline", "other",
    ] = "other"
    description: str
    source: SourceReference = Field(default_factory=SourceReference)


class DeliverableIntelligence(BaseModel):
    """A deliverable the RFP asks for."""

    id: str
    deliverable: str
    description: str = ""
    deadline: Optional[str] = None
    dependencies: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)
    source: SourceReference = Field(default_factory=SourceReference)


class TimelineIntelligence(BaseModel):
    """Extracted dates. Anything not present in the RFP stays None/empty - the
    engine never invents dates."""

    rfp_deadline: Optional[str] = None
    project_start: Optional[str] = None
    milestones: list[str] = Field(default_factory=list)
    delivery_dates: list[str] = Field(default_factory=list)
    implementation_phases: list[str] = Field(default_factory=list)
    evaluation_dates: list[str] = Field(default_factory=list)


class WinTheme(BaseModel):
    theme: str
    description: str = ""
    supporting_evidence: list[SourceReference] = Field(default_factory=list)


class PastWinEvidence(BaseModel):
    id: str
    title: str
    relevance: str = ""
    source: SourceReference = Field(default_factory=SourceReference)


class WinStrategy(BaseModel):
    """Structured opportunity strategy. No fabricated competitor claims -
    competitive positioning only reflects source-supported signals."""

    win_themes: list[WinTheme] = Field(default_factory=list)
    differentiators: list[str] = Field(default_factory=list)
    evaluation_priorities: list[str] = Field(default_factory=list)
    proof_points: list[str] = Field(default_factory=list)
    past_win_evidence: list[PastWinEvidence] = Field(default_factory=list)
    risk_mitigation: list[str] = Field(default_factory=list)
    client_priorities: list[str] = Field(default_factory=list)
    competitive_positioning: list[str] = Field(default_factory=list)


class ScoreDimension(BaseModel):
    name: str
    score: int
    max: int = 100
    label: str = ""


class IntelligenceScore(BaseModel):
    """Heuristic opportunity-readiness score. Explicitly labeled heuristic so
    it is never mistaken for a probability of winning."""

    dimensions: list[ScoreDimension] = Field(default_factory=list)
    overall: int = 0
    label: str = ""
    is_heuristic: bool = True
    explanation: str = ""


class GenerationReadiness(BaseModel):
    """The generation gate: blocks only when genuinely critical."""

    state: Literal["ready", "ready_with_warnings", "blocked"] = "ready_with_warnings"
    score: int = 0
    reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    blocking: list[str] = Field(default_factory=list)


class KnowledgeContext(BaseModel):
    """Retrieval metadata so the intelligence can say 'this is supported by'
    without hallucinating sources. Never exposes internal vector ids."""

    knowledge_base: list[str] = Field(default_factory=list)
    case_studies: list[dict[str, Any]] = Field(default_factory=list)
    past_wins: list[dict[str, Any]] = Field(default_factory=list)
    retrieval_metadata: list[dict[str, Any]] = Field(default_factory=list)


class OpportunityIntelligence(BaseModel):
    """The complete RFP/requirement intelligence result - the structured
    understanding of the opportunity before proposal generation."""

    source: Literal["manual", "rfp"]
    project_id: Optional[str] = None
    rfp_id: Optional[str] = None
    filename: str = ""
    requirements_detail: list[RequirementIntelligence] = Field(default_factory=list)
    compliance: list[ComplianceIntelligence] = Field(default_factory=list)
    compliance_summary: dict[str, Any] = Field(default_factory=dict)
    evaluation_criteria: list[EvaluationCriterion] = Field(default_factory=list)
    gaps: list[InformationGap] = Field(default_factory=list)
    conflicts: list[Any] = Field(default_factory=list)
    risks: list[RiskIntelligence] = Field(default_factory=list)
    constraints: list[ConstraintIntelligence] = Field(default_factory=list)
    deliverables: list[DeliverableIntelligence] = Field(default_factory=list)
    timeline: TimelineIntelligence = Field(default_factory=TimelineIntelligence)
    win_strategy: WinStrategy = Field(default_factory=WinStrategy)
    knowledge_context: KnowledgeContext = Field(default_factory=KnowledgeContext)
    score: IntelligenceScore = Field(default_factory=IntelligenceScore)
    readiness: GenerationReadiness = Field(default_factory=GenerationReadiness)
    analysis_version: int = 1
    user_decisions: dict[str, Any] = Field(default_factory=dict)
    updated_at: Optional[str] = None
    source_references: list[SourceReference] = Field(default_factory=list)
