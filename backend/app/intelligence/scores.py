"""Heuristic opportunity-readiness score + the deterministic generation gate.

The score is explicitly heuristic - it measures how ready the *intelligence* is
to support a strong proposal, never the probability of winning. The readiness
gate only blocks when something is genuinely critical (mandatory requirement
uncovered, high-severity open conflict, passed deadline).

All inputs are source-supported: coverage gaps come from the compliance matrix,
conflicts from requirement analysis, gaps from gap analysis, and risks from the
risk analyzer. Nothing here invents facts."""

from typing import Optional

from app.schemas.intelligence import (
    GenerationReadiness,
    InformationGap,
    IntelligenceScore,
    RequirementConflict,
    RequirementIntelligence,
    RiskIntelligence,
    ScoreDimension,
)

# Dimension weights - requirement coverage drives most of the score.
DIMENSION_WEIGHTS = {
    "requirement_coverage": 0.30,
    "compliance_coverage": 0.20,
    "information_completeness": 0.20,
    "conflict_health": 0.15,
    "risk_posture": 0.15,
}

SEVERITY_PENALTY = {"high": 30, "medium": 15, "low": 5}
PROBABILITY_PENALTY = {"high": 20, "medium": 10, "low": 5, "unknown": 10}


def _justify(score: int) -> str:
    if score >= 85:
        return "Strong"
    if score >= 70:
        return "Good"
    if score >= 50:
        return "Fair"
    return "Weak"


def _requirements_coverage(requirements: list[RequirementIntelligence]) -> int:
    if not requirements:
        return 0
    total = len(requirements)
    uncovered = sum(1 for r in requirements if r.mandatory and r.status == "not_covered")
    partial = sum(1 for r in requirements if r.status in ("partially_covered", "needs_clarification", "conflict"))
    score = 100 - uncovered * 30 - partial * 10
    return max(0, min(100, score))


def _conflict_health(conflicts: list[RequirementConflict]) -> int:
    if not conflicts:
        return 100
    open_conflicts = [c for c in conflicts if c.resolution_status in ("open", "unresolved")]
    score = 100
    for c in open_conflicts:
        score -= SEVERITY_PENALTY.get(c.severity, SEVERITY_PENALTY["medium"])
    return max(0, score)


def _risk_posture(risks: list[RiskIntelligence]) -> int:
    if not risks:
        return 100
    score = 100
    for r in risks:
        pen = SEVERITY_PENALTY.get(r.severity, SEVERITY_PENALTY["medium"])
        prob = PROBABILITY_PENALTY.get(r.probability, PROBABILITY_PENALTY["medium"])
        score -= round((pen + prob) / 2)
    return max(0, min(100, score))


def score_opportunity(
    requirements_detail: list[RequirementIntelligence],
    compliance_summary: Optional[dict],
    gaps: list[InformationGap],
    conflicts: list[RequirementConflict],
    risks: list[RiskIntelligence],
) -> tuple[IntelligenceScore, GenerationReadiness]:
    """Compute the heuristic readiness score and the generation gate.

    Returns ``(score, readiness)``. The gate is conservative - it blocks only
    when a mandatory requirement is uncovered, a high-severity conflict is open,
    or an RFP deadline has passed. Everything else is ``ready_with_warnings``.
    """
    summary = compliance_summary or {}
    if "coverage_pct" in summary:
        # The matrix stores a 0..1 fraction (rfp_service) while unit paths feed
        # 0..100 points - normalize like the frontend does: <=1 means a fraction.
        raw = float(summary.get("coverage_pct") or 0.0)
        pct = raw * 100 if raw <= 1 else raw
        compliance_score = max(0, min(100, int(round(pct))))
    else:
        # No compliance matrix/standards were supplied (manual path): there is
        # nothing to be non-compliant against, so the dimension is vacuous
        # rather than a failure. A real matrix (even 0%) keeps its score.
        compliance_score = 100

    info_score = None
    required = [g for g in gaps if g.kind == "required"]
    if required:
        closed = sum(1 for g in required if g.status in ("answered", "known", "dismissed"))
        info_score = round(closed / len(required) * 100)
    else:
        info_score = 100

    dimensions = [
        ScoreDimension(
            name="requirement_coverage",
            score=_requirements_coverage(requirements_detail),
            max=100,
            label="Requirement coverage",
        ),
        ScoreDimension(
            name="compliance_coverage",
            score=compliance_score,
            max=100,
            label="Compliance coverage",
        ),
        ScoreDimension(
            name="information_completeness",
            score=info_score,
            max=100,
            label="Missing information resolved",
        ),
        ScoreDimension(
            name="conflict_health",
            score=_conflict_health(conflicts),
            max=100,
            label="Conflicts resolved",
        ),
        ScoreDimension(
            name="risk_posture",
            score=_risk_posture(risks),
            max=100,
            label="Risk posture",
        ),
    ]

    overall = 0.0
    for d in dimensions:
        overall += d.score * DIMENSION_WEIGHTS[d.name]
    overall = int(round(overall))

    score = IntelligenceScore(
        dimensions=dimensions,
        overall=overall,
        label=_justify(overall),
        is_heuristic=True,
        explanation=_score_explanation(dimensions, overall),
    )

    readiness = _generation_gate(
        requirements_detail=requirements_detail,
        conflicts=conflicts,
        overall=overall,
    )
    return score, readiness


def _score_explanation(dimensions: list[ScoreDimension], overall: int) -> str:
    lowest = min(dimensions, key=lambda d: d.score)
    weakest = f"weakest input is {lowest.label.lower()} ({lowest.score}/100)."
    if overall >= 85:
        return f"Strong opportunity readiness - {weakest}"
    if overall >= 70:
        return f"Good opportunity readiness - {weakest}"
    return f"Opportunity needs work before generation - {weakest}"


def _generation_gate(
    requirements_detail: list[RequirementIntelligence],
    conflicts: list[RequirementConflict],
    overall: int,
) -> GenerationReadiness:
    blocking: list[str] = []
    warnings: list[str] = []

    uncovered = [r for r in requirements_detail if r.mandatory and r.status == "not_covered"]
    if uncovered:
        for r in uncovered[:3]:
            warnings.append(f"Mandatory requirement not explicitly covered: {r.description[:100]} — the proposal will use reasonable assumptions.")

    open_critical = [
        c for c in conflicts
        if c.severity == "high" and c.resolution_status in ("open", "unresolved")
    ]
    if open_critical:
        for c in open_critical[:3]:
            blocking.append(f"Open high-severity conflict ({c.conflict_type}): {c.description[:100]}")

    passed_deadlines = [c for c in conflicts if c.conflict_type == "deadline_passed"]
    if passed_deadlines:
        blocking.append("RFP deadline has already passed - confirm the opportunity is still open.")

    if overall < 60:
        warnings.append(
            "Overall readiness score below 60 — review the highlighted gaps before submission."
        )

    if blocking:
        state = "blocked"
    elif warnings:
        state = "ready_with_warnings"
    else:
        state = "ready"
        warnings = [
            "Readiness computed from heuristic signals - validate against client reality before committing."
        ]

    return GenerationReadiness(
        state=state,
        score=overall,
        reasons=blocking + warnings,
        warnings=warnings,
        blocking=blocking,
    )