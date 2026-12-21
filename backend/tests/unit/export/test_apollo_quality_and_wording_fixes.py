import os

import pytest

from app.agents.rag_agent import RAGAgent
from app.agents.writer_agent import _clean_writer_output
from app.engines.proposal_context_builder import ProposalContextBuilder
from app.engines.sla_engine import SLAEngine
from app.engines.support_engine import SupportEngine
from app.engines.tech_stack_engine import TechStackEngine
from app.export.normalize import normalize_proposal
from app.export.renderers.common import build_section_blocks
from app.export.renderers.html_renderer import HTMLPDFRenderer
from app.graph.nodes import _build_about_company, _merge_system_sections, finalizer_node


class TestTechStackWordBoundariesAndLeanBaseline:
    def test_streamlined_does_not_trigger_telemetry_or_streaming(self):
        res = TechStackEngine().run({
            "domain": "healthcare",
            "project_type": "web_app",
            "description": "Streamlined medical billing system with patient invoicing and financial reporting.",
            "budget_amount": 400_000,
            "budget_currency": "INR",
            "currency": "INR",
            "project_scale": "lean",
        })
        names = {item["name"] for item in res["full_stack"]}
        assert "WebSockets / MQTT Broker" not in names
        assert "TimescaleDB / PostGIS" not in names
        assert "Leaflet / Mapbox GL" not in names
        assert "Redis" not in names

    def test_electronic_billing_does_not_trigger_nic_hosting(self):
        res = TechStackEngine().run({
            "domain": "healthcare",
            "project_type": "web_app",
            "description": "Electronic billing and patient payment receipts for a medical practice in INR.",
            "budget_amount": 400_000,
            "budget_currency": "INR",
            "currency": "INR",
            "project_scale": "lean",
        })
        names = {item["name"] for item in res["full_stack"]}
        assert not any("MeghRaj" in n or "NIC" in n for n in names)
        assert "HL7 FHIR R4 API" not in names

    def test_genuine_streaming_and_telemetry_still_selects_realtime_stack(self):
        res = TechStackEngine().run({
            "domain": "logistics",
            "project_type": "web_app",
            "description": "Live GPS telemetry stream and MQTT sensor ingestion for fleet corridors.",
            "project_scale": "enterprise",
        })
        names = {item["name"] for item in res["full_stack"]}
        assert "WebSockets / MQTT Broker" in names
        assert "TimescaleDB / PostGIS" in names
        assert "Leaflet / Mapbox GL" in names

    def test_genuine_geospatial_requirements_still_select_gis_stack(self):
        res = TechStackEngine().run({
            "domain": "government",
            "project_type": "web_app",
            "description": "City road corridor GIS mapping with PostgreSQL PostGIS spatial indexing and Google Maps API.",
        })
        names = {item["name"] for item in res["full_stack"]}
        assert "PostgreSQL + PostGIS" in names
        assert any("Map" in n for n in names)


class TestLeanSLAAndSupportAlignment:
    def test_lean_healthcare_sla_stays_aligned_with_8x5_basic_support(self):
        ctx = ProposalContextBuilder().run({
            "domain": "healthcare",
            "project_type": "web_app",
            "description": "Apollo Medicals lean medical billing website with patient invoicing, claims, payments, and reporting.",
            "core_features": [
                "Patient Invoice Generator",
                "Insurance Claim Processor",
                "Payment Collection Engine",
                "Financial Reporting Dashboard",
            ],
            "budget_amount": 400_000,
            "budget_currency": "INR",
            "currency": "INR",
            "budget_range": "low",
            "target_duration_weeks": 12,
            "project_scale": "lean",
        })
        # Preserve approved Apollo numbers verbatim
        assert ctx["pricing_data"]["one_time_cost"] == 400_000
        assert ctx["pricing_data"]["monthly_cost"] == 10_000
        assert ctx["pricing_data"]["five_year_tco"] == 1_000_000
        assert ctx["timeline_data"]["total_duration_weeks"] == 12
        assert ctx["team_data"]["team_size"] == 4

        sla = ctx["sla_data"]
        support = ctx["support_data"]["recommended_plan"]
        assert sla["uptime_guarantee"] == "99.5%"
        assert sla["commitment_label"] == "Target"
        assert sla["support_window"] == "8x5 (Business Hours)"
        assert "service_credits" not in sla
        assert sla["sla_tiers"][0]["response_time"] == "Within 4 business hours"
        assert sla["sla_tiers"][2]["response_time"] == "Within 1 business day"
        assert support["hours"] == "8x5 (Business Hours)"
        assert "4 business hours" in support["response_time"]
        assert "1 business day" in support["response_time"]

    def test_premium_enterprise_retains_configured_sla_and_credits(self):
        sla = SLAEngine().run({
            "pricing_data": {"pricing_tier": "enterprise"},
            "industry_data": {"complexity": "high", "compliance_requirements": ["HIPAA"]},
            "project_scale": "enterprise",
        })
        assert sla["uptime_guarantee"] == "99.95%"
        assert sla["commitment_label"] == "Guarantee"
        assert sla["sla_tiers"][0]["response_time"] == "30 minutes"
        assert "below_99.9%" in sla["service_credits"]


