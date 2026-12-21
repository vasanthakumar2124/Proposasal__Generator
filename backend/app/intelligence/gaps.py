"""Gap analysis and prioritized clarification questions."""

from typing import Any, Optional

from app.schemas.intelligence import InformationGap, RequirementIntelligence
from app.intelligence.utils import _tokens

# Required vs nice-to-have missing information, in priority order. The engine
# only flags a field as a gap when the RFP/requirements do not already provide
# an equivalent signal.
REQUIRED_GAPS: list[dict] = [
    {"field": "budget", "priority": "high",
     "description": "Budget not stated - required to price the proposal realistically."},
    {"field": "timeline", "priority": "high",
     "description": "Delivery / submission timeline not stated - required for the milestone plan."},
    {"field": "expected_users", "priority": "medium",
     "description": "Expected number of users not stated - affects architecture and scale decisions."},
    {"field": "deployment_model", "priority": "medium",
     "description": "Deployment model not stated (cloud / on-premises / hybrid)."},
    {"field": "support_sla", "priority": "medium",
     "description": "Support / SLA expectations not stated."},
    {"field": "security_requirements", "priority": "medium",
     "description": "Security requirements not stated - confirm standards (e.g. SOC 2, HIPAA, ISO 27001)."},
    {"field": "integration_details", "priority": "medium",
     "description": "Integration details not stated - list the systems the solution must connect to."},
]

NICE_TO_HAVE_GAPS: list[dict] = [
    {"field": "data_migration", "priority": "low",
     "description": "Data migration needs not stated."},
    {"field": "availability", "priority": "low",
     "description": "Availability / uptime requirements not stated."},
    {"field": "scalability", "priority": "low",
     "description": "Scalability requirements not stated."},
    {"field": "training", "priority": "low",
     "description": "End-user training requirements not stated."},
]

QUESTION_FOR_FIELD: dict[str, str] = {
    "deployment_model": "What deployment model is required (cloud, on-premises, or hybrid)?",
    "support_sla": "What support or SLA expectations apply after launch?",
    "security_requirements": "Which security or compliance standards must the solution meet (e.g. SOC 2, HIPAA, ISO 27001)?",
    "integration_details": "Which existing systems must the solution integrate with?",
    "expected_users": "How many users will use the solution, and how many are expected concurrently?",
    "data_migration": "Are there data migration requirements from existing systems?",
    "availability": "What availability / uptime requirements apply?",
    "scalability": "What scalability expectations exist for the solution?",
    "training": "Is end-user training part of the expected scope?",
}

# Answers from the review flow use requirement-schema keys (budget_range,
# timeline_constraint, ...) while gaps use canonical intelligence field names.
# This maps a gap back to every answer key that resolves it.
ANSWER_FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "budget": ("budget", "budget_range"),
    "timeline": ("timeline", "timeline_constraint"),
    "expected_users": ("expected_users", "target_audience"),
    "integration_details": ("integration_details", "technical_context"),
    "security_requirements": ("security_requirements", "security_compliance"),
    "deployment_model": ("deployment_model", "deployment"),
    "support_sla": ("support_sla", "support"),
    "data_migration": ("data_migration",),
    "availability": ("availability",),
    "scalability": ("scalability",),
    "training": ("training",),
}


def analyze_gaps(
    requirements: dict,
    extraction: Optional[dict] = None,
    requirements_detail: Optional[list[RequirementIntelligence]] = None,
    answers: Optional[dict] = None,
    decisions: Optional[dict] = None,
) -> list[InformationGap]:
    """Missing information required to write a strong proposal. Required vs
    nice-to-have are distinguished; user decisions flip their status."""
    answers = answers or {}
    decisions = decisions or {}
    dismissed = set(decisions.get("dismissed_gap_ids") or [])
    known = set(decisions.get("known_gap_ids") or [])
    rfp_context = extraction is not None
    detail = requirements_detail or []

    combined = _tokens(_gaps_text(extraction, detail) if rfp_context else "")
    categories = {r.category for r in detail}
    has_deadlines = bool(
        (extraction or {}).get("deadlines")
        or requirements.get("target_duration_weeks")
        or requirements.get("timeline_constraint")
    ) if rfp_context else bool(requirements.get("target_duration_weeks") or requirements.get("timeline_constraint"))
    budget_stated = bool(requirements.get("budget_amount") or requirements.get("budget_range")) or (
        rfp_context and ("budget" in combined or "price" in combined or "contract value" in combined)
    )
    security_stated = bool(categories & {"security", "compliance"}) or any(
        k in combined for k in ("hipaa", "gdpr", "soc2", "pci", "iso 27001", "encryption")
    )
    integration_stated = bool(categories & {"integration"})
    manual_keywords = any(k in combined for k in ("deployment", "on-prem", "cloud", "saas", "sla", "uptime", "migrat", "training", "availability"))

    def gap_present(field: str) -> bool:
        if rfp_context:
            present_map = {
                "timeline": has_deadlines,
                "budget": budget_stated,
                "expected_users": False,
                "deployment_model": any(k in combined for k in ("deploy", "cloud", "on-prem", "environment")),
                "support_sla": any(k in combined for k in ("sla", "support", "uptime", "availability")),
                "security_requirements": security_stated,
                "integration_details": integration_stated,
                "data_migration": any(k in combined for k in ("migrat", "legacy data")),
                "availability": any(k in combined for k in ("availability", "uptime", "redundancy")),
                "scalability": any(k in combined for k in ("scale", "concurrent", "scalable")),
                "training": any(k in combined for k in ("training", "onboarding")),
            }
            return not present_map.get(field, True)
        present_map = {
            "timeline": bool(requirements.get("target_duration_weeks") or requirements.get("timeline_constraint")),
            "budget": bool(requirements.get("budget_amount") or requirements.get("budget_range")),
            "expected_users": bool(requirements.get("target_audience")),
            "deployment_model": manual_keywords,
            "support_sla": False,
            "security_requirements": False,
            "integration_details": bool(requirements.get("technical_context")),
            "data_migration": False,
            "availability": False,
            "scalability": False,
            "training": False,
        }
        return not present_map.get(field, True)

    gaps: list[InformationGap] = []
    for spec in REQUIRED_GAPS:
        if not gap_present(spec["field"]):
            continue
        gaps.append(_gap(spec, "required", detail, dismissed, known, answers))
    for spec in NICE_TO_HAVE_GAPS:
        if not gap_present(spec["field"]):
            continue
        gaps.append(_gap(spec, "nice_to_have", detail, dismissed, known, answers))
    return gaps


