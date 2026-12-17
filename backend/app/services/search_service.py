"""Unified search service.

Provides tenant-scoped, permission-aware search across proposals,
projects, clients, and RFPs.  Uses case-insensitive regex matching
for text search (safe for MongoDB without Atlas Search).

All methods receive an org_id from TenantContext — never from the client.
"""

import logging
import math
import re
from datetime import datetime
from typing import Any, Optional

from app.infrastructure.database.mongodb import get_database
from app.schemas.search import (
    CLIENT_SORT_FIELDS,
    PaginatedSearchResult,
    ProposalFilters,
    ProjectFilters,
    ClientFilters,
    ClientFilters as ClientFilterSchema,
    RfpFilters,
    PROJECT_SORT_FIELDS,
    PROPOSAL_SORT_FIELDS,
    RFP_SORT_FIELDS,
    SearchParams,
    SearchResultItem,
    SortOrder,
)

logger = logging.getLogger("proposalcraft.search")

# ── Helpers ────────────────────────────────────────────────────────

MAX_PAGE_SIZE = 100


def _sanitize_regex(text: str) -> str:
    """Escape user input for safe use in MongoDB $regex queries."""
    text = text.strip()
    if not text:
        return ""
    return re.escape(text)


def _build_text_filter(query: str, fields: list[str]) -> dict | None:
    """Build a case-insensitive $or regex filter across multiple fields."""
    sanitized = _sanitize_regex(query)
    if not sanitized:
        return None
    return {"$or": [{f: {"$regex": sanitized, "$options": "i"}} for f in fields]}


def _build_date_filter(
    created_from: Optional[datetime],
    created_to: Optional[datetime],
    field: str = "created_at",
) -> dict:
    """Build a date range filter."""
    conditions: dict[str, Any] = {}
    if created_from:
        conditions["$gte"] = created_from
    if created_to:
        conditions["$lte"] = created_to
    if conditions:
        return {field: conditions}
    return {}


def _validate_sort(field: str, order: SortOrder, allowed: frozenset, default: str = "created_at") -> list:
    """Return a MongoDB sort specification, falling back to default on invalid field."""
    if field not in allowed:
        field = default
    direction = -1 if order == SortOrder.desc else 1
    return [(field, direction)]


def _paginate(total: int, page: int, page_size: int) -> dict:
    """Compute pagination metadata."""
    total_pages = max(1, math.ceil(total / page_size))
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


def _safe_skip(page: int, page_size: int) -> int:
    """Compute skip from 1-indexed page."""
    return (page - 1) * page_size


# ── Proposal Search ────────────────────────────────────────────────


async def search_proposals(
    org_id: str,
    params: SearchParams,
    filters: ProposalFilters | None = None,
) -> PaginatedSearchResult[SearchResultItem]:
    """Search proposals within the tenant."""
    db = await get_database()

    base_match: dict[str, Any] = {
        "organization_id": org_id,
        "is_archived": {"$ne": True},
        "status": {"$ne": "archived"},
    }

    # Text search across title
    if params.query:
        text_filter = _build_text_filter(params.query, ["title"])
        if text_filter:
            base_match.update(text_filter)

    # Apply filters
    if filters:
        if filters.status:
            base_match["status"] = filters.status
        if filters.outcome:
            base_match["outcome"] = filters.outcome
        if filters.client_id:
            base_match["client_id"] = filters.client_id
        if filters.project_id:
            base_match["project_id"] = filters.project_id
        base_match.update(_build_date_filter(filters.created_from, filters.created_to))

    pipeline = [
        {"$match": base_match},
        {"$count": "total"},
    ]

    count_result = await db.proposals.aggregate(pipeline).to_list(1)
    total = count_result[0]["total"] if count_result else 0

    skip = _safe_skip(params.page, params.page_size)
    sort_spec = _validate_sort(params.sort_by, params.sort_order, PROPOSAL_SORT_FIELDS)

    cursor = (
        db.proposals.find(base_match)
        .sort(sort_spec)
        .skip(skip)
        .limit(params.page_size)
    )
    docs = await cursor.to_list(params.page_size)

    items = [
        SearchResultItem(
            entity_type="proposal",
            id=str(doc["_id"]),
            title=doc.get("title", "Untitled"),
            subtitle=f"Status: {doc.get('status', 'draft')}",
            status=doc.get("status", "draft"),
            created_at=doc.get("created_at"),
            url=f"/proposals/{doc['_id']}",
            metadata={
                "outcome": doc.get("outcome"),
                "client_id": doc.get("client_id"),
                "project_id": doc.get("project_id"),
            },
        )
        for doc in docs
    ]

    return PaginatedSearchResult(items=items, **_paginate(total, params.page, params.page_size))


