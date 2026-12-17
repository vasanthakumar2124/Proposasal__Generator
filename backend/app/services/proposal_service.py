import logging
import re
from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId

from app.config.constants import ProposalStatus
from app.domain.entities.proposal import Proposal
from app.domain.events import (
    DomainEvent,
    EVENT_PROPOSAL_CREATED,
    EVENT_PROPOSAL_STATUS_CHANGED,
    EVENT_PROPOSAL_OUTCOME_CHANGED,
)
from app.domain.exceptions import EntityNotFoundError
from app.domain.interfaces import ProposalRepository
from app.infrastructure.database.mongodb import get_database
from app.infrastructure.database.mongo_repositories.proposal_repo import MongoProposalRepository
from app.infrastructure.log.audit import create_audit_log
from app.infrastructure.events.bus import event_bus
from app.lifecycle.machine import transition
from app.services.kb_sync_service import kb_sync_service
from app.services.proposal_version_service import ProposalVersionService
from app.schemas.proposal_document import (
    ProposalDocument,
    SectionConfig,
    apply_document_patch,
    build_document_from_legacy as _build_legacy_document,
    build_proposal_sections,
    with_canonical_order,
)

# Proposal docs live in one of two collections: AI-generated (raw dict docs
# created by the v2 generation worker) or manually created (Proposal entities).
# Lifecycle operations are agnostic to which, matching the collab/version
# services.
_PROPOSAL_COLLECTIONS = ("generated_proposals", "proposals")
_ACTIVE_PROPOSAL_FILTER = {"is_archived": {"$ne": True}, "status": {"$ne": "archived"}}


