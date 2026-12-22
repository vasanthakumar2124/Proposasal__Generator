import logging

from app.config.constants import detect_currency
from app.config.settings import settings
from app.graph.state import ProposalState
from app.llm import llm_client
from app.agents import RequirementAgent, RAGAgent, WriterAgent
from app.engines.proposal_context_builder import ProposalContextBuilder

logger = logging.getLogger("proposalcraft.graph.nodes")

requirement_agent = RequirementAgent(llm_client)
rag_agent = RAGAgent(llm_client)
writer_agent = WriterAgent(llm_client)
context_builder = ProposalContextBuilder(llm_client)

# Cap on writer re-runs driven by rubric findings (avoids infinite loops).
MAX_RUBRIC_RETRIES = 2

ENGINE_SECTION_MAP = {
    "pricing": "pricing_data",
    "sla": "sla_data",
    "timeline": "timeline_data",
}


def _build_about_company(state: ProposalState) -> dict:
    """Build About Us deterministically from the org's CompanyProfile, project
    requirements, and RAG context so we avoid an LLM call and never hallucinate
    company credentials or metrics."""
    reqs = state.get("requirements") or {}
    rag = state.get("rag_context") or {}
    cp = state.get("company_profile") or {}
    domain_raw = str(reqs.get("domain", "custom") or "custom").replace("_", " ").strip()
    project_type_raw = str(reqs.get("project_type") or "software").replace("_", " ").strip()
    if domain_raw.lower() == "custom" and project_type_raw.lower() == "custom":
        solution_descriptor = "enterprise software"
    elif domain_raw.lower() == project_type_raw.lower():
        solution_descriptor = domain_raw
    elif domain_raw.lower() == "custom":
        solution_descriptor = project_type_raw
    elif project_type_raw.lower() == "custom":
        solution_descriptor = domain_raw
    else:
        solution_descriptor = f"{domain_raw} {project_type_raw}"
    domain = domain_raw

    company_name = str(cp.get("company_name") or "").strip()
    tagline = str(cp.get("tagline") or "").strip()
    cp_desc = str(cp.get("description") or "").strip()
    years = cp.get("years_experience")
    projects = cp.get("project_count")
    team_size = cp.get("team_size")
    services = [str(s).strip() for s in (cp.get("services") or []) if str(s).strip()]
    specs = [str(s).strip() for s in (cp.get("specializations") or []) if str(s).strip()]
    techs = [str(t).strip() for t in (cp.get("technologies") or []) if str(t).strip()]
    certs = [str(c).strip() for c in (cp.get("certifications") or []) if str(c).strip()]
    key_clients = [str(k).strip() for k in (cp.get("key_clients") or []) if str(k).strip()]
    industries = [str(i).strip() for i in (cp.get("industries_served") or []) if str(i).strip()]

    who_parts: list[str] = []
    if company_name and cp_desc:
        who_parts.append(f"{company_name}{' — ' + tagline if tagline else ''}. {cp_desc}")
    elif company_name:
        who_parts.append(
            f"{company_name} is a software delivery partner specializing in reliable, scalable "
            f"{solution_descriptor} solutions tailored to complex operational workflows."
        )
    else:
        who_parts.append(
            f"We are a software engineering consultancy focused on building reliable, maintainable "
            f"{solution_descriptor} systems aligned to measurable client outcomes."
        )

    who_parts.append(
        "Our engineers operate in senior-led cross-functional squads combining architecture, "
        "full-stack implementation, automated QA, and cloud operations so your stakeholders work "
        "directly with the team delivering the platform from discovery through post-launch support. "
        "Rather than handing work across siloed departments, the same technical lead and core engineers "
        "stay accountable from initial requirements validation through production release and handover."
    )
    if services:
        who_parts.append("Core service capabilities include " + ", ".join(services[:6]) + ".")
    if specs:
        who_parts.append("Domain specializations cover " + ", ".join(specs[:6]) + ".")

    exp_parts: list[str] = []
    stats: list[str] = []
    if years:
        stats.append(f"{years}+ years of engineering delivery experience")
    if projects:
        stats.append(f"{projects}+ delivered client engagements")
    if team_size:
        stats.append(f"a multidisciplinary team of {team_size} specialists")
    if stats:
        prefix = f"{company_name} brings " if company_name else "Our delivery organization brings "
        exp_parts.append(prefix + ", ".join(stats) + ".")
    else:
        exp_parts.append(
            f"Our delivery team brings hands-on experience shipping {solution_descriptor} platforms across "
            "discovery, architecture design, iterative implementation, security hardening, and production support. "
            "Over multiple delivery cycles we have established repeatable engineering standards for API design, "
            "role-based access control, automated testing, and zero-downtime deployment pipelines."
        )
    if industries:
        exp_parts.append("Industries served include " + ", ".join(industries[:6]) + ".")
    if techs:
        exp_parts.append("Production engineering expertise spans " + ", ".join(techs[:8]) + ".")
    if certs:
        exp_parts.append("Recognized certifications and standards compliance include " + ", ".join(certs[:5]) + ".")
    if key_clients:
        exp_parts.append("Representative client engagements include " + ", ".join(key_clients[:5]) + ".")

    exp_parts.append(
        "Every engagement follows transparent milestone governance, automated regression testing, "
        "documented architecture decisions, and structured knowledge transfer to internal teams. "
        "Weekly sprint demos, shared issue tracking, security reviews, and active risk registers keep "
        "client stakeholders informed on schedule, budget burn, acceptance criteria, and technical "
        "trade-offs before any scope changes occur."
    )

    why: list[str] = []
    if years:
        why.append(f"{years}+ years of proven delivery across {solution_descriptor} systems")
    if projects:
        why.append(f"Track record of {projects}+ completed client implementations")
    if certs:
        why.append(f"Verified standards adherence ({', '.join(certs[:3])}) embedded into delivery")
    if techs:
        why.append(f"Proven production mastery across {', '.join(techs[:4])}")
    req_desc = str(reqs.get("description") or "")
    for bp in (rag.get("best_practices") or []):
        bp_str = str(bp or "").strip()
        if bp_str and _is_safe_delivery_practice(bp_str, domain, req_desc) and bp_str not in why:
            why.append(bp_str)
        if len(why) >= 4:
            break
    for fallback_point in (
        f"Dedicated senior-led {solution_descriptor} delivery squad with direct stakeholder communication",
        "Transparent sprint milestones, predictable fixed-scope pricing, and right-sized support targets",
        "Full source-code ownership, documentation, and structured post-launch handover",
        "Security-by-design architecture with role-based access control and clean audit traceability",
    ):
        if len(why) >= 4:
            break
        if fallback_point not in why:
            why.append(fallback_point)

    return {
        "who_we_are": " ".join(who_parts),
        "experience": " ".join(exp_parts),
        "why_choose_us": why[:4],
    }


