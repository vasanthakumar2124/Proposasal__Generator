import logging

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.domain.entities.user import User
from app.api.deps import get_current_user
from app.middleware.tenant_context import TenantContext, get_tenant_context
from app.notifications.service import notification_service
from app.notifications.schemas import NotificationPreferences

logger = logging.getLogger("proposalcraft.notifications.router")

router = APIRouter()


class MarkReadRequest(BaseModel):
    notification_id: str


@router.get("")
async def list_notifications(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    unread_only: bool = Query(False),
    ctx: TenantContext = Depends(get_tenant_context("activity:read")),
):
    return await notification_service.list_for_user(
        user_id=ctx.user.id,
        organization_id=ctx.organization_id,
        skip=skip,
        limit=limit,
        unread_only=unread_only,
    )


@router.get("/unread-count")
async def unread_count(
    ctx: TenantContext = Depends(get_tenant_context("activity:read")),
):
    count = await notification_service.get_unread_count(ctx.user.id, ctx.organization_id)
    return {"unread_count": count}


@router.post("/mark-read")
async def mark_read(
    body: MarkReadRequest,
    ctx: TenantContext = Depends(get_tenant_context("activity:read")),
):
    success = await notification_service.mark_read(body.notification_id, ctx.user.id)
    return {"success": success}


@router.post("/mark-all-read")
async def mark_all_read(
    ctx: TenantContext = Depends(get_tenant_context("activity:read")),
):
    count = await notification_service.mark_all_read(ctx.user.id, ctx.organization_id)
    return {"marked": count}


@router.get("/preferences")
async def get_preferences(
    user: User = Depends(get_current_user),
):
    prefs = await notification_service.get_preferences(user.id)
    return prefs


@router.put("/preferences")
async def update_preferences(
    prefs: NotificationPreferences,
    user: User = Depends(get_current_user),
):
    await notification_service.update_preferences(user.id, prefs)
    return prefs
