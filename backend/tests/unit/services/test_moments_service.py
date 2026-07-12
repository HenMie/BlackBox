"""Unit tests for app.services.moments -- publish_moment, generate_ai_reply."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.schemas.character import MomentAutoRule
from app.services.moments import (
    publish_moment,
    generate_ai_reply,
    generate_moment_content,
    moment_ai_reply_task,
    moment_cron_task,
    moment_publish_task,
    vectorize_moment,
    _build_random_window_slots,
    _split_text,
    _should_publish_now,
    _DEFAULT_MOMENT_PROMPT,
    _DEFAULT_REPLY_PROMPT,
)

from tests.conftest import USER_ID, CHAR_ID


# ---------------------------------------------------------------------------
# _split_text (pure helper)
# ---------------------------------------------------------------------------

class TestSplitText:
    def test_short_text_not_split(self):
        text = "Short text"
        chunks = _split_text(text, max_chunk=500)
        assert chunks == ["Short text"]

    def test_long_text_split_at_sentences(self):
        # Each "sentence" is ~20 chars, so 40 sentences = ~800 chars > 500
        text = ("This is a sentence about my day today。") * 40  # > 500 chars
        chunks = _split_text(text, max_chunk=500)
        assert len(chunks) > 1
        for chunk in chunks:
            # Each chunk should not wildly exceed max_chunk
            assert len(chunk) <= 600  # Some tolerance for sentence boundaries

    def test_empty_text(self):
        assert _split_text("") == []

    def test_single_long_sentence(self):
        """A single sentence > max_chunk should still be returned."""
        text = "a" * 600
        chunks = _split_text(text, max_chunk=500)
        assert len(chunks) == 1
        assert chunks[0] == text


# ---------------------------------------------------------------------------
# publish_moment
# ---------------------------------------------------------------------------

class TestPublishMoment:
    @pytest.mark.asyncio
    async def test_full_pipeline(self, mock_db):
        """publish_moment should: generate content, store moment, vectorize."""
        mock_db.refresh = AsyncMock(return_value=None)

        # Make the added moment have an id after refresh
        def _set_moment_id(m):
            m.id = uuid.uuid4()
        mock_db.refresh = AsyncMock(side_effect=_set_moment_id)

        with (
            patch("app.services.moments.generate_moment_content", new_callable=AsyncMock, return_value="A nice day!"),
            patch("app.services.moments.vectorize_moment", new_callable=AsyncMock, return_value=2),
        ):
            result = await publish_moment(mock_db, USER_ID, CHAR_ID, trigger_type="random")

        assert result["status"] == "ok"
        assert "moment_id" in result
        assert result["chunks_stored"] == 2
        mock_db.add.assert_called_once()
        mock_db.commit.assert_awaited()

    @pytest.mark.asyncio
    async def test_trigger_type_passed(self, mock_db):
        """The trigger_type should be stored on the moment object."""
        def _set_moment_id(m):
            m.id = uuid.uuid4()
        mock_db.refresh = AsyncMock(side_effect=_set_moment_id)

        with (
            patch("app.services.moments.generate_moment_content", new_callable=AsyncMock, return_value="Content"),
            patch("app.services.moments.vectorize_moment", new_callable=AsyncMock, return_value=0),
        ):
            await publish_moment(mock_db, USER_ID, CHAR_ID, trigger_type="event")

        added_obj = mock_db.add.call_args[0][0]
        assert added_obj.trigger_type == "event"


# ---------------------------------------------------------------------------
# generate_moment_content
# ---------------------------------------------------------------------------

class TestGenerateMomentContent:
    @pytest.mark.asyncio
    async def test_calls_llm(self, mock_db):
        mock_mem_ctx = MagicMock()
        mock_mem_ctx.to_prompt_text.return_value = "Some memory"

        mock_adapter = AsyncMock()
        mock_resp = MagicMock()
        mock_resp.content = "Feeling happy today!"
        mock_resp.usage = None
        mock_adapter.generate = AsyncMock(return_value=mock_resp)

        with (
            patch("app.services.moments.load_memory_context", new_callable=AsyncMock, return_value=mock_mem_ctx),
            patch("app.services.moments.load_bound_template_blocks", new_callable=AsyncMock, return_value=[]),
            patch("app.services.moments.load_template_config", new_callable=AsyncMock, return_value={}),
            patch("app.services.moments.ModelPolicy") as mock_policy,
        ):
            mock_policy.resolve = AsyncMock(return_value=mock_adapter)
            content = await generate_moment_content(mock_db, USER_ID, CHAR_ID)

        assert content == "Feeling happy today!"
        mock_adapter.generate.assert_awaited_once()

        # Verify system prompt is the default moment prompt
        messages = mock_adapter.generate.call_args[0][0]
        assert messages[0].role == "system"
        assert messages[0].content == _DEFAULT_MOMENT_PROMPT

    @pytest.mark.asyncio
    async def test_no_memory_uses_fallback(self, mock_db):
        mock_mem_ctx = MagicMock()
        mock_mem_ctx.to_prompt_text.return_value = ""

        mock_adapter = AsyncMock()
        mock_resp = MagicMock()
        mock_resp.content = "Just a normal day."
        mock_resp.usage = None
        mock_adapter.generate = AsyncMock(return_value=mock_resp)

        with (
            patch("app.services.moments.load_memory_context", new_callable=AsyncMock, return_value=mock_mem_ctx),
            patch("app.services.moments.load_bound_template_blocks", new_callable=AsyncMock, return_value=[]),
            patch("app.services.moments.load_template_config", new_callable=AsyncMock, return_value={}),
            patch("app.services.moments.ModelPolicy") as mock_policy,
        ):
            mock_policy.resolve = AsyncMock(return_value=mock_adapter)
            await generate_moment_content(mock_db, USER_ID, CHAR_ID)

        messages = mock_adapter.generate.call_args[0][0]
        user_msg = messages[1].content
        assert "没有特别的记忆记录" in user_msg

    @pytest.mark.asyncio
    async def test_template_blocks_override_default_system_prompt(self, mock_db):
        mock_mem_ctx = MagicMock()
        mock_mem_ctx.to_prompt_text.return_value = "Some memory"

        mock_block = MagicMock()
        mock_block.enabled = True
        mock_block.order_no = 0
        mock_block.id = uuid.uuid4()
        mock_block.role = "system"
        mock_block.title = "Moment Prompt"
        mock_block.content = "Moment for {{user.username}}: {{chat.recent_messages(count=3)}}"

        mock_adapter = AsyncMock()
        mock_resp = MagicMock()
        mock_resp.content = "Today is nice."
        mock_resp.usage = None
        mock_adapter.generate = AsyncMock(return_value=mock_resp)
        mock_recent_messages = AsyncMock(return_value="Recent chat")

        with (
            patch("app.services.moments.load_memory_context", new_callable=AsyncMock, return_value=mock_mem_ctx),
            patch("app.services.moments.load_bound_template_blocks", new_callable=AsyncMock, return_value=[mock_block]),
            patch("app.services.moments.load_template_config", new_callable=AsyncMock, return_value={}),
            patch(
                "app.services.moments.load_recent_effective_active_messages_text",
                mock_recent_messages,
            ),
            patch(
                "app.services.moments.build_variable_context",
                new_callable=AsyncMock,
                return_value={
                    "system": {"date": "2026-01-01"},
                    "user": {"username": "Alice"},
                    "api": {"model": "mock", "provider": "mock"},
                    "memory": {"structured_hits": "Some memory"},
                    "chat": {"recent_messages": "Recent chat", "recent_summary": "Recent chat", "current_input": ""},
                },
            ),
            patch("app.services.moments.ModelPolicy") as mock_policy,
        ):
            mock_policy.resolve = AsyncMock(return_value=mock_adapter)
            await generate_moment_content(mock_db, USER_ID, CHAR_ID)

        messages = mock_adapter.generate.call_args[0][0]
        assert messages[0].content == "Moment for Alice: Recent chat"
        mock_recent_messages.assert_awaited_once_with(mock_db, USER_ID, CHAR_ID, 3)


# ---------------------------------------------------------------------------
# generate_ai_reply
# ---------------------------------------------------------------------------

class TestGenerateAiReply:
    @pytest.mark.asyncio
    async def test_generates_reply(self, mock_db):
        mock_adapter = AsyncMock()
        mock_resp = MagicMock()
        mock_resp.content = "Thank you for your comment!"
        mock_resp.usage = None
        mock_adapter.generate = AsyncMock(return_value=mock_resp)

        with patch("app.services.moments.ModelPolicy") as mock_policy:
            mock_policy.resolve = AsyncMock(return_value=mock_adapter)
            reply = await generate_ai_reply(
                mock_db, USER_ID, CHAR_ID,
                moment_content="Nice day today!",
                user_comment="Looks great!",
            )

        assert reply == "Thank you for your comment!"
        mock_adapter.generate.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_reply_uses_correct_prompt(self, mock_db):
        mock_adapter = AsyncMock()
        mock_resp = MagicMock()
        mock_resp.content = "Reply"
        mock_resp.usage = None
        mock_adapter.generate = AsyncMock(return_value=mock_resp)

        with patch("app.services.moments.ModelPolicy") as mock_policy:
            mock_policy.resolve = AsyncMock(return_value=mock_adapter)
            await generate_ai_reply(
                mock_db, USER_ID, CHAR_ID,
                moment_content="My post",
                user_comment="Nice!",
            )

        messages = mock_adapter.generate.call_args[0][0]
        assert messages[0].role == "system"
        assert messages[0].content == _DEFAULT_REPLY_PROMPT
        assert messages[1].role == "user"
        assert "My post" in messages[1].content
        assert "Nice!" in messages[1].content


# ---------------------------------------------------------------------------
# vectorize_moment
# ---------------------------------------------------------------------------

class TestVectorizeMoment:
    @pytest.mark.asyncio
    async def test_stores_vector(self, mock_db):
        moment_id = uuid.uuid4()
        content = "A short moment."

        with (
            patch("app.services.moments.embed_texts", new_callable=AsyncMock, return_value=[[0.1, 0.2]]),
        ):
            stored = await vectorize_moment(mock_db, USER_ID, CHAR_ID, content, moment_id)

        assert stored == 1
        added_obj = mock_db.add.call_args[0][0]
        assert added_obj.source_type == "moment"
        assert f"[moment:{moment_id}]" in added_obj.content

    @pytest.mark.asyncio
    async def test_empty_content(self, mock_db):
        """Empty content still results in a single chunk (empty string).

        The function does not skip empty strings; it embeds them.
        """
        with (
            patch("app.services.moments.embed_texts", new_callable=AsyncMock, return_value=[[0.0]]),
        ):
            result = await vectorize_moment(mock_db, USER_ID, CHAR_ID, "", uuid.uuid4())
        assert result == 1  # [""] is one chunk

    @pytest.mark.asyncio
    async def test_vector_count_mismatch_does_not_store_or_commit(self, mock_db):
        content = "第一段。" * 200

        with (
            patch(
                "app.services.moments.embed_texts",
                new_callable=AsyncMock,
                return_value=[[0.1]],
            ),
            pytest.raises(
                ValueError,
                match=r"embedding_vector_count_mismatch: expected=2 actual=1",
            ),
        ):
            await vectorize_moment(
                mock_db,
                USER_ID,
                CHAR_ID,
                content,
                uuid.uuid4(),
            )

        mock_db.add.assert_not_called()
        mock_db.commit.assert_not_awaited()


class TestMomentAutoRuleEvaluation:
    def test_random_window_slots_are_deterministic(self):
        now = datetime(2026, 3, 5, 10, 0, tzinfo=timezone.utc)
        slots_a = _build_random_window_slots(
            USER_ID,
            CHAR_ID,
            now,
            start_time="09:00",
            end_time="22:00",
            posts_per_day=3,
        )
        slots_b = _build_random_window_slots(
            USER_ID,
            CHAR_ID,
            now,
            start_time="09:00",
            end_time="22:00",
            posts_per_day=3,
        )
        assert slots_a == slots_b
        assert len(slots_a) == 3

    def test_fixed_time_mode_hits_exact_minute(self):
        rule = MomentAutoRule.model_validate({
            "mode": "fixed_time",
            "daily_max_posts": 1,
            "fixed_time": {"time": "20:00"},
            "probability": {"interval_minutes": 60, "probability": 0.3},
            "random_window": {"start_time": "09:00", "end_time": "22:00", "posts_per_day": 1},
        })
        hit_now = datetime(2026, 3, 5, 20, 0, tzinfo=timezone.utc)
        miss_now = datetime(2026, 3, 5, 20, 1, tzinfo=timezone.utc)
        assert _should_publish_now(rule, hit_now, USER_ID, CHAR_ID)[0] is True
        assert _should_publish_now(rule, miss_now, USER_ID, CHAR_ID)[0] is False

    def test_probability_mode_checks_interval_then_roll(self):
        rule = MomentAutoRule.model_validate({
            "mode": "probability",
            "daily_max_posts": 5,
            "fixed_time": {"time": "20:00"},
            "probability": {"interval_minutes": 15, "probability": 0.5},
            "random_window": {"start_time": "09:00", "end_time": "22:00", "posts_per_day": 1},
        })
        off_interval = datetime(2026, 3, 5, 10, 7, tzinfo=timezone.utc)
        on_interval = datetime(2026, 3, 5, 10, 15, tzinfo=timezone.utc)
        assert _should_publish_now(rule, off_interval, USER_ID, CHAR_ID)[0] is False
        with patch("app.services.moments.random.random", return_value=0.2):
            assert _should_publish_now(rule, on_interval, USER_ID, CHAR_ID)[0] is True
        with patch("app.services.moments.random.random", return_value=0.9):
            assert _should_publish_now(rule, on_interval, USER_ID, CHAR_ID)[0] is False


class TestMomentCronTask:
    @pytest.mark.asyncio
    async def test_python_moments_worker_disabled_skips_publish_without_database(self):
        with (
            patch(
                "app.services.moments.get_settings",
                return_value=MagicMock(PYTHON_MOMENTS_WORKER_ENABLED=False),
            ),
            patch("app.services.moments.async_session") as mock_session,
            patch("app.services.moments.publish_moment", new_callable=AsyncMock) as mock_publish,
        ):
            result = await moment_publish_task(str(USER_ID), str(CHAR_ID))

        assert result == {
            "status": "skipped",
            "reason": "python_moments_worker_disabled",
        }
        mock_session.assert_not_called()
        mock_publish.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_python_moments_worker_disabled_skips_ai_reply_without_database(self):
        with (
            patch(
                "app.services.moments.get_settings",
                return_value=MagicMock(PYTHON_MOMENTS_WORKER_ENABLED=False),
            ),
            patch("app.services.moments.async_session") as mock_session,
            patch("app.services.moments.generate_ai_reply", new_callable=AsyncMock) as mock_reply,
        ):
            result = await moment_ai_reply_task(
                str(USER_ID),
                str(CHAR_ID),
                str(uuid.uuid4()),
                str(uuid.uuid4()),
                "moment body",
                "comment body",
            )

        assert result == {
            "status": "skipped",
            "reason": "python_moments_worker_disabled",
        }
        mock_session.assert_not_called()
        mock_reply.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_python_moments_cron_disabled_skips_without_database(self):
        with (
            patch(
                "app.services.moments.get_settings",
                return_value=MagicMock(PYTHON_MOMENTS_CRON_ENABLED=False),
            ),
            patch("app.services.moments.async_session") as mock_session,
            patch(
                "app.services.moments._evaluate_character_tick",
                new_callable=AsyncMock,
            ) as mock_evaluate,
        ):
            result = await moment_cron_task()

        assert result == {
            "status": "skipped",
            "reason": "python_moments_cron_disabled",
            "total": 0,
            "published": 0,
            "skipped": 0,
            "errors": 0,
            "results": [],
        }
        mock_session.assert_not_called()
        mock_evaluate.assert_not_awaited()
