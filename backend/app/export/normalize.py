import base64
import logging
import re
from pathlib import Path
from typing import Any

from app.config.constants import resolve_currency
from app.config.settings import settings

logger = logging.getLogger("proposalcraft.export.normalize")

_OBJECTID_PATTERN = re.compile(r"^[0-9a-fA-F]{24}$")

_UNICODE_REPLACEMENTS = str.maketrans({
    "\u2010": "-",
    "\u2011": "-",  # non-breaking hyphen (causes black boxes in Helvetica)
    "\u2012": "-",
    "\u2212": "-",
    "\u00a0": " ",
    "\u202f": " ",
    "\u2009": " ",
    "\u200b": "",
    "\u200c": "",
    "\u200d": "",
    "\ufeff": "",
    "\u00ad": "",
    "\ufffd": "",
    "\u25a0": "",
})

_ASCII_EXTRA_REPLACEMENTS = str.maketrans({
    "\u2013": "-",
    "\u2014": " - ",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2022": "*",
    "\u2026": "...",
    "\u2192": "->",
    "\u2190": "<-",
    "\u2264": "<=",
    "\u2265": ">=",
    "\u00d7": "x",
    "\u20b9": "INR ",
})


_INTERNAL_KEY_REPLACEMENTS = {
    "tech_stack_data": "the recommended technology stack",
    "module_data": "the planned module scope",
    "pricing_data": "the investment breakdown",
    "timeline_data": "the project timeline",
    "roi_data": "the ROI projections",
    "sla_data": "the service-level commitments",
    "support_data": "the support plan",
    "team_data": "the delivery team",
    "risk_data": "the risk mitigation register",
    "industry_data": "industry benchmarks",
    "proposal_summary": "the project summary",
    "business_context_json": "the business analysis",
    "requirements_json": "the project requirements",
    "company_profile_json": "the company profile",
    "canonical_facts": "verified project figures",
    "total_effort_hours": "total engineering effort",
    "monthly_cost": "monthly operating cost",
    "monthly_cost_formatted": "monthly operating cost",
    "one_time_cost": "one-time investment",
    "one_time_cost_formatted": "one-time investment",
    "five_year_tco": "five-year total cost of ownership",
    "five_year_tco_formatted": "five-year total cost of ownership",
    "annual_cost": "annual operating cost",
    "annual_cost_formatted": "annual operating cost",
    "platform_setup_cost": "platform setup cost",
    "engineering_effort_cost": "engineering effort cost",
    "total_duration_weeks": "project delivery timeline",
    "total_duration_months": "delivery duration",
    "target_duration_weeks": "target delivery timeline",
    "timeline_weeks": "project timeline",
    "timeline_months": "delivery duration",
    "timeline_summary": "delivery schedule",
    "timeline_constraint": "delivery schedule",
    "budget_amount": "target budget",
    "budget_range": "budget tier",
    "budget_fit_status": "budget alignment",
    "project_scale": "project scope",
    "support_hours_included": "included support hours",
    "support_window": "support hours",
    "uptime_guarantee": "uptime target",
    "commitment_label": "commitment level",
    "optional_phase2_modules": "optional Phase 2 modules",
}

_INTERNAL_KEY_RE = re.compile(
    r"\b(?:the\s+)?(" + "|".join(re.escape(k) for k in sorted(_INTERNAL_KEY_REPLACEMENTS, key=len, reverse=True)) + r")\b",
    flags=re.IGNORECASE,
)
_GENERIC_SNAKE_SUFFIX_RE = re.compile(
    r"\b([a-z][a-z0-9]*(?:_[a-z0-9]+)*_(?:hours|cost|weeks|months|tco|rate|count|status|json|data|tier|ratio|score))\b",
    flags=re.IGNORECASE,
)


def scrub_internal_jargon(text: str) -> str:
    """Replace accidentally echoed internal schema keys or snake_case field names with natural prose."""
    if not text or "_" not in text:
        return text
    cleaned = _INTERNAL_KEY_RE.sub(
        lambda m: _INTERNAL_KEY_REPLACEMENTS.get(m.group(1).lower(), m.group(0)),
        text,
    )
    cleaned = _GENERIC_SNAKE_SUFFIX_RE.sub(
        lambda m: m.group(1).replace("_", " ").lower(),
        cleaned,
    )
    return cleaned


def _clean_unicode_only(text: str) -> str:
    cleaned = text.translate(_UNICODE_REPLACEMENTS)
    return "".join(ch for ch in cleaned if ord(ch) >= 32 or ch in "\n\r\t")


