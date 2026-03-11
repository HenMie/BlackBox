"""Tests for app.services.rag.trigger – vector-based memory loading & prompt rendering."""

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services.rag.trigger import (
    MemoryContext,
    load_memory_context,
    load_recent_summaries,
    load_summaries_for_chunks,
    load_summaries_for_vector_hits,
)

# Re-use conftest constants
from tests.conftest import USER_ID, CHAR_ID, CONV_ID, make_world_anchor, make_mental_state


# ── MemoryContext.to_prompt_text ─────────────────────────────────────────


class TestMemoryContextPrompt:
    def test_empty_context_returns_empty_string(self):
        ctx = MemoryContext()
        assert ctx.to_prompt_text() == ""

    def test_world_anchor_section(self):
        ctx = MemoryContext(world_anchor={"setting": "modern city"})
        text = ctx.to_prompt_text()
        assert "[World Setting]" in text
        assert "modern city" in text

    def test_life_track_section(self):
        ctx = MemoryContext(world_anchor_life_track="User went to school")
        text = ctx.to_prompt_text()
        assert "[Recent Life]" in text
        assert "User went to school" in text

    def test_mental_state_section(self):
        ctx = MemoryContext(mental_state={"mood": "happy"})
        text = ctx.to_prompt_text()
        assert "[Mental State]" in text
        assert "happy" in text

    def test_characters_section_with_relationship(self):
        ctx = MemoryContext(characters=[
            {"name": "Alice", "relationship": "friend", "recent_dynamics": "met yesterday"},
        ])
        text = ctx.to_prompt_text()
        assert "[Known People]" in text
        assert "Alice" in text
        assert "(friend)" in text
        assert "- met yesterday" in text

    def test_events_section_with_date(self):
        ctx = MemoryContext(events=[
            {"title": "Birthday", "event_date": "2026-03-15"},
        ])
        text = ctx.to_prompt_text()
        assert "[Events]" in text
        assert "Birthday" in text
        assert "(2026-03-15)" in text

    def test_tasks_section(self):
        ctx = MemoryContext(tasks=[
            {"title": "Buy groceries", "status": "pending"},
        ])
        text = ctx.to_prompt_text()
        assert "[Tasks]" in text
        assert "Buy groceries [pending]" in text

    def test_chat_summaries_section(self):
        ctx = MemoryContext(chat_summaries=[
            {"summary": "User discussed weekend plans"},
            {"summary": "User asked about the weather"},
        ])
        text = ctx.to_prompt_text()
        assert "[Chat History Summary]" in text
        assert "User discussed weekend plans" in text
        assert "User asked about the weather" in text

    def test_prompt_text_trims_non_cjk_by_quarter_tokens(self):
        ctx = MemoryContext(tasks=[{"title": "abcd", "status": ""}])
        assert ctx.to_prompt_text(max_tokens=3) == "[Tasks]\nabcd"

    def test_prompt_text_trims_cjk_by_single_tokens(self):
        ctx = MemoryContext(tasks=[{"title": "你好世界", "status": "pending"}])
        assert ctx.to_prompt_text(max_tokens=3) == "[Tasks]\n你"


# ── load_memory_context ──────────────────────────────────────────────────


