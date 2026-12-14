"""Shared text + source helpers for the requirement-intelligence engine."""

import logging
import re
from typing import Any, Optional

from app.schemas.intelligence import REQUIREMENT_CATEGORIES, SourceReference

logger = logging.getLogger("proposalcraft.intelligence")

MANDATORY_KEYWORDS = ["shall", "must", "required", "mandatory", "shall be"]
HIGH_PRIORITY_KEYWORDS = ["should", "high", "critical", "core", "essential"]
LOW_PRIORITY_KEYWORDS = ["may", "optional", "nice to have", "nice-to-have", "consider"]

CLOUD_PROVIDERS = [
    ("aws", ["aws", "amazon web services", "amazon ec2"]),
    ("azure", ["azure", "microsoft azure"]),
    ("gcp", ["gcp", "google cloud", "google cloud platform"]),
    ("on-premises", ["on-premises", "on-prem", "on premise", "self-hosted", "self hosted", "self-host"]),
]


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]{3,}", (text or "").lower()))


def jaccard_similarity(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def clean_category(value: Any) -> str:
    """Normalize a requirement category into the canonical taxonomy. Existing
    extraction categories are preserved; unrecognized values fall back to
    'functional' so consumers never see an unknown bucket."""
    cat = str(value or "functional").lower().strip()
    if cat in REQUIREMENT_CATEGORIES:
        return cat
    # Legacy aliases from older extraction outputs.
    alias = {
        "non-functional": "non_functional",
        "delivery": "delivery",
        "data": "data",
        "ux": "ux",
    }
    return alias.get(cat, "functional")


def infer_priority(description: str, mandatory: bool, category: str = "") -> str:
    """Priority classification. Explicit 'shall/must/required/mandatory' (or
    the extraction's mandatory flag) maps to mandatory; 'should'/'critical' to
    high; 'may'/'optional' to low; otherwise medium."""
    if mandatory:
        return "mandatory"
    lowered = (description or "").lower()
    if any(k in lowered for k in MANDATORY_KEYWORDS):
        return "mandatory"
    if any(k in lowered for k in LOW_PRIORITY_KEYWORDS):
        return "low"
    if any(k in lowered for k in HIGH_PRIORITY_KEYWORDS) or category in ("security", "compliance"):
        return "high"
    return "medium"


def build_source_reference(
    source_type: str,
    source_document_id: Optional[str] = None,
    section: Optional[str] = None,
    reference: Optional[str] = None,
    label: str = "",
) -> SourceReference:
    """Create a source reference. ``page`` is intentionally never set - the
    parser does not currently produce page numbers and we never invent them."""
    return SourceReference(
        source_type=source_type,
        source_document_id=source_document_id,
        section=(section or None),
        reference=(reference or None),
        label=label,
    )


def conflict_identity(conflict: Any) -> str:
    """Stable identity for a RequirementConflict, used as the decision
    target_id and as the idempotency key. Derived from the conflict type and
    its requirement ids so re-analysis reproduces the same identifier."""
    return (
        f"{conflict.conflict_type}:"
        f"{getattr(conflict, 'requirement_a', None) or ''}:"
        f"{getattr(conflict, 'requirement_b', None) or ''}"
    )