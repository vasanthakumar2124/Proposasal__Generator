"""Shared section iteration and content shaping for all export renderers.

Single source of truth: SECTION_RULES (order) + normalize_proposal (shape).
Each renderer only decides HOW to lay out the blocks; never WHAT the content is.
"""

from app.config.constants import format_currency
from app.templates.section_rules import SECTION_RULES

SECTION_LABELS = {
    "about_company": "About Us",
    "executive_summary": "Executive Summary",
    "client_understanding": "Client Understanding",
    "requirement_analysis": "Requirement Analysis",
    "proposed_solution": "Proposed Solution",
    "module_breakdown": "Module Breakdown",
    "user_journey": "User Journey",
    "technology_stack": "Technology Stack",
    "ai_architecture": "AI Architecture",
    "system_architecture": "System Architecture",
    "database_design": "Database Design",
    "security": "Security",
    "methodology": "Methodology",
    "timeline": "Timeline",
    "deliverables": "Deliverables",
    "pricing": "Investment",
    "custom_development_charges": "Custom Development Charges",
    "sla": "Service Level Agreement",
    "support": "Support Plan",
    "terms": "Terms & Conditions",
    "case_studies": "Case Studies",
    "team": "Team",
    "conclusion": "Conclusion",
    "diagrams": "Appendix A: Solution Architecture & Workflow",
}

RENDERED_SECTION_KEYS = {
    "about_company", "executive_summary", "client_understanding", "requirement_analysis",
    "proposed_solution", "module_breakdown", "technology_stack", "methodology", "timeline",
    "deliverables", "pricing", "custom_development_charges", "sla", "support", "security",
    "terms", "case_studies", "team", "conclusion", "diagrams",
}

DIAGRAM_SECTION_KEYS = ("workflow_diagram_svg", "architecture_diagram_svg", "timeline_diagram_svg")


def section_order_from_rules() -> list[str]:
    """Derive render order from SECTION_RULES — the single source of truth."""
    return [
        key
        for key, _ in sorted(SECTION_RULES.items(), key=lambda kv: kv[1].get("order", 999))
        if key in RENDERED_SECTION_KEYS
    ]


def iter_renderable_sections(proposal: dict, include_diagrams: bool = False):
    """Yield (key, label, data) for every present section in canonical order."""
    for key in section_order_from_rules():
        data = proposal.get(key)
        if key == "diagrams":
            if not include_diagrams or not any(proposal.get(dk) for dk in DIAGRAM_SECTION_KEYS):
                continue
        elif not data:
            continue
        yield key, SECTION_LABELS.get(key, key.replace("_", " ").title()), data


def _money(value, currency: str = "INR") -> str:
    return format_currency(value, currency)


def build_section_blocks(key: str, data, currency: str = "INR", source: str = "") -> list[tuple]:
    """Build format-neutral content blocks for a section.

    Block types: ("h3", text), ("p", text), ("bullets", [..]), ("table", [headers], [[rows]]).
    """
    if key == "module_breakdown":
        return _blocks_module_breakdown(data)
    if key == "technology_stack":
        return _blocks_technology_stack(data, source=source)
    if key == "timeline":
        return _blocks_timeline(data)
    if key == "pricing":
        return _blocks_pricing(data, currency=currency)
    if key == "sla":
        return _blocks_sla(data)
    if key == "team":
        return _blocks_team(data)
    if key == "about_company":
        return _blocks_about_company(data)
    if key == "executive_summary":
        return _blocks_executive_summary(data)
    if key == "conclusion":
        return _blocks_conclusion(data)
    if key == "security":
        return _blocks_security(data)
    if key == "terms":
        return _blocks_terms(data, source=source)
    if key == "methodology":
        return _blocks_methodology(data)
    if key == "requirement_analysis":
        return _blocks_requirement_analysis(data)
    if key == "proposed_solution":
        return _blocks_proposed_solution(data)
    return _blocks_generic(data)


def _dict_items(data: dict, order: list[str], labels: dict[str, str]) -> list[tuple]:
    blocks = []
    for k in order:
        v = data.get(k)
        if not v:
            continue
        label = labels.get(k, k.replace("_", " ").title())
        if isinstance(v, list):
            blocks.append(("h3", label))
            blocks.append(("bullets", [str(x) for x in v]))
        else:
            blocks.append(("h3", label))
            blocks.append(("p", str(v)))
    return blocks


