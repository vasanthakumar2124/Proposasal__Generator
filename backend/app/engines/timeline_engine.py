from copy import deepcopy
from datetime import date
import re

from app.engines.base_engine import BaseEngine

PHASE_TEMPLATES = {
    "small": {
        "label": "Small (1-3 months)",
        "phases": [
            {"phase": 1, "name": "Discovery & Planning", "duration_weeks": 2,
             "activities": ["Requirements workshop", "Technical architecture design", "Project plan", "Sprint 0 setup"],
             "deliverables": ["PRD", "Architecture document", "Project timeline"]},
            {"phase": 2, "name": "Design & Prototype", "duration_weeks": 2,
             "activities": ["UI/UX design", "Wireframes", "Design system", "Technical prototype"],
             "deliverables": ["Design mockups", "Interactive prototype", "Design system"]},
            {"phase": 3, "name": "Core Development", "duration_weeks": 4,
             "activities": ["Backend API development", "Frontend implementation", "Database schema", "Integration"],
             "deliverables": ["Working MVP", "API documentation", "Test suite"]},
            {"phase": 4, "name": "Testing & Launch", "duration_weeks": 2,
             "activities": ["QA testing", "UAT", "Bug fixes", "Deployment"],
             "deliverables": ["Test reports", "Deployment guide", "Live system"]},
        ],
    },
    "medium": {
        "label": "Medium (3-6 months)",
        "phases": [
            {"phase": 1, "name": "Discovery & Architecture", "duration_weeks": 3,
             "activities": ["Stakeholder interviews", "Requirements analysis", "System architecture", "Technology selection"],
             "deliverables": ["Requirements specification", "Architecture blueprint", "Tech stack decision"]},
            {"phase": 2, "name": "Design Sprint", "duration_weeks": 3,
             "activities": ["UX research", "UI design", "Design system", "Prototype testing"],
             "deliverables": ["Design system", "All screens mockups", "User flow diagrams"]},
            {"phase": 3, "name": "Sprint 1 - Core Platform", "duration_weeks": 4,
             "activities": ["Backend foundation", "Database setup", "Auth system", "Core APIs"],
             "deliverables": ["Working backend", "API documentation", "Database schema"]},
            {"phase": 4, "name": "Sprint 2 - Feature Development", "duration_weeks": 4,
             "activities": ["Feature modules", "Frontend pages", "Integration", "Notifications"],
             "deliverables": ["Feature modules", "Integrated frontend"]},
            {"phase": 5, "name": "Sprint 3 - Storefront & Admin Enhancements", "duration_weeks": 4,
             "activities": ["Secondary feature workflows", "Reporting & dashboards", "Admin & role controls", "API refinements"],
             "deliverables": ["Complete feature set", "Admin & reporting portal"]},
            {"phase": 6, "name": "Testing, Deployment & Handover", "duration_weeks": 4,
             "activities": ["QA testing", "Performance testing", "Security audit", "Production deployment", "Documentation", "Training"],
             "deliverables": ["Test reports", "Security clearance", "User manuals", "Live system"]},
        ],
    },
    "large": {
        "label": "Large (6-12 months)",
        "phases": [
            {"phase": 1, "name": "Discovery & Strategy", "duration_weeks": 4,
             "activities": ["Business analysis", "Technical discovery", "Stakeholder alignment", "Roadmap creation"],
             "deliverables": ["Business requirements", "Technical assessment", "Phase roadmap"]},
            {"phase": 2, "name": "Architecture & Design", "duration_weeks": 4,
             "activities": ["Solution architecture", "Data architecture", "Security architecture", "UI/UX design", "Design review"],
             "deliverables": ["Architecture document", "Security plan", "Design mockups"]},
            {"phase": 3, "name": "Foundation Development", "duration_weeks": 6,
             "activities": ["Infrastructure setup", "Core backend", "Database implementation", "Authentication", "CI/CD pipeline"],
             "deliverables": ["Infrastructure as code", "Core platform", "CI/CD pipeline"]},
            {"phase": 4, "name": "Module Development - Batch 1", "duration_weeks": 6,
             "activities": ["Core modules development", "API integration", "Frontend implementation", "Unit testing"],
             "deliverables": ["Module batch 1", "Integration tests"]},
            {"phase": 5, "name": "Module Development - Batch 2", "duration_weeks": 6,
             "activities": ["Advanced modules", "Reporting system", "Admin features", "Integration testing"],
             "deliverables": ["Module batch 2", "Complete feature set"]},
            {"phase": 6, "name": "Analytics, Reporting & Optimization", "duration_weeks": 4,
             "activities": ["Operational reporting", "Workflow automation", "Performance tuning", "Security hardening"],
             "deliverables": ["Reporting module", "Analytics dashboards"]},
            {"phase": 7, "name": "Quality Assurance", "duration_weeks": 4,
             "activities": ["System testing", "Performance testing", "Security testing", "UAT", "Bug fixes"],
             "deliverables": ["Test reports", "Performance benchmarks", "Security audit"]},
            {"phase": 8, "name": "Deployment & Transition", "duration_weeks": 4,
             "activities": ["Production deployment", "Data migration", "Documentation", "Training", "Go-live support"],
             "deliverables": ["Live production system", "Operations manual", "Training materials"]},
        ],
    },
}


