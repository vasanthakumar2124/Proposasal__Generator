"""Collaboration layer: per-section review comments and read-only share
links for proposals.

Comments are org-scoped and reference a proposal + optional section so teams
can review and discuss without leaving the proposal view. Shares mint a
random token that grants anonymous read-only access to a proposal's content
until revoked or expired.
"""

import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from bson import ObjectId

from app.domain.events import (
    DomainEvent,
    EVENT_PROPOSAL_COMMENT_ADDED,
    EVENT_PROPOSAL_SHARE_CREATED,
)
from app.domain.exceptions import EntityNotFoundError
from app.infrastructure.database.mongodb import get_database
from app.infrastructure.events.bus import event_bus

logger = logging.getLogger("proposalcraft.collab")

SHARE_TOKEN_BYTES = 32
SHARE_DEFAULT_DAYS = 7
COMMENTS_COLLECTION = "proposal_comments"
SHARES_COLLECTION = "proposal_shares"
_PROPOSAL_COLLECTIONS = ("generated_proposals", "proposals")


class ProposalCollabService:
    async def _comments(self):
        return (await get_database())[COMMENTS_COLLECTION]

    async def _shares(self):
        return (await get_database())[SHARES_COLLECTION]

    async def _locate(self, proposal_id: str, org_id: str) -> dict:
        db = await get_database()
        oid = ObjectId(proposal_id)
        for name in _PROPOSAL_COLLECTIONS:
            doc = await db[name].find_one({"_id": oid, "organization_id": org_id})
            if doc:
                return doc
        raise EntityNotFoundError("Proposal", proposal_id)

    # ---- comments -----------------------------------------------------

    async def add_comment(
        self,
        org_id: str,
        proposal_id: str,
        user_id: str,
        text: str,
        section: Optional[str] = None,
    ) -> dict:
        await self._locate(proposal_id, org_id)
        comment = {
            "_id": ObjectId(),
            "proposal_id": proposal_id,
            "organization_id": org_id,
            "author_id": user_id,
            "section": section,
            "text": text,
            "resolved": False,
            "created_at": datetime.now(timezone.utc),
        }
        await (await self._comments()).insert_one(comment)
        comment["_id"] = str(comment["_id"])
        await event_bus.publish(
            DomainEvent(
                event_type=EVENT_PROPOSAL_COMMENT_ADDED,
                organization_id=org_id,
                user_id=user_id,
                resource_type="proposal",
                resource_id=proposal_id,
                payload={"section": section},
            )
        )
        return comment

    async def list_comments(self, org_id: str, proposal_id: str) -> list[dict]:
        await self._locate(proposal_id, org_id)
        cursor = (
            (await self._comments())
            .find({"proposal_id": proposal_id, "organization_id": org_id})
            .sort("created_at", 1)
        )
        items = []
        async for c in cursor:
            c["_id"] = str(c["_id"])
            items.append(c)
        return items

    async def resolve_comment(
        self, org_id: str, proposal_id: str, comment_id: str, resolved: bool = True
    ) -> dict:
        await self._locate(proposal_id, org_id)
        comments = await self._comments()
        result = await comments.find_one_and_update(
            {
                "_id": ObjectId(comment_id),
                "proposal_id": proposal_id,
                "organization_id": org_id,
            },
            {"$set": {"resolved": resolved, "updated_at": datetime.now(timezone.utc)}},
            return_document=True,
        )
        if not result:
            raise EntityNotFoundError("Proposal comment", comment_id)
        result["_id"] = str(result["_id"])
        return result

    # ---- share links --------------------------------------------------

    async def create_share(
        self,
        org_id: str,
        proposal_id: str,
        user_id: str,
        expires_in_days: int = SHARE_DEFAULT_DAYS,
    ) -> dict:
        await self._locate(proposal_id, org_id)
        token = secrets.token_urlsafe(SHARE_TOKEN_BYTES)
        share = {
            "_id": ObjectId(),
            "proposal_id": proposal_id,
            "organization_id": org_id,
            "token": token,
            "created_by": user_id,
            "revoked": False,
            "expires_at": datetime.now(timezone.utc) + timedelta(days=expires_in_days),
            "created_at": datetime.now(timezone.utc),
        }
        await (await self._shares()).insert_one(share)
        share["_id"] = str(share["_id"])
        await event_bus.publish(
            DomainEvent(
                event_type=EVENT_PROPOSAL_SHARE_CREATED,
                organization_id=org_id,
                user_id=user_id,
                resource_type="proposal",
                resource_id=proposal_id,
                payload={"expires_in_days": expires_in_days},
            )
        )
        return share

    async def list_shares(self, org_id: str, proposal_id: str) -> list[dict]:
        await self._locate(proposal_id, org_id)
        cursor = (
            (await self._shares())
            .find({"proposal_id": proposal_id, "organization_id": org_id})
            .sort("created_at", -1)
        )
        items = []
        async for s in cursor:
            s["_id"] = str(s["_id"])
            items.append(s)
        return items

    async def revoke_share(self, org_id: str, proposal_id: str, share_id: str) -> dict:
        await self._locate(proposal_id, org_id)
        shares = await self._shares()
        result = await shares.find_one_and_update(
            {
                "_id": ObjectId(share_id),
                "proposal_id": proposal_id,
                "organization_id": org_id,
            },
            {"$set": {"revoked": True, "revoked_at": datetime.now(timezone.utc)}},
            return_document=True,
        )
        if not result:
            raise EntityNotFoundError("Proposal share", share_id)
        result["_id"] = str(result["_id"])
        return result

    async def get_public_share(self, token: str) -> dict:
        """Resolve a share token to read-only proposal content. No auth
        required — the token IS the credential. Returns rendered HTML
        using the canonical rendering pipeline for full parity with
        preview and PDF export."""
        share = await (await self._shares()).find_one({"token": token})
        if not share:
            raise EntityNotFoundError("Share link", "")
        if share.get("revoked"):
            raise EntityNotFoundError("Share link", "")
        if share.get("expires_at"):
            expires_at = share["expires_at"]
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if expires_at < datetime.now(timezone.utc):
                raise EntityNotFoundError("Share link", "")

        db = await get_database()
        proposal = None
        for name in _PROPOSAL_COLLECTIONS:
            doc = await db[name].find_one(
                {"_id": ObjectId(share["proposal_id"]), "organization_id": share["organization_id"]}
            )
            if doc:
                proposal = doc
                break
        if not proposal:
            raise EntityNotFoundError("Proposal", share["proposal_id"])

        proposal_id = str(proposal["_id"])
        title = proposal.get("title", "Untitled")
        sections = proposal.get("sections", {})
        status = proposal.get("status", "draft")
        version = proposal.get("version", 1)

        # Build canonical render model and render to HTML
        from app.render.normalizer import build_render_model
        from app.render.pipeline import render_preview_html
        from app.schemas.proposal_document import ProposalDocument

        doc_raw = proposal.get("document")
        if isinstance(doc_raw, dict) and doc_raw:
            try:
                document = ProposalDocument(**doc_raw)
            except Exception:
                document = ProposalDocument(cover=ProposalDocument.model_fields["cover"].default)
                document.cover.title = title
        else:
            from app.schemas.proposal_document import build_document_from_legacy
            document = build_document_from_legacy(
                sections=sections, title=title,
                company_name=proposal.get("company_name", ""),
            )

        # Resolve org branding for the share viewer
        org_branding = None
        try:
            org_doc = await db.organizations.find_one(
                {"_id": ObjectId(share["organization_id"])}
            )
            if org_doc and "branding" in org_doc:
                org_branding = org_doc["branding"]
        except Exception:
            pass

        render_model = build_render_model(
            document=document,
            sections=sections,
            title=title,
            version=version,
            status=status,
            org_branding=org_branding,
            proposal_id=proposal_id,
        )
        html = render_preview_html(render_model)

        return {
            "proposal_id": proposal_id,
            "title": title,
            "sections": sections,
            "status": status,
            "version": version,
            "rendered_html": html,
        }


collab_service = ProposalCollabService()
