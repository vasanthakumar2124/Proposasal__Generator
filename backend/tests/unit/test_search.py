"""Tests for the search service and schemas.

Covers: search normalization, regex safety, sorting, pagination,
tenant isolation, filter application, empty results, and
cross-entity search.
"""

import re
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone

from app.services.search_service import (
    _sanitize_regex,
    _build_text_filter,
    _build_date_filter,
    _validate_sort,
    _paginate,
    _safe_skip,
    search_proposals,
    search_projects,
    search_clients,
    search_rfps,
    global_search,
)
from app.schemas.search import (
    PaginatedSearchResult,
    ProposalFilters,
    ProjectFilters,
    ClientFilters,
    RfpFilters,
    SearchParams,
    SearchResultItem,
    SortOrder,
    EntityType,
    PROPOSAL_SORT_FIELDS,
    PROJECT_SORT_FIELDS,
    CLIENT_SORT_FIELDS,
    RFP_SORT_FIELDS,
)


# ── Input Sanitization ────────────────────────────────────────────


class TestSanitizeRegex:
    def test_empty_string(self):
        assert _sanitize_regex("") == ""

    def test_whitespace_only(self):
        assert _sanitize_regex("   ") == ""

    def test_plain_text(self):
        result = _sanitize_regex("hello world")
        assert result == "hello\\ world"

    def test_regex_special_chars(self):
        result = _sanitize_regex("test.value+more")
        assert "\\" in result
        assert "+" not in result or "\\+" in result

    def test_no_injection_possible(self):
        result = _sanitize_regex('{"$gt": ""}')
        assert "$" not in result or "\\$" in result

    def test_strips_whitespace(self):
        result = _sanitize_regex("  hello  ")
        assert result == "hello"


class TestBuildTextFilter:
    def test_empty_query(self):
        assert _build_text_filter("", ["title"]) is None

    def test_whitespace_query(self):
        assert _build_text_filter("   ", ["title"]) is None

    def test_single_field(self):
        f = _build_text_filter("test", ["title"])
        assert f is not None
        assert "$or" in f
        assert len(f["$or"]) == 1
        assert "title" in f["$or"][0]

    def test_multiple_fields(self):
        f = _build_text_filter("test", ["name", "description"])
        assert f is not None
        assert len(f["$or"]) == 2

    def test_case_insensitive(self):
        f = _build_text_filter("test", ["title"])
        regex_opts = f["$or"][0]["title"]["$options"]
        assert "i" in regex_opts


class TestBuildDateFilter:
    def test_no_dates(self):
        assert _build_date_filter(None, None) == {}

    def test_start_only(self):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        result = _build_date_filter(start, None)
        assert "created_at" in result
        assert "$gte" in result["created_at"]

    def test_end_only(self):
        end = datetime(2026, 12, 31, tzinfo=timezone.utc)
        result = _build_date_filter(None, end)
        assert "$lte" in result["created_at"]

    def test_both_dates(self):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 6, 30, tzinfo=timezone.utc)
        result = _build_date_filter(start, end)
        assert "$gte" in result["created_at"]
        assert "$lte" in result["created_at"]


class TestValidateSort:
    def test_valid_field(self):
        assert _validate_sort("title", SortOrder.asc, PROPOSAL_SORT_FIELDS) == [("title", 1)]

    def test_invalid_field_falls_back(self):
        result = _validate_sort("nonexistent", SortOrder.desc, PROPOSAL_SORT_FIELDS)
        assert result == [("created_at", -1)]

    def test_desc_order(self):
        result = _validate_sort("created_at", SortOrder.desc, PROJECT_SORT_FIELDS)
        assert result == [("created_at", -1)]

    def test_asc_order(self):
        result = _validate_sort("name", SortOrder.asc, CLIENT_SORT_FIELDS)
        assert result == [("name", 1)]


class TestPaginate:
    def test_basic(self):
        result = _paginate(50, 1, 20)
        assert result["total"] == 50
        assert result["page"] == 1
        assert result["page_size"] == 20
        assert result["total_pages"] == 3

    def test_exact_page(self):
        result = _paginate(40, 2, 20)
        assert result["total_pages"] == 2

    def test_empty(self):
        result = _paginate(0, 1, 20)
        assert result["total_pages"] == 1

    def test_single_item(self):
        result = _paginate(1, 1, 100)
        assert result["total_pages"] == 1


