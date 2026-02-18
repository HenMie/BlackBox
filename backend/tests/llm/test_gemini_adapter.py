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
        async for chunk_type, text in adapter.stream_with_thinking(messages, thinking=True):
            chunks.append((chunk_type, text))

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
        async for chunk_type, text in adapter.stream_with_thinking(messages):
            chunks.append((chunk_type, text))

        assert chunks == [("content", "Hello")]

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
        assert gen_config.get("thinkingConfig") == {"thinkingBudget": 2048}
