from fastapi import APIRouter, Depends, Query

from app.api.v2.projects import router as projects_router
from app.api.v2.proposals import router as proposals_router
from app.middleware.tenant_context import TenantContext, get_tenant_context
from app.services.proposal_collab_service import collab_service
from app.services.rfp_service import rfp_service

api_v2_router = APIRouter(prefix="/api/v2")

api_v2_router.include_router(projects_router, prefix="/projects", tags=["Projects Hub (v2)"])
api_v2_router.include_router(proposals_router, prefix="/proposals", tags=["Proposal Lifecycle (v2)"])


@api_v2_router.get("/rfps", response_model=list[dict], tags=["RFP Library (v2)"])
async def list_org_rfps(
    limit: int = Query(200, ge=1, le=500),
    ctx: TenantContext = Depends(get_tenant_context("project:read")),
):
    """Single-query org-scoped RFP listing across all tenant projects."""
    return await rfp_service.list_org_rfps(ctx.organization_id, limit=limit)


@api_v2_router.get("/shares/{token}")
async def public_share_view(token: str):
    """Anonymous read-only access to a shared proposal. The token is the
    credential — no auth header is required, so the link can be pasted to
    external reviewers. Missing/revoked/expired tokens surface as 404 via
    the shared EntityNotFoundError handler."""
    return await collab_service.get_public_share(token)
