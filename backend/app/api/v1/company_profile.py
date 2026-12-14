from fastapi import APIRouter, Depends, HTTPException

from app.infrastructure.di.container import get_service
from app.middleware.tenant_context import TenantContext, get_tenant_context
from app.schemas.company_profile import (
    CompanyProfileCreateRequest,
    CompanyProfileResponse,
    CompanyProfileUpdateRequest,
)
from app.services.company_profile_service import CompanyProfileService

router = APIRouter()


@router.get("", response_model=CompanyProfileResponse)
async def get_company_profile(
    ctx: TenantContext = Depends(get_tenant_context("settings:read")),
    svc: CompanyProfileService = Depends(get_service(CompanyProfileService)),
):
    profile = await svc.get_profile(ctx.organization_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Company profile not found")
    return CompanyProfileResponse(**profile.model_dump(by_alias=True))


@router.post("", response_model=CompanyProfileResponse, status_code=201)
async def create_company_profile(
    body: CompanyProfileCreateRequest,
    ctx: TenantContext = Depends(get_tenant_context("settings:update")),
    svc: CompanyProfileService = Depends(get_service(CompanyProfileService)),
):
    profile = await svc.create_profile(
        body.model_dump(exclude_unset=True), ctx.organization_id, ctx.user.id
    )
    return CompanyProfileResponse(**profile.model_dump(by_alias=True))


@router.put("", response_model=CompanyProfileResponse)
async def update_company_profile(
    body: CompanyProfileUpdateRequest,
    ctx: TenantContext = Depends(get_tenant_context("settings:update")),
    svc: CompanyProfileService = Depends(get_service(CompanyProfileService)),
):
    existing = await svc.get_profile(ctx.organization_id)
    if not existing:
        profile = await svc.create_profile(
            body.model_dump(exclude_unset=True, exclude_none=True),
            ctx.organization_id,
            ctx.user.id,
        )
    else:
        profile = await svc.update_profile(
            existing.id, body.model_dump(exclude_unset=True)
        )
    return CompanyProfileResponse(**profile.model_dump(by_alias=True))
