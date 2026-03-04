"""Tests for app.services.rag.chunker – conversation message chunking."""

from datetime import datetime, timezone

import pytest

from app.services.rag.chunker import TextChunk, chunk_by_turns
from tests.conftest import make_message, MSG_ID

import uuid


# ── helpers ──────────────────────────────────────────────────────────────

def _msg(role: str, content: str, ts: datetime | None = None):
    """Shortcut to build a Message with a unique id."""
    return make_message(
        id=uuid.uuid4(),
        role=role,
        content=content,
        created_at=ts or datetime(2026, 1, 15, 10, 0, tzinfo=timezone.utc),
    )


# ── chunk_by_turns ───────────────────────────────────────────────────────


class TestChunkByTurns:
    def test_empty_messages_returns_empty(self):
        assert chunk_by_turns([]) == []

    def test_basic_splitting(self):
        """A single user+assistant pair produces one chunk."""
        msgs = [
            _msg("user", "Hi there"),
            _msg("assistant", "Hello! How can I help?"),
        ]
        chunks = chunk_by_turns(msgs, max_chunk_chars=5000)
        assert len(chunks) >= 1
        assert "user: Hi there" in chunks[0].text
        assert "assistant: Hello! How can I help?" in chunks[0].text

    def test_speaker_labels_rendered(self):
        """Custom speaker labels should replace raw user/assistant role tags."""
        msgs = [
            _msg("user", "Hi there"),
            _msg("assistant", "Hello! How can I help?"),
        ]
        chunks = chunk_by_turns(
            msgs,
            max_chunk_chars=5000,
            speaker_labels={"user": "小林", "assistant": "Ava"},
        )
        assert "小林: Hi there" in chunks[0].text
        assert "Ava: Hello! How can I help?" in chunks[0].text
        assert "小林" in chunks[0].metadata["speakers"]
        assert "Ava" in chunks[0].metadata["speakers"]

    def test_exceeds_max_chars_splits(self):
        """When accumulated text exceeds max_chunk_chars, a new chunk is created."""
        long_content = "A" * 600
        msgs = [
            _msg("user", long_content),
            _msg("assistant", long_content),
            _msg("user", "short"),
            _msg("assistant", "also short"),
        ]
        # Set a low limit so the first pair forces a split
        chunks = chunk_by_turns(msgs, max_chunk_chars=800)
        assert len(chunks) >= 2

    def test_metadata_speakers(self):
        """Metadata records the set of speakers present in the chunk."""
        msgs = [
            _msg("user", "Hello"),
            _msg("assistant", "Hi"),
        ]
        chunks = chunk_by_turns(msgs, max_chunk_chars=5000)
        assert "user" in chunks[0].metadata["speakers"]
        assert "assistant" in chunks[0].metadata["speakers"]

    def test_metadata_turn_count(self):
        """turn_count reflects the number of individual message lines in the chunk."""
        msgs = [
            _msg("user", "One"),
            _msg("assistant", "Two"),
            _msg("user", "Three"),
        ]
        chunks = chunk_by_turns(msgs, max_chunk_chars=5000)
        total_turns = sum(c.metadata["turn_count"] for c in chunks)
        assert total_turns == 3

    def test_metadata_date_and_time(self):
        """Chunk metadata includes date and time_start from first message."""
        ts = datetime(2026, 3, 20, 14, 30, tzinfo=timezone.utc)
        msgs = [
            _msg("user", "Hello", ts=ts),
            _msg("assistant", "Hi", ts=datetime(2026, 3, 20, 14, 35, tzinfo=timezone.utc)),
        ]
        chunks = chunk_by_turns(msgs, max_chunk_chars=5000)
        assert chunks[0].metadata["date"] == "2026-03-20"
        assert chunks[0].metadata["time_start"] == "14:30"
        assert chunks[0].metadata["time_end"] == "14:35"

    def test_empty_content_messages_skipped(self):
        """Messages with empty or whitespace-only content are skipped."""
        msgs = [
            _msg("user", ""),
            _msg("user", "   "),
            _msg("assistant", "Real reply"),
        ]
        chunks = chunk_by_turns(msgs, max_chunk_chars=5000)
        assert len(chunks) == 1
        assert "Real reply" in chunks[0].text
        assert chunks[0].metadata["turn_count"] == 1

    def test_metadata_json_serialization(self):
        """TextChunk.metadata_json() produces valid JSON string."""
        chunk = TextChunk(text="test", metadata={"speakers": ["user"], "turn_count": 1})
        json_str = chunk.metadata_json()
        assert '"speakers"' in json_str
        assert '"turn_count"' in json_str

    def test_metadata_message_ids_tracked(self):
        """Each chunk records the source message IDs in metadata."""
        m1 = _msg("user", "Hello")
        m2 = _msg("assistant", "Hi there")
        chunks = chunk_by_turns([m1, m2], max_chunk_chars=5000)
        assert len(chunks) == 1
        ids = chunks[0].metadata["message_ids"]
        assert str(m1.id) in ids
        assert str(m2.id) in ids

    def test_metadata_message_ids_split_across_chunks(self):
        """When messages split into multiple chunks, each chunk gets its own message IDs."""
        long = "X" * 600
        m1 = _msg("user", long)
        m2 = _msg("assistant", long)
        m3 = _msg("user", "short")
        m4 = _msg("assistant", "also short")
        chunks = chunk_by_turns([m1, m2, m3, m4], max_chunk_chars=800)
        assert len(chunks) >= 2
        # All message IDs should appear across chunks, none duplicated
        all_ids = []
        for c in chunks:
            assert "message_ids" in c.metadata
            all_ids.extend(c.metadata["message_ids"])
        assert str(m1.id) in all_ids
        assert str(m4.id) in all_ids
        assert len(all_ids) == len(set(all_ids)), "No duplicate message IDs across chunks"

    def test_empty_content_not_in_message_ids(self):
        """Skipped (empty-content) messages don't appear in message_ids."""
        m_empty = _msg("user", "")
        m_real = _msg("assistant", "Real reply")
        chunks = chunk_by_turns([m_empty, m_real], max_chunk_chars=5000)
        assert len(chunks) == 1
        ids = chunks[0].metadata["message_ids"]
        assert str(m_empty.id) not in ids
        assert str(m_real.id) in ids
