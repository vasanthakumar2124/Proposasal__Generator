"""T9.2 tests: domain-scoped RAG retrieval & anti-leak guards against off-domain chunks."""

import pytest

from app.config.settings import settings


class ConstantEmbed:
    dimensions = 8

    def embed_query(self, _text):
        return [0.5] * 8


class StubRAGAgent:
    def run(self, state):
        return state


@pytest.fixture
def isolated_rag_env(monkeypatch):
    monkeypatch.setattr(settings, "QDRANT_URL", "")
    monkeypatch.setattr(settings, "QDRANT_API_KEY", "")
    from app.rag import qdrant_service

    monkeypatch.setattr("app.rag.service.embedding_service", ConstantEmbed())
    monkeypatch.setattr("app.graph.nodes.rag_agent", StubRAGAgent())

    qdrant_service._client = None
    qdrant_service._initialized = False
    qdrant_service.initialize()
    return qdrant_service


class TestDomainScopedRAG:
    def test_traffic_government_rfp_blocks_edtech_fintech_and_snowflake_chunks(self, isolated_rag_env):
        from app.graph.nodes import rag_node

        state = rag_node({
            "raw_client_input": "Live traffic monitoring with CCTV corridor telemetry and alerts",
            "organization_id": "org-traffic-1",
            "requirements": {
                "domain": "government",
                "description": "Real-time highway traffic monitoring and corridor congestion alerts",
                "project_type": "web_app",
            },
            "rag_context": None,
            "business_context": None,
            "proposal_draft": None,
            "review": None,
            "final_proposal": None,
            "error": None,
        })

        joined_chunks = "\n".join(state["rag_chunks"]).lower()
        joined_cases = "\n".join(state.get("case_study_chunks") or []).lower()

        assert "ferpa" not in joined_chunks
        assert "coppa" not in joined_chunks
        assert "pci dss" not in joined_chunks
        assert "snowflake" not in joined_chunks
        assert "hipaa" not in joined_chunks
        assert "ferpa" not in joined_cases
        assert "corridor" in joined_chunks or "wcag" in joined_chunks
        assert "corridor" in joined_cases

    def test_rag_agent_and_about_company_filter_off_domain_jargon(self):
        from app.agents.rag_agent import RAGAgent
        from app.graph.nodes import _build_about_company

        class LeakyRAGLLM:
            def generate_json(self, *_args, **_kwargs):
                return {
                    "domain_insights": [
                        "EdTech platforms must comply with FERPA/COPPA for student privacy",
                        "Municipal corridor systems enforce open-standards telemetry APIs",
                    ],
                    "technical_insights": ["Use Snowflake warehouse"],
                    "best_practices": ["Run 2-week agile sprints with automated QA"],
                    "relevant_case_studies": ["EdTech analytics upgrade with FERPA"],
                    "key_considerations": ["Monitor intersection latency"],
                }

        agent = RAGAgent(LeakyRAGLLM())
        res = agent.run({
            "rag_chunks": ["Municipal corridor systems enforce open-standards telemetry APIs"],
            "case_study_chunks": [],
            "requirements": {
                "domain": "government",
                "description": "Real-time traffic monitoring platform",
            },
        })
        rag_ctx = res["rag_context"]
        assert all("ferpa" not in x.lower() for x in rag_ctx["domain_insights"])
        assert rag_ctx["technical_insights"] == []
        assert rag_ctx["relevant_case_studies"] == []

        about = _build_about_company({
            "requirements": {"domain": "government", "description": "Real-time traffic monitoring"},
            "rag_context": {
                "domain_insights": ["PCI DSS cardholder tokenization", "WCAG 2.1 public accessibility"],
                "best_practices": ["Automated regression suites"],
            },
            "company_profile": {"company_name": "CivicTech"},
        })
        why_text = "\n".join(about["why_choose_us"]).lower()
        assert "pci dss" not in why_text
        assert "automated regression suites" in why_text
