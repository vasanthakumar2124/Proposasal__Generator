"""Phase 4: unified generation-context normalization + intelligence.

Both input paths converge here:

* Manual  -> extract structured requirements (RequirementAgent),
             then classify confidence, detect conflicts, and ask for missing
             info  (``analyze_manual``).
* RFP     -> reuse the stored extraction + compliance matrix, add per-item
             traceability (source=rfp), detect coverage conflicts, and ask
             for the info an RFP normally omits (``analyze_rfp``).

Both produce a ``NormalizedGenerationContext`` — a single common schema whose
``requirements`` dict feeds the existing LangGraph ``requirement`` node and
whose canonical ``client_input`` feeds the rest of the pipeline unchanged.

Everything except the initial extraction is deterministic Python (no extra LLM
calls) so the analysis layer is cheap, fast, and unit-testable.
"""

import logging
import re
from datetime import date

from app.agents.requirement_agent import RequirementAgent
from app.engines.constraint_parser import (
    derive_project_scale,
    extract_constraints_from_text,
    parse_core_features_answer,
)
from app.llm import llm_client

requirement_agent = RequirementAgent(llm_client)
from app.intelligence.engine import build_opportunity_intelligence
from app.schemas.generation_context import (
    ConfidenceSummary,
    MissingInfoQuestion,
    NormalizedGenerationContext,
    RequirementAnalysisResponse,
    RequirementConflict,
    RequirementTrace,
    RfpAnalysisResponse,
)
from app.schemas.intelligence import OpportunityIntelligence
from app.services.rfp_service import compile_rfp_brief

logger = logging.getLogger("proposalcraft.generation_context")

# Valid domain buckets mirror the RequirementAgent extraction schema.
DOMAIN_BUCKETS = {
    "healthcare", "erp", "fintech", "edtech", "ecommerce", "logistics",
    "realestate", "hospitality", "media", "manufacturing", "saas",
}
DOMAIN_KEYWORDS: dict[str, list[str]] = {
    "hospitality": [
        "restaurant", "hotel", "dining", "food service", "food delivery",
        "hospitality", "cafe", "bistro", "catering", "bakery", "kitchen",
        "table reservation", "menu display", "online ordering", "reservation", "guest",
    ],
    "healthcare": ["hospital", "patient", "healthcare", "medical", "clinic", "ehr", "hipaa", "telehealth"],
    "erp": ["erp", "enterprise resource", "purchase order", "procurement", "supply chain", "accounting"],
    "fintech": ["payment", "banking", "fintech", "wallet", "payroll", "ledger", "credit", "invoice"],
    "edtech": ["education", "learning", "student", "course", "lms", "classroom", "training"],
    "ecommerce": ["ecommerce", "e-commerce", "online store", "marketplace", "cart", "checkout", "catalog", "shop"],
    "logistics": ["logistics", "fleet", "shipping", "delivery", "warehouse", "courier", "dispatch"],
    "realestate": ["real estate", "property", "apartment", "rental", "listing", "broker", "lease"],
    "media": ["media", "publishing", "streaming", "news", "video", "content"],
    "manufacturing": ["manufacturing", "factory", "production", "plant", "machinery", "assembl"],
    "saas": ["saas", "multi-tenant", "subscription", "tenant"],
}

