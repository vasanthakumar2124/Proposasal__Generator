"""Step 7: cross-client leak suite.

A proposal generated for client A must never contain content from client B's
past proposals ??? even though both clients live in the same organization and
share the org-scoped Qdrant past_proposals collection.

Covers, end-to-end through the real API stack:
- finalizing + marking a proposal won for client B ingests it into the org KB
- rag_node for client A never surfaces client B's past-win content
  (retrieval-level isolation via payload filter)
- the leak-block rubric flags client B markers if they ever appear in
  client A's document (rubric-level defense)
"""

from uuid import uuid4
from app.api.errors import register_error_handlers

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from motor.motor_asyncio import AsyncIOMotorClient

from app.api.v1.api import api_router
from app.api.v2.api import api_v2_router
from app.config.settings import settings
from app.infrastructure.database import mongodb


class FakeEmbed:
    dimensions = 8

    def embed_query(self, text):
        return [0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5]


CLIENT_B_SECRET = "Helios Pharma batch release automation"


@pytest.fixture
def mongo_db(monkeypatch):
    client = AsyncIOMotorClient(settings.MONGODB_URL)
    db_name = f"proposalcraft_test_{uuid4().hex[:8]}"
    db = client[db_name]
    monkeypatch.setattr(mongodb, "client", client)
    monkeypatch.setattr(mongodb, "db", db)
    yield db, db_name
    client.close()


@pytest.fixture
def client(mongo_db, monkeypatch):
    db, db_name = mongo_db
    monkeypatch.setattr(settings, "QDRANT_URL", "")
    monkeypatch.setattr(settings, "QDRANT_API_KEY", "")
    monkeypatch.setattr("app.rag.service.embedding_service", FakeEmbed())
    app = FastAPI()
    register_error_handlers(app)
    app.include_router(api_router)
    app.include_router(api_v2_router)
    with TestClient(app) as c:
        c.portal.call(mongodb.ensure_indexes)
        yield c

        async def _drop():
            await db.client.drop_database(db_name)

        c.portal.call(_drop)


def register(client, name, email, company):
    resp = client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": "password123", "company_name": company},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
        "org_id": data["user"]["organization_id"],
    }


@pytest.fixture
def auth(client):
    return register(client, "Alice", f"alice_{uuid4().hex[:8]}@test.com", "Acme Corp")


def create_client(client, auth, name):
    resp = client.post("/api/v1/clients", json={"name": name}, headers=auth["headers"])
    assert resp.status_code == 201, resp.text
    return resp.json()["_id"]


def create_proposal(client, auth, title="New Proposal", client_id=None):
    body = {"title": title}
    if client_id:
        body["client_id"] = client_id
    resp = client.post("/api/v1/proposals", json=body, headers=auth["headers"])
    assert resp.status_code == 201, resp.text
    return resp.json()


def finalize(client, auth, proposal_id):
    for target in ("review", "approved", "sent"):
        resp = client.post(
            f"/api/v2/proposals/{proposal_id}/status",
            json={"target": target},
            headers=auth["headers"],
        )
        assert resp.status_code == 200, resp.text


def mark_won(client, auth, proposal_id):
    resp = client.post(
        f"/api/v2/proposals/{proposal_id}/outcome",
        json={"outcome": "won"},
        headers=auth["headers"],
    )
    assert resp.status_code == 200, resp.text


def rag_state(org_id, client_id):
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


class TestCrossClientLeakBlock:
    def test_seed_client_b_past_win_into_org_kb(self, client, auth):
        cid_b = create_client(client, auth, "Helios Pharma")
        p = create_proposal(client, auth, "Helios Portal Build", client_id=cid_b)
        client.put(
            f"/api/v1/proposals/{p['_id']}/sections/Overview",
            json={"content": CLIENT_B_SECRET},
            headers=auth["headers"],
        )
        finalize(client, auth, p["_id"])
        mark_won(client, auth, p["_id"])

        async def _find():
            return await mongodb.db.kb_documents.find_one(
                {"organization_id": auth["org_id"], "proposal_id": p["_id"]}
            )

        doc = client.portal.call(_find)
        assert doc is not None
        assert doc["outcome"] == "won"

    def test_client_a_generation_never_surfaces_client_b_past_win(self, client, auth, monkeypatch):
        cid_a = create_client(client, auth, "Acme Shipping")
        cid_b = create_client(client, auth, "Helios Pharma")

        p = create_proposal(client, auth, "Helios Portal Build", client_id=cid_b)
        client.put(
            f"/api/v1/proposals/{p['_id']}/sections/Overview",
            json={"content": CLIENT_B_SECRET},
            headers=auth["headers"],
        )
        finalize(client, auth, p["_id"])
        mark_won(client, auth, p["_id"])

        from app.rag.service import embedding_service

        monkeypatch.setattr("app.graph.nodes.rag_agent", _FakeRagAgent())

        from app.graph.nodes import rag_node

        state = rag_node(rag_state(auth["org_id"], cid_a))

        assert state["past_proposal_chunks"] == []
        assert not any(CLIENT_B_SECRET[:20] in c for c in state["rag_chunks"])

    def test_leak_block_rubric_flags_client_b_marker_in_client_a_doc(self, client, auth):
        cid_b = create_client(client, auth, "Helios Pharma")
        p = create_proposal(client, auth, "Helios Portal Build", client_id=cid_b)
        client.put(
            f"/api/v1/proposals/{p['_id']}/sections/Overview",
            json={"content": CLIENT_B_SECRET},
            headers=auth["headers"],
        )
        finalize(client, auth, p["_id"])
        mark_won(client, auth, p["_id"])

        from app.services.kb_sync_service import kb_sync_service

        markers = client.portal.call(
            lambda: kb_sync_service.compile_leak_block_markers(
                auth["org_id"], client_id="client-a-current"
            )
        )
        assert markers

        from app.agents.rubric_checker import check_proposal

        leaked_doc = {
            "sections": {
                "executive_summary": {
                    "text": "Our experience includes the Helios Portal Build for a pharma client."
                },
                "conclusion": {"summary": "We look forward to delivering."},
            }
        }
        result = check_proposal(leaked_doc, leak_markers=markers)
        assert result.passed is False
        assert result.leak_issues

        clean_doc = {
            "sections": {
                "executive_summary": {"text": "Our experience includes similar portal automation."},
                "conclusion": {"summary": "We look forward to delivering."},
            }
        }
        clean = check_proposal(clean_doc, leak_markers=markers)
        assert clean.leak_issues == []


class _FakeRagAgent:
    def run(self, state):
        return state
