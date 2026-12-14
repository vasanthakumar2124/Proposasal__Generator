import logging
from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId

from app.infrastructure.database.mongodb import get_database
from app.notifications.schemas import (
    NotificationCategory,
    NotificationResponse,
    NotificationListResponse,
    NotificationPreferences,
    DEFAULT_PREFERENCES,
    NOTIFICATION_CATEGORY_MAP,
    get_notification_title,
    get_notification_message,
)

logger = logging.getLogger("proposalcraft.notifications")


class NotificationService:
    async def _col(self):
        db = await get_database()
        return db.notifications

    async def _prefs_col(self):
        db = await get_database()
        return db.notification_preferences

    async def create(
        self,
        organization_id: str,
        user_id: str,
        notification_type: str,
        data: Optional[dict] = None,
        proposal_id: Optional[str] = None,
        project_id: Optional[str] = None,
    ) -> Optional[str]:
        data = data or {}
        category = NOTIFICATION_CATEGORY_MAP.get(notification_type, NotificationCategory.PROPOSAL)
        prefs = await self.get_preferences(user_id)
        cat_prefs = self._get_category_prefs(prefs, category)
        if not cat_prefs.get("in_app", True):
            return None

        title = get_notification_title(notification_type, data)
        message = get_notification_message(notification_type, data)

        doc = {
            "organization_id": organization_id,
            "user_id": user_id,
            "type": notification_type,
            "category": category.value,
            "title": title,
            "message": message,
            "data": {k: v for k, v in data.items() if k in ("name", "title", "plan_id", "proposal_id", "project_id", "error", "comment_id")},
            "read": False,
            "read_at": None,
            "created_at": datetime.now(timezone.utc),
        }
        if proposal_id:
            doc["data"]["proposal_id"] = proposal_id
        if project_id:
            doc["data"]["project_id"] = project_id

        col = await self._col()
        result = await col.insert_one(doc)
        return str(result.inserted_id)

    async def list_for_user(
        self,
        user_id: str,
        organization_id: str,
        skip: int = 0,
        limit: int = 20,
        unread_only: bool = False,
    ) -> NotificationListResponse:
        col = await self._col()
        query = {"user_id": user_id, "organization_id": organization_id}
        if unread_only:
            query["read"] = False

        total = await col.count_documents(query)
        unread_count = await col.count_documents({"user_id": user_id, "organization_id": organization_id, "read": False})

        cursor = col.find(query).sort("created_at", -1).skip(skip).limit(limit)
        items = []
        async for doc in cursor:
            items.append(NotificationResponse(
                id=str(doc["_id"]),
                organization_id=doc["organization_id"],
                user_id=doc["user_id"],
                type=doc["type"],
                category=doc["category"],
                title=doc["title"],
                message=doc["message"],
                data=doc.get("data", {}),
                read=doc.get("read", False),
                read_at=doc.get("read_at"),
                created_at=doc["created_at"],
            ))

        return NotificationListResponse(items=items, total=total, unread_count=unread_count)

    async def mark_read(self, notification_id: str, user_id: str) -> bool:
        col = await self._col()
        result = await col.update_one(
            {"_id": ObjectId(notification_id), "user_id": user_id},
            {"$set": {"read": True, "read_at": datetime.now(timezone.utc)}},
        )
        return result.matched_count > 0

    async def mark_all_read(self, user_id: str, organization_id: str) -> int:
        col = await self._col()
        result = await col.update_many(
            {"user_id": user_id, "organization_id": organization_id, "read": False},
            {"$set": {"read": True, "read_at": datetime.now(timezone.utc)}},
        )
        return result.modified_count

    async def get_unread_count(self, user_id: str, organization_id: str) -> int:
        col = await self._col()
        return await col.count_documents({"user_id": user_id, "organization_id": organization_id, "read": False})

    async def get_preferences(self, user_id: str) -> NotificationPreferences:
        col = await self._prefs_col()
        doc = await col.find_one({"user_id": user_id})
        if not doc:
            return DEFAULT_PREFERENCES
        return NotificationPreferences(**{k: v for k, v in doc.items() if k != "_id" and k != "user_id"})

    async def update_preferences(self, user_id: str, prefs: NotificationPreferences) -> None:
        col = await self._prefs_col()
        await col.update_one(
            {"user_id": user_id},
            {"$set": prefs.model_dump()},
            upsert=True,
        )

    def _get_category_prefs(self, prefs: NotificationPreferences, category: NotificationCategory) -> dict:
        mapping = {
            NotificationCategory.PROPOSAL: {"in_app": prefs.proposal_in_app, "email": prefs.proposal_email},
            NotificationCategory.COLLABORATION: {"in_app": prefs.collaboration_in_app, "email": prefs.collaboration_email},
            NotificationCategory.BILLING: {"in_app": prefs.billing_in_app, "email": prefs.billing_email},
            NotificationCategory.ACCOUNT: {"in_app": prefs.account_in_app, "email": prefs.account_email},
        }
        return mapping.get(category, {"in_app": True, "email": False})

    def should_send_email(self, prefs: NotificationPreferences, category: NotificationCategory) -> bool:
        return self._get_category_prefs(prefs, category).get("email", False)


notification_service = NotificationService()
