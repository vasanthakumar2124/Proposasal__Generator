import json
import logging
from app.engines.base_engine import BaseEngine
from app.engines.constraint_parser import derive_project_scale
from app.llm.prompts import MODULE_SYSTEM_PROMPT, MODULE_EXTRACTION_TEMPLATE

logger = logging.getLogger("proposalcraft.engines.module")

MODULES_BY_INDUSTRY = {
    "healthcare": {
        "core": [
            {"name": "Patient Management", "description": "Centralized patient records, demographics, medical history"},
            {"name": "Appointment Scheduling", "description": "Multi-provider scheduling with reminders"},
            {"name": "EHR/EMR", "description": "Electronic Health Records with HL7 FHIR integration"},
            {"name": "Billing & Claims", "description": "Insurance claim processing, coding, revenue cycle"},
            {"name": "Pharmacy Management", "description": "Prescription management, drug interaction checks"},
            {"name": "Laboratory Information System", "description": "Lab orders, results, integrations"},
        ],
        "advanced": [
            {"name": "Telemedicine Platform", "description": "Virtual consultations, remote monitoring"},
            {"name": "AI Diagnostics", "description": "ML-assisted diagnosis from imaging and lab data"},
            {"name": "Patient Portal", "description": "Self-service appointments, records, payments"},
            {"name": "Population Health", "description": "Analytics, risk stratification, outreach"},
        ],
    },
    "erp": {
        "core": [
            {"name": "Financial Management", "description": "GL, AP, AR, fixed assets, budgeting"},
            {"name": "Supply Chain Management", "description": "Procurement, inventory, warehouse, logistics"},
            {"name": "Production Planning", "description": "MRP, capacity planning, shop floor control"},
            {"name": "Order Management", "description": "Order-to-cash lifecycle, pricing, invoicing"},
            {"name": "HR & Payroll", "description": "Employee master, attendance, payroll processing"},
            {"name": "Business Intelligence", "description": "Reports, dashboards, financial analytics"},
        ],
        "advanced": [
            {"name": "AI Demand Forecasting", "description": "ML-based demand prediction and inventory optimization"},
            {"name": "IoT Integration", "description": "Real-time machine monitoring and predictive maintenance"},
            {"name": "Multi-company Consolidation", "description": "Intercompany transactions, currency consolidation"},
            {"name": "Advanced Analytics", "description": "What-if analysis, scenario planning, profitability"},
        ],
    },
    "crm": {
        "core": [
            {"name": "Contact Management", "description": "360-degree customer view, segmentation"},
            {"name": "Sales Pipeline", "description": "Lead-to-opportunity tracking, forecasting"},
            {"name": "Marketing Automation", "description": "Campaign management, email, lead scoring"},
            {"name": "Customer Support", "description": "Ticketing, knowledge base, SLA management"},
        ],
        "advanced": [
            {"name": "AI Sales Assistant", "description": "Predictive lead scoring, next-best-action recommendations"},
            {"name": "Conversational CRM", "description": "Chat, WhatsApp, social media integration"},
            {"name": "Customer Analytics", "description": "Churn prediction, lifetime value, sentiment analysis"},
            {"name": "CPQ", "description": "Configure-Price-Quote for complex products"},
        ],
    },
    "hrms": {
        "core": [
            {"name": "Employee Database", "description": "Central HR records, documents, compliance"},
            {"name": "Payroll Management", "description": "Salary, deductions, tax filings, compliance"},
            {"name": "Leave & Attendance", "description": "Time tracking, leave policies, calendar"},
            {"name": "Performance Management", "description": "Reviews, OKRs, feedback, goal tracking"},
        ],
        "advanced": [
            {"name": "AI Recruiting", "description": "Resume parsing, candidate matching, automated screening"},
            {"name": "People Analytics", "description": "Turnover analysis, engagement, workforce planning"},
            {"name": "Learning Management", "description": "Course management, certifications, compliance training"},
            {"name": "Employee Self-Service", "description": "Portal for payslips, requests, updates"},
        ],
    },
    "manufacturing": {
        "core": [
            {"name": "Production Scheduling", "description": "Finite capacity scheduling, Gantt charts"},
            {"name": "Quality Management", "description": "Inspection, non-conformance, CAPA"},
            {"name": "Inventory Management", "description": "Multi-warehouse, bin locations, cycle counting"},
            {"name": "Maintenance Management", "description": "Preventive, predictive, work orders"},
        ],
        "advanced": [
            {"name": "Digital Twin", "description": "Real-time virtual replica of production line"},
            {"name": "Predictive Maintenance", "description": "ML-based equipment failure prediction"},
            {"name": "MES Integration", "description": "Manufacturing Execution System connectivity"},
            {"name": "Energy Management", "description": "Energy monitoring, optimization, reporting"},
        ],
    },
    "education": {
        "core": [
            {"name": "Student Information System", "description": "Enrollment, grades, attendance, transcripts"},
            {"name": "Learning Management System", "description": "Course delivery, assessments, collaboration"},
            {"name": "Fee Management", "description": "Tuition, payments, scholarships, financial aid"},
        ],
        "advanced": [
            {"name": "Virtual Classroom", "description": "Live sessions, recording, interactive whiteboard"},
            {"name": "Adaptive Learning", "description": "AI-powered personalized learning paths"},
            {"name": "Alumni Management", "description": "Network, fundraising, events"},
        ],
    },
    "government": {
        "core": [
            {"name": "Citizen Portal", "description": "Service requests, applications, status tracking"},
            {"name": "Document Management", "description": "Records, archiving, version control, compliance"},
            {"name": "Permitting & Licensing", "description": "Application workflow, inspections, renewals"},
            {"name": "Financial Management", "description": "Budgeting, procurement, grant management"},
        ],
        "advanced": [
            {"name": "Open Data Platform", "description": "Public data publishing, APIs, visualization"},
            {"name": "Smart City Integration", "description": "IoT sensors, traffic, utilities monitoring"},
            {"name": "AI Audit System", "description": "Fraud detection, anomaly detection, compliance"},
        ],
    },
    "retail": {
        "core": [
            {"name": "POS System", "description": "Point of sale, billing, returns, exchanges"},
            {"name": "Inventory Management", "description": "Stock tracking, reorder, multi-store"},
            {"name": "Order Management", "description": "Omnichannel orders, fulfillment, returns"},
            {"name": "Customer Loyalty", "description": "Loyalty programs, points, rewards"},
        ],
        "advanced": [
            {"name": "Personalization Engine", "description": "AI-driven product recommendations"},
            {"name": "Supply Chain Analytics", "description": "Demand forecasting, vendor performance"},
            {"name": "E-commerce Platform", "description": "Online store, cart, payment, shipping"},
            {"name": "Visual Merchandising", "description": "Planograms, shelf analytics, layout"},
        ],
    },
    "logistics": {
        "core": [
            {"name": "Fleet Management", "description": "Vehicle tracking, maintenance, fuel"},
            {"name": "Warehouse Management", "description": "Receiving, putaway, picking, shipping"},
            {"name": "Route Optimization", "description": "AI-powered route planning and optimization"},
            {"name": "Shipment Tracking", "description": "Real-time tracking, ETA, notifications"},
        ],
        "advanced": [
            {"name": "Last Mile Delivery", "description": "Driver app, customer notifications, proof of delivery"},
            {"name": "Freight Management", "description": "Rate management, carrier selection, documentation"},
            {"name": "Warehouse Automation", "description": "Robotics integration, automated sorting"},
        ],
    },
    "construction": {
        "core": [
            {"name": "Project Management", "description": "Scheduling, budgeting, resource allocation"},
            {"name": "BIM Integration", "description": "Building Information Modeling collaboration"},
            {"name": "Estimating & Bidding", "description": "Cost estimation, bid management, takeoffs"},
            {"name": "Field Operations", "description": "Daily reports, inspections, punch lists"},
        ],
        "advanced": [
            {"name": "Drone Survey", "description": "Aerial mapping, progress tracking, volume calculation"},
            {"name": "Safety Management", "description": "Incident reporting, training, compliance"},
            {"name": "Subcontractor Management", "description": "Contracts, payments, performance tracking"},
        ],
    },
    "finance": {
        "core": [
            {"name": "Core Banking", "description": "Accounts, transactions, interest, statements"},
            {"name": "Loan Management", "description": "Origination, underwriting, servicing, collections"},
            {"name": "Payment Processing", "description": "ACH, wire, card, real-time payments"},
            {"name": "Compliance & Reporting", "description": "Regulatory reporting, AML screening, audit"},
        ],
        "advanced": [
            {"name": "Fraud Detection", "description": "ML-based transaction monitoring and alerting"},
            {"name": "Risk Management", "description": "Credit risk, market risk, operational risk"},
            {"name": "Digital Banking", "description": "Mobile app, online banking, open banking APIs"},
            {"name": "Wealth Management", "description": "Portfolio management, advisory, robo-advisor"},
        ],
    },
    "hospitality": {
        "core": [
            {
                "name": "Menu & Offers Management",
                "description": "Categorized digital menu with dietary tags, seasonal promotions, special offers, and live item availability CMS",
                "workflow_steps": ["Load menu & special offers", "Filter dietary & category tags", "Serve live pricing"],
            },
            {
                "name": "Table Reservations",
                "description": "Real-time table slot checks, party-size capacity assignment, and automated booking confirmations",
                "workflow_steps": ["Check slot capacity", "Reserve dining table", "Send guest confirmation"],
            },
            {
                "name": "Online Ordering & Payments",
                "description": "Cart management, tax calculation, Razorpay/UPI payment checkout, and kitchen/delivery order notifications",
                "workflow_steps": ["Validate cart & taxes", "Process Razorpay/UPI payment", "Notify kitchen & delivery"],
            },
            {
                "name": "Storefront, Gallery, Reviews & Contact",
                "description": "Mobile-first gallery showcase, verified customer reviews widget, location map/hours, and inquiry feedback form",
                "workflow_steps": ["Showcase gallery & location", "Capture reviews & inquiries", "Route staff notifications"],
            },
        ],
        "advanced": [
            {
                "name": "Admin & Basic Analytics",
                "description": "Role-scoped restaurant staff portal for menu/offers CRUD, booking calendar, and daily sales summaries",
                "workflow_steps": ["Authenticate staff roles", "Update menu & bookings", "Review daily metrics"],
            },
            {
                "name": "Inventory & Stock Sync",
                "description": "Ingredient stock deduction on confirmed orders and automatic unavailable-item flagging",
                "workflow_steps": ["Deduct order stock", "Check threshold alerts", "Hide sold-out items"],
            },
            {
                "name": "Loyalty & CRM Campaigns",
                "description": "Repeat-diner reward points, coupon redemption tracking, and SMS/email festival campaigns",
                "workflow_steps": ["Track diner visits", "Apply promo coupons", "Trigger campaign alerts"],
            },
        ],
    },
}


