"""Step 4: past-wins grounding in the RAG node.

- won proposals belonging to the CURRENT client surface in rag context
- won proposals belonging to OTHER clients in the same org are excluded
  (payload filter on asset_type/client_id/outcome)
- lost/pending proposals are not used as wins
- cross-org collections never leak
"""

import pytest

from app.config.settings import settings


class FakeEmbed:
    dimensions = 8

    def embed_query(self, text):
        return [0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5]


class FakeRAGAgent:
    def run(self, state):
        return state


WON_CLIENT_A = (
    "Acme Maritime portal past win: our 2024 build reduced tug scheduling "
    "conflicts by forty percent using the Meridian dispatch module."
)
WON_CLIENT_B = (
    "Helios Pharma portal past win: our 2023 build automated batch release "
    "records for Helios' regulatory team."
)
LOST_CLIENT_A = (
    "Acme legacy migration past loss: pilot ended without a follow-up award."
)
PENDING_CLIENT_A = "Acme data warehouse pending decision: final proposal submitted."


def _state(org_id, client_id=None):
    return {
        "raw_client_input": "Build a maritime logistics portal for tug scheduling",
        "organization_id": org_id,
        "client_id": client_id,
        "requirements": {
            "domain": "maritime",
            "description": "Maritime logistics portal for tug scheduling",
            "project_type": "web_app",
        },
        "rag_context": None,
        "business_context": None,
        "proposal_draft": None,
        "review": None,
        "final_proposal": None,
        "leak_block_markers": None,
        "error": None,
    }


@pytest.fixture
def rag_env(monkeypatch):
    monkeypatch.setattr(settings, "QDRANT_URL", "")
    monkeypatch.setattr(settings, "QDRANT_API_KEY", "")
    from app.rag.service import embedding_service
    from app.rag import qdrant_service

    monkeypatch.setattr("app.rag.service.embedding_service", FakeEmbed())
    monkeypatch.setattr("app.graph.nodes.rag_agent", FakeRAGAgent())

    qdrant_service._client = None
    qdrant_service._initialized = False
    qdrant_service.initialize()
    return qdrant_service


def _ingest_past_proposal(rag_env, org_id, client_id, outcome, title, content):
    rag_env.insert_document(
        "past_proposals",
        content,
        {
            "asset_type": "past_proposal",
            "proposal_id": f"prop-{title.lower().replace(' ', '-')}",
            "organization_id": org_id,
            "client_id": client_id,
            "title": title,
            "outcome": outcome,
            "source": "auto_ingest",
        },
        org_id=org_id,
    )


class TestPastWinsGrounding:
    def test_won_past_proposal_of_current_client_surfaces(self, rag_env):
        from app.graph.nodes import rag_node

        org_id = "org-a"
        _ingest_past_proposal(rag_env, org_id, "client-a", "won", "Acme Portal", WON_CLIENT_A)

        state = rag_node(_state(org_id, client_id="client-a"))

        assert state["past_proposal_chunks"], "expected won chunk in past_proposal_chunks"
        assert any("Acme Maritime portal past win" in c for c in state["rag_chunks"])

    def test_other_client_won_proposal_never_surfaces(self, rag_env):
        from app.graph.nodes import rag_node

        org_id = "org-a"
        _ingest_past_proposal(rag_env, org_id, "client-b", "won", "Helios Pharma", WON_CLIENT_B)

        state = rag_node(_state(org_id, client_id="client-a"))

        assert state["past_proposal_chunks"] == []
        assert not any("Helios" in c for c in state["rag_chunks"])

    def test_lost_and_pending_proposals_not_used_as_wins(self, rag_env):
        from app.graph.nodes import rag_node

        org_id = "org-a"
        _ingest_past_proposal(rag_env, org_id, "client-a", "lost", "Acme Migration", LOST_CLIENT_A)
        _ingest_past_proposal(rag_env, org_id, "client-a", "pending", "Acme Warehouse", PENDING_CLIENT_A)

        state = rag_node(_state(org_id, client_id="client-a"))

        assert state["past_proposal_chunks"] == []
        assert not any("legacy migration" in c for c in state["rag_chunks"])
        assert not any("data warehouse" in c for c in state["rag_chunks"])

    def test_other_org_collection_never_leaks(self, rag_env):
        from app.graph.nodes import rag_node

        _ingest_past_proposal(rag_env, "org-secret", "client-a", "won", "Secret Portal", WON_CLIENT_A)

        state = rag_node(_state("org-b", client_id="client-a"))

        assert state["past_proposal_chunks"] == []
        assert not any("Acme Maritime portal past win" in c for c in state["rag_chunks"])

    def test_no_client_id_means_no_past_wins(self, rag_env):
        from app.graph.nodes import rag_node

        org_id = "org-a"
        _ingest_past_proposal(rag_env, org_id, "client-a", "won", "Acme Portal", WON_CLIENT_A)

        state = rag_node(_state(org_id))

        assert state["past_proposal_chunks"] == []
        assert not any("Acme Maritime portal past win" in c for c in state["rag_chunks"])