_ISO_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
_TARGET_DEADLINE_HINTS = ("go-live", "go live", "launch", "delivery", "completion", "final", "handover", "production")


def _parse_iso_date(value: object) -> date | None:
    if not isinstance(value, str):
        return None
    m = _ISO_DATE_RE.search(value.strip())
    if not m:
        return None
    try:
        return date.fromisoformat(m.group(1))
    except ValueError:
        return None


def _resolve_reference_date(context: dict) -> date:
    ref = context.get("reference_date")
    if isinstance(ref, date):
        return ref
    parsed = _parse_iso_date(ref)
    return parsed or date.today()


def _select_target_deadline(deadlines: list, ref_date: date) -> tuple[date | None, str | None]:
    """Pick the most relevant future RFP delivery/launch date (in ISO YYYY-MM-DD)."""
    dated: list[tuple[date, str, str]] = []
    for item in deadlines:
        if not isinstance(item, dict):
            continue
        parsed = _parse_iso_date(item.get("date"))
        if parsed and parsed > ref_date:
            name = str(item.get("name") or "").lower()
            dated.append((parsed, name, parsed.isoformat()))
    if not dated:
        return None, None
    preferred = [d for d in dated if any(h in d[1] for h in _TARGET_DEADLINE_HINTS)]
    chosen = max(preferred or dated, key=lambda x: x[0])
    return chosen[0], chosen[2]


def _scale_phases(phases: list[dict], target_weeks: int, allow_expand: bool = False) -> list[dict]:
    """Proportionally adjust phase durations to fit target_weeks (min 1w each)."""
    count = len(phases)
    if count == 0 or target_weeks <= 0:
        return phases
    safe_target = max(count, target_weeks)
    current_total = sum(int(p.get("duration_weeks", 1) or 1) for p in phases)
    if current_total == safe_target:
        return phases
    if current_total < safe_target and not allow_expand:
        return phases

    ratio = safe_target / current_total
    scaled: list[dict] = []
    for p in phases:
        copy_p = dict(p)
        raw = int(p.get("duration_weeks", 1) or 1)
        copy_p["duration_weeks"] = max(1, round(raw * ratio))
        scaled.append(copy_p)

    diff = sum(p["duration_weeks"] for p in scaled) - safe_target
    while diff > 0:
        candidates = sorted(
            [p for p in scaled if p["duration_weeks"] > 1],
            key=lambda p: p["duration_weeks"],
            reverse=True,
        )
        if not candidates:
            break
        candidates[0]["duration_weeks"] -= 1
        diff -= 1

    while diff < 0 and allow_expand:
        # Add extra weeks to development/build phases first (middle phases), else largest phase.
        middle = scaled[1:-1] if len(scaled) > 2 else scaled
        target_phase = max(middle, key=lambda p: p["duration_weeks"])
        target_phase["duration_weeks"] += 1
        diff += 1
    return scaled


