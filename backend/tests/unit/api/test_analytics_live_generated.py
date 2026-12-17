"""Integration regression tests ensuring AnalyticsService includes generated_proposals and excludes archived items."""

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
    db_name = f"proposalcraft_analytics_{uuid4().hex[:8]}"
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


def test_analytics_overview_includes_generated_proposals_and_excludes_archived(client, mongo_db, auth):
    db, _ = mongo_db
    now = datetime.now(timezone.utc)

    # Create project with budget
    proj_resp = client.post(
        "/api/v1/projects",
        json={"name": "Traffic RFP", "budget": 120000},
        headers=auth["headers"],
    )
    assert proj_resp.status_code == 201, proj_resp.text
    project_id = proj_resp.json()["_id"]

    # Create one manual proposal linked to project
    manual_resp = client.post(
        "/api/v1/proposals",
        json={"title": "Manual Companion Proposal", "project_id": project_id},
        headers=auth["headers"],
    )
    assert manual_resp.status_code == 201, manual_resp.text

    # Seed project budget + one active generated proposal + one archived generated proposal in Mongo
    async def _seed():
        await db.projects.update_one(
            {"_id": ObjectId(project_id)},
            {"$set": {"budget": 120000}},
        )
        await db.generated_proposals.insert_many(
            [
                {
                    "_id": ObjectId(),
                    "organization_id": auth["org_id"],
                    "project_id": project_id,
                    "created_by": auth["user_id"],
                    "title": "Live Generated RFP Proposal",
                    "status": "approved",
                    "version": 1,
                    "sections": {},
                    "created_at": now,
                    "updated_at": now,
                },
                {
                    "_id": ObjectId(),
                    "organization_id": auth["org_id"],
                    "project_id": project_id,
                    "created_by": auth["user_id"],
                    "title": "Archived Generated Proposal",
                    "status": "archived",
                    "is_archived": True,
                    "version": 1,
                    "sections": {},
                    "created_at": now,
                    "updated_at": now,
                },
            ]
        )

    client.portal.call(_seed)

    overview = client.get("/api/v1/analytics/overview", headers=auth["headers"])
    assert overview.status_code == 200, overview.text
    body = overview.json()

    assert body["stats"]["total_proposals"] == 2
    assert body["stats"]["pending_proposals"] == 2
    assert body["stats"]["total_value"] == 240000

    assert body["generation"]["total_generated"] == 1
    assert body["generation"]["successful"] == 1
    assert body["usage"]["proposals_used"] == 1

    recent_titles = [r["title"] for r in body["recent_proposals"]]
    assert "Live Generated RFP Proposal" in recent_titles
    assert "Manual Companion Proposal" in recent_titles
    assert "Archived Generated Proposal" not in recent_titles
