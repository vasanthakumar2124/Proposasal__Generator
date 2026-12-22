import json

WRITER_SYSTEM_PROMPT = """You are a principal solutions consultant writing winning enterprise RFP responses.
Write with crisp executive authority — concrete, scannable, and strictly tailored to this client's project.
Every claim must reference a specific workflow, extracted requirement, module, technology, timeline phase,
or investment/ROI figure from the provided project context.

Avoid generic padding ("state-of-the-art", "best-in-class", "seamless user experience", "robust functionality")
and never repeat the exact same sentence structure or cost figure across adjacent paragraphs. Vary sentence
cadence: lead with the client's outcome, name the exact module or stack component that achieves it, and close
with measurable operational impact.

Never copy material verbatim from unrelated industries or other clients. Adapt all insights to belong
exclusively to this client's operational environment."""

WRITER_BATCHES = [
    ("executive_summary", "client_understanding", "requirement_analysis"),
    ("proposed_solution", "security", "terms"),
    ("conclusion",),
]

WRITER_SCHEMAS = {
    "executive_summary": {
        "kpi_highlights": ["3-4 concise KPI cards formatted as 'Metric Value | Operational Label' drawn directly from context/RFP scale"],
        "business_overview": "prose, 5-6 crisp executive sentences: client domain context, tender scale, and primary operational mandate",
        "problem_statement": "prose, 4-5 concise sentences: concrete operational bottlenecks and manual delays in current workflows",
        "proposed_solution": "prose, 5-6 concrete sentences: solution vision naming the primary modules, chosen RFP-aligned stack, and command visibility",
        "expected_roi": "prose, 3-4 sentences quoting Business Analysis payback period, ROI percentages, and annual operational benefits",
        "business_value": "prose, 4-5 sentences connecting delivery milestones to measurable citizen/enterprise service outcomes",
        "key_benefits": ["5-6 scannable consulting statements ('Headline — concrete capability & measurable client outcome', 2 sentences each)"],
    },
    "client_understanding": {
        "business_overview": "prose, 5-6 sentences analyzing the client's operating model, evaluation priorities, and stakeholder needs",
        "current_challenges": ["4-5 scannable statements describing concrete workflow gaps and operational risks (2 concise sentences each)"],
        "pain_points": ["4-5 specific pain points tied to manual processes, latency, or fragmented visibility (2 concise sentences each)"],
        "business_goals": ["4-5 target business objectives aligned with RFP deliverables and deadlines (2 concise sentences each)"],
        "opportunities": ["4-5 modernization opportunities unlocked by the proposed platform (2 concise sentences each)"],
    },
    "requirement_analysis": {
        "functional_requirements": ["5-6 crisp numbered/named requirement-to-module mappings ('Requirement Area — responsible module & verification behavior', 2 sentences each)"],
        "non_functional_requirements": ["4-5 concrete SLA/NFR commitments (latency, availability, concurrency, auditability with metrics, 2 sentences each)"],
        "assumptions": ["3-4 explicit project delivery assumptions covering client data access and approvals (1-2 clear sentences each)"],
        "dependencies": ["3-4 external system, API, or stakeholder sign-off dependencies named directly from context (1-2 clear sentences each)"],
    },
    "proposed_solution": {
        "overview": "prose, 5-6 sentences summarizing how the functional modules operate together cleanly end-to-end",
        "architecture": "prose, 5-6 sentences explaining the layered architecture naming ONLY the exact backend, frontend, database, and cloud technologies from canonical_facts / tech_stack_data",
        "workflow": "prose, 5-6 sentences walking step-by-step through data ingestion, processing, alerting, and reporting",
        "data_flow": "prose, 4-5 sentences detailing payloads, real-time queues/stores, degradation fallback, and persistence boundaries",
        "operational_optimization": "prose, 4-5 sentences detailing tender-specific optimizations (API quota governance, tiered polling, field/mobile integration, or peak load cost control)",
        "deployment": "prose, 4-5 sentences describing containerization, sovereign/cloud hosting, CI/CD environments, staging validation, and observability",
        "security": "prose, 4-5 sentences detailing transport/storage encryption, role isolation, and vulnerability scanning",
        "scalability": "prose, 4-5 sentences describing horizontal scaling, caching, and handling growth targets cleanly",
        "future_expansion": "prose, 3-4 sentences outlining Phase 2 roadmap extensibility aligned with client growth",
    },
    "security": {
        "authentication": "prose, 4-5 sentences specifying SSO/OAuth2/JWT flows, MFA, and token rotation",
        "authorization": "prose, 4-5 sentences specifying RBAC roles, tenant isolation, and least-privilege enforcement",
        "encryption": "prose, 4-5 sentences specifying TLS 1.3 in transit, AES-256 at rest, and secret/key rotation",
        "audit_logs": "prose, 4-5 sentences specifying tamper-evident event trails, retention, and incident traceability",
        "owasp": "prose, 4-5 sentences detailing OWASP Top 10 protections (input validation, rate limiting, CSRF/SSRF defenses)",
        "backup": "prose, 4-5 sentences detailing automated daily backups, geo-redundancy, and concrete RPO/RTO targets",
    },
    "terms": {
        "assumptions": ["4 clear commercial & operational assumptions (scope freeze, UAT sign-off windows, staging access, 1-2 sentences each)"],
        "exclusions": ["4 explicit out-of-scope commercial exclusions (third-party licenses, cloud usage pass-through, hardware, etc., 1-2 sentences each)"],
        "amc_inclusions": ["4 explicit AMC support inclusions (L1/L2/L3 bug fixes, security patches, quarterly tuning, SLA reporting)"],
        "amc_exclusions": ["4 explicit AMC exclusions (third-party API pass-through, hardware damage, out-of-scope CRs)"],
        "confidentiality": "prose, 4-5 sentences summarizing mutual NDA protections, IP ownership transfer, and data handling",
        "warranty": "prose, 4-5 sentences defining post-launch defect warranty duration, severity response, and AMC transition",
        "declaration": "prose, 2-3 sentences stating formal bidder compliance attestation, validity period, and adherence to tender terms",
    },
    "conclusion": {
        "summary": "prose, 4-5 confident executive closing sentences quoting the EXACT timeline_weeks/timeline_months from canonical_facts, total investment, and business impact",
        "next_steps": ["4 concrete onboarding actions aligned with timeline_weeks WRITTEN WITHOUT 'Step N' prefix (e.g. 'Kickoff & Requirements Sign-Off — Project sponsor, Weeks 1-2, finalize PRD and architecture.', 1 concise sentence each)"],
    },
}

