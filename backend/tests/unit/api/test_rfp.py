"""Step 3: RFP upload, extraction, and compliance matrix tests.

Covers:
- uploading an RFP against a project stores extraction + matrix
- compliance matrix maps requirements to covered/partial/not_covered
- RFP context feeds generation input from that project
- cross-tenant isolation on RFP routes
- unsupported/invalid uploads are rejected
"""

from io import BytesIO
from app.api.errors import register_error_handlers
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from motor.motor_asyncio import AsyncIOMotorClient

from app.api.v1.api import api_router
from app.api.v2.api import api_v2_router
from app.config.settings import settings
from app.infrastructure.database import mongodb


FAKE_EXTRACTION = {
    "title": "Government Portal RFP",
    "client_name": "State Gov",
    "deadlines": [{"name": "Proposal Due", "date": "2026-09-01", "mandatory": True}],
    "key_requirements": [
        {
            "id": "REQ-1",
            "category": "security",
            "description": "All PHI data must be encrypted at rest and in transit with HIPAA controls",
            "mandatory": True,
        },
        {
            "id": "REQ-2",
            "category": "functional",
            "description": "Self-service citizen portal with role-based access and search",
            "mandatory": True,
        },
        {
            "id": "REQ-3",
            "category": "integration",
            "description": "Real-time uplink to proprietary satellite telemetry hardware",
            "mandatory": False,
        },
    ],
    "compliance_clauses": [
        {"id": "CLAUSE-1", "clause": "Contractor must maintain SOC 2 Type II", "source_section": "Section 4.2"}
    ],
    "submission_notes": ["Max 50 pages", "Signed cover letter required"],
}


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
def client(mongo_db, monkeypatch, tmp_path):
    db, db_name = mongo_db
    monkeypatch.setattr(settings, "QDRANT_URL", "")
    monkeypatch.setattr(settings, "QDRANT_API_KEY", "")
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setattr("app.api.v1.proposals.generate_proposal_task", DummyCeleryTask())
    monkeypatch.setattr("app.api.v2.projects.generate_proposal_task", DummyCeleryTask())

    class FakeRfpAgent:
        def extract(self, document, fallback_title="Untitled RFP"):
            return FAKE_EXTRACTION

    monkeypatch.setattr("app.services.rfp_service.rfp_extraction_agent", FakeRfpAgent())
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


class DummyCeleryTask:
    def __init__(self, raise_on_delay: bool = False):
        self._raise = raise_on_delay
        self.calls: list[list] = []

    def delay(self, *args) -> None:
        self.calls.append(list(args))
        if self._raise:
            raise ConnectionError("broker down")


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


