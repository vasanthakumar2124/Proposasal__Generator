"""Analytics API router with date-filtered overview endpoint."""

import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.analytics.service import analytics_service
from app.middleware.tenant_context import TenantContext, get_tenant_context

logger = logging.getLogger("proposalcraft.analytics.router")

router = APIRouter()


@router.get("/dashboard")
async def get_org_dashboard(
    ctx: TenantContext = Depends(get_tenant_context("proposal:read")),
):
    """Legacy dashboard endpoint (backward compatible)."""
    return await analytics_service.get_overview(
        org_id=ctx.organization_id,
        start=None,
        end=None,
    )


@router.get("/overview")
async def get_analytics_overview(
    from_date: Optional[datetime] = Query(None, alias="from", description="Start date for filtering"),
    to_date: Optional[datetime] = Query(None, alias="to", description="End date for filtering"),
    ctx: TenantContext = Depends(get_tenant_context("proposal:read")),
):
    """Get comprehensive analytics overview with optional date filtering.

    Query parameters:
    - from: ISO datetime for start of period
    - to: ISO datetime for end of period

    RBAC: Requires proposal:read permission.
    Tenant isolation: organization_id derived from TenantContext.
    """
    return await analytics_service.get_overview(
        org_id=ctx.organization_id,
        start=from_date,
        end=to_date,
    )
