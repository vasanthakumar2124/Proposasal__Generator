import asyncio
import pytest
from datetime import datetime, timedelta, timezone

from app.services.auth_service import AuthService
from app.domain.entities.user import User
from app.domain.entities.organization import Organization
from app.config.constants import UserRole
from app.infrastructure.auth.password import hash_password


class FakeUserRepo:
    def __init__(self, user):
        self.user = user

    async def get_by_email(self, email):
        return self.user if self.user and self.user.email == email else None

    async def get_by_id(self, user_id):
        return self.user if self.user and self.user.id == user_id else None

    async def create(self, user):
        return user

    async def update(self, user):
        return user


class FakeOrgRepo:
    def __init__(self, org):
        self.org = org

    async def get_by_id(self, org_id):
        return self.org if self.org and self.org.id == org_id else None

    async def create(self, org):
        return org


class FakeRefreshStore:
    def __init__(self):
        self.revoked_all = 0

    async def store(self, *a, **kw):
        pass

    async def find(self, token):
        return {"revoked": False}

    async def revoke(self, token):
        pass

    async def revoke_all_for_user(self, user_id):
        self.revoked_all += 1
        return 0


class FakeTokenStore:
    def __init__(self):
        self.stored = []
        self.valid_tokens = {}

    async def store(self, user_id, token, token_type, expires_at):
        self.stored.append({"user_id": user_id, "token": token, "type": token_type})
        self.valid_tokens[(token, token_type)] = user_id

    async def verify_and_consume(self, token, token_type):
        return self.valid_tokens.pop((token, token_type), None)


async def _noop_audit(**kw):
    return None


@pytest.fixture
def lockout_ctx(monkeypatch):
    user = User(
        _id="u1", email="test@example.com", password_hash=hash_password("correct"),
        name="Test", organization_id="org1", role=UserRole.ADMIN,
        failed_login_attempts=0, locked_until=None,
    )
    org = Organization(_id="org1", name="Acme", slug="acme")
    store = FakeRefreshStore()
    monkeypatch.setattr("app.services.auth_service.refresh_token_store", store)
    monkeypatch.setattr("app.services.auth_service.create_audit_log", _noop_audit)
    svc = AuthService(user_repo=FakeUserRepo(user), org_repo=FakeOrgRepo(org))
    return svc, user


class TestAccountLockout:
    def test_lockout_after_max_attempts(self, lockout_ctx, monkeypatch):
        service, user = lockout_ctx
        user.failed_login_attempts = 4
        monkeypatch.setattr("app.services.auth_service.settings.ACCOUNT_LOCKOUT_ATTEMPTS", 5)
        monkeypatch.setattr("app.services.auth_service.settings.ACCOUNT_LOCKOUT_MINUTES", 30)
        with pytest.raises(Exception, match="Account locked"):
            asyncio.run(service.login("test@example.com", "wrong"))
        assert user.locked_until is not None
        assert user.failed_login_attempts == 0

    def test_locked_account_rejected(self, lockout_ctx):
        service, user = lockout_ctx
        user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=10)
        with pytest.raises(Exception, match="Account locked"):
            asyncio.run(service.login("test@example.com", "correct"))

    def test_successful_login_resets_counter(self, lockout_ctx):
        service, user = lockout_ctx
        user.failed_login_attempts = 3
        asyncio.run(service.login("test@example.com", "correct"))
        assert user.failed_login_attempts == 0
        assert user.locked_until is None


class TestPasswordReset:
    def test_request_returns_token(self, monkeypatch):
        user = User(_id="u1", email="t@x.com", password_hash="h", name="T", organization_id="org1")
        org = Organization(_id="org1", name="A", slug="a")
        ts = FakeTokenStore()
        monkeypatch.setattr("app.services.auth_service.token_store", ts)
        monkeypatch.setattr("app.services.auth_service.create_audit_log", _noop_audit)
        svc = AuthService(user_repo=FakeUserRepo(user), org_repo=FakeOrgRepo(org))
        token = asyncio.run(svc.request_password_reset("t@x.com"))
        assert token is not None and len(ts.stored) == 1

    def test_nonexistent_email_returns_none(self, monkeypatch):
        monkeypatch.setattr("app.services.auth_service.create_audit_log", _noop_audit)
        svc = AuthService(user_repo=FakeUserRepo(None), org_repo=FakeOrgRepo(None))
        assert asyncio.run(svc.request_password_reset("n@x.com")) is None

    def test_reset_success(self, monkeypatch):
        user = User(_id="u1", email="t@x.com", password_hash="old", name="T", organization_id="org1", failed_login_attempts=3)
        org = Organization(_id="org1", name="A", slug="a")
        ts = FakeTokenStore()
        rs = FakeRefreshStore()
        ts.valid_tokens[("tok", "password_reset")] = "u1"
        monkeypatch.setattr("app.services.auth_service.token_store", ts)
        monkeypatch.setattr("app.services.auth_service.refresh_token_store", rs)
        monkeypatch.setattr("app.services.auth_service.create_audit_log", _noop_audit)
        svc = AuthService(user_repo=FakeUserRepo(user), org_repo=FakeOrgRepo(org))
        assert asyncio.run(svc.reset_password("tok", "new_pw")) is True
        assert user.failed_login_attempts == 0

    def test_reset_invalid_token(self, monkeypatch):
        ts = FakeTokenStore()
        monkeypatch.setattr("app.services.auth_service.token_store", ts)
        monkeypatch.setattr("app.services.auth_service.create_audit_log", _noop_audit)
        svc = AuthService(user_repo=FakeUserRepo(None), org_repo=FakeOrgRepo(None))
        assert asyncio.run(svc.reset_password("bad", "pw")) is False


class TestEmailVerification:
    def test_request_verification(self, monkeypatch):
        user = User(_id="u1", email="t@x.com", password_hash="h", name="T", organization_id="org1", email_verified=False)
        ts = FakeTokenStore()
        monkeypatch.setattr("app.services.auth_service.token_store", ts)
        svc = AuthService(user_repo=FakeUserRepo(user), org_repo=FakeOrgRepo(None))
        token = asyncio.run(svc.request_email_verification("u1"))
        assert token is not None

    def test_already_verified_returns_none(self):
        user = User(_id="u1", email="t@x.com", password_hash="h", name="T", organization_id="org1", email_verified=True)
        svc = AuthService(user_repo=FakeUserRepo(user), org_repo=FakeOrgRepo(None))
        assert asyncio.run(svc.request_email_verification("u1")) is None

    def test_verify_success(self, monkeypatch):
        user = User(_id="u1", email="t@x.com", password_hash="h", name="T", organization_id="org1", email_verified=False)
        ts = FakeTokenStore()
        ts.valid_tokens[("tok", "email_verification")] = "u1"
        monkeypatch.setattr("app.services.auth_service.token_store", ts)
        monkeypatch.setattr("app.services.auth_service.create_audit_log", _noop_audit)
        svc = AuthService(user_repo=FakeUserRepo(user), org_repo=FakeOrgRepo(None))
        assert asyncio.run(svc.verify_email("tok")) is True
        assert user.email_verified is True

    def test_verify_invalid_token(self, monkeypatch):
        ts = FakeTokenStore()
        monkeypatch.setattr("app.services.auth_service.token_store", ts)
        monkeypatch.setattr("app.services.auth_service.create_audit_log", _noop_audit)
        svc = AuthService(user_repo=FakeUserRepo(None), org_repo=FakeOrgRepo(None))
        assert asyncio.run(svc.verify_email("bad")) is False
