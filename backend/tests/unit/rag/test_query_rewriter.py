"""Tests for app.services.rag.query_rewriter – LLM-based query rewriting."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.rag.query_rewriter import (
    RewrittenQuery,
    SEARCHABLE_TABLES,
    rewrite_query,
)
from tests.conftest import USER_ID, CHAR_ID


# ── RewrittenQuery dataclass ────────────────────────────────────────────


class TestRewrittenQuery:
    def test_dataclass_fields(self):
        """Verify RewrittenQuery has queries and tables_hint fields."""
        rq = RewrittenQuery(queries=["q1"], tables_hint=["characters"])
        assert rq.queries == ["q1"]
        assert rq.tables_hint == ["characters"]


# ── rewrite_query ────────────────────────────────────────────────────────


class TestRewriteQuery:
    @pytest.mark.asyncio
    async def test_successful_rewrite(self, mock_db):
        """LLM returns valid JSON; queries and tables_hint are passed through."""
        with patch("app.services.llm.gateway.ModelPolicy") as MockPolicy:
            mock_adapter = AsyncMock()
            mock_response = MagicMock()
            mock_response.content = '{"queries": ["q1", "q2"], "tables_hint": ["characters", "events"]}'
            mock_response.usage = None
            mock_adapter.generate = AsyncMock(return_value=mock_response)
            MockPolicy.resolve = AsyncMock(return_value=mock_adapter)

            result = await rewrite_query(mock_db, USER_ID, CHAR_ID, "test message")

        assert result.queries == ["q1", "q2"]
        assert result.tables_hint == ["characters", "events"]

    @pytest.mark.asyncio
    async def test_filters_invalid_tables(self, mock_db):
        """Tables not in SEARCHABLE_TABLES are filtered out."""
        with patch("app.services.llm.gateway.ModelPolicy") as MockPolicy:
            mock_adapter = AsyncMock()
            mock_response = MagicMock()
            mock_response.content = '{"queries": ["q1"], "tables_hint": ["characters", "invalid_table", "events"]}'
            mock_response.usage = None
            mock_adapter.generate = AsyncMock(return_value=mock_response)
            MockPolicy.resolve = AsyncMock(return_value=mock_adapter)

            result = await rewrite_query(mock_db, USER_ID, CHAR_ID, "test message")

        assert "invalid_table" not in result.tables_hint
        assert set(result.tables_hint).issubset(SEARCHABLE_TABLES)
        assert result.tables_hint == ["characters", "events"]

    @pytest.mark.asyncio
    async def test_fallback_on_adapter_error(self, mock_db):
        """When ModelPolicy.resolve raises for both task types, return fallback."""
        with patch("app.services.llm.gateway.ModelPolicy") as MockPolicy:
            MockPolicy.resolve = AsyncMock(side_effect=Exception("no adapter"))

            result = await rewrite_query(mock_db, USER_ID, CHAR_ID, "hello")

        assert result.queries == ["hello"]
        assert set(result.tables_hint) == SEARCHABLE_TABLES

    @pytest.mark.asyncio
    async def test_fallback_on_json_parse_error(self, mock_db):
        """When adapter returns non-JSON text, return fallback."""
        with patch("app.services.llm.gateway.ModelPolicy") as MockPolicy:
            mock_adapter = AsyncMock()
            mock_response = MagicMock()
            mock_response.content = "this is not json at all"
            mock_response.usage = None
            mock_adapter.generate = AsyncMock(return_value=mock_response)
            MockPolicy.resolve = AsyncMock(return_value=mock_adapter)

            result = await rewrite_query(mock_db, USER_ID, CHAR_ID, "my message")

        assert result.queries == ["my message"]
        assert set(result.tables_hint) == SEARCHABLE_TABLES

    @pytest.mark.asyncio
    async def test_fallback_on_empty_queries(self, mock_db):
        """When LLM returns empty queries list, it is passed through as-is."""
        with patch("app.services.llm.gateway.ModelPolicy") as MockPolicy:
            mock_adapter = AsyncMock()
            mock_response = MagicMock()
            mock_response.content = '{"queries": [], "tables_hint": ["characters"]}'
            mock_response.usage = None
            mock_adapter.generate = AsyncMock(return_value=mock_response)
            MockPolicy.resolve = AsyncMock(return_value=mock_adapter)

            result = await rewrite_query(mock_db, USER_ID, CHAR_ID, "my question")

        # parsed.get("queries", [user_message]) returns [] when key exists but is empty
        assert result.queries == []
        assert result.tables_hint == ["characters"]

    @pytest.mark.asyncio
    async def test_recent_context_included_in_prompt(self, mock_db):
        """When recent_context is provided, it appears in the user prompt sent to LLM."""
        with patch("app.services.llm.gateway.ModelPolicy") as MockPolicy:
            mock_adapter = AsyncMock()
            mock_response = MagicMock()
            mock_response.content = '{"queries": ["q1"], "tables_hint": ["characters"]}'
            mock_response.usage = None
            mock_adapter.generate = AsyncMock(return_value=mock_response)
            MockPolicy.resolve = AsyncMock(return_value=mock_adapter)

            recent = ["User: hi", "AI: hello there"]
            await rewrite_query(
                mock_db, USER_ID, CHAR_ID, "what happened",
                recent_context=recent,
            )

        # Verify generate was called and the user message contains context
        mock_adapter.generate.assert_called_once()
        messages = mock_adapter.generate.call_args[0][0]
        user_msg = messages[1].content
        assert "User: hi" in user_msg
        assert "AI: hello there" in user_msg
        assert "what happened" in user_msg
