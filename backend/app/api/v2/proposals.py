from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.domain.exceptions import EntityNotFoundError, InvalidStateTransitionError
from app.infrastructure.di.container import get_service
from app.middleware.tenant_context import TenantContext, ensure_tenant_access, get_tenant_context
from app.services.proposal_collab_service import ProposalCollabService
from app.services.proposal_service import ProposalService
from app.services.proposal_version_service import ProposalVersionService

router = APIRouter()


class StatusTransitionRequest(BaseModel):
    target: str = Field(..., min_length=1)


class OutcomeRequest(BaseModel):
    outcome: str = Field(..., min_length=1)
    notes: Optional[str] = Field(default=None)


class CommentCreateRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    section: Optional[str] = Field(default=None)


class ShareCreateRequest(BaseModel):
    expires_in_days: int = Field(default=7, ge=1, le=30)


@router.post("/{proposal_id}/status")
async def change_proposal_status(
    proposal_id: str,
    body: StatusTransitionRequest,
    ctx: TenantContext = Depends(get_tenant_context("proposal:update")),
    svc: ProposalService = Depends(get_service(ProposalService)),
):
    """Advance a proposal through the lifecycle state machine."""
    try:
        proposal = await svc.get_proposal(proposal_id)
        ensure_tenant_access(proposal, ctx)
        updated = await svc.transition_status(proposal_id, body.target, ctx.user.id)
    except InvalidStateTransitionError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return {"_id": proposal_id, "status": updated.status}


@router.post("/{proposal_id}/outcome")
async def record_proposal_outcome(
    proposal_id: str,
    body: OutcomeRequest,
    ctx: TenantContext = Depends(get_tenant_context("proposal:update")),
    svc: ProposalService = Depends(get_service(ProposalService)),
):
    """Record the business outcome (won / lost / no_decision) of a proposal."""
    try:
        proposal = await svc.get_proposal(proposal_id)
        ensure_tenant_access(proposal, ctx)
        updated = await svc.set_outcome(proposal_id, body.outcome, body.notes, ctx.user.id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return {
        "_id": proposal_id,
        "outcome": updated.outcome,
        "outcome_recorded_at": updated.outcome_recorded_at,
        "outcome_notes": updated.outcome_notes,
    }


@router.get("/{proposal_id}/versions")
async def list_proposal_versions(
    proposal_id: str,
    ctx: TenantContext = Depends(get_tenant_context("proposal:read")),
    version_svc: ProposalVersionService = Depends(get_service(ProposalVersionService)),
):
    try:
        return {"proposal_id": proposal_id, "versions": await version_svc.list_versions(proposal_id, ctx.organization_id)}
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/{proposal_id}/versions/diff")
async def diff_proposal_versions(
    proposal_id: str,
    from_version: str = Query(...),
    to_version: str = Query(...),
    ctx: TenantContext = Depends(get_tenant_context("proposal:read")),
    version_svc: ProposalVersionService = Depends(get_service(ProposalVersionService)),
):
    try:
        return await version_svc.diff_versions(proposal_id, from_version, to_version, ctx.organization_id)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/{proposal_id}/versions/{version_id}/restore")
async def restore_proposal_version(
    proposal_id: str,
    version_id: str,
    ctx: TenantContext = Depends(get_tenant_context("proposal:update")),
    version_svc: ProposalVersionService = Depends(get_service(ProposalVersionService)),
):
    try:
        return await version_svc.restore_version(proposal_id, version_id, ctx.organization_id, ctx.user.id)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/{proposal_id}/versions/latest")
async def latest_proposal_version(
    proposal_id: str,
    ctx: TenantContext = Depends(get_tenant_context("proposal:read")),
    version_svc: ProposalVersionService = Depends(get_service(ProposalVersionService)),
):
    """Alias: returns the most recent snapshot (version list head)."""
    try:
        versions = await version_svc.list_versions(proposal_id, ctx.organization_id)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))
    if not versions:
        raise HTTPException(status_code=404, detail="No versions found")
    return versions[0]