_PROJECT_REQ_PREFIXES = (
    "design ",
    "ensure ",
    "allow ",
    "patients ",
    "implementing patient",
    "the system ",
    "must ",
    "should ",
    "support patient",
    "view invoices",
    "submit payments",
    "track insurance",
)


def _is_safe_delivery_practice(text: str, domain: str, description: str) -> bool:
    """Allow vendor engineering delivery practices in Why Choose Us while blocking
    project requirement imperatives, unverified percentages, and off-domain jargon."""
    from app.rag.service import has_off_domain_jargon

    clean = " ".join(str(text or "").split()).strip()
    if not clean or len(clean) > 160:
        return False
    lower = clean.lower()
    if "%" in lower or "call-center" in lower or "call center" in lower:
        return False
    if any(lower.startswith(prefix) for prefix in _PROJECT_REQ_PREFIXES):
        return False
    if has_off_domain_jargon(clean, domain=domain, description=description):
        return False
    return True


def _generate_methodology(state: ProposalState, phases: list) -> dict | None:
    """LLM-generated methodology wording grounded in the actual timeline phases.
    Returns None when there is no description to ground on or the call fails."""
    reqs = state.get("requirements") or {}
    description = reqs.get("description") or reqs.get("project_domain_description") or ""
    if not str(description).strip():
        return None
    try:
        from app.llm.prompts import METHODOLOGY_SYSTEM_PROMPT, METHODOLOGY_TEMPLATE
        import json as _json

        prompt = f"{METHODOLOGY_SYSTEM_PROMPT}\n\n{METHODOLOGY_TEMPLATE.format(
            domain=reqs.get("domain", "custom"),
            description=description,
            phases=_json.dumps(phases, indent=2, ensure_ascii=False),
        )}"
        return llm_client.generate_json(prompt, complexity="simple", max_tokens=1200)
    except Exception as e:
        logger.warning("methodology LLM generation failed: %s", e)
        return None


