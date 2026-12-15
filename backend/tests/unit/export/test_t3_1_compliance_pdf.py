"""T3.1 tests: RFP Compliance Matrix, compliance clauses, and target deadlines in exports."""

from app.export.normalize import normalize_proposal
from app.export.renderers.html_renderer import html_pdf_renderer
from app.export.service import export_service
from app.graph.nodes import finalizer_node


SAMPLE_MATRIX = {
    "rows": [
        {
            "requirement_id": "REQ-1",
            "category": "security",
            "description": "Encrypt PHI at rest and in transit with HIPAA controls",
            "mandatory": True,
            "coverage": "covered",
            "gap": "",
        },
        {
            "requirement_id": "REQ-2",
            "category": "integration",
            "description": "Real-time uplink to satellite telemetry hardware",
            "mandatory": False,
            "coverage": "not_covered",
            "gap": "Custom hardware integration scoped as separate phase",
        },
    ],
    "summary": {"total": 2, "covered": 1, "partial": 0, "not_covered": 1, "coverage_pct": 0.5},
}

SAMPLE_CLAUSES = [
    {"id": "CLAUSE-1", "clause": "Contractor must maintain SOC 2 Type II", "source_section": "Section 4.2"}
]

SAMPLE_DEADLINES = [
    {"name": "Proposal Due", "date": "2026-09-01", "mandatory": True},
    {"name": "Go-Live Target", "date": "2026-12-15", "mandatory": False},
]


class TestRfpComplianceTraceabilityExport:
    def test_finalizer_attaches_compliance_matrix_clauses_and_deadlines(self):
        state = {
            "requirements": {
                "domain": "healthcare",
                "compliance_matrix": SAMPLE_MATRIX,
                "compliance_clauses": SAMPLE_CLAUSES,
                "deadlines": SAMPLE_DEADLINES,
            },
            "proposal_draft": {
                "requirement_analysis": {"functional_requirements": ["Citizen intake portal"]},
            },
            "business_context": {
                "timeline_data": {"phases": [{"name": "Discovery", "duration_weeks": 2, "deliverables": ["Plan"]}]},
            },
            "company_profile": {"company_name": "Apex Health"},
            "rag_context": {},
        }
        fp = finalizer_node(state)["final_proposal"]
        assert fp["requirement_analysis"]["compliance_matrix"]["summary"]["total"] == 2
        assert fp["requirement_analysis"]["compliance_clauses"] == SAMPLE_CLAUSES
        assert fp["timeline"]["rfp_deadlines"] == SAMPLE_DEADLINES

    def test_normalize_promotes_rfp_fields_and_preserves_deadlines(self):
        raw = {
            "title": "Health Portal Proposal",
            "requirements": {
                "compliance_matrix": SAMPLE_MATRIX,
                "compliance_clauses": SAMPLE_CLAUSES,
                "deadlines": SAMPLE_DEADLINES,
            },
            "sections": {
                "requirement_analysis": {"functional_requirements": ["Portal"]},
                "timeline": {"phases": [{"name": "Build", "duration_weeks": 4}], "milestones": ["MVP"]},
            },
        }
        norm = normalize_proposal(raw)
        assert norm["requirement_analysis"]["compliance_matrix"]["summary"]["covered"] == 1
        assert norm["requirement_analysis"]["compliance_clauses"] == SAMPLE_CLAUSES
        assert norm["timeline"]["rfp_deadlines"] == SAMPLE_DEADLINES

    def test_html_pdf_renderer_outputs_compliance_matrix_and_deadlines(self):
        norm = normalize_proposal({
            "title": "Health Portal Proposal",
            "requirements": {
                "compliance_matrix": SAMPLE_MATRIX,
                "compliance_clauses": SAMPLE_CLAUSES,
                "deadlines": SAMPLE_DEADLINES,
            },
            "sections": {
                "executive_summary": {"business_overview": "Overview"},
                "requirement_analysis": {"functional_requirements": ["Citizen portal"]},
                "timeline": {"phases": [{"name": "Build", "duration_weeks": 4}], "milestones": ["MVP"]},
            },
        })
        html = html_pdf_renderer.render_html(norm)
        assert "RFP Requirements Compliance Matrix" in html
        assert "50% direct coverage" in html
        assert "REQ-1" in html
        assert "REQ-2" in html
        assert "Custom hardware integration scoped as separate phase" in html
        assert "Contractor must maintain SOC 2 Type II" in html
        assert "RFP Target Deadlines" in html
        assert "2026-09-01" in html

    def test_non_pdf_renderers_export_compliance_matrix_cleanly(self, tmp_path):
        norm = normalize_proposal({
            "title": "Health Portal Proposal",
            "requirements": {
                "compliance_matrix": SAMPLE_MATRIX,
                "compliance_clauses": SAMPLE_CLAUSES,
                "deadlines": SAMPLE_DEADLINES,
            },
            "sections": {
                "executive_summary": {"business_overview": "Overview"},
                "requirement_analysis": {"functional_requirements": ["Citizen portal"]},
                "timeline": {"phases": [{"name": "Build", "duration_weeks": 4}], "milestones": ["MVP"]},
            },
        })
        for fmt in ("html", "docx", "pptx"):
            out = export_service.export(norm, fmt, str(tmp_path / f"rfp.{fmt}"))
            assert out.endswith(f".{fmt}")
        html_text = (tmp_path / "rfp.html").read_text(encoding="utf-8")
        assert "RFP Requirements Compliance Matrix" in html_text
        assert "RFP Target Deadlines" in html_text
