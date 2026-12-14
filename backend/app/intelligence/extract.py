"""Document-level intelligence: evaluation criteria, constraints,
deliverables and timeline extraction. Everything is source-supported - never
invented."""

import re
from typing import Any, Optional

from app.schemas.intelligence import (
    ComplianceIntelligence,
    ConstraintIntelligence,
    DeliverableIntelligence,
    EvaluationCriterion,
    RequirementIntelligence,
    TimelineIntelligence,
)
from app.intelligence.utils import build_source_reference

DELIVERABLE_KEYWORDS = ["deliver", "provide", "submit", "should include", "must include", "exhibit", "reference"]
PAGE_LIMIT_RE = re.compile(r"(\d{1,3})\s*page", re.IGNORECASE)


def extract_evaluation_criteria(extraction: dict) -> list[EvaluationCriterion]:
    """Map extracted evaluation criteria (from the RFP when present) into
    structured criteria. Weight stays None unless the RFP states one."""
    raw = extraction.get("evaluation_criteria") or []
    criteria: list[EvaluationCriterion] = []
    for item in raw:
        if isinstance(item, str):
            text = item.strip()
            if not text:
                continue
            criteria.append(EvaluationCriterion(
                criterion=text,
                weight=None,
                description="",
                proposal_implication="Address this criterion explicitly in the proposal.",
            ))
            continue
        if isinstance(item, dict):
            criterion = str(item.get("criterion") or item.get("name") or "").strip()
            if not criterion:
                continue
            weight = item.get("weight")
            weight_str = None if weight in (None, "", "unknown") else str(weight)
            description = str(item.get("description") or "")
            implication = (
                f"Weighted {weight} - lead with this in the response."
                if weight_str else
                "Address this criterion explicitly in the proposal."
            )
            criteria.append(EvaluationCriterion(
                criterion=criterion,
                weight=weight_str,
                description=description,
                evidence_required=_evidence_hints(description),
                proposal_implication=implication,
            ))
    return criteria


def _evidence_hints(text: str) -> list[str]:
    hints = []
    lowered = (text or "").lower()
    if "evidence" in lowered:
        hints.append("Provide supporting evidence")
    if "demonstrate" in lowered or "show that" in lowered:
        hints.append("Demonstrate capability")
    if "reference" in lowered:
        hints.append("Include client references")
    if "certif" in lowered:
        hints.append("Include certifications")
    return hints


def build_compliance_intelligence(
    requirements_detail: list[RequirementIntelligence],
    compliance_matrix: dict,
) -> tuple[list[ComplianceIntelligence], dict]:
    """Extend the deterministic coverage matrix with evidence traceability.
    Evidence is 'pending' because the proposal has not been generated yet."""
    rows = compliance_matrix.get("rows") or []
    by_id: dict[str, dict] = {r.get("requirement_id"): r for r in rows if r.get("requirement_id")}
    for i, r in enumerate(rows):
        by_id.setdefault(f"REQ-{i + 1}", r)

    compliance: list[ComplianceIntelligence] = []
    for req in requirements_detail:
        row = by_id.get(req.id)
        if row:
            coverage = row.get("coverage") or "not_covered"
            gap = row.get("gap") or ""
        else:
            coverage = "not_covered"
            gap = ""
        compliance.append(ComplianceIntelligence(
            requirement_id=req.id,
            requirement=req.description,
            coverage=coverage,
            evidence="pending",
            gap=gap,
            risk="",
            status=("covered" if coverage == "covered"
                     else ("partially_covered" if coverage == "partial" else "not_covered")),
        ))
    summary = dict(compliance_matrix.get("summary") or {})
    summary["needs_clarification"] = 0
    summary["mandatory_total"] = sum(1 for r in requirements_detail if r.mandatory)
    summary["mandatory_covered"] = sum(1 for r in requirements_detail if r.mandatory and r.status == "covered")
    summary["mandatory_not_covered"] = sum(
        1 for r in requirements_detail if r.mandatory and r.status == "not_covered"
    )
    return compliance, summary