def _blocks_about_company(data: dict) -> list[tuple]:
    blocks = []
    for k, label in [
        ("who_we_are", "Who We Are"),
        ("experience", "Experience"),
        ("vision", "Vision"),
        ("mission", "Mission"),
    ]:
        if data.get(k):
            blocks.append(("h3", label))
            blocks.append(("p", str(data[k])))
    for k, label in [("why_choose_us", "Why Choose Us"), ("achievements", "Achievements")]:
        if data.get(k):
            blocks.append(("h3", label))
            blocks.append(("bullets", [str(x) for x in data[k]]))
    return blocks


def _blocks_executive_summary(data: dict) -> list[tuple]:
    blocks = []
    if data.get("kpi_highlights"):
        blocks.append(("h3", "Key Highlights"))
        blocks.append(("bullets", [str(k).replace("|", "—") for k in data["kpi_highlights"]]))
    for k, label in [
        ("business_overview", "Overview"),
        ("problem_statement", "Problem Statement"),
        ("proposed_solution", "Proposed Solution"),
        ("expected_roi", "Expected ROI"),
        ("business_value", "Business Value"),
    ]:
        if data.get(k):
            blocks.append(("p", f"{label}: {data[k]}"))
    if data.get("key_benefits"):
        blocks.append(("h3", "Key Benefits"))
        blocks.append(("bullets", [str(b) for b in data["key_benefits"]]))
    return blocks


def _blocks_conclusion(data: dict) -> list[tuple]:
    blocks = []
    if data.get("summary"):
        blocks.append(("p", str(data["summary"])))
    if data.get("next_steps"):
        blocks.append(("h3", "Next Steps"))
        blocks.append(("bullets", [str(s) for s in data["next_steps"]]))
    return blocks


def _blocks_security(data: dict) -> list[tuple]:
    labels = {
        "authentication": "Authentication",
        "authorization": "Authorization",
        "encryption": "Encryption",
        "audit_logs": "Audit Logs",
        "backup": "Backup & Recovery",
        "owasp": "OWASP Compliance",
    }
    blocks = []
    for k, label in labels.items():
        if data.get(k):
            blocks.append(("p", f"{label}: {data[k]}"))
    return blocks


def _blocks_terms(data: dict, source: str = "") -> list[tuple]:
    blocks = []
    for k, label in [
        ("assumptions", "Assumptions"),
        ("exclusions", "Cost Exclusions"),
        ("amc_inclusions", "AMC Inclusions"),
        ("amc_exclusions", "AMC Exclusions"),
    ]:
        if data.get(k):
            blocks.append(("h3", label))
            blocks.append(("bullets", [str(x) for x in data[k]]))
    trailing_fields = [("confidentiality", "Confidentiality"), ("warranty", "Warranty")]
    if source != "manual":
        trailing_fields.append(("declaration", "Bidder Declaration"))
    for k, label in trailing_fields:
        if data.get(k):
            blocks.append(("h3", label))
            blocks.append(("p", str(data[k])))
    return blocks


def _blocks_methodology(data: dict) -> list[tuple]:
    blocks = []
    if isinstance(data, dict):
        if data.get("approach"):
            blocks.append(("p", str(data["approach"])))
        if data.get("phases"):
            blocks.append(("bullets", [str(p) for p in data["phases"]]))
        if data.get("ceremonies"):
            blocks.append(("h3", "Ceremonies"))
            blocks.append(("bullets", [str(c) for c in data["ceremonies"]]))
    else:
        blocks.append(("bullets", [str(p) for p in data]))
    return blocks


def _module_row_desc(m: dict) -> str:
    desc = str(m.get("description") or "")
    steps = m.get("workflow_steps")
    if isinstance(steps, list) and steps:
        flow = " -> ".join(str(s).strip() for s in steps if str(s).strip())
        if flow:
            return f"{desc}\nWorkflow: {flow}" if desc else f"Workflow: {flow}"
    return desc


def _blocks_module_breakdown(data) -> list[tuple]:
    blocks = []
    if isinstance(data, dict) and ("standard_modules" in data or "custom_modules" in data):
        for sub, label in [("standard_modules", "Standard Modules"), ("custom_modules", "Custom Modules")]:
            items = data.get(sub) or []
            if items:
                blocks.append(("h3", label))
                rows = []
                for m in items:
                    if isinstance(m, dict):
                        rows.append([str(m.get("name") or m.get("module_name") or ""), _module_row_desc(m)])
                    else:
                        rows.append([str(m), ""])
                blocks.append(("table", ["Module", "Description"], rows))
    elif isinstance(data, list):
        rows = []
        for m in data:
            if isinstance(m, dict):
                rows.append([str(m.get("name") or m.get("module_name") or ""), _module_row_desc(m)])
            else:
                rows.append([str(m), ""])
        blocks.append(("table", ["Module", "Description"], rows))
    return blocks


