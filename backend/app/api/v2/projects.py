import logging

from fastapi import APIRouter, Depends, Header, HTTPException, UploadFile, File

from app.billing.limits import enforce_proposal_limit
from app.infrastructure.database.mongodb import get_database
from app.infrastructure.di.container import get_service
from app.middleware.tenant_context import TenantContext, ensure_tenant_access, get_tenant_context
from app.schemas.project_v2 import ProjectHubGenerateRequest, ProjectHubUpdateRequest
from app.services.generated_proposal_service import GeneratedProposalService
from app.services.project_service import ProjectService
from app.services.rfp_service import rfp_service
from app.workers.tasks import generate_proposal_task

logger = logging.getLogger("proposalcraft.projects_v2_router")

router = APIRouter()


def compile_rfp_brief(extraction: dict) -> str:
    """Flatten an RFP extraction into a compact brief for generation input."""
    lines = []
    if extraction.get("title"):
        lines.append(f"RFP: {extraction['title']}")
    reqs = extraction.get("key_requirements") or []
    if reqs:
        lines.append("Key requirements:")
        for r in reqs[:40]:
            mandatory = "(mandatory)" if r.get("mandatory") else ""
            lines.append(f"- {r.get('description', '')} {mandatory}".strip())
    clauses = extraction.get("compliance_clauses") or []
    if clauses:
        lines.append("Compliance clauses:")
        for c in clauses[:20]:
            lines.append(f"- {c.get('clause', '')}")
    deadlines = extraction.get("deadlines") or []
    if deadlines:
        lines.append("Deadlines:")
        for d in deadlines[:10]:
            lines.append(f"- {d.get('name', '')}: {d.get('date', '')} (mandatory={d.get('mandatory', False)})")
    if extraction.get("submission_notes"):
        lines.append("Submission notes: " + "; ".join(str(n) for n in extraction["submission_notes"][:5]))
    return "\n".join(lines)


@router.get("/{project_id}/hub")
async def get_project_hub(
    project_id: str,
    ctx: TenantContext = Depends(get_tenant_context("project:read")),
    svc: ProjectService = Depends(get_service(ProjectService)),
):
    try:
        project = await svc.get_project(project_id)
        ensure_tenant_access(project, ctx)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))

    db = await get_database()

    proposals = []
    cursor = db.generated_proposals.find(
        {"organization_id": ctx.organization_id, "project_id": project_id}
    ).sort("created_at", -1).limit(50)
    async for doc in cursor:
        proposals.append(
            {
                "_id": str(doc["_id"]),
                "proposal_id": doc.get("proposal_id"),
                "title": doc.get("title", "Untitled"),
                "status": doc.get("status", "draft"),
                "error": doc.get("error"),
                "created_at": doc.get("created_at").isoformat() if doc.get("created_at") else None,
            }
        )

    activity = []
    cursor = db.activity_events.find(
        {"organization_id": ctx.organization_id, "resource_id": project_id}
    ).sort("occurred_at", -1).limit(20)
    async for ev in cursor:
        ev["_id"] = str(ev["_id"])
        ev["occurred_at"] = ev["occurred_at"].isoformat()
        activity.append(ev)

    return {
        "project": project.model_dump(by_alias=True),
        "proposals": proposals,
        "activity": activity,
    }


@router.patch("/{project_id}")
async def update_project_hub(
    project_id: str,
    body: ProjectHubUpdateRequest,
    ctx: TenantContext = Depends(get_tenant_context("project:update")),
    svc: ProjectService = Depends(get_service(ProjectService)),
):
    try:
        existing = await svc.get_project(project_id)
        ensure_tenant_access(existing, ctx)
        project = await svc.update_project(project_id, body.model_dump(exclude_unset=True))
        ensure_tenant_access(project, ctx)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))
    return project.model_dump(by_alias=True)


