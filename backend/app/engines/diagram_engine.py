"""Dynamic domain- and module-driven SVG & Mermaid diagram generator."""

import re
from app.engines.base_engine import BaseEngine

COLORS = {
    "primary": "#1e3a8a",
    "secondary": "#1d4ed8",
    "accent": "#059669",
    "warning": "#d97706",
    "purple": "#7c3aed",
    "cyan": "#0891b2",
    "light_bg": "#f8fafc",
    "card_bg": "#eff6ff",
    "border": "#bfdbfe",
    "grid": "#e2e8f0",
    "text": "#0f172a",
    "muted": "#64748b",
    "white": "#ffffff",
}

TIMELINE_COLORS = [
    "#1e3a8a", "#1d4ed8", "#059669", "#d97706", "#7c3aed", "#dc2626", "#0891b2", "#0f766e",
]

ARCH_LAYER_MAP = [
    ("frontend", "Client & Presentation Layer"),
    ("mobile", "Field & Mobile Apps"),
    ("backend", "API & Application Layer"),
    ("integrations", "External APIs & Feeds"),
    ("ai_ml", "Intelligence & Analytics Layer"),
    ("database", "Data & Persistence Layer"),
    ("cloud", "Cloud & Deployment Layer"),
    ("devops", "DevOps & Observability Layer"),
]

DOMAIN_FALLBACK_LAYERS = {
    "traffic": [
        ("Edge & Ingestion Layer", ["Traffic Cameras / Sensors", "Streaming Gateway", "Web Command Portal"], "#1e3a8a"),
        ("Processing & API Layer", ["Event Stream Processor", "Alerting Engine", "REST & WebSocket APIs"], "#1d4ed8"),
        ("Data & Storage Layer", ["Time-Series Telemetry DB", "Incident Store", "Analytics Warehouse"], "#059669"),
        ("Hosting & Security", ["Containerized Cluster", "Role-Based Access Control", "Monitoring & Telemetry"], "#0891b2"),
    ],
    "healthcare": [
        ("Clinical & Patient Portals", ["Clinician Web App", "Patient Self-Service", "FHIR API Gateway"], "#1e3a8a"),
        ("Healthcare Core Services", ["EHR Workflows", "Scheduling & Billing", "Audit & Compliance Engine"], "#1d4ed8"),
        ("HIPAA Data Layer", ["Encrypted Relational DB", "Document Archive", "Session & Event Cache"], "#059669"),
        ("Infrastructure & Controls", ["Zero-Trust Network", "Encrypted Backups", "SIEM Audit Logging"], "#0891b2"),
    ],
}


