"""Deterministic rendering snapshot of a ProposalDocument plus its section content.

Single source of truth for the preview, HTML export, PDF (WeasyPrint), and
DOCX/PPTX: renderers consume ONE immutable ProposalRenderModel instead of the
raw DB document. Rendering is a pure function of this model — no DB, RAG, LLM,
HTTP, or filesystem access happens while laying out a page.

Built from a ProposalDocument by app.render.normalizer; never persisted.
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field

from app.schemas.proposal_document import DEFAULT_MARGINS_MM

# Branding defaults mirror the WeasyPrint template palette.
DEFAULT_PRIMARY_COLOR = "#1a56db"
DEFAULT_SECONDARY_COLOR = "#1a365d"
DEFAULT_ACCENT_COLOR = "#d97706"
DEFAULT_FONT_FAMILY = "'Helvetica Neue', Helvetica, Arial, sans-serif"


def _default_margins() -> dict[str, int]:
    return dict(DEFAULT_MARGINS_MM)


class RenderMetadata(BaseModel):
    """Cover / document metadata exactly as the templates expect."""

    proposal_title: str = "Proposal"
    subtitle: str = ""
    prepared_for: str = "Client"
    prepared_by: str = "Company"
    date: str = ""
    version: str = "1.0"
    status: str = "Draft"
    proposal_id: str = ""
    source: str = ""


class RenderBranding(BaseModel):
    """Resolved branding — org defaults already merged, document overrides win."""

    logo_data_uri: str = ""
    company_name: str = ""
    primary_color: str = DEFAULT_PRIMARY_COLOR
    secondary_color: str = DEFAULT_SECONDARY_COLOR
    accent_color: str = DEFAULT_ACCENT_COLOR
    font_family: str = DEFAULT_FONT_FAMILY


class RenderCover(BaseModel):
    title: str = ""
    subtitle: str = ""
    prepared_for: str = ""
    prepared_by: str = ""
    date: str = ""
    show_confidential: bool = True
    accent_style: str = "bar"


class RenderHeaderFooter(BaseModel):
    left: str = ""
    center: str = ""
    right: str = ""
    show: bool = True
    show_page_numbers: bool = True


class RenderSection(BaseModel):
    """One content section in canonical render order."""

    key: str
    label: str
    order: int = 0
    visible: bool = True
    page_break: bool = False
    section_type: str = "structured"
    content: Any = None


class ProposalRenderModel(BaseModel):
    """Immutable snapshot consumed by every renderer."""

    template_id: str = "default"
    theme: str = "default"
    metadata: RenderMetadata = Field(default_factory=RenderMetadata)
    branding: RenderBranding = Field(default_factory=RenderBranding)
    cover: RenderCover = Field(default_factory=RenderCover)
    header: RenderHeaderFooter = Field(default_factory=RenderHeaderFooter)
    footer: RenderHeaderFooter = Field(default_factory=RenderHeaderFooter)
    page_size: str = "A4"
    margins_mm: dict[str, int] = Field(default_factory=_default_margins)
    sections: list[RenderSection] = Field(default_factory=list)

    model_config = {"extra": "ignore"}

    def to_proposal_dict(self) -> dict:
        """Flatten back to the {metadata, <section>: content} shape the existing
        HTML/PDF/DOCX/PPTX renderers consume (system sections excluded)."""
        out: dict[str, Any] = {
            "metadata": {
                **self.metadata.model_dump(),
                "company_name": self.branding.company_name,
                "company_logo": self.branding.logo_data_uri,
            }
        }
        for section in self.sections:
            if not section.visible:
                continue
            out[section.key] = section.content
        return out

    def content_sections(self) -> list[RenderSection]:
        return [s for s in self.sections if s.visible]