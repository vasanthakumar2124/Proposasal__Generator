"""Step 2: knowledge-base auto-ingest of finalized proposals.

When a proposal is finalized (approved/sent) it is compiled to markdown and
ingested into the org-scoped ``past_proposals`` Qdrant collection with
``asset_type="past_proposal"`` so it can later be reused as grounded
past-wins context. Outcome changes (won/lost) update the stored payloads
without re-embedding.
"""

import logging
from datetime import datetime, timezone
from typing import Optional

from app.infrastructure.database.mongodb import get_database
from app.rag.ingest import ingest_pipeline
from app.rag.schemas import IngestDocument

logger = logging.getLogger("proposalcraft.kb_sync")

PAST_PROPOSALS_COLLECTION = "past_proposals"


def compile_proposal_markdown(title: str, sections: dict) -> str:
    """Flatten a proposal's sections dict into a markdown document."""
    lines = [f"# {title}", ""]

    def render(value, depth: int = 1) -> None:
        if value is None:
            return
        if isinstance(value, str):
            lines.append(value)
            lines.append("")
        elif isinstance(value, list):
            for item in value:
                render(item, depth)
        elif isinstance(value, dict):
            for key, val in value.items():
                if not val:
                    continue
                if isinstance(val, (dict, list)):
                    heading = f"{'#' * min(depth + 1, 6)} {str(key).replace('_', ' ').capitalize()}"
                    lines.append(heading)
                    lines.append("")
                    render(val, depth + 1)
                else:
                    lines.append(f"- **{str(key).replace('_', ' ').capitalize()}**: {val}")
            lines.append("")

    render(sections)
    return "\n".join(lines)


class KbSyncService:
    async def _kb_documents(self):
        db = await get_database()
        return db.kb_documents

    async def sync_finalized(
        self,
        org_id: str,
        proposal_id: str,
        title: str,
        sections: dict,
        outcome: str = "pending",
        client_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> dict:
        """Idempotently ingest a finalized proposal into the org KB."""
        try:
            sections = sections or {}
            if not sections:
                logger.info("Skipping KB sync: proposal %s has no sections", proposal_id)
                return {"ingested": 0, "skipped": "no_sections"}
            content = compile_proposal_markdown(title or "Untitled Proposal", sections)
            if not content.strip():
                logger.warning("Skipping KB sync: proposal %s has no content", proposal_id)
                return {"ingested": 0, "skipped": "empty"}

            kb = await self._kb_documents()
            existing = await kb.find_one(
                {"organization_id": org_id, "proposal_id": proposal_id}
            )
            if existing and existing.get("point_ids"):
                return {"ingested": 0, "already_synced": True}

            point_ids = ingest_pipeline.ingest_text(
                IngestDocument(
                    content=content,
                    collection_name=PAST_PROPOSALS_COLLECTION,
                    metadata={
                        "asset_type": "past_proposal",
                        "proposal_id": proposal_id,
                        "organization_id": org_id,
                        "client_id": client_id,
                        "title": title or "Untitled Proposal",
                        "outcome": outcome,
                        "source": "auto_ingest",
                    },
                ),
                org_id=org_id,
            )

            await kb.update_one(
                {"organization_id": org_id, "proposal_id": proposal_id},
                {
                    "$set": {
                        "organization_id": org_id,
                        "proposal_id": proposal_id,
                        "asset_type": "past_proposal",
                        "collection_name": PAST_PROPOSALS_COLLECTION,
                        "point_ids": point_ids,
                        "title": title,
                        "outcome": outcome,
                        "client_id": client_id,
                        "created_by": user_id,
                        "created_at": datetime.now(timezone.utc),
                        "updated_at": datetime.now(timezone.utc),
                    }
                },
                upsert=True,
            )
            logger.info(
                "KB sync: ingested %d chunks for proposal %s (org=%s)",
                len(point_ids),
                proposal_id,
                org_id,
            )
            return {"ingested": len(point_ids)}
        except Exception as e:
            logger.error("KB sync failed for proposal %s: %s", proposal_id, e, exc_info=True)
            return {"ingested": 0, "error": str(e)}

    async def update_outcome(self, org_id: str, proposal_id: str, outcome: str) -> dict:
        """Push an outcome change onto stored KB payloads (no re-embed)."""
        try:
            kb = await self._kb_documents()
            doc = await kb.find_one(
                {"organization_id": org_id, "proposal_id": proposal_id}
            )
            if not doc or not doc.get("point_ids"):
                return {"updated": 0, "not_synced": True}
            point_ids = doc["point_ids"]

            from app.rag.service import qdrant_service

            qdrant_service.set_payload(
                PAST_PROPOSALS_COLLECTION,
                {"outcome": outcome, "outcome_changed_at": datetime.now(timezone.utc).isoformat()},
                point_ids,
                org_id=org_id,
            )
            await kb.update_one(
                {"_id": doc["_id"]},
                {"$set": {"outcome": outcome, "updated_at": datetime.now(timezone.utc)}},
            )
            logger.info("KB outcome updated: proposal %s -> %s", proposal_id, outcome)
            return {"updated": len(point_ids)}
        except Exception as e:
            logger.error("KB outcome update failed for %s: %s", proposal_id, e, exc_info=True)
            return {"updated": 0, "error": str(e)}

    async def compile_leak_block_markers(self, org_id: str, client_id: Optional[str] = None) -> list[str]:
        """Compile identifiers of OTHER clients' past proposals in the org KB
        so the rubric can flag cross-client content leaks. A proposal for
        client X must never repeat the distinctive title of a past proposal
        belonging to client Y in the same org."""
        try:
            kb = await self._kb_documents()
            excluded = [None, client_id] if client_id else [None]
            query: dict = {
                "organization_id": org_id,
                "client_id": {"$nin": excluded},
            }
            markers = []
            async for doc in kb.find(query, {"title": 1}):
                title = (doc.get("title") or "").strip()
                if title:
                    markers.append(title)
            return markers
        except Exception as e:
            logger.error("Leak marker compile failed for org %s: %s", org_id, e, exc_info=True)
            return []


kb_sync_service = KbSyncService()