class TestSafeSkip:
    def test_page_1(self):
        assert _safe_skip(1, 20) == 0

    def test_page_2(self):
        assert _safe_skip(2, 20) == 20

    def test_page_5(self):
        assert _safe_skip(5, 10) == 40


# ── Schema Validation ─────────────────────────────────────────────


class TestSearchParams:
    def test_defaults(self):
        p = SearchParams()
        assert p.query == ""
        assert p.page == 1
        assert p.page_size == 20
        assert p.sort_by == "created_at"
        assert p.sort_order == SortOrder.desc

    def test_custom(self):
        p = SearchParams(query="test", page=2, page_size=50, sort_by="title", sort_order=SortOrder.asc)
        assert p.query == "test"
        assert p.page == 2
        assert p.page_size == 50

    def test_query_max_length(self):
        with pytest.raises(Exception):
            SearchParams(query="x" * 201)


class TestProposalFilters:
    def test_defaults(self):
        f = ProposalFilters()
        assert f.status is None
        assert f.outcome is None

    def test_with_values(self):
        f = ProposalFilters(status="draft", outcome="won")
        assert f.status == "draft"
        assert f.outcome == "won"


class TestSearchResultItem:
    def test_minimal(self):
        item = SearchResultItem(
            entity_type="proposal",
            id="abc123",
            title="Test Proposal",
        )
        assert item.entity_type == EntityType.proposal
        assert item.subtitle == ""
        assert item.metadata == {}

    def test_full(self):
        item = SearchResultItem(
            entity_type="project",
            id="xyz",
            title="Project A",
            subtitle="Description",
            status="active",
            created_at=datetime.now(timezone.utc),
            url="/projects/xyz",
            metadata={"budget": 50000},
        )
        assert item.entity_type == EntityType.project
        assert item.url == "/projects/xyz"


class TestPaginatedSearchResult:
    def test_construction(self):
        result = PaginatedSearchResult(
            items=[],
            total=0,
            page=1,
            page_size=20,
            total_pages=1,
        )
        assert result.items == []
        assert result.total == 0


# ── Service Functions (Mocked DB) ─────────────────────────────────


def _make_mock_db():
    db = MagicMock()
    return db


