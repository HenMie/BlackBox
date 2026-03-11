"""Tests for app.services.rag.reranker."""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.rag.reranker import (
    RankedItem,
    apply_keep_limits,
    build_chat_candidates,
    build_structured_candidates,
    rebuild_chat_chunks_from_ranked,
    rebuild_memory_context_from_ranked,
    rerank_candidates,
    rerank_chat_candidates,
    rerank_structured_candidates,
    summarize_ranked_sources,
)
from app.services.rag.trigger import MemoryContext
from tests.conftest import CHAR_ID, USER_ID


class TestRankedItem:
    def test_default_values(self):
        item = RankedItem("events", "text")
        assert item.source == "events"
        assert item.content == "text"
        assert item.score == 0.0
        assert item.metadata == {}


class TestRerankCandidates:
    @pytest.mark.asyncio
    async def test_empty_candidates_returns_empty(self):
        result = await rerank_candidates(
            AsyncMock(), USER_ID, CHAR_ID, "query", [], top_k=5
        )
        assert result == []

    @pytest.mark.asyncio
    async def test_sorts_by_score(self):
        candidates = [
            RankedItem("events", "low relevance"),
            RankedItem("tasks", "high relevance"),
        ]

        with patch("app.services.llm.gateway.ModelPolicy") as mock_policy, patch(
            "app.services.rag.reranker.safe_record_usage",
            new=AsyncMock(),
        ):
            adapter = AsyncMock()
            response = MagicMock()
            response.content = '[{"index": 0, "score": 3}, {"index": 1, "score": 9}]'
            response.usage = None
            adapter.generate = AsyncMock(return_value=response)
            mock_policy.resolve = AsyncMock(return_value=adapter)

            result = await rerank_candidates(
                AsyncMock(), USER_ID, CHAR_ID, "query", candidates, top_k=2
            )

        assert [item.content for item in result] == ["high relevance", "low relevance"]
        assert result[0].score == pytest.approx(0.9)
        assert result[1].score == pytest.approx(0.3)

    @pytest.mark.asyncio
    async def test_falls_back_to_original_order_when_generate_fails(self):
        candidates = [
            RankedItem("events", "a"),
            RankedItem("tasks", "b"),
            RankedItem("characters", "c"),
        ]

        with patch("app.services.llm.gateway.ModelPolicy") as mock_policy:
            adapter = AsyncMock()
            adapter.generate = AsyncMock(side_effect=RuntimeError("boom"))
            mock_policy.resolve = AsyncMock(return_value=adapter)

            result = await rerank_candidates(
                AsyncMock(), USER_ID, CHAR_ID, "query", candidates, top_k=2
            )

        assert [item.content for item in result] == ["a", "b"]

    @pytest.mark.asyncio
    async def test_falls_back_to_original_order_when_no_adapter(self):
        candidates = [RankedItem("events", "a"), RankedItem("tasks", "b")]

        with patch("app.services.llm.gateway.ModelPolicy") as mock_policy:
            mock_policy.resolve = AsyncMock(side_effect=RuntimeError("missing"))
            result = await rerank_candidates(
                AsyncMock(), USER_ID, CHAR_ID, "query", candidates, top_k=1
            )

        assert [item.content for item in result] == ["a"]


class TestBuildCandidates:
    def test_build_structured_candidates_from_memory_context(self):
        mem_ctx = MemoryContext(
            characters=[
                {
                    "name": "Alice",
                    "relationship": "friend",
                    "description": "kind",
                    "recent_dynamics": "met yesterday",
                }
            ],
            events=[
                {
                    "title": "Birthday",
                    "event_date": "2026-01-01",
                    "description": "party",
                }
            ],
            tasks=[{"title": "Buy gift", "status": "pending"}],
        )

        result = build_structured_candidates(mem_ctx)

        assert len(result) == 3
        assert result[0].source == "characters"
        assert "Alice" in result[0].content
        assert result[1].source == "events"
        assert "Birthday" in result[1].content
        assert result[2].source == "tasks"
        assert "Buy gift" in result[2].content

    def test_build_chat_candidates_preserves_chunk(self):
        chunk = MagicMock()
        chunk.content = "Some chat text"
        chunk.id = uuid.uuid4()

        result = build_chat_candidates([chunk])

        assert len(result) == 1
        assert result[0].source == "chat_vector"
        assert result[0].content == "Some chat text"
        assert result[0].metadata["chunk"] is chunk