class ProposalService:
    def __init__(self, proposal_repo: Optional[ProposalRepository] = None) -> None:
        self.proposal_repo = proposal_repo or MongoProposalRepository()
        self.version_service = ProposalVersionService()

    async def create_proposal(self, data: dict, org_id: str, user_id: str) -> Proposal:
        proposal = Proposal(organization_id=org_id, created_by=user_id, **data)
        proposal = await self.proposal_repo.create(proposal)
        await create_audit_log(org_id, user_id, "proposal.create", "proposal", proposal.id)
        await event_bus.publish(
            DomainEvent(
                event_type=EVENT_PROPOSAL_CREATED,
                organization_id=org_id,
                user_id=user_id,
                resource_type="proposal",
                resource_id=proposal.id,
                payload={"title": proposal.title},
            )
        )
        return proposal

    async def _locate(self, proposal_id: str) -> tuple[str, dict]:
        """Return ``(collection, doc)`` for a tenant proposal stored in either
        the generated or the manual proposals collection."""
        db = await get_database()
        oid = ObjectId(proposal_id)
        for name in _PROPOSAL_COLLECTIONS:
            doc = await db[name].find_one({"_id": oid, **_ACTIVE_PROPOSAL_FILTER})
            if doc:
                return name, doc
        raise EntityNotFoundError("Proposal", proposal_id)

    async def _locate_org(self, proposal_id: str, org_id: str) -> tuple[str, dict]:
        """Collection-agnostic lookup scoped to the organization. Mirrors the
        org-scoped lookup used by the version/collab services; raises
        EntityNotFoundError when the doc is missing or owned by another org."""
        db = await get_database()
        oid = ObjectId(proposal_id)
        for name in _PROPOSAL_COLLECTIONS:
            doc = await db[name].find_one({"_id": oid, "organization_id": org_id, **_ACTIVE_PROPOSAL_FILTER})
            if doc:
                return name, doc
        raise EntityNotFoundError("Proposal", proposal_id)

    @staticmethod
    def build_document_from_legacy(raw: dict, title: str = "") -> dict:
        """Materialize a canonical document definition from a legacy proposal
        doc (no embedded ``document`` block yet)."""
        return _build_legacy_document(raw=raw, title=title or raw.get("title", "")).model_dump()

    async def get_document(self, proposal_id: str, org_id: str) -> dict:
        """Return the editor payload for a proposal: raw sections plus the
        canonical ProposalDocument definition (materializing a legacy one when
        the proposal predates the editor) and typed section projections."""
        _, raw = await self._locate_org(proposal_id, org_id)
        sections = raw.get("sections") or {}
        doc_raw = raw.get("document")
        if isinstance(doc_raw, dict) and doc_raw:
            document = ProposalDocument(**doc_raw)
        else:
            document = _build_legacy_document(raw=raw, title=raw.get("title", ""))
        document = with_canonical_order(document, sections)
        return {
            "_id": proposal_id,
            "organization_id": raw.get("organization_id", org_id),
            "project_id": raw.get("project_id"),
            "client_id": raw.get("client_id"),
            "title": raw.get("title", "Untitled"),
            "version": raw.get("version", 1),
            "status": raw.get("status", "draft"),
            "sections": sections,
            "document": document.model_dump(),
            "sections_typed": [s.model_dump() for s in build_proposal_sections(sections, document)],
        }

    async def save_document(self, proposal_id: str, org_id: str, patch: dict, user_id: str) -> Proposal:
        """Apply a sparse editor patch (document definition + optional title)
        and snapshot a version carrying the full document block.

        Autosave-safety: patches that result in no meaningful change are
        detected and return the current proposal WITHOUT persisting or creating
        a version."""
        _, raw = await self._locate_org(proposal_id, org_id)
        sections = raw.get("sections") or {}
        doc_raw = raw.get("document")
        if isinstance(doc_raw, dict) and doc_raw:
            reference = ProposalDocument(**doc_raw)
        else:
            reference = _build_legacy_document(raw=raw, title=raw.get("title", ""))
        reference = with_canonical_order(reference, sections)

        doc_patch = patch.get("document")
        candidate = (
            apply_document_patch(reference, doc_patch)
            if isinstance(doc_patch, dict) and doc_patch
            else reference
        )

        current_title = raw.get("title") or ""
        new_title = patch.get("title")
        candidate_title = (
            new_title.strip()
            if isinstance(new_title, str) and new_title.strip()
            else current_title
        )

        if candidate.model_dump() == reference.model_dump() and candidate_title == current_title:
            return self._to_entity(raw)  # no-op: don't persist, don't version

        proposal = self._to_entity(raw)
        if candidate_title != current_title:
            proposal.title = candidate_title
        proposal.sections = sections
        proposal.document = candidate.model_dump()
        proposal.updated_at = datetime.now(timezone.utc)
        updated = await self._persist(proposal)
        await self.version_service.create_version(
            proposal_id,
            proposal.organization_id,
            user_id,
            title=proposal.title,
            sections=proposal.sections,
            document=proposal.document,
            note="document edited",
        )
        return updated

    async def patch_section(
        self, proposal_id: str, org_id: str, section_id: str, patch: dict, user_id: str
    ) -> Proposal:
        """Update one section's content and/or editor config (visibility, lock,
        page break, notes) in a single versioned operation. Unknown sections
        raise EntityNotFoundError."""
        _, raw = await self._locate_org(proposal_id, org_id)
        sections = raw.get("sections") or {}
        if section_id not in sections:
            raise EntityNotFoundError("Section", section_id)

        doc_raw = raw.get("document")
        if isinstance(doc_raw, dict) and doc_raw:
            document = ProposalDocument(**doc_raw)
        else:
            document = _build_legacy_document(raw=raw, title=raw.get("title", ""))
        document = with_canonical_order(document, sections)

        cfg = document.section_config.get(section_id)
        if cfg is None:
            cfg = SectionConfig()
        for field in ("visible", "locked", "page_break"):
            if field in patch:
                setattr(cfg, field, bool(patch[field]))
        for field in ("generated_by", "note"):
            if field in patch and isinstance(patch[field], str):
                setattr(cfg, field, patch[field])
        document.section_config[section_id] = cfg

        if "content" in patch:
            if patch["content"] is None:
                raise ValueError("Section content must not be null")
            sections[section_id] = patch["content"]

        proposal = self._to_entity(raw)
        proposal.sections = sections
        proposal.document = document.model_dump()
        proposal.updated_at = datetime.now(timezone.utc)
        updated = await self._persist(proposal)
        await self.version_service.create_version(
            proposal_id,
            proposal.organization_id,
            user_id,
            title=proposal.title,
            sections=proposal.sections,
            document=proposal.document,
            note=f"edited section: {section_id}",
        )
        return updated

    async def reorder_sections(
        self, proposal_id: str, org_id: str, new_order: list[str], user_id: str
    ) -> Proposal:
        """Set the canonical section_order. The submitted list must contain
        exactly the known sections (present + catalog), with no duplicates or
        unknowns — anything else raises ValueError."""
        _, raw = await self._locate_org(proposal_id, org_id)
        sections = raw.get("sections") or {}
        doc_raw = raw.get("document")
        if isinstance(doc_raw, dict) and doc_raw:
            document = ProposalDocument(**doc_raw)
        else:
            document = _build_legacy_document(raw=raw, title=raw.get("title", ""))
        canonical = with_canonical_order(document, sections).section_order

        if len(new_order) != len(set(new_order)):
            raise ValueError("Section order must not contain duplicates")
        canonical_set = set(canonical)
        unknown = [k for k in new_order if k not in canonical_set]
        if unknown:
            raise ValueError(f"Unknown section ids: {unknown}")
        missing = [k for k in canonical if k not in new_order]
        if missing:
            raise ValueError(
                f"Section order must include every known section; missing: {missing}"
            )
        if len(new_order) != len(canonical):
            raise ValueError("Section order contains ids outside the known set")

        if list(new_order) == document.section_order:
            return self._to_entity(raw)  # no-op reorder

        proposal = self._to_entity(raw)
        proposal.sections = sections
        proposal.document = document.model_copy(update={"section_order": list(new_order)}).model_dump()
        proposal.updated_at = datetime.now(timezone.utc)
        updated = await self._persist(proposal)
        await self.version_service.create_version(
            proposal_id,
            proposal.organization_id,
            user_id,
            title=proposal.title,
            sections=proposal.sections,
            document=proposal.document,
            note="section order changed",
        )
        return updated

    @staticmethod
    def _to_entity(raw: dict) -> Proposal:
        if "_id" in raw:
            raw = {**raw, "_id": str(raw["_id"])}
        return Proposal(**raw)

    async def get_proposal(self, proposal_id: str) -> Proposal:
        _, raw = await self._locate(proposal_id)
        return self._to_entity(raw)

    async def _persist(self, proposal: Proposal) -> Proposal:
        """Write the entity back to whichever collection owns it."""
        col_name, _ = await self._locate(proposal.id)
        db = await get_database()
        data = proposal.model_dump(exclude={"id"}, by_alias=False)
        await db[col_name].update_one({"_id": ObjectId(proposal.id)}, {"$set": data})
        return proposal

    async def update_proposal(self, proposal_id: str, data: dict) -> Proposal:
        proposal = await self.get_proposal(proposal_id)
        for key, value in data.items():
            if value is not None and hasattr(proposal, key):
                setattr(proposal, key, value)
        proposal.updated_at = datetime.now(timezone.utc)
        updated = await self._persist(proposal)
        await self.version_service.create_version(
            proposal_id,
            proposal.organization_id,
            proposal.created_by,
            title=proposal.title,
            sections=proposal.sections,
            note="edited",
        )
        return updated

    async def transition_status(self, proposal_id: str, target: str, user_id: str) -> Proposal:
        """Move a proposal through the lifecycle state machine, recording
        each transition as an activity event."""
        proposal = await self.get_proposal(proposal_id)
        current = proposal.status.value if hasattr(proposal.status, "value") else str(proposal.status)
        transition(current, target)
        proposal.status = ProposalStatus(target)
        if target == "approved":
            proposal.approved_by = user_id
        proposal.updated_at = datetime.now(timezone.utc)
        updated = await self._persist(proposal)
        await event_bus.publish(
            DomainEvent(
                event_type=EVENT_PROPOSAL_STATUS_CHANGED,
                organization_id=proposal.organization_id,
                user_id=user_id,
                resource_type="proposal",
                resource_id=proposal_id,
                payload={"from": current, "to": target},
            )
        )
        if target in ("approved", "sent"):
            await kb_sync_service.sync_finalized(
                proposal.organization_id,
                proposal_id,
                proposal.title,
                proposal.sections,
                outcome=proposal.outcome or "pending",
                client_id=proposal.client_id,
                user_id=user_id,
            )
        return updated

    async def delete_proposal(self, proposal_id: str) -> None:
        col_name, _ = await self._locate(proposal_id)
        db = await get_database()
        await db[col_name].update_one(
            {"_id": ObjectId(proposal_id)},
            {"$set": {"is_archived": True, "archived_at": datetime.now(timezone.utc)}},
        )

    @staticmethod
    def _build_list_match(
        org_id: str,
        status: Optional[str] = None,
        query: Optional[str] = None,
        outcome: Optional[str] = None,
        client_id: Optional[str] = None,
        project_id: Optional[str] = None,
    ) -> dict:
        match: dict = {"organization_id": org_id, **_ACTIVE_PROPOSAL_FILTER}
        if status:
            match["status"] = status
        if outcome:
            match["outcome"] = outcome
        if client_id:
            match["client_id"] = client_id
        if project_id:
            match["project_id"] = project_id
        if query:
            sanitized = re.escape(query.strip())
            if sanitized:
                match["$or"] = [{"title": {"$regex": sanitized, "$options": "i"}}]
        return match

    async def list_proposals(
        self, org_id: str, skip: int = 0, limit: int = 100, status: Optional[str] = None,
        query: Optional[str] = None, outcome: Optional[str] = None,
        client_id: Optional[str] = None, project_id: Optional[str] = None,
        sort_by: str = "created_at", sort_order: str = "desc",
    ) -> list[Proposal]:
        """List proposals with optional search, filtering, and sorting."""
        db = await get_database()
        match = self._build_list_match(org_id, status=status, query=query, outcome=outcome, client_id=client_id, project_id=project_id)

        sort_field = sort_by if sort_by in ("created_at", "updated_at", "title", "status", "outcome") else "created_at"
        sort_dir = -1 if sort_order.lower() == "desc" else 1

        results = []
        for col_name in _PROPOSAL_COLLECTIONS:
            cursor = db[col_name].find(match).sort(sort_field, sort_dir).skip(skip).limit(limit)
            async for doc in cursor:
                results.append(self._to_entity(doc))

        results.sort(
            key=lambda p: getattr(p, sort_field, p.created_at) or p.created_at,
            reverse=(sort_dir == -1),
        )
        return results[:limit]

    async def count_proposals(
        self, org_id: str, status: Optional[str] = None, query: Optional[str] = None,
        outcome: Optional[str] = None, client_id: Optional[str] = None, project_id: Optional[str] = None,
    ) -> int:
        """Count proposals matching the given filters."""
        db = await get_database()
        match = self._build_list_match(org_id, status=status, query=query, outcome=outcome, client_id=client_id, project_id=project_id)

        total = 0
        for col_name in _PROPOSAL_COLLECTIONS:
            total += await db[col_name].count_documents(match)
        return total

    async def set_outcome(self, proposal_id: str, outcome: str, notes: Optional[str], user_id: str) -> Proposal:
        """Record a won/lost/no-decision outcome on a proposal."""
        if outcome not in ("won", "lost", "no_decision"):
            raise ValueError(f"Invalid outcome: {outcome}")
        proposal = await self.get_proposal(proposal_id)
        proposal.outcome = outcome
        proposal.outcome_recorded_at = datetime.now(timezone.utc)
        proposal.outcome_notes = notes
        proposal.updated_at = datetime.now(timezone.utc)
        updated = await self._persist(proposal)
        await event_bus.publish(
            DomainEvent(
                event_type=EVENT_PROPOSAL_OUTCOME_CHANGED,
                organization_id=proposal.organization_id,
                user_id=user_id,
                resource_type="proposal",
                resource_id=proposal_id,
                payload={"outcome": outcome, "notes": notes},
            )
        )
        await kb_sync_service.update_outcome(proposal.organization_id, proposal_id, outcome)
        return updated

    async def update_section(self, proposal_id: str, section_name: str, content: dict) -> Proposal:
        proposal = await self.get_proposal(proposal_id)
        proposal.sections[section_name] = content
        proposal.updated_at = datetime.now(timezone.utc)
        updated = await self._persist(proposal)
        await self.version_service.create_version(
            proposal_id,
            proposal.organization_id,
            proposal.created_by,
            title=proposal.title,
            sections=proposal.sections,
            note=f"edited section: {section_name}",
        )
        return updated