def _coerce_positive_int(value: object) -> int | None:
    if value in (None, "", False):
        return None
    try:
        n = int(round(float(str(value).replace(",", "").strip())))
        return n if n > 0 else None
    except (TypeError, ValueError):
        return None


_AI_SIGNAL_RE = re.compile(
    r"(?<![a-z0-9])(?:ai|ml|llm|rag|chatbot|generative\s+ai|machine\s+learning|computer\s+vision|nlp|deep\s+learning|predictive\s+model)(?![a-z0-9])",
    re.I,
)


def _has_ai_requirement(context: dict) -> bool:
    tech_stack = (context.get("tech_stack_data") or {}).get("technology_stack") or {}
    if isinstance(tech_stack, dict) and tech_stack.get("ai_ml"):
        return True
    blob = " ".join([
        str(context.get("description") or ""),
        str(context.get("project_domain_description") or ""),
        " ".join(str(f) for f in (context.get("core_features") or [])),
    ])
    return bool(_AI_SIGNAL_RE.search(blob))


class TimelineEngine(BaseEngine):
    name = "timeline"

    def run(self, context: dict) -> dict:
        modules = (context.get("module_data") or {}).get("modules", [])
        complexity = (context.get("industry_data") or {}).get("complexity", "medium")
        constraint = str(context.get("timeline_constraint") or "normal").strip().lower()
        project_scale = str(context.get("project_scale") or "").strip().lower()
        explicit_weeks = _coerce_positive_int(context.get("target_duration_weeks"))
        raw_deadlines = context.get("deadlines") or context.get("rfp_deadlines") or []
        rfp_deadlines = [dict(d) for d in raw_deadlines if isinstance(d, dict)]
        has_ai = _has_ai_requirement(context)

        module_count = len(modules)
        if explicit_weeks is not None:
            if explicit_weeks <= 12:
                size = "small"
            elif explicit_weeks <= 26:
                size = "medium"
            else:
                size = "large"
        elif project_scale == "lean":
            size = "small"
        elif module_count <= 4 or complexity == "low":
            size = "small"
        elif module_count <= 10 or complexity == "medium":
            size = "medium"
        else:
            size = "large"

        phases = deepcopy(PHASE_TEMPLATES[size]["phases"])
        if has_ai and size in ("medium", "large"):
            for p in phases:
                if (size == "medium" and p.get("phase") == 5) or (size == "large" and p.get("phase") == 6):
                    p["name"] = "AI/ML & Advanced Capabilities"
                    p["activities"] = ["AI/ML model integration", "Prompt/pipeline evaluation", "Admin & reporting", "Optimization"]
                    p["deliverables"] = ["AI/ML workflows", "Analytics dashboards"]

        template_weeks = sum(p["duration_weeks"] for p in phases)

        ref_date = _resolve_reference_date(context)
        target_date, target_date_iso = _select_target_deadline(rfp_deadlines, ref_date)

        target_weeks: int | None = None
        allow_expand = False
        if explicit_weeks is not None:
            target_weeks = max(len(phases), explicit_weeks)
            allow_expand = True
        elif target_date is not None:
            weeks_available = max(len(phases), round((target_date - ref_date).days / 7))
            if weeks_available < template_weeks:
                target_weeks = weeks_available
        elif constraint in ("urgent", "fast"):
            target_weeks = max(len(phases), round(template_weeks * 0.75))

        if target_weeks is not None and (target_weeks < template_weeks or allow_expand):
            phases = _scale_phases(phases, target_weeks, allow_expand=allow_expand)

        self._enrich_week_details(phases, modules, has_ai=has_ai)

        total_weeks = sum(p["duration_weeks"] for p in phases)
        explicit_months = context.get("target_duration_months")
        if explicit_months is not None:
            try:
                m_val = float(explicit_months)
                if m_val > 0 and round(m_val * 4) == total_weeks:
                    total_months: int | float = int(round(m_val)) if m_val.is_integer() else round(m_val, 1)
                else:
                    total_months = round(total_weeks / 4.33, 1)
            except (TypeError, ValueError):
                total_months = round(total_weeks / 4.33, 1)
        elif not target_date and context.get("description") and re.search(rf"\b{round(total_weeks / 4, 1):g}\s*months?\b", str(context.get("description") or ""), re.I):
            raw_months = total_weeks / 4.0
            total_months = int(round(raw_months)) if raw_months.is_integer() else round(raw_months, 1)
        else:
            total_months = round(total_weeks / 4.33, 1)

        result = {
            "project_size": size,
            "total_duration_weeks": total_weeks,
            "total_duration_months": total_months,
            "phases": phases,
            "phase_count": len(phases),
            "milestones": [
                {
                    "week": sum(phases[i]["duration_weeks"] for i in range(p)),
                    "event": phase["name"] + " Complete",
                }
                for p, phase in enumerate(phases)
            ],
        }
        if rfp_deadlines:
            result["rfp_deadlines"] = rfp_deadlines
        if target_date_iso:
            result["target_go_live_date"] = target_date_iso
        return result

    @staticmethod
    def _enrich_week_details(phases: list[dict], modules: list, *, has_ai: bool = False) -> None:
        """Populate clean Week / Scope / Modules Used / Output fields per phase aligned to actual modules."""
        module_names = [
            str(m.get("name") or m.get("module_name") or m).strip()
            for m in (modules or [])
            if (isinstance(m, dict) and (m.get("name") or m.get("module_name"))) or (isinstance(m, str) and m.strip())
        ]
        total_phases = max(len(phases), 1)
        cursor_week = 1
        for idx, phase in enumerate(phases):
            dur = max(int(phase.get("duration_weeks", 1) or 1), 1)
            end_week = cursor_week + dur - 1
            week_range = f"Week {cursor_week}" if dur == 1 else f"Weeks {cursor_week}-{end_week}"
            cursor_week = end_week + 1

            activities = [str(a).strip() for a in (phase.get("activities") or []) if str(a).strip()]
            if not has_ai:
                activities = [a for a in activities if "ai/" not in a.lower() and "ai " not in a.lower() and "ml " not in a.lower()]
            deliverables = [str(d).strip() for d in (phase.get("deliverables") or []) if str(d).strip()]
            phase_name = str(phase.get("name") or f"Phase {idx + 1}").strip()

            if module_names:
                if idx == 0 or idx == total_phases - 1:
                    assigned = module_names[:3]
                else:
                    build_slots = max(total_phases - 2, 1)
                    slice_start = ((idx - 1) * len(module_names)) // build_slots
                    slice_end = max(slice_start + 1, (idx * len(module_names)) // build_slots)
                    assigned = module_names[slice_start:slice_end] or module_names[:2]
            else:
                assigned = ["Core Platform"]

            phase["activities"] = activities or [f"{phase_name} delivery tasks"]
            phase["week_range"] = week_range
            if 1 <= idx <= total_phases - 2 and module_names and assigned:
                module_summary = ", ".join(assigned[:2])
                act_summary = ", ".join(phase["activities"][:2])
                phase["scope"] = f"{phase_name}: {module_summary} ({act_summary})" if act_summary else f"{phase_name}: {module_summary}"
            else:
                phase["scope"] = f"{phase_name}: {', '.join(phase['activities'][:3])}"
            phase["modules_used"] = assigned
            phase["output"] = ", ".join(deliverables[:3]) if deliverables else f"{phase_name} sign-off"
            phase["exit_criterion"] = (
                f"Sign-off on {', '.join(deliverables[:2])}" if deliverables else f"{phase_name} acceptance"
            )
