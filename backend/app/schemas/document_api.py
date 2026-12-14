"""Phase 11.1: typed request/response schemas for the ProposalDocument editor API.

The PUT endpoint accepts sparse patches only — the client never needs to send
the full document back. All patch models are all-optional so unset keys are
simply merged into the existing proposal document by ProposalService.
"""

from __future__ import annotations

import re
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator

from app.schemas.proposal_document import ProposalDocument, ProposalSection


# ---- Patch sub-models (every field optional) ------------------------------


class SectionConfigPatch(BaseModel):
    visible: Optional[bool] = None
    locked: Optional[bool] = None
    page_break: Optional[bool] = None
    generated_by: Optional[str] = None
    note: Optional[str] = None

    model_config = {"extra": "forbid"}


HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{3,8}$")


class BrandingOverridesPatch(BaseModel):
    inherit_from_org: Optional[bool] = None
    logo_url: Optional[str] = None
    primary_color: Optional[str] = None
    secondary_color: Optional[str] = None
    accent_color: Optional[str] = None
    font_family: Optional[str] = None
    company_name: Optional[str] = None

    model_config = {"extra": "forbid"}

    @field_validator("primary_color", "secondary_color", "accent_color")
    @classmethod
    def _validate_color(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not HEX_COLOR.match(v):
            raise ValueError(f"Colors must be hex values like #RRGGBB, got: {v!r}")
        return v


class CoverPatch(BaseModel):
    title: Optional[str] = None
    subtitle: Optional[str] = None
    prepared_for: Optional[str] = None
    prepared_by: Optional[str] = None
    date: Optional[str] = None
    show_confidential: Optional[bool] = None
    accent_style: Optional[str] = None

    model_config = {"extra": "forbid"}


class HeaderFooterPatch(BaseModel):
    left: Optional[str] = None
    center: Optional[str] = None
    right: Optional[str] = None
    show: Optional[bool] = None
    show_page_numbers: Optional[bool] = None

    model_config = {"extra": "forbid"}


class PageSettingsPatch(BaseModel):
    page_size: Optional[str] = None
    margins_mm: Optional[dict] = None

    model_config = {"extra": "forbid"}


class DocumentUpdateRequest(BaseModel):
    """Sparse patch for PUT /proposals/{id}/document."""

    title: Optional[str] = Field(None, min_length=1, max_length=500)
    template_id: Optional[str] = None
    theme: Optional[str] = None
    section_order: Optional[list[str]] = None
    section_config: Optional[dict[str, SectionConfigPatch]] = None
    branding: Optional[BrandingOverridesPatch] = None
    cover: Optional[CoverPatch] = None
    header: Optional[HeaderFooterPatch] = None
    footer: Optional[HeaderFooterPatch] = None
    page_settings: Optional[PageSettingsPatch] = None

    model_config = {"extra": "forbid"}

    def to_patch(self) -> tuple[dict, Optional[str]]:
        """Build the ``{document: {...}, title: ...}`` dict consumed by
        ProposalService.save_document, dropping unset fields so the merge is
        sparse and never wipes untouched values."""
        patch: dict = {}
        if self.template_id is not None:
            patch["template_id"] = self.template_id
        if self.theme is not None:
            patch["theme"] = self.theme
        if self.section_order is not None:
            patch["section_order"] = list(self.section_order)
        if self.section_config is not None:
            patch["section_config"] = {
                key: value.model_dump(exclude_unset=True, exclude_none=True)
                for key, value in self.section_config.items()
            }
        if self.branding is not None:
            patch["branding"] = self.branding.model_dump(exclude_unset=True, exclude_none=True)
        if self.cover is not None:
            patch["cover"] = self.cover.model_dump(exclude_unset=True, exclude_none=True)
        if self.header is not None:
            patch["header"] = self.header.model_dump(exclude_unset=True, exclude_none=True)
        if self.footer is not None:
            patch["footer"] = self.footer.model_dump(exclude_unset=True, exclude_none=True)
        if self.page_settings is not None:
            patch["page_settings"] = self.page_settings.model_dump(exclude_unset=True, exclude_none=True)
        return patch, self.title


class SectionPatchRequest(BaseModel):
    """Per-section patch for PATCH /proposals/{id}/document/sections/{section}."""

    content: Any = None
    visible: Optional[bool] = None
    locked: Optional[bool] = None
    page_break: Optional[bool] = None
    generated_by: Optional[str] = None
    note: Optional[str] = None


class ReorderRequest(BaseModel):
    order: list[str] = Field(..., min_length=1)


# ---- Response contract ----------------------------------------------------


class DocumentResponse(BaseModel):
    """Stable editor payload returned by GET/PUT document, per-section patch
    and reorder. Mirrors ProposalService.get_document's output shape."""

    id: str = Field(alias="_id")
    organization_id: str
    project_id: Optional[str] = None
    client_id: Optional[str] = None
    title: str
    version: int
    status: str
    sections: dict
    document: ProposalDocument
    sections_typed: list[ProposalSection]

    model_config = {"populate_by_name": True, "from_attributes": True}