def _merge_engine_sections(final: dict, business_context: dict) -> None:
    for section_key, data_key in ENGINE_SECTION_MAP.items():
        data = business_context.get(data_key) or {}
        if isinstance(data, dict) and data:
            final[section_key] = data

    tech_data = business_context.get("tech_stack_data") or {}
    stack = tech_data.get("technology_stack") or {}
    if isinstance(stack, dict):
        final["technology_stack"] = {
            layer: [item.get("name", str(item)) for item in techs if isinstance(item, dict)]
            for layer, techs in stack.items()
            if techs
        }
        if isinstance(tech_data.get("alignment"), dict) and tech_data["alignment"]:
            final["technology_stack"]["alignment"] = tech_data["alignment"]
        rationale = tech_data.get("rationale")
        if rationale:
            final["technology_stack"]["rationale"] = rationale

    modules = (business_context.get("module_data") or {}).get("modules") or []
    if modules:
        core = (business_context.get("module_data") or {}).get("core_modules") or []
        advanced = (business_context.get("module_data") or {}).get("advanced_modules") or []
        if core or advanced:
            final["module_breakdown"] = {
                "standard_modules": [
                    {
                        "module_name": m.get("name", ""),
                        "description": m.get("description", ""),
                        **({"workflow_steps": m["workflow_steps"]} if m.get("workflow_steps") else {}),
                    }
                    for m in core
                    if isinstance(m, dict)
                ],
                "custom_modules": [
                    {
                        "module_name": m.get("name", ""),
                        "description": m.get("description", ""),
                        **({"workflow_steps": m["workflow_steps"]} if m.get("workflow_steps") else {}),
                    }
                    for m in advanced
                    if isinstance(m, dict)
                ],
            }
        else:
            final["module_breakdown"] = [
                {
                    "module_name": m.get("name", ""),
                    "description": m.get("description", ""),
                    **({"workflow_steps": m["workflow_steps"]} if m.get("workflow_steps") else {}),
                }
                for m in modules
                if isinstance(m, dict)
            ]

    members = (business_context.get("team_data") or {}).get("team_members") or []
    if members:
        final["team"] = [
            {
                "role": m.get("title", m.get("role", "")),
                "seniority": m.get("seniority", ""),
                "allocation": m.get("allocation", ""),
            }
            for m in members
            if isinstance(m, dict)
        ]

    support = (business_context.get("support_data") or {}).get("recommended_plan") or {}
    if support:
        final["support"] = {
            "recommended_plan": support.get("name", ""),
            "hours": support.get("hours", ""),
            "response_time": support.get("response_time", ""),
            "channels": ", ".join(support.get("channels", [])),
            "included": support.get("included", []),
        }

    deliverables = []
    for phase in (business_context.get("timeline_data") or {}).get("phases", []):
        for d in phase.get("deliverables", []):
            if d not in deliverables:
                deliverables.append(d)
    if not deliverables:
        for m in modules:
            name = m.get("name", "") if isinstance(m, dict) else ""
            if name:
                deliverables.append(name)
    if deliverables:
        final["deliverables"] = deliverables

    roi_metrics = (business_context.get("roi_data") or {}).get("roi_metrics")
    if isinstance(roi_metrics, list) and roi_metrics and isinstance(final.get("pricing"), dict):
        final["pricing"] = {**final["pricing"], "roi_metrics": roi_metrics}

    risks = (business_context.get("risk_data") or {}).get("risks")
    if isinstance(risks, list) and risks:
        impact_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        top_risks = sorted(
            [r for r in risks if isinstance(r, dict)],
            key=lambda r: impact_rank.get(str(r.get("impact", "")).lower(), 9),
        )[:6]
        if top_risks:
            sol = final.get("proposed_solution")
            if not isinstance(sol, dict):
                sol = {"overview": str(sol)} if sol else {}
            else:
                sol = dict(sol)
            sol["risk_mitigation"] = [
                {
                    "risk": r.get("risk", ""),
                    "impact": str(r.get("impact", "")).title(),
                    "mitigation": r.get("mitigation", ""),
                    "contingency": r.get("contingency", ""),
                }
                for r in top_risks
            ]
            final["proposed_solution"] = sol


