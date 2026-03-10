"""Tests for app.services.rag.reranker – memory retrieval reranking."""

import uuid

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from tests.conftest import USER_ID, CHAR_ID
from app.services.rag.reranker import (
    RankedItem,
    rerank,
    build_ranked_candidates,
    rebuild_memory_context_from_ranked,
)
from app.services.rag.trigger import MemoryContext


# ---------------------------------------------------------------------------
# TestRankedItem
# ---------------------------------------------------------------------------
class TestRankedItem:
    def test_default_values(self):
        item = RankedItem("events", "text")
        assert item.source == "events"
        assert item.content == "text"
        assert item.score == 0.0
        assert item.metadata == {}


# ---------------------------------------------------------------------------
# TestRerank
# ---------------------------------------------------------------------------
class TestRerank:
    @pytest.mark.asyncio
    async def test_disabled_returns_original_order(self):
        candidates = [
            RankedItem("events", "a"),
            RankedItem("tasks", "b"),
            RankedItem("characters", "c"),
        ]
        result = await rerank(
            AsyncMock(), USER_ID, CHAR_ID, "query", candidates,
            top_k=10, method="disabled",
        )
        assert result == candidates

    @pytest.mark.asyncio
    async def test_disabled_with_empty_candidates(self):
        result = await rerank(
            AsyncMock(), USER_ID, CHAR_ID, "query", [],
            top_k=10, method="disabled",
        )
        assert result == []

    @pytest.mark.asyncio
    async def test_llm_rerank_sorts_by_score(self):
        candidates = [
            RankedItem("events", "low relevance"),
            RankedItem("tasks", "high relevance"),
        ]
        with patch("app.services.llm.gateway.ModelPolicy") as MockPolicy:
            mock_adapter = AsyncMock()
            mock_response = MagicMock()
            mock_response.content = '[{"index": 0, "score": 3}, {"index": 1, "score": 9}]'
            mock_response.usage = None
            mock_adapter.generate = AsyncMock(return_value=mock_response)
            MockPolicy.resolve = AsyncMock(return_value=mock_adapter)

            result = await rerank(
                AsyncMock(), USER_ID, CHAR_ID, "query", candidates,
                top_k=10, method="llm",
            )

        assert len(result) == 2
        # Higher score first
        assert result[0].content == "high relevance"
        assert result[0].score == pytest.approx(0.9)
        assert result[1].content == "low relevance"
        assert result[1].score == pytest.approx(0.3)

    @pytest.mark.asyncio
    async def test_llm_rerank_fallback_on_error(self):
        candidates = [
            RankedItem("events", "a"),
            RankedItem("tasks", "b"),
            RankedItem("characters", "c"),
        ]
        with patch("app.services.llm.gateway.ModelPolicy") as MockPolicy:
            mock_adapter = AsyncMock()
            mock_adapter.generate = AsyncMock(side_effect=Exception("LLM error"))
            MockPolicy.resolve = AsyncMock(return_value=mock_adapter)

            result = await rerank(
                AsyncMock(), USER_ID, CHAR_ID, "query", candidates,
                top_k=2, method="llm",
            )

        assert len(result) == 2
        assert result[0].content == "a"
        assert result[1].content == "b"

    @pytest.mark.asyncio
    async def test_cross_encoder_returns_original(self):
        candidates = [
            RankedItem("events", "a"),
            RankedItem("tasks", "b"),
            RankedItem("characters", "c"),
        ]
        result = await rerank(
            AsyncMock(), USER_ID, CHAR_ID, "query", candidates,
            top_k=2, method="cross_encoder",
        )
        assert len(result) == 2
        assert result[0].content == "a"
        assert result[1].content == "b"


# ---------------------------------------------------------------------------
# TestBuildRankedCandidates
# ---------------------------------------------------------------------------
class TestBuildRankedCandidates:
    def test_builds_from_memory_context(self):
        mem_ctx = MemoryContext(
            characters=[
                {"name": "Alice", "relationship": "friend", "description": "kind"},
            ],
            events=[
                {"title": "Birthday", "event_date": "2026-01-01", "description": "party"},
            ],
            tasks=[
                {"title": "Buy gift", "status": "pending"},
            ],
        )
        chunk = MagicMock()
        chunk.content = "Some chat text"
        chunk.id = uuid.uuid4()

        result = build_ranked_candidates(mem_ctx, [chunk])

        assert len(result) == 4

        char_item = result[0]
        assert char_item.source == "characters"
        assert "Alice" in char_item.content
        assert "friend" in char_item.content
        assert char_item.metadata == {"name": "Alice", "relationship": "friend", "description": "kind"}

        event_item = result[1]
        assert event_item.source == "events"
        assert "Birthday" in event_item.content
        assert event_item.metadata["title"] == "Birthday"

        task_item = result[2]
        assert task_item.source == "tasks"
        assert "Buy gift" in task_item.content
        assert "[pending]" in task_item.content

        vector_item = result[3]
        assert vector_item.source == "chat_vector"
        assert vector_item.content == "Some chat text"
        assert "id" in vector_item.metadata

    def test_empty_context_returns_empty(self):
        mem_ctx = MemoryContext()
        result = build_ranked_candidates(mem_ctx, [])
        assert result == []


# ---------------------------------------------------------------------------
# TestRebuildMemoryContextFromRanked
# ---------------------------------------------------------------------------
class TestRebuildMemoryContextFromRanked:
    def test_preserves_single_row_data(self):
        mem_ctx = MemoryContext(
            world_anchor={"setting": "modern city"},
            world_anchor_life_track="Went to school",
            mental_state={"mood": "happy"},
        )
        ranked = [
            RankedItem("events", "e", metadata={"title": "Birthday"}),
        ]

        new_ctx = rebuild_memory_context_from_ranked(ranked, mem_ctx)

        assert new_ctx.world_anchor == {"setting": "modern city"}
        assert new_ctx.world_anchor_life_track == "Went to school"
        assert new_ctx.mental_state == {"mood": "happy"}

    def test_rebuilds_multi_row_data(self):
        mem_ctx = MemoryContext()
        ranked = [
            RankedItem("characters", "Alice", metadata={"name": "Alice"}),
            RankedItem("events", "Birthday", metadata={"title": "Birthday"}),
            RankedItem("tasks", "Buy gift", metadata={"title": "Buy gift"}),
            RankedItem("chat_vector", "some text", metadata={"id": "abc"}),
        ]

        new_ctx = rebuild_memory_context_from_ranked(ranked, mem_ctx)

        assert len(new_ctx.characters) == 1
        assert new_ctx.characters[0] == {"name": "Alice"}
        assert len(new_ctx.events) == 1
        assert new_ctx.events[0] == {"title": "Birthday"}
        assert len(new_ctx.tasks) == 1
        assert new_ctx.tasks[0] == {"title": "Buy gift"}
        # chat_vector items are not placed back into MemoryContext fields
        assert new_ctx.chat_summaries == []