class ModuleEngine(BaseEngine):
    name = "module"

    def __init__(self, llm=None):
        self.llm = llm

    def run(self, context: dict) -> dict:
        scale = self._resolve_scale(context)
        raw_modules = self._generate_modules(context, scale=scale)
        modules = self._scope_modules(raw_modules, context, scale=scale)
        industry = self._resolve_industry(context)
        modules["core"] = self._order_domain_modules(modules.get("core", []), industry=industry)
        modules["advanced"] = self._order_domain_modules(modules.get("advanced", []), industry=industry)
        used_llm = self.llm is not None and bool((context.get("description") or "").strip())
        all_modules = modules.get("core", []) + modules.get("advanced", [])
        return {
            "modules": all_modules,
            "core_modules": modules.get("core", []),
            "advanced_modules": modules.get("advanced", []),
            "optional_modules": modules.get("optional", []),
            "grouped_capabilities": modules.get("grouped_capabilities", []),
            "scope_coverage_mode": modules.get("scope_coverage_mode", "standard"),
            "module_count": len(all_modules),
            "module_source": "llm" if used_llm else "lookup",
            **({"project_scale": scale} if scale else {}),
        }

    @staticmethod
    def _resolve_scale(context: dict) -> str:
        explicit = str(context.get("project_scale") or "").strip().lower()
        if explicit in ("lean", "standard", "enterprise"):
            return explicit
        has_constraint = any(
            context.get(k) not in (None, "", 0)
            for k in ("budget_amount", "target_duration_weeks", "budget_range")
        )
        if not has_constraint:
            return ""
        reqs = context.get("requirements", {}) or {}
        return derive_project_scale(
            budget_amount=context.get("budget_amount"),
            budget_currency=context.get("budget_currency") or context.get("currency"),
            budget_range=context.get("budget_range"),
            target_duration_weeks=context.get("target_duration_weeks"),
            core_features=context.get("core_features") or reqs.get("core_features") or [],
            domain=str(context.get("domain") or reqs.get("domain") or "custom"),
        )

    @staticmethod
    def _resolve_industry(context: dict) -> str:
        reqs = context.get("requirements", {}) or {}
        return str(
            (context.get("industry_data") or {}).get("industry")
            or reqs.get("domain")
            or context.get("domain")
            or "custom"
        ).lower().strip()

    @staticmethod
    def _wants_all_modules(context: dict) -> bool:
        reqs = context.get("requirements", {}) or {}
        blob = " ".join([
            str(context.get("client_input") or reqs.get("client_input") or ""),
            str(context.get("description") or reqs.get("description") or ""),
        ]).lower()
        features = context.get("core_features") or reqs.get("core_features") or []
        return bool(
            len(features) >= 6
            or any(
                cue in blob
                for cue in ("all modules", "all the modules", "all module", "every module", "present in restaurant")
            )
        )

    @staticmethod
    def _order_domain_modules(modules: list[dict], *, industry: str) -> list[dict]:
        """Order modules in natural customer/user journey sequence for hospitality domains."""
        if not modules:
            return []
        has_hospitality = industry == "hospitality" or any(
            any(k in str(m.get("name", "")).lower() for k in ("menu", "reservation", "dining", "restaurant"))
            for m in modules
            if isinstance(m, dict)
        )
        if not has_hospitality:
            return list(modules)

        def _hosp_rank(m: dict) -> int:
            name = str(m.get("name") or "").lower()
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

        return sorted(modules, key=_hosp_rank)

    @staticmethod
    def _consolidate_requested_capabilities(
        core: list[dict],
        overflow: list[dict],
        requested_features: list[str],
    ) -> tuple[list[dict], list[dict], list[str]]:
        """Fold explicitly requested features (e.g. gallery, reviews, location, offers)
        into cohesive core modules so tight budgets do not silently omit requested scope."""
        covered_blob = " ".join(
            f"{m.get('name', '')} {m.get('description', '')}"
            for m in core
            if isinstance(m, dict)
        ).lower()
        remaining: list[str] = []
        for feat in requested_features:
            f_clean = str(feat or "").strip()
            if not f_clean:
                continue
            tokens = [t for t in f_clean.lower().replace("/", " ").split() if len(t) >= 4]
            if not tokens or not any(t in covered_blob for t in tokens):
                remaining.append(f_clean)

        grouped_notes: list[str] = []
        if remaining and core:
            # Attach storefront/gallery/reviews/location items to storefront/contact module, else last core module.
            storefront_idx = next(
                (
                    idx for idx, m in enumerate(core)
                    if any(k in str(m.get("name", "")).lower() for k in ("storefront", "contact", "feedback", "portal", "gallery", "ui"))
                ),
                len(core) - 1,
            )
            offers_idx = next(
                (
                    idx for idx, m in enumerate(core)
                    if any(k in str(m.get("name", "")).lower() for k in ("menu", "catalog", "ordering", "operations", "platform"))
                ),
                0,
            )
            offer_items = [r for r in remaining if any(k in r.lower() for k in ("offer", "promo", "event", "discount", "loyalty"))]
            storefront_items = [r for r in remaining if r not in offer_items]
            if offer_items:
                mod = dict(core[offers_idx])
                extra = "; ".join(offer_items)
                if extra.lower() not in str(mod.get("description", "")).lower():
                    mod["description"] = f"{str(mod.get('description', '')).rstrip('.')}. Includes {extra}."
                core[offers_idx] = mod
                grouped_notes.extend(offer_items)
            if storefront_items:
                mod = dict(core[storefront_idx])
                extra = "; ".join(storefront_items)
                if extra.lower() not in str(mod.get("description", "")).lower():
                    mod["description"] = f"{str(mod.get('description', '')).rstrip('.')}. Includes {extra}."
                core[storefront_idx] = mod
                grouped_notes.extend(storefront_items)

        return core, overflow, grouped_notes

    @staticmethod
    def _scope_modules(modules: dict, context: dict, scale: str) -> dict:
        core = list(modules.get("core") or [])
        advanced = list(modules.get("advanced") or [])
        optional = list(modules.get("optional") or [])
        reqs = context.get("requirements", {}) or {}
        requested_features = list(context.get("core_features") or reqs.get("core_features") or [])
        wants_all = ModuleEngine._wants_all_modules(context)

        if scale == "lean":
            budget_amt = context.get("budget_amount")
            currency = str(context.get("budget_currency") or context.get("currency") or "INR").upper()
            tight = (
                (budget_amt is not None and ((currency == "INR" and budget_amt <= 400_000) or (currency == "USD" and budget_amt <= 8_000)))
                or (context.get("target_duration_weeks") is not None and int(context["target_duration_weeks"]) <= 8)
            )
            # When the user explicitly requests "all modules" or 6+ features, allow up to 5 cohesive
            # grouped modules (promoting admin/reporting from advanced if needed) and fold secondary
            # capabilities into them instead of silently dropping to 4.
            pool = core + advanced
            max_core = 5 if wants_all else (4 if tight else 5)
            core = pool[:max_core] if wants_all else core[:max_core]
            overflow = pool[max_core:] if wants_all else (core[max_core:] + advanced)
            # Re-compute overflow cleanly when non-wants_all sliced core above
            if not wants_all:
                raw_core = list(modules.get("core") or [])
                overflow = raw_core[max_core:] + advanced
            advanced = []
            core, overflow, grouped = ModuleEngine._consolidate_requested_capabilities(
                core, overflow, requested_features
            )
            optional = overflow[:4]
            return {
                "core": core,
                "advanced": advanced,
                "optional": optional,
                "grouped_capabilities": grouped,
                "scope_coverage_mode": "all_grouped" if wants_all and not optional else ("grouped_with_phase2" if wants_all else "lean"),
            }
        elif scale == "standard":
            overflow = core[6:] + advanced[2:]
            core = core[:6]
            advanced = advanced[:2]
            optional = overflow[:4]
        return {"core": core, "advanced": advanced, "optional": optional, "grouped_capabilities": [], "scope_coverage_mode": "standard"}

    def _generate_modules(self, context: dict, scale: str = "") -> dict:
        reqs = context.get("requirements", {}) or {}
        industry = str(
            (context.get("industry_data") or {}).get("industry")
            or reqs.get("domain")
            or context.get("domain")
            or "custom"
        ).lower()
        search_blob = " ".join([
            str(reqs.get("project_name") or reqs.get("title") or context.get("project_name") or ""),
            str(reqs.get("description") or context.get("description") or context.get("project_domain_description") or ""),
            str(reqs.get("client_input") or context.get("client_input") or ""),
            " ".join(str(f) for f in (reqs.get("core_features") or context.get("core_features") or [])),
        ]).lower()

        traffic_preset = {
            "core": [
                {
                    "name": "Live Telemetry & Feed Ingestion",
                    "description": "Real-time ingestion from CCTV, ANPR, GPS, and corridor sensors",
                    "workflow_steps": ["Ingest camera & probe feeds", "Validate packet timestamps", "Publish live stream events"],
                },
                {
                    "name": "Traffic State & Congestion Engine",
                    "description": "Corridor speed aggregation, queue detection, and incident scoring",
                    "workflow_steps": ["Compute corridor speeds", "Detect congestion spikes", "Rank incident severity"],
                },
                {
                    "name": "Command Center Live Map",
                    "description": "GIS live corridor view with camera overlays and alert triage",
                    "workflow_steps": ["Render live GIS corridors", "Inspect camera streams", "Dispatch alert advisories"],
                },
                {
                    "name": "Role-Based Access & Security",
                    "description": "Officer/operator RBAC, SSO, and immutable audit logs",
                    "workflow_steps": ["Authenticate control operators", "Enforce zone permissions", "Record compliance audit trail"],
                },
            ],
            "advanced": [
                {
                    "name": "Automated SLA & Uptime Monitor",
                    "description": "24/7 health checks, camera downtime alerts, and SLA reporting",
                    "workflow_steps": ["Poll node health checks", "Escalate offline cameras", "Export monthly SLA logs"],
                },
                {
                    "name": "Historical Analytics & Reports",
                    "description": "Peak-hour trend forecasting and executive department exports",
                    "workflow_steps": ["Aggregate corridor history", "Generate compliance digests", "Export tender KPI packs"],
                },
            ],
        }
        rich_custom_preset = {
            "core": [
                {
                    "name": "Portal & Intake Workspace",
                    "description": "Unified client onboarding, role-based access, and request capture",
                    "workflow_steps": ["Authenticate authorized users", "Capture & validate inputs", "Route tasks to queue"],
                },
                {
                    "name": "Core Operations Engine",
                    "description": "Automated business workflows, validation rules, and status tracking",
                    "workflow_steps": ["Execute domain business rules", "Track milestone SLAs", "Trigger automated alerts"],
                },
                {
                    "name": "External API & Data Bridge",
                    "description": "Resilient connectors, webhooks, and scheduled data synchronization",
                    "workflow_steps": ["Sync external data feeds", "Transform & normalize records", "Retry failed deliveries"],
                },
                {
                    "name": "Governance & Audit Trail",
                    "description": "Encrypted data storage, compliance policies, and audit logs",
                    "workflow_steps": ["Enforce RBAC & encryption", "Capture immutable audit events", "Verify policy compliance"],
                },
            ],
            "advanced": [
                {
                    "name": "Executive Analytics & SLA Reports",
                    "description": "Operational KPIs, anomaly detection, and exportable compliance reports",
                    "workflow_steps": ["Monitor live KPI metrics", "Export scheduled reports", "Forecast capacity needs"],
                },
            ],
        }

        if any(k in search_blob for k in ("traffic", "corridor", "cctv", "anpr", "police", "monitor", "signal", "surveillance")):
            fallback = traffic_preset
        elif any(k in search_blob for k in ("restaurant", "cafe", "dining", "food order", "menu item", "table reservation", "hospitality")):
            fallback = MODULES_BY_INDUSTRY["hospitality"]
        else:
            fallback = MODULES_BY_INDUSTRY.get(industry, MODULES_BY_INDUSTRY.get("custom", rich_custom_preset))

        if self.llm is None:
            return fallback

        description = (context.get("description") or "").strip()
        if not description:
            return fallback

        try:
            scale_note = ""
            if scale == "lean":
                scale_note = (
                    "\nScale constraint: This is a LEAN MVP project"
                    f" (budget={context.get('budget_amount') or context.get('budget_range') or 'low'},"
                    f" target_weeks={context.get('target_duration_weeks') or 8})."
                    " Return ONLY 3-5 essential core_modules and 0-2 nice-to-have advanced_modules."
                )
            elif scale == "standard":
                scale_note = (
                    "\nScale constraint: This is a STANDARD mid-sized engagement."
                    " Return 4-6 core_modules and 1-2 advanced_modules."
                )
            prompt = f"{MODULE_SYSTEM_PROMPT}\n\n{MODULE_EXTRACTION_TEMPLATE.format(
                domain=context.get("domain", "custom"),
                project_type=context.get("project_type", "custom"),
                project_domain_description=context.get("project_domain_description") or description,
                description=description,
                core_features=json.dumps(context.get("core_features", []))[:1500],
            )}{scale_note}"
            result = self.llm.generate_json(prompt, complexity="simple", max_tokens=2048)
            if "_parse_error" in result:
                logger.warning("Module LLM parse error, using lookup fallback")
                return fallback

            core = self._validate_modules(result.get("core_modules"))
            advanced = self._validate_modules(result.get("advanced_modules"))
            if not core:
                logger.warning("Module LLM returned no valid core modules, using lookup fallback")
                return fallback

            # Guard against tender-bidding hallucinations (e.g., turning EMD or
            # e-tender portal rules into software modules for a monitoring app).
            bidding_mod_words = ("earnest money", "emd ", "tender document", "contract signing", "bid submission")
            if not any(k in search_blob for k in ("e-procurement portal", "tendering software", "bid management platform")):
                off_topic_count = sum(1 for m in core if any(bw in m["name"].lower() for bw in bidding_mod_words))
                if off_topic_count >= max(2, len(core) // 2):
                    logger.warning("Module LLM produced bidding-admin modules (%d/%d); using domain preset", off_topic_count, len(core))
                    return fallback

            return {"core": core[:8], "advanced": advanced[:6]}
        except Exception as e:
            logger.warning("Module LLM call failed (%s), using lookup fallback", e)
            return fallback

    @staticmethod
    def _validate_modules(items) -> list:
        if not isinstance(items, list):
            return []
        seen = set()
        valid = []
        for item in items:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name", "")).strip()
            description = str(item.get("description", "")).strip()
            if not name or len(name) < 2 or len(description) < 10:
                continue
            key = name.lower()
            if key in seen:
                continue
            seen.add(key)
            entry = {"name": name, "description": description}
            raw_steps = item.get("workflow_steps")
            if isinstance(raw_steps, list):
                import re
                steps = []
                for s in raw_steps:
                    if not isinstance(s, str):
                        continue
                    cleaned_step = re.sub(
                        r"^(?:trigger/input step|processing/validation step|notification/reporting(?: output)? step)\s*:\s*",
                        "",
                        s.strip(),
                        flags=re.I,
                    ).strip()
                    if len(cleaned_step) >= 5:
                        steps.append(cleaned_step)
                steps = steps[:4]
                if steps:
                    entry["workflow_steps"] = steps
            valid.append(entry)
        return valid
