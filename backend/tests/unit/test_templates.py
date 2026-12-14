import asyncio
import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from datetime import datetime, timezone

from bson import ObjectId

from app.services.template_service import TemplateService, BUILTIN_TEMPLATES
from app.schemas.template import (
    TemplateCreateRequest,
    TemplateUpdateRequest,
    TemplateCategory,
)
from app.schemas.proposal_document import default_section_order


class FakeCursor:
    def __init__(self, items):
        self._items = list(items)
        self._sort_key = None
        self._sort_dir = -1
        self._skip_n = 0
        self._limit_n = None

    def sort(self, key, direction):
        self._sort_key = key
        self._sort_dir = direction
        return self

    def skip(self, n):
        self._skip_n = n
        return self

    def limit(self, n):
        self._limit_n = n
        return self

    def __aiter__(self):
        items = list(self._items)
        if self._sort_key:
            items.sort(key=lambda d: d.get(self._sort_key, ""), reverse=self._sort_dir == -1)
        items = items[self._skip_n:]
        if self._limit_n is not None:
            items = items[: self._limit_n]
        return FakeAsyncIterator(items)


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

    async def insert_one(self, doc):
        oid = ObjectId()
        doc["_id"] = oid
        self.docs[oid] = doc
        return MagicMock(inserted_id=oid)

    def _matches(self, doc, filter_dict):
        for k, v in (filter_dict or {}).items():
            if isinstance(v, dict):
                if "$ne" in v:
                    if doc.get(k) == v["$ne"]:
                        return False
                elif "$gt" in v:
                    if not (doc.get(k, "") > v["$gt"]):
                        return False
            elif doc.get(k) != v:
                return False
        return True

    async def find_one(self, filter_dict=None, **kw):
        for doc in self.docs.values():
            if self._matches(doc, filter_dict):
                return doc
        return None

    def find(self, filter_dict=None):
        results = [doc for doc in self.docs.values() if self._matches(doc, filter_dict)]
        return FakeCursor(results)

    async def count_documents(self, filter_dict):
        return sum(1 for doc in self.docs.values() if self._matches(doc, filter_dict))

    async def update_one(self, filter_dict, update, **kw):
        for doc in self.docs.values():
            if self._matches(doc, filter_dict):
                set_data = update.get("$set", {})
                inc_data = update.get("$inc", {})
                doc.update(set_data)
                for k, v in inc_data.items():
                    doc[k] = doc.get(k, 0) + v
                return MagicMock(matched_count=1, modified_count=1)
        return MagicMock(matched_count=0, modified_count=0)

    async def update_many(self, filter_dict, update, **kw):
        count = 0
        for doc in self.docs.values():
            if self._matches(doc, filter_dict):
                doc.update(update.get("$set", {}))
                count += 1
        return MagicMock(matched_count=count, modified_count=count)

    async def find_one_and_update(self, filter_dict, update, return_document=None, **kw):
        for doc in self.docs.values():
            if self._matches(doc, filter_dict):
                set_data = update.get("$set", {})
                inc_data = update.get("$inc", {})
                doc.update(set_data)
                for k, v in inc_data.items():
                    doc[k] = doc.get(k, 0) + v
                return doc
        return None

    async def delete_one(self, filter_dict):
        to_delete = None
        for oid, doc in self.docs.items():
            if self._matches(doc, filter_dict):
                to_delete = oid
                break
        if to_delete:
            del self.docs[to_delete]
            return MagicMock(deleted_count=1)
        return MagicMock(deleted_count=0)


class FakeDB:
    def __init__(self):
        self.templates = FakeCollection()


def run(coro):
    return asyncio.run(coro)


def _get_service(monkeypatch):
    fake_db = FakeDB()

    async def fake_get_db():
        return fake_db

    monkeypatch.setattr("app.services.template_service.get_database", fake_get_db)
    monkeypatch.setattr("app.services.template_service.event_bus", MagicMock(publish=AsyncMock()))
    monkeypatch.setattr("app.services.template_service.create_audit_log", AsyncMock())
    svc = TemplateService()
    return svc, fake_db


