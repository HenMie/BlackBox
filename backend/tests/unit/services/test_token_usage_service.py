"""Unit tests for app.services.token_usage -- recording, history, summary, daily aggregation."""

import uuid
from datetime import date, datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services.token_usage import (
    record_usage,
    get_usage_history,
    get_usage_summary,
    aggregate_daily,
    _day_start,
    _day_end_exclusive,
)
from app.services.llm.base import UsageInfo

from tests.conftest import USER_ID, CONV_ID

PRESET_ID = uuid.UUID("00000000-0000-0000-0000-000000000099")


# ---------------------------------------------------------------------------
# _day_start / _day_end_exclusive helpers
# ---------------------------------------------------------------------------

class TestDayHelpers:
    def test_day_start(self):
        d = date(2026, 2, 10)
        result = _day_start(d)
        assert result == datetime(2026, 2, 10, 0, 0, 0, tzinfo=timezone.utc)

    def test_day_end_exclusive(self):
        d = date(2026, 2, 10)
        result = _day_end_exclusive(d)
        assert result == datetime(2026, 2, 11, 0, 0, 0, tzinfo=timezone.utc)

    def test_day_end_month_boundary(self):
        d = date(2026, 1, 31)
        result = _day_end_exclusive(d)
        assert result == datetime(2026, 2, 1, 0, 0, 0, tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# record_usage
# ---------------------------------------------------------------------------

class TestRecordUsage:
    @pytest.mark.asyncio
    async def test_record_creates_ledger_entry(self, mock_db):
        usage = UsageInfo(
            provider="openai",
            model="gpt-4",
            task_type="main_chat",
            model_preset_id=PRESET_ID,
            prompt_tokens=100,
            cache_write_prompt_tokens=10,
            cache_read_prompt_tokens=20,
            completion_tokens=50,
            total_tokens=150,
            estimated_cost=0.01,
        )

        entry = await record_usage(mock_db, USER_ID, usage, conversation_id=CONV_ID)

        mock_db.add.assert_called_once()
        mock_db.flush.assert_awaited_once()
        # The returned entry should be the object passed to add
        added_obj = mock_db.add.call_args[0][0]
        assert added_obj.user_id == USER_ID
        assert added_obj.provider == "openai"
        assert added_obj.model == "gpt-4"
        assert added_obj.task_type == "main_chat"
        assert added_obj.model_preset_id == PRESET_ID
        assert added_obj.prompt_tokens == 100
        assert added_obj.cache_write_prompt_tokens == 10
        assert added_obj.cache_read_prompt_tokens == 20
        assert added_obj.completion_tokens == 50
        assert added_obj.total_tokens == 150
        assert added_obj.estimated_cost == 0.01
        assert added_obj.conversation_id == CONV_ID
        assert added_obj.has_split_cache_tokens is True

    @pytest.mark.asyncio
    async def test_record_calculates_total_if_missing(self, mock_db):
        """When total_tokens is None, it should be calculated from prompt + completion."""
        usage = UsageInfo(
            provider="deepseek",
            model="deepseek-v3",
            task_type="embedding",
            prompt_tokens=200,
            completion_tokens=0,
            total_tokens=0,  # falsy; triggers prompt + completion calculation
            estimated_cost=0.0,
        )

        await record_usage(mock_db, USER_ID, usage)

        added_obj = mock_db.add.call_args[0][0]
        # total = 0 is falsy, so total = prompt + completion = 200
        assert added_obj.total_tokens == 200

    @pytest.mark.asyncio
    async def test_record_without_conversation_id(self, mock_db):
        usage = UsageInfo(
            provider="openai", model="gpt-4", task_type="diary",
            prompt_tokens=10, completion_tokens=5, total_tokens=15,
        )

        await record_usage(mock_db, USER_ID, usage)

        added_obj = mock_db.add.call_args[0][0]
        assert added_obj.conversation_id is None

    @pytest.mark.asyncio
    async def test_record_defaults_task_type_to_unknown(self, mock_db):
        usage = UsageInfo(
            provider="openai", model="gpt-4", task_type=None,
            prompt_tokens=10, completion_tokens=5, total_tokens=15,
        )

        # task_type is None, but the code does `usage.task_type or "unknown"`
        await record_usage(mock_db, USER_ID, usage)

        added_obj = mock_db.add.call_args[0][0]
        assert added_obj.task_type == "unknown"


# ---------------------------------------------------------------------------
# get_usage_history
# ---------------------------------------------------------------------------

class TestGetUsageHistory:
    @pytest.mark.asyncio
    async def test_basic_call(self, mock_db):
        mock_scalars = MagicMock()
        mock_scalars.all.return_value = ["entry1", "entry2"]
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalars=MagicMock(return_value=mock_scalars),
        ))

        result = await get_usage_history(mock_db, USER_ID)

        assert result == ["entry1", "entry2"]
        mock_db.execute.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_with_date_filters(self, mock_db):
        mock_scalars = MagicMock()
        mock_scalars.all.return_value = []
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalars=MagicMock(return_value=mock_scalars),
        ))

        result = await get_usage_history(
            mock_db, USER_ID,
            from_date=date(2026, 1, 1),
            to_date=date(2026, 2, 1),
            limit=50,
            offset=10,
        )

        assert result == []
        mock_db.execute.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_empty_history(self, mock_db):
        mock_scalars = MagicMock()
        mock_scalars.all.return_value = []
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalars=MagicMock(return_value=mock_scalars),
        ))

        result = await get_usage_history(mock_db, USER_ID)
        assert result == []


