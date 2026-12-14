"""Orchestrator: assembles the full ``OpportunityIntelligence`` analysis.

Both paths - manual requirements and extracted RFP - funnel through the same
deterministic stages. The RFP path merges the extraction + compliance matrix
into strongly typed requirements, then all analyzers run. The manual path works
off the raw requirements dict.

No stage invents facts: weights, references, deadlines and competitor claims
only appear when a source actually provides them."""

from typing import Any, Optional

from app.schemas.intelligence import OpportunityIntelligence

from app.intelligence.extract import (
    analyze_constraints,
    analyze_deliverables,
    analyze_timeline,
    build_compliance_intelligence,
    extract_evaluation_criteria,
)
from app.intelligence.gaps import analyze_gaps
from app.intelligence.requirements import (
    build_requirement_intelligence,
    detect_duplicates,
    find_intelligence_conflicts,
)
from app.intelligence.risks import analyze_risks
from app.intelligence.scores import score_opportunity
from app.intelligence.win_strategy import build_knowledge_context, build_win_strategy


def build_opportunity_intelligence(
    *,
    source: str,
    extraction: Optional[dict] = None,
    compliance_matrix: Optional[dict] = None,
    requirements: Optional[dict] = None,
    answers: Optional[dict] = None,
    decisions: Optional[dict] = None,
    project_id: Optional[str] = None,
    rfp_id: Optional[str] = None,
    filename: str = "",
    source_document_id: Optional[str] = None,
    knowledge: Optional[dict] = None,
) -> OpportunityIntelligence:
    """Run the full intelligence pipeline. ``source`` is 'rfp' or 'manual'.

    RFP path: extraction + compliance matrix -> rich requirements -> all
    analyzers. Manual path: the requirements dict drives gap/budget analysis.
    ``decisions`` carries user review intent (dismissed gaps, resolved
    conflicts) so re-analysis keeps prior decisions.
    """
    decisions = decisions or {}
    answers = answers or {}
    extraction = extraction or {}
    compliance_matrix = compliance_matrix or {}
    requirements = requirements or {}
    knowledge = knowledge or {}

    if source == "rfp":
        requirements_detail = build_requirement_intelligence(
            extraction,
            compliance_matrix,
            source_document_id=source_document_id,
        )
    else:
        manual_detail = requirements.get("requirements_detail") or []
        requirements_detail = (
            [r for r in manual_detail if r]
            if manual_detail
            else build_manual_requirements_intelligence(requirements)
        )

    requirements_detail = detect_duplicates(requirements_detail)

    compliance, compliance_summary = build_compliance_intelligence(
        requirements_detail, compliance_matrix
    )
    evaluation_criteria = extract_evaluation_criteria(extraction)
    gaps = analyze_gaps(
        requirements,
        extraction=extraction if source == "rfp" else None,
        requirements_detail=requirements_detail,
        answers=answers,
        decisions=decisions,
    )
    conflicts = (
        find_intelligence_conflicts(extraction, compliance_matrix, requirements_detail)
        if source == "rfp" else _manual_conflicts(requirements_detail)
    )
    conflicts = _apply_conflict_decisions(conflicts, decisions)
    risks = analyze_risks(
        requirements_detail,
        conflicts,
        compliance,
        gaps,
        extraction,
        source_document_id=source_document_id,
    )
    constraints = analyze_constraints(extraction, source_document_id=source_document_id)
    deliverables = analyze_deliverables(extraction, source_document_id=source_document_id)
    timeline = analyze_timeline(extraction)

    knowledge_context = build_knowledge_context(
        past_wins=knowledge.get("past_wins"),
        case_studies=knowledge.get("case_studies"),
        retrieval_metadata=knowledge.get("retrieval_metadata"),
    )
    win_strategy = build_win_strategy(
        requirements_detail,
        evaluation_criteria,
        compliance,
        risks,
        knowledge_context=knowledge_context,
    )

    score, readiness = score_opportunity(
        requirements_detail,
        compliance_summary,
        gaps,
        conflicts,
        risks,
    )

    return OpportunityIntelligence(
        source="rfp" if source == "rfp" else "manual",
        project_id=project_id,
        rfp_id=rfp_id,
        filename=filename,
        requirements_detail=requirements_detail,
        compliance=compliance,
        compliance_summary=compliance_summary,
        evaluation_criteria=evaluation_criteria,
        gaps=gaps,
        conflicts=conflicts,
        risks=risks,
        constraints=constraints,
        deliverables=deliverables,
        timeline=timeline,
        win_strategy=win_strategy,
        knowledge_context=knowledge_context,
        score=score,
        readiness=readiness,
        user_decisions=decisions,
        source_references=[],
    )


def build_manual_requirements_intelligence(requirements: dict) -> list:
    """Manual path: synthesize one RequirementIntelligence per input section so
    the intelligence dashboard has real traceable rows instead of an empty
    state. Never invents details - only surfaces what the user typed."""
    from app.schemas.intelligence import RequirementIntelligence
    from app.intelligence.utils import build_source_reference

    sections = [
        ("project_domain_description", "domain", "The stated project domain."),
        ("core_features", "functional", "Core features listed in the requirements."),
        ("target_audience", "business", "The stated target audience."),
        ("technical_context", "technical", "Stated technical context / constraints."),
    ]
    rows: list[RequirementIntelligence] = []
    for field, category, generic in sections:
        raw = requirements.get(field)
        if not raw:
            continue
        texts = raw if isinstance(raw, list) else [str(raw)]
        for text in texts:
            if not str(text).strip():
                continue
            rows.append(RequirementIntelligence(
                id=f"MAN-{len(rows) + 1}",
                title=str(text)[:80],
                description=str(text),
                category=category,
                priority="medium",
                mandatory=False,
                status="identified",
                confidence="high",
                confidence_basis="explicit",
                source=build_source_reference("user_input"),
                evidence="pending",
            ))
    return rows


def _manual_conflicts(requirements_detail: list) -> list:
    """Manual path: same pairwise contradiction detection as the RFP path."""
    from app.intelligence.requirements import find_intelligence_conflicts
    return find_intelligence_conflicts({}, {}, requirements_detail)


def _apply_conflict_decisions(conflicts: list, decisions: dict) -> list:
    resolved = set(decisions.get("resolved_conflict_ids") or [])
    accepted = set(decisions.get("accepted_conflict_ids") or [])
    rejected = set(decisions.get("rejected_conflict_ids") or [])
    for c in conflicts:
        cid = _conflict_id(c)
        if cid in resolved:
            c.resolution_status = "resolved"
        elif cid in accepted:
            c.resolution_status = "accepted"
        elif cid in rejected:
            c.resolution_status = "rejected"
    return conflicts


def _conflict_id(conflict) -> str:
    from app.intelligence.utils import conflict_identity
    return conflict_identity(conflict)