def _merge_system_sections(final: dict, business_context: dict, state: ProposalState) -> None:
    phases = (business_context.get("timeline_data") or {}).get("phases") or []
    if isinstance(phases, list) and phases and not final.get("methodology"):
        llm_methodology = _generate_methodology(state, phases)
        if llm_methodology and not llm_methodology.get("_parse_error"):
            if isinstance(llm_methodology.get("phases"), list) and llm_methodology["phases"]:
                final["methodology"] = {
                    "approach": str(llm_methodology.get("approach", "")),
                    "phases": [str(p) for p in llm_methodology["phases"]],
                    "ceremonies": [str(c) for c in (llm_methodology.get("ceremonies") or [])],
                }
        if not final.get("methodology"):
            logger.warning("methodology LLM fallback fired — using deterministic phase text")
            steps = []
            for p in phases:
                if not isinstance(p, dict):
                    continue
                name = str(p.get("name") or p.get("phase") or "").strip()
                if not name or name.isdigit():
                    continue
                duration = p.get("duration_weeks") or ""
                activities = p.get("activities") or []
                detail = f"{name} ({duration} weeks)" if duration else name
                if isinstance(activities, list) and activities:
                    detail += " — " + "; ".join(str(a) for a in activities[:3])
                steps.append(detail)
            if steps:
                final["methodology"] = {
                    "approach": "Agile-Scrum with iterative sprint cycles and regular stakeholder reviews",
                    "phases": steps,
                    "ceremonies": [
                        "Daily standups",
                        "Sprint planning and review",
                        "Retrospectives",
                        "Stakeholder demo sessions",
                    ],
                }

    rag = state.get("rag_context") or {}
    cp_case_studies = (state.get("company_profile") or {}).get("case_studies") or []
    verified_flag = bool(state.get("has_verified_case_studies") or state.get("past_proposal_chunks") or cp_case_studies)
    cs = cp_case_studies if cp_case_studies else (rag.get("relevant_case_studies") or [] if verified_flag else [])
    if isinstance(cs, list) and cs and not final.get("case_studies"):
        final["case_studies"] = [
            c
            if isinstance(c, dict)
            else {
                "title": _word_safe_title(str(c).split(".")[0], 72) or "Verified Case Study",
                "description": str(c),
            }
            for c in cs[:2]
        ]

    if not final.get("about_company"):
        final["about_company"] = _build_about_company(state)


def _word_safe_title(text: str, limit: int = 72) -> str:
    clean = " ".join(str(text or "").split()).strip()
    if len(clean) <= limit:
        return clean
    truncated = clean[:limit].rsplit(" ", 1)[0].strip()
    return truncated or clean[:limit]


def _merge_rfp_traceability(final: dict, state: ProposalState) -> None:
    """Attach extracted RFP compliance matrix, compliance clauses, and target
    deadlines to final_proposal sections so exports render them at $0 LLM cost."""
    reqs = state.get("requirements") or {}
    if not isinstance(reqs, dict):
        return

    matrix = reqs.get("compliance_matrix")
    clauses = reqs.get("compliance_clauses")
    has_matrix = isinstance(matrix, dict) and bool(matrix.get("rows"))
    has_clauses = isinstance(clauses, list) and bool(clauses)
    if has_matrix or has_clauses:
        req_sec = final.get("requirement_analysis")
        if not isinstance(req_sec, dict):
            req_sec = {"items": req_sec} if isinstance(req_sec, list) else {}
            final["requirement_analysis"] = req_sec
        if has_matrix:
            req_sec["compliance_matrix"] = matrix
        if has_clauses:
            req_sec["compliance_clauses"] = clauses

    deadlines = reqs.get("deadlines")
    if isinstance(deadlines, list) and deadlines and isinstance(final.get("timeline"), dict):
        final["timeline"]["rfp_deadlines"] = deadlines


