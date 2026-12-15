"""T3.2 tests: inline SVG diagram placement and deterministic ROI/Risk table exports."""

from app.export.normalize import normalize_proposal
from app.export.renderers.html_renderer import html_pdf_renderer
from app.export.service import export_service
from app.graph.nodes import finalizer_node


class TestInlineDiagramsAndRoiRisk:
    def test_finalizer_merges_roi_and_prioritized_risks(self):
        state = {
            "proposal_draft": {
                "executive_summary": {"business_overview": "Summary"},
                "proposed_solution": {"overview": "Solution overview", "architecture": "Modular API"},
            },
            "business_context": {
                "pricing_data": {"one_time_cost": 40000, "monthly_cost": 1000},
                "roi_data": {
                    "roi_metrics": [
                        {"metric": "Payback Period", "value": "10 months"},
                        {"metric": "1-Year ROI", "value": "120%"},
                    ]
                },
                "risk_data": {
                    "risks": [
                        {"risk": "Low Risk", "impact": "low", "mitigation": "Monitor", "contingency": "Adjust"},
                        {"risk": "HIPAA Breach", "impact": "critical", "mitigation": "Encrypt PHI", "contingency": "Audit"},
                        {"risk": "Scope Creep", "impact": "high", "mitigation": "Sprint bounds", "contingency": "Buffer"},
                    ]
                },
            },
            "company_profile": {"company_name": "Apex"},
            "rag_context": {},
        }
        fp = finalizer_node(state)["final_proposal"]
        assert fp["pricing"]["roi_metrics"][0]["metric"] == "Payback Period"
        risks = fp["proposed_solution"]["risk_mitigation"]
        assert len(risks) == 3
        assert risks[0]["risk"] == "HIPAA Breach"
        assert risks[0]["impact"] == "Critical"
        assert risks[1]["risk"] == "Scope Creep"

    def test_html_pdf_places_diagrams_inline_and_skips_duplicate_appendix(self):
        norm = normalize_proposal({
            "title": "Inline Visual Proposal",
            "business_context": {
                "roi_data": {"roi_metrics": [{"metric": "3-Year ROI", "value": "240%"}]},
                "risk_data": {"risks": [{"risk": "API Failure", "impact": "high", "mitigation": "Circuit breaker", "contingency": "Retry queue"}]},
            },
            "sections": {
                "proposed_solution": {"overview": "Overview", "architecture": "Microservices", "workflow": "Step 1 -> Step 2"},
                "timeline": {"phases": [{"name": "Build", "duration_weeks": 4}], "milestones": ["M1"]},
                "pricing": {"one_time_cost": 25000, "monthly_cost": 500},
                "diagram_data": {
                    "architecture_svg": "<svg data-diag='arch'><rect/></svg>",
                    "workflow_svg": "<svg data-diag='flow'><circle/></svg>",
                    "timeline_svg": "<svg data-diag='time'><line/></svg>",
                },
            },
        })
        html = html_pdf_renderer.render_html(norm)
        sol_idx = html.index('<div id="sec-proposed_solution"')
        time_idx = html.index('<div id="sec-timeline"')
        arch_idx = html.index("data-diag='arch'")
        flow_idx = html.index("data-diag='flow'")
        t_svg_idx = html.index("data-diag='time'")
        assert sol_idx < arch_idx < flow_idx < time_idx < t_svg_idx
        assert '<div id="sec-diagrams"' not in html
        assert "Projected Return on Investment" in html
        assert "3-Year ROI" in html
        assert "Key Risks &amp; Mitigation Plan" in html
        assert "API Failure" in html

    def test_non_pdf_renderers_export_roi_and_risk_tables(self, tmp_path):
        norm = normalize_proposal({
            "title": "Export Parity ROI/Risk",
            "business_context": {
                "roi_data": {"roi_metrics": [{"metric": "Payback Period", "value": "9 months"}]},
                "risk_data": {"risks": [{"risk": "Data Migration", "impact": "high", "mitigation": "Dry runs", "contingency": "Rollback"}]},
            },
            "sections": {
                "proposed_solution": {"overview": "Overview"},
                "pricing": {"one_time_cost": 20000, "monthly_cost": 400},
            },
        })
        for fmt in ("html", "docx", "pptx"):
            out = export_service.export(norm, fmt, str(tmp_path / f"roi.{fmt}"))
            assert out.endswith(f".{fmt}")
        html_text = (tmp_path / "roi.html").read_text(encoding="utf-8")
        assert "Projected Return on Investment" in html_text
        assert "Payback Period" in html_text
        assert "Key Risks &amp; Mitigation Plan" in html_text
        assert "Data Migration" in html_text