# ---------------------------------------------------------------------------
# get_usage_summary
# ---------------------------------------------------------------------------

class TestGetUsageSummary:
    @pytest.mark.asyncio
    async def test_returns_daily_rows(self, mock_db):
        """When daily table has rows, they should appear in summary."""
        daily_row = MagicMock()
        daily_row.usage_date = date(2026, 2, 9)
        daily_row.task_type = "main_chat"
        daily_row.total_prompt_tokens = 500
        daily_row.total_cache_write_prompt_tokens = 80
        daily_row.total_cache_read_prompt_tokens = 120
        daily_row.total_completion_tokens = 200
        daily_row.total_tokens = 700
        daily_row.total_cost = 0.05

        daily_scalars = MagicMock()
        daily_scalars.all.return_value = [daily_row]

        ledger_result = MagicMock()
        ledger_result.all.return_value = []

        mock_db.execute = AsyncMock(side_effect=[
            MagicMock(scalars=MagicMock(return_value=daily_scalars)),  # daily query
            ledger_result,  # _aggregate_from_ledger query
        ])

        result = await get_usage_summary(mock_db, USER_ID)

        assert len(result) == 1
        assert result[0]["date"] == "2026-02-09"
        assert result[0]["task_type"] == "main_chat"
        assert result[0]["total_tokens"] == 700
        assert result[0]["cache_write_prompt_tokens"] == 80
        assert result[0]["cache_read_prompt_tokens"] == 120

    @pytest.mark.asyncio
    async def test_supplements_with_ledger_for_uncovered_dates(self, mock_db):
        """Dates not in daily table should be filled from ledger aggregation."""
        # No daily rows
        daily_scalars = MagicMock()
        daily_scalars.all.return_value = []

        # Ledger aggregation returns a row
        ledger_row = MagicMock()
        ledger_row.usage_date = "2026-02-10"
        ledger_row.task_type = "main_chat"
        ledger_row.prompt_tokens = 100
        ledger_row.cache_write_prompt_tokens = 10
        ledger_row.cache_read_prompt_tokens = 25
        ledger_row.completion_tokens = 50
        ledger_row.total_tokens = 150
        ledger_row.estimated_cost = 0.01

        mock_db.execute = AsyncMock(side_effect=[
            MagicMock(scalars=MagicMock(return_value=daily_scalars)),
            MagicMock(all=MagicMock(return_value=[ledger_row])),
        ])

        result = await get_usage_summary(mock_db, USER_ID)

        assert len(result) == 1
        assert result[0]["date"] == "2026-02-10"
        assert result[0]["cache_write_prompt_tokens"] == 10
        assert result[0]["cache_read_prompt_tokens"] == 25

    @pytest.mark.asyncio
    async def test_no_data_returns_empty(self, mock_db):
        daily_scalars = MagicMock()
        daily_scalars.all.return_value = []

        mock_db.execute = AsyncMock(side_effect=[
            MagicMock(scalars=MagicMock(return_value=daily_scalars)),
            MagicMock(all=MagicMock(return_value=[])),
        ])

        result = await get_usage_summary(mock_db, USER_ID)
        assert result == []


