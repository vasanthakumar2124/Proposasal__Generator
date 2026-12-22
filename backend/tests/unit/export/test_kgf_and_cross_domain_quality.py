"""Cross-domain and K.G.F Restaurant proposal quality regression tests."""

import os
import pytest

from app.agents.requirement_agent import RequirementAgent
from app.agents.rubric_checker import check_cross_section_consistency, check_proposal
from app.agents.writer_agent import _clean_writer_output, _sanitize_grounded_prose
from app.engines.diagram_engine import DiagramEngine
from app.engines.module_engine import ModuleEngine
from app.engines.proposal_context_builder import ProposalContextBuilder
from app.engines.timeline_engine import TimelineEngine
from app.export.normalize import normalize_proposal, scrub_internal_jargon
from app.services.generation_context_service import (
    analyze_manual,
    build_missing_questions,
    detect_domain,
    extract_client_name,
)


class _StubCustomLLM:
    def __init__(self, payload: dict):
        self.payload = payload

    def generate_json(self, *_args, **_kwargs):
        return dict(self.payload)


class TestDomainClassificationAndAlignment:
    def test_restaurant_prompt_detects_hospitality_over_custom(self):
        prompt = (
            "build a proposal for Food restaurant website, the name of the restaurant is "
            "K.G.F Restaurant, budget is 3.5 lakhs and duration is 4 months, I want all modules."
        )
        assert detect_domain(prompt, "custom") == "hospitality"
        assert detect_domain("hotel dining and catering portal", None) == "hospitality"
        assert detect_domain("online store marketplace with product catalog and cart", "custom") == "ecommerce"
        assert detect_domain("B2B multi-tenant SaaS subscription portal", "custom") == "saas"
        assert detect_domain("bespoke internal workflow automation tool", "custom") == "custom"

    def test_requirement_agent_and_analyze_manual_rescue_hospitality(self):
        agent = RequirementAgent(_StubCustomLLM({
            "project_name": "K.G.F Restaurant Website",
            "domain": "custom",
            "project_type": "web_app",
            "description": "Restaurant website with menu, online ordering, reservations, gallery, reviews, offers, and contact.",
            "core_features": [
                "Menu display", "Online ordering", "Reservation system",
                "Contact form", "Gallery", "Reviews/ratings", "Location and hours", "Special offers",
            ],
            "budget_range": "low",
            "budget_amount": 350000,
            "budget_currency": "INR",
            "target_duration_weeks": 16,
        }))
        res = agent.run({
            "raw_client_input": "build a proposal for restaurant website name K.G.F Restaurant budget 3.5 lakhs duration 4 months",
        })
        assert res["requirements"]["domain"] == "hospitality"
        assert res["requirements"]["client_name"] == "K.G.F Restaurant"

    def test_custom_project_tech_alignment_never_says_tailored_for_custom(self):
        ctx = ProposalContextBuilder().run({
            "domain": "custom",
            "project_type": "web_app",
            "description": "Internal workflow automation dashboard for regional branch approvals.",
            "budget_amount": 300_000,
            "currency": "INR",
            "budget_range": "low",
            "project_scale": "lean",
        })
        align = ctx["tech_stack_data"]["alignment"]
        blob = " ".join(align.values()).lower()
        assert "tailored for custom" not in blob


