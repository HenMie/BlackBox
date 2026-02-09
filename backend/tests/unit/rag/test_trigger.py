"""Tests for app.services.rag.trigger – keyword detection, memory loading, prompt rendering."""

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services.rag.trigger import (
    MemoryContext,
    detect_triggered_tables,
    load_memory_context,
)

# Re-use conftest constants
from tests.conftest import USER_ID, CHAR_ID, make_world_anchor, make_mental_state


# ── detect_triggered_tables ──────────────────────────────────────────────


class TestDetectTriggeredTables:
    def test_chinese_character_keyword(self):
        """Chinese keyword '谁' triggers 'characters' table."""
        result = detect_triggered_tables("你知道这是谁吗？")
        assert "characters" in result

    def test_english_character_keyword(self):
        """English keyword 'friend' triggers 'characters' table."""
        result = detect_triggered_tables("Tell me about my friend")
        assert "characters" in result

    def test_chinese_chat_summary_keyword(self):
        """Chinese keyword '记得' triggers 'chat_summaries' table."""
        result = detect_triggered_tables("你记得我们昨天聊了什么吗")
        assert "chat_summaries" in result

    def test_english_event_keyword(self):
        """English keyword 'birthday' triggers 'events' table."""
        result = detect_triggered_tables("When is the birthday party?")
        assert "events" in result

    def test_no_match(self):
        """Completely neutral message triggers nothing."""
        result = detect_triggered_tables("今天天气真好")
        assert result == set()

    def test_multiple_tables_triggered(self):
        """A message containing keywords from multiple tables triggers all of them."""
        # '谁' -> characters, '记得' -> chat_summaries, '生日' -> events
        result = detect_triggered_tables("你记得谁的生日？")
        assert "characters" in result
        assert "chat_summaries" in result
        assert "events" in result

    def test_case_insensitive(self):
        """English keywords are matched case-insensitively."""
        result = detect_triggered_tables("TELL ME WHO SHE IS")
        assert "characters" in result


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


# ── load_memory_context ──────────────────────────────────────────────────


class TestLoadMemoryContext:
    @pytest.mark.asyncio
    async def test_always_loads_world_anchor_and_mental_state(self):
        """World anchor and mental state are always loaded regardless of keywords."""
        wa = make_world_anchor(
            content={"setting": "forest"},
            recent_life_track="Walked in the park",
        )
        ms = make_mental_state(content={"mood": "calm"})

        # Build a mock db that returns the right objects for each query
        db = AsyncMock()
        call_count = 0

        async def _execute(stmt):
            nonlocal call_count
            call_count += 1
            result = MagicMock()
            if call_count == 1:
                # visibility config query - return empty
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
                # any other query (characters, summaries, events, tasks)
                scalars_mock = MagicMock()
                scalars_mock.all.return_value = []
                result.scalars.return_value = scalars_mock
                result.scalar_one_or_none.return_value = None
            return result

        db.execute = AsyncMock(side_effect=_execute)

        # Use a neutral message that triggers no keyword tables
        ctx = await load_memory_context(db, USER_ID, CHAR_ID, "hello")

        assert ctx.world_anchor == {"setting": "forest"}
        assert ctx.world_anchor_life_track == "Walked in the park"
        assert ctx.mental_state == {"mood": "calm"}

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