@router.post("/{project_id}/generate", response_model=dict)
async def generate_for_project(
    project_id: str,
    body: ProjectHubGenerateRequest,
    ctx: TenantContext = Depends(get_tenant_context("proposal:create")),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
    svc: ProjectService = Depends(get_service(ProjectService)),
    gen_svc: GeneratedProposalService = Depends(get_service(GeneratedProposalService)),
):
    try:
        project = await svc.get_project(project_id)
        ensure_tenant_access(project, ctx)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))

    org_id = ctx.organization_id
    if not body.client_input.strip():
        raise HTTPException(status_code=400, detail="client_input is required")
    await enforce_proposal_limit(org_id)
    client_input = body.client_input
    try:
        rfp = await rfp_service.get_latest(org_id, project_id)
        if rfp:
            compiled = compile_rfp_brief(rfp.get("extraction") or {})
            if compiled:
                client_input = f"{client_input}\n\nRFP CONTEXT (auto-extracted):\n{compiled}"
    except Exception as e:
        logger.warning("RFP context lookup failed: %s", e, exc_info=True)
    doc = await gen_svc.start_generation(
        client_input=client_input,
        domain=body.domain,
        project_type=body.project_type,
        org_id=org_id,
        user_id=ctx.user.id,
        idempotency_key=idempotency_key,
        project_id=project_id,
        client_id=getattr(project, "client_id", None),
    )
    try:
        generate_proposal_task.delay(
            doc["_id"],
            client_input,
            org_id,
            ctx.user.id,
            body.domain,
            body.project_type,
            getattr(project, "client_id", None),
        )
        logger.info("Proposal %s for project %s enqueued to celery", doc["_id"], project_id)
    except Exception as e:
        logger.warning("Celery enqueue failed: %s", e, exc_info=True)
        await gen_svc.delete_proposal(doc["_id"])
        raise HTTPException(
            status_code=503,
            detail="Generation queue unavailable, please retry",
        )
    return doc


@router.post("/{project_id}/rfp", response_model=dict)
async def upload_project_rfp(
    project_id: str,
    file: UploadFile = File(...),
    ctx: TenantContext = Depends(get_tenant_context("project:update")),
    svc: ProjectService = Depends(get_service(ProjectService)),
):
    """Upload an RFP against a project; extract requirements + compliance clauses."""
    try:
        project = await svc.get_project(project_id)
        ensure_tenant_access(project, ctx)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))
    try:
        doc = await rfp_service.create_rfp(ctx.organization_id, project_id, file, ctx.user.id)
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.error("RFP upload failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
    return doc


@router.get("/{project_id}/rfp", response_model=dict)
async def get_latest_project_rfp(
    project_id: str,
    ctx: TenantContext = Depends(get_tenant_context("project:read")),
    svc: ProjectService = Depends(get_service(ProjectService)),
):
    """Latest RFP for a project, including its compliance matrix."""
    try:
        project = await svc.get_project(project_id)
        ensure_tenant_access(project, ctx)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))
    doc = await rfp_service.get_latest(ctx.organization_id, project_id)
    if not doc:
        raise HTTPException(status_code=404, detail="No RFP uploaded for this project")
    return doc


@router.get("/{project_id}/rfps", response_model=list[dict])
async def list_project_rfps(
    project_id: str,
    ctx: TenantContext = Depends(get_tenant_context("project:read")),
    svc: ProjectService = Depends(get_service(ProjectService)),
):
    try:
        project = await svc.get_project(project_id)
        ensure_tenant_access(project, ctx)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))
    return await rfp_service.list_rfps(ctx.organization_id, project_id)


@router.delete("/{project_id}/rfps/{rfp_id}", response_model=dict)
async def delete_project_rfp(
    project_id: str,
    rfp_id: str,
    ctx: TenantContext = Depends(get_tenant_context("project:update")),
    svc: ProjectService = Depends(get_service(ProjectService)),
):
    try:
        project = await svc.get_project(project_id)
        ensure_tenant_access(project, ctx)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))
    deleted = await rfp_service.delete_rfp(ctx.organization_id, project_id, rfp_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="RFP not found")
    return {"deleted": True}
