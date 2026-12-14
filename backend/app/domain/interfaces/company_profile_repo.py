from abc import ABC, abstractmethod
from typing import Optional

from app.domain.entities.company_profile import CompanyProfile


class CompanyProfileRepository(ABC):
    @abstractmethod
    async def create(self, profile: CompanyProfile) -> CompanyProfile:
        pass

    @abstractmethod
    async def get_by_id(self, profile_id: str) -> Optional[CompanyProfile]:
        pass

    @abstractmethod
    async def get_by_organization(self, org_id: str) -> Optional[CompanyProfile]:
        pass

    @abstractmethod
    async def update(self, profile: CompanyProfile) -> CompanyProfile:
        pass
