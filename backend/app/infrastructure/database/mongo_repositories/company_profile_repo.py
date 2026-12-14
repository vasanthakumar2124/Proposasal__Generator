from typing import Optional
from bson import ObjectId

from app.domain.entities.company_profile import CompanyProfile
from app.domain.interfaces import CompanyProfileRepository
from app.infrastructure.database.mongodb import get_database


class MongoClientCompanyProfileRepository(CompanyProfileRepository):
    async def _collection(self):
        db = await get_database()
        return db["company_profiles"]

    async def create(self, profile: CompanyProfile) -> CompanyProfile:
        col = await self._collection()
        data = profile.model_dump(exclude={"id"}, by_alias=False)
        result = await col.insert_one(data)
        profile.id = str(result.inserted_id)
        return profile

    async def get_by_id(self, profile_id: str) -> Optional[CompanyProfile]:
        col = await self._collection()
        data = await col.find_one({"_id": ObjectId(profile_id)})
        return CompanyProfile(**data) if data else None

    async def get_by_organization(self, org_id: str) -> Optional[CompanyProfile]:
        col = await self._collection()
        data = await col.find_one({"organization_id": org_id, "status": "active"})
        return CompanyProfile(**data) if data else None

    async def update(self, profile: CompanyProfile) -> CompanyProfile:
        col = await self._collection()
        data = profile.model_dump(exclude={"id"}, by_alias=False)
        await col.update_one({"_id": ObjectId(profile.id)}, {"$set": data})
        return profile
