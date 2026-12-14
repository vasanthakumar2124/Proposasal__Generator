"""Phase 6: durable intelligence review decisions.

A decision row is tenant/RFP/project scoped and semantically idempotent: the
stable identity is (organization + project + rfp + decision_type + target_id),
so re-saving the same decision updates it instead of duplicating. When the
intelligence is re-analyzed, persisted records are flattened back into the
engine's decision inputs (``dismissed_gap_ids`` / ``resolved_conflict_ids`` / …)
and ``build_opportunity_intelligence`` applies them deterministically - the
source RFP extraction is never mutated by a review decision.

Target validation runs against the current analysis before saving, so a
decision referencing a gap/conflict that does not exist is rejected with a
meaningful error instead of silently persisted.
"""

import logging
from datetime import datetime, timezone
from typing import Any, Optional

from bson import ObjectId

from app.infrastructure.database.mongodb import get_database
from app.infrastructure.log.audit import create_audit_log
from app.intelligence.utils import conflict_identity
from app.schemas.intelligence_decisions import (
    IntelligenceDecisionCreate,
    IntelligenceDecisionRecord,
)

logger = logging.getLogger("proposalcraft.intelligence_decisions")


class DecisionValidationError(ValueError):
    """The batch references targets that do not exist in the current
    intelligence analysis."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("; ".join(errors))


def target_exists(analysis, decision_type: str, target_id: str) -> bool:
    """Membership check against the current intelligence. Gaps keep their id
    regardless of status (open/answered/known/dismissed all exist); conflicts
    are matched by their stable identity. Returns False when the analysis is
    missing so unknown targets are always rejected."""
    if analysis is None:
        return False
    if decision_type.startswith("GAP_"):
        gap_ids = {g.id for g in analysis.gaps}
        return target_id in gap_ids
    if decision_type.startswith("CONFLICT_"):
        conflict_ids = {conflict_identity(c) for c in analysis.conflicts}
        return target_id in conflict_ids
    return False


def validate_decisions(
    items: list[IntelligenceDecisionCreate],
    analysis=None,
    fallback_gap_ids: Optional[set[str]] = None,
    fallback_conflict_ids: Optional[set[str]] = None,
) -> list[str]:
    """Reject decisions that reference gaps/conflicts not present.

    RFP path validates against the current intelligence analysis. The manual
    path has no persisted source document, so it validates gap targets against
    the engine's deterministic gap catalog (``fallback_gap_ids``); conflict
    targets for manual are only checked when an analysis is supplied.
    """
    if analysis is not None:
        gap_ids = {g.id for g in analysis.gaps}
        conflict_ids = {conflict_identity(c) for c in analysis.conflicts}
    else:
        gap_ids = fallback_gap_ids or set()
        conflict_ids = fallback_conflict_ids or set()

    errors: list[str] = []
    for item in items:
        present = (
            item.target_id in gap_ids
            if item.decision_type.startswith("GAP_")
            else item.target_id in conflict_ids
        )
        if not present:
            errors.append(
                f"{item.decision_type}: target '{item.target_id}' does not exist in the current analysis."
            )
    return errors


def to_engine_inputs(records: list[dict]) -> dict:
    """Flatten persisted records back into the engine's decision + answers
    shapes so ``build_opportunity_intelligence`` can re-apply them."""
    decisions: dict[str, list[str]] = {
        "dismissed_gap_ids": [],
        "known_gap_ids": [],
        "resolved_conflict_ids": [],
        "accepted_conflict_ids": [],
        "rejected_conflict_ids": [],
    }
    answers: dict[str, str] = {}
    for r in records:
        dtype = r.get("decision_type")
        target = r.get("target_id") or ""
        if dtype == "GAP_DISMISSED":
            decisions["dismissed_gap_ids"].append(target)
        elif dtype == "GAP_MARKED_KNOWN":
            decisions["known_gap_ids"].append(target)
        elif dtype == "GAP_ANSWERED":
            field = target.removeprefix("gap:")
            value = r.get("value") or {}
            answer = value.get("answer") or value.get("text") or ""
            if answer:
                answers[field] = str(answer)
        elif dtype == "CONFLICT_RESOLVED":
            decisions["resolved_conflict_ids"].append(target)
        elif dtype == "CONFLICT_ACCEPTED":
            decisions["accepted_conflict_ids"].append(target)
        elif dtype == "CONFLICT_REJECTED":
            decisions["rejected_conflict_ids"].append(target)
    return {"decisions": decisions, "answers": answers}


def to_record_schema(records: list[dict]) -> list[IntelligenceDecisionRecord]:
    """Map stored rows to the API record schema (safe, auditable projection)."""
    result: list[IntelligenceDecisionRecord] = []
    for r in records:
        result.append(IntelligenceDecisionRecord(
            id=str(r.get("id") or r.get("_id") or ""),
            organization_id=r.get("organization_id") or "",
            project_id=r.get("project_id") or "",
            rfp_id=r.get("rfp_id"),
            user_id=r.get("user_id") or "",
            source=r.get("source") or "rfp",
            decision_type=r.get("decision_type"),
            target_id=r.get("target_id") or "",
            value=r.get("value") or {},
            reason=r.get("reason") or "",
            created_by=r.get("created_by") or "",
            created_at=_iso(r.get("created_at")),
            updated_by=r.get("updated_by") or "",
            updated_at=_iso(r.get("updated_at")),
        ))
    return result


def _iso(value: Any) -> str:
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    return value.isoformat()


def _to_record_dict(doc: dict) -> dict:
    d = dict(doc)
    d["id"] = str(d.get("_id") or ObjectId())
    if "_id" in d:
        d["_id"] = str(d["_id"])
    d["created_at"] = _iso(d.get("created_at"))
    d["updated_at"] = _iso(d.get("updated_at"))
    return d


class IntelligenceDecisionService:
    COLLECTION = "intelligence_decisions"

    async def _collection(self):
        db = await get_database()
        return db[self.COLLECTION]

    async def list_decisions(
        self,
        org_id: str,
        project_id: str,
        rfp_id: Optional[str] = None,
        source: Optional[str] = None,
    ) -> list[dict]:
        col = await self._collection()
        query: dict[str, Any] = {"organization_id": org_id, "project_id": project_id}
        if rfp_id:
            query["rfp_id"] = rfp_id
        elif source:
            query["source"] = source
        docs = []
        async for doc in col.find(query).sort("updated_at", -1):
            docs.append(_to_record_dict(doc))
        return docs

    async def save_decisions(
        self,
        *,
        org_id: str,
        user_id: str,
        project_id: str,
        rfp_id: Optional[str],
        source: str,
        items: list[IntelligenceDecisionCreate],
        analysis=None,
        fallback_gap_ids: Optional[set[str]] = None,
    ) -> list[dict]:
        """Validate targets (against the analysis, or the manual fallback
        catalog) then upsert each decision. Idempotent on (org + project +
        rfp + type + target)."""
        errors = validate_decisions(
            items,
            analysis=analysis,
            fallback_gap_ids=fallback_gap_ids,
        )
        if errors:
            raise DecisionValidationError(errors)

        col = await self._collection()
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        saved: list[dict] = []

        for item in items:
            identity = {
                "organization_id": org_id,
                "project_id": project_id,
                "rfp_id": rfp_id,
                "decision_type": item.decision_type,
                "target_id": item.target_id,
            }
            doc = await col.find_one(identity)
            if doc:
                updated = {
                    **doc,
                    **identity,
                    "user_id": user_id,
                    "source": source,
                    "value": item.value or {},
                    "reason": item.reason or "",
                    "updated_by": user_id,
                    "updated_at": now_iso,
                }
                await col.update_one(identity, {"$set": updated})
                saved.append(_to_record_dict(updated))
            else:
                record = {
                    **identity,
                    "_id": ObjectId(),
                    "user_id": user_id,
                    "source": source,
                    "value": item.value or {},
                    "reason": item.reason or "",
                    "created_by": user_id,
                    "created_at": now_iso,
                    "updated_by": user_id,
                    "updated_at": now_iso,
                }
                await col.insert_one(record)
                saved.append(_to_record_dict(record))

        try:
            await create_audit_log(
                organization_id=org_id,
                user_id=user_id,
                action="intelligence.decision.save",
                resource_type="intelligence_decisions",
                resource_id=str(rfp_id or project_id),
                details={
                    "project_id": project_id,
                    "rfp_id": rfp_id,
                    "count": len(items),
                    "types": sorted({i.decision_type for i in items}),
                },
            )
        except Exception as e:  # audit must not fail the request
            logger.error("Decision audit log failed: %s", e)
        return saved


intelligence_decision_service = IntelligenceDecisionService()