class TestLoadMemoryContext:
    @pytest.mark.asyncio
    async def test_loads_world_anchor_and_mental_state_with_no_vector(self):
        """When query_vector is None, still loads single-row tables but skips multi-row vector search."""
        wa = make_world_anchor(
            content={"setting": "forest"},
            recent_life_track="Walked in the park",
        )
        ms = make_mental_state(content={"mood": "calm"})

        db = AsyncMock()
        call_count = 0

        async def _execute(stmt):
            nonlocal call_count
            call_count += 1
            result = MagicMock()
            if call_count == 1:
                # visibility config query - return empty (defaults to "on")
                scalars_mock = MagicMock()
                scalars_mock.all.return_value = []
                result.scalars.return_value = scalars_mock
            elif call_count == 2:
                # world_anchor query
                result.scalar_one_or_none.return_value = wa
            elif call_count == 3:
                # mental_state query
                result.scalar_one_or_none.return_value = ms
            else:
                scalars_mock = MagicMock()
                scalars_mock.all.return_value = []
                result.scalars.return_value = scalars_mock
                result.scalar_one_or_none.return_value = None
            return result

        db.execute = AsyncMock(side_effect=_execute)

        ctx = await load_memory_context(db, USER_ID, CHAR_ID, "hello")

        assert ctx.world_anchor == {"setting": "forest"}
        assert ctx.world_anchor_life_track == "Walked in the park"
        assert ctx.mental_state == {"mood": "calm"}
        # No vector search performed, multi-row tables stay empty
        assert ctx.characters == []
        assert ctx.events == []
        assert ctx.tasks == []
        # Only 3 queries: visibility + world_anchor + mental_state
        assert call_count == 3

    @pytest.mark.asyncio
    async def test_returns_empty_when_no_records(self):
        """When no memory records exist, context fields are None/empty."""
        db = AsyncMock()
        result = MagicMock()
        result.scalar_one_or_none.return_value = None
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = []
        result.scalars.return_value = scalars_mock
        db.execute = AsyncMock(return_value=result)

        ctx = await load_memory_context(db, USER_ID, CHAR_ID, "hey")

        assert ctx.world_anchor is None
        assert ctx.mental_state is None
        assert ctx.characters == []
        assert ctx.chat_summaries == []
        assert ctx.events == []
        assert ctx.tasks == []

    @pytest.mark.asyncio
    async def test_vector_search_loads_characters(self):
        """When query_vector is provided and tables_hint includes 'characters', returns character records."""
        mock_char = MagicMock()
        mock_char.name = "Alice"
        mock_char.relationship = "friend"
        mock_char.description = "A close friend"
        mock_char.recent_dynamics = "met yesterday"

        db = AsyncMock()
        call_count = 0

        async def _execute(stmt):
            nonlocal call_count
            call_count += 1
            result = MagicMock()
            if call_count == 1:
                # visibility config - empty (defaults to "on")
                scalars_mock = MagicMock()
                scalars_mock.all.return_value = []
                result.scalars.return_value = scalars_mock
            elif call_count == 2:
                # world_anchor
                result.scalar_one_or_none.return_value = None
            elif call_count == 3:
                # mental_state
                result.scalar_one_or_none.return_value = None
            elif call_count == 4:
                # vector search for characters
                scalars_mock = MagicMock()
                scalars_mock.all.return_value = [mock_char]
                result.scalars.return_value = scalars_mock
            else:
                scalars_mock = MagicMock()
                scalars_mock.all.return_value = []
                result.scalars.return_value = scalars_mock
            return result

        db.execute = AsyncMock(side_effect=_execute)

        ctx = await load_memory_context(
            db, USER_ID, CHAR_ID, "who is Alice?",
            query_vector=[0.1] * 10,
            tables_hint=["characters"],
        )

        assert len(ctx.characters) == 1
        assert ctx.characters[0]["name"] == "Alice"
        assert ctx.characters[0]["relationship"] == "friend"
        assert ctx.characters[0]["recent_dynamics"] == "met yesterday"

    @pytest.mark.asyncio
    async def test_visibility_off_skips_table(self):
        """When visibility config has visible=False for a table, that table is skipped."""
        vis_config = MagicMock()
        vis_config.table_name = "characters"
        vis_config.visible = False

        db = AsyncMock()
        call_count = 0

        async def _execute(stmt):
            nonlocal call_count
            call_count += 1
            result = MagicMock()
            if call_count == 1:
                # visibility config - characters is invisible
                scalars_mock = MagicMock()
                scalars_mock.all.return_value = [vis_config]
                result.scalars.return_value = scalars_mock
            elif call_count == 2:
                # world_anchor
                result.scalar_one_or_none.return_value = None
            elif call_count == 3:
                # mental_state
                result.scalar_one_or_none.return_value = None
            else:
                scalars_mock = MagicMock()
                scalars_mock.all.return_value = []
                result.scalars.return_value = scalars_mock
            return result

        db.execute = AsyncMock(side_effect=_execute)

        ctx = await load_memory_context(
            db, USER_ID, CHAR_ID, "who is Alice?",
            query_vector=[0.1] * 10,
            tables_hint=["characters"],
        )

        # characters should be empty because visibility is False
        assert ctx.characters == []
        # Only 3 queries: visibility + world_anchor + mental_state (no vector search for characters)
        assert call_count == 3


