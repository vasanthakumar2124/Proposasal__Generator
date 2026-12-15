import asyncio
import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from datetime import datetime, timezone

from bson import ObjectId

from app.notifications.service import NotificationService
from app.notifications.schemas import (
    NotificationPreferences,
    DEFAULT_PREFERENCES,
    NOTIFICATION_CATEGORY_MAP,
    get_notification_title,
    get_notification_message,
    NotificationType,
    NotificationCategory,
)


class FakeCursor:
    def __init__(self, items):
        self._items = list(items)
        self._skip_n = 0
        self._limit_n = None

    def sort(self, key, direction):
        self._items.sort(key=lambda d: d.get(key, ""), reverse=direction == -1)
        return self

    def skip(self, n):
        self._skip_n = n
        return self

    def limit(self, n):
        self._limit_n = n
        return self

    def __aiter__(self):
        sliced = self._items[self._skip_n:]
        if self._limit_n is not None:
            sliced = sliced[: self._limit_n]
        return FakeAsyncIterator(sliced)


class FakeAsyncIterator:
    def __init__(self, items):
        self._items = list(items)
        self._index = 0

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self._index >= len(self._items):
            raise StopAsyncIteration
        item = self._items[self._index]
        self._index += 1
        return item


class FakeCollection:
    def __init__(self):
        self.docs = {}
        self._next_id = 1

    async def insert_one(self, doc):
        oid = ObjectId()
        doc["_id"] = oid
        self.docs[oid] = doc
        return MagicMock(inserted_id=oid)

    async def find_one(self, filter_dict=None, **kw):
        for doc in self.docs.values():
            if all(doc.get(k) == v for k, v in (filter_dict or {}).items()):
                return doc
        return None

    def find(self, filter_dict=None):
        results = [doc for doc in self.docs.values() if all(doc.get(k) == v for k, v in (filter_dict or {}).items())]
        return FakeCursor(results)

    async def count_documents(self, filter_dict):
        return sum(1 for doc in self.docs.values() if all(doc.get(k) == v for k, v in (filter_dict or {}).items()))

    async def update_one(self, filter_dict, update, upsert=False, **kw):
        for doc in self.docs.values():
            if all(doc.get(k) == v for k, v in (filter_dict or {}).items()):
                set_data = update.get("$set", {})
                doc.update(set_data)
                return MagicMock(matched_count=1, modified_count=1)
        if upsert:
            new_doc = dict(filter_dict)
            new_doc.update(update.get("$set", {}))
            oid = ObjectId()
            new_doc["_id"] = oid
            self.docs[oid] = new_doc
            return MagicMock(matched_count=0, modified_count=0, upserted_id=oid)
        return MagicMock(matched_count=0, modified_count=0)

    async def update_many(self, filter_dict, update, **kw):
        count = 0
        for doc in self.docs.values():
            if all(doc.get(k) == v for k, v in (filter_dict or {}).items()):
                doc.update(update.get("$set", {}))
                count += 1
        return MagicMock(matched_count=count, modified_count=count)


class FakeDB:
    def __init__(self):
        self.notifications = FakeCollection()
        self.notification_preferences = FakeCollection()


def run(coro):
    return asyncio.run(coro)


def _get_service(monkeypatch):
    fake_db = FakeDB()

    async def fake_get_db():
        return fake_db

    monkeypatch.setattr("app.notifications.service.get_database", fake_get_db)
    svc = NotificationService()
    return svc, fake_db