class TestSearchProposals:
    def test_empty_results(self):
        db = _make_mock_db()
        db.proposals.aggregate.return_value.to_list = AsyncMock(return_value=[])
        db.proposals.find.return_value.sort.return_value.skip.return_value.limit.return_value.to_list = AsyncMock(return_value=[])

        async def run():
            with patch("app.services.search_service.get_database", return_value=db):
                return await search_proposals("org1", SearchParams())

        result = _ensure_sync(run)
        assert result.total == 0
        assert result.items == []

    def test_with_results(self):
        db = _make_mock_db()
        db.proposals.aggregate.return_value.to_list = AsyncMock(return_value=[{"total": 2}])
        docs = [
            {"_id": "abc", "title": "Proposal A", "status": "draft", "created_at": datetime.now(timezone.utc)},
            {"_id": "def", "title": "Proposal B", "status": "review", "created_at": datetime.now(timezone.utc)},
        ]
        db.proposals.find.return_value.sort.return_value.skip.return_value.limit.return_value.to_list = AsyncMock(return_value=docs)

        async def run():
            with patch("app.services.search_service.get_database", return_value=db):
                return await search_proposals("org1", SearchParams())

        result = _ensure_sync(run)
        assert result.total == 2
        assert len(result.items) == 2
        assert result.items[0].entity_type == "proposal"
        assert result.items[0].title == "Proposal A"

    def test_query_filter(self):
        db = _make_mock_db()
        db.proposals.aggregate.return_value.to_list = AsyncMock(return_value=[{"total": 1}])
        db.proposals.find.return_value.sort.return_value.skip.return_value.limit.return_value.to_list = AsyncMock(
            return_value=[{"_id": "abc", "title": "ERP Proposal", "status": "draft", "created_at": None}]
        )

        async def run():
            with patch("app.services.search_service.get_database", return_value=db):
                return await search_proposals("org1", SearchParams(query="ERP"))

        result = _ensure_sync(run)
        match_arg = db.proposals.find.call_args[0][0]
        assert "$or" in match_arg
        assert match_arg["organization_id"] == "org1"

    def test_status_filter(self):
        db = _make_mock_db()
        db.proposals.aggregate.return_value.to_list = AsyncMock(return_value=[{"total": 1}])
        db.proposals.find.return_value.sort.return_value.skip.return_value.limit.return_value.to_list = AsyncMock(
            return_value=[{"_id": "abc", "title": "P1", "status": "draft", "created_at": None}]
        )

        async def run():
            with patch("app.services.search_service.get_database", return_value=db):
                return await search_proposals(
                    "org1", SearchParams(),
                    filters=ProposalFilters(status="draft"),
                )

        result = _ensure_sync(run)
        match_arg = db.proposals.find.call_args[0][0]
        assert match_arg["status"] == "draft"

    def test_tenant_isolation(self):
        db = _make_mock_db()
        db.proposals.aggregate.return_value.to_list = AsyncMock(return_value=[{"total": 0}])
        db.proposals.find.return_value.sort.return_value.skip.return_value.limit.return_value.to_list = AsyncMock(return_value=[])

        async def run():
            with patch("app.services.search_service.get_database", return_value=db):
                return await search_proposals("org_malicious", SearchParams(query="test"))

        _ensure_sync(run)
        match_arg = db.proposals.find.call_args[0][0]
        assert match_arg["organization_id"] == "org_malicious"


class TestSearchProjects:
    def test_empty(self):
        db = _make_mock_db()
        db.projects.aggregate.return_value.to_list = AsyncMock(return_value=[])
        db.projects.find.return_value.sort.return_value.skip.return_value.limit.return_value.to_list = AsyncMock(return_value=[])

        async def run():
            with patch("app.services.search_service.get_database", return_value=db):
                return await search_projects("org1", SearchParams())

        result = _ensure_sync(run)
        assert result.total == 0

    def test_with_results(self):
        db = _make_mock_db()
        db.projects.aggregate.return_value.to_list = AsyncMock(return_value=[{"total": 1}])
        db.projects.find.return_value.sort.return_value.skip.return_value.limit.return_value.to_list = AsyncMock(
            return_value=[{"_id": "p1", "name": "ERP Project", "status": "draft", "created_at": datetime.now(timezone.utc)}]
        )

        async def run():
            with patch("app.services.search_service.get_database", return_value=db):
                return await search_projects("org1", SearchParams())

        result = _ensure_sync(run)
        assert result.total == 1
        assert result.items[0].entity_type == "project"

    def test_description_search(self):
        db = _make_mock_db()
        db.projects.aggregate.return_value.to_list = AsyncMock(return_value=[{"total": 1}])
        db.projects.find.return_value.sort.return_value.skip.return_value.limit.return_value.to_list = AsyncMock(
            return_value=[{"_id": "p1", "name": "Project", "description": "Healthcare migration", "created_at": None}]
        )

        async def run():
            with patch("app.services.search_service.get_database", return_value=db):
                return await search_projects("org1", SearchParams(query="healthcare"))

        result = _ensure_sync(run)
        match_arg = db.projects.find.call_args[0][0]
        assert "$or" in match_arg
        assert len(match_arg["$or"]) == 2  # name + description