class TestDynamicModuleCoverageAndOrdering:
    def test_all_modules_request_groups_capabilities_and_raises_clarification_on_tight_budget(self):
        prompt = "build a proposal for K.G.F Restaurant website budget 3.5 lakhs 4 months I want all modules present in restaurant websites"
        features = [
            "Menu display", "Online ordering", "Reservation system", "Contact form",
            "Gallery", "Reviews/ratings", "Location and hours", "Special offers/events",
        ]
        mod_res = ModuleEngine().run({
            "domain": "hospitality",
            "project_type": "web_app",
            "client_input": prompt,
            "description": "Restaurant website with all standard modules.",
            "core_features": features,
            "budget_amount": 350_000,
            "budget_currency": "INR",
            "target_duration_weeks": 16,
            "project_scale": "lean",
        })
        assert mod_res["module_count"] == 5
        joined = " ".join(f"{m['name']} {m['description']}" for m in mod_res["modules"]).lower()
        for kw in ("menu", "offer", "reservation", "ordering", "gallery", "review", "contact", "admin"):
            assert kw in joined

        names = [m["name"].lower() for m in mod_res["modules"]]
        assert "menu" in names[0]
        assert any("reservation" in n for n in names[1:3])
        assert any("order" in n for n in names[1:4])

        # Also check clarification question surfaces when 8 features compete with constrained budget
        qs = build_missing_questions({
            "description": "Build a complete K.G.F Restaurant website covering all restaurant modules.",
            "core_features": features,
            "target_duration_weeks": 16,
            "timeline_constraint": "normal",
            "budget_amount": 350_000,
            "budget_currency": "INR",
            "budget_range": "low",
        })
        assert any(q.field == "scope_tradeoff" for q in qs)

    def test_diagram_workflow_orders_hospitality_menu_reservation_ordering_contact(self):
        diag = DiagramEngine()
        unordered = [
            {"name": "Contact & Feedback", "description": "Contact", "workflow_steps": ["Validate form"]},
            {"name": "Online Ordering", "description": "Order", "workflow_steps": ["Process payment"]},
            {"name": "Reservation System", "description": "Reserve", "workflow_steps": ["Check availability"]},
            {"name": "Menu Display", "description": "Menu", "workflow_steps": ["Load items"]},
        ]
        ordered = sorted(unordered, key=lambda m: diag._workflow_stage_rank(m, {"domain": "hospitality"}))
        assert [m["name"] for m in ordered] == [
            "Menu Display",
            "Reservation System",
            "Online Ordering",
            "Contact & Feedback",
        ]
        svg = diag._generate_workflow_svg(unordered, {"domain": "hospitality"})
        assert svg.index("Menu Display") < svg.index("Reservation System") < svg.index("Online Ordering") < svg.index("Contact &amp; Feedback")


class TestTimelineNoFalseAIAndMonthConsistency:
    def test_non_ai_medium_and_large_projects_exclude_aiml_phases(self):
        tl = TimelineEngine()
        res_16 = tl.run({
            "domain": "hospitality",
            "project_type": "web_app",
            "description": "K.G.F Restaurant website with menu, ordering, reservations, and contact.",
            "target_duration_weeks": 16,
            "target_duration_months": 4,
            "module_data": {"modules": [{"name": "Menu Display"}, {"name": "Online Ordering"}]},
        })
        assert res_16["total_duration_weeks"] == 16
        assert res_16["total_duration_months"] == 4
        assert "ai/ml" not in str(res_16).lower()

        res_30 = tl.run({
            "domain": "ecommerce",
            "project_type": "web_app",
            "description": "Multi-vendor ecommerce storefront with catalog, cart, and order portal.",
            "target_duration_weeks": 30,
            "module_data": {"modules": [{"name": "Catalog"}]},
        })
        assert "ai/ml" not in str(res_30).lower()

    def test_explicit_ai_project_includes_aiml_phase_and_short_timeline_keeps_2_5_months(self):
        tl = TimelineEngine()
        ai_res = tl.run({
            "domain": "saas",
            "description": "AI copilot and RAG document assistant platform with analytics.",
            "target_duration_weeks": 20,
            "tech_stack_data": {"technology_stack": {"ai_ml": [{"name": "Gemini / OpenAI / Groq"}]}},
        })
        assert "ai/ml" in str(ai_res).lower()

        short_res = tl.run({
            "domain": "hospitality",
            "description": "Restaurant website in 2.5 months duration.",
            "target_duration_weeks": 10,
            "target_duration_months": 2.5,
        })
        assert short_res["total_duration_weeks"] == 10
        assert short_res["total_duration_months"] == 2.5


