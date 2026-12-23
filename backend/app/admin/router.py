import logging

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException

from app.infrastructure.database.mongodb import get_database
from app.domain.entities.user import User
from app.api.deps import get_current_user

logger = logging.getLogger("proposalcraft.admin.router")

router = APIRouter()


def require_admin(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin():
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


@router.get("/health")
async def system_health():
    db = await get_database()
    try:
        await db.command("ping")
        db_ok = True
    except Exception:
        db_ok = False
    return {
        "status": "healthy" if db_ok else "degraded",
        "database": "connected" if db_ok else "disconnected",
    }


@router.get("/users")
async def list_users(
    user: User = Depends(require_admin),
):
    db = await get_database()
    org_id = str(user.organization_id or "").strip()
    if not org_id:
        return {"users": []}
    cursor = db.users.find({"organization_id": org_id}).sort("created_at", -1).limit(100)
    users = []
    async for u in cursor:
        u["_id"] = str(u["_id"])
        u.pop("hashed_password", None)
        u.pop("password_hash", None)
        users.append(u)
    return {"users": users}


@router.get("/organizations")
async def list_organizations(
    user: User = Depends(require_admin),
):
    db = await get_database()
    org_id = str(user.organization_id or "").strip()
    if not org_id:
        return {"organizations": []}
    org_filter: dict = {"_id": ObjectId(org_id)} if ObjectId.is_valid(org_id) else {"_id": org_id}
    cursor = db.organizations.find(org_filter).limit(1)
    orgs = []
    async for o in cursor:
        o["_id"] = str(o["_id"])
        orgs.append(o)
    return {"organizations": orgs}
