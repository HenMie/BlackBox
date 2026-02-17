"""Unit tests for app.services.sticker -- keyword matching, marker resolution, context building."""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.sticker import (
    _compute_match_score,
    match_sticker_by_keyword,
    resolve_sticker_markers,
    build_sticker_context,
    build_sticker_context_from_meta,
    STICKER_MARKER_RE,
)

from tests.conftest import USER_ID


# ---------------------------------------------------------------------------
# Helper: create a mock Sticker
# ---------------------------------------------------------------------------

def _make_sticker(
    tags: str = "happy, smile, joy",
    sticker_id: uuid.UUID | None = None,
    media_asset_id: uuid.UUID | None = None,
) -> MagicMock:
    s = MagicMock()
    s.id = sticker_id or uuid.uuid4()
    s.tags = tags
    s.media_asset_id = media_asset_id or uuid.uuid4()
    return s


# ---------------------------------------------------------------------------
# _compute_match_score
# ---------------------------------------------------------------------------

class TestComputeMatchScore:
    def test_exact_tag_match_returns_1(self):
        sticker = _make_sticker(tags="happy, smile")
        assert _compute_match_score(sticker, "happy") == 1.0

    def test_exact_tag_match_case_insensitive(self):
        sticker = _make_sticker(tags="Happy, Smile")
        assert _compute_match_score(sticker, "happy") == 1.0

    def test_partial_tag_match_gives_intermediate_score(self):
        sticker = _make_sticker(tags="unhappy")
        score = _compute_match_score(sticker, "happy")
        assert 0.5 < score < 1.0

    def test_no_match_returns_zero(self):
        sticker = _make_sticker(tags="happy, smile")
        score = _compute_match_score(sticker, "angry")
        assert score == 0.0

    def test_empty_tags_returns_zero(self):
        sticker = _make_sticker(tags="")
        score = _compute_match_score(sticker, "happy")
        assert score == 0.0

    def test_empty_keyword_gives_low_score(self):
        sticker = _make_sticker(tags="happy")
        score = _compute_match_score(sticker, "")
        assert score == 0.5

    def test_all_tags_are_equal(self):
        """No separate label vs keyword scoring - all tags treated equally."""
        sticker = _make_sticker(tags="wink, blink")
        score = _compute_match_score(sticker, "wink")
        assert score == 1.0


# ---------------------------------------------------------------------------
# match_sticker_by_keyword
# ---------------------------------------------------------------------------

class TestMatchStickerByKeyword:
    @pytest.mark.asyncio
    async def test_returns_best_match(self, mock_db):
        s1 = _make_sticker(tags="happy, smile")
        s2 = _make_sticker(tags="sad, cry")

        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [s1, s2]
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalars=MagicMock(return_value=scalars_mock),
        ))

        result = await match_sticker_by_keyword(mock_db, USER_ID, "happy")
        assert result is s1

    @pytest.mark.asyncio
    async def test_returns_none_for_no_match(self, mock_db):
        s1 = _make_sticker(tags="happy")

        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [s1]
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalars=MagicMock(return_value=scalars_mock),
        ))

        result = await match_sticker_by_keyword(mock_db, USER_ID, "xyz_no_match_999")
        assert result is None

    @pytest.mark.asyncio
    async def test_empty_keyword_returns_none(self, mock_db):
        result = await match_sticker_by_keyword(mock_db, USER_ID, "")
        assert result is None
        # Should not even execute a query
        mock_db.execute.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_whitespace_keyword_returns_none(self, mock_db):
        result = await match_sticker_by_keyword(mock_db, USER_ID, "   ")
        assert result is None

    @pytest.mark.asyncio
    async def test_no_stickers_returns_none(self, mock_db):
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = []
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalars=MagicMock(return_value=scalars_mock),
        ))

        result = await match_sticker_by_keyword(mock_db, USER_ID, "anything")
        assert result is None


# ---------------------------------------------------------------------------
# resolve_sticker_markers
# ---------------------------------------------------------------------------

