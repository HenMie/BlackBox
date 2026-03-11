"""Tests for GeminiAdapter.stream_with_thinking()."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.llm.base import LLMMessage
from app.services.llm.gemini_adapter import GeminiAdapter


@pytest.fixture
def adapter():
    return GeminiAdapter(api_key="test-key", model="gemini-2.0-flash")


@pytest.fixture
def adapter_gemini3():
    return GeminiAdapter(api_key="test-key", model="gemini-3-pro-preview")


@pytest.fixture
def adapter_gemini3_flash():
    return GeminiAdapter(api_key="test-key", model="gemini-3-flash-preview")


@pytest.fixture
def adapter_gemini31_pro():
    return GeminiAdapter(api_key="test-key", model="gemini-3.1-pro-preview")


def _make_sse_lines(chunks: list[dict]) -> list[str]:
    return [f"data: {json.dumps(c)}" for c in chunks]


class TestStreamWithThinking:
    @pytest.mark.asyncio
    @patch("app.services.llm.gemini_adapter.httpx.AsyncClient")
    async def test_thought_parts_yield_thinking(self, MockAsyncClient, adapter):
        """Verify parts with thought=True yield ('thinking', ...)."""
        sse_chunks = [
            {"candidates": [{"content": {"parts": [
                {"text": "Analyzing...", "thought": True},
            ]}}]},
            {"candidates": [{"content": {"parts": [
                {"text": "The result is:", "thought": False},
            ]}}]},
        ]
        lines = _make_sse_lines(sse_chunks)

        async def _aiter_lines():
            for line in lines:
                yield line

        mock_stream_resp = MagicMock()
        mock_stream_resp.raise_for_status = MagicMock()
        mock_stream_resp.aiter_lines = _aiter_lines
        mock_stream_resp.__aenter__ = AsyncMock(return_value=mock_stream_resp)
        mock_stream_resp.__aexit__ = AsyncMock(return_value=False)

        mock_client = AsyncMock()
        mock_client.stream = MagicMock(return_value=mock_stream_resp)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        MockAsyncClient.return_value = mock_client

        messages = [LLMMessage(role="user", content="Analyze this")]
        chunks = []
        async for event in adapter.stream_with_thinking(messages, thinking=True):
            chunks.append((event.type, event.text))

        assert chunks == [
            ("thinking", "Analyzing..."),
            ("content", "The result is:"),
        ]

    @pytest.mark.asyncio
    @patch("app.services.llm.gemini_adapter.httpx.AsyncClient")
    async def test_no_thought_field_yields_content(self, MockAsyncClient, adapter):
        """When parts have no 'thought' field, all output is content."""
        sse_chunks = [
            {"candidates": [{"content": {"parts": [{"text": "Hello"}]}}]},
        ]
        lines = _make_sse_lines(sse_chunks)

        async def _aiter_lines():
            for line in lines:
                yield line

        mock_stream_resp = MagicMock()
        mock_stream_resp.raise_for_status = MagicMock()
        mock_stream_resp.aiter_lines = _aiter_lines
        mock_stream_resp.__aenter__ = AsyncMock(return_value=mock_stream_resp)
        mock_stream_resp.__aexit__ = AsyncMock(return_value=False)

        mock_client = AsyncMock()
        mock_client.stream = MagicMock(return_value=mock_stream_resp)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        MockAsyncClient.return_value = mock_client

        messages = [LLMMessage(role="user", content="Hi")]
        chunks = []
        async for event in adapter.stream_with_thinking(messages):
            chunks.append((event.type, event.text))

        assert chunks == [("content", "Hello")]


class TestNormalizeUsage:
    def test_reads_cached_content_tokens(self):
        adapter = GeminiAdapter(api_key="test-key", model="gemini-2.0-flash")

        usage = adapter.normalize_usage({
            "promptTokenCount": 90,
            "cachedContentTokenCount": 25,
            "candidatesTokenCount": 10,
            "totalTokenCount": 100,
        })

        assert usage.prompt_tokens == 90
        assert usage.cache_write_prompt_tokens == 0
        assert usage.cache_read_prompt_tokens == 25
        assert usage.total_tokens == 100

    @pytest.mark.asyncio
    @patch("app.services.llm.gemini_adapter.httpx.AsyncClient")
    async def test_thinking_config_in_payload(self, MockAsyncClient, adapter):
        """Verify thinking=True sends thinkingConfig in generation config."""
        async def _aiter_lines():
            return
            yield  # make it an async generator

        mock_stream_resp = MagicMock()
        mock_stream_resp.raise_for_status = MagicMock()
        mock_stream_resp.aiter_lines = _aiter_lines
        mock_stream_resp.__aenter__ = AsyncMock(return_value=mock_stream_resp)
        mock_stream_resp.__aexit__ = AsyncMock(return_value=False)

        mock_client = AsyncMock()
        mock_client.stream = MagicMock(return_value=mock_stream_resp)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        MockAsyncClient.return_value = mock_client

        messages = [LLMMessage(role="user", content="Think")]
        async for _ in adapter.stream_with_thinking(messages, thinking=True, max_tokens=2048):
            pass

        call_args = mock_client.stream.call_args
        payload = call_args[1].get("json") or call_args.kwargs.get("json", {})
        gen_config = payload.get("generationConfig", {})
        assert gen_config.get("thinkingConfig") == {
            "thinkingBudget": 2048,
            "includeThoughts": True,
        }

    @pytest.mark.asyncio
    @patch("app.services.llm.gemini_adapter.httpx.AsyncClient")
    async def test_reasoning_effort_maps_to_thinking_level_for_gemini3(
        self,
        MockAsyncClient,
        adapter_gemini3,
    ):
        """Gemini 3 maps reasoning_effort to thinkingLevel in thinkingConfig."""
        async def _aiter_lines():
            return
            yield  # make it an async generator

        mock_stream_resp = MagicMock()
        mock_stream_resp.raise_for_status = MagicMock()
        mock_stream_resp.aiter_lines = _aiter_lines
        mock_stream_resp.__aenter__ = AsyncMock(return_value=mock_stream_resp)
        mock_stream_resp.__aexit__ = AsyncMock(return_value=False)

        mock_client = AsyncMock()
        mock_client.stream = MagicMock(return_value=mock_stream_resp)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        MockAsyncClient.return_value = mock_client

        messages = [LLMMessage(role="user", content="Think harder")]
        async for _ in adapter_gemini3.stream_with_thinking(
            messages,
            thinking=True,
            reasoning_effort="high",
            max_tokens=1024,
        ):
            pass

        call_args = mock_client.stream.call_args
        payload = call_args[1].get("json") or call_args.kwargs.get("json", {})
        gen_config = payload.get("generationConfig", {})
        assert gen_config.get("thinkingConfig") == {
            "thinkingBudget": 1024,
            "includeThoughts": True,
            "thinkingLevel": "HIGH",
        }

    @pytest.mark.asyncio
    @patch("app.services.llm.gemini_adapter.httpx.AsyncClient")
    async def test_gemini3_pro_medium_effort_downgrades_to_high(
        self,
        MockAsyncClient,
        adapter_gemini3,
    ):
        """Gemini 3 Pro does not support MEDIUM; fallback to HIGH."""
        async def _aiter_lines():
            return
            yield  # make it an async generator

        mock_stream_resp = MagicMock()
        mock_stream_resp.raise_for_status = MagicMock()
        mock_stream_resp.aiter_lines = _aiter_lines
        mock_stream_resp.__aenter__ = AsyncMock(return_value=mock_stream_resp)
        mock_stream_resp.__aexit__ = AsyncMock(return_value=False)

        mock_client = AsyncMock()
        mock_client.stream = MagicMock(return_value=mock_stream_resp)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        MockAsyncClient.return_value = mock_client

        messages = [LLMMessage(role="user", content="Think medium")]
        async for _ in adapter_gemini3.stream_with_thinking(
            messages,
            thinking=True,
            reasoning_effort="medium",
        ):
            pass

        call_args = mock_client.stream.call_args
        payload = call_args[1].get("json") or call_args.kwargs.get("json", {})
        gen_config = payload.get("generationConfig", {})
        assert gen_config.get("thinkingConfig", {}).get("thinkingLevel") == "HIGH"

    @pytest.mark.asyncio
    @patch("app.services.llm.gemini_adapter.httpx.AsyncClient")
    async def test_gemini3_flash_keeps_medium_level(
        self,
        MockAsyncClient,
        adapter_gemini3_flash,
    ):
        """Gemini 3 Flash supports MEDIUM thinking level."""
        async def _aiter_lines():
            return
            yield  # make it an async generator

        mock_stream_resp = MagicMock()
        mock_stream_resp.raise_for_status = MagicMock()
        mock_stream_resp.aiter_lines = _aiter_lines
        mock_stream_resp.__aenter__ = AsyncMock(return_value=mock_stream_resp)
        mock_stream_resp.__aexit__ = AsyncMock(return_value=False)

        mock_client = AsyncMock()
        mock_client.stream = MagicMock(return_value=mock_stream_resp)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        MockAsyncClient.return_value = mock_client

        messages = [LLMMessage(role="user", content="Think medium")]
        async for _ in adapter_gemini3_flash.stream_with_thinking(
            messages,
            thinking=True,
            reasoning_effort="medium",
        ):
            pass

        call_args = mock_client.stream.call_args
        payload = call_args[1].get("json") or call_args.kwargs.get("json", {})
        gen_config = payload.get("generationConfig", {})
        assert gen_config.get("thinkingConfig", {}).get("thinkingLevel") == "MEDIUM"

    @pytest.mark.asyncio
    @patch("app.services.llm.gemini_adapter.httpx.AsyncClient")
    async def test_gemini31_pro_keeps_medium_level(
        self,
        MockAsyncClient,
        adapter_gemini31_pro,
    ):
        """Gemini 3.1 Pro supports MEDIUM thinking level."""
        async def _aiter_lines():
            return
            yield  # make it an async generator

        mock_stream_resp = MagicMock()
        mock_stream_resp.raise_for_status = MagicMock()
        mock_stream_resp.aiter_lines = _aiter_lines
        mock_stream_resp.__aenter__ = AsyncMock(return_value=mock_stream_resp)
        mock_stream_resp.__aexit__ = AsyncMock(return_value=False)

        mock_client = AsyncMock()
        mock_client.stream = MagicMock(return_value=mock_stream_resp)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        MockAsyncClient.return_value = mock_client

        messages = [LLMMessage(role="user", content="Think medium")]
        async for _ in adapter_gemini31_pro.stream_with_thinking(
            messages,
            thinking=True,
            reasoning_effort="medium",
        ):
            pass

        call_args = mock_client.stream.call_args
        payload = call_args[1].get("json") or call_args.kwargs.get("json", {})
        gen_config = payload.get("generationConfig", {})
        assert gen_config.get("thinkingConfig", {}).get("thinkingLevel") == "MEDIUM"
