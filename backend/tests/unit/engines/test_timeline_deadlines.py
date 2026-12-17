from copy import deepcopy

from app.engines.timeline_engine import PHASE_TEMPLATES, TimelineEngine
from app.graph.nodes import business_engines_node


def _medium_context(**extra):
    base = {
        "module_data": {"modules": [{"name": f"M{i}"} for i in range(6)]},
        "industry_data": {"complexity": "medium"},
    }
    base.update(extra)
    return base


class TestTimelineEngineDeadlineAnchoring:
    def setup_method(self):
        self.engine = TimelineEngine()

    def test_default_timeline_unchanged_without_deadlines(self):
        before = deepcopy(PHASE_TEMPLATES["medium"])
        result = self.engine.run(_medium_context())
        assert result["project_size"] == "medium"
        assert result["total_duration_weeks"] == 22
        assert result["phase_count"] == 6
        assert "rfp_deadlines" not in result
        assert "target_go_live_date" not in result
        assert PHASE_TEMPLATES["medium"] == before

    def test_compresses_schedule_to_fit_target_go_live_deadline(self):
        before = deepcopy(PHASE_TEMPLATES["medium"])
        result = self.engine.run(
            _medium_context(
                reference_date="2026-01-01",
                deadlines=[
                    {"name": "RFP Q&A Deadline", "date": "2026-01-15", "mandatory": True},
                    {"name": "Production Go-Live", "date": "2026-03-26", "mandatory": True},
                ],
            )
        )
        # 2026-01-01 to 2026-03-26 = 84 days = 12 weeks (< 22 default medium weeks)
        assert result["total_duration_weeks"] == 12
        assert result["total_duration_months"] == round(12 / 4.33, 1)
        assert result["phase_count"] == 6
        assert all(p["duration_weeks"] >= 1 for p in result["phases"])
        assert sum(p["duration_weeks"] for p in result["phases"]) == 12
        assert result["target_go_live_date"] == "2026-03-26"
        assert len(result["rfp_deadlines"]) == 2
        assert result["milestones"][-1]["week"] == sum(p["duration_weeks"] for p in result["phases"][:-1])
        # Never mutate PHASE_TEMPLATES in-place
        assert PHASE_TEMPLATES["medium"] == before

    def test_urgent_constraint_compresses_without_explicit_date(self):
        result = self.engine.run(_medium_context(timeline_constraint="urgent"))
        assert result["total_duration_weeks"] < 22
        assert result["total_duration_weeks"] == sum(p["duration_weeks"] for p in result["phases"])
        assert all(p["duration_weeks"] >= 1 for p in result["phases"])

    def test_business_engines_node_forwards_rfp_deadlines(self, monkeypatch):
        captured = {}

        def _fake_run(engine_input):
            captured.update(engine_input)
            return {"timeline_data": {}}

        monkeypatch.setattr("app.graph.nodes.context_builder.run", _fake_run)
        state = {
            "requirements": {
                "domain": "fintech",
                "project_type": "web_app",
                "description": "Payments platform",
                "deadlines": [{"name": "Go-Live", "date": "2026-06-01", "mandatory": True}],
            }
        }
        business_engines_node(state)
        assert captured["deadlines"] == [{"name": "Go-Live", "date": "2026-06-01", "mandatory": True}]

    def test_timeline_enriches_week_range_scope_modules_and_output(self):
        result = self.engine.run({
            "module_data": {
                "modules": [
                    {"name": "Stream Ingest"},
                    {"name": "Alerting"},
                    {"name": "Dashboard"},
                    {"name": "Audit Log"},
                    {"name": "Reporting"},
                ]
            },
            "industry_data": {"complexity": "medium"},
        })
        first = result["phases"][0]
        assert first["week_range"].startswith("Weeks 1-")
        assert first["scope"].startswith("Discovery & Architecture:")
        assert "Stream Ingest" in first["modules_used"]
        assert "Requirements specification" in first["output"]
