"""Unit tests for app.services.diary -- generate_diary_content, vectorize_diary."""

import uuid
from datetime import date, datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.dialects import postgresql

from app.services.diary import (
    _has_interactions,
    diary_cron_task,
    diary_generation_task,
    generate_diary_content,
    generate_diary_for_user_character,
    vectorize_diary,
    _DEFAULT_DIARY_PROMPT,
)

from tests.conftest import USER_ID, CHAR_ID


@pytest.mark.asyncio
async def test_has_interactions_queries_effective_branches_with_local_day_bounds(mock_db):
    scalar_result = MagicMock()
    scalar_result.scalar.return_value = True
    mock_db.execute = AsyncMock(return_value=scalar_result)

    result = await _has_interactions(
        mock_db,
        USER_ID,
        CHAR_ID,
        date(2026, 2, 9),
        "Asia/Shanghai",
    )

    assert result is True
    query = mock_db.execute.await_args.args[0]
    compiled = query.compile(dialect=postgresql.dialect())
    sql = str(compiled)
    assert "WITH RECURSIVE effective_active_messages" in sql
    assert "conversations.user_id = %(user_id_1)s::UUID" in sql
    assert "conversations.character_id = %(character_id_1)s::UUID" in sql
    assert "conversations.status" not in sql
    assert "conversations.active_message_id = chat_messages.id" in sql
    assert "(chat_messages.deleted_at IS NOT NULL) = false" in sql
    assert "chat_messages_1.id = effective_active_messages.parent_id" in sql
    assert (
        "chat_messages_1.conversation_id = effective_active_messages.conversation_id"
        in sql
    )
    assert "chat_messages.id = effective_active_messages.id" in sql
    assert "chat_messages.conversation_id = effective_active_messages.conversation_id" in sql
    assert "SELECT EXISTS" in sql
    cte_sql, interaction_sql = sql.split("SELECT EXISTS", maxsplit=1)
    assert "chat_messages.created_at" not in cte_sql
    assert "chat_messages.created_at" in interaction_sql
    assert "chat_messages.conversation_id IN" not in sql
    assert compiled.params["created_at_1"] == datetime(
        2026, 2, 8, 16, 0, tzinfo=timezone.utc
    )
    assert compiled.params["created_at_2"] == datetime(
        2026, 2, 9, 16, 0, tzinfo=timezone.utc
    )


@pytest.mark.asyncio
async def test_diary_generation_stops_without_effective_interactions(mock_db):
    with (
        patch("app.services.diary._diary_exists", new_callable=AsyncMock, return_value=False),
        patch("app.services.diary._has_interactions", new_callable=AsyncMock, return_value=False),
        patch("app.services.diary.generate_diary_content", new_callable=AsyncMock) as generate,
        patch("app.services.diary.vectorize_diary", new_callable=AsyncMock) as vectorize,
    ):
        result = await generate_diary_for_user_character(
            mock_db,
            USER_ID,
            CHAR_ID,
            date(2026, 2, 9),
            user_timezone="Asia/Shanghai",
        )

    assert result == {"status": "skipped", "reason": "no_interactions"}
    generate.assert_not_awaited()
    vectorize.assert_not_awaited()
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()


# ---------------------------------------------------------------------------
# generate_diary_content (mock LLM)
# ---------------------------------------------------------------------------