def _blocks_technology_stack(data, source: str = "") -> list[tuple]:
    blocks = []
    if isinstance(data, dict):
        alignment = data.get("alignment") if isinstance(data.get("alignment"), dict) else {}
        rows = []
        for layer, techs in data.items():
            if layer in ("rationale", "alignment") or not techs:
                continue
            names = []
            for t in techs:
                if isinstance(t, dict):
                    names.append(t.get("name", str(t)))
                else:
                    names.append(str(t))
            row = [layer.replace("_", " ").title(), ", ".join(names)]
            if alignment:
                row.append(str(alignment.get(layer) or ""))
            rows.append(row)
        if rows:
            align_header = "Requirement Alignment" if source == "manual" else "RFP Alignment"
            headers = ["Layer", "Technologies", align_header] if alignment else ["Layer", "Technologies"]
            blocks.append(("table", headers, rows))
        if data.get("rationale"):
            blocks.append(("p", str(data["rationale"])))
    return blocks


def _blocks_timeline(data: dict) -> list[tuple]:
    blocks = []
    phases = data.get("phases") or []
    if phases:
        week_detail = isinstance(phases[0], dict) and "output" in phases[0]
        has_exit = isinstance(phases[0], dict) and bool(phases[0].get("exit_criterion"))
        if week_detail:
            rows = []
            for p in phases:
                if not isinstance(p, dict):
                    continue
                row = [
                    str(p.get("week_range") or (f"{p.get('duration_weeks', '')} weeks" if p.get("duration_weeks") else "")),
                    str(p.get("scope") or ""),
                    ", ".join(p.get("modules_used") or []) if isinstance(p.get("modules_used"), list) else "",
                    str(p.get("output") or ""),
                ]
                if has_exit:
                    row.append(str(p.get("exit_criterion") or ""))
                rows.append(row)
            headers = ["Week", "Scope", "Modules Used", "Output"] + (["Exit Criterion"] if has_exit else [])
            blocks.append(("table", headers, rows))
        else:
            rows = []
            for p in phases:
                if not isinstance(p, dict):
                    rows.append([str(p), "", ""] + ([""] if has_exit else []))
                    continue
                row = [
                    str(p.get("name") or ""),
                    f"{p.get('duration_weeks', '')} weeks" if p.get("duration_weeks") else "",
                    ", ".join(str(a) for a in p.get("activities") or []),
                ]
                if has_exit:
                    row.append(str(p.get("exit_criterion") or ""))
                rows.append(row)
            headers = ["Phase", "Duration", "Activities"] + (["Exit Criterion"] if has_exit else [])
            blocks.append(("table", headers, rows))
    if data.get("milestones"):
        blocks.append(("h3", "Milestones"))
        blocks.append(("bullets", [str(m.get("event", m)) if isinstance(m, dict) else str(m) for m in data["milestones"]]))
    if data.get("rfp_deadlines"):
        rows = [
            [str(d.get("name") or ""), str(d.get("date") or ""), "Yes" if d.get("mandatory") else "No"]
            for d in data["rfp_deadlines"]
            if isinstance(d, dict)
        ]
        if rows:
            blocks.append(("h3", "RFP Target Deadlines"))
            blocks.append(("table", ["Milestone", "Target Date", "Mandatory"], rows))
    return blocks


