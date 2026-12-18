"""Regression tests for T11.2 + T12.3: CompanyProfile hourly_rates wiring, ModuleEngine workflow_steps,
SLA AMC inclusions/exclusions, Timeline exit criteria, KPI strip, and Chromium Page X of Y shim.
"""

from app.engines.diagram_engine import DiagramEngine
from app.engines.module_engine import ModuleEngine
from app.engines.pricing_engine import PricingEngine
from app.engines.sla_engine import SLAEngine
from app.engines.timeline_engine import TimelineEngine
from app.export.renderers.html_renderer import html_pdf_renderer
from app.export.renderers.pdf_fallback import _inject_chromium_print_shim
from app.graph.nodes import _merge_engine_sections, business_engines_node


class WorkflowLLM:
    def generate_json(self, prompt, complexity="simple", max_tokens=2048):
        return {
            "core_modules": [
                {
                    "name": "Live Corridor Ingestion",
                    "description": "Collects live segment speeds and congestion feeds from map APIs cleanly.",
                    "workflow_steps": [
                        "Poll corridor tiers",
                        "Normalize travel time deltas",
                        "Emit congestion breach alert",
                    ],
                }
            ],
            "advanced_modules": [],
        }


def test_company_hourly_rates_propagate_through_business_engines_node():
    state = {
        "requirements": {
            "domain": "government",
            "project_type": "web_app",
            "description": "Traffic monitoring platform in INR.",
            "core_features": ["Live map"],
        },
        "company_profile": {
            "hourly_rates": {"backend_dev": 3200, "frontend_dev": 2400},
        },
    }
    out = business_engines_node(state)
    pricing = out["business_context"]["pricing_data"]
    assert pricing["currency"] == "INR"
    assert pricing["hourly_rates"]["backend_dev"] == 3200
    assert pricing["hourly_rates"]["frontend_dev"] == 2400

    # Also verify direct PricingEngine override
    direct = PricingEngine().run({
        "currency": "INR",
        "hourly_rates": {"backend_dev": 4000, "frontend_dev": 4000, "project_manager": 4000, "solution_architect": 4000},
        "module_data": {"modules": [{"name": "Core Portal"}]},
        "industry_data": {"complexity": "medium"},
    })
    assert direct["effort_breakdown"]["Core Portal"]["hourly_rate"] == 4000


def test_module_workflow_steps_flow_into_diagram_and_html():
    mod_res = ModuleEngine(llm=WorkflowLLM()).run({
        "domain": "government",
        "project_type": "web_app",
        "description": "Live traffic corridor monitoring.",
        "core_features": ["Live map"],
    })
    assert mod_res["modules"][0]["workflow_steps"][0] == "Poll corridor tiers"

    final = {}
    _merge_engine_sections(final, {"module_data": mod_res})
    assert final["module_breakdown"]["standard_modules"][0]["workflow_steps"][0] == "Poll corridor tiers"

    diagrams = DiagramEngine().run({"module_data": mod_res, "domain": "government"})
    assert "Poll corridor tiers" in diagrams["workflow_svg"]

    sla = SLAEngine().run({"industry_data": {"complexity": "high", "compliance_requirements": ["ISO 27001"]}})
    assert sla["sla_tiers"][0]["severity"] == "P1 — Critical"
    assert len(sla["amc_covered"]) >= 3
    assert len(sla["amc_excluded"]) >= 3

    timeline = TimelineEngine().run({"module_data": mod_res, "industry_data": {"complexity": "medium"}})
    assert timeline["phases"][0]["exit_criterion"]

    html = html_pdf_renderer.render_html({
        "title": "Traffic Proposal",
        "metadata": {"proposal_title": "Traffic Proposal", "currency": "INR"},
        "executive_summary": {
            "kpi_highlights": ["99.95% | Uptime Target", "12 Months | AMC Coverage"],
            "business_overview": "Corridor monitoring overview.",
        },
        "proposed_solution": {
            "overview": "Platform vision.",
            "operational_optimization": "Tiered polling saves API quota.",
        },
        "module_breakdown": final["module_breakdown"],
        "timeline": timeline,
        "sla": sla,
        "terms": {
            "amc_inclusions": ["Bug fixes", "Security patches"],
            "amc_exclusions": ["Third-party map API billing"],
            "declaration": "We hereby confirm strict compliance with all tender clauses.",
        },
    })
    assert "kpi-strip" in html
    assert "Uptime Target" in html
    assert "Operational &amp; Cost Optimization" in html
    assert "Poll corridor tiers" in html
    assert "Exit Criterion" in html
    assert "Annual Maintenance Contract (AMC) Scope" in html
    assert "Bidder Declaration" in html

    shimmed = _inject_chromium_print_shim("<html><head><meta name=\"proposal-company\" content=\"Acme\"></head><body></body></html>")
    assert "counter(page)" in shimmed
    assert "counter(pages)" in shimmed