class TestInputTypeWordingAndAboutCaseStudies:
    def test_rfp_vs_manual_wording_in_writer_and_exports(self):
        manual_draft = _clean_writer_output(
            {
                "executive_summary": {"business_overview": "Scope stated in this RFP requires billing."},
                "terms": {
                    "assumptions": ["Client provides test access."],
                    "declaration": "We comply with this tender.",
                },
                "conclusion": {
                    "summary": "Ready for launch in 12 weeks.",
                    "next_steps": [
                        "Step 1 — Client sponsor, Weeks 1-2: Approve PRD.",
                        "Step 2 — Team lead, Weeks 3-4: Approve mockups.",
                    ],
                },
            },
            source="manual",
        )
        assert "this rfp" not in manual_draft["executive_summary"]["business_overview"].lower()
        assert "declaration" not in manual_draft["terms"]
        assert manual_draft["conclusion"]["next_steps"] == [
            "Client sponsor, Weeks 1-2: Approve PRD.",
            "Team lead, Weeks 3-4: Approve mockups.",
        ]

        manual_prop = normalize_proposal({
            "title": "Apollo Medical Billing",
            "source": "manual",
            "metadata": {"proposal_title": "Apollo Medical Billing", "source": "manual", "currency": "INR"},
            "technology_stack": {
                "frontend": ["React 19", "TypeScript"],
                "alignment": {"frontend": "Responsive web workflows"},
            },
            "sla": {"uptime_guarantee": "99.5%", "commitment_label": "Target"},
            "terms": {"assumptions": ["Fixed scope"], "declaration": "Tender bid attestation"},
            "conclusion": {"summary": "Summary", "next_steps": ["Step 1 — Sign PRD"]},
        })
        assert "declaration" not in manual_prop["terms"]
        assert manual_prop["conclusion"]["next_steps"] == ["Sign PRD"]

        manual_html = HTMLPDFRenderer().render_html(manual_prop)
        assert "Requirement Alignment" in manual_html
        assert "RFP Alignment" not in manual_html
        assert "Bidder Declaration" not in manual_html
        assert "Uptime Target:" in manual_html
        assert "Step 1 —" not in manual_html

        manual_blocks = build_section_blocks("technology_stack", manual_prop["technology_stack"], source="manual")
        assert "Requirement Alignment" in str(manual_blocks)

        rfp_prop = normalize_proposal({
            "title": "Municipal Portal RFB",
            "source": "rfp",
            "metadata": {"proposal_title": "Municipal Portal RFB", "source": "rfp", "currency": "INR"},
            "technology_stack": {
                "frontend": ["React 19"],
                "alignment": {"frontend": "GIS command UI"},
            },
            "terms": {"assumptions": ["RFP freeze"], "declaration": "Full RFP compliance attested."},
        })
        rfp_html = HTMLPDFRenderer().render_html(rfp_prop)
        assert "RFP Alignment" in rfp_html
        assert "Bidder Declaration" in rfp_html

    def test_about_company_does_not_mix_rag_requirements_into_why_choose_us(self):
        about = _build_about_company({
            "requirements": {"domain": "healthcare", "project_type": "web_app", "description": "Medical billing"},
            "company_profile": {},
            "rag_context": {
                "best_practices": [
                    "Design the portal to allow patients to view invoices and pay online.",
                    "Ensure all audit logs capture user actions and timestamps.",
                ],
                "domain_insights": [
                    "Implementing patient self-service portals can reduce call-center volume by up to 45%.",
                ],
            },
        })
        why_blob = " ".join(about["why_choose_us"]).lower()
        assert "design the portal" not in why_blob
        assert "45%" not in why_blob
        assert "ensure all audit logs" not in why_blob

    def test_unverified_case_studies_omitted_and_titles_word_safe(self):
        final_unverified = {}
        _merge_system_sections(
            final_unverified,
            {},
            {
                "requirements": {"domain": "healthcare", "description": "Medical billing"},
                "company_profile": {},
                "has_verified_case_studies": False,
                "rag_context": {
                    "relevant_case_studies": [
                        {"title": "Healthcare portal", "description": "Cut call-center volume 45%"}
                    ]
                },
            },
        )
        assert "case_studies" not in final_unverified

        rag_studies = RAGAgent._case_studies_from_chunks({
            "case_study_chunks": [
                "Healthcare portal rollout: patient self-service reduced support tickets for verified clinics across four regions. Full report attached."
            ],
            "requirements": {"domain": "healthcare", "description": "billing"},
        })
        assert len(rag_studies) == 1
        title = rag_studies[0]["title"]
        assert len(title) <= 72
        assert not title.endswith("redu")  # never mid-word cut