# ── Project Search ─────────────────────────────────────────────────


async def search_projects(
    org_id: str,
    params: SearchParams,
    filters: ProjectFilters | None = None,
) -> PaginatedSearchResult[SearchResultItem]:
    """Search projects within the tenant."""
    db = await get_database()

    base_match: dict[str, Any] = {
        "organization_id": org_id,
        "is_archived": {"$ne": True},
        "status": {"$ne": "archived"},
    }

    if params.query:
        text_filter = _build_text_filter(params.query, ["name", "description"])
        if text_filter:
            base_match.update(text_filter)

    if filters:
        if filters.status:
            base_match["status"] = filters.status
        if filters.industry:
            base_match["industry"] = filters.industry
        if filters.client_id:
            base_match["client_id"] = filters.client_id
        if filters.workspace_id:
            base_match["workspace_id"] = filters.workspace_id
        base_match.update(_build_date_filter(filters.created_from, filters.created_to))

    count_result = await db.projects.aggregate([
        {"$match": base_match},
        {"$count": "total"},
    ]).to_list(1)
    total = count_result[0]["total"] if count_result else 0

    skip = _safe_skip(params.page, params.page_size)
    sort_spec = _validate_sort(params.sort_by, params.sort_order, PROJECT_SORT_FIELDS)

    cursor = (
        db.projects.find(base_match)
        .sort(sort_spec)
        .skip(skip)
        .limit(params.page_size)
    )
    docs = await cursor.to_list(params.page_size)

    items = [
        SearchResultItem(
            entity_type="project",
            id=str(doc["_id"]),
            title=doc.get("name", "Untitled"),
            subtitle=doc.get("description", "")[:100] if doc.get("description") else "",
            status=doc.get("status", "draft"),
            created_at=doc.get("created_at"),
            url=f"/projects/{doc['_id']}/hub",
            metadata={
                "industry": doc.get("industry"),
                "client_id": doc.get("client_id"),
                "budget": doc.get("budget"),
            },
        )
        for doc in docs
    ]

    return PaginatedSearchResult(items=items, **_paginate(total, params.page, params.page_size))


# ── Client Search ──────────────────────────────────────────────────


async def search_clients(
    org_id: str,
    params: SearchParams,
    filters: ClientFilterSchema | None = None,
) -> PaginatedSearchResult[SearchResultItem]:
    """Search clients within the tenant."""
    db = await get_database()

    base_match: dict[str, Any] = {
        "organization_id": org_id,
        "is_archived": {"$ne": True},
        "status": {"$ne": "archived"},
    }

    if params.query:
        text_filter = _build_text_filter(params.query, ["name", "contact_name", "industry"])
        if text_filter:
            base_match.update(text_filter)

    if filters:
        if filters.industry:
            base_match["industry"] = filters.industry
        if filters.status:
            base_match["status"] = filters.status
        base_match.update(_build_date_filter(filters.created_from, filters.created_to))

    count_result = await db.clients.aggregate([
        {"$match": base_match},
        {"$count": "total"},
    ]).to_list(1)
    total = count_result[0]["total"] if count_result else 0

    skip = _safe_skip(params.page, params.page_size)
    sort_spec = _validate_sort(params.sort_by, params.sort_order, CLIENT_SORT_FIELDS)

    cursor = (
        db.clients.find(base_match)
        .sort(sort_spec)
        .skip(skip)
        .limit(params.page_size)
    )
    docs = await cursor.to_list(params.page_size)

    items = [
        SearchResultItem(
            entity_type="client",
            id=str(doc["_id"]),
            title=doc.get("name", "Untitled"),
            subtitle=doc.get("contact_name", "") or doc.get("industry", ""),
            status=doc.get("status", "active"),
            created_at=doc.get("created_at"),
            url=f"/clients",
            metadata={
                "industry": doc.get("industry"),
                "contact_email": doc.get("contact_email"),
            },
        )
        for doc in docs
    ]

    return PaginatedSearchResult(items=items, **_paginate(total, params.page, params.page_size))