class TestClientNameExtractionAndJargonScrubbing:
    def test_client_name_derivation_and_safe_fallbacks(self):
        assert extract_client_name(
            project_name="K.G.F Restaurant Website",
            raw_text="the name of the restaurant is KGF Restaurant",
            vendor_name="abc",
        ) == "KGF Restaurant"
        assert extract_client_name(
            project_name="K.G.F Restaurant Website",
            raw_text="",
            vendor_name="abc",
        ) == "K.G.F Restaurant"
        # Never mistake vendor for client
        assert extract_client_name(
            explicit_client_name="abc",
            project_name="Software Project",
            raw_text="build a custom web portal",
            vendor_name="abc",
        ) == ""

        norm = normalize_proposal({
            "title": "K.G.F Restaurant Website",
            "company_name": "abc",
            "metadata": {"proposal_title": "K.G.F Restaurant Website", "prepared_for": "Client", "prepared_by": "abc", "source": "manual"},
        })
        assert norm["metadata"]["prepared_for"] == "K.G.F Restaurant"

    def test_scrub_internal_jargon_across_nested_writer_output(self):
        raw_text = (
            "Measured by total_effort_hours of 200, monthly_cost of ₹8,750, "
            "five_year_tco of ₹8,75,000, one_time_cost of ₹3,50,000, and total_duration_weeks of 16."
        )
        cleaned = scrub_internal_jargon(raw_text)
        for key in ("total_effort_hours", "monthly_cost", "five_year_tco", "one_time_cost", "total_duration_weeks"):
            assert key not in cleaned
        assert "200" in cleaned and "₹8,750" in cleaned and "₹3,50,000" in cleaned and "16" in cleaned

        nested = normalize_proposal({
            "title": "K.G.F Restaurant Website",
            "client_understanding": {"business_overview": raw_text},
        })
        assert "total_effort_hours" not in nested["client_understanding"]["business_overview"]
        assert "total engineering effort of 200" in nested["client_understanding"]["business_overview"]


