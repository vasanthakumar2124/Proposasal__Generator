from datetime import datetime, timezone
from typing import Optional

from app.domain.entities.company_profile import CompanyProfile
from app.domain.events import DomainEvent, EVENT_COMPANY_PROFILE_CREATED
from app.domain.exceptions import EntityNotFoundError
from app.domain.interfaces import CompanyProfileRepository
from app.infrastructure.database.mongo_repositories.company_profile_repo import MongoClientCompanyProfileRepository
from app.infrastructure.log.audit import create_audit_log
from app.infrastructure.events.bus import event_bus


class CompanyProfileService:
    def __init__(self, repo: Optional[CompanyProfileRepository] = None) -> None:
        self.repo = repo or MongoClientCompanyProfileRepository()

    async def get_profile(self, org_id: str) -> Optional[CompanyProfile]:
        return await self.repo.get_by_organization(org_id)

    async def get_profile_by_id(self, profile_id: str) -> CompanyProfile:
        profile = await self.repo.get_by_id(profile_id)
        if not profile or profile.status != "active":
            raise EntityNotFoundError("CompanyProfile", profile_id)
        return profile

    async def create_profile(self, data: dict, org_id: str, user_id: str) -> CompanyProfile:
        existing = await self.repo.get_by_organization(org_id)
        if existing and existing.status == "active":
            return await self.update_profile(existing.id, data)

        profile = CompanyProfile(organization_id=org_id, created_by=user_id, **data)
        profile = await self.repo.create(profile)
        await create_audit_log(org_id, user_id, "company_profile.create", "company_profile", profile.id)
        await event_bus.publish(
            DomainEvent(
                event_type=EVENT_COMPANY_PROFILE_CREATED,
                organization_id=org_id,
                user_id=user_id,
                resource_type="company_profile",
                resource_id=profile.id,
                payload={"company_name": profile.company_name},
            )
        )
        return profile

    async def update_profile(self, profile_id: str, data: dict) -> CompanyProfile:
        profile = await self.get_profile_by_id(profile_id)
        for key, value in data.items():
            if value is not None and hasattr(profile, key):
                setattr(profile, key, value)
        profile.updated_at = datetime.now(timezone.utc)
        return await self.repo.update(profile)
