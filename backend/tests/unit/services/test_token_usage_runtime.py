from unittest.mock import AsyncMock, patch

import pytest

from app.services.llm.base import UsageInfo
from app.services.token_usage_runtime import safe_record_usage
from tests.conftest import USER_ID


@pytest.mark.asyncio
async def test_safe_record_usage_rolls_back_failed_commit():
    db = AsyncMock()
    db.commit = AsyncMock(side_effect=RuntimeError("commit failed"))
    db.rollback = AsyncMock()

    usage = UsageInfo(
        provider="openai",
        model="gpt-4o",
        task_type=None,
        completion_tokens=8,
        total_tokens=8,
    )

    with patch(
        "app.services.token_usage_runtime.record_usage",
        new=AsyncMock(),
    ) as mock_record_usage:
        await safe_record_usage(
            db,
            USER_ID,
            usage,
            task_type="main_chat",
        )

    mock_record_usage.assert_awaited_once()
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_safe_record_usage_ignores_invalid_usage():
    db = AsyncMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()

    with patch(
        "app.services.token_usage_runtime.record_usage",
        new=AsyncMock(),
    ) as mock_record_usage:
        await safe_record_usage(
            db,
            USER_ID,
            AsyncMock(),
            task_type="main_chat",
        )

    mock_record_usage.assert_not_awaited()
    db.commit.assert_not_awaited()
    db.rollback.assert_awaited_once()