class TestTemplateCRUD:
    def test_create_template(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        req = TemplateCreateRequest(name="My Template", description="Test", category="executive")
        result = run(svc.create_template(req, "org1", "user1"))
        assert result.name == "My Template"
        assert result.organization_id == "org1"
        assert result.version == 1
        assert result.is_default is False

    def test_list_templates(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        run(svc.create_template(TemplateCreateRequest(name="T1"), "org1", "user1"))
        run(svc.create_template(TemplateCreateRequest(name="T2"), "org1", "user1"))
        run(svc.create_template(TemplateCreateRequest(name="Other"), "org2", "user2"))
        result = run(svc.list_templates("org1"))
        assert len(result) == 2

    def test_get_template(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        created = run(svc.create_template(TemplateCreateRequest(name="Find Me"), "org1", "user1"))
        result = run(svc.get_template(created.id, "org1"))
        assert result.name == "Find Me"

    def test_update_template(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        created = run(svc.create_template(TemplateCreateRequest(name="Old Name"), "org1", "user1"))
        updated = run(svc.update_template(created.id, TemplateUpdateRequest(name="New Name"), "org1", "user1"))
        assert updated.name == "New Name"
        assert updated.version == 2

    def test_no_op_update_preserves_version(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        created = run(svc.create_template(TemplateCreateRequest(name="Same"), "org1", "user1"))
        result = run(svc.update_template(created.id, TemplateUpdateRequest(), "org1", "user1"))
        assert result.version == 1

    def test_delete_template(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        created = run(svc.create_template(TemplateCreateRequest(name="Delete Me"), "org1", "user1"))
        success = run(svc.delete_template(created.id, "org1", "user1"))
        assert success is True

    def test_delete_nonexistent_raises(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        fake_id = str(ObjectId())
        with pytest.raises(Exception):
            run(svc.delete_template(fake_id, "org1", "user1"))


class TestTemplateDuplication:
    def test_duplicate_template(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        original = run(svc.create_template(TemplateCreateRequest(name="Original"), "org1", "user1"))
        copy = run(svc.duplicate_template(original.id, "org1", "user1"))
        assert copy.name == "Original — Copy"
        assert copy.id != original.id
        assert copy.version == 1

    def test_duplicate_system_template(self, monkeypatch):
        svc, fake_db = _get_service(monkeypatch)
        sys_id = ObjectId()
        fake_db.templates.docs[sys_id] = {
            "_id": sys_id,
            "organization_id": "",
            "name": "Built-in Template",
            "description": "",
            "category": "full",
            "status": "active",
            "version": 1,
            "is_default": False,
            "is_system": True,
            "section_order": default_section_order(),
            "section_config": {},
            "theme": "default",
            "branding": {},
            "cover": {},
            "header": {},
            "footer": {},
            "page_settings": {},
            "created_by": "system",
            "updated_by": "system",
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
        copy = run(svc.duplicate_template(str(sys_id), "org1", "user1"))
        assert copy.name == "Built-in Template — Copy"
        assert copy.is_system is False
        assert copy.organization_id == "org1"


class TestDefaultTemplate:
    def test_set_default(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        t1 = run(svc.create_template(TemplateCreateRequest(name="T1"), "org1", "user1"))
        t2 = run(svc.create_template(TemplateCreateRequest(name="T2"), "org1", "user1"))
        run(svc.set_default(t1.id, "org1", "user1"))
        result1 = run(svc.get_template(t1.id, "org1"))
        assert result1.is_default is True
        run(svc.set_default(t2.id, "org1", "user1"))
        result1_after = run(svc.get_template(t1.id, "org1"))
        result2 = run(svc.get_template(t2.id, "org1"))
        assert result1_after.is_default is False
        assert result2.is_default is True

    def test_delete_default_promotes_other(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        t1 = run(svc.create_template(TemplateCreateRequest(name="T1"), "org1", "user1"))
        t2 = run(svc.create_template(TemplateCreateRequest(name="T2"), "org1", "user1"))
        run(svc.set_default(t1.id, "org1", "user1"))
        run(svc.delete_template(t1.id, "org1", "user1"))
        result2 = run(svc.get_template(t2.id, "org1"))
        assert result2.is_default is True


class TestInstantiation:
    def test_instantiate_returns_proposal_document_dict(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        t = run(svc.create_template(TemplateCreateRequest(name="Template", theme="modern"), "org1", "user1"))
        result = run(svc.instantiate_template(t.id, "org1"))
        assert result["template_id"] == t.id
        assert result["theme"] == "modern"
        assert "section_order" in result
        assert "branding" in result

    def test_instantiate_nonexistent_raises(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        with pytest.raises(Exception):
            run(svc.instantiate_template(str(ObjectId()), "org1"))


class TestTenantIsolation:
    def test_cross_tenant_get_fails(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        t = run(svc.create_template(TemplateCreateRequest(name="Org A"), "org_a", "user1"))
        with pytest.raises(Exception):
            run(svc.get_template(t.id, "org_b"))

    def test_cross_tenant_update_fails(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        t = run(svc.create_template(TemplateCreateRequest(name="Org A"), "org_a", "user1"))
        with pytest.raises(Exception):
            run(svc.update_template(t.id, TemplateUpdateRequest(name="Hacked"), "org_b", "user2"))

    def test_cross_tenant_delete_fails(self, monkeypatch):
        svc, _ = _get_service(monkeypatch)
        t = run(svc.create_template(TemplateCreateRequest(name="Org A"), "org_a", "user1"))
        with pytest.raises(Exception):
            run(svc.delete_template(t.id, "org_b", "user2"))


class TestBuiltinTemplates:
    def test_builtin_templates_list(self):
        assert len(BUILTIN_TEMPLATES) == 6
        names = [t["name"] for t in BUILTIN_TEMPLATES]
        assert "Executive Proposal" in names
        assert "Full Proposal" in names
        assert "RFP Response" in names
        assert "Blank / Custom" in names

    def test_all_builtin_templates_have_sections(self):
        for tmpl in BUILTIN_TEMPLATES:
            assert "section_order" in tmpl
            assert len(tmpl["section_order"]) > 0


class TestSchemas:
    def test_template_category_enum(self):
        assert TemplateCategory.EXECUTIVE == "executive"
        assert TemplateCategory.FULL == "full"

    def test_create_request_validation(self):
        req = TemplateCreateRequest(name="Test")
        assert req.name == "Test"
        assert req.category == "custom"
