"""Phase 8: durable commercial intelligence rows.

One row per (organization + project + optional rfp). The row stores the
user-declared input, the full analysis snapshot (with its reproducibility
signature) and audit fields. Reads recompute on top of the stored inputs so
the analysis always reflects the current intelligence/decisions; the stored
row preserves what was actually saved and when.

Internal cost/profit data in these rows is tenant-scoped; consumers must
never expose it through client-facing proposal or share-link endpoints.
"""

import logging
from datetime import datetime, timezone
from typing import Any, Optional

from bson import ObjectId

from app.infrastructure.database.mongodb import get_database
from app.infrastructure.log.audit import create_audit_log

logger = logging.getLogger("proposalcraft.commercial_intelligence")


def _iso(value: Any) -> str:
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    return value.isoformat()


def _to_doc_dict(doc: dict) -> dict:
    d = dict(doc)
    d["id"] = str(d.get("_id") or ObjectId())
    if "_id" in d:
        d["_id"] = str(d["_id"])
    d["created_at"] = _iso(d.get("created_at"))
    d["updated_at"] = _iso(d.get("updated_at"))
    return d


class CommercialIntelligenceService:
    COLLECTION = "commercial_intelligence"

    async def _collection(self):
        db = await get_database()
        return db[self.COLLECTION]

    async def get(
        self,
        org_id: str,
        project_id: str,
        rfp_id: Optional[str] = None,
    ) -> Optional[dict]:
        col = await self._collection()
        query: dict[str, Any] = {
            "organization_id": org_id,
            "project_id": project_id,
            "rfp_id": rfp_id,
        }
        return await col.find_one(query)

    async def list_for_project(self, org_id: str, project_id: str) -> list[dict]:
        col = await self._collection()
        docs = []
        async for doc in col.find(
            {"organization_id": org_id, "project_id": project_id}
        ).sort("updated_at", -1):
            docs.append(_to_doc_dict(doc))
        return docs

    async def save(
        self,
        *,
        org_id: str,
        user_id: str,
        project_id: str,
        rfp_id: Optional[str],
        user_input: dict,
        analysis: dict,
        input_signature: str,
    ) -> dict:
        col = await self._collection()
        identity = {
            "organization_id": org_id,
            "project_id": project_id,
            "rfp_id": rfp_id,
        }
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()

        doc = await col.find_one(identity)
        if doc:
            updated = {
                **doc,
                **identity,
                "user_input": user_input,
                "analysis": analysis,
                "input_signature": input_signature,
                "updated_by": user_id,
                "updated_at": now_iso,
            }
            await col.update_one(identity, {"$set": updated})
        else:
            record = {
                **identity,
                "_id": ObjectId(),
                "user_input": user_input,
                "analysis": analysis,
                "input_signature": input_signature,
                "created_by": user_id,
                "created_at": now_iso,
                "updated_by": user_id,
                "updated_at": now_iso,
            }
            await col.insert_one(record)
            updated = record

        try:
            await create_audit_log(
                organization_id=org_id,
                user_id=user_id,
                action="commercial.intelligence.save",
                resource_type="commercial_intelligence",
                resource_id=str(rfp_id or project_id),
                details={
                    "project_id": project_id,
                    "rfp_id": rfp_id,
                    "input_signature": input_signature,
                },
            )
        except Exception as e:  # audit must not fail the request
            logger.error("Commercial audit log failed: %s", e)
        return _to_doc_dict(updated)


commercial_intelligence_service = CommercialIntelligenceService()