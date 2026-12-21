import asyncio
import hashlib
import json
import logging
from datetime import datetime, timedelta, timezone

from bson import ObjectId

from app.domain.events import DomainEvent, EVENT_PROPOSAL_GENERATED, EVENT_PROPOSAL_FAILED
from app.infrastructure.database.mongodb import get_database
from app.infrastructure.events.bus import event_bus
from app.infrastructure.usage.context import set_usage_context
from app.infrastructure.usage.meter import set_usage_loop, usage_meter
from app.services.generation_context_service import context_metadata

logger = logging.getLogger("proposalcraft.generated_proposal_service")

DEDUPE_FRESHNESS = timedelta(hours=2)


def _build_generation_metadata(normalized_context: dict | None) -> dict:
    metadata = {"rubric_check": None, "rubric_retries": None}
    context_meta = context_metadata(normalized_context)
    if context_meta:
        metadata["context"] = context_meta
    return metadata


class GeneratedProposalService:
    async def _collection(self):
        db = await get_database()
        return db.generated_proposals

    async def start_generation(
        self,
        client_input: str,
        org_id: str,
        user_id: str,
        domain: str | None = None,
        project_type: str | None = None,
        idempotency_key: str | None = None,
        project_id: str | None = None,
        client_id: str | None = None,
        normalized_context: dict | None = None,
    ) -> dict:
        """Insert a status=processing placeholder and return immediately so the
        caller (API) can hand the workflow off to a background task. The doc is
        finalized in-place by run_and_finalize().

        Duplicate submissions are deduped: while a generation for this tenant is
        still processing, an explicit Idempotency-Key (preferred) or an identical
        (client_input, domain, project_type) request hash returns the in-flight
        doc instead of starting a new one.
        """
        if isinstance(normalized_context, dict) and not client_input:
            client_input = normalized_context.get("client_input", "")
        request_hash = hashlib.sha256(
            json.dumps([client_input, domain, project_type], sort_keys=True).encode()
        ).hexdigest()

        dedupe_filter: dict = {
            "organization_id": org_id,
            "status": "processing",
            "created_at": {"$gt": datetime.now(timezone.utc) - DEDUPE_FRESHNESS},
        }
        if project_id:
            dedupe_filter["project_id"] = project_id
        if idempotency_key:
            dedupe_filter["idempotency_key"] = idempotency_key
        else:
            dedupe_filter["request_hash"] = request_hash
        existing = await (await self._collection()).find_one(dedupe_filter)
        if existing:
            existing["_id"] = str(existing["_id"])
            logger.info(
                "Deduped generation: reusing in-flight %s (%s) for %s",
                existing["proposal_id"], existing["_id"], org_id,
            )
            return existing

        date_str = datetime.now(timezone.utc).strftime("%Y%m%d")
        new_id = ObjectId()
        doc = {
            "_id": new_id,
            "title": "Generating proposal...",
            "client_input": client_input,
            "sections": {},
            "requirements": {},
            "business_context": None,
            "review": None,
            "status": "processing",
            "error": None,
            "organization_id": org_id,
            "company_name": "",
            "company_logo": "",
            "proposal_id": f"PROP-{date_str}-{str(new_id)[-4:].upper()}",
            "created_by": user_id,
            "version": 1,
            "ai_generated": True,
            "generation_metadata": _build_generation_metadata(normalized_context),
            "idempotency_key": idempotency_key,
            "request_hash": request_hash,
            "project_id": project_id,
            "client_id": client_id,
            "domain": domain,
            "project_type": project_type,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
        await (await self._collection()).insert_one(doc)
        doc["_id"] = str(doc["_id"])
        await usage_meter.record_proposal_generation(org_id, user_id, str(doc["_id"]))
        logger.info("Generation started: %s (%s)", doc["proposal_id"], doc["_id"])
        return doc

    async def run_and_finalize(
        self,
        doc_id: str,
        client_input: str,
        org_id: str,
        user_id: str,
        domain: str | None = None,
        project_type: str | None = None,
        client_id: str | None = None,
        normalized_context: dict | None = None,
    ) -> dict:
        from app.graph.workflow import proposal_workflow

        if isinstance(normalized_context, dict) and not client_input:
            client_input = normalized_context.get("client_input", "")

        set_usage_context(org_id, user_id)
        set_usage_loop(asyncio.get_running_loop())

        leak_block_markers: list[str] = []
        if client_id:
            try:
                from app.services.kb_sync_service import kb_sync_service

                leak_block_markers = await kb_sync_service.compile_leak_block_markers(
                    org_id, client_id
                )
            except Exception as e:
                logger.warning("Leak marker compile failed: %s", e)

        normalized_requirements = None
        if isinstance(normalized_context, dict):
            normalized_requirements = normalized_context.get("requirements")

        needs_rfp_rescue = (
            normalized_requirements is None
            or (
                isinstance(normalized_requirements, dict)
                and not normalized_requirements.get("core_features")
                and len(str(normalized_requirements.get("description") or "")) < 140
            )
        )
        input_source = (
            (normalized_context.get("source") if isinstance(normalized_context, dict) else None)
            or "manual"
        )
        if needs_rfp_rescue:
            try:
                existing_doc = await self.get_proposal(doc_id)
                project_id = existing_doc.get("project_id") if isinstance(existing_doc, dict) else None
                if project_id:
                    from app.services.rfp_service import rfp_service, rfp_extraction_to_requirements

                    rfp_doc = await rfp_service.get_latest(org_id, project_id, include_content=True)
                    extraction = rfp_doc.get("extraction") if isinstance(rfp_doc, dict) else None
                    raw_text = str(rfp_doc.get("raw_text") or "") if isinstance(rfp_doc, dict) else ""
                    if isinstance(extraction, dict) and (extraction.get("key_requirements") or extraction.get("title") or raw_text):
                        input_source = "rfp"
                        base_reqs = normalized_requirements if isinstance(normalized_requirements, dict) else {}
                        rescued_reqs = rfp_extraction_to_requirements(
                            extraction,
                            domain=domain or base_reqs.get("domain"),
                            project_type=project_type or base_reqs.get("project_type"),
                            client_input=client_input or str(base_reqs.get("client_input") or ""),
                            compliance_matrix=rfp_doc.get("compliance_matrix") if isinstance(rfp_doc, dict) else None,
                            raw_text=raw_text,
                        )
                        normalized_requirements = rescued_reqs
                        if isinstance(normalized_context, dict):
                            normalized_context["requirements"] = rescued_reqs
                        logger.info(
                            "Reusing extracted RFP requirements for project %s (skipping LLM re-parse)",
                            project_id,
                        )
            except Exception as e:
                logger.warning("Could not load RFP extraction for requirement reuse: %s", e)

        # Load company profile for the org and inject into state.
        company_profile = None
        try:
            from app.services.company_profile_service import CompanyProfileService
            cp_svc = CompanyProfileService()
            cp = await cp_svc.get_profile(org_id)
            if cp:
                company_profile = {
                    "company_name": cp.company_name,
                    "tagline": cp.tagline,
                    "website": cp.website,
                    "industry": cp.industry,
                    "description": cp.description,
                    "services": cp.services,
                    "specializations": cp.specializations,
                    "technologies": cp.technologies,
                    "certifications": cp.certifications,
                    "key_clients": cp.key_clients,
                    "industries_served": cp.industries_served,
                    "project_count": cp.project_count,
                    "years_experience": cp.years_experience,
                    "team_size": cp.team_size,
                    "payment_terms": cp.payment_terms,
                    "billing_model": cp.billing_model,
                    "sla_terms": cp.sla_terms,
                    "support_hours": cp.support_hours,
                    "warranty_period": cp.warranty_period,
                    "legal_entity_name": cp.legal_entity_name,
                    "logo_url": cp.logo_url,
                    "proposal_footer": cp.proposal_footer,
                    "proposal_disclaimer": cp.proposal_disclaimer,
                    "hourly_rates": getattr(cp, "hourly_rates", {}) or {},
                    "case_studies": getattr(cp, "case_studies", []) or [],
                }
        except Exception as e:
            logger.warning("Could not load company profile: %s", e)

        initial_state = {
            "raw_client_input": client_input,
            "organization_id": org_id,
            "client_id": client_id,
            "domain": domain,
            "project_type": project_type,
            "normalized_requirements": normalized_requirements,
            "normalized_context": normalized_context,
            "source_type": input_source,
            "has_verified_case_studies": False,
            "requirements": None,
            "rag_context": None,
            "business_context": None,
            "company_profile": company_profile,
            "proposal_draft": None,
            "review": None,
            "final_proposal": None,
            "leak_block_markers": leak_block_markers,
            "error": None,
        }

        try:
            final_state = await proposal_workflow.ainvoke(initial_state)
        except Exception as e:
            logger.error("Workflow failed: %s", e, exc_info=True)
            final_state = {**initial_state, "error": str(e)}

        proposal_content = final_state.get("final_proposal") or final_state.get("proposal_draft") or {}
        reqs = final_state.get("requirements") or {}
        error = final_state.get("error")
        business_context = final_state.get("business_context")

        # Section completeness gate: if the draft has critical sections missing
        # (e.g. writer failed silently), treat it as an error so the status
        # becomes "error" instead of "draft".
        if not error and isinstance(proposal_content, dict):
            from app.templates.section_rules import SECTION_RULES
            required_sections = {
                k for k, v in SECTION_RULES.items()
                if isinstance(v, dict) and v.get("required", False)
            }
            missing = required_sections - set(proposal_content.keys())
            # Allow empty dict values — only flag truly absent keys
            missing = {s for s in missing if not proposal_content.get(s)}
            if missing:
                error = f"Critical sections missing: {', '.join(sorted(missing))}"
                logger.warning("Section completeness check failed: %s", error)

        # The rubric runs as an in-graph quality gate (rubric_check node) so it
        # can block/improve output. Here we only persist its result; a final
        # pass runs only if the workflow never reached the rubric node.
        rubric_check = final_state.get("rubric_result") if isinstance(final_state, dict) else None
        if rubric_check is None and isinstance(proposal_content, dict):
            try:
                from app.agents.rubric_checker import check_proposal

                rubric_result = check_proposal(
                    proposal_content,
                    business_context,
                    leak_markers=leak_block_markers or None,
                )
                rubric_check = {
                    "passed": rubric_result.passed,
                    "missing_sections": rubric_result.missing_sections,
                    "placeholder_sections": rubric_result.placeholder_sections,
                    "number_mismatches": rubric_result.number_mismatches,
                    "word_count_issues": rubric_result.word_count_issues,
                    "density_issues": rubric_result.density_issues,
                    "genericness_issues": rubric_result.genericness_issues,
                    "leak_issues": rubric_result.leak_issues,
                    "consistency_issues": rubric_result.consistency_issues,
                    "issues": (
                        rubric_result.missing_sections
                        + rubric_result.placeholder_sections
                        + rubric_result.number_mismatches
                        + rubric_result.word_count_issues
                        + rubric_result.density_issues
                        + rubric_result.genericness_issues
                        + rubric_result.leak_issues
                        + rubric_result.consistency_issues
                    ),
                }
                logger.info("Rubric check result (post-graph fallback): %s", rubric_result)
            except Exception as e:
                logger.warning("Rubric check failed: %s", e, exc_info=True)

        title = reqs.get("project_name", "Untitled Proposal") if isinstance(reqs, dict) else "Untitled Proposal"

        normalized_client_name = str((reqs or {}).get("client_name") or "").strip() if isinstance(reqs, dict) else ""
        if client_id and not normalized_client_name:
            try:
                from app.services.client_service import ClientService

                c_doc = await ClientService().get_client(client_id, org_id)
                if c_doc:
                    normalized_client_name = str(getattr(c_doc, "company_name", "") or getattr(c_doc, "name", "") or "").strip()
            except Exception:
                pass

        company_name = ((company_profile or {}).get("company_name") or "").strip()
        company_logo = ((company_profile or {}).get("logo_url") or "").strip()
        try:
            from app.services.organization_service import OrganizationService

            org = await OrganizationService().get_organization(org_id)
            if not company_name:
                company_name = getattr(org, "name", "") or ""
            if not company_logo:
                branding = getattr(org, "branding", None)
                company_logo = getattr(branding, "logo_url", "") or ""
        except Exception as e:
            logger.warning("Could not resolve organization branding: %s", e)

        from app.services.generation_context_service import extract_client_name

        resolved_client_name = extract_client_name(
            explicit_client_name=normalized_client_name,
            project_name=title,
            raw_text=client_input,
            vendor_name=company_name,
        ) or "Client"
        if isinstance(reqs, dict) and not reqs.get("client_name") and resolved_client_name != "Client":
            reqs["client_name"] = resolved_client_name

        final_meta = _build_generation_metadata(normalized_context)
        final_meta.setdefault("source", input_source)
        final_meta["rubric_check"] = rubric_check
        final_meta["rubric_retries"] = (
            final_state.get("rubric_retries") if isinstance(final_state, dict) else None
        )

        doc = {
            "title": title,
            "source": input_source,
            "client_name": resolved_client_name,
            "client_input": client_input,
            "sections": proposal_content if isinstance(proposal_content, dict) else {"content": str(proposal_content)},
            "requirements": reqs,
            "business_context": business_context,
            "review": final_state.get("review"),
            "status": "draft" if not error else "error",
            "error": error,
            "organization_id": org_id,
            "company_name": company_name,
            "company_logo": company_logo,
            "created_by": user_id,
            "version": 1,
            "ai_generated": True,
            "generation_metadata": final_meta,
            "updated_at": datetime.now(timezone.utc),
        }

        await (await self._collection()).update_one(
            {"_id": ObjectId(doc_id)},
            {"$set": doc},
        )
        if error:
            logger.warning("Generated proposal '%s' (%s) finalized with error: %s", title, doc_id, error)
        else:
            logger.info("Generated proposal '%s' (%s) finalized", title, doc_id)
        await event_bus.publish(
            DomainEvent(
                event_type=EVENT_PROPOSAL_GENERATED if not error else EVENT_PROPOSAL_FAILED,
                organization_id=org_id,
                user_id=user_id,
                resource_type="proposal",
                resource_id=doc_id,
                payload={"title": title, "error": error},
            )
        )
        await asyncio.sleep(0.05)
        if not error:
            try:
                from app.services.proposal_version_service import ProposalVersionService

                await ProposalVersionService().create_version(
                    doc_id,
                    org_id,
                    user_id,
                    title=title,
                    sections=proposal_content if isinstance(proposal_content, dict) else {"content": str(proposal_content)},
                    note="generated",
                )
            except Exception as e:
                logger.warning("Version snapshot failed for %s: %s", doc_id, e)
        if not error:
            try:
                from app.services.kb_sync_service import kb_sync_service

                await kb_sync_service.sync_finalized(
                    org_id,
                    doc_id,
                    title,
                    proposal_content if isinstance(proposal_content, dict) else {"content": str(proposal_content)},
                    outcome="pending",
                    client_id=client_id,
                    user_id=user_id,
                )
            except Exception as e:
                logger.warning("KB sync failed for %s: %s", doc_id, e)
        return {**doc, "_id": doc_id}
    async def list_proposals(self, org_id: str) -> list[dict]:
        cursor = (await self._collection()).find(
            {"organization_id": org_id, "is_archived": {"$ne": True}, "status": {"$ne": "archived"}}
        ).sort("created_at", -1)
        proposals = []
        async for p in cursor:
            p["_id"] = str(p["_id"])
            proposals.append(p)
        return proposals

    async def get_proposal(self, proposal_id: str) -> dict | None:
        from bson import ObjectId
        p = await (await self._collection()).find_one(
            {"_id": ObjectId(proposal_id), "is_archived": {"$ne": True}, "status": {"$ne": "archived"}}
        )
        if p:
            p["_id"] = str(p["_id"])
        return p

    async def delete_proposal(self, proposal_id: str) -> bool:
        result = await (await self._collection()).delete_one({"_id": ObjectId(proposal_id)})
        return result.deleted_count > 0
