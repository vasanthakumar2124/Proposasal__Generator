"""Regression tests for proposal soft-delete / archiving across v1 & v2 endpoints."""

from datetime import datetime, timezone
from uuid import uuid4

import pytest
from bson import ObjectId
from fastapi import FastAPI
from fastapi.testclient import TestClient
from motor.motor_asyncio import AsyncIOMotorClient

from app.api.errors import register_error_handlers
from app.api.v1.api import api_router
from app.api.v2.api import api_v2_router
from app.config.settings import settings
from app.infrastructure.database import mongodb


class DummyCeleryTask:
    def delay(self, *args) -> None:
        return None


@pytest.fixture
def mongo_db(monkeypatch):
    client = AsyncIOMotorClient(settings.MONGODB_URL)
    db_name = f"proposalcraft_del_{uuid4().hex[:8]}"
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
    monkeypatch.setattr("app.api.v1.proposals.generate_proposal_task", DummyCeleryTask())
    monkeypatch.setattr("app.api.v2.projects.generate_proposal_task", DummyCeleryTask())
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


@pytest.fixture
def auth(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Alice",
            "email": f"alice_{uuid4().hex[:8]}@test.com",
            "password": "password123",
            "company_name": "Acme Corp",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
        "org_id": data["user"]["organization_id"],
        "user_id": data["user"]["_id"],
    }


def test_delete_manual_and_generated_proposals_and_heal_legacy_archived(client, mongo_db, auth):
    db, _ = mongo_db
    now = datetime.now(timezone.utc)

    # 1. Create manual proposal via REST API
    create_resp = client.post("/api/v1/proposals", json={"title": "Manual Alpha"}, headers=auth["headers"])
    assert create_resp.status_code == 201, create_resp.text
    manual_id = create_resp.json()["_id"]

    # 2. Create project + generated proposal + legacy status='archived' document in Mongo
    proj_resp = client.post(
        "/api/v1/projects",
        json={"name": "Traffic Monitor"},
        headers=auth["headers"],
    )
    assert proj_resp.status_code == 201, proj_resp.text
    project_id = proj_resp.json()["_id"]

    gen_oid = ObjectId()
    legacy_oid = ObjectId()

    async def _seed():
        await db.generated_proposals.insert_many(
            [
                {
                    "_id": gen_oid,
                    "organization_id": auth["org_id"],
                    "project_id": project_id,
                    "created_by": auth["user_id"],
                    "title": "Generated Live Proposal",
                    "client_name": "City DOT",
                    "status": "draft",
                    "version": 1,
                    "sections": {},
                    "created_at": now,
                    "updated_at": now,
                },
                {
                    "_id": legacy_oid,
                    "organization_id": auth["org_id"],
                    "project_id": project_id,
                    "created_by": auth["user_id"],
                    "title": "Legacy Broken Archived Proposal",
                    "client_name": "City DOT",
                    "status": "archived",
                    "version": 1,
                    "sections": {},
                    "created_at": now,
                    "updated_at": now,
                },
            ]
        )

    client.portal.call(_seed)

    # Listing before delete must ignore legacy status='archived' instead of crashing Pydantic
    list_before = client.get("/api/v1/proposals", headers=auth["headers"])
    assert list_before.status_code == 200, list_before.text
    titles_before = {item["title"] for item in list_before.json()["items"]}
    assert titles_before == {"Manual Alpha", "Generated Live Proposal"}
    assert list_before.json()["total"] == 2

    # Delete both active proposals
    del_manual = client.delete(f"/api/v1/proposals/{manual_id}", headers=auth["headers"])
    assert del_manual.status_code == 200, del_manual.text

    del_gen = client.delete(f"/api/v1/proposals/{gen_oid}", headers=auth["headers"])
    assert del_gen.status_code == 200, del_gen.text

    # Neither deleted proposal should appear in list, get, or project hub
    list_after = client.get("/api/v1/proposals", headers=auth["headers"])
    assert list_after.status_code == 200, list_after.text
    assert list_after.json()["items"] == []
    assert list_after.json()["total"] == 0

    assert client.get(f"/api/v1/proposals/{manual_id}", headers=auth["headers"]).status_code == 404
    assert client.get(f"/api/v1/proposals/{gen_oid}", headers=auth["headers"]).status_code == 404

    hub_resp = client.get(f"/api/v2/projects/{project_id}/hub", headers=auth["headers"])
    assert hub_resp.status_code == 200, hub_resp.text
    assert hub_resp.json()["proposals"] == []
