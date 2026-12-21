"""Regression tests for tender scope separation, pricing transparency, workflow labels, and PDF formatting."""

from app.agents.context_packager import _extract_canonical_facts
from app.agents.rfp_extraction_agent import deterministic_extract_rfp
from app.engines.diagram_engine import DiagramEngine
from app.engines.module_engine import ModuleEngine
from app.engines.pricing_engine import PricingEngine
from app.export.normalize import normalize_proposal
from app.export.renderers.common import build_section_blocks
from app.export.renderers.html_renderer import HTMLPDFRenderer
from app.graph.nodes import _build_about_company


class _FakeBiddingModuleLLM:
    def generate_json(self, prompt, **kwargs):
        return {
            "core_modules": [
                {"name": "Tender Document Management", "description": "Upload tender PDFs from tntenders.gov.in."},
                {"name": "Earnest Money Deposit Tracker", "description": "Compute 1% EMD deposit amount."},
                {"name": "Contract Signing & Archival", "description": "Digitally sign and archive contract."},
            ],
            "advanced_modules": [],
        }


SAMPLE_GOVT_TRAFFIC_RFP = """
TENDER No : Rc.No. Tr.Imp-I/ 113/17664/2025
POLICE DEPARTMENT
1 Tender Notification No. Rc.No. Tr.Imp-I/ 113/17664/2025
2 Name of the item Maintenance of Live Traffic Monitor application for Chennai Traffic Police.
4 Availability of RFP Documents Can be download from www.tntenders.gov.in
7 Earnest Money Deposit Rs. 97,500/- deposited as Earnest Money at 1% of the total cost of the software applications.
9 Last date and time for submission 27.08.2026 up to 12.00 hrs

23. Penalty for delayed service: In a live traffic monitoring application:
- Real-time map view displaying traffic congestion data and CCTV corridor feeds via Google Maps APIs.
- Loss of GPS tracking for traffic officers in critical zones makes real-time monitoring impossible.
- API Timeouts causing temporary delay in geolocation and speed limits must recover automatically.
- Failure in sending a push notification or alert for traffic congestion spikes must be resolved within 24 hours.
- Unauthorized access to sensitive traffic data, officer logs, or historical database reports must be prevented.
"""


def test_deterministic_extract_separates_bidding_rules_from_software_scope():
    res = deterministic_extract_rfp(SAMPLE_GOVT_TRAFFIC_RFP, fallback_title="livetrafficmoniortenderDocument")
    assert res["title"] == "Maintenance of Live Traffic Monitor application for Chennai Traffic Police"
    assert "Traffic Police" in res["client_name"] or "POLICE DEPARTMENT" in res["client_name"]

    req_texts = " ".join(r["description"] for r in res["key_requirements"]).lower()
    assert "map view" in req_texts or "gps" in req_texts or "congestion" in req_texts
    assert "tntenders.gov.in" not in req_texts
    assert "earnest money" not in req_texts
    assert any("earnest money" in c["clause"].lower() or "24 hours" in c["clause"].lower() for c in res["compliance_clauses"])


def test_module_engine_rejects_bidding_hallucination_and_strips_step_prefixes():
    engine = ModuleEngine(_FakeBiddingModuleLLM())
    result = engine.run({
        "project_name": "Maintenance of Live Traffic Monitor application for Chennai Traffic Police",
        "domain": "custom",
        "description": "Live traffic corridor monitoring, map view, Google API feeds, officer GPS tracking, SLA alerts.",
        "core_features": ["Real-time map view", "Officer GPS tracking", "Push notifications"],
        "industry_data": {"industry": "custom"},
    })
    names = [m["name"] for m in result["modules"]]
    assert "Earnest Money Deposit Tracker" not in names
    assert "Live Telemetry & Feed Ingestion" in names

    cleaned = ModuleEngine._validate_modules([
        {
            "name": "Live Corridor Map",
            "description": "Displays live traffic congestion vectors across junctions.",
            "workflow_steps": [
                "Trigger/input step: Poll Google Maps API feed",
                "Processing/validation step: Score congestion severity",
                "Notification/reporting output step: Alert zone officers",
            ],
        }
    ])
    assert cleaned[0]["workflow_steps"] == [
        "Poll Google Maps API feed",
        "Score congestion severity",
        "Alert zone officers",
    ]


def test_workflow_svg_strips_verbose_step_labels():
    svg = DiagramEngine()._generate_workflow_svg(
        [{"name": "Telemetry", "workflow_steps": ["Trigger/input step: Read camera feed"]}],
        {"requirements": {"domain": "custom"}},
    )
    assert "Trigger/input step" not in svg
    assert "Read camera feed" in svg