class TestGenerateDiaryContent:
    @pytest.mark.asyncio
    async def test_generates_content_with_template(self, mock_db):
        """When a diary-scope template exists, it should be used as the system prompt."""
        target = date(2026, 2, 9)

        # Mock character returned by db.execute for AICharacter query
        mock_character = MagicMock()
        mock_character.name = "Test Char"
        char_result = MagicMock()
        char_result.scalar_one_or_none = MagicMock(return_value=mock_character)
        mock_db.execute = AsyncMock(return_value=char_result)

        # Mock load_memory_context
        mock_mem_ctx = MagicMock()
        mock_mem_ctx.to_prompt_text.return_value = "User went to school."

        # Mock load_bound_template_blocks returning some blocks
        mock_block = MagicMock()
        mock_block.enabled = True
        mock_block.order_no = 0
        mock_block.id = uuid.uuid4()
        mock_block.role = "system"
        mock_block.title = "Diary Prompt"
        mock_block.content = "Write diary for {{system.date}}: {{chat.recent_messages(count=4)}}"

        # Mock LLM adapter
        mock_adapter = AsyncMock()
        mock_resp = MagicMock()
        mock_resp.content = "Today was a beautiful day..."
        mock_resp.usage = None
        mock_adapter.generate = AsyncMock(return_value=mock_resp)
        mock_recent_messages = AsyncMock(return_value="Recent chat")

        with (
            patch("app.services.diary.load_memory_context", new_callable=AsyncMock, return_value=mock_mem_ctx),
            patch("app.services.diary.load_bound_template_blocks", new_callable=AsyncMock, return_value=[mock_block]),
            patch(
                "app.services.diary.build_variable_context",
                new_callable=AsyncMock,
                return_value={
                    "system": {"date": "2026-02-09"},
                    "user": {"username": "TestUser"},
                    "api": {"model": "mock", "provider": "mock"},
                    "memory": {"structured_hits": "User went to school."},
                    "chat": {"recent_messages": "Recent chat", "recent_summary": "Recent chat", "current_input": ""},
                },
            ),
            patch(
                "app.services.diary.load_recent_effective_active_messages_text",
                mock_recent_messages,
            ),
            patch("app.services.diary.load_template_config", new_callable=AsyncMock, return_value={}),
            patch("app.services.diary.ModelPolicy") as mock_policy,
        ):
            mock_policy.resolve = AsyncMock(return_value=mock_adapter)
            content = await generate_diary_content(mock_db, USER_ID, CHAR_ID, target)

        assert content == "Today was a beautiful day..."
        mock_adapter.generate.assert_awaited_once()
        # Verify LLM was called with 2 messages (system + user)
        call_args = mock_adapter.generate.call_args
        messages = call_args[0][0]
        assert len(messages) == 2
        assert messages[0].role == "system"
        assert "2026-02-09" in messages[0].content
        assert "Recent chat" in messages[0].content
        assert messages[1].role == "user"
        mock_recent_messages.assert_awaited_once_with(mock_db, USER_ID, CHAR_ID, 4)

    @pytest.mark.asyncio
    async def test_uses_default_prompt_without_template(self, mock_db):
        """When no diary-scope template exists, the default prompt is used."""
        target = date(2026, 2, 9)

        # Mock character returned by db.execute for AICharacter query
        mock_character = MagicMock()
        mock_character.name = "Test Char"
        char_result = MagicMock()
        char_result.scalar_one_or_none = MagicMock(return_value=mock_character)
        mock_db.execute = AsyncMock(return_value=char_result)

        mock_mem_ctx = MagicMock()
        mock_mem_ctx.to_prompt_text.return_value = "Some memories"

        mock_adapter = AsyncMock()
        mock_resp = MagicMock()
        mock_resp.content = "Diary content"
        mock_resp.usage = None
        mock_adapter.generate = AsyncMock(return_value=mock_resp)

        with (
            patch("app.services.diary.load_memory_context", new_callable=AsyncMock, return_value=mock_mem_ctx),
            patch("app.services.diary.load_bound_template_blocks", new_callable=AsyncMock, return_value=[]),
            patch("app.services.diary.load_template_config", new_callable=AsyncMock, return_value={}),
            patch("app.services.diary.ModelPolicy") as mock_policy,
        ):
            mock_policy.resolve = AsyncMock(return_value=mock_adapter)
            await generate_diary_content(mock_db, USER_ID, CHAR_ID, target)

        # Verify system prompt is the default
        messages = mock_adapter.generate.call_args[0][0]
        assert messages[0].content == _DEFAULT_DIARY_PROMPT

    @pytest.mark.asyncio
    async def test_no_memory_generates_alternative_prompt(self, mock_db):
        """When there are no memories, the user prompt adjusts accordingly."""
        target = date(2026, 2, 9)

        # Mock character returned by db.execute for AICharacter query
        mock_character = MagicMock()
        mock_character.name = "Test Char"
        char_result = MagicMock()
        char_result.scalar_one_or_none = MagicMock(return_value=mock_character)
        mock_db.execute = AsyncMock(return_value=char_result)

        mock_mem_ctx = MagicMock()
        mock_mem_ctx.to_prompt_text.return_value = ""  # No memory text

        mock_adapter = AsyncMock()
        mock_resp = MagicMock()
        mock_resp.content = "A quiet day..."
        mock_resp.usage = None
        mock_adapter.generate = AsyncMock(return_value=mock_resp)

        with (
            patch("app.services.diary.load_memory_context", new_callable=AsyncMock, return_value=mock_mem_ctx),
            patch("app.services.diary.load_bound_template_blocks", new_callable=AsyncMock, return_value=[]),
            patch("app.services.diary.load_template_config", new_callable=AsyncMock, return_value={}),
            patch("app.services.diary.ModelPolicy") as mock_policy,
        ):
            mock_policy.resolve = AsyncMock(return_value=mock_adapter)
            await generate_diary_content(mock_db, USER_ID, CHAR_ID, target)

        messages = mock_adapter.generate.call_args[0][0]
        user_msg = messages[1].content
        # When no memory, the prompt mentions that
        assert "没有特别的记忆记录" in user_msg or str(target) in user_msg


# ---------------------------------------------------------------------------
# vectorize_diary (mock embed)
# ---------------------------------------------------------------------------

