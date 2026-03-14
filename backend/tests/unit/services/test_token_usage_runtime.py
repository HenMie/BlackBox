from unittest.mock import AsyncMock, patch

import pytest

from app.services.llm.base import LLMRuntimePricing, UsageInfo
from app.services.llm.openai_adapter import OpenAIAdapter
from app.services.token_usage_runtime import RuntimeUsageService, safe_record_usage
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


def test_finalize_stream_usage_keeps_provider_usage_as_exact():
    adapter = OpenAIAdapter(api_key="sk-test", model="gpt-4o")
    usage = UsageInfo(
        provider="openai",
        model="gpt-4o",
        task_type=None,
        prompt_tokens=10,
        completion_tokens=5,
        total_tokens=15,
    )

    result = RuntimeUsageService.finalize_stream_usage(
        adapter,
        usage,
        content="ignored",
        task_type="main_chat",
    )

    assert result.mode == "exact_provider"
    assert result.source == "provider_usage"
    assert result.usage.task_type == "main_chat"
    assert result.usage.total_tokens == 15


def test_finalize_stream_usage_emits_estimated_fallback_when_missing_usage():
    adapter = OpenAIAdapter(
        api_key="sk-test",
        model="gpt-4o",
        pricing=LLMRuntimePricing(output_price_per_million=4.8),
    )

    result = RuntimeUsageService.finalize_stream_usage(
        adapter,
        None,
        content="abcdefgh",
        task_type="main_chat",
    )

    assert result.mode == "estimated_fallback"
    assert result.reason == "stream_missing_usage"
    assert result.usage.provider == "openai"
    assert result.usage.completion_tokens == 1
    assert result.usage.total_tokens == 1


def test_finalize_stream_usage_treats_openai_compat_base_url_as_estimated_truth():
    adapter = OpenAIAdapter(
        api_key="sk-test",
        model="gpt-4o",
        base_url="https://compat.example/v1",
    )

    result = RuntimeUsageService.finalize_stream_usage(
        adapter,
        None,
        content="abcdefgh",
        task_type="main_chat",
    )

    assert result.mode == "estimated_fallback"
    assert result.source == "local_chars_per_token"
    assert result.usage.completion_tokens == 2
    assert result.usage.total_tokens == 2