class TestPDFOverflowAndLayout:
    def test_toc_and_conclusion_fit_without_orphan_overflow_pages(self):
        from pypdf import PdfReader
        from app.export import export_service

        para = (
            "Apollo Medicals operates a medical billing workflow requiring automated patient invoicing, "
            "electronic claim status tracking, digital payment reconciliation, and real-time reporting dashboards."
        )
        proposal = normalize_proposal({
            "title": "Apollo Medical Billing",
            "source": "manual",
            "metadata": {
                "proposal_title": "Apollo Medical Billing",
                "prepared_for": "Apollo Medicals",
                "prepared_by": "abc",
                "date": "2026-12-21",
                "version": "1",
                "proposal_id": "PROP-TEST-18",
                "source": "manual",
                "currency": "INR",
            },
            "about_company": {"who_we_are": para, "experience": para, "why_choose_us": ["Senior pod", "Fixed scope"]},
            "executive_summary": {
                "business_overview": para,
                "problem_statement": para,
                "proposed_solution": para,
                "expected_roi": para,
                "business_value": para,
                "key_benefits": [para, para],
            },
            "client_understanding": {
                "business_overview": para,
                "current_challenges": [para, para],
                "pain_points": [para, para],
                "business_goals": [para, para],
                "opportunities": [para, para],
            },
            "proposed_solution": {"overview": para, "architecture": para, "workflow": para},
            "requirement_analysis": {"functional_requirements": [para, para], "non_functional_requirements": [para]},
            "module_breakdown": {
                "standard_modules": [{"module_name": f"Module {i}", "description": para} for i in range(4)],
            },
            "technology_stack": {
                "frontend": ["React 19", "TypeScript"],
                "backend": ["Python 3.12+", "FastAPI"],
                "database": ["PostgreSQL"],
                "alignment": {"frontend": "Clean UI", "backend": "Fast API", "database": "ACID DB"},
                "rationale": para,
            },
            "methodology": {"phases": ["Phase 1 (2w)", "Phase 2 (2w)", "Phase 3 (6w)", "Phase 4 (2w)"]},
            "timeline": {
                "phases": [
                    {"week_range": "Weeks 1-2", "scope": "Discovery", "modules_used": ["Module 1"], "output": "PRD"},
                    {"week_range": "Weeks 3-12", "scope": "Build & QA", "modules_used": ["Module 2"], "output": "MVP"},
                ],
                "milestones": ["Discovery Complete", "Go-Live"],
            },
            "deliverables": ["PRD", "Working MVP", "Live System"],
            "pricing": {
                "currency": "INR",
                "one_time_cost": 400_000,
                "platform_setup_cost": 57_800,
                "monthly_cost": 10_000,
                "annual_cost": 520_000,
                "five_year_tco": 1_000_000,
                "total_effort_hours": 232,
                "effort_breakdown": {f"Module {i}": {"hours": 58, "hourly_rate": 1475, "cost": 85_550} for i in range(4)},
            },
            "sla": {"uptime_guarantee": "99.5%", "commitment_label": "Target"},
            "support": {"recommended_plan": "Basic Support", "hours": "8x5 (Business Hours)"},
            "security": {"authentication": para, "encryption": para},
            "terms": {"assumptions": ["Fixed scope"], "exclusions": ["Hosting pass-through"]},
            "team": [{"role": "Tech Lead", "seniority": "Senior", "allocation": "full_time"}],
            "conclusion": {
                "summary": "This proposal delivers the Apollo Medical Billing platform in 12 weeks for ₹4,00,000.",
                "next_steps": [
                    "Step 1 — Client sponsor, Weeks 1-2: Sign PRD.",
                    "Step 2 — Practice admin, Weeks 3-4: Approve mockups.",
                    "Step 3 — Finance lead, Weeks 5-10: Validate MVP.",
                    "Step 4 — IT ops, Weeks 11-12: Complete UAT.",
                ],
            },
        })
        path = export_service.export(proposal, "pdf")
        assert os.path.exists(path)

        reader = PdfReader(path)
        pages = [page.extract_text() or "" for page in reader.pages]
        assert len(pages) >= 4
        full_text = "\n".join(pages)
        assert "Step 1 —" not in full_text
        # Cover is page 0; TOC is page 1 when HTML/Chrome/WeasyPrint PDF runs
        if "Table of Contents" in pages[1]:
            assert "Conclusion" in pages[1]
            page2_text = pages[2].strip()
            assert not page2_text.startswith("Conclusion\n")
            assert len(page2_text.splitlines()) > 5
            # Final page must hold meaningful Conclusion content (not an isolated orphan line)
            last_text = pages[-1].strip()
            assert len(last_text.splitlines()) >= 4
