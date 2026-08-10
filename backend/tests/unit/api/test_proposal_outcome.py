"""Step 1: proposal outcome tracking tests.

Covers:
- outcome persists on the proposal and is returned by the API
- invalid outcome values are rejected with 400
- outcome change publishes an activity event
- analytics win rate reflects recorded outcomes (by client / industry)
- cross-tenant isolation on outcome endpoints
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


def create_proposal(client, auth, title="New Proposal", client_id=None):
    body = {"title": title}
    if client_id:
        body["client_id"] = client_id
    resp = client.post("/api/v1/proposals", json=body, headers=auth["headers"])
    assert resp.status_code == 201, resp.text
    return resp.json()


def create_client(client, auth, name, industry):
    resp = client.post(
        "/api/v1/clients",
        json={"name": name, "email": f"{uuid4().hex[:8]}@client.com", "industry": industry},
        headers=auth["headers"],
    )
    assert resp.status_code in (200, 201), resp.text
    return resp.json()["_id"]


def set_outcome(client, auth, proposal_id, outcome, notes=None):
    body = {"outcome": outcome}
    if notes is not None:
        body["notes"] = notes
    return client.post(f"/api/v2/proposals/{proposal_id}/outcome", json=body, headers=auth["headers"])


class TestOutcomeEndpoint:
    def test_outcome_persists_and_is_returned(self, client, auth):
        p = create_proposal(client, auth)
        resp = set_outcome(client, auth, p["_id"], "won", notes="Signed 2-year deal")
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["outcome"] == "won"
        assert body["outcome_notes"] == "Signed 2-year deal"

        got = client.get(f"/api/v1/proposals/{p['_id']}", headers=auth["headers"])
        assert got.status_code == 200
        assert got.json()["outcome"] == "won"
        assert got.json()["outcome_recorded_at"] is not None

    def test_invalid_outcome_rejected(self, client, auth):
        p = create_proposal(client, auth)
        resp = set_outcome(client, auth, p["_id"], "maybe")
        assert resp.status_code == 400

    def test_outcome_can_be_updated(self, client, auth):
        p = create_proposal(client, auth)
        set_outcome(client, auth, p["_id"], "won")
        resp = set_outcome(client, auth, p["_id"], "lost")
        assert resp.status_code == 200
        assert resp.json()["outcome"] == "lost"

    def test_outcome_publishes_activity_event(self, client, mongo_db, auth):
        p = create_proposal(client, auth)
        set_outcome(client, auth, p["_id"], "won")

        async def _find():
            return await mongo_db[0].activity_events.find_one(
                {"resource_id": p["_id"], "event_type": "proposal.outcome_changed"}
            )

        ev = client.portal.call(_find)
        assert ev is not None
        assert ev["payload"]["outcome"] == "won"

    def test_cross_tenant_404(self, client, auth):
        p = create_proposal(client, auth)
        auth_b = register(client, "Bob", f"bob_{uuid4().hex[:8]}@test.com", "Beta Inc")
        resp = set_outcome(client, auth_b, p["_id"], "won")
        assert resp.status_code == 404

    def test_missing_proposal_404(self, client, auth):
        resp = set_outcome(client, auth, "000000000000000000000000", "won")
        assert resp.status_code == 404


class TestAnalyticsWinRate:
    def test_win_rate_reflects_outcomes(self, client, auth):
        c1 = create_client(client, auth, "Client One", "Finance")
        c2 = create_client(client, auth, "Client Two", "Healthcare")

        p1 = create_proposal(client, auth, "P1", client_id=c1)
        p2 = create_proposal(client, auth, "P2", client_id=c1)
        p3 = create_proposal(client, auth, "P3", client_id=c2)

        set_outcome(client, auth, p1["_id"], "won")
        set_outcome(client, auth, p2["_id"], "lost")
        set_outcome(client, auth, p3["_id"], "won")

        resp = client.get("/api/v1/analytics/dashboard", headers=auth["headers"])
        assert resp.status_code == 200, resp.text
        outcome = resp.json()["outcome"]
        assert outcome["won"] == 2
        assert outcome["lost"] == 1
        assert outcome["no_decision"] == 0
        assert round(outcome["win_rate"], 3) == round(2 / 3, 3)

        by_client = {c["name"]: c for c in outcome["by_client"]}
        assert by_client["Client One"]["won"] == 1
        assert by_client["Client One"]["lost"] == 1
        assert by_client["Client Two"]["won"] == 1

        by_industry = {i["industry"]: i for i in outcome["by_industry"]}
        assert by_industry["Finance"]["won"] == 1
        assert by_industry["Finance"]["lost"] == 1
        assert by_industry["Healthcare"]["won"] == 1

    def test_no_outcomes_returns_zero_win_rate(self, client, auth):
        create_proposal(client, auth, "P1")
        resp = client.get("/api/v1/analytics/dashboard", headers=auth["headers"])
        assert resp.status_code == 200
        outcome = resp.json()["outcome"]
        assert outcome["won"] == 0
        assert outcome["win_rate"] == 0.0
        assert outcome["by_client"] == []

    def test_outcomes_are_org_scoped(self, client, auth):
        create_proposal(client, auth, "P1")
        set_outcome(client, auth, create_proposal(client, auth, "P2")["_id"], "won")
        auth_b = register(client, "Bob", f"bob_{uuid4().hex[:8]}@test.com", "Beta Inc")
        resp = client.get("/api/v1/analytics/dashboard", headers=auth_b["headers"])
        assert resp.status_code == 200
        assert resp.json()["outcome"]["won"] == 0