class TestSearchClients:
    def test_empty(self):
        db = _make_mock_db()
        db.clients.aggregate.return_value.to_list = AsyncMock(return_value=[])
        db.clients.find.return_value.sort.return_value.skip.return_value.limit.return_value.to_list = AsyncMock(return_value=[])

        async def run():
            with patch("app.services.search_service.get_database", return_value=db):
                return await search_clients("org1", SearchParams())

        result = _ensure_sync(run)
        assert result.total == 0

    def test_industry_filter(self):
        db = _make_mock_db()
        db.clients.aggregate.return_value.to_list = AsyncMock(return_value=[{"total": 1}])
        db.clients.find.return_value.sort.return_value.skip.return_value.limit.return_value.to_list = AsyncMock(
            return_value=[{"_id": "c1", "name": "Acme", "status": "active", "created_at": None}]
        )

        async def run():
            with patch("app.services.search_service.get_database", return_value=db):
                return await search_clients(
                    "org1", SearchParams(),
                    filters=ClientFilters(industry="technology"),
                )

        result = _ensure_sync(run)
        match_arg = db.clients.find.call_args[0][0]
        assert match_arg["industry"] == "technology"


class TestSearchRfps:
    def test_empty(self):
        db = _make_mock_db()
        db.rfps.aggregate.return_value.to_list = AsyncMock(return_value=[])
        db.rfps.find.return_value.sort.return_value.skip.return_value.limit.return_value.to_list = AsyncMock(return_value=[])

        async def run():
            with patch("app.services.search_service.get_database", return_value=db):
                return await search_rfps("org1", SearchParams())

        result = _ensure_sync(run)
        assert result.total == 0

    def test_project_filter(self):
        db = _make_mock_db()
        db.rfps.aggregate.return_value.to_list = AsyncMock(return_value=[{"total": 1}])
        db.rfps.find.return_value.sort.return_value.skip.return_value.limit.return_value.to_list = AsyncMock(
            return_value=[{"_id": "r1", "filename": "rfp.pdf", "status": "extracted", "project_id": "proj1", "created_at": None}]
        )

        async def run():
            with patch("app.services.search_service.get_database", return_value=db):
                return await search_rfps(
                    "org1", SearchParams(),
                    filters=RfpFilters(project_id="proj1"),
                )

        result = _ensure_sync(run)
        match_arg = db.rfps.find.call_args[0][0]
        assert match_arg["project_id"] == "proj1"


class TestGlobalSearch:
    def test_empty_all_entities(self):
        db = _make_mock_db()
        for collection in ["proposals", "projects", "clients", "rfps"]:
            getattr(db, collection).aggregate.return_value.to_list = AsyncMock(return_value=[])
            getattr(db, collection).find.return_value.sort.return_value.skip.return_value.limit.return_value.to_list = AsyncMock(return_value=[])

        async def run():
            with patch("app.services.search_service.get_database", return_value=db):
                return await global_search("org1", SearchParams())

        result = _ensure_sync(run)
        assert result.total == 0

    def test_entity_type_filter(self):
        db = _make_mock_db()
        for collection in ["proposals", "projects", "clients", "rfps"]:
            getattr(db, collection).aggregate.return_value.to_list = AsyncMock(return_value=[])
            getattr(db, collection).find.return_value.sort.return_value.skip.return_value.limit.return_value.to_list = AsyncMock(return_value=[])

        async def run():
            with patch("app.services.search_service.get_database", return_value=db):
                return await global_search("org1", SearchParams(), entity_types=["proposal"])

        result = _ensure_sync(run)
        # Only proposals should be queried
        db.projects.find.assert_not_called()
        db.clients.find.assert_not_called()


class TestSortAllowlists:
    def test_proposal_sort_fields(self):
        assert "created_at" in PROPOSAL_SORT_FIELDS
        assert "title" in PROPOSAL_SORT_FIELDS
        assert "status" in PROPOSAL_SORT_FIELDS
        assert "nonexistent" not in PROPOSAL_SORT_FIELDS

    def test_project_sort_fields(self):
        assert "name" in PROJECT_SORT_FIELDS
        assert "budget" in PROJECT_SORT_FIELDS

    def test_client_sort_fields(self):
        assert "name" in CLIENT_SORT_FIELDS
        assert "industry" in CLIENT_SORT_FIELDS

    def test_rfp_sort_fields(self):
        assert "filename" in RFP_SORT_FIELDS
        assert "created_at" in RFP_SORT_FIELDS


# ── Helper ────────────────────────────────────────────────────────

def _ensure_sync(coro):
    """Run an async function synchronously for testing."""
    import asyncio
    return asyncio.run(coro())
