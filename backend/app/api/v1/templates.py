from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.middleware.tenant_context import TenantContext, get_tenant_context
from app.schemas.common import PaginatedResponse
from app.schemas.template import (
    TemplateCreateRequest,
    TemplateResponse,
    TemplateUpdateRequest,
)
from app.services.template_service import template_service

router = APIRouter()


@router.get("", response_model=PaginatedResponse[TemplateResponse])
async def list_templates(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status: Optional[str] = Query(None),
    ctx: TenantContext = Depends(get_tenant_context("template:read")),
):
    items = await template_service.list_templates(
        ctx.organization_id, skip=skip, limit=limit, status=status
    )
    return PaginatedResponse(items=items, total=len(items), skip=skip, limit=limit)


@router.get("/system", response_model=list[TemplateResponse])
async def list_system_templates(
    ctx: TenantContext = Depends(get_tenant_context("template:read")),
):
    return await template_service.list_system_templates()


@router.get("/{template_id}", response_model=TemplateResponse)
async def get_template(
    template_id: str,
    ctx: TenantContext = Depends(get_tenant_context("template:read")),
):
    return await template_service.get_template(template_id, ctx.organization_id)


@router.post("", response_model=TemplateResponse, status_code=201)
async def create_template(
    body: TemplateCreateRequest,
    ctx: TenantContext = Depends(get_tenant_context("template:create")),
):
    return await template_service.create_template(body, ctx.organization_id, ctx.user.id)


@router.put("/{template_id}", response_model=TemplateResponse)
async def update_template(
    template_id: str,
    body: TemplateUpdateRequest,
    ctx: TenantContext = Depends(get_tenant_context("template:update")),
):
    return await template_service.update_template(
        template_id, body, ctx.organization_id, ctx.user.id
    )


@router.delete("/{template_id}")
async def delete_template(
    template_id: str,
    ctx: TenantContext = Depends(get_tenant_context("template:delete")),
):
    deleted = await template_service.delete_template(
        template_id, ctx.organization_id, ctx.user.id
    )
    return {"deleted": deleted}


@router.post("/{template_id}/duplicate", response_model=TemplateResponse, status_code=201)
async def duplicate_template(
    template_id: str,
    ctx: TenantContext = Depends(get_tenant_context("template:create")),
):
    return await template_service.duplicate_template(
        template_id, ctx.organization_id, ctx.user.id
    )


@router.post("/{template_id}/set-default", response_model=TemplateResponse)
async def set_default_template(
    template_id: str,
    ctx: TenantContext = Depends(get_tenant_context("template:update")),
):
    return await template_service.set_default(template_id, ctx.organization_id, ctx.user.id)


@router.get("/{template_id}/instantiate")
async def instantiate_template(
    template_id: str,
    ctx: TenantContext = Depends(get_tenant_context("template:read")),
):
    return await template_service.instantiate_template(template_id, ctx.organization_id)
