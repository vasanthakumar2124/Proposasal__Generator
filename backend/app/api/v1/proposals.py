import logging
from pathlib import Path

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse
from typing import Optional

logger = logging.getLogger("proposalcraft.proposals_router")

from app.schemas.ai_edit import AIEditRequest, AIEditResponse
from app.schemas.document_api import (
    DocumentResponse,
    DocumentUpdateRequest,
    ReorderRequest,
    SectionPatchRequest,
)
from app.schemas.generation_context import RequirementAnalysisRequest, RequirementAnalysisResponse
from app.schemas.proposal import ProposalCreateRequest, ProposalUpdateRequest, ProposalResponse
from app.schemas.common import PaginatedResponse, MessageResponse
from app.services.ai_edit_service import ai_edit_service
from app.services.company_profile_service import CompanyProfileService
from app.services.generation_context_service import analyze_manual, assert_generation_allowed
from app.services.organization_service import OrganizationService
from app.services.proposal_service import ProposalService
from app.services.generated_proposal_service import GeneratedProposalService
from app.export.service import export_service
from app.export.normalize import normalize_proposal
from app.render.normalizer import build_render_model_from_payload
from app.render.pipeline import render_preview_html
from app.infrastructure.di.container import get_service
from app.middleware.tenant_context import TenantContext, get_tenant_context, ensure_tenant_access
from app.workers.tasks import generate_proposal_task
from app.billing.limits import enforce_proposal_limit

router = APIRouter()


@router.post("", response_model=ProposalResponse, status_code=201)
async def create_proposal(
    body: ProposalCreateRequest,
    ctx: TenantContext = Depends(get_tenant_context("proposal:create")),
    svc: ProposalService = Depends(get_service(ProposalService)),
):
    proposal = await svc.create_proposal(body.model_dump(exclude_unset=True), ctx.organization_id, ctx.user.id)
    return ProposalResponse(**proposal.model_dump(by_alias=True))


@router.get("", response_model=PaginatedResponse[ProposalResponse])
async def list_proposals(
    skip: int = 0, limit: int = 100,
    status: Optional[str] = Query(None),
    query: Optional[str] = Query(None),
    outcome: Optional[str] = Query(None),
    client_id: Optional[str] = Query(None),
    project_id: Optional[str] = Query(None),
    sort_by: str = Query("created_at"),
    sort_order: str = Query("desc"),
    ctx: TenantContext = Depends(get_tenant_context("proposal:read")),
    svc: ProposalService = Depends(get_service(ProposalService)),
):
    proposals = await svc.list_proposals(
        ctx.organization_id,
        skip=skip,
        limit=limit,
        status=status,
        query=query,
        outcome=outcome,
        client_id=client_id,
        project_id=project_id,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    total = await svc.count_proposals(
        ctx.organization_id,
        status=status,
        query=query,
        outcome=outcome,
        client_id=client_id,
        project_id=project_id,
    )
    items = [ProposalResponse(**p.model_dump(by_alias=True)) for p in proposals]
    return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)


@router.post("/analyze-requirements", response_model=RequirementAnalysisResponse)
async def analyze_requirements_endpoint(
    body: RequirementAnalysisRequest,
    ctx: TenantContext = Depends(get_tenant_context("proposal:create")),
):
    return analyze_manual(
        client_input=body.client_input,
        domain=body.domain,
        project_type=body.project_type,
        project_id=body.project_id,
    )


