from fastapi import APIRouter, Depends, HTTPException

from app.api.v2.projects import router as projects_router
from app.api.v2.proposals import router as proposals_router
from app.domain.exceptions import EntityNotFoundError
from app.services.proposal_collab_service import collab_service

api_v2_router = APIRouter(prefix="/api/v2")

api_v2_router.include_router(projects_router, prefix="/projects", tags=["Projects Hub (v2)"])
api_v2_router.include_router(proposals_router, prefix="/proposals", tags=["Proposal Lifecycle (v2)"])


@api_v2_router.get("/shares/{token}")
async def public_share_view(token: str):
    """Anonymous read-only access to a shared proposal. The token is the
    credential — no auth header is required, so the link can be pasted to
    external reviewers."""
    try:
        return await collab_service.get_public_share(token)
    except EntityNotFoundError:
        raise HTTPException(status_code=404, detail="Share link not found or expired")
