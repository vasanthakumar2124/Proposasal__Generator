from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field, EmailStr, field_validator

from app.config.constants import UserRole, DEFAULT_PERMISSIONS


class User(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")

    @field_validator("id", mode="before")
    @classmethod
    def coerce_id(cls, v):
        return str(v) if v is not None else v
    email: EmailStr
    password_hash: str
    name: str
    organization_id: str
    role: UserRole = UserRole.EDITOR
    permissions: list[str] = Field(default_factory=list)
    auth_provider: str = "email"
    auth_provider_id: str = ""
    avatar_url: str = ""
    status: str = "active"
    email_verified: bool = False
    failed_login_attempts: int = 0
    locked_until: Optional[datetime] = None
    last_login: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    model_config = {"populate_by_name": True, "arbitrary_types_allowed": True}

    def has_permission(self, permission: str) -> bool:
        if permission in self.permissions:
            return True
        # Fall back to the role's defaults so users whose permission lists
        # were stored before the constants grew (e.g. project:* added later)
        # still gain access without a data migration.
        return permission in DEFAULT_PERMISSIONS.get(self.role, [])

    def is_admin(self) -> bool:
        return self.role == UserRole.ADMIN

    def update_login(self) -> None:
        self.last_login = datetime.now(timezone.utc)
        self.updated_at = datetime.now(timezone.utc)