def finalizer_node(state: ProposalState) -> ProposalState:
    logger.info("Finalizing proposal output")
    draft = state.get("proposal_draft", {})
    # Guard: skip finalization when draft is empty or errored — building a
    # final proposal from garbage would mask the underlying failure.
    if not isinstance(draft, dict) or not draft or draft.get("_parse_error"):
        logger.warning(
            "Skipping finalizer: proposal_draft is %s",
            "empty" if not draft else f"errored ({draft.get('_parse_error')})",
        )
        state["error"] = state.get("error") or (
            f"Finalization skipped: draft is "
            + ("empty" if not draft else f"errored ({draft.get('_parse_error')})")
        )
        return state
    review = state.get("review", {})
    business_context = state.get("business_context", {}) or {}

    improved = review.get("improved_proposal", {}) if isinstance(review, dict) else {}

    final = dict(draft) if isinstance(draft, dict) else {}
    if isinstance(improved, dict) and improved:
        final.update({k: v for k, v in improved.items() if v})

    from app.templates.section_rules import SECTION_RULES

    known_keys = set(SECTION_RULES.keys()) | {"diagram_data", "deliverables"}
    final = {k: v for k, v in final.items() if k in known_keys}

    _merge_engine_sections(final, business_context)
    _merge_system_sections(final, business_context, state)
    _merge_rfp_traceability(final, state)

    source_type = (
        state.get("source_type")
        or (state.get("normalized_context") or {}).get("source")
        or ("rfp" if (state.get("requirements") or {}).get("compliance_matrix") else "manual")
    )
    if source_type == "manual" and isinstance(final.get("terms"), dict):
        final["terms"].pop("declaration", None)
    if source_type == "manual":
        final.pop("case_studies", None) if not state.get("has_verified_case_studies") and not (state.get("company_profile") or {}).get("case_studies") else None

    from app.agents.writer_agent import _sanitize_grounded_prose
    final = _sanitize_grounded_prose(final, business_context)

    diagrams = business_context.get("diagram_data", {})
    if diagrams:
        final["diagram_data"] = {
            "workflow_svg": diagrams.get("workflow_svg", ""),
            "timeline_svg": diagrams.get("timeline_svg", ""),
            "architecture_svg": diagrams.get("architecture_svg", ""),
        }
        if diagrams.get("architecture_svg"):
            final["system_architecture"] = {"diagram": diagrams["architecture_svg"], "description": ""}

    state["final_proposal"] = final
    return state


def requirement_node(state: ProposalState) -> ProposalState:
    logger.info("Running requirement extraction agent")
    try:
        state = requirement_agent.run(state)
    except Exception as e:
        logger.error("Requirement agent failed: %s", e, exc_info=True)
        state["error"] = str(e)
    return state


def business_engines_node(state: ProposalState) -> ProposalState:
    logger.info("Running business engines")
    reqs = state.get("requirements", {}) or {}
    engine_input = {
        "source": (
            state.get("source_type")
            or (state.get("normalized_context") or {}).get("source")
            or ("rfp" if reqs.get("compliance_matrix") else "manual")
        ),
        "domain": reqs.get("domain", "custom"),
        "project_type": reqs.get("project_type", "web_app"),
        "client_input": state.get("raw_client_input") or reqs.get("client_input") or "",
        "description": reqs.get("description", ""),
        "project_domain_description": reqs.get("project_domain_description") or reqs.get("description", ""),
        "core_features": reqs.get("core_features", []) or [],
        "budget_range": reqs.get("budget_range") or "mid",
        "budget_amount": reqs.get("budget_amount"),
        "budget_currency": reqs.get("budget_currency") or "",
        "timeline_constraint": reqs.get("timeline_constraint") or "normal",
        "target_duration_weeks": reqs.get("target_duration_weeks"),
        "target_duration_months": reqs.get("target_duration_months"),
        "project_scale": reqs.get("project_scale") or "",
        "deadlines": reqs.get("deadlines") or [],
        "hourly_rates": (state.get("company_profile") or {}).get("hourly_rates") or {},
        "currency": detect_currency(
            reqs.get("description", ""),
            explicit=reqs.get("budget_currency") or reqs.get("currency") or (state.get("company_profile") or {}).get("currency"),
            fallback=settings.DEFAULT_CURRENCY,
        ),
    }
    try:
        context = context_builder.run(engine_input)
        state["business_context"] = context
    except Exception as e:
        logger.error("Business engines failed: %s", e, exc_info=True)
        state["business_context"] = {}
        state["error"] = str(e)
    return state