def create_project(client, auth):
    resp = client.post(
        "/api/v1/projects",
        json={"name": "Civic Platform", "description": "Portal build", "project_type": "web_app"},
        headers=auth["headers"],
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["_id"]


def upload_rfp(client, auth, project_id, content="RFP body text here", filename="rfp.txt"):
    return client.post(
        f"/api/v2/projects/{project_id}/rfp",
        files={"file": (filename, BytesIO(content.encode()), "text/plain")},
        headers=auth["headers"],
    )


class TestRfpUpload:
    def test_upload_extracts_and_builds_matrix(self, client, auth):
        project_id = create_project(client, auth)
        resp = upload_rfp(client, auth, project_id, "Detailed RFP requirements document")
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["status"] == "extracted"
        assert body["extraction"]["title"] == "Government Portal RFP"
        assert len(body["extraction"]["key_requirements"]) == 3
        assert len(body["extraction"]["compliance_clauses"]) == 1

        matrix = body["compliance_matrix"]
        rows = {r["requirement_id"]: r for r in matrix["rows"]}
        assert rows["REQ-1"]["coverage"] == "covered"  # HIPAA in security catalog
        assert rows["REQ-2"]["coverage"] == "covered"  # portal/search in functional
        assert rows["REQ-3"]["coverage"] == "not_covered"  # satellite telemetry not in catalog
        assert matrix["summary"]["total"] == 3
        assert matrix["summary"]["covered"] == 2
        assert matrix["summary"]["not_covered"] == 1

    def test_get_latest_rfp(self, client, auth):
        project_id = create_project(client, auth)
        upload_rfp(client, auth, project_id, "RFP v1")
        resp = client.get(f"/api/v2/projects/{project_id}/rfp", headers=auth["headers"])
        assert resp.status_code == 200, resp.text
        assert resp.json()["filename"] == "rfp.txt"

    def test_list_and_delete_rfp(self, client, auth):
        project_id = create_project(client, auth)
        rfp = upload_rfp(client, auth, project_id, "RFP content").json()

        resp = client.get(f"/api/v2/projects/{project_id}/rfps", headers=auth["headers"])
        assert resp.status_code == 200
        assert len(resp.json()) == 1

        resp = client.delete(
            f"/api/v2/projects/{project_id}/rfps/{rfp['_id']}", headers=auth["headers"]
        )
        assert resp.status_code == 200
        assert client.get(f"/api/v2/projects/{project_id}/rfps", headers=auth["headers"]).json() == []

    def test_unsupported_file_rejected(self, client, auth):
        project_id = create_project(client, auth)
        resp = client.post(
            f"/api/v2/projects/{project_id}/rfp",
            files={"file": ("rfp.exe", BytesIO(b"bad"), "application/octet-stream")},
            headers=auth["headers"],
        )
        assert resp.status_code == 400

    def test_cross_tenant_404(self, client, auth):
        project_id = create_project(client, auth)
        auth_b = register(client, "Bob", f"bob_{uuid4().hex[:8]}@test.com", "Beta Inc")
        resp = upload_rfp(client, auth_b, project_id, "RFP from another org")
        assert resp.status_code == 404
        resp = client.get(f"/api/v2/projects/{project_id}/rfp", headers=auth_b["headers"])
        assert resp.status_code == 404

    def test_rfp_feeds_generation_input(self, client, mongo_db, auth):
        project_id = create_project(client, auth)
        upload_rfp(client, auth, project_id, "RFP for portal")

        resp = client.post(
            f"/api/v2/projects/{project_id}/generate",
            json={"client_input": "Build the portal"},
            headers=auth["headers"],
        )
        assert resp.status_code == 200, resp.text

        doc_id = resp.json()["_id"]
        async def _find():
            return await mongo_db[0].generated_proposals.find_one({"_id": ObjectId(doc_id)})

        from bson import ObjectId
        doc = client.portal.call(_find)
        assert doc is not None
        assert "RFP CONTEXT (auto-extracted)" in doc["client_input"]
        assert "Government Portal RFP" in doc["client_input"]
        assert "SOC 2 Type II" in doc["client_input"]

    def test_org_rfps_lists_across_projects_and_isolates_tenants(self, client, auth):
        p1 = create_project(client, auth)
        p2 = client.post(
            "/api/v1/projects",
            json={"name": "Mobile Banking App", "description": "Fintech build", "project_type": "mobile_app"},
            headers=auth["headers"],
        ).json()["_id"]

        upload_rfp(client, auth, p1, "RFP 1", filename="civic.txt")
        upload_rfp(client, auth, p2, "RFP 2", filename="banking.txt")

        auth_b = register(client, "Bob", f"bob_{uuid4().hex[:8]}@test.com", "Beta Inc")
        pb = create_project(client, auth_b)
        upload_rfp(client, auth_b, pb, "RFP B", filename="beta_secret.txt")

        resp = client.get("/api/v2/rfps", headers=auth["headers"])
        assert resp.status_code == 200, resp.text
        items = resp.json()
        assert len(items) == 2
        filenames = {i["filename"] for i in items}
        assert filenames == {"civic.txt", "banking.txt"}
        by_file = {i["filename"]: i for i in items}
        assert by_file["civic.txt"]["project_name"] == "Civic Platform"
        assert by_file["banking.txt"]["project_name"] == "Mobile Banking App"
        assert all(i.get("project_status") == "draft" for i in items)

        resp_b = client.get("/api/v2/rfps", headers=auth_b["headers"])
        assert resp_b.status_code == 200
        assert [i["filename"] for i in resp_b.json()] == ["beta_secret.txt"]
