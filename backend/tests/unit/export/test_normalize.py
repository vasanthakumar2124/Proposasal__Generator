import pytest
from app.export.normalize import normalize_proposal


class TestNormalizeProposal:
    def test_executive_summary_string_is_not_triplicated(self):
        result = normalize_proposal({"executive_summary": "summary text"})
        es = result["executive_summary"]
        assert es["business_overview"] == "summary text"
        assert es["problem_statement"] == ""
        assert es["proposed_solution"] == ""

    def test_project_overview_maps_to_client_understanding(self):
        data = {
            "project_overview": {
                "background": "client background",
                "objectives": ["goal1"],
                "scope": "in scope",
                "out_of_scope": ["out1"],
            }
        }
        result = normalize_proposal(data)
        assert "project_overview" not in result
        assert result["client_understanding"]["business_overview"] == "client background"
        assert result["client_understanding"]["business_goals"] == ["goal1"]
        assert result["requirement_analysis"]["scope"] == "in scope"
        assert result["requirement_analysis"]["out_of_scope"] == ["out1"]

    def test_technical_approach_dead_branch_removed(self):
        data = {
            "technical_approach": {
                "architecture": "microservices",
                "tech_stack": ["Python", "FastAPI"],
                "methodology": "agile",
                "development_phases": [
                    {"phase": "Phase 1", "duration": "2 weeks", "description": "setup"}
                ],
            }
        }
        result = normalize_proposal(data)
        assert "technical_approach" in result
        assert "proposed_solution" not in result
        assert "technology_stack" not in result
        assert "methodology" not in result

    def test_core_features_list_maps_to_module_breakdown(self):
        data = {
            "core_features": [
                {"name": "Auth", "description": "login", "benefit": "secure"},
                {"name": "Payment", "description": "pay", "benefit": "fast"},
            ]
        }
        result = normalize_proposal(data)
        assert result["module_breakdown"][0]["module_name"] == "Auth"
        assert result["module_breakdown"][0]["description"] == "login"
        assert result["module_breakdown"][1]["benefit"] == "fast"

    def test_implementation_plan_maps_to_project_plan(self):
        data = {
            "implementation_plan": {
                "timeline": "12 weeks",
                "milestones": ["M1", "M2"],
                "team": "5 developers",
            }
        }
        result = normalize_proposal(data)
        assert "implementation_plan" not in result
        assert result["project_plan"]["timeline"] == "12 weeks"
        assert result["project_plan"]["milestones"] == ["M1", "M2"]
        assert result["project_plan"]["team"] == "5 developers"

    def test_why_choose_us_maps_to_about_company(self):
        data = {
            "why_choose_us": {
                "expertise": "we know stuff",
                "approach": "agile approach",
                "support": "24/7 support",
            }
        }
        result = normalize_proposal(data)
        assert "why_choose_us" not in result
        assert "about_company" in result
        assert result["about_company"]["why_choose_us"] == [
            "we know stuff", "agile approach", "24/7 support"
        ]

    def test_next_steps_list_appended_to_conclusion(self):
        result = normalize_proposal({"next_steps": ["Sign", "Pay"]})
        assert result["conclusion"]["next_steps"] == ["Sign", "Pay"]

    def test_diagram_data_flattened(self):
        result = normalize_proposal({
            "diagram_data": {
                "workflow_svg": "<svg>workflow</svg>",
                "timeline_svg": "<svg>timeline</svg>",
            }
        })
        assert result["workflow_diagram_svg"] == "<svg>workflow</svg>"
        assert result["timeline_diagram_svg"] == "<svg>timeline</svg>"
        assert "diagram_data" not in result

    def test_unicode_glyph_normalization_removes_black_box_chars(self):
        from app.export.normalize import sanitize_export_text

        raw = {
            "metadata": {
                "proposal_title": "Real\u2011time Traffic\u200b Monitor\u00ad",
                "company_logo": "data:image/png;base64,ABC==",
            },
            "executive_summary": {
                "business_overview": "High\u2011speed 24\u2010hour analytics\ufffd engine\u00a0v1.",
            },
        }
        result = normalize_proposal(raw)
        assert result["metadata"]["proposal_title"] == "Real-time Traffic Monitor"
        assert result["metadata"]["company_logo"] == "data:image/png;base64,ABC=="
        assert result["executive_summary"]["business_overview"] == "High-speed 24-hour analytics engine v1."

        ascii_clean = sanitize_export_text("Phase 1 \u2014 Build \u2192 ₹50,000 \u201ctest\u201d", ascii_safe=True)
        assert "\u2014" not in ascii_clean
        assert "INR 50,000" in ascii_clean
        assert '"test"' in ascii_clean
        assert "->" in ascii_clean

    def test_normalize_scrubs_internal_context_key_leaks(self):
        raw = {
            "executive_summary": {
                "business_overview": "Costs follow pricing_data and the tech_stack_data with roi_data targets.",
            }
        }
        result = normalize_proposal(raw)
        overview = result["executive_summary"]["business_overview"]
        assert "pricing_data" not in overview
        assert "tech_stack_data" not in overview
        assert "roi_data" not in overview
        assert "the recommended technology stack" in overview
        assert "the the" not in overview

    def test_normalize_sanitizes_unicode_hyphens_in_dict_keys(self):
        raw = {
            "pricing": {
                "effort_breakdown": {
                    "Real\u2011Time Telemetry": {"hours": 80, "hourly_rate": 60, "cost": 4800},
                }
            }
        }
        result = normalize_proposal(raw)
        assert "Real-Time Telemetry" in result["pricing"]["effort_breakdown"]
        assert "Real\u2011Time Telemetry" not in result["pricing"]["effort_breakdown"]