# ── load_recent_summaries ────────────────────────────────────────────────


class TestLoadRecentSummaries:
    @pytest.mark.asyncio
    async def test_returns_summaries_in_turn_range(self):
        """Mock DB returns MemoryChatSummary records, verify conversion to dicts."""
        mock_summary_1 = MagicMock()
        mock_summary_1.summary = "Discussed weekend plans"
        mock_summary_1.turn_start = 5
        mock_summary_1.turn_end = 8
        mock_summary_1.conversation_id = CONV_ID

        mock_summary_2 = MagicMock()
        mock_summary_2.summary = "Talked about hobbies"
        mock_summary_2.turn_start = 1
        mock_summary_2.turn_end = 4
        mock_summary_2.conversation_id = CONV_ID

        db = AsyncMock()
        result = MagicMock()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [mock_summary_1, mock_summary_2]
        result.scalars.return_value = scalars_mock
        db.execute = AsyncMock(return_value=result)

        summaries = await load_recent_summaries(
            db, USER_ID, CHAR_ID, CONV_ID,
            skip_turns=10, load_turns=10,
        )

        assert len(summaries) == 2
        assert summaries[0]["summary"] == "Discussed weekend plans"
        assert summaries[0]["turn_start"] == 5
        assert summaries[0]["turn_end"] == 8
        assert summaries[0]["conversation_id"] == str(CONV_ID)
        assert summaries[1]["summary"] == "Talked about hobbies"
        assert summaries[1]["turn_start"] == 1
        assert summaries[1]["turn_end"] == 4

    @pytest.mark.asyncio
    async def test_returns_empty_when_no_summaries(self):
        """When DB returns no summaries, result is an empty list."""
        db = AsyncMock()
        result = MagicMock()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = []
        result.scalars.return_value = scalars_mock
        db.execute = AsyncMock(return_value=result)

        summaries = await load_recent_summaries(
            db, USER_ID, CHAR_ID, CONV_ID,
            skip_turns=10, load_turns=5,
        )

        assert summaries == []


# ── load_summaries_for_chunks ────────────────────────────────────────────


class TestLoadSummariesForChunks:
    @pytest.mark.asyncio
    async def test_returns_empty_for_empty_ranges(self):
        """When chunk_turn_ranges is empty, returns [] without querying DB."""
        db = AsyncMock()

        summaries = await load_summaries_for_chunks(
            db, USER_ID, CHAR_ID, [],
        )

        assert summaries == []
        db.execute.assert_not_called()

    @pytest.mark.asyncio
    async def test_returns_overlapping_summaries(self):
        """When given turn ranges, mock DB returns overlapping summaries."""
        mock_summary = MagicMock()
        mock_summary.summary = "Context around chunk"
        mock_summary.turn_start = 3
        mock_summary.turn_end = 7

        db = AsyncMock()
        result = MagicMock()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [mock_summary]
        result.scalars.return_value = scalars_mock
        db.execute = AsyncMock(return_value=result)

        summaries = await load_summaries_for_chunks(
            db, USER_ID, CHAR_ID,
            chunk_turn_ranges=[(4, 6), (10, 15)],
        )

        assert len(summaries) == 1
        assert summaries[0]["summary"] == "Context around chunk"
        assert summaries[0]["turn_start"] == 3
        assert summaries[0]["turn_end"] == 7
        db.execute.assert_called_once()