@router.get("/{proposal_id}", response_model=ProposalResponse)
async def get_proposal(
    proposal_id: str,
    ctx: TenantContext = Depends(get_tenant_context("proposal:read")),
    svc: ProposalService = Depends(get_service(ProposalService)),
    gen_svc: GeneratedProposalService = Depends(get_service(GeneratedProposalService)),
):
    try:
        proposal = await svc.get_proposal(proposal_id)
        ensure_tenant_access(proposal, ctx)
        return ProposalResponse(**proposal.model_dump(by_alias=True))
    except Exception:
        gen = await gen_svc.get_proposal(proposal_id)
        if not gen or gen.get("organization_id") != ctx.user.organization_id:
            raise HTTPException(status_code=404, detail="Proposal not found")
        error = gen.get("error")
        gen_meta = gen.get("generation_metadata") or {}
        if error:
            gen_meta["error"] = error
        return ProposalResponse(
            _id=gen["_id"],
            title=gen.get("title", "Untitled"),
            organization_id=gen.get("organization_id", ""),
            created_by=gen.get("created_by", ""),
            status=gen.get("status", "draft"),
            sections=gen.get("sections", {}),
            project_id=gen.get("project_id"),
            client_id=gen.get("client_id"),
            workspace_id=gen.get("workspace_id"),
            version=gen.get("version", 1),
            ai_generated=gen.get("ai_generated", False),
            generation_metadata=gen_meta,
            approved_by=gen.get("approved_by"),
            created_at=gen.get("created_at"),
            updated_at=gen.get("updated_at"),
            proposal_id=gen.get("proposal_id"),
            company_name=gen.get("company_name"),
        )


@router.put("/{proposal_id}", response_model=ProposalResponse)
async def update_proposal(
    proposal_id: str, body: ProposalUpdateRequest,
    ctx: TenantContext = Depends(get_tenant_context("proposal:update")),
    svc: ProposalService = Depends(get_service(ProposalService)),
):
    try:
        existing = await svc.get_proposal(proposal_id)
        ensure_tenant_access(existing, ctx)
        proposal = await svc.update_proposal(proposal_id, body.model_dump(exclude_unset=True))
        ensure_tenant_access(proposal, ctx)
        return ProposalResponse(**proposal.model_dump(by_alias=True))
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.delete("/{proposal_id}", response_model=MessageResponse)
async def delete_proposal(
    proposal_id: str,
    ctx: TenantContext = Depends(get_tenant_context("proposal:delete")),
    svc: ProposalService = Depends(get_service(ProposalService)),
):
    try:
        proposal = await svc.get_proposal(proposal_id)
        ensure_tenant_access(proposal, ctx)
        await svc.delete_proposal(proposal_id)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))
    return MessageResponse(message="Proposal archived")