class TestVectorizeDiary:
    @pytest.mark.asyncio
    async def test_short_content_single_chunk(self, mock_db):
        """Content <= 500 chars should be stored as a single chunk."""
        content = "Short diary entry about my day."
        target = date(2026, 2, 9)

        mock_vectors = [[0.1, 0.2, 0.3]]

        with (
            patch("app.services.diary.embed_texts", new_callable=AsyncMock, return_value=mock_vectors),
        ):
            stored = await vectorize_diary(mock_db, USER_ID, CHAR_ID, content, target)

        assert stored == 1
        mock_db.add.assert_called_once()
        mock_db.commit.assert_awaited()

        # Verify the stored record has correct prefix
        added_obj = mock_db.add.call_args[0][0]
        assert added_obj.content.startswith(f"[diary:{target}]")
        assert added_obj.source_type == "diary"

    @pytest.mark.asyncio
    async def test_long_content_multiple_chunks(self, mock_db):
        """Content > 500 chars should be split into multiple chunks."""
        # Create content > 500 chars with sentence boundaries
        content = "这是第一句话。" * 50 + "这是第二句话。" * 50  # Well over 500 chars

        with (
            patch(
                "app.services.diary.embed_texts",
                new_callable=AsyncMock,
                side_effect=lambda _db, _uid, _cid, texts: [[0.1] for _ in texts],
            ),
        ):
            stored = await vectorize_diary(mock_db, USER_ID, CHAR_ID, content, date(2026, 2, 9))

        assert stored > 1  # Should be multiple chunks
        assert mock_db.add.call_count == stored

    @pytest.mark.asyncio
    async def test_empty_content_returns_zero(self, mock_db):
        """Empty content should still embed (chunked as ['']), returning 1 chunk.

        The function puts '' into a single chunk; it does not skip it.
        We mock embed_texts to verify the call happens.
        """
        with (
            patch("app.services.diary.embed_texts", new_callable=AsyncMock, return_value=[[0.0]]),
        ):
            stored = await vectorize_diary(mock_db, USER_ID, CHAR_ID, "", date(2026, 2, 9))
        # '' becomes [""] -> 1 chunk (empty string still gets embedded)
        assert stored == 1

    @pytest.mark.asyncio
    async def test_vector_user_and_character_id(self, mock_db):
        """Stored vectors should have correct user_id and character_id."""
        content = "My diary."

        with (
            patch("app.services.diary.embed_texts", new_callable=AsyncMock, return_value=[[0.1]]),
        ):
            await vectorize_diary(mock_db, USER_ID, CHAR_ID, content, date(2026, 2, 9))

        added_obj = mock_db.add.call_args[0][0]
        assert added_obj.user_id == USER_ID
        assert added_obj.character_id == CHAR_ID

    @pytest.mark.asyncio
    async def test_vector_count_mismatch_does_not_stage_records(self, mock_db):
        content = "第一段。" * 200

        with (
            patch(
                "app.services.diary.embed_texts",
                new_callable=AsyncMock,
                return_value=[[0.1]],
            ),
            pytest.raises(
                ValueError,
                match=r"embedding_vector_count_mismatch: expected=2 actual=1",
            ),
        ):
            await vectorize_diary(
                mock_db,
                USER_ID,
                CHAR_ID,
                content,
                date(2026, 2, 9),
                commit=False,
            )

        mock_db.add.assert_not_called()
        mock_db.commit.assert_not_awaited()


class TestDiaryCronTask:
    @pytest.mark.asyncio
    async def test_python_diary_worker_disabled_skips_generation_without_database(self):
        with (
            patch(
                "app.services.diary.get_settings",
                return_value=MagicMock(PYTHON_DIARY_WORKER_ENABLED=False),
            ),
            patch("app.services.diary.async_session") as mock_session,
            patch(
                "app.services.diary.generate_diary_for_user_character",
                new_callable=AsyncMock,
            ) as mock_generate,
        ):
            result = await diary_generation_task(
                str(USER_ID),
                str(CHAR_ID),
                "2026-02-09",
            )

        assert result == {
            "status": "skipped",
            "reason": "python_diary_worker_disabled",
        }
        mock_session.assert_not_called()
        mock_generate.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_python_diary_cron_disabled_skips_without_database(self):
        with (
            patch(
                "app.services.diary.get_settings",
                return_value=MagicMock(PYTHON_DIARY_CRON_ENABLED=False),
            ),
            patch("app.services.diary.async_session") as mock_session,
            patch(
                "app.services.diary.generate_diary_for_user_character",
                new_callable=AsyncMock,
            ) as mock_generate,
        ):
            result = await diary_cron_task()

        assert result == {
            "status": "skipped",
            "reason": "python_diary_cron_disabled",
            "total": 0,
            "results": [],
        }
        mock_session.assert_not_called()
        mock_generate.assert_not_awaited()
