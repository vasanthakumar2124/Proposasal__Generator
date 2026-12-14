"""DocumentNormalizer: ProposalDocument + sections -> ProposalRenderModel.

Pure function -- no DB, RAG, LLM, HTTP, or filesystem access.
Logo resolution is delegated to an injected callable for testability.
"""
from __future__ import annotations

from typing import Any, Callable, Optional

from app.schemas.proposal_document import (
    ProposalDocument,
    detect_section_type,
    default_section_order,
    with_canonical_order,
)
from app.schemas.render_model import (
    ProposalRenderModel,
    RenderMetadata,
    RenderBranding,
    RenderCover,
    RenderHeaderFooter,
    RenderSection,
    DEFAULT_PRIMARY_COLOR,
    DEFAULT_SECONDARY_COLOR,
    DEFAULT_ACCENT_COLOR,
    DEFAULT_FONT_FAMILY,
)
from app.export.renderers.common import SECTION_LABELS

_SYSTEM_SECTIONS = frozenset({"cover_page", "table_of_contents"})


def _resolve_branding(
    *,
    document: ProposalDocument,
    org_branding: Optional[dict],
    logo_resolver: Callable[[str], str],
) -> RenderBranding:
    """Merge org defaults with document overrides; doc non-empty wins."""
    db = document.branding
    inherit = db.inherit_from_org

    if inherit and org_branding:
        base = {k: org_branding.get(k, "") for k in (
            "logo_url", "primary_color", "secondary_color",
            "accent_color", "font_family", "company_name",
        )}
    else:
        base = {k: "" for k in (
            "logo_url", "primary_color", "secondary_color",
            "accent_color", "font_family", "company_name",
        )}

    doc = {
        "logo_url": db.logo_url,
        "primary_color": db.primary_color,
        "secondary_color": db.secondary_color,
        "accent_color": db.accent_color,
        "font_family": db.font_family,
        "company_name": db.company_name,
    }
    for k in doc:
        if doc[k]:
            base[k] = doc[k]

    logo_uri = logo_resolver(base["logo_url"]) if base["logo_url"] else ""

    return RenderBranding(
        logo_data_uri=logo_uri,
        company_name=base["company_name"],
        primary_color=base["primary_color"] or DEFAULT_PRIMARY_COLOR,
        secondary_color=base["secondary_color"] or DEFAULT_SECONDARY_COLOR,
        accent_color=base["accent_color"] or DEFAULT_ACCENT_COLOR,
        font_family=base["font_family"] or DEFAULT_FONT_FAMILY,
    )


def _build_sections(
    document: ProposalDocument,
    sections: dict,
) -> list[RenderSection]:
    """Build visible section list in canonical order."""
    order = document.section_order or default_section_order()
    present = [k for k in order if k in sections]
    present.extend(k for k in sections if k not in order)

    out: list[RenderSection] = []
    for idx, key in enumerate(present):
        if key in _SYSTEM_SECTIONS:
            continue
        cfg = document.section_config.get(key)
        visible = cfg.visible if cfg else True
        if not visible:
            continue
        label = SECTION_LABELS.get(key, key.replace("_", " ").title())
        content = sections.get(key)
        section_type = detect_section_type(key, content) if content is not None else "structured"
        out.append(RenderSection(
            key=key,
            label=label,
            order=idx,
            visible=True,
            page_break=cfg.page_break if cfg else False,
            section_type=section_type,
            content=content,
        ))
    return out


def _build_cover(document: ProposalDocument, title: str) -> RenderCover:
    c = document.cover
    return RenderCover(
        title=c.title or title or "",
        subtitle=c.subtitle,
        prepared_for=c.prepared_for,
        prepared_by=c.prepared_by,
        date=c.date,
        show_confidential=c.show_confidential,
        accent_style=c.accent_style,
    )


def _build_metadata(
    cover: RenderCover,
    title: str,
    version: Any,
    status: str,
    proposal_id: str,
) -> RenderMetadata:
    return RenderMetadata(
        proposal_title=cover.title or title or "Proposal",
        subtitle=cover.subtitle,
        prepared_for=cover.prepared_for or "Client",
        prepared_by=cover.prepared_by or "",
        date=cover.date,
        version=str(version),
        status=status,
        proposal_id=proposal_id,
    )


def _build_header(hf: Any) -> RenderHeaderFooter:
    if hf is None:
        return RenderHeaderFooter()
    return RenderHeaderFooter(
        left=getattr(hf, "left", "") or "",
        center=getattr(hf, "center", "") or "",
        right=getattr(hf, "right", "") or "CONFIDENTIAL",
        show=getattr(hf, "show", True),
        show_page_numbers=getattr(hf, "show_page_numbers", True),
    )


def build_render_model(
    *,
    document: object,
    sections: dict,
    title: str = "",
    version: Any = 1,
    status: str = "draft",
    org_branding: Optional[dict] = None,
    logo_resolver: Optional[Callable[[str], str]] = None,
    proposal_id: str = "",
) -> ProposalRenderModel:
    """Build a deterministic render model from a ProposalDocument + sections.

    *document* may be a ProposalDocument instance or a plain dict.
    *logo_resolver* maps a logo path/URL to a data URI string.
    """
    if isinstance(document, dict):
        doc = ProposalDocument(**document)
    else:
        doc = document

    doc = with_canonical_order(doc, sections)
    _resolver = logo_resolver or (lambda url: "")

    branding = _resolve_branding(
        document=doc,
        org_branding=org_branding,
        logo_resolver=_resolver,
    )

    rendered = _build_sections(doc, sections)
    cover = _build_cover(doc, title)
    metadata = _build_metadata(cover, title, version, status, proposal_id)
    if not metadata.prepared_by and branding.company_name:
        metadata.prepared_by = branding.company_name

    header = _build_header(doc.header)
    footer = _build_header(doc.footer)

    ps = doc.page_settings
    return ProposalRenderModel(
        template_id=doc.template_id,
        theme=doc.theme,
        metadata=metadata,
        branding=branding,
        cover=cover,
        header=header,
        footer=footer,
        page_size=ps.page_size,
        margins_mm=ps.margins_mm,
        sections=rendered,
    )


def build_render_model_from_payload(
    payload: dict,
    *,
    org_branding: Optional[dict] = None,
    logo_resolver: Optional[Callable[[str], str]] = None,
) -> ProposalRenderModel:
    """Build a render model from the get_document() payload dict."""
    doc = payload.get("document", {})
    sections = payload.get("sections", {})
    title = payload.get("title", "")
    version = payload.get("version", 1)
    status = payload.get("status", "draft")
    proposal_id = payload.get("_id", "")

    return build_render_model(
        document=doc,
        sections=sections,
        title=title,
        version=version,
        status=status,
        org_branding=org_branding,
        logo_resolver=logo_resolver,
        proposal_id=proposal_id,
    )