class TestKeepLimits:
    def test_apply_keep_limits_uses_soft_caps_then_overflow(self):
        ranked = [
            RankedItem("events", "event-1", score=0.99),
            RankedItem("events", "event-2", score=0.98),
            RankedItem("events", "event-3", score=0.97),
            RankedItem("characters", "char-1", score=0.96),
            RankedItem("characters", "char-2", score=0.95),
            RankedItem("tasks", "task-1", score=0.94),
            RankedItem("tasks", "task-2", score=0.93),
        ]

        result = apply_keep_limits(
            ranked,
            {"characters": 1, "events": 2, "tasks": 1},
            total_keep=5,
        )

        assert [item.content for item in result] == [
            "event-1",
            "event-2",
            "char-1",
            "task-1",
            "event-3",
        ]

    @pytest.mark.asyncio
    async def test_rerank_structured_candidates_applies_source_limits(self):
        candidates = [
            RankedItem("events", "event-1"),
            RankedItem("characters", "char-1"),
            RankedItem("events", "event-2"),
            RankedItem("tasks", "task-1"),
            RankedItem("characters", "char-2"),
        ]

        with patch(
            "app.services.rag.reranker.rerank_candidates",
            new=AsyncMock(
                return_value=[
                    candidates[0],
                    candidates[1],
                    candidates[2],
                    candidates[3],
                    candidates[4],
                ]
            ),
        ):
            result = await rerank_structured_candidates(
                AsyncMock(),
                USER_ID,
                CHAR_ID,
                "query",
                candidates,
                keep_by_source={"characters": 1, "events": 2, "tasks": 1},
            )

        assert [item.content for item in result] == [
            "event-1",
            "char-1",
            "event-2",
            "task-1",
        ]

    @pytest.mark.asyncio
    async def test_rerank_chat_candidates_limits_total_keep(self):
        candidates = [RankedItem("chat_vector", f"chunk-{i}") for i in range(3)]

        with patch(
            "app.services.rag.reranker.rerank_candidates",
            new=AsyncMock(return_value=candidates[:2]),
        ):
            result = await rerank_chat_candidates(
                AsyncMock(),
                USER_ID,
                CHAR_ID,
                "query",
                candidates,
                keep_k=2,
            )

        assert [item.content for item in result] == ["chunk-0", "chunk-1"]


class TestRebuild:
    def test_rebuild_memory_context_from_ranked_preserves_fixed_sections(self):
        mem_ctx = MemoryContext(
            world_anchor={"setting": "city"},
            mental_state={"mood": "calm"},
        )
        ranked = [
            RankedItem("characters", "Alice", metadata={"name": "Alice"}),
            RankedItem("events", "Birthday", metadata={"title": "Birthday"}),
            RankedItem("tasks", "Buy gift", metadata={"title": "Buy gift"}),
        ]

        rebuilt = rebuild_memory_context_from_ranked(ranked, mem_ctx)

        assert rebuilt.world_anchor == {"setting": "city"}
        assert rebuilt.mental_state == {"mood": "calm"}
        assert rebuilt.characters == [{"name": "Alice"}]
        assert rebuilt.events == [{"title": "Birthday"}]
        assert rebuilt.tasks == [{"title": "Buy gift"}]

    def test_rebuild_chat_chunks_from_ranked(self):
        chunk_1 = MagicMock(content="one")
        chunk_2 = MagicMock(content="two")
        ranked = [
            RankedItem("chat_vector", "one", metadata={"chunk": chunk_1}),
            RankedItem("chat_vector", "two", metadata={"chunk": chunk_2}),
        ]

        assert rebuild_chat_chunks_from_ranked(ranked) == [chunk_1, chunk_2]

    def test_summarize_ranked_sources(self):
        summary = summarize_ranked_sources(
            [
                RankedItem("characters", "a"),
                RankedItem("events", "b"),
                RankedItem("events", "c"),
            ]
        )

        assert summary == {"characters": 1, "events": 2}
