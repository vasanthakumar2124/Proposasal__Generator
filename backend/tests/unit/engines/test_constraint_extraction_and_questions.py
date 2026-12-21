from unittest.mock import patch

from app.agents.requirement_agent import RequirementAgent
from app.agents.rfp_extraction_agent import deterministic_extract_rfp
from app.engines.constraint_parser import (
    derive_project_scale,
    extract_constraints_from_text,
    parse_budget_constraint,
    parse_core_features_answer,
    parse_timeline_constraint,
)
from app.graph.nodes import business_engines_node
from app.intelligence.gaps import analyze_gaps, enrich_questions_with_gaps
from app.schemas.generation_context import MissingInfoQuestion
from app.services.generation_context_service import analyze_manual, analyze_rfp


class _StubLLM:
    def __init__(self, payload):
        self.payload = payload

    def generate_json(self, prompt, complexity="simple", max_tokens=2048):
        if "REQUIREMENT_ENRICHMENT_TEMPLATE" in prompt or "infer reasonable assumptions" in prompt.lower():
            return {"assumptions": ["Assumption: Menu pricing will be supplied by restaurant staff."]}
        return dict(self.payload)


class TestConstraintParser:
    def test_parses_indian_lakhs_crores_and_skips_emd(self):
        b1 = parse_budget_constraint("food restaurant website with 3 laks budget 2 months timeline")
        assert b1["budget_amount"] == 300_000
        assert b1["budget_currency"] == "INR"
        assert b1["budget_range"] == "low"

        rfb_text = (
            "Earnest Money Deposit (EMD): INR 4,80,000\n"
            "Estimated Contract Value: INR 2,40,00,000 (Rupees Two Crore Forty Lakhs Only)\n"
        )
        b2 = parse_budget_constraint(rfb_text)
        assert b2["budget_amount"] == 24_000_000
        assert b2["budget_currency"] == "INR"
        assert b2["budget_range"] == "premium"

        b3 = parse_budget_constraint("We have a $25,000 budget for an e-commerce portal")
        assert b3["budget_amount"] == 25_000
        assert b3["budget_currency"] == "USD"
        assert b3["budget_range"] == "mid"

    def test_parses_delivery_timeline_and_ignores_om_duration(self):
        t1 = parse_timeline_constraint("food restaurant website with 3 lakhs budget, 2 months timeline")
        assert t1["target_duration_weeks"] == 8
        assert t1["timeline_constraint"] == "urgent"

        t2 = parse_timeline_constraint(
            "36 months O&M support. Total implementation duration is 24 weeks from LoA."
        )
        assert t2["target_duration_weeks"] == 24
        assert t2["timeline_constraint"] == "normal"

    def test_thin_prompt_returns_no_invented_constraints_and_lean_scale(self):
        parsed = extract_constraints_from_text("generate a proposal for food restaurant")
        assert parsed["budget_amount"] is None
        assert parsed["budget_range"] is None
        assert parsed["target_duration_weeks"] is None
        assert parsed["timeline_constraint"] is None
        assert parsed["project_scale"] == "lean"

    def test_derive_scale_and_feature_splitting(self):
        assert derive_project_scale(budget_amount=300_000, budget_currency="INR") == "lean"
        assert derive_project_scale(budget_amount=1_200_000, budget_currency="INR") == "standard"
        assert derive_project_scale(budget_amount=24_000_000, budget_currency="INR") == "enterprise"
        assert parse_core_features_answer("1. Menu Catalog, 2. Online Ordering\n- Table Reservations") == [
            "Menu Catalog",
            "Online Ordering",
            "Table Reservations",
        ]


