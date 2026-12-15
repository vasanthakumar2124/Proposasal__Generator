"""T2.2 tests: deterministic about_company builder and RFP requirement passthrough."""

from app.agents.requirement_agent import RequirementAgent
from app.agents.rubric_checker import check_generic_phrases, check_section_density
from app.graph.nodes import _build_about_company, finalizer_node
from app.services.rfp_service import rfp_extraction_to_requirements


class _NoCallLLM:
    def __init__(self):
        self.calls = 0

    def generate_json(self, *args, **kwargs):
        self.calls += 1
        raise AssertionError("LLM should not be called")


class TestDeterministicAboutCompany:
    def test_about_company_uses_company_profile_without_llm(self):
        state = {
            "requirements": {"domain": "fintech", "project_type": "saas_platform"},
            "company_profile": {
                "company_name": "Apex Systems",
                "tagline": "Engineering that ships",
                "description": "We build regulated financial platforms.",
                "years_experience": 12,
                "project_count": 85,
                "team_size": 45,
                "services": ["Custom Software", "Cloud Architecture"],
                "specializations": ["Payments", "Compliance"],
                "technologies": ["Python", "FastAPI", "React", "PostgreSQL"],
                "certifications": ["SOC 2 Type II", "ISO 27001"],
                "key_clients": ["Metro Bank", "FinLedger"],
                "industries_served": ["Fintech", "Healthcare"],
            },
            "rag_context": {"best_practices": ["Automated regression suites before every release."]},
        }
        about = _build_about_company(state)
        text = f"{about['who_we_are']} {about['experience']} {' '.join(about['why_choose_us'])}"
        assert "Apex Systems" in text
        assert "12+ years" in text
        assert "85+ delivered client engagements" in text
        assert "SOC 2 Type II" in text
        assert "Metro Bank" in text
        assert check_section_density({"about_company": about}) == []
        assert check_generic_phrases({"about_company": about}) == []

    def test_about_company_without_profile_still_passes_density_and_rubric(self):
        state = {
            "requirements": {"domain": "healthcare", "project_type": "web_app"},
            "company_profile": None,
            "rag_context": {},
        }
        about = _build_about_company(state)
        assert check_section_density({"about_company": about}) == []
        assert check_generic_phrases({"about_company": about}) == []

    def test_finalizer_builds_about_company_without_llm_call(self, monkeypatch):
        from app.graph import nodes

        no_llm = _NoCallLLM()
        monkeypatch.setattr(nodes, "llm_client", no_llm)
        state = {
            "requirements": {"domain": "custom", "project_type": "web_app", "description": ""},
            "proposal_draft": {"executive_summary": "Draft"},
            "business_context": {},
            "company_profile": {"company_name": "BrightLabs"},
            "rag_context": {},
        }
        fp = finalizer_node(state)["final_proposal"]
        assert "BrightLabs" in fp["about_company"]["who_we_are"]
        assert no_llm.calls == 0


class TestRfpExtractionPassthrough:
    def test_rfp_extraction_skips_requirement_agent_llm_call(self):
        extraction = {
            "title": "State Health Portal RFP",
            "client_name": "Dept of Health",
            "deadlines": [{"name": "Proposal Due", "date": "2026-09-01", "mandatory": True}],
            "key_requirements": [
                {"id": "REQ-1", "category": "security", "description": "Encrypt all PHI at rest and in transit with audit trails", "mandatory": True},
                {"id": "REQ-2", "category": "functional", "description": "Citizen portal with role-based access and intake workflows", "mandatory": True},
            ],
            "compliance_clauses": [{"id": "C-1", "clause": "Maintain HIPAA and SOC 2 Type II compliance"}],
            "submission_notes": ["Max 50 pages"],
        }
        normalized = rfp_extraction_to_requirements(
            extraction, domain="healthcare", project_type="web_app", client_input="Build citizen portal"
        )
        no_llm = _NoCallLLM()
        agent = RequirementAgent(no_llm)
        out = agent.run({
            "raw_client_input": "Build citizen portal",
            "normalized_requirements": normalized,
        })
        assert no_llm.calls == 0
        reqs = out["requirements"]
        assert reqs["project_name"] == "State Health Portal RFP"
        assert reqs["domain"] == "healthcare"
        assert len(reqs["core_features"]) == 2
        assert reqs["deadlines"] == extraction["deadlines"]
        assert reqs["compliance_clauses"] == extraction["compliance_clauses"]