def test_pricing_engine_platform_plus_effort_equals_one_time_total():
    out = PricingEngine().run({
        "currency": "INR",
        "industry_data": {"complexity": "high"},
        "module_data": {
            "modules": [{"name": f"Module {i}"} for i in range(6)]
        },
        "core_features": ["enterprise", "compliance"],
    })
    assert out["platform_setup_cost"] + out["engineering_effort_cost"] == out["one_time_cost"]


def test_normalize_and_html_pdf_formatting_fixes():
    raw = {
        "title": "Live Traffic Monitor",
        "created_at": "2026-12-18 10:06:02.283000",
        "company_name": "abc",
        "version": 1,
        "requirements": {"client_name": "Chennai Traffic Police"},
        "pricing": {
            "currency": "INR",
            "one_time_cost": 3472000,
            "platform_setup_cost": 2500000,
            "engineering_effort_cost": 972000,
            "monthly_cost": 164580,
            "total_effort_hours": 480,
            "effort_breakdown": {
                "Telemetry Ingestion": {"hours": 80, "hourly_rate": 2025, "cost": 162000}
            },
        },
        "sla": {
            "uptime_guarantee": "99.9%",
            "service_credits": {"below_99.9%": "10% monthly credit"},
        },
        "team": [{"role": "Project Manager", "seniority": "Senior", "allocation": "full_time"}],
        "conclusion": {"summary": "22 weeks delivery.", "next_steps": ["Step 1"]},
    }
    norm = normalize_proposal(raw)
    assert norm["metadata"]["date"] == "2026-12-18"
    html = HTMLPDFRenderer().render_html(norm)

    assert "Chennai Traffic Police" in html
    assert "18 Dec 2026" in html
    assert "Platform Architecture, Core Licensing" in html
    assert "Total One-Time Development Investment" in html
    assert "Below 99.9%" in html
    assert "below_99.9%" not in html
    assert "Full-Time" in html
    assert "full_time" not in html
    assert "break-after: avoid" in html
    assert "display: table-header-group" in html

    sla_blocks = build_section_blocks("sla", norm["sla"])
    team_blocks = build_section_blocks("team", norm["team"])
    pricing_blocks = build_section_blocks("pricing", norm["pricing"])
    assert any("Below 99.9%" in str(b) for b in sla_blocks)
    assert any("Full-Time" in str(b) for b in team_blocks)
    assert any("Platform Architecture" in str(b) for b in pricing_blocks)


def test_render_preview_html_supports_format_money_and_matches_export_formatting():
    from app.render.normalizer import build_render_model
    from app.render.pipeline import render_preview_html

    sections = {
        "pricing": {
            "currency": "INR",
            "one_time_cost": 3796000,
            "platform_setup_cost": 2500000,
            "monthly_cost": 169440,
            "total_effort_hours": 640,
            "effort_breakdown": {
                "Traffic Data Ingestion": {"hours": 80, "hourly_rate": 2025, "cost": 162000}
            },
        },
        "sla": {"uptime_guarantee": "99.9%", "service_credits": {"below_99.9%": "10% monthly credit"}},
        "team": [{"role": "Lead Architect", "seniority": "Lead", "allocation": "full_time"}],
    }
    rm = build_render_model(
        document={"cover": {"date": "2026-12-18"}},
        sections=sections,
        title="Live Traffic Monitor",
        proposal_id="PROP-TEST-1",
    )
    preview = render_preview_html(rm)
    assert "₹37,96,000" in preview
    assert "Total One-Time Development Investment" in preview
    assert "Below 99.9%" in preview
    assert "Full-Time" in preview
    assert "18 Dec 2026" in preview
    assert "color-mix(in srgb" not in preview


def test_about_company_never_repeats_custom_custom():
    about = _build_about_company({
        "requirements": {"domain": "custom", "project_type": "custom", "description": "Traffic monitor"},
        "company_profile": {},
        "rag_context": {},
    })
    assert "custom custom" not in about["who_we_are"].lower()
    assert "custom custom" not in " ".join(about["why_choose_us"]).lower()


def test_canonical_facts_extracts_exact_timeline_cost_and_stack():
    facts = _extract_canonical_facts({
        "timeline_data": {"total_duration_weeks": 22, "total_duration_months": 5.5},
        "pricing_data": {"currency": "INR", "one_time_cost": 3472000, "monthly_cost": 164580},
        "tech_stack_data": {"technology_stack": {"backend": [{"name": "FastAPI"}]}},
    })
    assert facts["timeline_weeks"] == 22
    assert facts["tech_stack"]["backend"] == ["FastAPI"]
    assert facts["one_time_cost"] == 3472000