_DOMAIN_KEYWORD_PATTERNS: dict[str, tuple[re.Pattern, ...]] = {
    bucket: tuple(
        re.compile(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", re.I)
        for kw in keywords
    )
    for bucket, keywords in DOMAIN_KEYWORDS.items()
}


def detect_domain(text: str, selected: str | None = None, *, allow_override_custom: bool = True) -> str | None:
    """Best-effort domain bucket using word-boundary keyword scoring.

    Honors an explicit named domain bucket immediately. When ``selected`` is
    empty, ``custom``, or unrecognized, checks ``DOMAIN_KEYWORDS`` so confident
    domain signals (e.g., restaurant/dining -> hospitality) are not masked by a
    generic ``custom`` default.
    """
    sel = str(selected or "").strip().lower()
    if sel in DOMAIN_BUCKETS:
        return sel
    raw_text = str(text or "")
    if raw_text.strip() and (allow_override_custom or sel not in ("custom", "other")):
        best_bucket: str | None = None
        best_score = 0
        for bucket, patterns in _DOMAIN_KEYWORD_PATTERNS.items():
            hits = sum(1 for pat in patterns if pat.search(raw_text))
            if hits > best_score:
                best_score = hits
                best_bucket = bucket
        if best_bucket and best_score >= 1:
            return best_bucket
    return "custom" if sel == "custom" else None


_CLIENT_EXPLICIT_PATTERNS: tuple[re.Pattern, ...] = (
    re.compile(
        r"(?:the\s+name\s+of\s+(?:the\s+)?(?:restaurant|company|client|business|hotel|store|brand|practice)\s+is|"
        r"client\s*(?:name)?\s*(?:is|:)|prepared\s+for|restaurant\s+name\s*(?:is|:)|company\s+name\s*(?:is|:))\s+"
        r"([A-Za-z0-9][A-Za-z0-9.&'’\-\s]{1,48}?)(?=\s*(?:,|;|\band\b|\bwith\b|\bfor\b|\bthe\b|\bbudget\b|\bduration\b|$))",
        re.I,
    ),
    re.compile(
        r"\bfor\s+([A-Z][A-Za-z0-9.&'’\-]+(?:\s+[A-Z][A-Za-z0-9.&'’\-]+){0,3}\s+(?:Restaurant|Hospital|Medicals?|Clinic|Motors|Foods|Hotels?|Holdings?|Technologies|Solutions))\b"
    ),
)
_GENERIC_PROJECT_SUFFIX_RE = re.compile(
    r"\s+\b(?:website|web\s*app(?:lication)?|mobile\s*app(?:lication)?|app(?:lication)?|portal|platform|system|software|proposal|project|solution)\b\.?$",
    re.I,
)
_GENERIC_CLIENT_NAMES = frozenset({
    "client", "customer", "software", "software project", "untitled", "untitled proposal",
    "custom", "custom project", "custom software", "website", "web app", "web application",
    "restaurant website", "food restaurant website", "project", "proposal", "web", "mobile",
    "application", "platform", "portal", "system",
    "medical", "healthcare", "hospitality", "restaurant", "ecommerce", "fintech",
    "education", "food", "retail", "enterprise", "saas", "ai",
})


def extract_client_name(
    *,
    explicit_client_name: str | None = None,
    project_name: str | None = None,
    raw_text: str | None = None,
    vendor_name: str | None = None,
) -> str:
    """Resolve a clean client/brand name from metadata or prompt without reusing vendor identity."""
    vendor_norm = " ".join(str(vendor_name or "").lower().split()).strip()

    def _valid(candidate: str) -> str:
        clean = " ".join(str(candidate or "").split()).strip(" ,.-:;")
        if not clean or len(clean) < 2:
            return ""
        lowered = clean.lower()
        if lowered in _GENERIC_CLIENT_NAMES:
            return ""
        if vendor_norm and (lowered == vendor_norm or lowered in vendor_norm or vendor_norm in lowered):
            return ""
        return clean

    for direct in (explicit_client_name,):
        val = _valid(direct or "")
        if val:
            return val

    text = str(raw_text or "")
    for pat in _CLIENT_EXPLICIT_PATTERNS:
        m = pat.search(text)
        if m:
            candidate = _valid(m.group(1))
            if candidate:
                return candidate

    proj = str(project_name or "").strip()
    if proj and proj.lower() not in _GENERIC_CLIENT_NAMES:
        trimmed = _GENERIC_PROJECT_SUFFIX_RE.sub("", proj).strip()
        val = _valid(trimmed)
        if val:
            return val
    return ""


def detect_project_type(text: str, selected: str | None = None) -> str | None:
    if selected:
        return selected
    lowered = (text or "").lower()
    if any(k in lowered for k in ("mobile", "android", "ios", "app store")):
        return "mobile_app"
    if any(k in lowered for k in ("saas", "multi-tenant", "subscription")):
        return "saas_platform"
    if any(k in lowered for k in ("ecommerce", "e-commerce", "marketplace", "cart", "checkout")):
        return "ecommerce"
    if any(k in lowered for k in ("web", "portal", "dashboard", "website", "browser")):
        return "web_app"
    return None


def _coerce_optional_int(value) -> int | None:
    if value in (None, "", False):
        return None
    try:
        n = int(round(float(str(value).replace(",", "").strip())))
        return n if n > 0 else None
    except (TypeError, ValueError):
        return None


def _apply_answers_to_requirements(requirements: dict, answers: dict | None) -> dict:
    """Fold structured clarification answers into requirements and parse numeric constraints."""
    if not answers:
        return requirements
    updated = dict(requirements)
    if answers.get("target_audience"):
        updated["target_audience"] = str(answers["target_audience"]).strip()
    if answers.get("technical_context"):
        updated["technical_context"] = str(answers["technical_context"]).strip()
    if answers.get("description"):
        updated["description"] = str(answers["description"]).strip()
    if answers.get("scope_tradeoff"):
        updated["scope_tradeoff"] = str(answers["scope_tradeoff"]).strip()
    if answers.get("core_features"):
        parsed_feats = parse_core_features_answer(answers["core_features"])
        if parsed_feats:
            updated["core_features"] = parsed_feats

    clarification_bits = []
    if answers.get("budget_range"):
        clarification_bits.append(f"budget {answers['budget_range']}")
    if answers.get("timeline_constraint"):
        clarification_bits.append(f"timeline {answers['timeline_constraint']}")
    if answers.get("budget_amount"):
        clarification_bits.append(f"budget {answers['budget_amount']}")
    if answers.get("target_duration_weeks"):
        clarification_bits.append(f"{answers['target_duration_weeks']} weeks")

    if clarification_bits:
        parsed = extract_constraints_from_text(
            " ".join(clarification_bits),
            core_features=updated.get("core_features") or [],
            domain=str(updated.get("domain") or "custom"),
        )
        if parsed.get("budget_amount") is not None:
            updated["budget_amount"] = parsed["budget_amount"]
            updated["budget_currency"] = parsed["budget_currency"] or updated.get("budget_currency") or "INR"
            updated["budget_range"] = parsed["budget_range"]
        elif answers.get("budget_range"):
            updated["budget_range"] = parsed.get("budget_range") or str(answers["budget_range"]).strip()

        if parsed.get("target_duration_weeks") is not None:
            updated["target_duration_weeks"] = parsed["target_duration_weeks"]
            updated["timeline_constraint"] = parsed["timeline_constraint"]
        elif answers.get("timeline_constraint"):
            updated["timeline_constraint"] = parsed.get("timeline_constraint") or str(answers["timeline_constraint"]).strip()

    updated["project_scale"] = derive_project_scale(
        budget_amount=updated.get("budget_amount"),
        budget_currency=updated.get("budget_currency"),
        budget_range=updated.get("budget_range"),
        target_duration_weeks=updated.get("target_duration_weeks"),
        core_features=updated.get("core_features") or [],
        domain=str(updated.get("domain") or "custom"),
    )
    return updated


def normalize_requirements_dict(requirements: dict) -> dict:
    """Shape-validate extracted requirements into the exact RequirementAgent
    output schema (the one the writer and engines consume), filling safe
    defaults so later consumers never see wrong types."""
    normalized = dict(requirements or {})
    normalized.pop("_fallback", None)

    normalized["core_features"] = parse_core_features_answer(normalized.get("core_features"))

    for key in (
        "project_name", "domain", "project_domain_description", "description",
        "target_audience", "technical_context", "additional_notes",
    ):
        if key not in normalized or normalized.get(key) is None:
            normalized[key] = ""

    if not normalized.get("project_type"):
        normalized["project_type"] = "web_app"
    # Keep timeline_constraint and budget_range empty when unstated so gap checks
    # do not misclassify ungrounded defaults as client-provided answers.
    raw_tl = normalized.get("timeline_constraint")
    normalized["timeline_constraint"] = "" if raw_tl in (None, "null", "None") else str(raw_tl)
    raw_br = normalized.get("budget_range")
    normalized["budget_range"] = "" if raw_br in (None, "null", "None") else str(raw_br)

    normalized["budget_amount"] = _coerce_optional_int(normalized.get("budget_amount"))
    normalized["target_duration_weeks"] = _coerce_optional_int(normalized.get("target_duration_weeks"))
    raw_cur = normalized.get("budget_currency")
    normalized["budget_currency"] = "" if raw_cur in (None, "null", "None") else str(raw_cur).upper()

    if not normalized.get("project_scale"):
        normalized["project_scale"] = derive_project_scale(
            budget_amount=normalized["budget_amount"],
            budget_currency=normalized["budget_currency"] or None,
            budget_range=normalized["budget_range"],
            target_duration_weeks=normalized["target_duration_weeks"],
            core_features=normalized["core_features"],
            domain=str(normalized.get("domain") or "custom"),
        )

    if not normalized.get("project_name"):
        normalized["project_name"] = "Software Project"
    if not normalized.get("project_domain_description"):
        normalized["project_domain_description"] = normalized.get("description", "")
    return normalized


def _text_mentions(text: str, needles: list[str]) -> bool:
    lowered = (text or "").lower()
    return any(n in lowered for n in needles)


def classify_manual_requirements(
    client_input: str,
    requirements: dict,
    selected_domain: str | None,
    selected_project_type: str | None,
) -> list[RequirementTrace]:
    """Per-field confidence classification for the manual path. Values lifted
    verbatim from the user's text are explicit; keyword/LLM-derivations are
    inferred; nothing present is missing."""
    traces: list[RequirementTrace] = []
    text = client_input or ""

    def add(field: str, value, confidence: str, note: str = "") -> None:
        traces.append(RequirementTrace(
            field=field, value=value, source="user_input",
            confidence=confidence, note=note,
        ))

    description = str(requirements.get("description") or "").strip()
    if not description:
        add("description", "", "missing", "not stated - engines will use generic defaults")
    elif len(description.split()) >= 10:
        add("description", description, "explicit", "paraphrased 2-3 sentence summary")
    else:
        add("description", description, "inferred", "short summary - may need expansion")

    features = requirements.get("core_features") or []
    add("core_features", features,
        "explicit" if features else "missing",
        f"{len(features)} feature(s) extracted" if features else "no features stated - ask for at least 3")

    domain = requirements.get("domain") or ""
    if selected_domain:
        add("domain", domain or selected_domain, "explicit", "selected by user")
    elif detect_domain(text, domain or None):
        add("domain", domain, "inferred", "auto-detected from input / extraction")
    elif domain == "custom":
        add("domain", "custom", "inferred", "defaulted to 'custom' - no named bucket matched")
    else:
        add("domain", "", "missing", "engines will default to 'custom'")

    project_type = requirements.get("project_type") or ""
    if selected_project_type:
        add("project_type", project_type or selected_project_type, "explicit", "selected by user")
    elif detect_project_type(text, project_type or None):
        add("project_type", project_type, "inferred", "auto-detected from input / extraction")
    else:
        add("project_type", "", "missing", "engines will default to 'web_app'")

    add("target_audience", str(requirements.get("target_audience") or ""),
        "explicit" if requirements.get("target_audience") else "missing",
        "" if requirements.get("target_audience") else "who will use the product was not stated")

    timeline = str(requirements.get("timeline_constraint") or "")
    target_weeks = requirements.get("target_duration_weeks")
    if target_weeks or _text_mentions(
        text, ["urgent", "asap", "immediately", "soon", "week", "weeks", "month", "months", "day", "days", "deadline", "quarter", "timeline"]
    ):
        label = f"{target_weeks} weeks ({timeline or 'stated'})" if target_weeks else (timeline or "urgent")
        add("timeline_constraint", label, "explicit", "delivery timeline stated in input")
    elif timeline:
        add("timeline_constraint", timeline, "inferred", f"value '{timeline}' assumed from context")
    else:
        add("timeline_constraint", "", "missing", "no timeline stated - ask client or use lean default")

    budget = str(requirements.get("budget_range") or "")
    budget_amt = requirements.get("budget_amount")
    if budget_amt or _text_mentions(
        text, ["budget", "$", "usd", "eur", "inr", "rs.", "rs ", "₹", "lakh", "lak ", "laks", "lac", "crore", "cost", "priced"]
    ):
        cur = requirements.get("budget_currency") or "INR"
        label = f"{cur} {budget_amt:,} ({budget or 'stated'})" if budget_amt else (budget or "mid")
        add("budget_range", label, "explicit", "budget constraint stated in input")
    elif budget:
        add("budget_range", budget, "inferred", f"value '{budget}' assumed from context")
    else:
        add("budget_range", "", "missing", "no budget stated - ask client or use lean default")

    tech = str(requirements.get("technical_context") or "")
    add("technical_context", tech,
        "explicit" if tech else "missing",
        "" if tech else "no existing systems stated - assume greenfield unless confirmed")

    return traces


def find_manual_conflicts(requirements: dict) -> list[RequirementConflict]:
    conflicts: list[RequirementConflict] = []
    timeline = str(requirements.get("timeline_constraint") or "")
    budget = str(requirements.get("budget_range") or "")
    target_weeks = requirements.get("target_duration_weeks")
    features = requirements.get("core_features") or []

    # A 6-10 week delivery for a lean low-budget MVP (<= 5 features) is normal;
    # only warn when duration is extremely compressed (< 4 weeks) or scope is large.
    is_extreme_rush = (target_weeks is not None and int(target_weeks) < 4) or (
        timeline == "urgent" and target_weeks is None
    )
    if timeline == "urgent" and (is_extreme_rush or len(features) > 5):
        if budget == "low":
            conflicts.append(RequirementConflict(
                conflict_type="timeline_budget_mismatch",
                source_a="budget_range", source_b="timeline_constraint",
                description="The project has an aggressive timeline with constrained budget/scope - "
                            "prioritize MVP features before quoting.",
                severity="high" if is_extreme_rush else "medium",
            ))
        elif budget in ("mid", ""):
            conflicts.append(RequirementConflict(
                conflict_type="timeline_budget_tension",
                source_a="budget_range", source_b="timeline_constraint",
                description="An urgent timeline with a tight budget may limit scope. Confirm priorities "
                            "before committing to a fixed-price quote.",
                severity="medium",
            ))

    if budget == "low" and len(features) > 6:
        conflicts.append(RequirementConflict(
            conflict_type="scope_budget_mismatch",
            source_a="core_features", source_b="budget_range",
            description=(
                f"{len(features)} capabilities requested within a constrained budget "
                f"({requirements.get('budget_currency') or 'INR'} {requirements.get('budget_amount'):,} if specified else 'low'): "
                "either group related storefront/admin features into cohesive core modules or phase optional extras into Phase 2."
                if requirements.get("budget_amount")
                else "A low budget with a large feature set creates tension; group related features into cohesive core modules or phase optional extras into Phase 2."
            ),
            severity="medium",
        ))
    if target_weeks is not None and int(target_weeks) <= 10 and len(features) >= 6:
        conflicts.append(RequirementConflict(
            conflict_type="scope_timeline_mismatch",
            source_a="core_features", source_b="timeline_constraint",
            description=(
                f"Delivering {len(features)} distinct capabilities within {target_weeks} weeks requires "
                "consolidating secondary features into cohesive modules or deferring optional add-ons to Phase 2."
            ),
            severity="medium",
        ))
    return conflicts


MISSING_QUESTIONS: list[dict] = [
    {
        "id": "core_features", "field": "core_features", "priority": "high",
        "question": "What are the 3-5 core features the solution must include?",
        "reason": "The writer needs concrete features to scope modules and effort.",
    },
    {
        "id": "timeline_constraint", "field": "timeline_constraint", "priority": "high",
        "question": "What is the expected delivery timeline (or submission deadline)?",
        "reason": "Delivery dates drive the milestone plan and resourcing.",
    },
    {
        "id": "budget_range", "field": "budget_range", "priority": "high",
        "question": "What budget range is the client working with?",
        "reason": "Budget tier determines pricing, team size, and scope realism.",
    },
    {
        "id": "target_audience", "field": "target_audience", "priority": "medium",
        "question": "Who is the primary target audience / end user for the product?",
        "reason": "Audience shapes UX, features, and positioning.",
    },
    {
        "id": "technical_context", "field": "technical_context", "priority": "medium",
        "question": "Are there existing systems or technologies the solution must integrate with?",
        "reason": "Integrations change architecture and effort.",
    },
    {
        "id": "description", "field": "description", "priority": "high",
        "question": "Can you describe the project in 2-3 sentences (goals and how the product works)?",
        "reason": "A short description yields a generic proposal.",
    },
]


def build_missing_questions(
    requirements: dict,
    source: str = "user_input",
    rfp_context: bool = False,
) -> list[MissingInfoQuestion]:
    questions: list[MissingInfoQuestion] = []
    description = str(requirements.get("description") or "").strip()
    features = requirements.get("core_features") or []
    has_features = len(features) >= 2
    has_timeline = bool(requirements.get("target_duration_weeks") or requirements.get("timeline_constraint"))
    has_budget = bool(requirements.get("budget_amount") or requirements.get("budget_range"))
    has_desc = len(description.split()) >= 10
    budget_amt = requirements.get("budget_amount")
    budget_cur = str(requirements.get("budget_currency") or "INR").upper()
    is_tight_budget = requirements.get("budget_range") == "low" or (
        budget_amt is not None and ((budget_cur == "INR" and int(budget_amt) <= 400_000) or (budget_cur == "USD" and int(budget_amt) <= 8_000))
    )
    target_weeks = requirements.get("target_duration_weeks")
    is_tight_timeline = target_weeks is not None and int(target_weeks) <= 10
    has_scope_tradeoff = (
        not rfp_context
        and not requirements.get("scope_tradeoff")
        and (len(features) >= 6 or "all modules" in description.lower())
        and (is_tight_budget or is_tight_timeline)
    )

    # If the user already provided a well-specified prompt without scope/budget tension,
    # skip clarification Q&A so generation runs smoothly with zero friction.
    if not rfp_context and has_features and has_timeline and has_budget and has_desc:
        if has_scope_tradeoff:
            return [
                MissingInfoQuestion(
                    id="scope_tradeoff",
                    field="scope_tradeoff",
                    question=(
                        f"You requested {len(features) or 'broad'} capabilities under a lean budget/timeline. "
                        "Should we group complementary features into 4-5 cohesive core modules to fit within the quote, or defer optional modules to Phase 2?"
                    ),
                    reason="Clarifies whether to consolidate all capabilities into the core budget or phase optional add-ons.",
                    priority="medium",
                )
            ]
        return []

    present = {
        "core_features": has_features,
        "timeline_constraint": has_timeline,
        "budget_range": has_budget,
        "target_audience": bool(requirements.get("target_audience")),
        "technical_context": bool(requirements.get("technical_context")),
        "description": has_desc,
    }

    # RFP docs give us description + features already; ask only for what an RFP
    # normally omits (and skip budget/timeline if already extracted from the tender).
    for item in MISSING_QUESTIONS:
        if rfp_context and item["id"] in ("core_features", "description"):
            continue
        if rfp_context and item["id"] == "timeline_constraint" and has_timeline:
            continue
        if rfp_context and item["id"] == "budget_range" and has_budget:
            continue
        if not present.get(item["id"], False):
            questions.append(MissingInfoQuestion(
                id=item["id"],
                field=item["field"],
                question=item["question"],
                reason=item["reason"],
                priority=item["priority"],
            ))
    questions.sort(key=lambda q: ("high", "medium", "low").index(q.priority))
    return questions


def build_recommendations(
    traceability: list[RequirementTrace],
    conflicts: list[RequirementConflict],
    missing_information: list[MissingInfoQuestion],
    compliance_matrix: dict | None = None,
) -> list[str]:
    recs: list[str] = []
    missing = [t for t in traceability if t.confidence == "missing"]
    if missing:
        recs.append(
            f"{len(missing)} field(s) were not stated and will be assumed unless "
            f"you answer the questions below."
        )
    for c in conflicts:
        recs.append(f"[{c.severity.upper()}] {c.description}")
    if compliance_matrix:
        summary = compliance_matrix.get("summary") or {}
        total = summary.get("total", 0)
        covered = summary.get("covered", 0)
        if total:
            recs.append(f"RFP coverage: {covered}/{total} requirements covered "
                        f"({round(100 * summary.get('coverage_pct', 0))}%).")
    if not conflicts and not missing:
        recs.append("No obvious gaps detected - the proposal can be generated directly.")
    return recs


def confidence_summary(traceability: list[RequirementTrace]) -> ConfidenceSummary:
    counts = {"explicit": 0, "inferred": 0, "missing": 0, "conflicting": 0}
    for t in traceability:
        key = t.confidence if t.confidence in counts else "inferred"
        counts[key] += 1
    return ConfidenceSummary(**counts, total=len(traceability))


def build_intelligence_payload(
    *,
    source: str,
    extraction: dict | None = None,
    compliance_matrix: dict | None = None,
    requirements: dict | None = None,
    answers: dict | None = None,
    decisions: dict | None = None,
    project_id: str | None = None,
    rfp_id: str | None = None,
    filename: str = "",
    rfp_doc_id: str | None = None,
) -> tuple[OpportunityIntelligence, dict]:
    """Run the deterministic intelligence engine and flatten its output into
    the Phase 5 fields the ``NormalizedGenerationContext`` exposes. Returns
    ``(intelligence, context_kwargs)`` so callers keep their response and the
    normalized context on the same engine result."""
    intelligence = build_opportunity_intelligence(
        source=source,
        extraction=extraction,
        compliance_matrix=compliance_matrix,
        requirements=requirements,
        answers=answers,
        decisions=decisions,
        project_id=project_id,
        rfp_id=rfp_id,
        filename=filename,
        source_document_id=rfp_doc_id,
    )
    context_kwargs = {
        "requirements_detail": intelligence.requirements_detail,
        "gaps": intelligence.gaps,
        "risks": intelligence.risks,
        "evaluation_criteria": intelligence.evaluation_criteria,
        "constraints": intelligence.constraints,
        "deliverables": intelligence.deliverables,
        "timeline": intelligence.timeline,
        "win_strategy": intelligence.win_strategy,
        "knowledge_context": intelligence.knowledge_context.model_dump(),
        "intelligence_score": intelligence.score,
        "readiness": intelligence.readiness,
        "analysis_version": intelligence.analysis_version,
        "source_references": intelligence.source_references,
    }
    return intelligence, context_kwargs


def build_manual_canonical_text(client_input: str, requirements: dict, answers: dict) -> str:
    lines = [client_input.strip()]

    confirmed = []
    if answers.get("target_audience"):
        confirmed.append(f"Target audience: {answers['target_audience']}")
    if answers.get("budget_range"):
        confirmed.append(f"Budget range: {answers['budget_range']}")
    if answers.get("timeline_constraint"):
        confirmed.append(f"Timeline constraint: {answers['timeline_constraint']}")
    if answers.get("technical_context"):
        confirmed.append(f"Technical context: {answers['technical_context']}")
    if answers.get("core_features"):
        confirmed.append(f"Core features: {', '.join(answers['core_features'])}")
    if confirmed:
        lines.append("CLARIFICATIONS CONFIRMED BY CLIENT:")
        lines.extend(f"- {c}" for c in confirmed)

    recap = []
    name = str(requirements.get("project_name") or "").strip()
    domain = str(requirements.get("domain") or "").strip()
    ptype = str(requirements.get("project_type") or "").strip()
    description = str(requirements.get("description") or "").strip()
    features = requirements.get("core_features") or []
    if name:
        recap.append(f"Project name: {name}")
    if domain:
        recap.append(f"Industry/domain: {domain}")
    if ptype:
        recap.append(f"Project type: {ptype}")
    if description:
        recap.append(f"Description: {description}")
    if features:
        recap.append(f"Core features: {', '.join(features[:10])}")
    if recap:
        lines.append("PROJECT BRIEF (AI-extracted, review above):")
        lines.extend(f"- {r}" for r in recap)

    return "\n\n".join(lines)


def analyze_manual(
    client_input: str,
    domain: str | None = None,
    project_type: str | None = None,
    project_id: str | None = None,
    client_id: str | None = None,
    answers: dict | None = None,
    decisions: dict | None = None,
) -> RequirementAnalysisResponse:
    """Translate free-form client input into a normalized generation context.

    ``decisions`` is the engine-format decision dict (dismissed/known gap ids,
    resolved/accepted/rejected conflict ids) re-applied via the intelligence
    engine so the manual path honours the same review decisions as the RFP path.
    """
    answers = answers or {}
    decisions = decisions or {}
    requirements = requirement_agent.extract(client_input, domain, project_type)
    requirements = normalize_requirements_dict(requirements)
    requirements = _apply_answers_to_requirements(requirements, answers)

    if domain:
        requirements["domain"] = domain
    else:
        detected = detect_domain(
            f"{client_input} {requirements.get('project_name', '')} {requirements.get('description', '')}",
            requirements.get("domain"),
        )
        if detected:
            requirements["domain"] = detected
    if project_type:
        requirements["project_type"] = project_type
    if not requirements.get("client_name"):
        inferred_client = extract_client_name(
            project_name=requirements.get("project_name"),
            raw_text=client_input,
        )
        if inferred_client:
            requirements["client_name"] = inferred_client

    traceability = classify_manual_requirements(client_input, requirements, domain, project_type)
    conflicts = find_manual_conflicts(requirements)
    missing_information = build_missing_questions(requirements)
    summary = confidence_summary(traceability)
    canonical = build_manual_canonical_text(client_input, requirements, answers)
    recs = build_recommendations(traceability, conflicts, missing_information)

    intelligence, context_kwargs = build_intelligence_payload(
        source="manual",
        requirements=requirements,
        answers=answers,
        decisions=decisions,
        project_id=project_id,
    )

    context = NormalizedGenerationContext(
        source="manual",
        client_input=canonical,
        requirements=requirements,
        domain=requirements.get("domain") or None,
        project_type=requirements.get("project_type") or None,
        project_id=project_id,
        client_id=client_id,
        traceability=traceability,
        conflicts=conflicts,
        missing_information=missing_information,
        metadata={"extraction_engine": "requirement_agent"},
        **context_kwargs,
    )
    return RequirementAnalysisResponse(
        source="manual",
        requirements=requirements,
        domain=requirements.get("domain") or None,
        project_type=requirements.get("project_type") or None,
        traceability=traceability,
        conflicts=conflicts,
        missing_information=missing_information,
        confidence_summary=summary,
        recommendations=recs,
        normalized_context=context,
        intelligence=intelligence,
    )


def rfp_to_requirements(extraction: dict) -> dict:
    """Convert an RFP extraction into the RequirementAgent output shape."""
    reqs = extraction.get("key_requirements") or []
    clauses = extraction.get("compliance_clauses") or []
    deadlines = extraction.get("deadlines") or []
    notes = extraction.get("submission_notes") or []

    combined = "\n".join([
        str(extraction.get("title") or ""),
        " ".join(str(r.get("description", "")) for r in reqs),
        " ".join(str(c.get("clause", "")) for c in clauses),
    ])

    timeline = str(extraction.get("timeline_constraint") or "")
    target_weeks = extraction.get("target_duration_weeks")
    if not timeline:
        if target_weeks:
            timeline = "urgent" if int(target_weeks) <= 10 else ("normal" if int(target_weeks) <= 26 else "flexible")
        elif any(any(k in str(d.get("date", "")).lower() for k in ("2024", "2025", "2026", "2027")) for d in deadlines):
            timeline = "urgent" if deadlines else ""

    requirements = {
        "project_name": str(extraction.get("title") or "RFP Project"),
        "domain": detect_domain(combined) or "custom",
        "project_domain_description": (
            str(extraction.get("title") or "")
            + (" issued by " + str(extraction.get("client_name")) if extraction.get("client_name") else "")
        ),
        "project_type": detect_project_type(combined) or "custom",
        "description": (
            ("; ".join(str(r.get("description", "")) for r in reqs[:3]))
            or "Project defined by RFP key requirements."
        ),
        "core_features": [str(r.get("description", "")) for r in reqs[:10]],
        "target_audience": "",
        "timeline_constraint": timeline,
        "target_duration_weeks": target_weeks,
        "budget_range": str(extraction.get("budget_range") or ""),
        "budget_amount": extraction.get("budget_amount"),
        "budget_currency": extraction.get("budget_currency") or "",
        "project_scale": extraction.get("project_scale") or "",
        "technical_context": "",
        "additional_notes": (
            "; ".join(str(n) for n in notes[:3])
            + ("; compliance clauses: " + "; ".join(str(c.get("clause", "")) for c in clauses[:3]) if clauses else "")
        ),
    }
    return requirements


def classify_rfp_requirements(extraction: dict) -> list[RequirementTrace]:
    traces: list[RequirementTrace] = []
    reqs = extraction.get("key_requirements") or []
    clauses = extraction.get("compliance_clauses") or []
    deadlines = extraction.get("deadlines") or []

    for i, r in enumerate(reqs):
        traces.append(RequirementTrace(
            field=f"key_requirement:{r.get('id') or i + 1}",
            value=r.get("description", ""),
            source="rfp",
            confidence="explicit",
            note=f"category={r.get('category', '')}; mandatory={r.get('mandatory', True)}",
        ))
    for c in clauses:
        traces.append(RequirementTrace(
            field=f"compliance_clause:{c.get('id') or 'CLAUSE'}",
            value=c.get("clause", ""),
            source="rfp",
            confidence="explicit",
            note=f"source_section={c.get('source_section', '')}",
        ))
    for d in deadlines:
        traces.append(RequirementTrace(
            field=f"deadline:{d.get('name', '')}",
            value=d.get("date", ""),
            source="rfp",
            confidence="explicit",
            note=f"mandatory={d.get('mandatory', False)}",
        ))
    budget_amt = extraction.get("budget_amount")
    if budget_amt:
        cur = extraction.get("budget_currency") or "INR"
        traces.append(RequirementTrace(
            field="budget_range", value=f"{cur} {int(budget_amt):,}", source="rfp", confidence="explicit",
            note="extracted from RFP document",
        ))
    else:
        traces.append(RequirementTrace(
            field="budget_range", value="", source="rfp", confidence="missing",
            note="RFPs rarely state a budget - confirm directly",
        ))
    traces.append(RequirementTrace(
        field="target_audience", value="", source="rfp", confidence="missing",
        note="End users are rarely named in the RFP - confirm directly",
    ))
    traces.append(RequirementTrace(
        field="technical_context", value="", source="rfp", confidence="missing",
        note="Existing systems/integrations to verify",
    ))
    return traces


def find_rfp_conflicts(extraction: dict, compliance_matrix: dict) -> list[RequirementConflict]:
    conflicts: list[RequirementConflict] = []
    rows = (compliance_matrix.get("rows") or []) if isinstance(compliance_matrix, dict) else []
    for row in rows:
        coverage = row.get("coverage")
        if coverage == "not_covered" and row.get("mandatory"):
            conflicts.append(RequirementConflict(
                conflict_type="mandatory_uncovered",
                source_a="compliance_matrix", source_b="key_requirements",
                description=(
                    f"Mandatory requirement '{row.get('description', '')[:80]}' is not covered by the "
                    "delivery catalog - the proposal will use reasonable assumptions."
                ),
                severity="medium",
            ))
        elif coverage == "partial":
            conflicts.append(RequirementConflict(
                conflict_type="partial_coverage",
                source_a="compliance_matrix", source_b="key_requirements",
                description=(
                    f"Requirement '{row.get('description', '')[:80]}' is only partially covered - "
                    "confirm scope in the proposal."
                ),
                severity="medium",
            ))

    today = date.today().isoformat()
    for d in extraction.get("deadlines") or []:
        date_raw = str(d.get("date") or "")
        if date_raw and date_raw.strip():
            normalized_date = date_raw.strip()
            # Only flag when we can compare ISO-ish dates.
            if len(normalized_date) == 10 and normalized_date.replace("-", "").isdigit():
                if normalized_date < today:
                    conflicts.append(RequirementConflict(
                        conflict_type="deadline_passed",
                        source_a="deadlines", source_b="calendar",
                        description=f"Deadline '{d.get('name', '')}' dated {normalized_date} has already passed.",
                        severity="high",
                    ))
    return conflicts


def build_rfp_canonical_text(extraction: dict, answers: dict | None = None) -> str:
    answers = answers or {}
    confirmed = []
    if answers.get("budget_range"):
        confirmed.append(f"Budget range: {answers['budget_range']}")
    if answers.get("target_audience"):
        confirmed.append(f"Target audience: {answers['target_audience']}")
    if answers.get("technical_context"):
        confirmed.append(f"Technical context: {answers['technical_context']}")
    if answers.get("timeline_constraint"):
        confirmed.append(f"Timeline constraint: {answers['timeline_constraint']}")

    brief = compile_rfp_brief(extraction)
    if confirmed:
        return brief + "\n\n" + "CLARIFICATIONS CONFIRMED BY CLIENT:\n" + "\n".join(f"- {c}" for c in confirmed)
    return brief


def analyze_rfp(
    rfp_doc: dict,
    project_id: str,
    client_id: str | None = None,
    answers: dict | None = None,
    decisions: dict | None = None,
) -> RfpAnalysisResponse:
    """Build the unified context + intelligence from a stored RFP extraction.

    ``decisions`` is the engine-format decision dict (dismissed/known gap ids,
    resolved/accepted/rejected conflict ids). Persisted review decisions are
    re-applied deterministically here - the RFP extraction is never mutated.
    """
    answers = answers or {}
    decisions = decisions or {}
    extraction = rfp_doc.get("extraction") or {}
    compliance_matrix = rfp_doc.get("compliance_matrix") or {}

    requirements = normalize_requirements_dict(rfp_to_requirements(extraction))
    requirements = _apply_answers_to_requirements(requirements, answers)
    traceability = classify_rfp_requirements(extraction)
    conflicts = find_rfp_conflicts(extraction, compliance_matrix)
    missing_information = build_missing_questions(requirements, source="rfp", rfp_context=True)
    if not (extraction.get("deadlines") or []) and not requirements.get("target_duration_weeks"):
        missing_information.append(MissingInfoQuestion(
            id="timeline_deadline",
            field="timeline_constraint",
            question="What is the expected delivery or submission deadline?",
            reason="No deadlines were found in the RFP document.",
            priority="high",
        ))
    summary = confidence_summary(traceability)
    canonical = build_rfp_canonical_text(extraction, answers)
    recs = build_recommendations(traceability, conflicts, missing_information, compliance_matrix)

    rfp_id = rfp_doc.get("_id")
    intelligence, context_kwargs = build_intelligence_payload(
        source="rfp",
        extraction=extraction,
        compliance_matrix=compliance_matrix,
        requirements=requirements,
        answers=answers,
        decisions=decisions,
        project_id=project_id,
        rfp_id=str(rfp_id) if rfp_id else None,
        filename=rfp_doc.get("filename", ""),
        rfp_doc_id=str(rfp_id) if rfp_id else None,
    )

    context = NormalizedGenerationContext(
        source="rfp",
        client_input=canonical,
        requirements=requirements,
        domain=requirements.get("domain") or None,
        project_type=requirements.get("project_type") or None,
        project_id=project_id,
        rfp_id=rfp_id,
        client_id=client_id,
        traceability=traceability,
        conflicts=conflicts,
        missing_information=missing_information,
        metadata={
            "extraction_engine": "rfp_extraction_agent",
            "filename": rfp_doc.get("filename", ""),
            "coverage_pct": (compliance_matrix.get("summary") or {}).get("coverage_pct", 0.0),
        },
        **context_kwargs,
    )
    return RfpAnalysisResponse(
        source="rfp",
        rfp_id=str(rfp_id or ""),
        project_id=project_id,
        filename=rfp_doc.get("filename", ""),
        requirements=requirements,
        extraction=extraction,
        compliance_matrix=compliance_matrix,
        traceability=traceability,
        conflicts=conflicts,
        missing_information=missing_information,
        confidence_summary=summary,
        recommendations=recs,
        normalized_context=context,
        intelligence=intelligence,
    )


def context_metadata(normalized_context: NormalizedGenerationContext | dict | None) -> dict | None:
    """Lightweight persist-me metadata (no raw requirements - those live on the
    document already) for the generated proposal's generation_metadata.
    Accepts the Pydantic model or the plain API dict interchangeably."""
    if normalized_context is None:
        return None
    if isinstance(normalized_context, NormalizedGenerationContext):
        source = normalized_context.source
        traceability = [t.model_dump() for t in normalized_context.traceability]
        conflicts = [c.model_dump() for c in normalized_context.conflicts]
        missing = [m.model_dump() for m in normalized_context.missing_information]
        rfp_id = normalized_context.rfp_id
        project_id = normalized_context.project_id
        metadata = normalized_context.metadata
    else:
        source = normalized_context.get("source")
        traceability = normalized_context.get("traceability") or []
        conflicts = normalized_context.get("conflicts") or []
        missing = normalized_context.get("missing_information") or []
        rfp_id = normalized_context.get("rfp_id")
        project_id = normalized_context.get("project_id")
        metadata = normalized_context.get("metadata") or {}
    return {
        "source": source,
        "traceability": traceability,
        "conflicts": conflicts,
        "missing_information": missing,
        "rfp_id": rfp_id,
        "project_id": project_id,
        "metadata": metadata,
    }


def _recompute_generation_readiness(normalized_context: dict | None) -> dict | None:
    """Deterministically re-run the generation gate from the context's own
    intelligence fields.

    ``assert_generation_allowed`` must not trust the ``readiness`` block that
    the frontend echoes back: a client could rewrite ``state`` to ``ready``
    while the underlying inputs are still blocked. The deterministic gate
    (``score_opportunity``) replays here on the same requirement/gap/risk/
    conflict fields the analysis endpoint produced, so a forged ready state
    over blocked inputs is still rejected.

    Returns None when the context carries no intelligence fields at all (e.g.
    legacy payloads), in which case the caller falls back to the echoed state.
    """
    if not isinstance(normalized_context, dict):
        return None
    requirements_detail = normalized_context.get("requirements_detail")
    risks = normalized_context.get("risks")
    gaps = normalized_context.get("gaps")
    conflicts = normalized_context.get("conflicts")
    if not any(v is not None for v in (requirements_detail, risks, gaps, conflicts)):
        return None

    from app.intelligence.scores import score_opportunity
    from app.schemas.intelligence import (
        InformationGap,
        RequirementConflict,
        RequirementIntelligence,
        RiskIntelligence,
    )

    def _coerce(model, items: list) -> list:
        if not items:
            return []
        if isinstance(items[0], model):
            return items
        out = []
        for item in items:
            try:
                out.append(model.model_validate(item) if isinstance(item, dict) else item)
            except Exception:
                continue
        return out

    compliance_pct = (normalized_context.get("metadata") or {}).get("coverage_pct")
    compliance_summary = (
        {"coverage_pct": float(compliance_pct)} if compliance_pct is not None else None
    )

    _, readiness = score_opportunity(
        requirements_detail=_coerce(RequirementIntelligence, requirements_detail or []),
        compliance_summary=compliance_summary,
        gaps=_coerce(InformationGap, gaps or []),
        conflicts=_coerce(RequirementConflict, conflicts or []),
        risks=_coerce(RiskIntelligence, risks or []),
    )
    return readiness.model_dump()


def assert_generation_allowed(normalized_context: dict | None) -> list[str]:
    """Blocking reasons from a reviewed generation context.

    The generation endpoints gate on the reviewed ``normalized_context`` the
    frontend sends back (Step 15), checked twice:

    1. server-side recompute: the deterministic readiness gate replays on the
       context's own intelligence fields, so rewriting ``readiness.state`` to
       ``ready`` over a truly blocked context still gets rejected;
    2. explicit block: the analyzed ``readiness.state == blocked`` echoed by a
       legitimate client is honored (also covers legacy payloads that only
       carry the readiness block).

    ``ready_with_warnings`` proceeds - warnings are exposed in the readiness
    payload. A missing or non-blocked context is always allowed so legacy
    callers keep working."""
    if not isinstance(normalized_context, dict):
        return []

    blocking: list[str] = []

    recomputed = _recompute_generation_readiness(normalized_context)
    if recomputed and recomputed.get("state") == "blocked":
        blocking = recomputed.get("blocking") or [
            "Generation is blocked by unresolved intelligence requirements."
        ]

    readiness = normalized_context.get("readiness")
    if not blocking and isinstance(readiness, dict) and readiness.get("state") == "blocked":
        blocking = readiness.get("blocking") or [
            "Generation is blocked by unresolved intelligence requirements."
        ]

    return [str(b) for b in blocking]