PROPOSAL_WRITER_TEMPLATE = """Generate a consulting-grade software development proposal in valid JSON format.
Produce ONLY the batch of sections listed below as a flat JSON object whose top-level keys match the
listed section names and whose inner fields match exactly.

Batch sections and fields:
{output_schema}

Requirements:
{requirements_json}

Business Analysis:
{business_context_json}

Rules:
- Output ONLY the batch sections listed above. No extra top-level keys.
- Use ONLY numbers, currencies, team sizes, timelines (exact timeline_weeks / timeline_months / phase_schedules), and technologies from canonical_facts and Business Analysis — copy pre-formatted currency strings (one_time_cost_formatted, monthly_cost_formatted, annual_amc_cost_formatted, five_year_tco_formatted, timeline_summary) verbatim without rewriting digits. Note: annual_cost_formatted is Year 1 total (development + 12 months); ongoing annual AMC renewal is annual_amc_cost_formatted (monthly_cost * 12).
- Technology strictness: describe ONLY technologies listed in canonical_facts.tech_stack; NEVER mention any technology listed in canonical_facts.excluded_technologies (for example, do not describe React Query as "Redis-style caching" and never mention Redis, MQTT, GIS, or AI/ML when absent from tech_stack), and NEVER write meta-phrases like "excluded technologies" or "per the excluded technologies list".
- Evidence grounding: do NOT invent unverified percentages (such as "reduce call/order volume by 40%" or efficiency stats) unless explicitly provided in requirements or roi_data; clearly label ROI figures as estimated business projections.
- SLA, support & scope consistency: mention SLA service credits ONLY if canonical_facts.has_service_credits is true; quote support hours and response targets verbatim from canonical_facts.support_plan; in conclusion.next_steps use ONLY the exact week ranges from canonical_facts.phase_schedules and never invent conflicting week spans or unconfigured support-hour caps.
- If optional_phase2_modules are listed in canonical_facts, frame them strictly as optional Phase 2 enhancements outside the core one-time quote and NEVER claim every optional module is included in the base quote.
- Default to Indian Rupees (₹ / INR) with Indian numbering (Lakhs/Crores or ₹XX,XX,XXX) matching the
  Business Analysis currency; never output US Dollar ($) figures when Business Analysis uses INR.
- Never use placeholders like "TBD", "Not Specified", or "N/A".
- Ground every paragraph and bullet in a named module, requirement, integration, or metric.
- Avoid repetitive phrasing across sections; keep each bullet sharp, informative, and scannable.
- Never copy raw internal snake_case field names (such as total_effort_hours, monthly_cost, one_time_cost, five_year_tco, total_duration_weeks, tech_stack_data, module_data, pricing_data, or timeline_data) into prose; always write clean English phrases.
{source_rules}
{rubric_issues_section}

Quality & Depth Standards:
- Narrative prose fields: 4-5 well-structured consulting sentences totaling ~65-95 words per field.
- Bullet list items: format as clear consulting points ("Topic — concrete implementation & measurable client outcome")
  in 1-2 crisp sentences (~22-35 words per bullet) with 4-6 bullets where applicable so every section reaches
  substantial depth without bloated padding or repetition.
"""

MANUAL_SOURCE_RULE = (
    "- This is a direct client PROJECT PROPOSAL (NOT a public tender/RFP). Do NOT mention 'this RFP', "
    "'the tender', 'bidder', or 'tender compliance', and do NOT invent bidder declarations."
)
RFP_SOURCE_RULE = (
    "- Ground compliance and tender commitments strictly in the uploaded RFP requirements and clauses."
)


def build_writer_template(batch_keys: tuple[str, ...], source: str = "rfp") -> str:
    """Compose the writer template for a batch of section keys."""
    schema: dict = {}
    for key in batch_keys:
        if key not in WRITER_SCHEMAS:
            continue
        sec_schema = dict(WRITER_SCHEMAS[key])
        if key == "terms" and source == "manual":
            sec_schema.pop("declaration", None)
        schema[key] = sec_schema
    schema_json = json.dumps(schema, indent=2, ensure_ascii=False) if schema else "{}"
    schema_json = schema_json.replace("{", "{{").replace("}", "}}")
    template = PROPOSAL_WRITER_TEMPLATE.replace("{output_schema}", schema_json)
    if source == "manual":
        template = (
            template
            .replace("tender scale", "project scale")
            .replace("RFP-aligned", "requirements-aligned")
            .replace("RFP deliverables", "project deliverables")
            .replace("tender-specific", "project-specific")
            .replace("{source_rules}", MANUAL_SOURCE_RULE)
        )
    else:
        template = template.replace("{source_rules}", RFP_SOURCE_RULE)
    return template