def rag_node(state: ProposalState) -> ProposalState:
    reqs = state.get("requirements", {})
    domain = reqs.get("domain", "custom")
    description = reqs.get("description", "")
    project_type = reqs.get("project_type", "web_app")
    org_id = state.get("organization_id")
    client_id = state.get("client_id")

    try:
        from app.rag import qdrant_service
        from app.rag.ingest import ingest_pipeline
        from app.rag.service import (
            RAG_GLOBAL_MIN_SCORE,
            RAG_ORG_MIN_SCORE,
            is_domain_compatible,
        )

        qdrant_service.initialize()
        ingest_pipeline.seed_default_knowledge()
        rag_chunks = []
        case_study_chunks = []
        verified_case_study_chunks = []
        past_win_chunks = []
        seen_chunks: set[str] = set()
        query = f"{domain} {project_type} {description}"
        if len(query.strip()) > 10:
            for coll in ["industry_knowledge", "best_practices", "technology_knowledge", "pricing_data", "case_studies"]:
                try:
                    # Org-scoped knowledge (uploaded documents) takes priority,
                    # then domain-compatible entries from the shared knowledge bases.
                    if org_id:
                        for r in qdrant_service.search(
                            query,
                            collection_name=coll,
                            top_k=4,
                            score_threshold=RAG_ORG_MIN_SCORE,
                            org_id=org_id,
                        ):
                            if not is_domain_compatible(
                                r.metadata,
                                r.content,
                                domain=domain,
                                description=description,
                                project_type=project_type,
                                strict_industry=False,
                            ):
                                continue
                            if r.content not in seen_chunks:
                                seen_chunks.add(r.content)
                                rag_chunks.append(r.content)
                                if coll == "case_studies":
                                    case_study_chunks.append(r.content)
                                    verified_case_study_chunks.append(r.content)

                    results = qdrant_service.search(
                        query,
                        collection_name=coll,
                        top_k=5,
                        score_threshold=RAG_GLOBAL_MIN_SCORE,
                    )
                    for r in results:
                        if not is_domain_compatible(
                            r.metadata,
                            r.content,
                            domain=domain,
                            description=description,
                            project_type=project_type,
                            strict_industry=True,
                        ):
                            continue
                        if coll == "case_studies":
                            # Keep unverified seeded global case studies in case_study_chunks
                            # for RAG inspection, without marking has_verified_case_studies=True.
                            if r.content not in seen_chunks:
                                seen_chunks.add(r.content)
                                case_study_chunks.append(r.content)
                            continue
                        if r.content not in seen_chunks:
                            seen_chunks.add(r.content)
                            rag_chunks.append(r.content)
                except Exception as e:
                    logger.warning("RAG search failed for collection %s: %s", coll, e)
            # Past-wins grounding: the org's own won proposals, scoped to the
            # current client. Payload filter keeps other clients' material out
            # of context entirely (first line of the cross-client leak defense).
            if org_id and client_id:
                try:
                    from qdrant_client.models import Filter, FieldCondition, MatchValue

                    won_filter = Filter(must=[
                        FieldCondition(key="asset_type", match=MatchValue(value="past_proposal")),
                        FieldCondition(key="outcome", match=MatchValue(value="won")),
                        FieldCondition(key="client_id", match=MatchValue(value=client_id)),
                    ])
                    for r in qdrant_service.search(
                        query,
                        collection_name="past_proposals",
                        top_k=3,
                        score_threshold=0.0,
                        payload_filter=won_filter,
                        org_id=org_id,
                    ):
                        past_win_chunks.append(r.content)
                except Exception as e:
                    logger.warning("Past-wins RAG search failed: %s", e)
            # Past wins get retrieval priority: prepended so they anchor the
            # RAG context before generic knowledge.
            rag_chunks = past_win_chunks + rag_chunks
        state["rag_chunks"] = rag_chunks[:12]
        state["case_study_chunks"] = case_study_chunks[:3]
        state["past_proposal_chunks"] = past_win_chunks
        state["has_verified_case_studies"] = bool(
            verified_case_study_chunks
            or past_win_chunks
            or (state.get("company_profile") or {}).get("case_studies")
        )
    except Exception as e:
        logger.warning("Qdrant search failed, using empty RAG: %s", e)
        state["rag_chunks"] = []

    logger.info("Running RAG context agent with %d chunks", len(state.get("rag_chunks", [])))
    try:
        state = rag_agent.run(state)
    except Exception as e:
        logger.error("RAG agent failed: %s", e, exc_info=True)
        state["error"] = str(e)
    return state


