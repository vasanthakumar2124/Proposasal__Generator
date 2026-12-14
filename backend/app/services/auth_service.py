from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import uuid4

from app.config.constants import UserRole, DEFAULT_PERMISSIONS
from app.config.settings import settings
from app.domain.entities.user import User
from app.domain.entities.organization import Organization
from app.domain.exceptions import (
    DuplicateEntityError,
    InvalidCredentialsError,
    TokenInvalidError,
    TokenExpiredError,
)
from app.domain.interfaces import UserRepository, OrganizationRepository
from app.infrastructure.auth.jwt import (
    create_access_token,
    create_refresh_token,
    verify_refresh_token,
)
from app.infrastructure.auth.refresh_store import refresh_token_store
from app.infrastructure.auth.token_store import token_store
from app.infrastructure.auth.password import hash_password, verify_password
from app.infrastructure.log.audit import create_audit_log
from app.infrastructure.database.mongo_repositories.user_repo import MongoUserRepository
from app.infrastructure.database.mongo_repositories.org_repo import MongoOrganizationRepository
from app.infrastructure.events.bus import event_bus
from app.domain.events import DomainEvent, EVENT_USER_REGISTERED


class AuthService:
    def __init__(
        self,
        user_repo: Optional[UserRepository] = None,
        org_repo: Optional[OrganizationRepository] = None,
    ) -> None:
        self.user_repo = user_repo or MongoUserRepository()
        self.org_repo = org_repo or MongoOrganizationRepository()

    async def _issue_refresh(self, user: User, org: Organization, meta: Optional[dict] = None) -> str:
        token = create_refresh_token(user.id)
        expires_at = datetime.now(timezone.utc) + timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS)
        await refresh_token_store.store(user.id, org.id, token, expires_at, meta=meta)
        return token

    async def register(
        self, name: str, email: str, password: str, company_name: str
    ) -> tuple[User, Organization, str, str]:
        existing = await self.user_repo.get_by_email(email)
        if existing:
            raise DuplicateEntityError("User", "email", email)

        slug = company_name.lower().replace(" ", "-").replace("_", "-")[:50]
        org = Organization(name=company_name, slug=slug)
        org = await self.org_repo.create(org)

        password_hash = hash_password(password)
        user = User(
            email=email,
            password_hash=password_hash,
            name=name,
            organization_id=org.id,
            role=UserRole.ADMIN,
            permissions=DEFAULT_PERMISSIONS[UserRole.ADMIN],
        )
        user = await self.user_repo.create(user)

        access_token = create_access_token(user.id, {"org_id": org.id, "role": user.role.value})
        refresh_token = await self._issue_refresh(user, org)

        await create_audit_log(
            organization_id=org.id,
            user_id=user.id,
            action="auth.register",
            resource_type="user",
            resource_id=user.id,
        )
        await event_bus.publish(
            DomainEvent(
                event_type=EVENT_USER_REGISTERED,
                organization_id=org.id,
                user_id=user.id,
                resource_type="user",
                resource_id=user.id,
                payload={"email": email, "name": name},
            )
        )

        return user, org, access_token, refresh_token

    async def login(self, email: str, password: str) -> tuple[User, Organization, str, str]:
        user = await self.user_repo.get_by_email(email)
        if not user:
            raise InvalidCredentialsError("Invalid email or password")

        if user.locked_until and user.locked_until.replace(tzinfo=timezone.utc) > datetime.now(timezone.utc):
            remaining = (user.locked_until.replace(tzinfo=timezone.utc) - datetime.now(timezone.utc)).seconds // 60 + 1
            raise InvalidCredentialsError(f"Account locked due to too many failed attempts. Try again in {remaining} minutes.")

        if not verify_password(password, user.password_hash):
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= settings.ACCOUNT_LOCKOUT_ATTEMPTS:
                user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCOUNT_LOCKOUT_MINUTES)
                user.failed_login_attempts = 0
                await self.user_repo.update(user)
                await create_audit_log(
                    organization_id=user.organization_id,
                    user_id=user.id,
                    action="auth.locked",
                    resource_type="user",
                    resource_id=user.id,
                )
                raise InvalidCredentialsError(f"Account locked due to too many failed attempts. Try again in {settings.ACCOUNT_LOCKOUT_MINUTES} minutes.")
            await self.user_repo.update(user)
            raise InvalidCredentialsError("Invalid email or password")

        if user.failed_login_attempts > 0:
            user.failed_login_attempts = 0
            user.locked_until = None
            await self.user_repo.update(user)

        if user.status != "active":
            raise InvalidCredentialsError("Account is inactive")

        org = await self.org_repo.get_by_id(user.organization_id)
        if not org or org.status != "active":
            raise InvalidCredentialsError("Organization is inactive")

        user.update_login()
        await self.user_repo.update(user)

        access_token = create_access_token(user.id, {"org_id": org.id, "role": user.role.value, "permissions": user.permissions})
        refresh_token = await self._issue_refresh(user, org)

        await create_audit_log(
            organization_id=org.id,
            user_id=user.id,
            action="auth.login",
            resource_type="user",
            resource_id=user.id,
        )

        return user, org, access_token, refresh_token

    async def refresh_token(self, refresh_token: str, meta: Optional[dict] = None) -> tuple[str, str]:
        try:
            payload = verify_refresh_token(refresh_token)
        except (TokenExpiredError, TokenInvalidError) as e:
            raise InvalidCredentialsError(str(e))

        user_id = payload.get("sub")
        user = await self.user_repo.get_by_id(user_id)
        if not user or user.status != "active":
            raise InvalidCredentialsError("User not found or inactive")

        org = await self.org_repo.get_by_id(user.organization_id)
        if not org or org.status != "active":
            raise InvalidCredentialsError("Organization inactive")

        record = await refresh_token_store.find(refresh_token)
        if record is None or record.get("revoked"):
            revoked = await refresh_token_store.revoke_all_for_user(user_id)
            await create_audit_log(
                organization_id=org.id,
                user_id=user.id,
                action="auth.refresh_reuse",
                resource_type="user",
                resource_id=user.id,
                details={"revoked_sessions": revoked},
            )
            raise InvalidCredentialsError("Refresh token invalid or reused; all sessions were revoked")

        await refresh_token_store.revoke(refresh_token)

        new_access = create_access_token(user.id, {"org_id": org.id, "role": user.role.value, "permissions": user.permissions})
        new_refresh = await self._issue_refresh(user, org, meta=meta)

        return new_access, new_refresh

    async def logout(self, refresh_token: Optional[str] = None) -> None:
        if not refresh_token:
            return
        try:
            verify_refresh_token(refresh_token)
        except (TokenExpiredError, TokenInvalidError):
            return
        await refresh_token_store.revoke(refresh_token)

    async def get_current_user(self, user_id: str) -> Optional[User]:
        return await self.user_repo.get_by_id(user_id)

    async def request_password_reset(self, email: str) -> Optional[str]:
        user = await self.user_repo.get_by_email(email)
        if not user:
            return None
        token = uuid4().hex + uuid4().hex
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES)
        await token_store.store(user.id, token, "password_reset", expires_at)
        await create_audit_log(
            organization_id=user.organization_id,
            user_id=user.id,
            action="auth.password_reset_request",
            resource_type="user",
            resource_id=user.id,
        )
        return token

    async def reset_password(self, token: str, new_password: str) -> bool:
        user_id = await token_store.verify_and_consume(token, "password_reset")
        if not user_id:
            return False
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            return False
        user.password_hash = hash_password(new_password)
        user.failed_login_attempts = 0
        user.locked_until = None
        user.updated_at = datetime.now(timezone.utc)
        await self.user_repo.update(user)
        await refresh_token_store.revoke_all_for_user(user_id)
        await create_audit_log(
            organization_id=user.organization_id,
            user_id=user.id,
            action="auth.password_reset",
            resource_type="user",
            resource_id=user.id,
        )
        return True

    async def request_email_verification(self, user_id: str) -> Optional[str]:
        user = await self.user_repo.get_by_id(user_id)
        if not user or user.email_verified:
            return None
        token = uuid4().hex + uuid4().hex
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES)
        await token_store.store(user.id, token, "email_verification", expires_at)
        return token

    async def verify_email(self, token: str) -> bool:
        user_id = await token_store.verify_and_consume(token, "email_verification")
        if not user_id:
            return False
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            return False
        user.email_verified = True
        user.updated_at = datetime.now(timezone.utc)
        await self.user_repo.update(user)
        await create_audit_log(
            organization_id=user.organization_id,
            user_id=user.id,
            action="auth.email_verified",
            resource_type="user",
            resource_id=user.id,
        )
        return True

    async def change_password(self, user_id: str, current_password: str, new_password: str) -> None:
        user = await self.user_repo.get_by_id(user_id)
        if not user or not verify_password(current_password, user.password_hash):
            raise InvalidCredentialsError("Current password is incorrect")
        user.password_hash = hash_password(new_password)
        user.updated_at = datetime.now(timezone.utc)
        await self.user_repo.update(user)
        await refresh_token_store.revoke_all_for_user(user_id)
        await create_audit_log(
            organization_id=user.organization_id,
            user_id=user.id,
            action="auth.password_changed",
            resource_type="user",
            resource_id=user.id,
        )
