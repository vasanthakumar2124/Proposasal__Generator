"""Search & Advanced Filtering schemas.

Defines typed request/response models for the unified search API.
All search is tenant-scoped via TenantContext — no organization_id
is accepted from the client.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Generic, Literal, Optional, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")


class SortOrder(str, Enum):
    asc = "asc"
    desc = "desc"


class EntityType(str, Enum):
    proposal = "proposal"
    project = "project"
    client = "client"
    rfp = "rfp"


# ── Search parameters ──────────────────────────────────────────────


class SearchParams(BaseModel):
    """Base search parameters shared across all entity types."""

    query: str = Field("", max_length=200, description="Free-text search query")
    page: int = Field(1, ge=1, description="Page number (1-indexed)")
    page_size: int = Field(20, ge=1, le=100, description="Results per page")
    sort_by: str = Field("created_at", description="Field to sort by")
    sort_order: SortOrder = Field(SortOrder.desc, description="Sort direction")


class ProposalFilters(BaseModel):
    """Filters specific to proposal search."""

    status: Optional[str] = Field(None, description="Filter by proposal status")
    outcome: Optional[str] = Field(None, description="Filter by proposal outcome")
    client_id: Optional[str] = Field(None, description="Filter by client ID")
    project_id: Optional[str] = Field(None, description="Filter by project ID")
    created_from: Optional[datetime] = Field(None, description="Created after (inclusive)")
    created_to: Optional[datetime] = Field(None, description="Created before (inclusive)")


class ProjectFilters(BaseModel):
    """Filters specific to project search."""

    status: Optional[str] = Field(None, description="Filter by project status")
    industry: Optional[str] = Field(None, description="Filter by industry")
    client_id: Optional[str] = Field(None, description="Filter by client ID")
    workspace_id: Optional[str] = Field(None, description="Filter by workspace ID")
    created_from: Optional[datetime] = Field(None, description="Created after (inclusive)")
    created_to: Optional[datetime] = Field(None, description="Created before (inclusive)")


class ClientFilters(BaseModel):
    """Filters specific to client search."""

    industry: Optional[str] = Field(None, description="Filter by industry")
    status: Optional[str] = Field(None, description="Filter by status (active/deleted)")
    created_from: Optional[datetime] = Field(None, description="Created after (inclusive)")
    created_to: Optional[datetime] = Field(None, description="Created before (inclusive)")


class RfpFilters(BaseModel):
    """Filters specific to RFP search."""

    project_id: Optional[str] = Field(None, description="Filter by project ID")
    status: Optional[str] = Field(None, description="Filter by RFP status")
    created_from: Optional[datetime] = Field(None, description="Created after (inclusive)")
    created_to: Optional[datetime] = Field(None, description="Created before (inclusive)")


# ── Sort allowlists ────────────────────────────────────────────────

PROPOSAL_SORT_FIELDS = frozenset({"created_at", "updated_at", "title", "status", "outcome"})
PROJECT_SORT_FIELDS = frozenset({"created_at", "updated_at", "name", "status", "industry", "budget"})
CLIENT_SORT_FIELDS = frozenset({"created_at", "updated_at", "name", "industry"})
RFP_SORT_FIELDS = frozenset({"created_at", "updated_at", "filename"})


# ── Response models ────────────────────────────────────────────────


class PaginatedSearchResult(BaseModel, Generic[T]):
    """Standard paginated response for any entity search."""

    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int


class SearchResultItem(BaseModel):
    """A single item in a cross-entity search result."""

    entity_type: EntityType
    id: str
    title: str
    subtitle: str = ""
    status: str = ""
    created_at: Optional[datetime] = None
    url: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)
