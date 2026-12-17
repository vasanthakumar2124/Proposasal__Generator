"""Enhanced analytics service with date filtering, commercial intelligence, generation stats, and usage metrics."""

import logging
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.infrastructure.database.mongodb import get_database

logger = logging.getLogger("proposalcraft.analytics")

# Plan limits from billing/schemas.py
PLAN_LIMITS = {
    "free": {"proposals_per_month": 3, "team_members": 1, "storage_mb": 50},
    "starter": {"proposals_per_month": 20, "team_members": 5, "storage_mb": 500},
    "professional": {"proposals_per_month": 100, "team_members": 20, "storage_mb": 2000},
    "enterprise": {"proposals_per_month": 999999, "team_members": 999, "storage_mb": 50000},
}


def _build_date_filter(
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
) -> dict:
    """Build a MongoDB date filter dict for created_at."""
    if start or end:
        cond = {}
        if start:
            cond["$gte"] = start
        if end:
            cond["$lte"] = end
        return {"created_at": cond}
    return {}


def _win_rate(won: int, lost: int) -> float:
    """Calculate win rate. Only counts won + lost as decided."""
    decided = won + lost
    return round(won / decided, 3) if decided else 0.0


_ACTIVE_PROPOSAL_FILTER = {
    "is_archived": {"$ne": True},
    "status": {"$ne": "archived"},
}


def _with_generated_union(match_filter: dict, *stages: dict) -> list[dict]:
    """Combine `proposals` and `generated_proposals` under the same match filter."""
    return [
        {"$match": match_filter},
        {"$unionWith": {"coll": "generated_proposals", "pipeline": [{"$match": match_filter}]}},
        *stages,
    ]


