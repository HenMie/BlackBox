"""Tests for app.services.rag.compressor – rolling memory compression."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.rag.compressor import (
    compress_world_anchor,
    compress_character_dynamics,
)
from tests.conftest import USER_ID, CHAR_ID


# ── compress_world_anchor ────────────────────────────────────────────────


class TestCompressWorldAnchor:
    @pytest.mark.asyncio
    async def test_skips_when_below_limit(self):
        """No compression when recent_life_track is within the character limit."""
        record = MagicMock()
        record.recent_life_track = "Short track"
        record.version = 1

        db = AsyncMock()
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = record
        db.execute = AsyncMock(return_value=result_mock)

        compressed = await compress_world_anchor(db, USER_ID, CHAR_ID, max_life_track_chars=500)

        assert compressed is False
        db.commit.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_skips_when_no_record(self):
        """Returns False when no MemoryWorldAnchor record exists."""
        db = AsyncMock()
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = None
        db.execute = AsyncMock(return_value=result_mock)

        compressed = await compress_world_anchor(db, USER_ID, CHAR_ID)
        assert compressed is False

    @pytest.mark.asyncio
    async def test_skips_when_life_track_is_none(self):
        """Returns False when recent_life_track is None."""
        record = MagicMock()
        record.recent_life_track = None

        db = AsyncMock()
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = record
        db.execute = AsyncMock(return_value=result_mock)

        compressed = await compress_world_anchor(db, USER_ID, CHAR_ID)
        assert compressed is False

    @pytest.mark.asyncio
    @patch("app.services.rag.compressor._summarize", new_callable=AsyncMock)
    async def test_triggers_above_500_chars(self, mock_summarize):
        """Compression fires when recent_life_track exceeds 500 chars."""
        long_text = "A" * 600
        record = MagicMock()
        record.recent_life_track = long_text
        record.version = 1

        mock_summarize.return_value = "compressed"

        db = AsyncMock()
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = record
        db.execute = AsyncMock(return_value=result_mock)

        compressed = await compress_world_anchor(db, USER_ID, CHAR_ID, max_life_track_chars=500)

        assert compressed is True
        mock_summarize.assert_awaited_once()
        assert record.recent_life_track == "compressed"
        assert record.version == 2
        db.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_candidate_write_uses_rust_text_generation(self, monkeypatch):
        long_text = "A" * 600
        record = MagicMock()
        record.recent_life_track = long_text
        record.version = 1

        db = AsyncMock()
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = record
        db.execute = AsyncMock(return_value=result_mock)

        rust_generate = AsyncMock(return_value={"content": "compressed-by-rust"})
        resolve_model = AsyncMock(side_effect=AssertionError("ModelPolicy.resolve should not run"))
        record_usage = AsyncMock(side_effect=AssertionError("safe_record_usage should not run"))

        monkeypatch.setattr("app.services.rag.compressor.rust_candidate_write_enabled", lambda: True)
        monkeypatch.setattr("app.services.rag.compressor.generate_candidate_text", rust_generate)
        monkeypatch.setattr("app.services.rag.compressor.ModelPolicy.resolve", resolve_model)
        monkeypatch.setattr("app.services.rag.compressor.safe_record_usage", record_usage)

        compressed = await compress_world_anchor(db, USER_ID, CHAR_ID, max_life_track_chars=500)

        assert compressed is True
        rust_generate.assert_awaited_once()
        resolve_model.assert_not_awaited()
        record_usage.assert_not_awaited()
        assert record.recent_life_track == "compressed-by-rust"
        assert record.version == 2
        db.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_candidate_write_disabled_uses_python_model_resolution_and_usage_recording(self, monkeypatch):
        long_text = "A" * 600
        record = MagicMock()
        record.recent_life_track = long_text
        record.version = 1

        db = AsyncMock()
        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = record
        db.execute = AsyncMock(return_value=result_mock)

        rust_generate = AsyncMock(side_effect=AssertionError("generate_candidate_text should not run"))
        adapter = MagicMock()
        adapter.generate = AsyncMock(return_value=MagicMock(content="compressed-by-python", usage={"total_tokens": 12}))
        resolve_model = AsyncMock(return_value=adapter)
        record_usage = AsyncMock()

        monkeypatch.setattr("app.services.rag.compressor.rust_candidate_write_enabled", lambda: False)
        monkeypatch.setattr("app.services.rag.compressor.generate_candidate_text", rust_generate)
        monkeypatch.setattr("app.services.rag.compressor.ModelPolicy.resolve", resolve_model)
        monkeypatch.setattr("app.services.rag.compressor.safe_record_usage", record_usage)

        compressed = await compress_world_anchor(db, USER_ID, CHAR_ID, max_life_track_chars=500)

        assert compressed is True
        rust_generate.assert_not_awaited()
        resolve_model.assert_awaited_once_with(db, USER_ID, "main_chat")
        adapter.generate.assert_awaited_once()
        record_usage.assert_awaited_once_with(db, USER_ID, {"total_tokens": 12}, task_type="main_chat")
        assert record.recent_life_track == "compressed-by-python"
        assert record.version == 2
        db.commit.assert_awaited_once()


# ── compress_character_dynamics ──────────────────────────────────────────


class TestCompressCharacterDynamics:
    @pytest.mark.asyncio
    async def test_skips_short_dynamics(self):
        """Records with dynamics under the limit are not compressed."""
        char_record = MagicMock()
        char_record.recent_dynamics = "Short"
        char_record.version = 1

        db = AsyncMock()
        result_mock = MagicMock()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [char_record]
        result_mock.scalars.return_value = scalars_mock
        db.execute = AsyncMock(return_value=result_mock)

        count = await compress_character_dynamics(db, USER_ID, CHAR_ID, max_dynamics_chars=300)
        assert count == 0
        db.commit.assert_not_awaited()

    @pytest.mark.asyncio
    @patch("app.services.rag.compressor._summarize", new_callable=AsyncMock)
    async def test_compresses_above_300_chars(self, mock_summarize):
        """Records exceeding max_dynamics_chars are compressed."""
        long_dynamics = "B" * 400
        char_record = MagicMock()
        char_record.recent_dynamics = long_dynamics
        char_record.version = 1

        mock_summarize.return_value = "summary"

        db = AsyncMock()
        result_mock = MagicMock()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [char_record]
        result_mock.scalars.return_value = scalars_mock
        db.execute = AsyncMock(return_value=result_mock)

        count = await compress_character_dynamics(db, USER_ID, CHAR_ID, max_dynamics_chars=300)

        assert count == 1
        assert char_record.recent_dynamics == "summary"
        assert char_record.version == 2
        db.commit.assert_awaited_once()

    @pytest.mark.asyncio
    @patch("app.services.rag.compressor._summarize", new_callable=AsyncMock)
    async def test_multiple_records_partial_compression(self, mock_summarize):
        """Only records exceeding the limit are compressed; others are left alone."""
        short_record = MagicMock()
        short_record.recent_dynamics = "short"
        short_record.version = 1

        long_record = MagicMock()
        long_record.recent_dynamics = "C" * 400
        long_record.version = 3

        mock_summarize.return_value = "compressed"

        db = AsyncMock()
        result_mock = MagicMock()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [short_record, long_record]
        result_mock.scalars.return_value = scalars_mock
        db.execute = AsyncMock(return_value=result_mock)

        count = await compress_character_dynamics(db, USER_ID, CHAR_ID, max_dynamics_chars=300)

        assert count == 1
        # short_record untouched
        assert short_record.recent_dynamics == "short"
        assert short_record.version == 1
        # long_record compressed
        assert long_record.recent_dynamics == "compressed"
        assert long_record.version == 4

    @pytest.mark.asyncio
    async def test_candidate_write_disabled_keeps_character_dynamics_on_python_path(self, monkeypatch):
        long_record = MagicMock()
        long_record.recent_dynamics = "C" * 400
        long_record.version = 3

        db = AsyncMock()
        result_mock = MagicMock()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [long_record]
        result_mock.scalars.return_value = scalars_mock
        db.execute = AsyncMock(return_value=result_mock)

        rust_generate = AsyncMock(side_effect=AssertionError("generate_candidate_text should not run"))
        adapter = MagicMock()
        adapter.generate = AsyncMock(
            return_value=MagicMock(content="compressed-dynamics-by-python", usage={"total_tokens": 7})
        )
        resolve_model = AsyncMock(return_value=adapter)
        record_usage = AsyncMock()

        monkeypatch.setattr("app.services.rag.compressor.rust_candidate_write_enabled", lambda: False)
        monkeypatch.setattr("app.services.rag.compressor.generate_candidate_text", rust_generate)
        monkeypatch.setattr("app.services.rag.compressor.ModelPolicy.resolve", resolve_model)
        monkeypatch.setattr("app.services.rag.compressor.safe_record_usage", record_usage)

        count = await compress_character_dynamics(db, USER_ID, CHAR_ID, max_dynamics_chars=300)

        assert count == 1
        rust_generate.assert_not_awaited()
        resolve_model.assert_awaited_once_with(db, USER_ID, "main_chat")
        adapter.generate.assert_awaited_once()
        record_usage.assert_awaited_once_with(db, USER_ID, {"total_tokens": 7}, task_type="main_chat")
        assert long_record.recent_dynamics == "compressed-dynamics-by-python"
        assert long_record.version == 4
        db.commit.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_candidate_write_enabled_uses_rust_for_character_dynamics(self, monkeypatch):
        long_record = MagicMock()
        long_record.recent_dynamics = "C" * 400
        long_record.version = 3

        db = AsyncMock()
        result_mock = MagicMock()
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [long_record]
        result_mock.scalars.return_value = scalars_mock
        db.execute = AsyncMock(return_value=result_mock)

        rust_generate = AsyncMock(return_value={"content": "compressed-dynamics-by-rust"})
        resolve_model = AsyncMock(side_effect=AssertionError("ModelPolicy.resolve should not run"))
        record_usage = AsyncMock(side_effect=AssertionError("safe_record_usage should not run"))

        monkeypatch.setattr("app.services.rag.compressor.rust_candidate_write_enabled", lambda: True)
        monkeypatch.setattr("app.services.rag.compressor.generate_candidate_text", rust_generate)
        monkeypatch.setattr("app.services.rag.compressor.ModelPolicy.resolve", resolve_model)
        monkeypatch.setattr("app.services.rag.compressor.safe_record_usage", record_usage)

        count = await compress_character_dynamics(db, USER_ID, CHAR_ID, max_dynamics_chars=300)

        assert count == 1
        rust_generate.assert_awaited_once()
        resolve_model.assert_not_awaited()
        record_usage.assert_not_awaited()
        assert long_record.recent_dynamics == "compressed-dynamics-by-rust"
        assert long_record.version == 4
        db.commit.assert_awaited_once()