class DiagramEngine(BaseEngine):
    name = "diagram"

    def run(self, context: dict) -> dict:
        modules = (context.get("module_data") or {}).get("modules", [])
        phases = (context.get("timeline_data") or {}).get("phases", [])
        tech_stack = context.get("tech_stack_data", {})

        workflow_svg = self._generate_workflow_svg(modules, context)
        timeline_svg = self._generate_timeline_svg(phases, context)
        architecture_svg = self._generate_architecture_svg(tech_stack, context)

        return {
            "workflow_svg": workflow_svg,
            "timeline_svg": timeline_svg,
            "architecture_svg": architecture_svg,
            "mermaid_workflow": self._generate_mermaid_workflow(modules, context),
            "mermaid_timeline": self._generate_mermaid_timeline(phases, context),
        }

    def _sanitize_id(self, name: str) -> str:
        clean = re.sub(r"[^a-zA-Z0-9]", "_", str(name or "node"))[:20]
        return clean or "node"

    def _wrap_text(self, text: str, max_chars: int, max_lines: int = 3) -> list[str]:
        text = (text or "").strip()
        if not text:
            return []
        if len(text) <= max_chars:
            return [text]
        words = text.split()
        lines: list[str] = []
        current = ""
        for word in words:
            if not current:
                current = word
            elif len(current) + 1 + len(word) <= max_chars:
                current += " " + word
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
        if len(lines) > max_lines:
            lines = lines[:max_lines]
            lines[-1] = lines[-1][: max(max_chars - 3, 1)] + "..."
        return lines

    def _domain_label(self, context: dict) -> str:
        raw = str(
            context.get("domain")
            or (context.get("industry_data") or {}).get("label")
            or (context.get("industry_data") or {}).get("industry")
            or ""
        ).strip()
        if not raw or raw.lower() == "custom":
            return ""
        return raw.replace("_", " ").title()

    def _svg_header(self, svg_w: int | float, svg_h: int | float) -> list[str]:
        return [
            '<?xml version="1.0" encoding="UTF-8"?>',
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {int(svg_w)} {int(svg_h)}" style="width:100%;height:auto;">',
        ]

    @staticmethod
    def _workflow_stage_rank(mod: dict, context: dict | None = None) -> int:
        """Sort workflow modules into logical end-to-end execution order."""
        name = str(mod.get("name") or mod.get("module_name") or "").lower()
        ctx = context or {}
        domain = str(
            ctx.get("domain")
            or (ctx.get("industry_data") or {}).get("industry")
            or ""
        ).lower().strip()
        is_hospitality = domain == "hospitality" or any(
            k in name for k in ("menu", "reservation", "dining", "restaurant")
        )
        if is_hospitality:
            if any(k in name for k in ("menu", "catalog", "offer", "special")):
                return 0
            if any(k in name for k in ("reservation", "table", "booking", "slot")):
                return 1
            if any(k in name for k in ("order", "checkout", "cart", "payment", "delivery")):
                return 2
            if any(k in name for k in ("contact", "feedback", "review", "gallery", "location", "storefront", "map")):
                return 3
            if any(k in name for k in ("admin", "analytics", "report", "inventory", "dashboard")):
                return 4
            return 3
        if any(k in name for k in ("user", "role", "auth", "rbac", "access", "portal", "intake")):
            return 0
        if any(k in name for k in ("ingest", "telemetry", "sensor", "feed", "gps", "capture")):
            return 1
        if any(k in name for k in ("map api", "api", "integration", "bridge", "sync")):
            return 2
        if any(k in name for k in ("dashboard", "rendering", "live map", "command center", "congestion", "operations engine")):
            return 3
        if any(k in name for k in ("alert", "notification", "anomaly", "incident", "dispatch")):
            return 4
        if any(k in name for k in ("sla", "performance", "health", "compliance", "analytics", "report", "audit")):
            return 5
        if any(k in name for k in ("maintenance", "scheduler")):
            return 6
        return 3

    def _generate_workflow_svg(self, modules: list, context: dict) -> str:
        import re as _wf_re

        if not modules:
            modules = [
                {"name": "User Portal", "description": "Client-facing interface", "workflow_steps": ["Authenticate users", "Capture requests"]},
                {"name": "Core Engine", "description": "Business logic & processing", "workflow_steps": ["Process workflows", "Validate rules"]},
                {"name": "Analytics", "description": "Reporting & insights", "workflow_steps": ["Aggregate KPIs", "Export reports"]},
                {"name": "Integration", "description": "Third-party connectors", "workflow_steps": ["Sync external APIs", "Stream events"]},
            ]

        raw_items = [m if isinstance(m, dict) else {"name": str(m)} for m in modules[:8]]
        # Keep stable relative order among modules in the same operational stage.
        has_hosp_context = (
            str(context.get("domain") or (context.get("industry_data") or {}).get("industry") or "").lower().strip() == "hospitality"
            or any(
                any(k in str(m.get("name") or "").lower() for k in ("menu", "reservation", "dining", "restaurant"))
                for m in raw_items
            )
        )
        rank_ctx = {**context, "domain": "hospitality"} if has_hosp_context else context
        items = sorted(raw_items, key=lambda m: self._workflow_stage_rank(m, rank_ctx))
        cols = 2 if len(items) == 4 else min(max(len(items), 1), 3)
        rows = (len(items) + cols - 1) // cols

        card_w = 290 if cols <= 2 else 232
        gap_x = 28
        gap_y = 34
        pad_x = 28
        header_h = 60
        max_title_chars = 32 if cols <= 2 else 26
        max_body_chars = 42 if cols <= 2 else 34

        prepared_cards: list[dict] = []
        max_body_lines = 3
        for idx, mod in enumerate(items):
            name = str(mod.get("name") or mod.get("module_name") or f"Module {idx + 1}")
            raw_steps = [str(s).strip() for s in (mod.get("workflow_steps") or []) if str(s).strip()]
            step_lines: list[str] = []
            for s in raw_steps[:3]:
                clean_step = _wf_re.sub(
                    r"^(?:trigger/input step|processing/validation step|notification/reporting(?: output)? step)\s*:\s*",
                    "",
                    s,
                    flags=_wf_re.I,
                ).strip() or s
                wrapped = self._wrap_text(f"• {clean_step}", max_chars=max_body_chars, max_lines=2)
                for wl_idx, wl in enumerate(wrapped):
                    step_lines.append(wl if wl_idx == 0 else f"  {wl}")

            desc = str(mod.get("description") or "").strip()
            desc_lines = self._wrap_text(desc, max_chars=max_body_chars, max_lines=3) if (not step_lines and desc) else []
            body_count = len(step_lines) if step_lines else max(len(desc_lines), 1)
            max_body_lines = max(max_body_lines, body_count)
            prepared_cards.append({
                "name": name,
                "name_lines": self._wrap_text(name, max_chars=max_title_chars, max_lines=2),
                "step_lines": step_lines,
                "desc_lines": desc_lines,
            })

        card_h = max(106, 48 + max_body_lines * 14 + 10)
        svg_w = max(cols * card_w + max(cols - 1, 0) * gap_x + pad_x * 2, 740)
        svg_h = header_h + rows * card_h + max(rows - 1, 0) * gap_y + 28

        domain_suffix = self._domain_label(context)
        title = f"Solution Workflow — {domain_suffix}" if domain_suffix else "Solution Workflow"

        lines = [
            *self._svg_header(svg_w, svg_h),
            '<defs>',
            f'  <marker id="wf-arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">',
            f'    <path d="M0,1 L7,4 L0,7 Z" fill="{COLORS["secondary"]}"/>',
            '  </marker>',
            '</defs>',
            f'<rect x="0" y="0" width="{svg_w}" height="{svg_h}" fill="{COLORS["white"]}" rx="8" stroke="{COLORS["grid"]}" stroke-width="1"/>',
            f'<text x="{svg_w / 2}" y="30" font-family="Arial, sans-serif" font-size="15" font-weight="bold" fill="{COLORS["text"]}" text-anchor="middle">{self._escape_xml(title)}</text>',
            f'<text x="{svg_w / 2}" y="46" font-family="Arial, sans-serif" font-size="9.5" fill="{COLORS["muted"]}" text-anchor="middle">End-to-end execution flow across {len(items)} core solution modules</text>',
        ]

        coords: list[tuple[float, float]] = []
        for idx, card in enumerate(prepared_cards):
            r = idx // cols
            c = idx % cols
            row_count = min(cols, len(prepared_cards) - r * cols)
            row_total_w = row_count * card_w + max(row_count - 1, 0) * gap_x
            row_start_x = (svg_w - row_total_w) / 2
            x = row_start_x + c * (card_w + gap_x)
            y = header_h + r * (card_h + gap_y)
            coords.append((x, y))

            name_lines = card["name_lines"]
            step_lines = card["step_lines"]
            desc_lines = card["desc_lines"]

            # Card base + top navy accent bar
            lines.append(
                f'  <rect x="{x}" y="{y}" width="{card_w}" height="{card_h}" rx="7" fill="{COLORS["card_bg"]}" stroke="{COLORS["border"]}" stroke-width="1.2"/>'
            )
            lines.append(
                f'  <rect x="{x}" y="{y}" width="{card_w}" height="34" rx="7" fill="{COLORS["primary"]}"/>'
            )
            lines.append(
                f'  <rect x="{x + 8}" y="{y + 7}" width="22" height="18" rx="4" fill="{COLORS["accent"]}"/>'
            )
            lines.append(
                f'  <text x="{x + 19}" y="{y + 19.5}" font-family="Arial, sans-serif" font-size="8.5" font-weight="bold" fill="{COLORS["white"]}" text-anchor="middle">{idx + 1:02d}</text>'
            )

            title_center_x = x + 34 + (card_w - 40) / 2
            if len(name_lines) == 1:
                lines.append(
                    f'  <text x="{title_center_x}" y="{y + 21}" font-family="Arial, sans-serif" font-size="10.5" font-weight="bold" fill="{COLORS["white"]}" text-anchor="middle">{self._escape_xml(name_lines[0])}</text>'
                )
            else:
                lines.append(
                    f'  <text x="{title_center_x}" y="{y + 14}" font-family="Arial, sans-serif" font-size="9.5" font-weight="bold" fill="{COLORS["white"]}" text-anchor="middle">{self._escape_xml(name_lines[0])}</text>'
                )
                lines.append(
                    f'  <text x="{title_center_x}" y="{y + 26}" font-family="Arial, sans-serif" font-size="9.5" font-weight="bold" fill="{COLORS["white"]}" text-anchor="middle">{self._escape_xml(name_lines[1])}</text>'
                )

            if step_lines:
                for si, sline in enumerate(step_lines):
                    dy = y + 51 + si * 14
                    lines.append(
                        f'  <text x="{x + 11}" y="{dy}" font-family="Arial, sans-serif" font-size="8.5" fill="{COLORS["text"]}" text-anchor="start">{self._escape_xml(sline)}</text>'
                    )
            else:
                if desc_lines:
                    for li, dline in enumerate(desc_lines):
                        dy = y + 53 + li * 14
                        lines.append(
                            f'  <text x="{x + card_w / 2}" y="{dy}" font-family="Arial, sans-serif" font-size="8.5" fill="{COLORS["text"]}" text-anchor="middle">{self._escape_xml(dline)}</text>'
                        )
                else:
                    lines.append(
                        f'  <text x="{x + card_w / 2}" y="{y + 64}" font-family="Arial, sans-serif" font-size="8.5" fill="{COLORS["muted"]}" text-anchor="middle">Integrated capability</text>'
                    )

            # Horizontal connector within same row with directional arrowhead
            if idx < len(prepared_cards) - 1 and (idx + 1) % cols != 0:
                ax = x + card_w
                ay = y + card_h / 2
                bx = x + card_w + gap_x - 2
                lines.append(
                    f'  <line x1="{ax}" y1="{ay}" x2="{bx}" y2="{ay}" stroke="{COLORS["secondary"]}" stroke-width="1.8" marker-end="url(#wf-arrow)"/>'
                )

        # Row-to-row connector when multiple rows exist
        for r in range(rows - 1):
            last_in_row = coords[r * cols + cols - 1]
            first_next_row = coords[(r + 1) * cols]
            mid_y = last_in_row[1] + card_h + gap_y / 2
            x1 = last_in_row[0] + card_w / 2
            y1 = last_in_row[1] + card_h
            x2 = first_next_row[0] + card_w / 2
            y2 = first_next_row[1]
            lines.append(f'  <line x1="{x1}" y1="{y1}" x2="{x1}" y2="{mid_y}" stroke="{COLORS["secondary"]}" stroke-width="1.5"/>')
            lines.append(f'  <line x1="{x1}" y1="{mid_y}" x2="{x2}" y2="{mid_y}" stroke="{COLORS["secondary"]}" stroke-width="1.5"/>')
            lines.append(
                f'  <line x1="{x2}" y1="{mid_y}" x2="{x2}" y2="{y2 - 2}" stroke="{COLORS["secondary"]}" stroke-width="1.5" marker-end="url(#wf-arrow)"/>'
            )

        lines.append("</svg>")
        return "\n".join(lines)

    def _generate_timeline_svg(self, phases: list, context: dict) -> str:
        if not phases:
            phases = [
                {"name": "Discovery", "duration_weeks": 2},
                {"name": "Design", "duration_weeks": 3},
                {"name": "Development", "duration_weeks": 6},
                {"name": "Testing", "duration_weeks": 3},
                {"name": "Launch", "duration_weeks": 2},
            ]

        n = len(phases)
        bar_h = 34
        gap = 12
        pad_h = 60
        pad_v = 86
        label_w = 148
        font_size = 9.5

        label_max_chars = int((label_w + pad_h / 2 - 14) / (0.58 * font_size))
        labels = [
            self._wrap_text(str(phase.get("name") or f"Phase {i + 1}"), label_max_chars, max_lines=2)
            for i, phase in enumerate(phases)
        ]
        two_line_rows = sum(1 for lbl in labels if len(lbl) > 1)
        row_h = bar_h + gap + (8 if two_line_rows else 0)
        svg_h = max(n * row_h + pad_v, 220)

        total_weeks = sum(max(int(p.get("duration_weeks", 2) or 2), 1) for p in phases)
        scale = max((740 - label_w - pad_h) / max(total_weeks, 1), 18)
        svg_w = max(label_w + total_weeks * scale + pad_h, 700)

        chart_top = 66
        chart_bottom = chart_top + n * row_h

        lines = [
            *self._svg_header(svg_w, svg_h),
            f'<rect x="0" y="0" width="{svg_w}" height="{svg_h}" fill="{COLORS["white"]}" rx="8" stroke="{COLORS["grid"]}" stroke-width="1"/>',
            f'<text x="{svg_w / 2}" y="28" font-family="Arial, sans-serif" font-size="15" font-weight="bold" fill="{COLORS["text"]}" text-anchor="middle">Project Timeline ({total_weeks} Weeks Total)</text>',
        ]

        week_labels_interval = max(1, int(total_weeks / 8))
        for w in range(0, total_weeks + 1, week_labels_interval):
            lx = label_w + pad_h / 2 + w * scale
            lines.append(f'  <line x1="{lx}" y1="{chart_top - 4}" x2="{lx}" y2="{chart_bottom}" stroke="{COLORS["grid"]}" stroke-width="1"/>')
            lines.append(f'  <text x="{lx}" y="52" font-family="Arial, sans-serif" font-size="9" fill="{COLORS["muted"]}" text-anchor="middle">W{w}</text>')

        current_week = 0
        for i, phase in enumerate(phases):
            y = chart_top + i * row_h
            name_lines = labels[i] or [f"Phase {i + 1}"]
            weeks = max(int(phase.get("duration_weeks", 2) or 2), 1)
            bar_w = weeks * scale
            bx = label_w + pad_h / 2 + current_week * scale
            color = TIMELINE_COLORS[i % len(TIMELINE_COLORS)]

            label_x = label_w + pad_h / 2 - 10
            if len(name_lines) == 1:
                lines.append(
                    f'  <text x="{label_x}" y="{y + bar_h / 2 + 4}" font-family="Arial, sans-serif" font-size="{font_size}" font-weight="bold" fill="{COLORS["text"]}" text-anchor="end">{self._escape_xml(name_lines[0])}</text>'
                )
            else:
                lines.append(
                    f'  <text x="{label_x}" y="{y + bar_h / 2 - 1}" font-family="Arial, sans-serif" font-size="{font_size}" font-weight="bold" fill="{COLORS["text"]}" text-anchor="end">{self._escape_xml(name_lines[0])}</text>'
                )
                lines.append(
                    f'  <text x="{label_x}" y="{y + bar_h / 2 + 11}" font-family="Arial, sans-serif" font-size="{font_size}" font-weight="bold" fill="{COLORS["text"]}" text-anchor="end">{self._escape_xml(name_lines[1])}</text>'
                )

            lines.append(f'  <rect x="{bx}" y="{y}" width="{max(bar_w, 8)}" height="{bar_h}" rx="5" fill="{color}" opacity="0.92"/>')
            deliv_count = len(phase.get("deliverables") or [])
            bar_label = f"{weeks}w ({deliv_count} deliv.)" if deliv_count and bar_w > 95 else f"{weeks}w"
            if bar_w > 34:
                lines.append(
                    f'  <text x="{bx + bar_w / 2}" y="{y + bar_h / 2 + 4}" font-family="Arial, sans-serif" font-size="9" font-weight="bold" fill="{COLORS["white"]}" text-anchor="middle">{self._escape_xml(bar_label)}</text>'
                )

            current_week += weeks

        lines.append("</svg>")
        return "\n".join(lines)

    def _build_architecture_layers(self, tech_stack: dict, context: dict) -> list[tuple[str, list[str], str]]:
        palette = [
            COLORS["primary"], COLORS["secondary"], COLORS["purple"],
            COLORS["accent"], COLORS["cyan"], COLORS["warning"],
        ]
        # Accept either {"technology_stack": {...}} or flat layer dict directly.
        stack = tech_stack.get("technology_stack", tech_stack) if isinstance(tech_stack, dict) else {}
        layers: list[tuple[str, list[str], str]] = []

        if isinstance(stack, dict):
            for idx, (key, label) in enumerate(ARCH_LAYER_MAP):
                raw_items = stack.get(key) or []
                names = [
                    it.get("name", str(it)) if isinstance(it, dict) else str(it)
                    for it in raw_items
                    if (it.get("name") if isinstance(it, dict) else it)
                ]
                if names:
                    layers.append((label, names[:5], palette[idx % len(palette)]))

        # Inject a client-specific Application Modules layer from extracted modules
        modules = (context.get("module_data") or {}).get("modules") or []
        module_names = [
            str(m.get("name") or m.get("module_name") or m).strip()
            for m in modules[:5]
            if (isinstance(m, dict) and (m.get("name") or m.get("module_name"))) or (isinstance(m, str) and m.strip())
        ]
        if module_names:
            insert_at = min(2, len(layers))
            layers.insert(insert_at, ("Domain Functional Modules", module_names, COLORS["accent"]))

        if not layers:
            domain_key = str(context.get("domain") or (context.get("industry_data") or {}).get("industry") or "").lower()
            for hint, preset in DOMAIN_FALLBACK_LAYERS.items():
                if hint in domain_key or hint in str(context.get("description") or "").lower():
                    return list(preset)
            project_label = str(context.get("project_type") or "Web Application").replace("_", " ").title()
            return [
                ("Client & Interface Layer", [project_label, "Admin Portal", "API Gateway"], COLORS["primary"]),
                ("Core Application Services", ["Business Logic Engine", "Auth & RBAC", "Notifications & Audit"], COLORS["secondary"]),
                ("Data & Persistence Layer", ["Primary Database", "Cache & Job Queue", "Object Storage"], COLORS["accent"]),
                ("Cloud & Observability", ["Container Runtime", "CI/CD Pipeline", "Health & Security Monitor"], COLORS["cyan"]),
            ]

        return layers

    def _generate_architecture_svg(self, tech_stack: dict, context: dict) -> str:
        layers = self._build_architecture_layers(tech_stack, context)
        domain_suffix = self._domain_label(context)
        title = f"System Architecture — {domain_suffix}" if domain_suffix else "System Architecture"

        box_w = 580
        pad = 40
        svg_w = box_w + pad * 2

        blocks = []
        y = 54
        font_size = 9
        for label, items, color in layers:
            sub_w = min((box_w - 24) / max(len(items), 1) - 8, 136)
            sub_w = max(sub_w, 68)
            max_chars = int((sub_w - 10) / (0.58 * font_size))
            wrapped = [self._wrap_text(it, max_chars, max_lines=2) or [it] for it in items]
            max_lines = max(len(w) for w in wrapped)
            sub_h = 20 + max_lines * 11
            container_h = 26 + sub_h + 10
            blocks.append((label, items, wrapped, color, sub_w, sub_h, container_h, y))
            y += container_h + 16
        svg_h = y + 12

        lines = [
            *self._svg_header(svg_w, svg_h),
            f'<rect x="0" y="0" width="{svg_w}" height="{svg_h}" fill="{COLORS["white"]}" rx="8" stroke="{COLORS["grid"]}" stroke-width="1"/>',
            f'<text x="{svg_w / 2}" y="26" font-family="Arial, sans-serif" font-size="15" font-weight="bold" fill="{COLORS["text"]}" text-anchor="middle">{self._escape_xml(title)}</text>',
            f'<text x="{svg_w / 2}" y="42" font-family="Arial, sans-serif" font-size="9.5" fill="{COLORS["muted"]}" text-anchor="middle">Layered reference blueprint aligned to project requirements</text>',
        ]

        for idx, (layer_name, items, wrapped, color, sub_w, sub_h, container_h, by) in enumerate(blocks):
            label_y = by + 16
            sub_y = by + 25

            lines.append(
                f'  <rect x="{pad}" y="{by}" width="{box_w}" height="{container_h}" rx="7" fill="{COLORS["light_bg"]}" stroke="{color}" stroke-width="1.2"/>'
            )
            lines.append(
                f'  <text x="{pad + 12}" y="{label_y}" font-family="Arial, sans-serif" font-size="10.5" font-weight="bold" fill="{color}">{self._escape_xml(layer_name)}</text>'
            )

            total_items_w = len(items) * sub_w + (len(items) - 1) * 8
            sub_start_x = pad + (box_w - total_items_w) / 2
            for j, _ in enumerate(items):
                sx = sub_start_x + j * (sub_w + 8)
                lines.append(f'  <rect x="{sx}" y="{sub_y}" width="{sub_w}" height="{sub_h}" rx="5" fill="{color}"/>')
                text_lines = wrapped[j]
                if len(text_lines) == 1:
                    lines.append(
                        f'  <text x="{sx + sub_w / 2}" y="{sub_y + sub_h / 2 + 3.5}" font-family="Arial, sans-serif" font-size="{font_size}" font-weight="bold" fill="{COLORS["white"]}" text-anchor="middle">{self._escape_xml(text_lines[0])}</text>'
                    )
                else:
                    lines.append(
                        f'  <text x="{sx + sub_w / 2}" y="{sub_y + sub_h / 2 - 2}" font-family="Arial, sans-serif" font-size="{font_size}" font-weight="bold" fill="{COLORS["white"]}" text-anchor="middle">{self._escape_xml(text_lines[0])}</text>'
                    )
                    lines.append(
                        f'  <text x="{sx + sub_w / 2}" y="{sub_y + sub_h / 2 + 9}" font-family="Arial, sans-serif" font-size="{font_size}" font-weight="bold" fill="{COLORS["white"]}" text-anchor="middle">{self._escape_xml(text_lines[1])}</text>'
                    )

            # Vertical tier connector arrow between consecutive architecture layers
            if idx < len(blocks) - 1:
                next_y = blocks[idx + 1][7]
                cx = svg_w / 2
                lines.append(
                    f'  <line x1="{cx}" y1="{by + container_h}" x2="{cx}" y2="{next_y}" stroke="{COLORS["muted"]}" stroke-width="1.5"/>'
                )

        lines.append("</svg>")
        return "\n".join(lines)

    def _generate_mermaid_workflow(self, modules: list, context: dict) -> str:
        if not modules:
            modules = [{"name": "Core Platform"}, {"name": "User Management"}, {"name": "Reporting"}]
        lines = ["flowchart LR"]
        prev = None
        for m in modules[:10]:
            name = m.get("name", "Module") if isinstance(m, dict) else str(m)
            safe = self._sanitize_id(name)
            lines.append(f"    {safe}[{name}]")
            if prev:
                lines.append(f"    {prev} --> {safe}")
            prev = safe
        return "\n".join(lines)

    def _generate_mermaid_timeline(self, phases: list, context: dict) -> str:
        if not phases:
            return "gantt\n    title Project Timeline\n    dateFormat  YYYY-MM-DD\n    axisFormat  %b %d\n    section Phase 1\n    Discovery :p1, 2026-01-01, 2w"
        lines = ["gantt", "    title Project Timeline", "    dateFormat  YYYY-MM-DD", "    axisFormat  %b %d"]
        for cumulative, phase in enumerate(phases):
            weeks = phase.get("duration_weeks", 2)
            lines.append(f"    section Phase {phase.get('phase', cumulative + 1)}")
            if cumulative == 0:
                lines.append(f"    {phase.get('name', 'Phase')} :p{cumulative + 1}, {weeks}w")
            else:
                lines.append(f"    {phase.get('name', 'Phase')} :p{cumulative + 1}, after p{cumulative}, {weeks}w")
        return "\n".join(lines)

    def _escape_xml(self, text: str) -> str:
        return (
            str(text)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
        )
