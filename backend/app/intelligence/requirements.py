"""Requirement intelligence: the strongly typed requirement representation,
deduplication and conflict detection."""

from datetime import date
from typing import Optional

from app.schemas.intelligence import (
    DuplicateHint,
    RequirementConflict,
    RequirementIntelligence,
)
from app.intelligence.utils import (
    CLOUD_PROVIDERS,
    build_source_reference,
    clean_category,
    infer_priority,
    jaccard_similarity,
    _tokens,
)

# Minimum token-level similarity before two requirements are flagged as
# possible duplicates (never auto-merged).
DUPLICATE_SIMILARITY_THRESHOLD = 0.6
DUPLICATE_MIN_TOKENS = 3


def build_requirement_intelligence(
    extraction: dict,
    compliance_matrix: dict,
    source_document_id: Optional[str] = None,
) -> list[RequirementIntelligence]:
    """Merge the extraction requirements + compliance rows into the rich,
    strongly typed requirement representation. Source traceability (section,
    reference) is only populated when the parser actually found it."""
    rows = compliance_matrix.get("rows") or []
    matrix_by_id: dict[str, dict] = {}
    for r in rows:
        if r.get("requirement_id"):
            matrix_by_id[str(r["requirement_id"])] = r
    for i, r in enumerate(rows):
        matrix_by_id.setdefault(f"REQ-{i + 1}", r)

    result: list[RequirementIntelligence] = []
    for i, raw in enumerate(extraction.get("key_requirements") or []):
        req_id = str(raw.get("id") or f"REQ-{i + 1}")
        description = str(raw.get("description") or "")
        mandatory = bool(raw.get("mandatory", True))
        category = clean_category(raw.get("category") or "functional")
        row = matrix_by_id.get(req_id) or matrix_by_id.get(f"REQ-{i + 1}")

        coverage = row.get("coverage") if row else None
        if coverage == "covered":
            status = "covered"
        elif coverage == "partial":
            status = "partially_covered"
        elif coverage == "not_covered":
            status = "not_covered"
        else:
            status = "identified"

        section = raw.get("section") if isinstance(raw, dict) else None
        reference = raw.get("reference") if isinstance(raw, dict) else None
        source = build_source_reference(
            "rfp",
            source_document_id=source_document_id,
            section=str(section) if section else None,
            reference=str(reference) if reference else None,
        )

        result.append(RequirementIntelligence(
            id=req_id,
            title=str(raw.get("title") or description[:80]),
            description=description,
            category=category,
            priority=infer_priority(description, mandatory, category),
            mandatory=mandatory,
            status=status,
            confidence="high",
            confidence_basis="explicit",
            source=source,
            source_reference=str(raw.get("source_reference") or raw.get("reference") or ""),
            evidence="pending",
            evidence_status="pending",
            notes=str(raw.get("notes") or ""),
        ))
    return result


def detect_duplicates(requirements: list[RequirementIntelligence]) -> list[RequirementIntelligence]:
    """Flag semantically similar requirements. Both are preserved with full
    source traceability - nothing is merged automatically. Only requirements
    with enough signal (>=3 tokens) that score above the similarity threshold
    are flagged, and uncertainty is preserved."""
    for i in range(len(requirements)):
        for j in range(i):
            a, b = requirements[j], requirements[i]
            if len(_tokens(a.description)) < DUPLICATE_MIN_TOKENS or len(_tokens(b.description)) < DUPLICATE_MIN_TOKENS:
                continue
            similarity = jaccard_similarity(a.description, b.description)
            if similarity < DUPLICATE_SIMILARITY_THRESHOLD:
                continue
            requirements[i].possible_duplicate = DuplicateHint(
                requirement_id=a.id,
                similarity=round(similarity, 3),
                reason=(
                    f"'{b.description[:60]}' closely matches '{a.description[:60]}' "
                    f"(similarity {similarity:.0%}). Review before treating as separate scope."
                ),
                sources=[b.source_reference or b.description[:60], a.source_reference or a.description[:60]],
            )
    return requirements


