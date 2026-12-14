"""Risk analysis for the requirement-intelligence engine.

Risks are derived deterministically from source-supported signals (coverage
gaps, conflicts, missing required information, deadlines) and always carry a
concrete mitigation - never overstated."""

from typing import Optional

from app.schemas.intelligence import (
    ComplianceIntelligence,
    InformationGap,
    RequirementConflict,
    RequirementIntelligence,
    RiskIntelligence,
)
from app.intelligence.utils import build_source_reference


def analyze_risks(
    requirements_detail: list[RequirementIntelligence],
    conflicts: list[RequirementConflict],
    compliance: list[ComplianceIntelligence],
    gaps: list[InformationGap],
    extraction: dict,
    source_document_id: Optional[str] = None,
) -> list[RiskIntelligence]:
    risks: list[RiskIntelligence] = []
    src = build_source_reference("rfp", source_document_id=source_document_id)

    def add_risk(title, description, category, severity, probability,
                 mitigation, impact=None, req_id=None, rsrc=None):
        risks.append(RiskIntelligence(
            id=f"R-{len(risks) + 1}",
            title=title,
            description=description,
            category=category,
            severity=severity,
            probability=probability,
            impact=impact,
            mitigation=mitigation,
            source=rsrc or src,
        ))
        if req_id:
            for r in requirements_detail:
                if r.id == req_id:
                    r.related_risks.append(risks[-1].id)

    for req in requirements_detail:
        if req.status == "not_covered" and req.mandatory:
            add_risk(
                f"Mandatory requirement not covered: {req.description[:60]}",
                "A mandatory requirement is not covered by the delivery catalog.",
                "scope", "high", "high",
                "Address the requirement explicitly in the proposal or escalate to sales to confirm feasibility.",
                impact="Could lose the bid if the requirement goes unaddressed.",
                req_id=req.id,
            )
        elif req.status == "partially_covered":
            add_risk(
                f"Partial coverage: {req.description[:60]}",
                "The capability exists but scope must be confirmed.",
                "scope", "medium", "medium",
                "Confirm exact scope with the client and price the build effort accordingly.",
                req_id=req.id,
            )

    for c in conflicts:
        if c.severity == "high":
            add_risk(
                f"Open conflict ({c.conflict_type})",
                c.description,
                "scope", "high", "medium",
                "Resolve the conflict with the client before committing to a fixed scope.",
                req_id=c.requirement_a,
            )
        elif c.severity == "medium":
            add_risk(
                f"Ambiguity ({c.conflict_type})",
                c.description,
                "scope", "medium", "medium",
                "Document the assumption in the proposal and confirm during discovery.",
                req_id=c.requirement_a,
            )

    gap_by_field = {g.field: g for g in gaps}
    if "budget" in gap_by_field and gap_by_field["budget"].status == "open":
        add_risk("Budget not stated", "No budget reference in the RFP.",
                 "commercial", "medium", "high",
                 "Confirm the budget envelope before committing to a pricing page.")
    if "timeline" in gap_by_field and gap_by_field["timeline"].status == "open":
        add_risk("Delivery timeline unknown",
                 "No delivery / submission deadline was found in the document.",
                 "timeline", "medium", "high",
                 "Confirm the deadline in discovery; the milestone plan depends on it.")
    if any(c.conflict_type == "deadline_passed" for c in conflicts):
        add_risk("RFP deadline has passed", "One or more RFP deadlines are already past.",
                 "timeline", "high", "high",
                 "Confirm with the client whether the opportunity is still open before investing in a response.")

    return risks