@router.get("/{proposal_id}/export/{fmt}")
async def export_proposal(
    proposal_id: str,
    fmt: str,
    ctx: TenantContext = Depends(get_tenant_context("proposal:read")),
    gen_svc: GeneratedProposalService = Depends(get_service(GeneratedProposalService)),
):
    if fmt not in ("html", "pdf", "docx", "pptx"):
        raise HTTPException(status_code=400, detail=f"Unsupported format: {fmt}")

    gen = await gen_svc.get_proposal(proposal_id)
    if not gen or gen.get("organization_id") != ctx.user.organization_id:
        raise HTTPException(status_code=404, detail="Proposal not found")

    if not gen.get("company_logo") or not gen.get("company_name"):
        try:
            cp = await CompanyProfileService().get_profile(ctx.organization_id)
            if cp:
                if not gen.get("company_logo") and cp.logo_url:
                    gen["company_logo"] = cp.logo_url
                if not gen.get("company_name") and cp.company_name:
                    gen["company_name"] = cp.company_name
        except Exception:
            pass

    # Normalize generated proposal for export renderers
    normalize_proposal(gen)

    try:
        path = export_service.export(gen, fmt)
        media_types = {
            "html": "text/html",
            "pdf": "application/pdf",
            "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        }
        return FileResponse(
            path=path,
            media_type=media_types.get(fmt, "application/octet-stream"),
            filename=Path(path).name,
        )
    except Exception as e:
        logger.error("Export failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/generate", response_model=dict)
async def generate_proposal(
    body: dict,
    ctx: TenantContext = Depends(get_tenant_context("proposal:create")),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
    svc: GeneratedProposalService = Depends(get_service(GeneratedProposalService)),
):
    org_id = ctx.organization_id
    normalized_context = body.get("normalized_context")
    blocking = assert_generation_allowed(normalized_context)
    if blocking:
        raise HTTPException(status_code=422, detail="; ".join(blocking))
    await enforce_proposal_limit(org_id)
    doc = await svc.start_generation(
        client_input=body.get("client_input", ""),
        domain=body.get("domain"),
        project_type=body.get("project_type"),
        org_id=org_id,
        user_id=ctx.user.id,
        idempotency_key=idempotency_key,
        project_id=body.get("project_id"),
        client_id=body.get("client_id"),
        normalized_context=normalized_context,
    )
    try:
        from app.config.settings import settings
        if settings.INLINE_GENERATION:
            from app.workers.tasks import schedule_inline_generation
            schedule_inline_generation(
                doc["_id"],
                body.get("client_input", ""),
                org_id,
                ctx.user.id,
                body.get("domain"),
                body.get("project_type"),
                body.get("client_id"),
                normalized_context,
            )
            logger.info("Proposal %s scheduled inline", doc["_id"])
        else:
            generate_proposal_task.delay(
                doc["_id"],
                body.get("client_input", ""),
                org_id,
                ctx.user.id,
                body.get("domain"),
                body.get("project_type"),
                body.get("client_id"),
                normalized_context,
            )
            logger.info("Proposal %s enqueued to celery", doc["_id"])
    except Exception as e:
        logger.warning("Celery enqueue failed: %s", e, exc_info=True)
        await svc.delete_proposal(doc["_id"])
        raise HTTPException(
            status_code=503,
            detail="Generation queue unavailable, please retry",
        )
    return doc


@router.put("/{proposal_id}/sections/{section_name}", response_model=ProposalResponse)
async def update_section(
    proposal_id: str, section_name: str, body: dict,
    ctx: TenantContext = Depends(get_tenant_context("proposal:update")),
    svc: ProposalService = Depends(get_service(ProposalService)),
):
    try:
        existing = await svc.get_proposal(proposal_id)
        ensure_tenant_access(existing, ctx)
        proposal = await svc.update_section(proposal_id, section_name, body)
        ensure_tenant_access(proposal, ctx)
        return ProposalResponse(**proposal.model_dump(by_alias=True))
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/{proposal_id}/document", response_model=DocumentResponse)
async def get_proposal_document(
    proposal_id: str,
    ctx: TenantContext = Depends(get_tenant_context("proposal:read")),
    svc: ProposalService = Depends(get_service(ProposalService)),
):
    payload = await svc.get_document(proposal_id, ctx.organization_id)
    return DocumentResponse(**payload)


@router.put("/{proposal_id}/document", response_model=DocumentResponse)
async def update_proposal_document(
    proposal_id: str,
    body: DocumentUpdateRequest,
    ctx: TenantContext = Depends(get_tenant_context("proposal:update")),
    svc: ProposalService = Depends(get_service(ProposalService)),
):
    patch_doc, new_title = body.to_patch()
    await svc.save_document(
        proposal_id,
        ctx.organization_id,
        {"document": patch_doc, "title": new_title},
        ctx.user.id,
    )
    payload = await svc.get_document(proposal_id, ctx.organization_id)
    return DocumentResponse(**payload)


@router.patch("/{proposal_id}/document/sections/{section_id}", response_model=DocumentResponse)
async def patch_proposal_document_section(
    proposal_id: str,
    section_id: str,
    body: SectionPatchRequest,
    ctx: TenantContext = Depends(get_tenant_context("proposal:update")),
    svc: ProposalService = Depends(get_service(ProposalService)),
):
    patch = body.model_dump(exclude_unset=True)
    await svc.patch_section(proposal_id, ctx.organization_id, section_id, patch, ctx.user.id)
    payload = await svc.get_document(proposal_id, ctx.organization_id)
    return DocumentResponse(**payload)


@router.put("/{proposal_id}/document/section-order", response_model=DocumentResponse)
async def reorder_proposal_document_sections(
    proposal_id: str,
    body: ReorderRequest,
    ctx: TenantContext = Depends(get_tenant_context("proposal:update")),
    svc: ProposalService = Depends(get_service(ProposalService)),
):
    await svc.reorder_sections(proposal_id, ctx.organization_id, body.order, ctx.user.id)
    payload = await svc.get_document(proposal_id, ctx.organization_id)
    return DocumentResponse(**payload)


@router.get("/{proposal_id}/preview", response_class=HTMLResponse)
async def preview_proposal_document(
    proposal_id: str,
    ctx: TenantContext = Depends(get_tenant_context("proposal:read")),
    svc: ProposalService = Depends(get_service(ProposalService)),
    gen_svc: GeneratedProposalService = Depends(get_service(GeneratedProposalService)),
    org_svc: OrganizationService = Depends(get_service(OrganizationService)),
):
    payload = await svc.get_document(proposal_id, ctx.organization_id)
    org_branding = None
    try:
        org = await org_svc.get_organization(ctx.organization_id)
        org_branding = org.branding.model_dump() if hasattr(org, "branding") and org.branding else None
    except Exception:
        pass
    cp = None
    try:
        cp = await CompanyProfileService().get_profile(ctx.organization_id)
        if cp:
            if cp.logo_url and not (org_branding or {}).get("logo_url"):
                org_branding = {**(org_branding or {}), "logo_url": cp.logo_url}
            if cp.company_name and not (org_branding or {}).get("company_name"):
                org_branding = {**(org_branding or {}), "company_name": cp.company_name}
    except Exception:
        pass

    # Merge generated proposal metadata/traceability (diagrams, requirements,
    # business_context, proposal_id, created_at) with the latest editor sections
    # so A4 Preview matches the exported PDF identically.
    gen = None
    try:
        gen = await gen_svc.get_proposal(proposal_id)
    except Exception:
        gen = None

    if gen and gen.get("organization_id") == ctx.user.organization_id:
        merged = dict(gen)
        merged["sections"] = payload.get("sections") or gen.get("sections") or {}
        if payload.get("title"):
            merged["title"] = payload["title"]
        if cp:
            if not merged.get("company_logo") and cp.logo_url:
                merged["company_logo"] = cp.logo_url
            if not merged.get("company_name") and cp.company_name:
                merged["company_name"] = cp.company_name
        norm = normalize_proposal(merged)
        doc_sections = {
            k: v for k, v in norm.items()
            if k not in ("metadata", "css", "toc_entries", "section_order", "_id", "organization_id", "project_id", "client_id")
        }
        preview_payload = {
            **payload,
            "sections": doc_sections,
            "title": norm.get("metadata", {}).get("proposal_title") or payload.get("title", ""),
        }
        render_model = build_render_model_from_payload(preview_payload, org_branding=org_branding)
        # Preserve richer resolved metadata (client_name, formatted date, proposal_id, currency).
        render_meta = render_model.metadata.model_dump()
        for mk, mv in (norm.get("metadata") or {}).items():
            if mv and mk in render_meta and (not render_meta[mk] or render_meta[mk] in ("Client", "Company", "")):
                setattr(render_model.metadata, mk, mv)
        if (norm.get("metadata") or {}).get("date") and not render_model.metadata.date:
            render_model.metadata.date = str(norm["metadata"]["date"])
        if (norm.get("metadata") or {}).get("proposal_id") and not render_model.metadata.proposal_id:
            render_model.metadata.proposal_id = str(norm["metadata"]["proposal_id"])
    else:
        render_model = build_render_model_from_payload(payload, org_branding=org_branding)

    html = render_preview_html(render_model)
    return HTMLResponse(content=html)


@router.post("/{proposal_id}/sections/{section_id}/ai-edit", response_model=AIEditResponse)
async def ai_edit_proposal_section(
    proposal_id: str,
    section_id: str,
    body: AIEditRequest,
    ctx: TenantContext = Depends(get_tenant_context("proposal:update")),
    svc: ProposalService = Depends(get_service(ProposalService)),
):
    payload = await svc.get_document(proposal_id, ctx.organization_id)
    sections = payload.get("sections") or {}
    if section_id not in sections:
        raise HTTPException(status_code=404, detail=f"Section '{section_id}' not found")

    raw_section = sections[section_id]
    if body.selected_text:
        content_to_edit = body.selected_text
    elif body.field_key and isinstance(raw_section, dict):
        field_val = raw_section.get(body.field_key, "")
        content_to_edit = str(field_val) if field_val is not None else ""
    elif isinstance(raw_section, str):
        content_to_edit = raw_section
    else:
        import json as _json
        content_to_edit = _json.dumps(raw_section, indent=2, default=str)

    section_label = section_id.replace("_", " ").title()
    return await ai_edit_service.edit_content(
        operation=body.operation,
        content=content_to_edit,
        section_label=section_label,
        field_key=body.field_key,
        instruction=body.instruction,
    )