def _coverage_conflicts(compliance_matrix: dict) -> list[RequirementConflict]:
    conflicts: list[RequirementConflict] = []
    for row in compliance_matrix.get("rows") or []:
        req_id = row.get("requirement_id")
        coverage = row.get("coverage")
        if coverage == "not_covered" and row.get("mandatory"):
            conflicts.append(RequirementConflict(
                conflict_type="mandatory_uncovered",
                source_a="compliance_matrix",
                source_b="key_requirements",
                requirement_a=req_id,
                description=(
                    f"Mandatory requirement '{row.get('description', '')[:80]}' is not covered by the "
                    "delivery catalog - the proposal will use reasonable assumptions."
                ),
                severity="medium",
            ))
        elif coverage == "partial":
            conflicts.append(RequirementConflict(
                conflict_type="partial_coverage",
                source_a="compliance_matrix",
                source_b="key_requirements",
                requirement_a=req_id,
                description=(
                    f"Requirement '{row.get('description', '')[:80]}' is only partially covered - "
                    "confirm scope in the proposal."
                ),
                severity="medium",
            ))
    return conflicts


def _deadline_conflicts(extraction: dict) -> list[RequirementConflict]:
    today = date.today().isoformat()
    conflicts: list[RequirementConflict] = []
    for i, d in enumerate(extraction.get("deadlines") or []):
        date_raw = str(d.get("date") or "").strip()
        name = str(d.get("name") or f"Deadline {i + 1}")
        if not date_raw or len(date_raw) != 10 or not date_raw.replace("-", "").isdigit():
            continue
        if date_raw < today:
            conflicts.append(RequirementConflict(
                conflict_type="deadline_passed",
                source_a="deadlines",
                source_b="calendar",
                requirement_a=None,
                description=f"Deadline '{name}' dated {date_raw} has already passed.",
                severity="high",
            ))
    return conflicts


def _pairwise_contradictions(requirements: list[RequirementIntelligence]) -> list[RequirementConflict]:
    """Detect contradictory requirements (e.g. AWS vs Azure-only, on-prem vs
    cloud-only). Deterministic keyword matching; only real, source-supported
    contradictions are surfaced as conflicts (open, never auto-resolved)."""
    conflicts: list[RequirementConflict] = []

    def provider_hints(text: str) -> set[str]:
        lowered = (text or "").lower()
        found = {name for name, keys in CLOUD_PROVIDERS if any(k in lowered for k in keys)}
        return found

    for i in range(len(requirements)):
        for j in range(i):
            a, b = requirements[i], requirements[j]
            pa, pb = provider_hints(a.description), provider_hints(b.description)
            if pa and pb and pa != pb:
                conflicts.append(RequirementConflict(
                    conflict_type="deployment_cloud_contradiction",
                    source_a="key_requirements",
                    source_b="key_requirements",
                    requirement_a=a.id,
                    requirement_b=b.id,
                    description=(
                        f"'{a.description[:70]}' implies {', '.join(sorted(pa))} while "
                        f"'{b.description[:70]}' implies {', '.join(sorted(pb))} - confirm the "
                        "target deployment platform with the client."
                    ),
                    severity="medium",
                ))
    return conflicts


def find_intelligence_conflicts(
    extraction: dict,
    compliance_matrix: dict,
    requirements: list[RequirementIntelligence],
) -> list[RequirementConflict]:
    """Combined conflict detection: coverage gaps + passed deadlines +
    contradictory requirement pairs. Conflicts surface to the user; nothing is
    resolved automatically."""
    conflicts: list[RequirementConflict] = []
    conflicts.extend(_coverage_conflicts(compliance_matrix))
    conflicts.extend(_deadline_conflicts(extraction))
    conflicts.extend(_pairwise_contradictions(requirements))
    return conflicts