class TestLoadSummariesForVectorHits:
    @pytest.mark.asyncio
    async def test_returns_neighbor_summaries_in_chunk_order(self):
        chunk_b = MagicMock()
        chunk_b.source_message_ids = ["00000000-0000-0000-0000-00000000000b"]
        chunk_g = MagicMock()
        chunk_g.source_message_ids = ["00000000-0000-0000-0000-000000000001"]

        msg_b = uuid.UUID("00000000-0000-0000-0000-00000000000b")
        msg_g = uuid.UUID("00000000-0000-0000-0000-000000000001")

        def _summary(summary_id: str, text: str, start: int, end: int):
            item = MagicMock()
            item.id = uuid.UUID(summary_id)
            item.summary = text
            item.turn_start = start
            item.turn_end = end
            item.conversation_id = CONV_ID
            return item

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[
            MagicMock(all=MagicMock(return_value=[
                (msg_b, CONV_ID, 10),
                (msg_g, CONV_ID, 70),
            ])),
            MagicMock(scalar=MagicMock(return_value=2)),
            MagicMock(scalar=MagicMock(return_value=4)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=_summary(
                "10000000-0000-0000-0000-000000000001", "A", 1, 1,
            ))),
            MagicMock(scalar_one_or_none=MagicMock(return_value=_summary(
                "10000000-0000-0000-0000-000000000002", "C", 3, 3,
            ))),
            MagicMock(scalar=MagicMock(return_value=12)),
            MagicMock(scalar=MagicMock(return_value=14)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=_summary(
                "10000000-0000-0000-0000-000000000003", "F", 6, 6,
            ))),
            MagicMock(scalar_one_or_none=MagicMock(return_value=_summary(
                "10000000-0000-0000-0000-000000000004", "H", 8, 8,
            ))),
        ])

        summaries = await load_summaries_for_vector_hits(
            db, USER_ID, CHAR_ID, [chunk_b, chunk_g],
        )

        assert [(item["summary"], item["position"], item["chunk_index"]) for item in summaries] == [
            ("A", "before", 0),
            ("C", "after", 0),
            ("F", "before", 1),
            ("H", "after", 1),
        ]

    @pytest.mark.asyncio
    async def test_deduplicates_neighbor_summaries_across_adjacent_chunks(self):
        chunk_b = MagicMock()
        chunk_b.source_message_ids = ["00000000-0000-0000-0000-00000000000b"]
        chunk_c = MagicMock()
        chunk_c.source_message_ids = ["00000000-0000-0000-0000-00000000000c"]

        msg_b = uuid.UUID("00000000-0000-0000-0000-00000000000b")
        msg_c = uuid.UUID("00000000-0000-0000-0000-00000000000c")

        shared = MagicMock()
        shared.id = uuid.UUID("10000000-0000-0000-0000-000000000010")
        shared.summary = "C"
        shared.turn_start = 3
        shared.turn_end = 3
        shared.conversation_id = CONV_ID

        def _summary(summary_id: str, text: str, start: int, end: int):
            item = MagicMock()
            item.id = uuid.UUID(summary_id)
            item.summary = text
            item.turn_start = start
            item.turn_end = end
            item.conversation_id = CONV_ID
            return item

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[
            MagicMock(all=MagicMock(return_value=[
                (msg_b, CONV_ID, 10),
                (msg_c, CONV_ID, 20),
            ])),
            MagicMock(scalar=MagicMock(return_value=2)),
            MagicMock(scalar=MagicMock(return_value=4)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=_summary(
                "10000000-0000-0000-0000-000000000011", "A", 1, 1,
            ))),
            MagicMock(scalar_one_or_none=MagicMock(return_value=shared)),
            MagicMock(scalar=MagicMock(return_value=4)),
            MagicMock(scalar=MagicMock(return_value=6)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=shared)),
            MagicMock(scalar_one_or_none=MagicMock(return_value=_summary(
                "10000000-0000-0000-0000-000000000012", "D", 4, 4,
            ))),
        ])

        summaries = await load_summaries_for_vector_hits(
            db, USER_ID, CHAR_ID, [chunk_b, chunk_c],
        )

        assert [(item["summary"], item["position"], item["chunk_index"]) for item in summaries] == [
            ("A", "before", 0),
            ("C", "after", 0),
            ("D", "after", 1),
        ]