class TestSmartQuestionsAndGaps:
    def test_thin_prompt_clears_llm_guesses_and_triggers_missing_questions(self):
        llm_guess = {
            "project_name": "Restaurant Website",
            "domain": "hospitality",
            "project_type": "web_app",
            "description": "Restaurant site.",
            "core_features": [],
            "target_audience": "",
            "timeline_constraint": "normal",
            "budget_range": "mid",
        }
        with patch(
            "app.services.generation_context_service.requirement_agent",
            RequirementAgent(_StubLLM(llm_guess)),
        ):
            res = analyze_manual("generate a proposal for food restaurant")

        assert res.requirements["budget_range"] == ""
        assert res.requirements["timeline_constraint"] == ""
        assert res.requirements["project_scale"] == "lean"

        fields = {q.field for q in res.missing_information}
        assert {"budget_range", "timeline_constraint", "core_features"} <= fields

        # Gap enrichment must dedupe budget/budget_range and timeline/timeline_constraint
        merged = enrich_questions_with_gaps(res.missing_information, res.intelligence.gaps)
        merged_fields = [q.field for q in merged]
        assert not ("budget" in merged_fields and "budget_range" in merged_fields)
        assert not ("timeline" in merged_fields and "timeline_constraint" in merged_fields)

    def test_detailed_prompt_suppresses_questions_and_parses_numbers(self):
        llm_ok = {
            "project_name": "Restaurant Portal",
            "domain": "hospitality",
            "project_type": "web_app",
            "description": (
                "Responsive restaurant website featuring digital menu showcase, online food ordering, "
                "table reservation management, and interactive contact location map for local diners."
            ),
            "core_features": ["Menu Showcase", "Online Ordering", "Table Reservations", "Contact & Map"],
            "target_audience": "Local restaurant diners",
            "timeline_constraint": "normal",
            "budget_range": "mid",
        }
        with patch(
            "app.services.generation_context_service.requirement_agent",
            RequirementAgent(_StubLLM(llm_ok)),
        ):
            res = analyze_manual(
                "Food restaurant website with digital menu showcase, online food ordering, "
                "table reservations, and location map with 3 lakhs budget and 2 months timeline."
            )

        assert res.requirements["budget_amount"] == 300_000
        assert res.requirements["budget_currency"] == "INR"
        assert res.requirements["budget_range"] == "low"
        assert res.requirements["target_duration_weeks"] == 8
        assert res.requirements["project_scale"] == "lean"
        assert res.missing_information == []
        assert not any(c.severity == "high" for c in res.conflicts)

    def test_answers_update_parsed_constraints_and_features(self):
        llm_thin = {
            "project_name": "Restaurant Site",
            "domain": "hospitality",
            "project_type": "web_app",
            "description": "Restaurant website.",
            "core_features": [],
            "timeline_constraint": "normal",
            "budget_range": "mid",
        }
        with patch(
            "app.services.generation_context_service.requirement_agent",
            RequirementAgent(_StubLLM(llm_thin)),
        ):
            res = analyze_manual(
                "generate a proposal for food restaurant",
                answers={
                    "budget_range": "3 lakhs",
                    "timeline_constraint": "2 months",
                    "core_features": "Digital Menu, Online Ordering, Table Reservations",
                },
            )

        assert res.requirements["budget_amount"] == 300_000
        assert res.requirements["target_duration_weeks"] == 8
        assert res.requirements["core_features"] == [
            "Digital Menu",
            "Online Ordering",
            "Table Reservations",
        ]
        assert res.requirements["project_scale"] == "lean"

    def test_rfp_extraction_and_analysis_suppress_stated_budget_timeline_questions(self):
        rfp_text = (
            "REQUEST FOR BID (RFB)\n"
            "Client: Directorate of Municipal Administration\n"
            "Estimated Contract Value: INR 2,40,00,000\n"
            "Implementation duration is 24 weeks followed by 36 months O&M.\n"
            "1. The portal shall provide citizen self-service for property tax and billing.\n"
            "2. The system must include grievance redressal with automated SLA alerts.\n"
        )
        extraction = deterministic_extract_rfp(rfp_text, "Municipal Portal RFB")
        assert extraction["budget_amount"] == 24_000_000
        assert extraction["target_duration_weeks"] == 24
        assert extraction["project_scale"] == "enterprise"

        res = analyze_rfp({"_id": "rfp1", "filename": "rfb.pdf", "extraction": extraction, "compliance_matrix": {}}, "proj1")
        q_fields = {q.field for q in res.missing_information}
        assert "budget_range" not in q_fields
        assert "timeline_constraint" not in q_fields
        gap_map = {g.field: g.status for g in res.intelligence.gaps}
        assert "budget" not in gap_map
        assert "timeline" not in gap_map

    def test_business_engines_node_forwards_parsed_constraints(self, monkeypatch):
        captured = {}

        def _fake_run(engine_input):
            captured.update(engine_input)
            return {}

        monkeypatch.setattr("app.graph.nodes.context_builder.run", _fake_run)
        business_engines_node({
            "requirements": {
                "domain": "hospitality",
                "project_type": "web_app",
                "description": "Restaurant website",
                "budget_range": "low",
                "budget_amount": 300_000,
                "budget_currency": "INR",
                "timeline_constraint": "urgent",
                "target_duration_weeks": 8,
                "project_scale": "lean",
            }
        })
        assert captured["budget_amount"] == 300_000
        assert captured["budget_currency"] == "INR"
        assert captured["target_duration_weeks"] == 8
        assert captured["project_scale"] == "lean"