def analyze_constraints(extraction: dict, source_document_id: Optional[str] = None) -> list[ConstraintIntelligence]:
    """Constraints found in the RFP - technology / deployment / timeline /
    budget / geographic / security / certification / vendor / submission /
    page / deadline. Never invented."""
    constraints: list[ConstraintIntelligence] = []
    src = build_source_reference("rfp", source_document_id=source_document_id)

    for i, d in enumerate(extraction.get("deadlines") or []):
        name = str(d.get("name") or f"Deadline {i + 1}")
        date_raw = str(d.get("date") or "")
        if name.lower() in ("tender", "closing", "submission") or date_raw:
            constraints.append(ConstraintIntelligence(
                id=f"CR-{len(constraints) + 1}",
                type="deadline",
                description=f"'{name}' deadline: {date_raw or 'date not stated'}.",
                source=src,
            ))

    for note in extraction.get("submission_notes") or []:
        text = str(note)
        lowered = text.lower()
        m = PAGE_LIMIT_RE.search(lowered)
        if m:
            constraints.append(ConstraintIntelligence(
                id=f"CR-{len(constraints) + 1}",
                type="page_limit",
                description=f"Proposal limited to {m.group(1)} pages.",
                source=src,
            ))
        if any(k in lowered for k in ("format", "exhibit", "template", "signature", "cover letter")):
            constraints.append(ConstraintIntelligence(
                id=f"CR-{len(constraints) + 1}",
                type="submission_format",
                description=text[:160],
                source=src,
            ))

    for c in extraction.get("compliance_clauses") or []:
        clause = str(c.get("clause") or "")
        lowered = clause.lower()
        ctype = "security"
        if any(k in lowered for k in ("certif", "iso", "soc2", "soc 2", "hipaa", "pci", "gdpr", "standard")):
            ctype = "certification"
        constraints.append(ConstraintIntelligence(
            id=f"CR-{len(constraints) + 1}",
            type=ctype,
            description=clause[:160],
            source=build_source_reference(
                "rfp",
                source_document_id=source_document_id,
                section=str(c.get("source_section") or "") or None,
            ),
        ))

    return constraints


def analyze_deliverables(extraction: dict, source_document_id: Optional[str] = None) -> list[DeliverableIntelligence]:
    """Deliverables the RFP explicitly requests."""
    found: list[DeliverableIntelligence] = []
    src_base = build_source_reference("rfp", source_document_id=source_document_id)

    def add(deliverable: str, description: str = "", section: Optional[str] = None):
        lowered = deliverable.lower()
        if not deliverable.strip():
            return
        if any(f.deliverable.lower() == lowered for f in found):
            return
        found.append(DeliverableIntelligence(
            id=f"DEL-{len(found) + 1}",
            deliverable=deliverable,
            description=description,
            source=build_source_reference("rfp", source_document_id=source_document_id, section=section),
        ))

    for note in extraction.get("submission_notes") or []:
        text = str(note)
        if any(k in text.lower() for k in DELIVERABLE_KEYWORDS):
            add(text[:80], description=text)

    for c in extraction.get("compliance_clauses") or []:
        clause = str(c.get("clause") or "")
        if any(k in clause.lower() for k in ("provide", "deliver", "submit")):
            add(clause[:80], description=clause, section=str(c.get("source_section") or "") or None)

    for r in extraction.get("key_requirements") or []:
        if str(r.get("category") or "").lower() == "deliverable":
            add(str(r.get("description") or ""), description=str(r.get("description") or ""))

    if not found:
        found.append(DeliverableIntelligence(
            id="DEL-1",
            deliverable="Project deliverables not enumerated in the RFP",
            description="No explicit deliverables found - confirm the scope of work before generation.",
            source=src_base,
        ))
    return found


def analyze_timeline(extraction: dict) -> TimelineIntelligence:
    """Extract the dates actually present. Anything unknown stays unset."""
    deadlines = [d for d in (extraction.get("deadlines") or []) if isinstance(d, dict)]

    def is_iso_date(raw: Any) -> bool:
        raw = str(raw or "").strip()
        return len(raw) == 10 and raw.replace("-", "").isdigit()

    dated = [(str(d.get("date")).strip(), d) for d in deadlines if is_iso_date(d.get("date"))]
    dated.sort(key=lambda x: x[0])
    rfp_deadline = dated[0][0] if dated else None
    delivery_dates = [raw for raw, _ in dated]
    if dated:
        milestones = [f"{d.get('name', 'Deadline')}: {raw}" for raw, d in dated]
    else:
        milestones = [f"{d.get('name', 'Deadline')}: {d.get('date', 'date not stated')}" for d in deadlines]
    return TimelineIntelligence(
        rfp_deadline=rfp_deadline,
        project_start=None,
        milestones=milestones,
        delivery_dates=delivery_dates,
        implementation_phases=[],
        evaluation_dates=[],
    )