@router.get("/{proposal_id}/versions/count")
async def count_proposal_versions(
    proposal_id: str,
    ctx: TenantContext = Depends(get_tenant_context("proposal:read")),
    version_svc: ProposalVersionService = Depends(get_service(ProposalVersionService)),
):
    try:
        versions = await version_svc.list_versions(proposal_id, ctx.organization_id)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))
    return {"proposal_id": proposal_id, "count": len(versions)}


# ---- Collaboration: review comments -----------------------------------


@router.post("/{proposal_id}/comments")
async def add_proposal_comment(
    proposal_id: str,
    body: CommentCreateRequest,
    ctx: TenantContext = Depends(get_tenant_context("proposal:update")),
    collab: ProposalCollabService = Depends(get_service(ProposalCollabService)),
):
    try:
        comment = await collab.add_comment(
            ctx.organization_id, proposal_id, ctx.user.id, body.text, body.section
        )
    except EntityNotFoundError:
        raise HTTPException(status_code=404, detail="Proposal not found")
    except Exception:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return comment


@router.get("/{proposal_id}/comments")
async def list_proposal_comments(
    proposal_id: str,
    ctx: TenantContext = Depends(get_tenant_context("proposal:read")),
    collab: ProposalCollabService = Depends(get_service(ProposalCollabService)),
):
    try:
        comments = await collab.list_comments(ctx.organization_id, proposal_id)
    except EntityNotFoundError:
        raise HTTPException(status_code=404, detail="Proposal not found")
    except Exception:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return {"proposal_id": proposal_id, "comments": comments}


@router.post("/{proposal_id}/comments/{comment_id}/resolve")
async def resolve_proposal_comment(
    proposal_id: str,
    comment_id: str,
    ctx: TenantContext = Depends(get_tenant_context("proposal:update")),
    collab: ProposalCollabService = Depends(get_service(ProposalCollabService)),
):
    try:
        comment = await collab.resolve_comment(ctx.organization_id, proposal_id, comment_id)
    except EntityNotFoundError:
        raise HTTPException(status_code=404, detail="Comment not found")
    except Exception:
        raise HTTPException(status_code=404, detail="Comment not found")
    return comment


# ---- Collaboration: share links ----------------------------------------


@router.post("/{proposal_id}/shares")
async def create_proposal_share(
    proposal_id: str,
    body: ShareCreateRequest,
    ctx: TenantContext = Depends(get_tenant_context("proposal:update")),
    collab: ProposalCollabService = Depends(get_service(ProposalCollabService)),
):
    try:
        share = await collab.create_share(
            ctx.organization_id, proposal_id, ctx.user.id, body.expires_in_days
        )
    except EntityNotFoundError:
        raise HTTPException(status_code=404, detail="Proposal not found")
    except Exception:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return share


@router.get("/{proposal_id}/shares")
async def list_proposal_shares(
    proposal_id: str,
    ctx: TenantContext = Depends(get_tenant_context("proposal:read")),
    collab: ProposalCollabService = Depends(get_service(ProposalCollabService)),
):
    try:
        shares = await collab.list_shares(ctx.organization_id, proposal_id)
    except EntityNotFoundError:
        raise HTTPException(status_code=404, detail="Proposal not found")
    except Exception:
        raise HTTPException(status_code=404, detail="Proposal not found")
    return {"proposal_id": proposal_id, "shares": shares}


@router.delete("/{proposal_id}/shares/{share_id}")
async def revoke_proposal_share(
    proposal_id: str,
    share_id: str,
    ctx: TenantContext = Depends(get_tenant_context("proposal:update")),
    collab: ProposalCollabService = Depends(get_service(ProposalCollabService)),
):
    try:
        share = await collab.revoke_share(ctx.organization_id, proposal_id, share_id)
    except EntityNotFoundError:
        raise HTTPException(status_code=404, detail="Share not found")
    except Exception:
        raise HTTPException(status_code=404, detail="Share not found")
    return share
