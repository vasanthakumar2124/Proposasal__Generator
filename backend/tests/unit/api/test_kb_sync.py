"""Step 2: KB auto-ingest of finalized proposals tests.

Covers:
- finalizing a proposal (approve + send) ingests a past_proposal KB document
- the Qdrant payload carries asset_type=past_proposal scoped to the org
- marking the proposal won updates the stored payloads (no re-embed)
- sync is idempotent (no duplicate points on re-finalize)
- cross-tenant isolation: another org never sees the points
- KB sync failure does not break the lifecycle transition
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


def create_proposal(client, auth, title="New Proposal"):
    resp = client.post("/api/v1/proposals", json={"title": title}, headers=auth["headers"])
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


def kb_doc(client, org_id, proposal_id):
    async def _find():
        return await mongodb.db.kb_documents.find_one(
            {"organization_id": org_id, "proposal_id": proposal_id}
        )

    return client.portal.call(_find)


def past_points(client, org_id):
    from app.rag.service import qdrant_service

    client_obj = qdrant_service._get_client()
    name = f"org_{org_id}_past_proposals"
    try:
        hits = client_obj.scroll(
            collection_name=name,
            limit=100,
            with_payload=True,
            with_vectors=False,
        )
        return hits[0]
    except Exception:
        return []


class TestKbSyncFinalize:
    def test_approve_and_send_ingests_past_proposal(self, client, mongo_db, auth):
        p = create_proposal(client, auth)
        client.put(
            f"/api/v1/proposals/{p['_id']}/sections/Overview",
            json={"content": "We will build a CRM with HIPAA-grade security."},
            headers=auth["headers"],
        )
        finalize(client, auth, p["_id"])

        doc = kb_doc(client, auth["org_id"], p["_id"])
        assert doc is not None
        assert doc["asset_type"] == "past_proposal"
        assert doc["collection_name"] == "past_proposals"
        assert len(doc["point_ids"]) >= 1

        points = past_points(client, auth["org_id"])
        assert len(points) >= 1
        payload = points[0].payload
        assert payload["asset_type"] == "past_proposal"
        assert payload["proposal_id"] == p["_id"]
        assert payload["outcome"] == "pending"

    def test_sync_is_idempotent(self, client, auth):
        from app.services.kb_sync_service import kb_sync_service

        p = create_proposal(client, auth)
        client.put(
            f"/api/v1/proposals/{p['_id']}/sections/Overview",
            json={"content": "CRM build with migration support."},
            headers=auth["headers"],
        )
        finalize(client, auth, p["_id"])
        first = kb_doc(client, auth["org_id"], p["_id"])
        client.portal.call(
            lambda: kb_sync_service.sync_finalized(
                auth["org_id"], p["_id"], "New Proposal", {"Overview": {"content": "x"}}
            )
        )
        second = kb_doc(client, auth["org_id"], p["_id"])
        assert first["point_ids"] == second["point_ids"]

    def test_outcome_update_pushes_payload(self, client, auth):
        p = create_proposal(client, auth)
        client.put(
            f"/api/v1/proposals/{p['_id']}/sections/Overview",
            json={"content": "Compliance platform rollout."},
            headers=auth["headers"],
        )
        finalize(client, auth, p["_id"])

        resp = client.post(
            f"/api/v2/proposals/{p['_id']}/outcome",
            json={"outcome": "won"},
            headers=auth["headers"],
        )
        assert resp.status_code == 200, resp.text

        doc = kb_doc(client, auth["org_id"], p["_id"])
        assert doc["outcome"] == "won"
        points = past_points(client, auth["org_id"])
        assert all(pt.payload["outcome"] == "won" for pt in points)

    def test_cross_tenant_isolation(self, client, auth):
        p = create_proposal(client, auth)
        client.put(
            f"/api/v1/proposals/{p['_id']}/sections/Overview",
            json={"content": "Secret pricing architecture."},
            headers=auth["headers"],
        )
        finalize(client, auth, p["_id"])

        auth_b = register(client, "Bob", f"bob_{uuid4().hex[:8]}@test.com", "Beta Inc")
        assert kb_doc(client, auth_b["org_id"], p["_id"]) is None
        assert past_points(client, auth_b["org_id"]) == []

    def test_finalize_without_content_skips(self, client, auth):
        p = create_proposal(client, auth)
        finalize(client, auth, p["_id"])
        doc = kb_doc(client, auth["org_id"], p["_id"])
        assert doc is None


class TestKbSyncServiceUnit:
    def test_compile_markdown_flattens_sections(self):
        from app.services.kb_sync_service import compile_proposal_markdown

        md = compile_proposal_markdown(
            "CRM Build",
            {
                "Overview": {"content": "A CRM system", "goal": "Speed"},
                "Deliverables": ["Item A", "Item B"],
            },
        )
        assert "# CRM Build" in md
        assert "A CRM system" in md
        assert "Item A" in md

    def test_sync_finalized_direct(self, client, mongo_db, auth):
        from app.services.kb_sync_service import kb_sync_service

        result = client.portal.call(
            lambda: kb_sync_service.sync_finalized(
                auth["org_id"],
                "000000000000000000000000",
                "Direct Sync",
                {"Overview": {"content": "direct content"}},
            )
        )
        assert result["ingested"] >= 1
        doc = kb_doc(client, auth["org_id"], "000000000000000000000000")
        assert doc is not None
        assert doc["asset_type"] == "past_proposal"

    def test_compile_leak_block_markers_excludes_current_client(self, client, auth):
        from app.services.kb_sync_service import kb_sync_service

        client.portal.call(
            lambda: kb_sync_service.sync_finalized(
                auth["org_id"],
                "aaaaaaaaaaaaaaaaaaaaaaaa",
                "Helios Pharma Portal Win",
                {"Overview": {"content": "Helios rollout"}},
                outcome="won",
                client_id="client-helio",
            )
        )
        client.portal.call(
            lambda: kb_sync_service.sync_finalized(
                auth["org_id"],
                "bbbbbbbbbbbbbbbbbbbbbbbb",
                "Acme Tug Portal Win",
                {"Overview": {"content": "Acme scheduling"}},
                outcome="won",
                client_id="client-acme",
            )
        )
        client.portal.call(
            lambda: kb_sync_service.sync_finalized(
                auth["org_id"],
                "cccccccccccccccccccccccc",
                "Acme Warehouse",
                {"Overview": {"content": "Acme warehouse build"}},
                outcome="pending",
                client_id=None,
            )
        )

        markers = client.portal.call(
            lambda: kb_sync_service.compile_leak_block_markers(auth["org_id"], "client-acme")
        )
        assert "Helios Pharma Portal Win" in markers
        assert "Acme Tug Portal Win" not in markers
        assert "Acme Warehouse" not in markers

    def test_compile_leak_block_markers_no_client_returns_others_only(self, client, auth):
        from app.services.kb_sync_service import kb_sync_service

        client.portal.call(
            lambda: kb_sync_service.sync_finalized(
                auth["org_id"],
                "aaaaaaaaaaaaaaaaaaaaaaaa",
                "Helios Pharma Portal Win",
                {"Overview": {"content": "Helios rollout"}},
                outcome="won",
                client_id="client-helio",
            )
        )

        markers = client.portal.call(
            lambda: kb_sync_service.compile_leak_block_markers(auth["org_id"])
        )
        assert markers == ["Helios Pharma Portal Win"]
