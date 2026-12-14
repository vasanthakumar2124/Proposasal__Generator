"""Win strategy + knowledge grounding for the requirement-intelligence engine.

The strategy is assembled deterministically from source-supported signals:
coverage status, evaluation criteria, risks and (optional) knowledge-base
context. No fabricated competitor claims - competitive positioning only reflects
documented capabilities."""

from typing import Optional

from app.schemas.intelligence import (
    KnowledgeContext,
    PastWinEvidence,
    RequirementIntelligence,
    RiskIntelligence,
    WinStrategy,
    WinTheme,
)
from app.intelligence.utils import build_source_reference


def build_knowledge_context(
    past_wins: Optional[list[dict]] = None,
    case_studies: Optional[list[dict]] = None,
    retrieval_metadata: Optional[list[dict]] = None,
) -> KnowledgeContext:
    """Optional knowledge grounding. When the analysis runs offline (no live
    retrieval), these stay empty and the UI honestly shows no evidence found -
    the engine never fabricates a past win."""

    def _label(item: dict) -> str:
        return str(item.get("title") or item.get("name") or item.get("project_name") or "").strip()

    known_base = [k for k in retrieval_metadata or [] if _label(k)]
    return KnowledgeContext(
        knowledge_base=[_label(k) for k in past_wins or [] if _label(k)],
        case_studies=[c for c in case_studies or [] if _label(c)],
        past_wins=[p for p in past_wins or [] if _label(p)],
        retrieval_metadata=known_base,
    )


def build_win_strategy(
    requirements_detail: list[RequirementIntelligence],
    evaluation_criteria: list,
    compliance: list,
    risks: list[RiskIntelligence],
    knowledge_context: Optional[KnowledgeContext] = None,
) -> WinStrategy:
    """Structured opportunity strategy derived from requirement coverage,
    evaluation criteria and proof points. Source-supported only."""

    knowledge_context = knowledge_context or KnowledgeContext()

    # Client priorities - the mandatory requirements, deduped, capped.
    client_priorities: list[str] = []
    seen: set[str] = set()
    for r in requirements_detail:
        if r.mandatory and r.description not in seen:
            seen.add(r.description)
            client_priorities.append(r.description[:120])
        if len(client_priorities) >= 5:
            break

    themes: list[WinTheme] = []
    if any(r.category in ("security", "compliance") and r.status == "covered" for r in requirements_detail):
        themes.append(WinTheme(
            theme="Proven security & compliance coverage",
            description="Existing capabilities map to the stated security/compliance requirements.",
        ))
    if any(r.status == "covered" for r in requirements_detail):
        themes.append(WinTheme(
            theme="Track-record of covered requirements",
            description="The delivery catalog covers a majority of the stated requirements.",
        ))
    if any(r.category == "integration" and r.status != "not_covered" for r in requirements_detail):
        themes.append(WinTheme(
            theme="Integration readiness",
            description="Integration capabilities are available for the stated connections.",
        ))
    if not themes:
        themes.append(WinTheme(
            theme="Requirement discipline",
            description="Every requirement is traced to a proposal response - nothing is left to chance.",
        ))

    differentiators: list[str] = []
    if any(r.category in ("security", "compliance") and r.status == "covered" for r in requirements_detail):
        differentiators.append("Native security & compliance coverage (standards-based)")
    differentiators.append("Requirement-level traceability from RFP to proposal response")
    if any(r.category == "performance" and r.status == "covered" for r in requirements_detail):
        differentiators.append("Performance & scale coverage (SLA-backed)")

    # Evaluation priorities: weighted criteria first (desc), then the rest.
    weighted = [c for c in evaluation_criteria if c.weight and "%" in str(c.weight)]
    weighted.sort(key=lambda c: _parse_weight(c.weight), reverse=True)
    evaluation_priorities = [f"{c.criterion} ({c.weight})" for c in weighted]
    named = {c.criterion for c in weighted}
    evaluation_priorities += [c.criterion for c in evaluation_criteria if c.criterion not in named]

    proof_points: list[str] = []
    past_win_evidence: list[PastWinEvidence] = []
    for item in knowledge_context.case_studies:
        title = str(item.get("title") or item.get("name") or "").strip()
        if title:
            proof_points.append(title)
    for item in knowledge_context.past_wins:
        title = str(item.get("title") or item.get("project_name") or "").strip()
        if title:
            proof_points.append(title)
            past_win_evidence.append(PastWinEvidence(
                id=str(item.get("id") or item.get("_id") or f"pw-{len(past_win_evidence) + 1}"),
                title=title,
                relevance=str(item.get("relevance") or "Past project relevant to this opportunity."),
                source=build_source_reference("past_proposal"),
            ))
    proof_points = proof_points[:4]

    risk_mitigation = [f"{r.title}: {r.mitigation}" for r in risks[:3]]

    return WinStrategy(
        win_themes=themes,
        differentiators=differentiators[:4],
        evaluation_priorities=evaluation_priorities[:5],
        proof_points=proof_points,
        past_win_evidence=past_win_evidence,
        risk_mitigation=risk_mitigation,
        client_priorities=client_priorities,
        competitive_positioning=[
            "No independent competitor data available - positioning is based on documented capabilities only; "
            "do not assert unverified competitor claims in the proposal."
        ],
    )


def _parse_weight(weight) -> int:
    raw = str(weight).replace("%", "").strip()
    return int(raw) if raw.isdigit() else 0