class TestNotificationCreation:
    def test_create_notification(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        notif_id = run(svc.create(
            organization_id="org1",
            user_id="user1",
            notification_type=NotificationType.PROPOSAL_GENERATED,
            data={"name": "Test Proposal"},
        ))
        assert notif_id is not None

    def test_create_stores_correct_fields(self, monkeypatch):
        svc, fake_db = _get_service(monkeypatch)
        run(svc.create(
            organization_id="org1",
            user_id="user1",
            notification_type=NotificationType.PROPOSAL_FAILED,
            data={"name": "Test", "error": "LLM timeout"},
        ))
        doc = list(fake_db.notifications.docs.values())[0]
        assert doc["type"] == "proposal.failed"
        assert doc["category"] == "proposal"
        assert doc["title"] == "Proposal Generation Failed"
        assert doc["read"] is False

    def test_create_respects_in_app_preference(self, monkeypatch):
        svc, fake_db = _get_service(monkeypatch)
        run(fake_db.notification_preferences.insert_one({
            "user_id": "user1",
            "proposal_in_app": False,
            "proposal_email": True,
            "collaboration_in_app": True,
            "collaboration_email": True,
            "billing_in_app": True,
            "billing_email": True,
            "account_in_app": True,
            "account_email": False,
        }))
        notif_id = run(svc.create(
            organization_id="org1",
            user_id="user1",
            notification_type=NotificationType.PROPOSAL_GENERATED,
            data={"name": "Test"},
        ))
        assert notif_id is None


class TestNotificationListing:
    def test_list_notifications(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        run(svc.create("org1", "user1", NotificationType.PROPOSAL_GENERATED, {"name": "P1"}))
        run(svc.create("org1", "user1", NotificationType.COMMENT_ADDED, {"name": "P2"}))
        result = run(svc.list_for_user("user1", "org1"))
        assert result.total == 2
        assert len(result.items) == 2

    def test_unread_count(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        run(svc.create("org1", "user1", NotificationType.PROPOSAL_GENERATED, {"name": "P1"}))
        run(svc.create("org1", "user1", NotificationType.PROPOSAL_FAILED, {"name": "P2"}))
        count = run(svc.get_unread_count("user1", "org1"))
        assert count == 2

    def test_user_isolation(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        run(svc.create("org1", "user1", NotificationType.PROPOSAL_GENERATED, {"name": "P1"}))
        run(svc.create("org1", "user2", NotificationType.PROPOSAL_GENERATED, {"name": "P2"}))
        result = run(svc.list_for_user("user1", "org1"))
        assert result.total == 1

    def test_org_isolation(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        run(svc.create("org1", "user1", NotificationType.PROPOSAL_GENERATED, {"name": "P1"}))
        run(svc.create("org2", "user1", NotificationType.PROPOSAL_GENERATED, {"name": "P2"}))
        result = run(svc.list_for_user("user1", "org1"))
        assert result.total == 1


class TestMarkRead:
    def test_mark_read(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        notif_id = run(svc.create("org1", "user1", NotificationType.PROPOSAL_GENERATED, {"name": "P1"}))
        success = run(svc.mark_read(notif_id, "user1"))
        assert success is True
        count = run(svc.get_unread_count("user1", "org1"))
        assert count == 0

    def test_mark_all_read(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        run(svc.create("org1", "user1", NotificationType.PROPOSAL_GENERATED, {"name": "P1"}))
        run(svc.create("org1", "user1", NotificationType.PROPOSAL_FAILED, {"name": "P2"}))
        count = run(svc.mark_all_read("user1", "org1"))
        assert count == 2
        unread = run(svc.get_unread_count("user1", "org1"))
        assert unread == 0


class TestPreferences:
    def test_default_preferences(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        prefs = run(svc.get_preferences("user_new"))
        assert prefs.proposal_in_app is True
        assert prefs.proposal_email is True
        assert prefs.account_email is False

    def test_update_preferences(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        new_prefs = NotificationPreferences(
            proposal_in_app=True, proposal_email=False,
            collaboration_in_app=True, collaboration_email=False,
            billing_in_app=True, billing_email=True,
            account_in_app=True, account_email=False,
        )
        run(svc.update_preferences("user1", new_prefs))
        prefs = run(svc.get_preferences("user1"))
        assert prefs.proposal_email is False
        assert prefs.billing_email is True

    def test_should_send_email(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        prefs = NotificationPreferences()
        assert svc.should_send_email(prefs, NotificationCategory.PROPOSAL) is True
        assert svc.should_send_email(prefs, NotificationCategory.ACCOUNT) is False


class TestSchemas:
    def test_notification_title(self):
        assert get_notification_title(NotificationType.PROPOSAL_GENERATED, {}) == "Proposal Generated"
        assert get_notification_title(NotificationType.PAYMENT_FAILED, {}) == "Payment Failed"

    def test_notification_message_with_data(self):
        msg = get_notification_title(NotificationType.PROPOSAL_GENERATED, {"name": "My Proposal"})
        assert "Proposal Generated" in msg

    def test_category_map(self):
        assert NOTIFICATION_CATEGORY_MAP[NotificationType.PROPOSAL_GENERATED] == NotificationCategory.PROPOSAL
        assert NOTIFICATION_CATEGORY_MAP[NotificationType.COMMENT_ADDED] == NotificationCategory.COLLABORATION
        assert NOTIFICATION_CATEGORY_MAP[NotificationType.PAYMENT_FAILED] == NotificationCategory.BILLING
        assert NOTIFICATION_CATEGORY_MAP[NotificationType.PASSWORD_CHANGED] == NotificationCategory.ACCOUNT


class TestCommentNotificationLookup:
    def test_comment_handler_finds_generated_proposal_owner(self, monkeypatch):
        from app.domain.events import DomainEvent, EVENT_PROPOSAL_COMMENT_ADDED
        from app.notifications import handlers

        db = MagicMock()
        oid = ObjectId()
        author_oid = ObjectId()
        db.users.find_one = AsyncMock(return_value={"_id": author_oid, "name": "Bob"})
        db.generated_proposals.find_one = AsyncMock(
            return_value={"_id": oid, "title": "AI Generated RFP", "user_id": "owner-1"}
        )
        db.proposals.find_one = AsyncMock(return_value=None)

        created = []

        async def _fake_create(**kwargs):
            created.append(kwargs)
            return "notif-1"

        async def _fake_db():
            return db

        monkeypatch.setattr(handlers, "get_database", _fake_db)
        monkeypatch.setattr(handlers.notification_service, "create", _fake_create)
        monkeypatch.setattr(
            handlers.notification_service,
            "get_preferences",
            AsyncMock(return_value=NotificationPreferences(collaboration_email=False)),
        )

        event = DomainEvent(
            event_type=EVENT_PROPOSAL_COMMENT_ADDED,
            organization_id="org1",
            user_id=str(author_oid),
            resource_type="proposal",
            resource_id=str(oid),
        )
        asyncio.run(handlers.handle_proposal_comment_added(event))
        assert len(created) == 1
        assert created[0]["user_id"] == "owner-1"
        assert created[0]["data"]["name"] == "AI Generated RFP"