def _blocks_requirement_analysis(data) -> list[tuple]:
    if not isinstance(data, dict):
        return _blocks_generic(data)
    blocks = []
    for k, label in [
        ("functional_requirements", "Functional Requirements"),
        ("non_functional_requirements", "Non-Functional Requirements"),
        ("assumptions", "Assumptions"),
        ("dependencies", "Dependencies"),
    ]:
        val = data.get(k)
        if val:
            blocks.append(("h3", label))
            if isinstance(val, list):
                blocks.append(("bullets", [str(x) for x in val]))
            else:
                blocks.append(("p", str(val)))

    matrix = data.get("compliance_matrix")
    if isinstance(matrix, dict) and matrix.get("rows"):
        blocks.append(("h3", "RFP Requirements Compliance Matrix"))
        summary = matrix.get("summary") or {}
        if summary:
            pct = int(round(float(summary.get("coverage_pct") or 0) * 100))
            blocks.append((
                "p",
                f"Coverage Summary: {summary.get('total', len(matrix['rows']))} requirements — "
                f"{summary.get('covered', 0)} covered, {summary.get('partial', 0)} partial, "
                f"{summary.get('not_covered', 0)} gap(s) ({pct}% direct coverage)",
            ))
        rows = []
        for r in matrix["rows"]:
            if isinstance(r, dict):
                rows.append([
                    str(r.get("requirement_id") or ""),
                    str(r.get("category") or "").title(),
                    str(r.get("description") or ""),
                    "Yes" if r.get("mandatory") else "No",
                    str(r.get("coverage") or "").replace("_", " ").title(),
                    str(r.get("gap") or "Included in core delivery scope"),
                ])
        if rows:
            blocks.append(("table", ["ID", "Category", "Requirement", "Mandatory", "Status", "Notes"], rows))

    clauses = data.get("compliance_clauses")
    if isinstance(clauses, list) and clauses:
        rows = [
            [
                str(c.get("id") or "") if isinstance(c, dict) else "",
                str(c.get("clause") or c) if isinstance(c, dict) else str(c),
                str(c.get("source_section") or "") if isinstance(c, dict) else "",
            ]
            for c in clauses
        ]
        blocks.append(("h3", "Compliance Clauses"))
        blocks.append(("table", ["Clause ID", "Requirement", "Source"], rows))

    handled = {
        "functional_requirements", "non_functional_requirements", "assumptions",
        "dependencies", "compliance_matrix", "compliance_clauses",
    }
    for k, v in data.items():
        if k in handled or not v:
            continue
        if isinstance(v, list):
            blocks.append(("h3", k.replace("_", " ").title()))
            blocks.append(("bullets", [str(x) for x in v]))
        else:
            blocks.append(("p", f"{k.replace('_', ' ').title()}: {v}"))
    return blocks


def _blocks_pricing(data: dict, currency: str = "INR") -> list[tuple]:
    active_currency = data.get("currency") or currency
    blocks = []
    if data.get("one_time_cost") or data.get("monthly_cost"):
        rows = []
        if data.get("one_time_cost"):
            rows.append(["One-Time Development", _money(data["one_time_cost"], active_currency)])
        if data.get("monthly_cost"):
            rows.append(["Monthly Subscription", f"{_money(data['monthly_cost'], active_currency)}/month"])
        if data.get("annual_cost"):
            rows.append(["Annual Cost (Year 1)", _money(data["annual_cost"], active_currency)])
        if data.get("five_year_tco"):
            rows.append(["5-Year TCO", _money(data["five_year_tco"], active_currency)])
        blocks.append(("table", ["Item", "Amount"], rows))
    if data.get("total_effort_hours"):
        blocks.append(("p", f"Total Effort: {data['total_effort_hours']} hours"))
    if data.get("support_hours_included"):
        blocks.append(("p", f"Support Hours Included: {data['support_hours_included']} hours/month"))
    breakdown = data.get("effort_breakdown") or {}
    if isinstance(breakdown, dict) and breakdown:
        rows = []
        for name, details in breakdown.items():
            if isinstance(details, dict):
                rows.append([
                    str(name),
                    str(details.get("hours", "")),
                    format_currency(details.get("hourly_rate"), active_currency, "/hr") if details.get("hourly_rate") else "",
                    _money(details.get("cost"), active_currency),
                ])
            else:
                rows.append([str(name), str(details), "", ""])
        if data.get("platform_setup_cost"):
            rows.append(["Platform Architecture, Licensing & Setup", "—", "Fixed Base", _money(data["platform_setup_cost"], active_currency)])
        if data.get("one_time_cost") and data.get("platform_setup_cost"):
            rows.append(["Total One-Time Development Investment", str(data.get("total_effort_hours", "")), "", _money(data["one_time_cost"], active_currency)])
        blocks.append(("h3", "Effort Breakdown"))
        blocks.append(("table", ["Module", "Hours", "Rate", "Cost"], rows))
    if data.get("payment_options"):
        rows = []
        for opt in data["payment_options"]:
            if isinstance(opt, dict):
                rows.append([str(opt.get("type") or ""), str(opt.get("description") or ""), _money(opt.get("amount"), active_currency)])
            else:
                rows.append([str(opt), "", ""])
        blocks.append(("h3", "Payment Options"))
        blocks.append(("table", ["Option", "Description", "Amount"], rows))
    if data.get("roi_metrics"):
        rows = [
            [str(m.get("metric") or ""), str(m.get("value") or "")]
            for m in data["roi_metrics"]
            if isinstance(m, dict)
        ]
        if rows:
            blocks.append(("h3", "Projected Return on Investment"))
            blocks.append(("table", ["Metric", "Projected Value"], rows))
    return blocks


