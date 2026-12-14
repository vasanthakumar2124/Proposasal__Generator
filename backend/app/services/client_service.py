import re
from typing import Optional

from app.domain.entities.client import Client
from app.domain.events import DomainEvent, EVENT_CLIENT_CREATED
from app.domain.exceptions import EntityNotFoundError
from app.domain.interfaces import ClientRepository
from app.infrastructure.database.mongodb import get_database
from app.infrastructure.database.mongo_repositories.client_repo import MongoClientRepository
from app.infrastructure.log.audit import create_audit_log
from app.infrastructure.events.bus import event_bus


class ClientService:
    def __init__(self, client_repo: Optional[ClientRepository] = None) -> None:
        self.client_repo = client_repo or MongoClientRepository()

    async def create_client(self, data: dict, org_id: str, user_id: str) -> Client:
        client = Client(organization_id=org_id, created_by=user_id, **data)
        client = await self.client_repo.create(client)
        await create_audit_log(org_id, user_id, "client.create", "client", client.id)
        await event_bus.publish(
            DomainEvent(
                event_type=EVENT_CLIENT_CREATED,
                organization_id=org_id,
                user_id=user_id,
                resource_type="client",
                resource_id=client.id,
                payload={"name": client.name},
            )
        )
        return client

    async def get_client(self, client_id: str) -> Client:
        client = await self.client_repo.get_by_id(client_id)
        if not client or client.status != "active":
            raise EntityNotFoundError("Client", client_id)
        return client

    async def update_client(self, client_id: str, data: dict) -> Client:
        client = await self.get_client(client_id)
        for key, value in data.items():
            if value is not None and hasattr(client, key):
                setattr(client, key, value)
        return await self.client_repo.update(client)

    async def delete_client(self, client_id: str) -> None:
        await self.get_client(client_id)
        await self.client_repo.delete(client_id)

    async def list_clients(
        self, org_id: str, skip: int = 0, limit: int = 100,
        query: Optional[str] = None, industry: Optional[str] = None,
        status: Optional[str] = None, sort_by: str = "created_at", sort_order: str = "desc",
    ) -> list[Client]:
        """List clients with optional search, filtering, and sorting."""
        db = await get_database()
        match: dict = {"organization_id": org_id}
        if status:
            match["status"] = status
        elif not status:
            match["status"] = "active"
        if industry:
            match["industry"] = industry
        if query:
            sanitized = re.escape(query.strip())
            if sanitized:
                match["$or"] = [
                    {"name": {"$regex": sanitized, "$options": "i"}},
                    {"contact_name": {"$regex": sanitized, "$options": "i"}},
                    {"industry": {"$regex": sanitized, "$options": "i"}},
                ]

        sort_field = sort_by if sort_by in ("created_at", "updated_at", "name", "industry") else "created_at"
        sort_dir = -1 if sort_order.lower() == "desc" else 1

        cursor = db.clients.find(match).sort(sort_field, sort_dir).skip(skip).limit(limit)
        results = []
        async for doc in cursor:
            if "_id" in doc:
                doc["_id"] = str(doc["_id"])
            results.append(Client(**doc))
        return results

    async def count_clients(
        self, org_id: str, query: Optional[str] = None, industry: Optional[str] = None,
        status: Optional[str] = None,
    ) -> int:
        """Count clients matching the given filters."""
        db = await get_database()
        match: dict = {"organization_id": org_id}
        if status:
            match["status"] = status
        elif not status:
            match["status"] = "active"
        if industry:
            match["industry"] = industry
        if query:
            sanitized = re.escape(query.strip())
            if sanitized:
                match["$or"] = [
                    {"name": {"$regex": sanitized, "$options": "i"}},
                    {"contact_name": {"$regex": sanitized, "$options": "i"}},
                    {"industry": {"$regex": sanitized, "$options": "i"}},
                ]
        return await db.clients.count_documents(match)
