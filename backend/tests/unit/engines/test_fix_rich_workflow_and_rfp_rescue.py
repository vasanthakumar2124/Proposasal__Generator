"""Regression tests for RFP fallback rescue, rich ModuleEngine presets, and directional workflow SVGs."""

from app.agents.rfp_extraction_agent import deterministic_extract_rfp
from app.engines.diagram_engine import DiagramEngine
from app.engines.module_engine import ModuleEngine
from app.services.rfp_service import rfp_extraction_to_requirements


class _FakeLLM:
    def __init__(self, result):
        self.result = result

    def generate_json(self, prompt, **kwargs):
        return self.result


SAMPLE_TRAFFIC_TENDER = """
POLICE DEPARTMENT - CHENNAI TRAFFIC WING
TENDER No: Rc.No. Tr.Imp-I/113/17664/2025
Name of Work: Comprehensive Maintenance of Live Traffic Monitor Application and Command Center

1. The vendor shall ingest real-time CCTV camera feeds, ANPR alerts, and GPS probe telemetry across 250 arterial junctions.
2. The traffic engine must compute live corridor congestion indexes and surface automated incident alerts to command center operators.
3. Role-based access control and immutable audit trail logging shall be enforced for all police operators and administrators.
4. Automated 24/7 SLA health monitoring must track camera uptime >= 99.5% and escalate offline feeds within 5 minutes.
5. Historical traffic analytics dashboard and scheduled tender KPI exports must support monthly review meetings.
EMD Rs. 2,50,000/- and CERT-In security audit compliance mandatory.
Submission closing date: 25-09-2026
"""


def test_deterministic_extract_rfp_rescues_tender_details():
    extracted = deterministic_extract_rfp(SAMPLE_TRAFFIC_TENDER, fallback_title="livetrafficmoniortenderDocument")
    assert "Police Department" in extracted["client_name"] or "POLICE DEPARTMENT" in extracted["client_name"]
    assert "Live Traffic Monitor" in extracted["title"]
    assert len(extracted["key_requirements"]) >= 5
    assert len(extracted["compliance_clauses"]) >= 1
    assert len(extracted["deadlines"]) == 1


def test_rfp_extraction_to_requirements_rescues_empty_fallback_when_raw_text_present():
    empty_fallback = {
        "title": "livetrafficmoniortenderDocument",
        "client_name": "",
        "deadlines": [],
        "key_requirements": [],
        "compliance_clauses": [],
        "submission_notes": [],
        "_fallback": True,
    }
    reqs = rfp_extraction_to_requirements(
        empty_fallback,
        domain="custom",
        raw_text=SAMPLE_TRAFFIC_TENDER,
    )
    assert len(reqs["core_features"]) >= 5
    assert "Live Traffic Monitor" in reqs["project_name"]
    assert "CCTV" in reqs["description"] or "congestion" in reqs["description"].lower()


def test_module_engine_never_collapses_to_two_generic_modules_on_llm_fallback():
    engine = ModuleEngine(_FakeLLM({"_parse_error": "timeout"}))
    ctx = {
        "project_name": "Comprehensive Maintenance of Live Traffic Monitor Application",
        "domain": "custom",
        "description": "Live traffic corridor monitoring using CCTV, ANPR, police command center dashboard, and SLA uptime alerting.",
        "core_features": ["CCTV ingestion", "Congestion alerts", "SLA uptime monitor"],
        "industry_data": {"industry": "custom"},
    }
    result = engine.run(ctx)

    core = result.get("core_modules", [])
    advanced = result.get("advanced_modules", [])
    all_mods = core + advanced
    names = [m["name"] for m in all_mods]

    assert len(all_mods) >= 5
    assert names != ["User Management", "Analytics Dashboard"]
    assert all(m.get("workflow_steps") for m in all_mods)


def test_module_engine_custom_non_traffic_fallback_is_also_multi_stage():
    engine = ModuleEngine(_FakeLLM({"core_modules": [], "advanced_modules": []}))
    ctx = {
        "project_name": "Enterprise Procurement Suite",
        "domain": "custom",
        "description": "Vendor portal and requisition approvals.",
        "core_features": ["Vendor onboarding", "Approval workflow"],
        "industry_data": {"industry": "custom"},
    }
    result = engine.run(ctx)

    all_mods = result.get("core_modules", []) + result.get("advanced_modules", [])
    assert len(all_mods) >= 5


def test_workflow_svg_renders_directional_arrows_and_workflow_steps():
    engine = DiagramEngine()
    modules = [
        {"name": "Live Telemetry Ingestion", "workflow_steps": ["Ingest CCTV feeds", "Validate timestamps", "Publish stream"]},
        {"name": "Traffic State Engine", "workflow_steps": ["Compute corridor speeds", "Detect spikes"]},
        {"name": "Command Center Map", "workflow_steps": ["Render GIS corridors", "Dispatch alerts"]},
        {"name": "Officer RBAC", "workflow_steps": ["Enforce permissions", "Log actions"]},
        {"name": "SLA Health Monitor", "workflow_steps": ["Poll uptime", "Escalate offline nodes"]},
        {"name": "Historical Analytics", "workflow_steps": ["Aggregate trends", "Export reports"]},
    ]
    svg = engine._generate_workflow_svg(modules, {"requirements": {"domain": "custom", "title": "Traffic Monitor"}})

    assert '<marker id="wf-arrow"' in svg
    assert 'marker-end="url(#wf-arrow)"' in svg
    assert "Ingest CCTV feeds" in svg
    assert "SLA Health Monitor" in svg
    assert "across 6 core solution modules" in svg


def test_workflow_svg_orders_stages_and_prevents_ellipsis_clipping():
    engine = DiagramEngine()
    modules = [
        {"name": "Traffic Data Ingestion", "workflow_steps": ["Ingest live sensor feeds", "Validate & process events", "Update database & alerts"]},
        {"name": "Map API Integration", "workflow_steps": ["Authenticate API keys", "Request map tiles & layers", "Cache & serve to dashboard"]},
        {"name": "Real-time Dashboard", "workflow_steps": ["Fetch latest traffic updates", "Render map layers cleanly", "Refresh view every minute"]},
        {"name": "Alert & Penalty Engine", "workflow_steps": ["Monitor data latency", "Detect anomaly spikes", "Log penalty & notify team"]},
        {"name": "Maintenance Scheduler", "workflow_steps": ["Plan maintenance windows", "Execute automated checks", "Report status to admin"]},
        {"name": "User & Role Management", "workflow_steps": ["Authenticate user accounts", "Assign role permissions", "Audit access logs"]},
        {"name": "SLA Monitoring", "workflow_steps": ["Poll uptime & latency metrics", "Correlate anomaly events", "Trigger SLA escalations"]},
        {"name": "Incident Management", "workflow_steps": ["Capture incident details", "Assign resolution owner", "Update status & notify"]},
    ]
    svg = engine._generate_workflow_svg(modules, {"requirements": {"domain": "custom"}})

    assert "..." not in svg
    assert svg.index("User &amp; Role Management") < svg.index("Traffic Data Ingestion")
    assert svg.index("Traffic Data Ingestion") < svg.index("SLA Monitoring")
    assert svg.index("Incident Management") < svg.index("Maintenance Scheduler")