def sanitize_export_text(text: str, ascii_safe: bool = False) -> str:
    """Normalize problematic LLM/PDF Unicode glyphs and scrub leaked schema keys."""
    if not text:
        return text
    cleaned = _clean_unicode_only(scrub_internal_jargon(text))
    if ascii_safe:
        cleaned = cleaned.translate(_ASCII_EXTRA_REPLACEMENTS)
        cleaned = cleaned.encode("latin-1", errors="ignore").decode("latin-1")
    return cleaned


def _sanitize_export_data(value: Any) -> Any:
    """Recursively normalize text leaves and dynamic dict keys across exports."""
    if isinstance(value, str):
        if value.startswith("data:"):
            return value
        return sanitize_export_text(value)
    if isinstance(value, list):
        return [_sanitize_export_data(item) for item in value]
    if isinstance(value, dict):
        return {
            (_clean_unicode_only(k) if isinstance(k, str) else k): _sanitize_export_data(v)
            for k, v in value.items()
        }
    return value


_MAX_LOGO_BYTES = 2 * 1024 * 1024  # 2 MB
_ALLOWED_LOGO_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif"})
_ALLOWED_DATA_URI_RE = re.compile(r"^data:image/(?:png|jpeg|jpg|webp|gif|svg\+xml);base64,", re.I)


def _allowed_logo_roots() -> tuple[Path, ...]:
    base = Path(__file__).resolve().parent.parent.parent
    roots = [
        (base / "uploads").resolve(),
        (base / "app" / "assets").resolve(),
    ]
    try:
        from app.config.settings import settings

        upload_dir = Path(settings.UPLOAD_DIR)
        resolved_upload = (upload_dir if upload_dir.is_absolute() else (base / upload_dir)).resolve()
        if resolved_upload not in roots:
            roots.append(resolved_upload)
    except Exception:
        pass
    return tuple(roots)


def _resolve_logo_path(path: str) -> Path | None:
    """Resolve a local logo path only if it stays strictly inside allowed asset/upload roots."""
    if not path or "\x00" in path:
        return None
    base = Path(__file__).resolve().parent.parent.parent
    raw = Path(path)
    candidate = (raw if raw.is_absolute() else (base / raw)).resolve()
    if candidate.suffix.lower() not in _ALLOWED_LOGO_EXTENSIONS:
        return None
    if not any(candidate.is_relative_to(root) for root in _allowed_logo_roots()):
        return None
    return candidate