class AnalyticsService:
    """Tenant-scoped analytics service."""

    async def get_overview(
        self,
        org_id: str,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
    ) -> dict:
        """Get comprehensive analytics overview for a tenant.

        Args:
            org_id: Organization ID (derived from TenantContext, never from request).
            start: Optional start date for filtering.
            end: Optional end date for filtering.
        """
        database = await get_database()
        now = datetime.now(timezone.utc)
        date_filter = _build_date_filter(start, end)
        base_match = {"organization_id": org_id, **_ACTIVE_PROPOSAL_FILTER, **date_filter}

        # --- Proposals by status ---
        status_pipeline = _with_generated_union(
            base_match,
            {"$group": {"_id": "$status", "count": {"$sum": 1}}},
        )
        status_groups = await database.proposals.aggregate(status_pipeline).to_list(None)
        total_proposals = sum(s["count"] for s in status_groups)
        proposals_by_status = []
        for s in status_groups:
            status_name = s["_id"] or "draft"
            count = s["count"]
            pct = round(count / total_proposals * 100, 1) if total_proposals else 0.0
            proposals_by_status.append({"status": status_name, "count": count, "percentage": pct})

        # --- Outcome aggregation ---
        outcome_match = {**base_match, "outcome": {"$in": ["won", "lost", "no_decision"]}}
        outcome_pipeline = _with_generated_union(
            outcome_match,
            {"$group": {"_id": {"client_id": "$client_id", "outcome": "$outcome"}, "count": {"$sum": 1}}},
        )
        outcome_groups = await database.proposals.aggregate(outcome_pipeline).to_list(None)
        outcome_map: dict[str, int] = defaultdict(int)
        by_client_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        has_client_groups = any(isinstance(o.get("_id"), dict) for o in outcome_groups)

        for o in outcome_groups:
            group_id = o.get("_id")
            if isinstance(group_id, dict):
                outcome_val = group_id.get("outcome")
                client_id = group_id.get("client_id") or "unassigned"
                if outcome_val:
                    outcome_map[outcome_val] += o["count"]
                    by_client_counts[client_id][outcome_val] += o["count"]
            elif isinstance(group_id, str):
                outcome_map[group_id] += o["count"]

        won = outcome_map.get("won", 0)
        lost = outcome_map.get("lost", 0)
        no_decision = outcome_map.get("no_decision", 0)

        by_client = []
        by_industry = []
        if has_client_groups and by_client_counts:
            clients = await database.clients.find({"organization_id": org_id}).to_list(None)
            client_map = {str(c["_id"]): c for c in clients}
            by_industry_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
            for cid, counts in sorted(by_client_counts.items()):
                client_doc = client_map.get(cid, {})
                by_client.append({
                    "client_id": cid,
                    "name": client_doc.get("name", "Unassigned"),
                    "won": counts.get("won", 0),
                    "lost": counts.get("lost", 0),
                    "win_rate": _win_rate(counts.get("won", 0), counts.get("lost", 0)),
                })
                industry = client_doc.get("industry") or "Unclassified"
                for k, v in counts.items():
                    by_industry_counts[industry][k] += v
            by_industry = [
                {
                    "industry": industry,
                    "won": counts.get("won", 0),
                    "lost": counts.get("lost", 0),
                    "win_rate": _win_rate(counts.get("won", 0), counts.get("lost", 0)),
                }
                for industry, counts in sorted(by_industry_counts.items())
            ]
        pending_match = {**base_match, "outcome": {"$nin": ["won", "lost", "no_decision"]}}
        pending_pipeline = _with_generated_union(
            pending_match,
            {"$count": "count"},
        )
        pending_result = await database.proposals.aggregate(pending_pipeline).to_list(1)
        pending = pending_result[0]["count"] if pending_result else 0

        # --- Proposal value (from project budgets) ---
        value_lookup_pipeline = _with_generated_union(
            base_match,
            {"$addFields": {
                "_proj_oid": {
                    "$convert": {"input": "$project_id", "to": "objectId", "onError": None, "onNull": None}
                }
            }},
            {"$lookup": {
                "from": "projects",
                "localField": "_proj_oid",
                "foreignField": "_id",
                "as": "project",
            }},
            {"$unwind": {"path": "$project", "preserveNullAndEmptyArrays": True}},
            {"$match": {"project.budget": {"$gt": 0}}},
            {"$group": {
                "_id": None,
                "total_value": {"$sum": "$project.budget"},
                "avg_value": {"$avg": "$project.budget"},
                "count": {"$sum": 1},
            }},
        )
        value_result = await database.proposals.aggregate(value_lookup_pipeline).to_list(1)
        total_value = value_result[0]["total_value"] if value_result else None
        avg_value = value_result[0]["avg_value"] if value_result else None

        stats = {
            "total_proposals": total_proposals,
            "won_proposals": won,
            "lost_proposals": lost,
            "no_decision_proposals": no_decision,
            "pending_proposals": pending,
            "win_rate": _win_rate(won, lost),
            "total_value": total_value,
            "average_value": round(avg_value, 2) if avg_value else None,
        }

        # --- Proposals over time (daily) ---
        time_pipeline = _with_generated_union(
            {**base_match, "created_at": {"$type": "date"}},
            {"$group": {
                "_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$created_at"}},
                "count": {"$sum": 1},
            }},
            {"$sort": {"_id": 1}},
        )
        time_groups = await database.proposals.aggregate(time_pipeline).to_list(None)
        proposals_over_time = [
            {"date": t["_id"], "count": t["count"]}
            for t in time_groups
        ]

        # --- Bid/No-Bid from commercial_intelligence ---
        bid_pipeline = [
            {"$match": {"organization_id": org_id}},
            {"$group": {
                "_id": "$analysis.bid.recommendation",
                "count": {"$sum": 1},
                "avg_score": {"$avg": "$analysis.bid.overall_score"},
            }},
        ]
        bid_groups = await database.commercial_intelligence.aggregate(bid_pipeline).to_list(None)
        bid_map = {b["_id"]: {"count": b["count"], "avg_score": b.get("avg_score", 0)} for b in bid_groups}
        bid_count = bid_map.get("bid", {}).get("count", 0)
        conditional_count = bid_map.get("conditional", {}).get("count", 0)
        no_bid_count = bid_map.get("no_bid", {}).get("count", 0)
        total_bid = bid_count + conditional_count + no_bid_count

        # Average score across all analyses
        all_scores_pipeline = [
            {"$match": {"organization_id": org_id}},
            {"$group": {"_id": None, "avg": {"$avg": "$analysis.bid.overall_score"}, "count": {"$sum": 1}}},
        ]
        score_result = await database.commercial_intelligence.aggregate(all_scores_pipeline).to_list(1)
        avg_score = score_result[0]["avg"] if score_result else 0.0
        avg_count = score_result[0]["count"] if score_result else 0

        # Average margin
        margin_pipeline = [
            {"$match": {"organization_id": org_id, "analysis.margin.gross_margin_pct": {"$gt": 0}}},
            {"$group": {"_id": None, "avg_margin": {"$avg": "$analysis.margin.gross_margin_pct"}}},
        ]
        margin_result = await database.commercial_intelligence.aggregate(margin_pipeline).to_list(1)
        avg_margin = margin_result[0]["avg_margin"] if margin_result else None

        bid_no_bid = {
            "bid": bid_count,
            "conditional": conditional_count,
            "no_bid": no_bid_count,
            "total_score": round(avg_score * avg_count, 1) if avg_count else 0.0,
            "average_score": round(avg_score, 1) if avg_count else 0.0,
            "average_margin_pct": round(avg_margin, 1) if avg_margin else None,
        }

        # --- Generation stats from generated_proposals ---
        gen_match = {"organization_id": org_id, **_ACTIVE_PROPOSAL_FILTER, **date_filter}
        gen_total_pipeline = [
            {"$match": gen_match},
            {"$group": {"_id": "$status", "count": {"$sum": 1}}},
        ]
        gen_groups = await database.generated_proposals.aggregate(gen_total_pipeline).to_list(None)
        gen_map = {g["_id"]: g["count"] for g in gen_groups}
        gen_total = sum(gen_map.values())
        gen_successful = sum(
            gen_map.get(st, 0) for st in ("draft", "review", "approved", "sent")
        )
        gen_failed = gen_map.get("error", 0)
        gen_success_rate = round(gen_successful / gen_total, 3) if gen_total else 0.0

        # LLM usage from generated_proposals metadata
        llm_pipeline = [
            {"$match": gen_match},
            {"$group": {
                "_id": None,
                "total_llm_calls": {"$sum": {"$size": {"$ifNull": ["$generation_metadata.context.traceability", []]}}},
            }},
        ]
        llm_result = await database.generated_proposals.aggregate(llm_pipeline).to_list(1)
        total_llm_calls = llm_result[0]["total_llm_calls"] if llm_result else 0

        generation = {
            "total_generated": gen_total,
            "successful": gen_successful,
            "failed": gen_failed,
            "success_rate": gen_success_rate,
            "total_llm_calls": total_llm_calls,
            "total_input_tokens": 0,
            "total_output_tokens": 0,
            "total_cost": 0.0,
        }

        # --- Usage metrics ---
        period_str = now.strftime("%Y-%m")
        usage_doc = await database.usage.find_one({"organization_id": org_id, "period": period_str})
        sub = await database.subscriptions.find_one(
            {"organization_id": org_id, "status": {"$in": ["active", "trialing"]}},
        )
        plan_id = sub["plan_id"] if sub else "free"
        plan_limits = PLAN_LIMITS.get(plan_id, PLAN_LIMITS["free"])
        proposals_limit = plan_limits["proposals_per_month"]
        proposals_used = usage_doc.get("proposals_generated", 0) if usage_doc is not None else gen_total
        proposals_remaining = max(0, proposals_limit - proposals_used) if proposals_limit > 0 else 0
        usage_pct = round(proposals_used / proposals_limit * 100, 1) if proposals_limit > 0 else 0.0

        usage = {
            "plan": plan_id,
            "proposals_used": proposals_used,
            "proposals_limit": proposals_limit,
            "proposals_remaining": proposals_remaining,
            "usage_percentage": usage_pct,
            "llm_calls": usage_doc.get("llm_calls", 0) if usage_doc else 0,
            "total_tokens": (usage_doc.get("input_tokens", 0) + usage_doc.get("output_tokens", 0)) if usage_doc else 0,
            "total_cost": usage_doc.get("cost", 0.0) if usage_doc else 0.0,
            "period": period_str,
        }

        # --- Recent proposals ---
        active_org_match = {"organization_id": org_id, **_ACTIVE_PROPOSAL_FILTER, "created_at": {"$type": "date"}}
        recent_pipeline = _with_generated_union(
            active_org_match,
            {"$sort": {"created_at": -1}},
            {"$limit": 10},
            {"$project": {
                "id": {"$toString": "$_id"},
                "title": 1,
                "status": 1,
                "outcome": 1,
                "created_at": {"$dateToString": {"format": "%Y-%m-%dT%H:%M:%SZ", "date": "$created_at"}},
            }},
        )
        recent = await database.proposals.aggregate(recent_pipeline).to_list(10)
        recent_proposals = [
            {
                "id": r["id"],
                "title": r.get("title", ""),
                "status": r.get("status", "draft"),
                "created_at": r.get("created_at"),
                "outcome": r.get("outcome"),
            }
            for r in recent
        ]

        return {
            "stats": stats,
            "proposals_by_status": proposals_by_status,
            "outcome": {
                "won": won,
                "lost": lost,
                "no_decision": no_decision,
                "pending": pending,
                "win_rate": _win_rate(won, lost),
                "by_client": by_client,
                "by_industry": by_industry,
            },
            "proposals_over_time": proposals_over_time,
            "bid_no_bid": bid_no_bid,
            "generation": generation,
            "usage": usage,
            "recent_proposals": recent_proposals,
            "date_range": {"start": start.isoformat() if start else None, "end": end.isoformat() if end else None},
            "timestamp": now.isoformat(),
        }


analytics_service = AnalyticsService()