def writer_node(state: ProposalState) -> ProposalState:
    logger.info("Running proposal writer agent")
    try:
        state = writer_agent.run(state)
    except Exception as e:
        logger.error("Writer agent failed: %s", e, exc_info=True)
        state["error"] = str(e)
    return state


def rubric_node(state: ProposalState) -> ProposalState:
    """In-graph quality gate: check the finalized proposal against the rubric.
    Runs AFTER finalizer so it evaluates what actually ships (engine sections
    merged in). Failures are recorded in state so the conditional edge can
    route back to the writer with specific findings (capped at
    MAX_RUBRIC_RETRIES)."""
    from app.agents.rubric_checker import check_proposal

    logger.info("Running rubric check on finalized proposal")
    document = state.get("final_proposal") or state.get("proposal_draft") or {}

    # Guard: skip rubric when the draft is empty or errored — checking
    # garbage produces misleading failures and wastes retries.
    if not isinstance(document, dict) or not document or document.get("_parse_error"):
        logger.warning(
            "Skipping rubric check: document is %s",
            "empty" if not document else f"errored ({document.get('_parse_error')})",
        )
        state["rubric_result"] = {"passed": True, "skipped": True, "reason": "empty_or_errored_draft"}
        state["rubric_issues"] = []
        return state

    business_context = state.get("business_context") or {}
    leak_markers = state.get("leak_block_markers") or []
    result = check_proposal(document, business_context, leak_markers=leak_markers or None)

    issues: list[str] = []
    if result.missing_sections:
        issues.append(f"Missing sections: {result.missing_sections}")
    if result.placeholder_sections:
        issues.append(f"Placeholder content in: {result.placeholder_sections}")
    if result.number_mismatches:
        issues.append(f"Number mismatches vs engine output: {result.number_mismatches}")
    if result.word_count_issues:
        issues.append(f"Word count too low: {result.word_count_issues}")
    if result.density_issues:
        issues.append(f"Sections too sparse: {result.density_issues}")
    if result.genericness_issues:
        issues.append(f"Generic phrasing: {result.genericness_issues}")
    if result.leak_issues:
        issues.append(f"Other-client content leaked: {result.leak_issues}")
    if result.consistency_issues:
        issues.append(f"Cross-section consistency issues: {result.consistency_issues}")

    state["rubric_result"] = {
        "passed": result.passed,
        "missing_sections": result.missing_sections,
        "placeholder_sections": result.placeholder_sections,
        "number_mismatches": result.number_mismatches,
        "word_count_issues": result.word_count_issues,
        "density_issues": result.density_issues,
        "genericness_issues": result.genericness_issues,
        "leak_issues": result.leak_issues,
        "consistency_issues": result.consistency_issues,
        "issues": issues,
    }
    state["rubric_issues"] = issues
    state["rubric_retries"] = (state.get("rubric_retries") or 0) + 1

    # When retries are exhausted and the rubric still hasn't passed, mark the
    # proposal as failed so run_and_finalize() sets status="error" instead of
    # "draft" (which would present broken content to the user).
    if not result.passed and state["rubric_retries"] >= MAX_RUBRIC_RETRIES:
        state["error"] = (
            f"Rubric check failed after {state['rubric_retries']} attempts: "
            + "; ".join(issues[:3])
        )

    logger.info("Rubric result: passed=%s retries=%d %s", result.passed, state["rubric_retries"], result)
    return state