def _blocks_proposed_solution(data) -> list[tuple]:
    if not isinstance(data, dict):
        return _blocks_generic(data)
    blocks = []
    for k, v in data.items():
        if k == "risk_mitigation" or not v:
            continue
        if isinstance(v, list):
            blocks.append(("h3", k.replace("_", " ").title()))
            blocks.append(("bullets", [str(x) for x in v]))
        else:
            blocks.append(("p", f"{k.replace('_', ' ').title()}: {v}"))
    risks = data.get("risk_mitigation")
    if isinstance(risks, list) and risks:
        rows = [
            [
                str(r.get("risk") or ""),
                str(r.get("impact") or ""),
                str(r.get("mitigation") or ""),
                str(r.get("contingency") or ""),
            ]
            for r in risks
            if isinstance(r, dict)
        ]
        if rows:
            blocks.append(("h3", "Key Risks & Mitigation Plan"))
            blocks.append(("table", ["Risk", "Impact", "Mitigation Strategy", "Contingency"], rows))
    return blocks


def _blocks_sla(data: dict) -> list[tuple]:
    blocks = []
    if data.get("uptime_guarantee"):
        commitment = str(data.get("commitment_label") or "Guarantee")
        blocks.append(("p", f"Uptime {commitment}: {data['uptime_guarantee']}"))
    tiers = data.get("sla_tiers") or []
    if tiers:
        rows = []
        for t in tiers:
            if isinstance(t, dict):
                rows.append([
                    str(t.get("severity") or t.get("priority") or ""),
                    str(t.get("description") or ""),
                    str(t.get("response_time") or ""),
                    str(t.get("resolution_time") or ""),
                ])
            else:
                rows.append([str(t), "", "", ""])
        blocks.append(("table", ["Priority", "Description", "Response Time", "Resolution Time"], rows))
    if data.get("preemptive_controls"):
        blocks.append(("h3", "Pre-Emptive SLA Controls"))
        blocks.append(("bullets", [str(c) for c in data["preemptive_controls"]]))
    if data.get("amc_covered"):
        blocks.append(("h3", "AMC Coverage — Included"))
        blocks.append(("bullets", [str(c) for c in data["amc_covered"]]))
    if data.get("amc_excluded"):
        blocks.append(("h3", "AMC Coverage — Excluded"))
        blocks.append(("bullets", [str(c) for c in data["amc_excluded"]]))
    credits = data.get("service_credits") or {}
    if isinstance(credits, dict) and credits:
        blocks.append(("h3", "Service Credits"))
        blocks.append((
            "table",
            ["Condition", "Credit"],
            [[str(k).replace("below_", "Below ").replace("_", " "), str(v)] for k, v in credits.items()],
        ))
    windows = data.get("maintenance_windows") or {}
    if isinstance(windows, dict) and windows:
        blocks.append(("h3", "Maintenance Windows"))
        blocks.append(("bullets", [f"{k.replace('_', ' ').title()}: {v}" for k, v in windows.items()]))
    return blocks


def _blocks_team(data) -> list[tuple]:
    rows = []
    if isinstance(data, list):
        for m in data:
            if isinstance(m, dict):
                alloc = str(m.get("allocation") or "").replace("_", "-").title()
                rows.append([str(m.get("role") or m.get("title") or ""), str(m.get("seniority") or ""), alloc])
            else:
                rows.append([str(m), "", ""])
    if rows:
        return [("table", ["Role", "Seniority", "Allocation"], rows)]
    return []


def _blocks_generic(data) -> list[tuple]:
    blocks = []
    if isinstance(data, list):
        blocks.append(("bullets", [str(x) for x in data]))
    elif isinstance(data, dict):
        for k, v in data.items():
            if not v:
                continue
            if isinstance(v, list):
                blocks.append(("h3", k.replace("_", " ").title()))
                blocks.append(("bullets", [str(x) for x in v]))
            else:
                blocks.append(("p", f"{k.replace('_', ' ').title()}: {v}"))
    else:
        blocks.append(("p", str(data)))
    return blocks