# ---------------------------------------------------------------------------
# aggregate_daily
# ---------------------------------------------------------------------------

class TestAggregateDaily:
    @pytest.mark.asyncio
    async def test_aggregate_creates_daily_entries(self, mock_db):
        """When ledger has entries, they should be aggregated into daily table."""
        agg_row = MagicMock()
        agg_row.user_id = USER_ID
        agg_row.usage_date = date(2026, 2, 9)
        agg_row.task_type = "main_chat"
        agg_row.prompt_tokens = 1000
        agg_row.cache_write_prompt_tokens = 100
        agg_row.cache_read_prompt_tokens = 250
        agg_row.completion_tokens = 500
        agg_row.total_tokens = 1500
        agg_row.estimated_cost = 0.10

        # First execute: aggregation query returns rows
        # Second execute: check if daily exists (returns None -> create new)
        mock_db.execute = AsyncMock(side_effect=[
            MagicMock(all=MagicMock(return_value=[agg_row])),
            MagicMock(scalar_one_or_none=MagicMock(return_value=None)),
        ])

        count = await aggregate_daily(mock_db, date(2026, 2, 9))

        assert count == 1
        mock_db.add.assert_called_once()
        mock_db.commit.assert_awaited()

    @pytest.mark.asyncio
    async def test_aggregate_updates_existing_daily(self, mock_db):
        """When a daily entry already exists, it should be updated."""
        agg_row = MagicMock()
        agg_row.user_id = USER_ID
        agg_row.usage_date = date(2026, 2, 9)
        agg_row.task_type = "main_chat"
        agg_row.prompt_tokens = 1000
        agg_row.cache_write_prompt_tokens = 100
        agg_row.cache_read_prompt_tokens = 250
        agg_row.completion_tokens = 500
        agg_row.total_tokens = 1500
        agg_row.estimated_cost = 0.10

        existing_daily = MagicMock()

        mock_db.execute = AsyncMock(side_effect=[
            MagicMock(all=MagicMock(return_value=[agg_row])),
            MagicMock(scalar_one_or_none=MagicMock(return_value=existing_daily)),
        ])

        count = await aggregate_daily(mock_db, date(2026, 2, 9))

        assert count == 1
        # Should update the existing record, not add a new one
        mock_db.add.assert_not_called()
        assert existing_daily.total_prompt_tokens == 1000
        assert existing_daily.total_cache_write_prompt_tokens == 100
        assert existing_daily.total_cache_read_prompt_tokens == 250
        assert existing_daily.total_completion_tokens == 500
        assert existing_daily.total_tokens == 1500

    @pytest.mark.asyncio
    async def test_aggregate_no_data_returns_zero(self, mock_db):
        mock_db.execute = AsyncMock(return_value=MagicMock(
            all=MagicMock(return_value=[]),
        ))

        count = await aggregate_daily(mock_db, date(2026, 2, 9))

        assert count == 0
        mock_db.commit.assert_awaited()

    @pytest.mark.asyncio
    async def test_aggregate_defaults_to_yesterday(self, mock_db):
        """When target_date is None, should aggregate yesterday's data."""
        mock_db.execute = AsyncMock(return_value=MagicMock(
            all=MagicMock(return_value=[]),
        ))

        count = await aggregate_daily(mock_db, target_date=None)

        assert count == 0
        # Verify the function ran without error (implicitly used yesterday)

    @pytest.mark.asyncio
    async def test_aggregate_with_user_id_filter(self, mock_db):
        mock_db.execute = AsyncMock(return_value=MagicMock(
            all=MagicMock(return_value=[]),
        ))

        count = await aggregate_daily(mock_db, date(2026, 2, 9), user_id=USER_ID)

        assert count == 0
        mock_db.execute.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_aggregate_replace_existing_deletes_before_rebuild(self, mock_db):
        mock_db.execute = AsyncMock(return_value=MagicMock(
            all=MagicMock(return_value=[]),
        ))

        count = await aggregate_daily(
            mock_db,
            date(2026, 2, 9),
            user_id=USER_ID,
            replace_existing=True,
        )

        assert count == 0
        assert mock_db.execute.await_count == 2
