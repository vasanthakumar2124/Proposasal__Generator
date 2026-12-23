import pytest
from pydantic import ValidationError

from app.admin.router import list_organizations, list_users
from app.domain.entities.user import User, UserRole
from app.export.normalize import _encode_logo, _is_safe_public_url, _resolve_logo_path
from app.schemas.auth import UserUpdateRequest


class _FakeCursor:
    def __init__(self, docs: list[dict]):
        self._docs = list(docs)

    def sort(self, *_args, **_kwargs):
        return self

    def limit(self, n: int):
        self._docs = self._docs[:n]
        return self

    def __aiter__(self):
        self._iter = iter(self._docs)
        return self

    async def __anext__(self):
        try:
            return next(self._iter)
        except StopIteration:
            raise StopAsyncIteration


class _FakeCollection:
    def __init__(self, docs: list[dict]):
        self.docs = docs
        self.last_query = None

    def find(self, query: dict):
        self.last_query = query
        matched = [
            dict(d)
            for d in self.docs
            if all(str(d.get(k)) == str(v) for k, v in query.items())
        ]
        return _FakeCursor(matched)


class _FakeDB:
    def __init__(self, users: list[dict], orgs: list[dict]):
        self.users = _FakeCollection(users)
        self.organizations = _FakeCollection(orgs)


@pytest.mark.asyncio
async def test_admin_endpoints_are_scoped_to_caller_org(monkeypatch):
    org_a = "64b000000000000000000001"
    org_b = "64b000000000000000000002"
    fake_db = _FakeDB(
        users=[
            {"_id": "u1", "email": "a@example.com", "organization_id": org_a, "hashed_password": "secret"},
            {"_id": "u2", "email": "b@example.com", "organization_id": org_b, "hashed_password": "secret"},
        ],
        orgs=[
            {"_id": org_a, "name": "Org A"},
            {"_id": org_b, "name": "Org B"},
        ],
    )

    async def _fake_get_db():
        return fake_db

    monkeypatch.setattr("app.admin.router.get_database", _fake_get_db)

    admin_a = User(
        id="u1",
        email="a@example.com",
        name="Admin A",
        password_hash="x",
        organization_id=org_a,
        role=UserRole.ADMIN,
    )

    users_resp = await list_users(user=admin_a)
    assert [u["email"] for u in users_resp["users"]] == ["a@example.com"]
    assert "hashed_password" not in users_resp["users"][0]
    assert fake_db.users.last_query == {"organization_id": org_a}

    orgs_resp = await list_organizations(user=admin_a)
    assert [o["name"] for o in orgs_resp["organizations"]] == ["Org A"]


def test_encode_logo_blocks_path_traversal_and_lfi():
    assert _resolve_logo_path("../.env") is None
    assert _resolve_logo_path("../../etc/passwd") is None
    assert _resolve_logo_path("/etc/passwd") is None
    assert _encode_logo("../.env") == ""
    assert _encode_logo("/etc/passwd") == ""
    assert _encode_logo("backend/.env") == ""


def test_encode_logo_blocks_ssrf_and_bad_data_uris():
    assert _is_safe_public_url("http://127.0.0.1:8000/docs") is False
    assert _is_safe_public_url("http://169.254.169.254/latest/meta-data/") is False
    assert _is_safe_public_url("http://localhost/admin") is False
    assert _is_safe_public_url("file:///etc/passwd") is False
    assert _encode_logo("http://169.254.169.254/latest/meta-data/") == ""
    assert _encode_logo("http://127.0.0.1:8000/docs") == ""
    assert _encode_logo("data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==") == ""
    png_uri = "data:image/png;base64,iVBORw0KGgo="
    assert _encode_logo(png_uri) == png_uri


def test_avatar_url_rejects_dangerous_schemes():
    for bad in ("javascript:alert(1)", "JAVASCRIPT:alert(1)", "data:text/html,<script>1</script>", "vbscript:msgbox(1)", "//evil.example/x.png"):
        with pytest.raises(ValidationError):
            UserUpdateRequest(avatar_url=bad)

    assert UserUpdateRequest(avatar_url="https://example.com/avatar.png").avatar_url == "https://example.com/avatar.png"
    assert UserUpdateRequest(avatar_url="/uploads/avatar.png").avatar_url == "/uploads/avatar.png"
    assert UserUpdateRequest(avatar_url="").avatar_url == ""
