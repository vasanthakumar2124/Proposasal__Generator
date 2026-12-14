import logging
from datetime import datetime, timezone

from bson import ObjectId

from app.domain.events import (
    DomainEvent,
    EVENT_TEMPLATE_CREATED,
    EVENT_TEMPLATE_UPDATED,
    EVENT_TEMPLATE_DELETED,
    EVENT_TEMPLATE_DEFAULT_CHANGED,
)
from app.infrastructure.database.mongodb import get_database
from app.infrastructure.events.bus import event_bus
from app.infrastructure.log.audit import create_audit_log
from app.schemas.template import (
    TemplateCreateRequest,
    TemplateUpdateRequest,
    TemplateResponse,
)
from app.schemas.proposal_document import SectionConfig, default_section_order

logger = logging.getLogger("proposalcraft.template_service")

# Built-in system templates — presented read-only, duplicable into org scope
BUILTIN_TEMPLATES = [
    {
        "name": "Executive Proposal",
        "description": "A concise, decision-focused proposal that gets leadership to a decision fast.",
        "category": "executive",
        "section_order": [
            "cover_page", "table_of_contents", "executive_summary",
            "client_understanding", "proposed_solution", "timeline",
            "pricing", "conclusion",
        ],
    },
    {
        "name": "Full Proposal",
        "description": "A comprehensive proposal covering context, solution, delivery, and pricing.",
        "category": "full",
        "section_order": default_section_order(),
    },
    {
        "name": "RFP Response",
        "description": "RFP-aligned sections that map requirements to coverage for quick compliance review.",
        "category": "rfp",
        "section_order": [
            "cover_page", "table_of_contents", "executive_summary",
            "requirement_analysis", "client_understanding", "proposed_solution",
            "technology_stack", "timeline", "pricing", "sla",
            "security", "terms", "conclusion",
        ],
    },
    {
        "name": "Technical / Consulting",
        "description": "Depth-focused structure for architecture, implementation, and consulting engagements.",
        "category": "technical",
        "section_order": [
            "cover_page", "table_of_contents", "executive_summary",
            "client_understanding", "proposed_solution", "requirement_analysis",
            "module_breakdown", "technology_stack", "timeline",
            "deliverables", "pricing", "conclusion",
        ],
    },
    {
        "name": "Staff Augmentation",
        "description": "Team-focused structure for resourcing, roles, rates, and onboarding.",
        "category": "staffing",
        "section_order": [
            "cover_page", "table_of_contents", "executive_summary",
            "client_understanding", "team", "timeline",
            "pricing", "sla", "conclusion",
        ],
    },
    {
        "name": "Blank / Custom",
        "description": "Start from a clean slate and let the AI scaffold sections for your engagement.",
        "category": "custom",
        "section_order": default_section_order(),
    },
]