class TestCrossSectionGroundingAndDeliverablesPDF:
    def test_writer_sanitizer_and_rubric_catch_unsupported_claims_and_contradictions(self):
        ctx = ProposalContextBuilder().run({
            "domain": "hospitality",
            "project_type": "web_app",
            "description": "K.G.F Restaurant website with ₹3,50,000 budget and 4 months timeline Razorpay UPI.",
            "budget_amount": 350_000,
            "budget_currency": "INR",
            "currency": "INR",
            "budget_range": "low",
            "target_duration_weeks": 16,
            "target_duration_months": 4,
            "project_scale": "lean",
        })
        hostile_draft = {
            "proposed_solution": {"scalability": "Uses Redis-style caching and FastAPI."},
            "terms": {"amc_exclusions": ["Outages excluded from SLA credits."]},
            "conclusion": {
                "summary": "Delivered within total_duration_weeks of 16.",
                "next_steps": ["UAT & Go-Live — Weeks 13-16 with 10 support hours included."],
            },
        }
        sanitized = _sanitize_grounded_prose(_clean_writer_output(hostile_draft, source="manual"), ctx)
        assert "redis" not in sanitized["proposed_solution"]["scalability"].lower()
        assert "sla credits" not in " ".join(sanitized["terms"]["amc_exclusions"]).lower()
        assert "10 support hours included" not in " ".join(sanitized["conclusion"]["next_steps"]).lower()
        assert "total_duration_weeks" not in sanitized["conclusion"]["summary"]

        # Rubric cross-section check catches unsanitized contradictions before export
        issues = check_cross_section_consistency({
            "proposed_solution": {"architecture": "Backed by PostgreSQL and Redis cluster."},
            "terms": {"amc_exclusions": ["Downtime excluded from SLA credits."]},
            "conclusion": {"summary": "Finish by Weeks 1-24.", "next_steps": ["Launch in Weeks 20-24."]},
        }, ctx)
        assert any("Redis" in i for i in issues)
        assert any("SLA service credits" in i for i in issues)
        assert any("beyond timeline" in i for i in issues)

    def test_deliverables_grid_pdf_and_apollo_regression_intact(self):
        from pypdf import PdfReader
        from app.export import export_service

        kgf_ctx = ProposalContextBuilder().run({
            "domain": "hospitality",
            "project_type": "web_app",
            "client_input": "build a proposal for K.G.F Restaurant budget 3.5 lakhs 4 months all modules",
            "description": "K.G.F Restaurant website with menu, online ordering, reservations, gallery, reviews, offers, contact.",
            "core_features": [
                "Menu display", "Online ordering", "Reservation system", "Contact form",
                "Gallery", "Reviews/ratings", "Location and hours", "Special offers",
            ],
            "budget_amount": 350_000,
            "budget_currency": "INR",
            "currency": "INR",
            "budget_range": "low",
            "target_duration_weeks": 16,
            "target_duration_months": 4,
            "project_scale": "lean",
        })
        assert kgf_ctx["industry_data"]["industry"] == "hospitality"
        assert kgf_ctx["pricing_data"]["one_time_cost"] == 350_000
        assert kgf_ctx["sla_data"]["uptime_guarantee"] == "99.5%"

        doc = normalize_proposal({
            "title": "K.G.F Restaurant Website",
            "source": "manual",
            "company_name": "abc",
            "metadata": {"proposal_title": "K.G.F Restaurant Website", "prepared_by": "abc", "source": "manual", "currency": "INR"},
            "about_company": {"who_we_are": "Delivery squad.", "experience": "Hospitality systems.", "why_choose_us": ["Senior pod"]},
            "executive_summary": {"business_overview": "Overview for K.G.F Restaurant."},
            "deliverables": [
                "Requirements specification", "Architecture blueprint", "Tech stack decision",
                "Design system", "All screen mockups", "User flow diagrams",
                "Menu & Offers module", "Table Reservations module", "Online Ordering & UPI checkout",
                "Storefront, Gallery & Reviews", "Admin & Analytics portal", "API documentation",
                "Automated test suite", "Test reports", "Deployment guide", "Live production system",
            ],
            "pricing": kgf_ctx["pricing_data"],
            "sla": kgf_ctx["sla_data"],
            "support": {"recommended_plan": "Basic Support", "hours": "8x5 (Business Hours)"},
            "conclusion": {"summary": "Launched in 16 weeks (4 months).", "next_steps": ["Kickoff Weeks 1-2"]},
        })
        assert doc["metadata"]["prepared_for"] == "K.G.F Restaurant"
        html = export_service.renderers["pdf"].render_html(doc)
        assert "deliverables-grid" in html
        assert "Requirement Alignment" in html or "Prepared For" in html

        if os.name == "nt":
            out_pdf = export_service.export(doc, "pdf")
            reader = PdfReader(out_pdf)
            deliv_pages = [
                idx + 1 for idx, page in enumerate(reader.pages)
                if "10. Deliverables" in (page.extract_text() or "") or "Architecture blueprint" in (page.extract_text() or "")
            ]
            # Compact 2-column grid keeps Deliverables on one page when printed by Chrome
            if len(reader.pages) > 3 and "Table of Contents" in (reader.pages[1].extract_text() or ""):
                assert len(deliv_pages) == 1

    def test_medical_lean_sla_support_amc_client_and_excluded_tech_prose(self):
        from app.engines.sla_engine import SLAEngine
        from app.engines.support_engine import SupportEngine
        from app.agents.context_packager import _extract_canonical_facts
        from app.agents.writer_agent import _sanitize_grounded_prose
        from app.services.generation_context_service import extract_client_name

        # 1. Generic domain title returns "" so cover/footer safely fall back to "Client", not "Medical"
        assert extract_client_name(project_name="Medical Website", raw_text="Build a medical website") == ""

        # 2. 5L INR medical portal: SLAEngine and SupportEngine must agree on 8x5 Basic Support
        ctx = {
            "pricing_data": {"pricing_tier": "standard", "currency": "INR", "one_time_cost": 500_000, "monthly_cost": 12_500, "annual_cost": 650_000, "five_year_tco": 1_250_000},
            "budget_amount": 500_000,
            "currency": "INR",
            "industry_data": {"complexity": "medium", "compliance_requirements": ["HIPAA"]},
            "tech_stack_data": {"technology_stack": {"frontend": [{"name": "React 19"}], "backend": [{"name": "FastAPI"}]}},
        }
        sla = SLAEngine().run(ctx)
        ctx["sla_data"] = sla
        support = SupportEngine().run(ctx)
        assert sla["support_window"] == "8x5 (Business Hours)"
        assert support["recommended_plan"]["hours"] == "8x5 (Business Hours)"
        assert support["recommended_plan"]["name"] == "Basic Support"
        assert "billing/checkout" not in sla["sla_tiers"][0]["description"].lower()

        # 3. Canonical facts separate annual_amc_cost (1.5L) from Year 1 total annual_cost (6.5L)
        facts = _extract_canonical_facts(ctx)
        assert facts["annual_amc_cost"] == 150_000
        assert "1,50,000" in facts["annual_amc_cost_formatted"]

        # 4. Sanitizer removes leaked "excluded technologies" prompt phrasing
        cleaned = _sanitize_grounded_prose(
            {
                "proposed_solution": {"scalability": "Scales cleanly, without requiring excluded technologies such as Redis or Kafka."},
                "terms": {"exclusions": ["AI/ML is explicitly excluded per the excluded technologies list."]},
            },
            ctx,
        )
        assert "excluded technologies" not in cleaned["proposed_solution"]["scalability"].lower()
        assert "excluded technologies" not in cleaned["terms"]["exclusions"][0].lower()
