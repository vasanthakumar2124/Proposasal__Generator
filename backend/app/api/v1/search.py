from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.middleware.tenant_context import TenantContext, get_tenant_context
from app.schemas.search import (
    ClientFilters,
    PaginatedSearchResult,
    ProjectFilters,
    ProposalFilters,
    RfpFilters,
    SearchParams,
    SearchResultItem,
    SortOrder,
)
from app.services.search_service import (
    global_search,
    search_clients,
    search_projects,
    search_proposals,
    search_rfps,
)

router = APIRouter()


@router.get("", response_model=PaginatedSearchResult[SearchResultItem])
async def search_all(
    query: str = Query("", max_length=200),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: str = Query("created_at"),
    sort_order: SortOrder = Query(SortOrder.desc),
    entity_types: Optional[str] = Query(None),
    ctx: TenantContext = Depends(get_tenant_context("proposal:read")),
):
    params = SearchParams(
        query=query,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    types_list = (
        [t.strip() for t in entity_types.split(",") if t.strip()]
        if entity_types
        else None
    )
    return await global_search(ctx.organization_id, params, entity_types=types_list)


@router.get("/proposals", response_model=PaginatedSearchResult[SearchResultItem])
async def search_proposals_endpoint(
    query: str = Query("", max_length=200),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: str = Query("created_at"),
    sort_order: SortOrder = Query(SortOrder.desc),
    status: Optional[str] = Query(None),
    outcome: Optional[str] = Query(None),
    client_id: Optional[str] = Query(None),
    project_id: Optional[str] = Query(None),
    created_from: Optional[datetime] = Query(None),
    created_to: Optional[datetime] = Query(None),
    ctx: TenantContext = Depends(get_tenant_context("proposal:read")),
):
    params = SearchParams(
        query=query, page=page, page_size=page_size, sort_by=sort_by, sort_order=sort_order
    )
    filters = ProposalFilters(
        status=status,
        outcome=outcome,
        client_id=client_id,
        project_id=project_id,
        created_from=created_from,
        created_to=created_to,
    )
    return await search_proposals(ctx.organization_id, params, filters=filters)


@router.get("/projects", response_model=PaginatedSearchResult[SearchResultItem])
async def search_projects_endpoint(
    query: str = Query("", max_length=200),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: str = Query("created_at"),
    sort_order: SortOrder = Query(SortOrder.desc),
    status: Optional[str] = Query(None),
    industry: Optional[str] = Query(None),
    client_id: Optional[str] = Query(None),
    workspace_id: Optional[str] = Query(None),
    created_from: Optional[datetime] = Query(None),
    created_to: Optional[datetime] = Query(None),
    ctx: TenantContext = Depends(get_tenant_context("project:read")),
):
    params = SearchParams(
        query=query, page=page, page_size=page_size, sort_by=sort_by, sort_order=sort_order
    )
    filters = ProjectFilters(
        status=status,
        industry=industry,
        client_id=client_id,
        workspace_id=workspace_id,
        created_from=created_from,
        created_to=created_to,
    )
    return await search_projects(ctx.organization_id, params, filters=filters)


@router.get("/clients", response_model=PaginatedSearchResult[SearchResultItem])
async def search_clients_endpoint(
    query: str = Query("", max_length=200),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: str = Query("created_at"),
    sort_order: SortOrder = Query(SortOrder.desc),
    industry: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    created_from: Optional[datetime] = Query(None),
    created_to: Optional[datetime] = Query(None),
    ctx: TenantContext = Depends(get_tenant_context("client:read")),
):
    params = SearchParams(
        query=query, page=page, page_size=page_size, sort_by=sort_by, sort_order=sort_order
    )
    filters = ClientFilters(
        industry=industry,
        status=status,
        created_from=created_from,
        created_to=created_to,
    )
    return await search_clients(ctx.organization_id, params, filters=filters)


@router.get("/rfps", response_model=PaginatedSearchResult[SearchResultItem])
async def search_rfps_endpoint(
    query: str = Query("", max_length=200),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: str = Query("created_at"),
    sort_order: SortOrder = Query(SortOrder.desc),
    project_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    created_from: Optional[datetime] = Query(None),
    created_to: Optional[datetime] = Query(None),
    ctx: TenantContext = Depends(get_tenant_context("project:read")),
):
    params = SearchParams(
        query=query, page=page, page_size=page_size, sort_by=sort_by, sort_order=sort_order
    )
    filters = RfpFilters(
        project_id=project_id,
        status=status,
        created_from=created_from,
        created_to=created_to,
    )
    return await search_rfps(ctx.organization_id, params, filters=filters)
