import re
from typing import Optional

from app.domain.entities.project import Project
from app.domain.events import DomainEvent, EVENT_PROJECT_CREATED
from app.domain.exceptions import EntityNotFoundError
from app.domain.interfaces import ProjectRepository
from app.infrastructure.database.mongodb import get_database
from app.infrastructure.database.mongo_repositories.project_repo import MongoProjectRepository
from app.infrastructure.log.audit import create_audit_log
from app.infrastructure.events.bus import event_bus


class ProjectService:
    def __init__(self, project_repo: Optional[ProjectRepository] = None) -> None:
        self.project_repo = project_repo or MongoProjectRepository()

    async def create_project(self, data: dict, org_id: str, user_id: str) -> Project:
        project = Project(organization_id=org_id, created_by=user_id, **data)
        project = await self.project_repo.create(project)
        await create_audit_log(org_id, user_id, "project.create", "project", project.id)
        await event_bus.publish(
            DomainEvent(
                event_type=EVENT_PROJECT_CREATED,
                organization_id=org_id,
                user_id=user_id,
                resource_type="project",
                resource_id=project.id,
                payload={"name": project.name},
            )
        )
        return project

    async def get_project(self, project_id: str) -> Project:
        project = await self.project_repo.get_by_id(project_id)
        if not project:
            raise EntityNotFoundError("Project", project_id)
        return project

    async def update_project(self, project_id: str, data: dict) -> Project:
        project = await self.get_project(project_id)
        for key, value in data.items():
            if value is not None and hasattr(project, key):
                setattr(project, key, value)
        return await self.project_repo.update(project)

    async def delete_project(self, project_id: str) -> None:
        await self.get_project(project_id)
        await self.project_repo.delete(project_id)

    async def list_projects(
        self, org_id: str, skip: int = 0, limit: int = 100, workspace_id: Optional[str] = None,
        query: Optional[str] = None, status: Optional[str] = None,
        industry: Optional[str] = None, client_id: Optional[str] = None,
        sort_by: str = "created_at", sort_order: str = "desc",
    ) -> list[Project]:
        """List projects with optional search, filtering, and sorting."""
        db = await get_database()
        match: dict = {"organization_id": org_id}
        if workspace_id:
            match["workspace_id"] = workspace_id
        if status:
            match["status"] = status
        if industry:
            match["industry"] = industry
        if client_id:
            match["client_id"] = client_id
        if query:
            sanitized = re.escape(query.strip())
            if sanitized:
                match["$or"] = [
                    {"name": {"$regex": sanitized, "$options": "i"}},
                    {"description": {"$regex": sanitized, "$options": "i"}},
                ]

        sort_field = sort_by if sort_by in ("created_at", "updated_at", "name", "status", "industry", "budget") else "created_at"
        sort_dir = -1 if sort_order.lower() == "desc" else 1

        cursor = db.projects.find(match).sort(sort_field, sort_dir).skip(skip).limit(limit)
        results = []
        async for doc in cursor:
            if "_id" in doc:
                doc["_id"] = str(doc["_id"])
            results.append(Project(**doc))
        return results

    async def count_projects(
        self, org_id: str, workspace_id: Optional[str] = None, query: Optional[str] = None,
        status: Optional[str] = None, industry: Optional[str] = None, client_id: Optional[str] = None,
    ) -> int:
        """Count projects matching the given filters."""
        db = await get_database()
        match: dict = {"organization_id": org_id}
        if workspace_id:
            match["workspace_id"] = workspace_id
        if status:
            match["status"] = status
        if industry:
            match["industry"] = industry
        if client_id:
            match["client_id"] = client_id
        if query:
            sanitized = re.escape(query.strip())
            if sanitized:
                match["$or"] = [
                    {"name": {"$regex": sanitized, "$options": "i"}},
                    {"description": {"$regex": sanitized, "$options": "i"}},
                ]
        return await db.projects.count_documents(match)