def _is_safe_public_url(url: str) -> bool:
    """Reject non-HTTP(S) schemes and URLs resolving to private/loopback/metadata IPs."""
    import ipaddress
    import socket
    from urllib.parse import urlparse

    parsed = urlparse(url)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
        return False
    hostname = parsed.hostname.strip().lower()
    if hostname in ("localhost", "localhost.localdomain"):
        return False
    try:
        addr_infos = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror:
        return False
    if not addr_infos:
        return False
    for info in addr_infos:
        ip_str = info[4][0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            return False
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            return False
    return True


def _encode_logo(path_or_url: str) -> str:
    """Encode a validated logo file or public image URL as a base64 data URI for HTML/PDF."""
    if not path_or_url:
        return ""
    value = str(path_or_url).strip()
    if value.startswith("data:"):
        return value if _ALLOWED_DATA_URI_RE.match(value) else ""
    try:
        if value.startswith(("http://", "https://")):
            import urllib.request

            if not _is_safe_public_url(value):
                logger.warning("Blocked unsafe logo URL '%s'", value)
                return ""

            class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
                def redirect_request(self, *_args, **_kwargs):
                    return None

            opener = urllib.request.build_opener(_NoRedirectHandler)
            with opener.open(value, timeout=5) as resp:
                mime = (resp.headers.get_content_type() or "").lower()
                if not mime.startswith("image/"):
                    logger.warning("Rejected non-image logo MIME '%s' from '%s'", mime, value)
                    return ""
                data = resp.read(_MAX_LOGO_BYTES + 1)
                if len(data) > _MAX_LOGO_BYTES:
                    logger.warning("Rejected oversized logo from '%s'", value)
                    return ""
        else:
            p = _resolve_logo_path(value)
            if p is None or not p.is_file():
                logger.warning("Blocked disallowed or missing logo path '%s'", value)
                return ""
            if p.stat().st_size > _MAX_LOGO_BYTES:
                logger.warning("Rejected oversized local logo '%s'", value)
                return ""
            data = p.read_bytes()
            ext = p.suffix.lower()
            mime = {
                ".svg": "image/svg+xml",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".webp": "image/webp",
                ".gif": "image/gif",
            }.get(ext, "image/png")
        encoded = base64.b64encode(data).decode("ascii")
        return f"data:{mime};base64,{encoded}"
    except Exception as e:
        logger.warning("Could not encode logo '%s': %s", path_or_url, e)
        return ""


def _format_display_date(raw: Any) -> str:
    """Format ISO/DB date strings into clean YYYY-MM-DD without time-of-day clutter."""
    if not raw:
        return ""
    s = str(raw).strip()
    return s.split("T")[0].split(" ")[0]


def _parse_cost(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = re.sub(r"[^\d.]", "", value)
        try:
            return float(cleaned) if cleaned else 0.0
        except ValueError:
            return 0.0
    return 0.0


def normalize_proposal(proposal: dict) -> dict:
    """Normalize proposal data to the flat structure expected by renderers.
    Handles two input shapes:
      - Flat: { executive_summary: {...}, pricing: {...}, metadata: {...} }
      - Nested: { sections: { executive_summary: {...}, ... }, metadata: {...} }
    """
    pricing_block = proposal.get("pricing")
    explicit_pricing_currency = (
        pricing_block.get("currency") if isinstance(pricing_block, dict) else None
    )
    currency = resolve_currency(
        explicit_pricing_currency
        or proposal.get("currency")
        or (proposal.get("metadata") or {}).get("currency")
        or settings.DEFAULT_CURRENCY
    )

    # Build metadata from raw DB document fields if not already present
    req_client_name = (proposal.get("requirements") or {}).get("client_name") if isinstance(proposal.get("requirements"), dict) else ""
    vendor_name = str(proposal.get("company_name") or (proposal.get("metadata") or {}).get("company_name") or "").strip()
    from app.services.generation_context_service import extract_client_name

    resolved_client = extract_client_name(
        explicit_client_name=str(
            proposal.get("client_name")
            or (proposal.get("metadata") or {}).get("prepared_for")
            or req_client_name
            or ""
        ).strip(),
        project_name=str(proposal.get("title") or (proposal.get("metadata") or {}).get("proposal_title") or "").strip(),
        raw_text=str(proposal.get("client_input") or "").strip(),
        vendor_name=vendor_name,
    ) or "Client"
    gen_meta = proposal.get("generation_metadata") if isinstance(proposal.get("generation_metadata"), dict) else {}
    resolved_source = str(proposal.get("source") or gen_meta.get("source") or "").strip().lower()
    if "metadata" not in proposal or not proposal["metadata"]:
        proposal["metadata"] = {
            "proposal_title": proposal.get("title", "Proposal"),
            "subtitle": "",
            "client_name": resolved_client,
            "prepared_for": resolved_client,
            "company_name": proposal.get("company_name") or "",
            "company_logo": _encode_logo(proposal.get("company_logo", "")),
            "proposal_id": proposal.get("proposal_id", ""),
            "date": _format_display_date(proposal.get("created_at", "")),
            "version": str(proposal.get("version", "1.0")),
            "status": proposal.get("status", "Draft"),
            "currency": currency,
            **({"source": resolved_source} if resolved_source else {}),
        }
    else:
        proposal["metadata"].setdefault("company_logo", _encode_logo(proposal.get("company_logo", "")))
        proposal["metadata"].setdefault("currency", currency)
        if resolved_source and not proposal["metadata"].get("source"):
            proposal["metadata"]["source"] = resolved_source
        if not proposal["metadata"].get("company_name"):
            proposal["metadata"]["company_name"] = proposal.get("company_name") or ""
        cur_client = str(proposal["metadata"].get("client_name") or "").strip()
        cur_prepared = str(proposal["metadata"].get("prepared_for") or "").strip()
        if not cur_client or (cur_client.lower() == "client" and resolved_client != "Client"):
            proposal["metadata"]["client_name"] = resolved_client
        if not cur_prepared or (cur_prepared.lower() == "client" and resolved_client != "Client"):
            proposal["metadata"]["prepared_for"] = resolved_client
        if proposal["metadata"].get("date") and (" " in str(proposal["metadata"]["date"]) or "T" in str(proposal["metadata"]["date"])):
            proposal["metadata"]["date"] = _format_display_date(proposal["metadata"]["date"])

    if "sections" in proposal:
        sections = proposal.pop("sections", {})
        if isinstance(sections, dict):
            for key, value in sections.items():
                if key not in proposal:
                    proposal[key] = value

    # Clean redundant "Step N — " prefixes on numbered next_steps lists and strip
    # tender-only declarations from manual project briefs.
    conc = proposal.get("conclusion")
    if isinstance(conc, dict) and isinstance(conc.get("next_steps"), list):
        conc["next_steps"] = [
            re.sub(r"^(?:step\s*\d+\s*[:—\-–.]\s+|\d+[.)]\s+)", "", str(s), flags=re.I).strip()
            for s in conc["next_steps"]
        ]
    meta_source = str((proposal.get("metadata") or {}).get("source") or "").strip().lower()
    if meta_source == "manual" and isinstance(proposal.get("terms"), dict):
        proposal["terms"].pop("declaration", None)

    # Flatten diagram_data into top-level keys before normalizing sections
    diagram_data = proposal.pop("diagram_data", None)
    if isinstance(diagram_data, dict):
        workflow_svg = diagram_data.get("workflow_svg", "")
        timeline_svg = diagram_data.get("timeline_svg", "")
        architecture_svg = diagram_data.get("architecture_svg", "")
        if workflow_svg:
            proposal["workflow_diagram_svg"] = workflow_svg
        if timeline_svg:
            proposal["timeline_diagram_svg"] = timeline_svg
        if architecture_svg:
            proposal["architecture_diagram_svg"] = architecture_svg

    # Promote stored RFP traceability fields (compliance_matrix, compliance_clauses,
    # deadlines) from proposal["requirements"] when not already attached to sections.
    reqs_meta = proposal.get("requirements")
    if isinstance(reqs_meta, dict):
        matrix = reqs_meta.get("compliance_matrix")
        clauses = reqs_meta.get("compliance_clauses")
        if (isinstance(matrix, dict) and matrix.get("rows")) or (isinstance(clauses, list) and clauses):
            req_sec = proposal.get("requirement_analysis")
            if not isinstance(req_sec, dict):
                req_sec = {"functional_requirements": req_sec} if isinstance(req_sec, list) else {}
                proposal["requirement_analysis"] = req_sec
            if isinstance(matrix, dict) and matrix.get("rows"):
                req_sec.setdefault("compliance_matrix", matrix)
            if isinstance(clauses, list) and clauses:
                req_sec.setdefault("compliance_clauses", clauses)
        deadlines = reqs_meta.get("deadlines")
        if isinstance(deadlines, list) and deadlines and isinstance(proposal.get("timeline"), dict):
            proposal["timeline"].setdefault("rfp_deadlines", deadlines)

    # Promote ROI metrics and top risks from stored business_context when missing.
    bc = proposal.get("business_context")
    if isinstance(bc, dict):
        roi_metrics = (bc.get("roi_data") or {}).get("roi_metrics")
        if isinstance(roi_metrics, list) and roi_metrics and isinstance(proposal.get("pricing"), dict):
            proposal["pricing"].setdefault("roi_metrics", roi_metrics)
        risks = (bc.get("risk_data") or {}).get("risks")
        if isinstance(risks, list) and risks and isinstance(proposal.get("proposed_solution"), dict):
            impact_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
            top_risks = sorted(
                [r for r in risks if isinstance(r, dict)],
                key=lambda r: impact_rank.get(str(r.get("impact", "")).lower(), 9),
            )[:6]
            if top_risks:
                proposal["proposed_solution"].setdefault(
                    "risk_mitigation",
                    [
                        {
                            "risk": r.get("risk", ""),
                            "impact": str(r.get("impact", "")).title(),
                            "mitigation": r.get("mitigation", ""),
                            "contingency": r.get("contingency", ""),
                        }
                        for r in top_risks
                    ],
                )

    for key, value in list(proposal.items()):
        if key == "metadata":
            continue
        if isinstance(value, dict):
            _normalize_section_dict(proposal, key, value)
        elif isinstance(value, str):
            _normalize_section_string(proposal, key, value)
        elif isinstance(value, list):
            _normalize_section_list(proposal, key, value)

    return _sanitize_export_data(proposal)


def _normalize_section_dict(proposal: dict, key: str, data: dict) -> None:
    if key == "executive_summary":
        proposal[key] = {
            "business_overview": data.get("business_overview") or data.get("text", ""),
            "problem_statement": data.get("problem_statement") or data.get("challenge", ""),
            "proposed_solution": data.get("proposed_solution") or data.get("solution", ""),
            "expected_roi": data.get("expected_roi") or data.get("roi", ""),
            "business_value": data.get("business_value") or "",
            "key_benefits": data.get("key_benefits", data.get("benefits", [])),
        }
    elif key == "pricing" or key == "investment":
        total_cost_str = data.get("development_cost") or data.get("one_time_cost", "") or data.get("total_cost", "")
        monthly_cost_str = data.get("cloud_cost") or data.get("monthly_cost", "")
        proposal["pricing"] = {
            "currency": data.get("currency") or (proposal.get("metadata") or {}).get("currency") or settings.DEFAULT_CURRENCY,
            "development_cost": total_cost_str if isinstance(total_cost_str, str) else str(total_cost_str),
            "cloud_cost": monthly_cost_str if isinstance(monthly_cost_str, str) else str(monthly_cost_str),
            "support_cost": data.get("support_cost") or "",
            "amc": data.get("amc") or "",
            "payment_terms": data.get("payment_terms") or "",
            "one_time_cost": data.get("one_time_cost", 0) or _parse_cost(total_cost_str),
            "platform_setup_cost": data.get("platform_setup_cost", 0),
            "engineering_effort_cost": data.get("engineering_effort_cost", 0),
            "monthly_cost": data.get("monthly_cost", 0) or _parse_cost(monthly_cost_str),
            "annual_cost": data.get("annual_cost", 0),
            "five_year_tco": data.get("five_year_tco", 0),
            "total_effort_hours": data.get("total_effort_hours", 0),
            "effort_breakdown": data.get("effort_breakdown", {}),
            "payment_options": data.get("payment_options", []),
            **({"roi_metrics": data["roi_metrics"]} if data.get("roi_metrics") else {}),
        }
        if key != "pricing":
            proposal.pop(key, None)
    elif key == "timeline":
        proposal[key] = {
            "gantt_chart": data.get("gantt_chart", ""),
            "milestones": data.get("milestones", data.get("phases", [])),
            "phases": data.get("phases", []),
            **({"rfp_deadlines": data["rfp_deadlines"]} if data.get("rfp_deadlines") else {}),
        }
    elif key == "sla":
        proposal[key] = {
            "uptime_guarantee": data.get("uptime_guarantee", ""),
            **({"commitment_label": data["commitment_label"]} if data.get("commitment_label") else {}),
            **({"support_window": data["support_window"]} if data.get("support_window") else {}),
            "sla_tiers": data.get("sla_tiers", []),
            "service_credits": data.get("service_credits", {}),
            "maintenance_windows": data.get("maintenance_windows", {}),
            **({"preemptive_controls": data["preemptive_controls"]} if data.get("preemptive_controls") else {}),
            **({"amc_covered": data["amc_covered"]} if data.get("amc_covered") else {}),
            **({"amc_excluded": data["amc_excluded"]} if data.get("amc_excluded") else {}),
            **({"reporting": data["reporting"]} if data.get("reporting") else {}),
        }
    elif key == "project_overview":
        proposal["client_understanding"] = {
            "business_overview": data.get("background", ""),
            "business_goals": data.get("objectives", []),
        }
        proposal["requirement_analysis"] = {
            "scope": data.get("scope", ""),
            "out_of_scope": data.get("out_of_scope", []),
        }
        proposal.pop(key, None)
    elif key == "why_choose_us":
        parts = []
        if data.get("expertise"):
            parts.append(data["expertise"])
        if data.get("approach"):
            parts.append(data["approach"])
        if data.get("support"):
            parts.append(data["support"])
        proposal["about_company"] = {
            "why_choose_us": parts,
            "who_we_are": data.get("expertise", ""),
        }
        proposal.pop(key, None)
    elif key == "implementation_plan":
        proposal["project_plan"] = {
            "timeline": data.get("timeline", ""),
            "milestones": data.get("milestones", []),
            "team": data.get("team", ""),
        }
        proposal.pop(key, None)


def _normalize_section_list(proposal: dict, key: str, items: list) -> None:
    if key == "core_features":
        proposal["module_breakdown"] = [
            {
                "module_name": item.get("name", str(item)),
                "description": item.get("description", ""),
                "benefit": item.get("benefit", ""),
            }
            for item in items
        ]
        proposal.pop(key, None)
    elif key == "next_steps":
        conclusion = proposal.get("conclusion", {})
        if isinstance(conclusion, str):
            conclusion = {"summary": conclusion}
        if not isinstance(conclusion, dict):
            conclusion = {}
        conclusion["next_steps"] = [str(s) for s in items]
        proposal["conclusion"] = conclusion
        proposal.pop(key, None)


def _normalize_section_string(proposal: dict, key: str, value: str) -> None:
    if key == "executive_summary":
        proposal[key] = {
            "business_overview": value,
            "problem_statement": "",
            "proposed_solution": "",
            "expected_roi": "",
            "business_value": "",
            "key_benefits": [],
        }
    elif key == "pricing":
        proposal[key] = {
            "development_cost": value,
            "cloud_cost": "",
            "support_cost": "",
            "amc": "",
            "payment_terms": "",
        }
