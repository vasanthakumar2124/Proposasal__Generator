import logging

from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, UploadFile, File

from app.billing.limits import enforce_proposal_limit
from app.commercial.engine import run_commercial_analysis
from app.infrastructure.database.mongodb import get_database
from app.infrastructure.di.container import get_service
from app.intelligence.gaps import NICE_TO_HAVE_GAPS, REQUIRED_GAPS
from app.middleware.tenant_context import TenantContext, ensure_tenant_access, get_tenant_context
from app.schemas.commercial import CommercialReviewResponse, CommercialUpdateRequest, CommercialUserInput
from app.schemas.generation_context import AnalyzeRfpRequest, RfpAnalysisResponse
from app.schemas.intelligence import GenerationReadiness, OpportunityIntelligence
from app.schemas.intelligence_decisions import (
    IntelligenceDecisionsBatchRequest,
    IntelligenceReviewResponse,
)
from app.schemas.project_v2 import ProjectHubGenerateRequest, ProjectHubUpdateRequest
from app.services.commercial_intelligence_service import commercial_intelligence_service
from app.services.generated_proposal_service import GeneratedProposalService
from app.services.generation_context_service import (
    analyze_manual,
    analyze_rfp,
    assert_generation_allowed,
)
from app.services.intelligence_decision_service import (
    DecisionValidationError,
    intelligence_decision_service,
    to_engine_inputs,
    to_record_schema,
)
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
        {
            "organization_id": ctx.organization_id,
            "project_id": project_id,
            "is_archived": {"$ne": True},
            "status": {"$ne": "archived"},
        }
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
    blocking = assert_generation_allowed(body.normalized_context)
    if blocking:
        raise HTTPException(status_code=422, detail="; ".join(blocking))
    await enforce_proposal_limit(org_id)
    client_input = body.client_input
    if not body.normalized_context:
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
        normalized_context=body.normalized_context,
    )
    try:
        from app.config.settings import settings
        if settings.INLINE_GENERATION:
            from app.workers.tasks import schedule_inline_generation
            schedule_inline_generation(
                doc["_id"],
                client_input,
                org_id,
                ctx.user.id,
                body.domain,
                body.project_type,
                getattr(project, "client_id", None),
                body.normalized_context,
            )
            logger.info("Proposal %s for project %s scheduled inline", doc["_id"], project_id)
        else:
            generate_proposal_task.delay(
                doc["_id"],
                client_input,
                org_id,
                ctx.user.id,
                body.domain,
                body.project_type,
                getattr(project, "client_id", None),
                body.normalized_context,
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


async def _load_rfp_doc(org_id: str, project_id: str, rfp_id: Optional[str]) -> Optional[dict]:
    if rfp_id:
        rfps = await rfp_service.list_rfps(org_id, project_id)
        for r in rfps:
            if r.get("_id") == rfp_id:
                return r
        return None
    return await rfp_service.get_latest(org_id, project_id)


@router.post("/{project_id}/analyze-rfp", response_model=RfpAnalysisResponse)
async def analyze_project_rfp(
    project_id: str,
    body: Optional[AnalyzeRfpRequest] = None,
    ctx: TenantContext = Depends(get_tenant_context("project:read")),
    svc: ProjectService = Depends(get_service(ProjectService)),
):
    project = await svc.get_project(project_id)
    ensure_tenant_access(project, ctx)
    rfp_id = body.rfp_id if body else None
    rfp_doc = await _load_rfp_doc(ctx.organization_id, project_id, rfp_id)
    if not rfp_doc:
        raise HTTPException(status_code=404, detail="No RFP found for this project")
    records = await intelligence_decision_service.list_decisions(
        ctx.organization_id, project_id, rfp_id=rfp_doc.get("_id")
    )
    engine_inputs = to_engine_inputs(records)
    return analyze_rfp(
        rfp_doc,
        project_id=project_id,
        client_id=getattr(project, "client_id", None),
        answers=engine_inputs["answers"],
        decisions=engine_inputs["decisions"],
    )


@router.get("/{project_id}/intelligence", response_model=IntelligenceReviewResponse)
async def get_project_intelligence(
    project_id: str,
    rfp_id: Optional[str] = Query(None),
    ctx: TenantContext = Depends(get_tenant_context("project:read")),
    svc: ProjectService = Depends(get_service(ProjectService)),
):
    project = await svc.get_project(project_id)
    ensure_tenant_access(project, ctx)
    rfp_doc = await _load_rfp_doc(ctx.organization_id, project_id, rfp_id)
    if not rfp_doc:
        return IntelligenceReviewResponse(
            intelligence=OpportunityIntelligence(project_id=project_id),
            decisions=[],
            questions=[],
            readiness_before=GenerationReadiness(),
            readiness_after=GenerationReadiness(),
        )
    target_rfp_id = rfp_doc.get("_id")
    records = await intelligence_decision_service.list_decisions(
        ctx.organization_id, project_id, rfp_id=target_rfp_id
    )
    engine_inputs = to_engine_inputs(records)
    before = analyze_rfp(rfp_doc, project_id=project_id, client_id=getattr(project, "client_id", None))
    after = analyze_rfp(
        rfp_doc,
        project_id=project_id,
        client_id=getattr(project, "client_id", None),
        answers=engine_inputs["answers"],
        decisions=engine_inputs["decisions"],
    )
    intelligence = after.intelligence or OpportunityIntelligence(project_id=project_id)
    return IntelligenceReviewResponse(
        intelligence=intelligence,
        decisions=to_record_schema(records),
        questions=after.missing_information,
        readiness_before=(before.intelligence.readiness if before.intelligence else GenerationReadiness()),
        readiness_after=intelligence.readiness,
    )


@router.post("/{project_id}/intelligence/decisions", response_model=IntelligenceReviewResponse)
async def save_project_intelligence_decisions(
    project_id: str,
    body: IntelligenceDecisionsBatchRequest,
    ctx: TenantContext = Depends(get_tenant_context("project:update")),
    svc: ProjectService = Depends(get_service(ProjectService)),
):
    project = await svc.get_project(project_id)
    ensure_tenant_access(project, ctx)

    rfp_doc = None
    analysis = None
    fallback_gap_ids: set[str] | None = None
    if body.source == "rfp":
        rfp_doc = await _load_rfp_doc(ctx.organization_id, project_id, body.rfp_id)
        if not rfp_doc:
            raise HTTPException(status_code=404, detail="No RFP found for this project")
        analysis = analyze_rfp(
            rfp_doc, project_id=project_id, client_id=getattr(project, "client_id", None)
        ).intelligence
        target_rfp_id = rfp_doc.get("_id")
    else:
        manual_res = analyze_manual(
            client_input=body.client_input or "",
            project_id=project_id,
            client_id=getattr(project, "client_id", None),
        )
        analysis = manual_res.intelligence
        fallback_gap_ids = {f"gap:{g['field']}" for g in (REQUIRED_GAPS + NICE_TO_HAVE_GAPS)}
        target_rfp_id = None

    before_readiness = analysis.readiness if analysis else GenerationReadiness()
    try:
        await intelligence_decision_service.save_decisions(
            org_id=ctx.organization_id,
            user_id=ctx.user.id,
            project_id=project_id,
            rfp_id=target_rfp_id,
            source=body.source,
            items=body.decisions,
            analysis=analysis,
            fallback_gap_ids=fallback_gap_ids,
        )
    except DecisionValidationError as e:
        raise HTTPException(status_code=422, detail=str(e))

    records = await intelligence_decision_service.list_decisions(
        ctx.organization_id, project_id, rfp_id=target_rfp_id, source=body.source
    )
    engine_inputs = to_engine_inputs(records)
    if body.source == "rfp" and rfp_doc:
        after = analyze_rfp(
            rfp_doc,
            project_id=project_id,
            client_id=getattr(project, "client_id", None),
            answers=engine_inputs["answers"],
            decisions=engine_inputs["decisions"],
        )
    else:
        after = analyze_manual(
            client_input=body.client_input or "",
            project_id=project_id,
            client_id=getattr(project, "client_id", None),
            answers=engine_inputs["answers"],
            decisions=engine_inputs["decisions"],
        )
    intelligence = after.intelligence or OpportunityIntelligence(project_id=project_id)
    return IntelligenceReviewResponse(
        intelligence=intelligence,
        decisions=to_record_schema(records),
        questions=after.missing_information,
        readiness_before=before_readiness,
        readiness_after=intelligence.readiness,
    )


async def _resolve_intelligence_for_commercial(
    org_id: str,
    project_id: str,
    rfp_id: Optional[str],
    client_input: Optional[str],
    client_id: Optional[str],
) -> Optional[OpportunityIntelligence]:
    rfp_doc = await _load_rfp_doc(org_id, project_id, rfp_id)
    if rfp_doc:
        target_rfp_id = rfp_doc.get("_id")
        records = await intelligence_decision_service.list_decisions(
            org_id, project_id, rfp_id=target_rfp_id
        )
        engine_inputs = to_engine_inputs(records)
        return analyze_rfp(
            rfp_doc,
            project_id=project_id,
            client_id=client_id,
            answers=engine_inputs["answers"],
            decisions=engine_inputs["decisions"],
        ).intelligence
    if client_input and client_input.strip():
        records = await intelligence_decision_service.list_decisions(
            org_id, project_id, source="manual"
        )
        engine_inputs = to_engine_inputs(records)
        return analyze_manual(
            client_input=client_input,
            project_id=project_id,
            client_id=client_id,
            answers=engine_inputs["answers"],
            decisions=engine_inputs["decisions"],
        ).intelligence
    return None


@router.get("/{project_id}/commercial", response_model=CommercialReviewResponse)
async def get_project_commercial(
    project_id: str,
    rfp_id: Optional[str] = Query(None),
    client_input: Optional[str] = Query(None),
    ctx: TenantContext = Depends(get_tenant_context("project:read")),
    svc: ProjectService = Depends(get_service(ProjectService)),
):
    project = await svc.get_project(project_id)
    ensure_tenant_access(project, ctx)
    stored = await commercial_intelligence_service.get(ctx.organization_id, project_id, rfp_id=rfp_id)
    user_input = (
        CommercialUserInput.model_validate(stored.get("user_input") or {})
        if stored
        else CommercialUserInput()
    )
    intelligence = await _resolve_intelligence_for_commercial(
        ctx.organization_id,
        project_id,
        rfp_id,
        client_input,
        getattr(project, "client_id", None),
    )
    analysis = run_commercial_analysis(user_input=user_input, intelligence=intelligence)
    return CommercialReviewResponse(
        analysis=analysis,
        user_input=user_input,
        saved=bool(stored),
        stored_at=(stored.get("updated_at") or "") if stored else "",
    )


@router.put("/{project_id}/commercial", response_model=CommercialReviewResponse)
async def save_project_commercial(
    project_id: str,
    body: CommercialUpdateRequest,
    ctx: TenantContext = Depends(get_tenant_context("project:update")),
    svc: ProjectService = Depends(get_service(ProjectService)),
):
    project = await svc.get_project(project_id)
    ensure_tenant_access(project, ctx)
    intelligence = await _resolve_intelligence_for_commercial(
        ctx.organization_id,
        project_id,
        body.rfp_id,
        body.client_input,
        getattr(project, "client_id", None),
    )
    analysis = run_commercial_analysis(user_input=body.user_input, intelligence=intelligence)
    saved_doc = await commercial_intelligence_service.save(
        org_id=ctx.organization_id,
        user_id=ctx.user.id,
        project_id=project_id,
        rfp_id=body.rfp_id,
        user_input=body.user_input.model_dump(),
        analysis=analysis.model_dump(),
        input_signature=analysis.snapshot.input_signature,
    )
    return CommercialReviewResponse(
        analysis=analysis,
        user_input=body.user_input,
        saved=True,
        stored_at=str(saved_doc.get("updated_at") or ""),
    )