def _gaps_text(extraction: dict, detail: list[RequirementIntelligence]) -> str:
    parts = [str(extraction.get("title") or "")]
    for r in (extraction.get("key_requirements") or []):
        parts.append(str(r.get("description") or ""))
    for r in detail:
        parts.append(r.description)
    return " ".join(parts)


def _gap(spec: dict, kind: str, detail: list[RequirementIntelligence], dismissed: set, known: set, answers: dict = None) -> InformationGap:
    gid = f"gap:{spec['field']}"
    if gid in dismissed:
        status = "dismissed"
    elif gid in known:
        status = "known"
    elif _is_answered(spec["field"], answers or {}):
        status = "answered"
    else:
        status = "open"
    return InformationGap(
        id=gid,
        kind=kind,
        field=spec["field"],
        description=spec["description"],
        priority=spec["priority"],
        status=status,
        related_requirement=_related_requirement_by_field(detail, spec["field"]),
    )


def _is_answered(field: str, answers: dict) -> bool:
    """True when any aliased answer key for this gap field is present and not
    empty, so answered clarifications resolve the matching gap."""
    for key in ANSWER_FIELD_ALIASES.get(field, (field,)):
        value = answers.get(key)
        if value not in (None, "", [], {}):
            return True
    return False


def _related_requirement_by_field(detail: list[RequirementIntelligence], field: str) -> Optional[str]:
    if not detail:
        return None
    if field == "security_requirements":
        for r in detail:
            if r.category in ("security", "compliance"):
                return r.id
    if field in ("integration_details", "data_migration"):
        for r in detail:
            if r.category in ("integration", "data"):
                return r.id
    if field == "expected_users":
        for r in detail:
            if r.category == "business":
                return r.id
    return None


def enrich_questions_with_gaps(
    questions: list[Any],
    gaps: list[InformationGap],
    answers: Optional[dict] = None,
) -> list[Any]:
    """Merge gap-derived clarifications into the standard missing-info question
    list (deduped by field) so the review shows prioritized, requirement-linked
    questions from a single source. The question list stays bounded."""
    answers = answers or {}
    result = list(questions)
    covered_fields = set()
    for q in result:
        covered_fields.add(q.field)
        for canonical, aliases in ANSWER_FIELD_ALIASES.items():
            if q.field in aliases or q.field == canonical:
                covered_fields.add(canonical)
                covered_fields.update(aliases)
    model_cls = type(result[0]) if result else None
    for gap in gaps:
        if not model_cls or gap.field in covered_fields or gap.status in ("dismissed", "known"):
            continue
        result.append(model_cls(
            id=gap.id,
            field=gap.field,
            question=QUESTION_FOR_FIELD.get(
                gap.field, f"Please clarify: {gap.field.replace('_', ' ')}."
            ),
            reason=gap.description,
            priority=gap.priority,
            related_requirement=gap.related_requirement,
            status="answered" if _is_answered(gap.field, answers) else "open",
        ))
        covered_fields.add(gap.field)
    # Keep the question list bounded - only the highest-priority open ones.
    order = {"high": 0, "medium": 1, "low": 2}
    result.sort(key=lambda q: order.get(q.priority, 2))
    return result[:8]


def open_required_gaps(gaps: list[InformationGap]) -> list[InformationGap]:
    return [
        g for g in gaps
        if g.kind == "required" and g.status not in ("dismissed", "known", "answered")
    ]


def resolved_gap_ratio(gaps: list[InformationGap]) -> float:
    """Fraction of required gaps that are resolved/known/answered."""
    required = [g for g in gaps if g.kind == "required"]
    if not required:
        return 1.0
    closed = sum(1 for g in required if g.status in ("answered", "known", "dismissed"))
    return closed / len(required)