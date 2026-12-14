"""Canonical ProposalDocument model for the Phase 11 editor.

Single source of truth for the editor, preview, and future exports. Stored as an
embedded ``document`` block on the SAME proposal document (generated_proposals or
proposals) — never a separate collection. Legacy proposals without a ``document``
block are materialized on the fly by ProposalService.build_document_from_legacy,
so every existing proposal already has a full document definition.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.templates.section_rules import SECTION_RULES


DEFAULT_TEMPLATE_ID = "default"
DEFAULT_THEME = "default"
DEFAULT_MARGINS_MM = {"top": 20, "bottom": 20, "left": 18, "right": 18}


def _default_margins() -> dict[str, int]:
    return dict(DEFAULT_MARGINS_MM)


class SectionType(str, Enum):
    SYSTEM = "system"  # cover_page / table_of_contents (synthesized at render)
    TEXT = "text"  # single string content
    LIST = "list"  # list of strings
    TABLE = "table"  # list of dicts (tabular)
    STRUCTURED = "structured"  # nested dict content
    DIAGRAM = "diagram"  # svg payloads (diagram_data / *_svg)


def detect_section_type(key: str, content: Any) -> str:
    """Best-effort structural classification for editor rendering/editing."""
    if key == "cover_page" or key == "table_of_contents":
        return SectionType.SYSTEM.value
    if key == "diagram_data":
        return SectionType.DIAGRAM.value
    if isinstance(content, str):
        stripped = content.strip()
        if "<svg" in stripped or stripped.startswith("<svg"):
            return SectionType.DIAGRAM.value
        return SectionType.TEXT.value
    if isinstance(content, list):
        if not content:
            return SectionType.LIST.value
        if all(isinstance(x, dict) for x in content):
            return SectionType.TABLE.value
        return SectionType.LIST.value
    if isinstance(content, dict):
        if any(isinstance(v, str) and "<svg" in v for k, v in content.items() if k != "title"):
            return SectionType.DIAGRAM.value
        return SectionType.STRUCTURED.value
    return SectionType.STRUCTURED.value


def section_label(key: str) -> str:
    try:
        from app.export.renderers.common import SECTION_LABELS

        return SECTION_LABELS.get(key, key.replace("_", " ").title())
    except Exception:
        return key.replace("_", " ").title()


def default_section_order() -> list[str]:
    """Catalog order from SECTION_RULES — the single source of truth."""
    return [
        key
        for key, _ in sorted(SECTION_RULES.items(), key=lambda kv: kv[1].get("order", 999))
    ]


class SectionConfig(BaseModel):
    """Per-section editor state, defaulted for every catalog section."""

    visible: bool = True
    locked: bool = False
    page_break: bool = False
    generated_by: str = ""
    note: str = ""


class BrandingOverrides(BaseModel):
    """Branding overrides that win over org branding when set. Field names
    intentionally match Organization.Branding for a symmetric merge."""

    inherit_from_org: bool = True
    logo_url: str = ""
    primary_color: str = ""
    secondary_color: str = ""
    accent_color: str = ""
    font_family: str = ""
    company_name: str = ""


class Cover(BaseModel):
    title: str = ""
    subtitle: str = ""
    prepared_for: str = ""
    prepared_by: str = ""
    date: str = ""
    show_confidential: bool = True
    accent_style: str = "bar"


class HeaderFooter(BaseModel):
    left: str = ""
    center: str = ""
    right: str = "CONFIDENTIAL"
    show: bool = True
    show_page_numbers: bool = True


class PageSettings(BaseModel):
    page_size: str = "A4"
    margins_mm: dict[str, int] = Field(default_factory=_default_margins)


class ProposalDocument(BaseModel):
    """Full document definition (structure + branding + layout)."""

    template_id: str = DEFAULT_TEMPLATE_ID
    theme: str = DEFAULT_THEME
    section_order: list[str] = Field(default_factory=default_section_order)
    section_config: dict[str, SectionConfig] = Field(default_factory=dict)
    branding: BrandingOverrides = Field(default_factory=BrandingOverrides)
    cover: Cover = Field(default_factory=Cover)
    header: HeaderFooter = Field(default_factory=HeaderFooter)
    footer: HeaderFooter = Field(default_factory=HeaderFooter)
    page_settings: PageSettings = Field(default_factory=PageSettings)

    model_config = {"extra": "ignore"}


class ProposalSection(BaseModel):
    """Typed, editor-facing projection of one section (never persisted)."""

    key: str
    label: str
    order: int
    visible: bool = True
    section_type: str = SectionType.STRUCTURED.value
    editable: bool = True
    content: Any = None


def build_proposal_sections(
    sections: dict,
    document: ProposalDocument,
    labels: Optional[dict[str, str]] = None,
) -> list[ProposalSection]:
    """Project raw section dicts into ordered, typed ProposalSection views.

    Uses document.section_order first, then appends any legacy keys not present
    in the order so existing proposals keep every section visible/editable.
    """
    order = document.section_order or default_section_order()
    present = [k for k in order if k in sections]
    present.extend(k for k in sections if k not in order)

    out: list[ProposalSection] = []
    for index, key in enumerate(present):
        cfg = document.section_config.get(key)
        label = (labels or {}).get(key) or section_label(key)
        out.append(
            ProposalSection(
                key=key,
                label=label,
                order=index,
                visible=cfg.visible if cfg else True,
                section_type=detect_section_type(key, sections[key]),
                editable=not (cfg.locked if cfg else False),
                content=sections[key],
            )
        )
    return out


def build_document_from_legacy(
    *,
    sections: Optional[dict] = None,
    title: str = "",
    company_name: str = "",
    raw: Optional[dict] = None,
) -> ProposalDocument:
    """Materialize a full document definition from a legacy proposal doc.

    Every catalog section gets a SectionConfig (with its generating engine), so
    legacy proposals immediately behave like first-class edited documents.
    """
    sections = sections or (raw or {}).get("sections") or {}
    title = title or (raw or {}).get("title", "") or ""
    company_name = company_name or (raw or {}).get("company_name", "") or ""

    order = default_section_order()
    section_config = {
        key: SectionConfig(generated_by=rule.get("generated_by", ""))
        for key, rule in SECTION_RULES.items()
    }

    return ProposalDocument(
        template_id=DEFAULT_TEMPLATE_ID,
        theme=DEFAULT_THEME,
        section_order=order,
        section_config=section_config,
        branding=BrandingOverrides(company_name=company_name),
        cover=Cover(title=title),
        header=HeaderFooter(right="CONFIDENTIAL"),
        footer=HeaderFooter(show_page_numbers=True),
        page_settings=PageSettings(),
    )


def _deep_merge(base: dict, patch: dict) -> dict:
    """Recursively merge patch onto base; lists and primitives are replaced."""
    out = dict(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def apply_document_patch(document: ProposalDocument, patch: dict) -> ProposalDocument:
    """Sparse patch-merge of an editor PUT. Unknown keys are ignored;
    malformed values raise pydantic ValidationError."""
    merged = _deep_merge(document.model_dump(), patch)
    return ProposalDocument(**merged)


def with_canonical_order(document: ProposalDocument, sections: dict) -> ProposalDocument:
    """Return a copy whose section_order covers every present section, appending
    legacy/extra keys missing from the stored order. The editor contract always
    exposes a full, stable section_order (present + catalog sections)."""
    order = list(document.section_order)
    if sections:
        for key in sections:
            if key not in order:
                order.append(key)
    if order != document.section_order:
        return document.model_copy(update={"section_order": order})
    return document