class TemplateService:
    """CRUD + default-management for organization-scoped templates."""

    async def _col(self):
        db = await get_database()
        return db.templates

    # ---- CUD operations ---------------------------------------------------

    async def create_template(
        self, data: TemplateCreateRequest, org_id: str, user_id: str
    ) -> TemplateResponse:
        col = await self._col()
        now = datetime.now(timezone.utc)
        section_config = {
            k: SectionConfig(**v.model_dump()) if isinstance(v, SectionConfig) else v
            for k, v in (data.section_config or {}).items()
        }
        doc = {
            "organization_id": org_id,
            "name": data.name,
            "description": data.description,
            "category": data.category,
            "status": "active",
            "version": 1,
            "is_default": False,
            "is_system": False,
            "section_order": data.section_order,
            "section_config": section_config,
            "theme": data.theme,
            "branding": data.branding.model_dump(),
            "cover": data.cover.model_dump(),
            "header": data.header.model_dump(),
            "footer": data.footer.model_dump(),
            "page_settings": data.page_settings.model_dump(),
            "created_by": user_id,
            "updated_by": user_id,
            "created_at": now,
            "updated_at": now,
        }
        result = await col.insert_one(doc)
        doc["_id"] = result.inserted_id

        await create_audit_log(org_id, user_id, "template.create", "template", str(doc["_id"]))
        await event_bus.publish(DomainEvent(
            event_type=EVENT_TEMPLATE_CREATED,
            organization_id=org_id,
            user_id=user_id,
            resource_type="template",
            resource_id=str(doc["_id"]),
            payload={"name": data.name},
        ))
        return self._to_response(doc)

    async def list_templates(
        self, org_id: str, *, skip: int = 0, limit: int = 50, status: str | None = None
    ) -> list[TemplateResponse]:
        col = await self._col()
        query: dict = {"organization_id": org_id}
        if status:
            query["status"] = status
        cursor = col.find(query).sort("updated_at", -1).skip(skip).limit(limit)
        return [self._to_response(d) async for d in cursor]

    async def list_system_templates(self) -> list[TemplateResponse]:
        col = await self._col()
        cursor = col.find({"is_system": True}).sort("name", 1)
        return [self._to_response(d) async for d in cursor]

    async def get_template(self, template_id: str, org_id: str) -> TemplateResponse:
        col = await self._col()
        doc = await col.find_one({"_id": ObjectId(template_id), "organization_id": org_id})
        if not doc:
            doc = await col.find_one({"_id": ObjectId(template_id), "is_system": True})
        if not doc:
            from app.domain.exceptions import EntityNotFoundError
            raise EntityNotFoundError("Template", template_id)
        return self._to_response(doc)

    async def update_template(
        self, template_id: str, data: TemplateUpdateRequest, org_id: str, user_id: str
    ) -> TemplateResponse:
        col = await self._col()
        update_fields: dict = {}
        for field_name, value in data.model_dump(exclude_unset=True).items():
            if field_name in ("branding", "cover", "header", "footer", "page_settings"):
                if value is not None:
                    update_fields[field_name] = value
            elif field_name == "section_config":
                if value is not None:
                    update_fields[field_name] = {
                        k: SectionConfig(**v).model_dump() if isinstance(v, dict) else v
                        for k, v in value.items()
                    }
            else:
                update_fields[field_name] = value

        if not update_fields:
            from app.domain.exceptions import EntityNotFoundError
            doc = await col.find_one({"_id": ObjectId(template_id), "organization_id": org_id})
            if not doc:
                raise EntityNotFoundError("Template", template_id)
            return self._to_response(doc)

        update_fields["updated_by"] = user_id
        update_fields["updated_at"] = datetime.now(timezone.utc)
        update_fields["$inc"] = {"version": 1}

        result = await col.find_one_and_update(
            {"_id": ObjectId(template_id), "organization_id": org_id, "is_system": False},
            {"$set": update_fields, "$inc": {"version": 1}},
            return_document=True,
        )
        if not result:
            from app.domain.exceptions import EntityNotFoundError
            raise EntityNotFoundError("Template", template_id)

        await create_audit_log(org_id, user_id, "template.update", "template", template_id)
        await event_bus.publish(DomainEvent(
            event_type=EVENT_TEMPLATE_UPDATED,
            organization_id=org_id,
            user_id=user_id,
            resource_type="template",
            resource_id=template_id,
            payload={"name": result.get("name", "")},
        ))
        return self._to_response(result)

    async def delete_template(self, template_id: str, org_id: str, user_id: str) -> bool:
        col = await self._col()
        doc = await col.find_one({"_id": ObjectId(template_id), "organization_id": org_id, "is_system": False})
        if not doc:
            from app.domain.exceptions import EntityNotFoundError
            raise EntityNotFoundError("Template", template_id)

        if doc.get("is_default"):
            cursor = col.find({
                "organization_id": org_id,
                "_id": {"$ne": ObjectId(template_id)},
            }).sort("updated_at", -1).limit(1)
            replacement = None
            async for candidate in cursor:
                replacement = candidate
                break
            if replacement:
                await col.update_one({"_id": replacement["_id"]}, {"$set": {"is_default": True}})
            else:
                await col.update_one({"_id": ObjectId(template_id)}, {"$set": {"is_default": False}})

        await col.delete_one({"_id": ObjectId(template_id)})
        await create_audit_log(org_id, user_id, "template.delete", "template", template_id)
        await event_bus.publish(DomainEvent(
            event_type=EVENT_TEMPLATE_DELETED,
            organization_id=org_id,
            user_id=user_id,
            resource_type="template",
            resource_id=template_id,
            payload={"name": doc.get("name", "")},
        ))
        return True

    # ---- Duplication ------------------------------------------------------

    async def duplicate_template(
        self, template_id: str, org_id: str, user_id: str, name: str | None = None
    ) -> TemplateResponse:
        col = await self._col()
        source = await col.find_one({"_id": ObjectId(template_id)})
        if not source:
            from app.domain.exceptions import EntityNotFoundError
            raise EntityNotFoundError("Template", template_id)

        is_system = source.get("is_system", False)
        if not is_system and source.get("organization_id") != org_id:
            from app.domain.exceptions import EntityNotFoundError
            raise EntityNotFoundError("Template", template_id)

        now = datetime.now(timezone.utc)
        new_doc = {
            "organization_id": org_id,
            "name": name or f"{source['name']} — Copy",
            "description": source.get("description", ""),
            "category": source.get("category", "custom"),
            "status": "active",
            "version": 1,
            "is_default": False,
            "is_system": False,
            "section_order": list(source.get("section_order", default_section_order())),
            "section_config": dict(source.get("section_config", {})),
            "theme": source.get("theme", "default"),
            "branding": dict(source.get("branding", {})),
            "cover": dict(source.get("cover", {})),
            "header": dict(source.get("header", {})),
            "footer": dict(source.get("footer", {})),
            "page_settings": dict(source.get("page_settings", {})),
            "created_by": user_id,
            "updated_by": user_id,
            "created_at": now,
            "updated_at": now,
        }
        result = await col.insert_one(new_doc)
        new_doc["_id"] = result.inserted_id

        await create_audit_log(org_id, user_id, "template.duplicate", "template", str(result.inserted_id))
        await event_bus.publish(DomainEvent(
            event_type=EVENT_TEMPLATE_CREATED,
            organization_id=org_id,
            user_id=user_id,
            resource_type="template",
            resource_id=str(result.inserted_id),
            payload={"name": new_doc["name"]},
        ))
        return self._to_response(new_doc)

    # ---- Default management -----------------------------------------------

    async def set_default(self, template_id: str, org_id: str, user_id: str) -> TemplateResponse:
        col = await self._col()
        doc = await col.find_one({"_id": ObjectId(template_id), "organization_id": org_id})
        if not doc:
            from app.domain.exceptions import EntityNotFoundError
            raise EntityNotFoundError("Template", template_id)

        await col.update_many(
            {"organization_id": org_id, "is_default": True},
            {"$set": {"is_default": False}},
        )
        await col.update_one(
            {"_id": ObjectId(template_id)},
            {"$set": {"is_default": True, "updated_at": datetime.now(timezone.utc)}},
        )
        await create_audit_log(org_id, user_id, "template.set_default", "template", template_id)
        await event_bus.publish(DomainEvent(
            event_type=EVENT_TEMPLATE_DEFAULT_CHANGED,
            organization_id=org_id,
            user_id=user_id,
            resource_type="template",
            resource_id=template_id,
            payload={"name": doc.get("name", "")},
        ))
        updated = await col.find_one({"_id": ObjectId(template_id)})
        return self._to_response(updated)

    # ---- Instantiate (copy config into a new proposal document) -----------

    async def instantiate_template(
        self, template_id: str, org_id: str
    ) -> dict:
        """Return a ProposalDocument-compatible dict from the template.

        The caller creates a new proposal from this dict — no live reference.
        """
        col = await self._col()
        doc = await col.find_one({"_id": ObjectId(template_id)})
        if not doc:
            from app.domain.exceptions import EntityNotFoundError
            raise EntityNotFoundError("Template", template_id)

        if not doc.get("is_system") and doc.get("organization_id") != org_id:
            from app.domain.exceptions import EntityNotFoundError
            raise EntityNotFoundError("Template", template_id)

        return {
            "template_id": str(doc["_id"]),
            "theme": doc.get("theme", "default"),
            "section_order": doc.get("section_order", default_section_order()),
            "section_config": doc.get("section_config", {}),
            "branding": doc.get("branding", {}),
            "cover": doc.get("cover", {}),
            "header": doc.get("header", {}),
            "footer": doc.get("footer", {}),
            "page_settings": doc.get("page_settings", {}),
        }

    # ---- Helpers ----------------------------------------------------------

    @staticmethod
    def _to_response(doc: dict) -> TemplateResponse:
        doc_id = str(doc["_id"])
        return TemplateResponse(
            id=doc_id,
            organization_id=doc.get("organization_id", ""),
            name=doc.get("name", ""),
            description=doc.get("description", ""),
            category=doc.get("category", "custom"),
            status=doc.get("status", "active"),
            version=doc.get("version", 1),
            is_default=doc.get("is_default", False),
            is_system=doc.get("is_system", False),
            section_order=doc.get("section_order", default_section_order()),
            section_config={
                k: SectionConfig(**v) if isinstance(v, dict) else v
                for k, v in doc.get("section_config", {}).items()
            },
            theme=doc.get("theme", "default"),
            branding=doc.get("branding", {}),
            cover=doc.get("cover", {}),
            header=doc.get("header", {}),
            footer=doc.get("footer", {}),
            page_settings=doc.get("page_settings", {}),
            created_by=doc.get("created_by", ""),
            updated_by=doc.get("updated_by", ""),
            created_at=doc.get("created_at", datetime.now(timezone.utc)),
            updated_at=doc.get("updated_at", datetime.now(timezone.utc)),
        )


template_service = TemplateService()
