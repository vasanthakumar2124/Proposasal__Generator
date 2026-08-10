"""Collaboration layer tests: review comments + share links.

Covers:
- adding/listing/resolving comments (org-scoped)
- comments never visible to another org
- creating a share link, anonymous public view by token
- revoked and expired links are 404
- share links never expose another org's proposal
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


class TestReviewComments:
    def test_add_list_resolve_comment(self, client, auth):
        p = create_proposal(client, auth)
        resp = client.post(
            f"/api/v2/proposals/{p['_id']}/comments",
            json={"text": "Please expand the security section", "section": "security"},
            headers=auth["headers"],
        )
        assert resp.status_code == 200, resp.text
        comment_id = resp.json()["_id"]

        listed = client.get(
            f"/api/v2/proposals/{p['_id']}/comments", headers=auth["headers"]
        ).json()
        assert len(listed["comments"]) == 1
        assert listed["comments"][0]["text"] == "Please expand the security section"
        assert listed["comments"][0]["section"] == "security"
        assert listed["comments"][0]["resolved"] is False

        resolved = client.post(
            f"/api/v2/proposals/{p['_id']}/comments/{comment_id}/resolve",
            headers=auth["headers"],
        )
        assert resolved.status_code == 200, resolved.text
        assert resolved.json()["resolved"] is True

    def test_comment_on_missing_proposal_is_404(self, client, auth):
        resp = client.post(
            "/api/v2/proposals/000000000000000000000000/comments",
            json={"text": "hello"},
            headers=auth["headers"],
        )
        assert resp.status_code == 404

    def test_comments_never_leak_across_orgs(self, client, auth):
        p = create_proposal(client, auth)
        client.post(
            f"/api/v2/proposals/{p['_id']}/comments",
            json={"text": "secret internal feedback"},
            headers=auth["headers"],
        )
        other = register(client, "Bob", f"bob_{uuid4().hex[:8]}@test.com", "Beta Inc")
        resp = client.get(f"/api/v2/proposals/{p['_id']}/comments", headers=other["headers"])
        assert resp.status_code == 404

    def test_comment_activity_event_persisted(self, client, auth):
        p = create_proposal(client, auth)
        client.post(
            f"/api/v2/proposals/{p['_id']}/comments",
            json={"text": "review note"},
            headers=auth["headers"],
        )

        async def _find():
            return await mongodb.db.activity_events.find_one(
                {"event_type": "proposal.comment_added", "resource_id": p["_id"]}
            )

        ev = client.portal.call(_find)
        assert ev is not None
        assert ev["organization_id"] == auth["org_id"]


class TestShareLinks:
    def test_create_share_and_anonymous_view(self, client, auth):
        p = create_proposal(client, auth)
        client.put(
            f"/api/v1/proposals/{p['_id']}/sections/Overview",
            json={"content": "Shared content here"},
            headers=auth["headers"],
        )
        share = client.post(
            f"/api/v2/proposals/{p['_id']}/shares",
            json={"expires_in_days": 7},
            headers=auth["headers"],
        )
        assert share.status_code == 200, share.text
        token = share.json()["token"]

        view = client.get(f"/api/v2/shares/{token}")
        assert view.status_code == 200, view.text
        body = view.json()
        assert body["title"] == "New Proposal"
        assert body["sections"]["Overview"]["content"] == "Shared content here"

    def test_revoked_share_is_404(self, client, auth):
        p = create_proposal(client, auth)
        share = client.post(
            f"/api/v2/proposals/{p['_id']}/shares", json={}, headers=auth["headers"]
        ).json()
        revoke = client.delete(
            f"/api/v2/proposals/{p['_id']}/shares/{share['_id']}", headers=auth["headers"]
        )
        assert revoke.status_code == 200, revoke.text
        assert revoke.json()["revoked"] is True

        assert client.get(f"/api/v2/shares/{share['token']}").status_code == 404

    def test_unknown_token_is_404(self, client):
        assert client.get("/api/v2/shares/does-not-exist").status_code == 404

    def test_share_never_exposes_other_org_proposal(self, client, auth):
        p = create_proposal(client, auth)
        client.put(
            f"/api/v1/proposals/{p['_id']}/sections/Overview",
            json={"content": "Top secret"},
            headers=auth["headers"],
        )
        share = client.post(
            f"/api/v2/proposals/{p['_id']}/shares", json={}, headers=auth["headers"]
        ).json()

        other = register(client, "Bob", f"bob_{uuid4().hex[:8]}@test.com", "Beta Inc")
        resp = client.get(f"/api/v2/proposals/{p['_id']}/shares", headers=other["headers"])
        assert resp.status_code == 404
        # The token itself is only usable against its own org's proposal:
        assert client.get(f"/api/v2/shares/{share['token']}").status_code == 200

    def test_share_requires_valid_expiry_window(self, client, auth):
        p = create_proposal(client, auth)
        resp = client.post(
            f"/api/v2/proposals/{p['_id']}/shares",
            json={"expires_in_days": 0},
            headers=auth["headers"],
        )
        assert resp.status_code == 422

    def test_expired_share_is_404(self, client, auth):
        from datetime import datetime, timedelta, timezone

        from bson import ObjectId

        p = create_proposal(client, auth)
        share = client.post(
            f"/api/v2/proposals/{p['_id']}/shares", json={}, headers=auth["headers"]
        ).json()

        async def _expire():
            await mongodb.db.proposal_shares.update_one(
                {"_id": ObjectId(share["_id"])},
                {"$set": {"expires_at": datetime.now(timezone.utc) - timedelta(seconds=1)}},
            )

        client.portal.call(_expire)
        assert client.get(f"/api/v2/shares/{share['token']}").status_code == 404