# ── RFP Search ─────────────────────────────────────────────────────


async def search_rfps(
    org_id: str,
    params: SearchParams,
    filters: RfpFilters | None = None,
) -> PaginatedSearchResult[SearchResultItem]:
    """Search RFPs within the tenant."""
    db = await get_database()

    base_match: dict[str, Any] = {
        "organization_id": org_id,
        "is_archived": {"$ne": True},
        "status": {"$ne": "archived"},
    }

    if params.query:
        text_filter = _build_text_filter(params.query, ["filename", "extraction.title"])
        if text_filter:
            base_match.update(text_filter)

    if filters:
        if filters.project_id:
            base_match["project_id"] = filters.project_id
        if filters.status:
            base_match["status"] = filters.status
        base_match.update(_build_date_filter(filters.created_from, filters.created_to))

    count_result = await db.rfps.aggregate([
        {"$match": base_match},
        {"$count": "total"},
    ]).to_list(1)
    total = count_result[0]["total"] if count_result else 0

    skip = _safe_skip(params.page, params.page_size)
    sort_spec = _validate_sort(params.sort_by, params.sort_order, RFP_SORT_FIELDS)

    cursor = (
        db.rfps.find(base_match)
        .sort(sort_spec)
        .skip(skip)
        .limit(params.page_size)
    )
    docs = await cursor.to_list(params.page_size)

    items = [
        SearchResultItem(
            entity_type="rfp",
            id=str(doc["_id"]),
            title=doc.get("filename", "Untitled RFP"),
            subtitle=doc.get("extraction", {}).get("title", ""),
            status=doc.get("status", "extracted"),
            created_at=doc.get("created_at"),
            url=f"/projects/{doc.get('project_id', '')}/hub",
            metadata={
                "project_id": doc.get("project_id"),
                "filename": doc.get("filename"),
            },
        )
        for doc in docs
    ]

    return PaginatedSearchResult(items=items, **_paginate(total, params.page, params.page_size))


# ── Global Search ──────────────────────────────────────────────────


async def global_search(
    org_id: str,
    params: SearchParams,
    entity_types: list[str] | None = None,
) -> PaginatedSearchResult[SearchResultItem]:
    """Search across all entity types within the tenant.

    Results are interleaved by created_at (newest first) across entity types.
    When entity_types is provided, only those types are searched.
    """
    db = await get_database()

    types_to_search = set(entity_types) if entity_types else {"proposal", "project", "client", "rfp"}

    all_items: list[SearchResultItem] = []

    if "proposal" in types_to_search:
        result = await search_proposals(org_id, params)
        all_items.extend(result.items)

    if "project" in types_to_search:
        result = await search_projects(org_id, params)
        all_items.extend(result.items)

    if "client" in types_to_search:
        result = await search_clients(org_id, params)
        all_items.extend(result.items)

    if "rfp" in types_to_search:
        result = await search_rfps(org_id, params)
        all_items.extend(result.items)

    # Sort all results by created_at
    all_items.sort(
        key=lambda x: x.created_at or datetime.min.replace(tzinfo=None),
        reverse=(params.sort_order == SortOrder.desc),
    )

    # Apply pagination to the merged results
    total = len(all_items)
    skip = _safe_skip(params.page, params.page_size)
    paginated_items = all_items[skip : skip + params.page_size]

    return PaginatedSearchResult(items=paginated_items, **_paginate(total, params.page, params.page_size))
