import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.token_usage_pricing import reprice_model_preset_usage
from tests.conftest import USER_ID

PRESET_ID = uuid.UUID("00000000-0000-0000-0000-000000000088")


def _make_scalars_result(values):
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=values)))
    return result


def _make_preset(**overrides):
    preset = MagicMock()
    preset.id = PRESET_ID
    preset.user_id = None
    preset.provider = "openai"
    preset.model_name = "gpt-4o"
    preset.preset_type = "text"
    preset.input_price_per_million = 1.2
    preset.cache_write_input_price_per_million = 0.3
    preset.cache_read_input_price_per_million = 0.1
    preset.output_price_per_million = 4.8
    for key, value in overrides.items():
        setattr(preset, key, value)
    return preset


def _make_ledger(**overrides):
    entry = MagicMock()
    entry.user_id = USER_ID
    entry.provider = "openai"
    entry.model = "gpt-4o"
    entry.task_type = "main_chat"
    entry.prompt_tokens = 100
    entry.cache_write_prompt_tokens = 10
    entry.cache_read_prompt_tokens = 20
    entry.completion_tokens = 50
    entry.model_preset_id = None
    entry.estimated_cost = 0.0
    entry.has_split_cache_tokens = True
    entry.created_at = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)
    for key, value in overrides.items():
        setattr(entry, key, value)
    return entry


@pytest.mark.asyncio
async def test_reprice_updates_only_linked_entries(mock_db):
    preset = _make_preset()
    linked_entry = _make_ledger(model_preset_id=PRESET_ID)
    historical_entry = _make_ledger()
    mock_db.execute = AsyncMock(return_value=_make_scalars_result([linked_entry]))

    with patch("app.services.token_usage_pricing.aggregate_daily", new=AsyncMock()) as mock_aggregate:
        await reprice_model_preset_usage(mock_db, preset)

    assert linked_entry.estimated_cost > 0
    assert historical_entry.model_preset_id is None
    assert historical_entry.estimated_cost == 0.0
    mock_aggregate.assert_awaited_once_with(
        mock_db,
        target_date=linked_entry.created_at.date(),
        user_id=USER_ID,
        commit=False,
        replace_existing=True,
    )


@pytest.mark.asyncio
async def test_reprice_updates_legacy_linked_entries(mock_db):
    preset = _make_preset()
    legacy_entry = _make_ledger(
        model_preset_id=PRESET_ID,
        has_split_cache_tokens=False,
        cache_write_prompt_tokens=0,
        cache_read_prompt_tokens=20,
    )
    mock_db.execute = AsyncMock(return_value=_make_scalars_result([legacy_entry]))

    with patch("app.services.token_usage_pricing.aggregate_daily", new=AsyncMock()) as mock_aggregate:
        await reprice_model_preset_usage(mock_db, preset)

    assert legacy_entry.estimated_cost > 0
    mock_aggregate.assert_awaited_once_with(
        mock_db,
        target_date=legacy_entry.created_at.date(),
        user_id=USER_ID,
        commit=False,
        replace_existing=True,
    )
