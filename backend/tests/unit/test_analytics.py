"""Tests for the analytics service and API endpoint."""

import asyncio
import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from app.analytics.service import AnalyticsService, _win_rate, _build_date_filter


class TestWinRate:
    def test_basic_win_rate(self):
        assert _win_rate(3, 2) == 0.6

    def test_all_won(self):
        assert _win_rate(5, 0) == 1.0

    def test_all_lost(self):
        assert _win_rate(0, 5) == 0.0

    def test_no_decisions(self):
        assert _win_rate(0, 0) == 0.0

    def test_single_win(self):
        assert _win_rate(1, 0) == 1.0

    def test_single_loss(self):
        assert _win_rate(0, 1) == 0.0

    def test_rounding(self):
        result = _win_rate(1, 3)
        assert result == 0.25

    def test_large_numbers(self):
        assert _win_rate(100, 100) == 0.5


class TestBuildDateFilter:
    def test_no_dates(self):
        assert _build_date_filter() == {}

    def test_start_only(self):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        result = _build_date_filter(start=start)
        assert "created_at" in result
        assert result["created_at"]["$gte"] == start

    def test_end_only(self):
        end = datetime(2026, 12, 31, tzinfo=timezone.utc)
        result = _build_date_filter(end=end)
        assert "created_at" in result
        assert result["created_at"]["$lte"] == end

    def test_both_dates(self):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 6, 30, tzinfo=timezone.utc)
        result = _build_date_filter(start=start, end=end)
        assert result["created_at"]["$gte"] == start
        assert result["created_at"]["$lte"] == end