class TestResolveStickerMarkers:
    @pytest.mark.asyncio
    async def test_no_markers_returns_original_text(self, mock_db):
        text = "Hello, how are you?"
        cleaned, stickers = await resolve_sticker_markers(mock_db, USER_ID, text)
        assert cleaned == text
        assert stickers == []

    @pytest.mark.asyncio
    async def test_resolves_single_marker(self, mock_db):
        sticker = _make_sticker(tags="happy, smile")

        with patch("app.services.sticker.match_sticker_by_keyword", new_callable=AsyncMock) as mock_match:
            mock_match.return_value = sticker
            text = "I'm so [sticker:happy] right now!"
            cleaned, stickers = await resolve_sticker_markers(mock_db, USER_ID, text)

        assert "[sticker:" not in cleaned
        assert len(stickers) == 1
        assert stickers[0] is sticker

    @pytest.mark.asyncio
    async def test_resolves_multiple_markers(self, mock_db):
        s1 = _make_sticker(tags="happy, smile")
        s2 = _make_sticker(tags="sad, cry")

        async def _mock_match(db, uid, kw):
            if "happy" in kw.lower():
                return s1
            if "sad" in kw.lower():
                return s2
            return None

        with patch("app.services.sticker.match_sticker_by_keyword", side_effect=_mock_match):
            text = "[sticker:happy] then [sticker:sad]"
            cleaned, stickers = await resolve_sticker_markers(mock_db, USER_ID, text)

        assert "[sticker:" not in cleaned
        assert len(stickers) == 2

    @pytest.mark.asyncio
    async def test_unmatched_markers_stripped(self, mock_db):
        with patch("app.services.sticker.match_sticker_by_keyword", new_callable=AsyncMock) as mock_match:
            mock_match.return_value = None
            text = "Here [sticker:nonexistent] end"
            cleaned, stickers = await resolve_sticker_markers(mock_db, USER_ID, text)

        assert "[sticker:" not in cleaned
        assert stickers == []
        assert "Here" in cleaned
        assert "end" in cleaned


# ---------------------------------------------------------------------------
# STICKER_MARKER_RE
# ---------------------------------------------------------------------------

class TestStickerMarkerRegex:
    def test_matches_basic_marker(self):
        m = STICKER_MARKER_RE.search("[sticker:happy]")
        assert m is not None
        assert m.group(1) == "happy"

    def test_matches_marker_with_spaces(self):
        m = STICKER_MARKER_RE.search("[sticker:very happy]")
        assert m is not None
        assert m.group(1) == "very happy"

    def test_no_match_for_malformed(self):
        m = STICKER_MARKER_RE.search("[sticker:]")
        assert m is None


# ---------------------------------------------------------------------------
# build_sticker_context / build_sticker_context_from_meta
# ---------------------------------------------------------------------------

class TestBuildStickerContext:
    def test_with_tags(self):
        sticker = _make_sticker(tags="laughing, joy, amusement")
        ctx = build_sticker_context(sticker)
        assert "laughing, joy, amusement" in ctx
        assert ctx.startswith("[User sent sticker:")

    def test_empty_tags(self):
        sticker = _make_sticker(tags="")
        ctx = build_sticker_context(sticker)
        assert ctx == "[User sent sticker: ]"

    def test_context_enclosed_in_brackets(self):
        sticker = _make_sticker(tags="test")
        ctx = build_sticker_context(sticker)
        assert ctx.startswith("[")
        assert ctx.endswith("]")


class TestBuildStickerContextFromMeta:
    def test_new_format_with_sticker_tags(self):
        meta = {"sticker_tags": "heart, love, affection"}
        ctx = build_sticker_context_from_meta(meta)
        assert "heart, love, affection" in ctx
        assert ctx == "[User sent sticker: heart, love, affection]"

    def test_legacy_format_with_sticker_label(self):
        meta = {"sticker_label": "Heart", "sticker_emotions": "love"}
        ctx = build_sticker_context_from_meta(meta)
        assert "Heart" in ctx
        assert "love" in ctx

    def test_legacy_format_no_emotions(self):
        meta = {"sticker_label": "Wave"}
        ctx = build_sticker_context_from_meta(meta)
        assert "Wave" in ctx
        assert "emotion" not in ctx

    def test_new_format_takes_priority_over_legacy(self):
        meta = {"sticker_tags": "new_tag", "sticker_label": "old_label"}
        ctx = build_sticker_context_from_meta(meta)
        assert "new_tag" in ctx
        assert "old_label" not in ctx

    def test_enclosed_in_brackets(self):
        meta = {"sticker_tags": "test"}
        ctx = build_sticker_context_from_meta(meta)
        assert ctx.startswith("[")
        assert ctx.endswith("]")
