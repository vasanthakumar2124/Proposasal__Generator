from app.agents.context_packager import _extract_canonical_facts
from app.agents.writer_agent import _reconcile_writer_numbers
from app.engines.proposal_context_builder import ProposalContextBuilder
from app.engines.sla_engine import SLAEngine
from app.engines.support_engine import SupportEngine
from app.engines.team_engine import TeamEngine
from app.engines.tech_stack_engine import TechStackEngine
from app.engines.timeline_engine import TimelineEngine


class TestDynamicTimelineEngine:
    def test_two_months_targets_exact_8_weeks(self):
        engine = TimelineEngine()
        res = engine.run({
            "module_data": {"modules": [{"name": f"M{i}"} for i in range(6)]},
            "industry_data": {"complexity": "medium"},
            "target_duration_weeks": 8,
            "project_scale": "lean",
        })
        assert res["project_size"] == "small"
        assert res["phase_count"] == 4
        assert res["total_duration_weeks"] == 8
        assert sum(p["duration_weeks"] for p in res["phases"]) == 8

    def test_24_week_rfb_expands_medium_template_to_24_weeks(self):
        engine = TimelineEngine()
        res = engine.run({
            "module_data": {"modules": [{"name": f"M{i}"} for i in range(7)]},
            "industry_data": {"complexity": "high"},
            "target_duration_weeks": 24,
            "project_scale": "enterprise",
        })
        assert res["project_size"] == "medium"
        assert res["total_duration_weeks"] == 24
        assert sum(p["duration_weeks"] for p in res["phases"]) == 24


class TestDynamicStackTeamSlaSupport:
    def test_lean_restaurant_stack_skips_enterprise_infra_bloat(self):
        engine = TechStackEngine()
        res = engine.run({
            "domain": "hospitality",
            "project_type": "web_app",
            "description": "Food restaurant website with online ordering, real-time table availability, and contact map.",
            "budget_amount": 300_000,
            "budget_currency": "INR",
            "currency": "INR",
            "project_scale": "lean",
        })
        names = {i["name"] for i in res["full_stack"]}
        assert "Terraform" not in names
        assert "Prometheus + Grafana" not in names
        assert "TimescaleDB / PostGIS" not in names
        assert "WebSockets / MQTT Broker" not in names
        assert "Celery" not in names
        assert any("Razorpay" in n for n in names)
        assert any("Managed Cloud Hosting" in n for n in names)

    def test_lean_team_sizes_to_4_person_pod(self):
        engine = TeamEngine()
        res = engine.run({
            "project_scale": "lean",
            "budget_range": "low",
            "pricing_data": {"pricing_tier": "basic"},
            "module_data": {"modules": [{"name": f"M{i}"} for i in range(5)]},
            "timeline_data": {"phases": [{"duration_weeks": 8}]},
        })
        assert res["team_scale"] == "small"
        assert res["team_size"] == 4
        titles = " ".join(res["roles"])
        assert "Solution Architect" not in titles
        assert "Project Manager" not in titles

    def test_lean_sla_and_support_mirror_basic_tier_and_pricing_cost(self):
        sla = SLAEngine().run({"project_scale": "lean", "pricing_data": {"pricing_tier": "basic"}})
        assert sla["uptime_guarantee"] == "99.5%"
        assert "business" in sla["sla_tiers"][0]["response_time"].lower()

        support = SupportEngine().run({
            "pricing_data": {"pricing_tier": "basic", "monthly_cost": 7500, "currency": "INR"},
        })
        assert support["recommended_plan"]["name"] == "Basic Support"
        assert support["recommended_plan"]["monthly_cost"] == 7500
        assert support["recommended_plan"]["currency"] == "INR"


class TestEndToEndContextBuilderAndGrounding:
    def test_end_to_end_3_lakh_2_month_restaurant_proposal_context(self):
        ctx = ProposalContextBuilder().run({
            "domain": "hospitality",
            "project_type": "web_app",
            "description": "Food restaurant website with digital menu, online ordering, table booking, and contact map.",
            "core_features": ["Menu Showcase", "Online Ordering", "Table Reservations", "Contact & Map"],
            "budget_amount": 300_000,
            "budget_currency": "INR",
            "currency": "INR",
            "budget_range": "low",
            "target_duration_weeks": 8,
            "timeline_constraint": "urgent",
            "project_scale": "lean",
        })
        assert ctx["module_data"]["module_count"] == 4
        assert ctx["pricing_data"]["one_time_cost"] == 300_000
        assert ctx["pricing_data"]["monthly_cost"] == 7_500
        assert ctx["timeline_data"]["total_duration_weeks"] == 8
        assert ctx["team_data"]["team_size"] == 4
        assert ctx["sla_data"]["uptime_guarantee"] == "99.5%"
        assert ctx["support_data"]["recommended_plan"]["name"] == "Basic Support"

        facts = _extract_canonical_facts(ctx)
        assert facts["one_time_cost_formatted"] == "\u20b93,00,000"
        assert facts["monthly_cost_formatted"] == "\u20b97,500/month"
        assert facts["timeline_weeks"] == 8

    def test_reconcile_writer_numbers_fixes_ten_x_typo(self):
        draft = {
            "client_understanding": {
                "business_goals": [
                    "Deliver five-year total cost of ownership of ₹8,47,02,000 while capping one-time spend at ₹26,58,000.",
                ]
            },
            "conclusion": {
                "summary": "Total five-year TCO is INR 8,47,02,000 with INR 96,870 monthly maintenance and 22 weeks delivery.",
            },
        }
        bc = {
            "pricing_data": {
                "currency": "INR",
                "one_time_cost": 2_658_000,
                "monthly_cost": 96_870,
                "annual_cost": 3_820_440,
                "five_year_tco": 8_470_200,
            }
        }
        fixed = _reconcile_writer_numbers(draft, bc)
        goal = fixed["client_understanding"]["business_goals"][0]
        summary = fixed["conclusion"]["summary"]
        assert "\u20b984,70,200" in goal
        assert "\u20b98,47,02,000" not in goal
        assert "\u20b926,58,000" in goal
        assert "\u20b984,70,200" in summary
        assert "\u20b996,870" in summary or "INR 96,870" in summary