class TestAnalyticsServiceOverview:
    """Tests for AnalyticsService.get_overview()."""

    def _make_mock_db(self):
        db = MagicMock()
        # Proposals collection
        db.proposals.count_documents = AsyncMock(return_value=10)

        # Proposals aggregate - return different results based on pipeline
        status_result = AsyncMock()
        status_result.to_list = AsyncMock(return_value=[
            {"_id": "draft", "count": 4},
            {"_id": "review", "count": 3},
            {"_id": "approved", "count": 2},
            {"_id": "sent", "count": 1},
        ])
        outcome_result = AsyncMock()
        outcome_result.to_list = AsyncMock(return_value=[
            {"_id": "won", "count": 3},
            {"_id": "lost", "count": 1},
        ])
        pending_result = AsyncMock()
        pending_result.to_list = AsyncMock(return_value=[{"count": 5}])
        value_result = AsyncMock()
        value_result.to_list = AsyncMock(return_value=[
            {"_id": None, "total_value": 150000, "avg_value": 50000, "count": 3}
        ])
        time_result = AsyncMock()
        time_result.to_list = AsyncMock(return_value=[
            {"_id": "2026-08-01", "count": 2},
            {"_id": "2026-08-15", "count": 3},
        ])
        recent_result = AsyncMock()
        recent_result.to_list = AsyncMock(return_value=[
            {"id": "abc123", "title": "Proposal A", "status": "draft", "created_at": "2026-08-20T12:00:00Z", "outcome": "pending"},
            {"id": "def456", "title": "Proposal B", "status": "review", "created_at": "2026-08-18T08:00:00Z", "outcome": "won"},
        ])

        proposals_calls = [status_result, outcome_result, pending_result, value_result, time_result, recent_result]
        proposals_call_idx = [0]

        def proposals_aggregate_side_effect(pipeline):
            idx = min(proposals_call_idx[0], len(proposals_calls) - 1)
            proposals_call_idx[0] += 1
            return proposals_calls[idx]

        db.proposals.aggregate = MagicMock(side_effect=proposals_aggregate_side_effect)

        # Clients
        db.clients.count_documents = AsyncMock(return_value=5)
        # Projects
        db.projects.count_documents = AsyncMock(return_value=3)
        # Subscriptions
        db.subscriptions.find_one = AsyncMock(return_value={"plan_id": "starter"})
        # Usage
        db.usage.find_one = AsyncMock(return_value={
            "proposals_generated": 12,
            "llm_calls": 50,
            "input_tokens": 10000,
            "output_tokens": 5000,
            "cost": 2.50,
        })

        # Commercial intelligence
        bid_result = AsyncMock()
        bid_result.to_list = AsyncMock(return_value=[
            {"_id": "bid", "count": 5, "avg_score": 72.5},
            {"_id": "no_bid", "count": 2, "avg_score": 35.0},
        ])
        score_result = AsyncMock()
        score_result.to_list = AsyncMock(return_value=[
            {"_id": None, "avg": 55.0, "count": 7}
        ])
        margin_result = AsyncMock()
        margin_result.to_list = AsyncMock(return_value=[
            {"_id": None, "avg_margin": 35.2}
        ])

        ci_calls = [bid_result, score_result, margin_result]
        ci_call_idx = [0]

        def ci_aggregate_side_effect(pipeline):
            idx = min(ci_call_idx[0], len(ci_calls) - 1)
            ci_call_idx[0] += 1
            return ci_calls[idx]

        db.commercial_intelligence.aggregate = MagicMock(side_effect=ci_aggregate_side_effect)

        # Generated proposals
        gen_result = AsyncMock()
        gen_result.to_list = AsyncMock(return_value=[
            {"_id": "draft", "count": 8},
            {"_id": "error", "count": 2},
        ])
        llm_result = AsyncMock()
        llm_result.to_list = AsyncMock(return_value=[
            {"_id": None, "total_llm_calls": 50}
        ])

        gen_calls = [gen_result, llm_result]
        gen_call_idx = [0]

        def gen_aggregate_side_effect(pipeline):
            idx = min(gen_call_idx[0], len(gen_calls) - 1)
            gen_call_idx[0] += 1
            return gen_calls[idx]

        db.generated_proposals.aggregate = MagicMock(side_effect=gen_aggregate_side_effect)

        return db

    def test_returns_stats(self):
        db = self._make_mock_db()
        service = AnalyticsService()

        async def run():
            with patch("app.analytics.service.get_database", return_value=db):
                return await service.get_overview("org1")

        result = asyncio.run(run())
        assert "stats" in result
        assert result["stats"]["total_proposals"] == 10

    def test_returns_proposals_by_status(self):
        db = self._make_mock_db()
        service = AnalyticsService()

        async def run():
            with patch("app.analytics.service.get_database", return_value=db):
                return await service.get_overview("org1")

        result = asyncio.run(run())
        assert "proposals_by_status" in result
        assert len(result["proposals_by_status"]) == 4
        statuses = [s["status"] for s in result["proposals_by_status"]]
        assert "draft" in statuses

    def test_returns_outcome(self):
        db = self._make_mock_db()
        service = AnalyticsService()

        async def run():
            with patch("app.analytics.service.get_database", return_value=db):
                return await service.get_overview("org1")

        result = asyncio.run(run())
        assert "outcome" in result

    def test_returns_usage(self):
        db = self._make_mock_db()
        service = AnalyticsService()

        async def run():
            with patch("app.analytics.service.get_database", return_value=db):
                return await service.get_overview("org1")

        result = asyncio.run(run())
        assert "usage" in result
        assert result["usage"]["plan"] == "starter"
        assert result["usage"]["proposals_used"] == 12

    def test_returns_bid_no_bid(self):
        db = self._make_mock_db()
        service = AnalyticsService()

        async def run():
            with patch("app.analytics.service.get_database", return_value=db):
                return await service.get_overview("org1")

        result = asyncio.run(run())
        assert "bid_no_bid" in result
        assert result["bid_no_bid"]["bid"] == 5
        assert result["bid_no_bid"]["no_bid"] == 2

    def test_returns_generation_stats(self):
        db = self._make_mock_db()
        service = AnalyticsService()

        async def run():
            with patch("app.analytics.service.get_database", return_value=db):
                return await service.get_overview("org1")

        result = asyncio.run(run())
        assert "generation" in result
        assert result["generation"]["total_generated"] == 10
        assert result["generation"]["successful"] == 8
        assert result["generation"]["failed"] == 2

    def test_empty_organization(self):
        db = MagicMock()
        empty_result = AsyncMock()
        empty_result.to_list = AsyncMock(return_value=[])
        empty_single = AsyncMock()
        empty_single.to_list = AsyncMock(return_value=[])
        db.proposals.count_documents = AsyncMock(return_value=0)
        db.proposals.aggregate = MagicMock(return_value=empty_result)
        db.clients.count_documents = AsyncMock(return_value=0)
        db.projects.count_documents = AsyncMock(return_value=0)
        db.subscriptions.find_one = AsyncMock(return_value=None)
        db.usage.find_one = AsyncMock(return_value=None)
        db.commercial_intelligence.aggregate = MagicMock(return_value=empty_result)
        db.generated_proposals.aggregate = MagicMock(return_value=empty_result)
        service = AnalyticsService()

        async def run():
            with patch("app.analytics.service.get_database", return_value=db):
                return await service.get_overview("empty_org")

        result = asyncio.run(run())
        assert result["stats"]["total_proposals"] == 0
        assert result["usage"]["plan"] == "free"

    def test_date_filter_passed(self):
        db = self._make_mock_db()
        service = AnalyticsService()
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        end = datetime(2026, 6, 30, tzinfo=timezone.utc)

        async def run():
            with patch("app.analytics.service.get_database", return_value=db):
                return await service.get_overview("org1", start=start, end=end)

        result = asyncio.run(run())
        assert "date_range" in result
        assert result["date_range"]["start"] is not None
        assert result["date_range"]["end"] is not None

    def test_no_date_filter(self):
        db = self._make_mock_db()
        service = AnalyticsService()

        async def run():
            with patch("app.analytics.service.get_database", return_value=db):
                return await service.get_overview("org1")

        result = asyncio.run(run())
        assert result["date_range"]["start"] is None
        assert result["date_range"]["end"] is None

    def test_timestamp_present(self):
        db = self._make_mock_db()
        service = AnalyticsService()

        async def run():
            with patch("app.analytics.service.get_database", return_value=db):
                return await service.get_overview("org1")

        result = asyncio.run(run())
        assert "timestamp" in result
        assert result["timestamp"]  # non-empty

    def test_proposals_over_time(self):
        db = self._make_mock_db()
        service = AnalyticsService()

        async def run():
            with patch("app.analytics.service.get_database", return_value=db):
                return await service.get_overview("org1")

        result = asyncio.run(run())
        assert "proposals_over_time" in result
        assert isinstance(result["proposals_over_time"], list)

    def test_unknown_outcome_handled(self):
        """Proposals with outcome=pending should not affect win rate."""
        db = self._make_mock_db()
        service = AnalyticsService()

        call_count = [0]
        original_to_list = AsyncMock(return_value=[
            {"_id": "won", "count": 3},
            {"_id": "lost", "count": 1},
        ])
        pending_to_list = AsyncMock(return_value=[{"count": 5}])

        async def side_effect(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] == 1:
                return original_to_list
            elif call_count[0] == 2:
                return pending_to_list
            return AsyncMock(return_value=[])

        db.proposals.aggregate.return_value.to_list = side_effect

        async def run():
            with patch("app.analytics.service.get_database", return_value=db):
                return await service.get_overview("org1")

        result = asyncio.run(run())
        # Win rate = 3 / (3 + 1) = 0.75
        assert result["outcome"]["win_rate"] == 0.75
        assert result["stats"]["pending_proposals"] == 5
