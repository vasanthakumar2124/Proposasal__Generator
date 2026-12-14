"""Template schema — organization-scoped reusable proposal configurations.

A Template stores the same configuration as a ProposalDocument (sections, theme,
branding, cover, header/footer, page settings). On "Use template", the config is
**copied** into the proposal — not a live reference. Template edits never mutate
existing proposals.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.proposal_document import (
    DEFAULT_THEME,
    BrandingOverrides,
    Cover,
    HeaderFooter,
    PageSettings,
    SectionConfig,
    default_section_order,
)


class TemplateCategory(str, Enum):
    EXECUTIVE = "executive"
    FULL = "full"
    RFP = "rfp"
    TECHNICAL = "technical"
    STAFFING = "staffing"
    CUSTOM = "custom"


class TemplateStatus(str, Enum):
    ACTIVE = "active"
    ARCHIVED = "archived"


class Template(BaseModel):
    """A persisted template document in the ``templates`` collection."""

    id: str = ""
    organization_id: str = ""
    name: str = ""
    description: str = ""
    category: str = TemplateCategory.CUSTOM.value
    status: str = TemplateStatus.ACTIVE.value
    version: int = 1
    is_default: bool = False
    is_system: bool = False  # True for built-in templates

    section_order: list[str] = Field(default_factory=default_section_order)
    section_config: dict[str, SectionConfig] = Field(default_factory=dict)
    theme: str = DEFAULT_THEME
    branding: BrandingOverrides = Field(default_factory=BrandingOverrides)
    cover: Cover = Field(default_factory=Cover)
    header: HeaderFooter = Field(default_factory=HeaderFooter)
    footer: HeaderFooter = Field(default_factory=HeaderFooter)
    page_settings: PageSettings = Field(default_factory=PageSettings)

    created_by: str = ""
    updated_by: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"extra": "ignore"}


class TemplateCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = ""
    category: str = TemplateCategory.CUSTOM.value
    section_order: list[str] = Field(default_factory=default_section_order)
    section_config: dict[str, SectionConfig] = Field(default_factory=dict)
    theme: str = DEFAULT_THEME
    branding: BrandingOverrides = Field(default_factory=BrandingOverrides)
    cover: Cover = Field(default_factory=Cover)
    header: HeaderFooter = Field(default_factory=HeaderFooter)
    footer: HeaderFooter = Field(default_factory=HeaderFooter)
    page_settings: PageSettings = Field(default_factory=PageSettings)

    model_config = {"extra": "ignore"}


class TemplateUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    category: Optional[str] = None
    section_order: Optional[list[str]] = None
    section_config: Optional[dict[str, SectionConfig]] = None
    theme: Optional[str] = None
    branding: Optional[BrandingOverrides] = None
    cover: Optional[Cover] = None
    header: Optional[HeaderFooter] = None
    footer: Optional[HeaderFooter] = None
    page_settings: Optional[PageSettings] = None

    model_config = {"extra": "ignore"}


class TemplateResponse(BaseModel):
    id: str
    organization_id: str
    name: str
    description: str
    category: str
    status: str
    version: int
    is_default: bool
    is_system: bool
    section_order: list[str]
    section_config: dict[str, SectionConfig]
    theme: str
    branding: BrandingOverrides
    cover: Cover
    header: HeaderFooter
    footer: HeaderFooter
    page_settings: PageSettings
    created_by: str
    updated_by: str
    created_at: datetime
    updated_at: datetime
