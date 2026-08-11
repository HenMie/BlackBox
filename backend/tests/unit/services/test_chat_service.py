"""Unit tests for app.services.chat -- deactivate_siblings, load_conversation_messages, build_llm_messages."""

import asyncio
import uuid
import json
import re
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.dialects import postgresql

from app.services.token_estimation import PromptTokenCountService
from app.services.chat import (
    deactivate_siblings,
    load_message_by_id,
    load_conversation_messages,
    build_llm_messages,
)
from app.services.llm.base import (
    LLMMessage,
    LLMRuntimePricing,
    LLMStreamEvent,
    UsageInfo,
)
from app.models.ai_character import AICharacter
from app.models.conversation import Conversation
from app.services.rust_candidate_write import CandidateWriteClientError

from tests.conftest import USER_ID, CONV_ID, make_message


# ---------------------------------------------------------------------------
# deactivate_siblings
# ---------------------------------------------------------------------------

class TestDeactivateSiblings:
    @pytest.mark.asyncio
    async def test_deactivates_other_siblings(self, mock_db):
        """All active siblings except keep_active_id should be set to is_active=False."""
        sibling1 = MagicMock()
        sibling1.is_active = True
        sibling2 = MagicMock()
        sibling2.is_active = True

        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [sibling1, sibling2]
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalars=MagicMock(return_value=scalars_mock),
        ))

        keep_id = uuid.uuid4()
        parent_id = uuid.uuid4()
        await deactivate_siblings(mock_db, parent_id, CONV_ID, keep_id)

        assert sibling1.is_active is False
        assert sibling2.is_active is False

    @pytest.mark.asyncio
    async def test_no_siblings_does_nothing(self, mock_db):
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = []
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalars=MagicMock(return_value=scalars_mock),
        ))

        await deactivate_siblings(mock_db, uuid.uuid4(), CONV_ID, uuid.uuid4())
        # No errors, nothing to deactivate

    @pytest.mark.asyncio
    async def test_none_parent_id(self, mock_db):
        """Root-level messages have parent_id=None; should still work."""
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = []
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalars=MagicMock(return_value=scalars_mock),
        ))

        await deactivate_siblings(mock_db, None, CONV_ID, uuid.uuid4())
        assert mock_db.execute.await_count == 2


# ---------------------------------------------------------------------------
# load_conversation_messages
# ---------------------------------------------------------------------------

class TestLoadConversationMessages:
    @pytest.mark.asyncio
    async def test_queries_effective_active_messages(self, mock_db):
        msg1 = make_message(content="Hello")
        msg2 = make_message(id=uuid.uuid4(), content="World")

        scalars_mock = MagicMock()
        scalars_mock.all.return_value = [msg1, msg2]
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalars=MagicMock(return_value=scalars_mock),
        ))

        result = await load_conversation_messages(mock_db, CONV_ID)

        assert len(result) == 2
        assert result[0].content == "Hello"
        assert result[1].content == "World"
        query = mock_db.execute.await_args.args[0]
        sql = str(query.compile(dialect=postgresql.dialect()))
        assert "WITH RECURSIVE effective_active_messages" in sql
        assert "messages.conversation_id = %(conversation_id_1)s::UUID" in sql
        assert "messages_1.conversation_id = %(conversation_id_2)s::UUID" in sql
        assert "messages.id = effective_active_messages.id" in sql
        assert "ORDER BY messages.created_at" in sql

    @pytest.mark.asyncio
    async def test_empty_conversation(self, mock_db):
        scalars_mock = MagicMock()
        scalars_mock.all.return_value = []
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalars=MagicMock(return_value=scalars_mock),
        ))

        result = await load_conversation_messages(mock_db, CONV_ID)
        assert result == []


# ---------------------------------------------------------------------------
# load_message_by_id
# ---------------------------------------------------------------------------

class TestLoadMessageById:
    @pytest.mark.asyncio
    async def test_returns_message(self, mock_db):
        msg = make_message(content="Hello")
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalar_one_or_none=MagicMock(return_value=msg),
        ))

        result = await load_message_by_id(mock_db, msg.id)

        assert result is msg

    @pytest.mark.asyncio
    async def test_missing_message_keeps_legacy_detail_when_candidate_write_disabled(self, mock_db, monkeypatch):
        missing_id = uuid.uuid4()
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalar_one_or_none=MagicMock(return_value=None),
        ))
        monkeypatch.setattr("app.services.chat.rust_candidate_write_enabled", lambda: False)

        with pytest.raises(
            RuntimeError,
            match=re.escape(f"Message {missing_id} not found after candidate write"),
        ):
            await load_message_by_id(mock_db, missing_id)

    @pytest.mark.asyncio
    async def test_missing_message_uses_rust_detail_when_candidate_write_enabled(self, mock_db, monkeypatch):
        missing_id = uuid.uuid4()
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalar_one_or_none=MagicMock(return_value=None),
        ))
        monkeypatch.setattr("app.services.chat.rust_candidate_write_enabled", lambda: True)
        materialize = AsyncMock(return_value={"status_code": 404, "detail": "Message not found"})
        monkeypatch.setattr(
            "app.services.chat.materialize_candidate_message_not_found_detail",
            materialize,
        )

        with pytest.raises(RuntimeError, match="Message not found"):
            await load_message_by_id(mock_db, missing_id)

        materialize.assert_awaited_once_with()

    @pytest.mark.asyncio
    async def test_missing_message_rejects_invalid_rust_payload(self, mock_db, monkeypatch):
        missing_id = uuid.uuid4()
        mock_db.execute = AsyncMock(return_value=MagicMock(
            scalar_one_or_none=MagicMock(return_value=None),
        ))
        monkeypatch.setattr("app.services.chat.rust_candidate_write_enabled", lambda: True)
        monkeypatch.setattr(
            "app.services.chat.materialize_candidate_message_not_found_detail",
            AsyncMock(return_value={"status_code": "404", "detail": None}),
        )

        with pytest.raises(
            CandidateWriteClientError,
            match="Rust chat message-not-found response validation failed",
        ):
            await load_message_by_id(mock_db, missing_id)


# ---------------------------------------------------------------------------
# build_llm_messages
# ---------------------------------------------------------------------------

class TestBuildLlmMessages:
    def test_basic_messages(self):
        msgs = [
            make_message(role="user", content="Hi"),
            make_message(id=uuid.uuid4(), role="assistant", content="Hello!"),
        ]

        llm_msgs = build_llm_messages(msgs)

        assert len(llm_msgs) == 2
        assert llm_msgs[0].role == "user"
        assert llm_msgs[0].content == "Hi"
        assert llm_msgs[1].role == "assistant"
        assert llm_msgs[1].content == "Hello!"

    def test_with_system_prompt(self):
        msgs = [make_message(role="user", content="Hi")]

        llm_msgs = build_llm_messages(msgs, system_prompt="You are helpful.")

        assert len(llm_msgs) == 2
        assert llm_msgs[0].role == "system"
        assert llm_msgs[0].content == "You are helpful."
        assert llm_msgs[1].role == "user"

    def test_no_system_prompt(self):
        msgs = [make_message(role="user", content="Hi")]

        llm_msgs = build_llm_messages(msgs, system_prompt=None)

        assert len(llm_msgs) == 1
        assert llm_msgs[0].role == "user"

    def test_empty_content_skipped(self):
        msgs = [
            make_message(role="user", content=""),
            make_message(id=uuid.uuid4(), role="assistant", content="Reply"),
        ]

        llm_msgs = build_llm_messages(msgs)

        # Empty content message should be skipped
        assert len(llm_msgs) == 1
        assert llm_msgs[0].content == "Reply"

    def test_none_content_skipped(self):
        msgs = [make_message(role="user", content=None)]

        llm_msgs = build_llm_messages(msgs)
        assert len(llm_msgs) == 0

    def test_sticker_metadata_injected(self):
        """Messages with sticker_label metadata should have context injected."""
        msg = make_message(
            role="user",
            content="",
            metadata_={"sticker_label": "Happy", "sticker_emotions": "joy"},
        )

        llm_msgs = build_llm_messages([msg])

        assert len(llm_msgs) == 1
        assert "Happy" in llm_msgs[0].content
        assert "joy" in llm_msgs[0].content
        assert llm_msgs[0].content.startswith("[User sent sticker:")

    def test_sticker_metadata_with_existing_content(self):
        """Sticker context should be prepended to existing content."""
        msg = make_message(
            role="user",
            content="Some text",
            metadata_={"sticker_label": "Wink"},
        )

        llm_msgs = build_llm_messages([msg])

        assert len(llm_msgs) == 1
        assert "[User sent sticker: Wink]" in llm_msgs[0].content
        assert "Some text" in llm_msgs[0].content
        # Context should come before content
        idx_sticker = llm_msgs[0].content.index("[User sent sticker:")
        idx_text = llm_msgs[0].content.index("Some text")
        assert idx_sticker < idx_text

    def test_no_metadata_no_injection(self):
        msg = make_message(role="user", content="Plain text", metadata_=None)

        llm_msgs = build_llm_messages([msg])

        assert llm_msgs[0].content == "Plain text"

    def test_empty_messages_list(self):
        llm_msgs = build_llm_messages([])
        assert llm_msgs == []

    def test_empty_messages_with_system_prompt(self):
        llm_msgs = build_llm_messages([], system_prompt="System")
        assert len(llm_msgs) == 1
        assert llm_msgs[0].role == "system"


# ---------------------------------------------------------------------------
# stream_chat_response integration helpers
# ---------------------------------------------------------------------------

def _make_scalar_result(value):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


def _make_scalars_result(values):
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=values)))
    return result


def _make_prompt_block(*, role: str, content: str, order_no: int = 0, enabled: bool = True, title: str = "Block"):
    block = MagicMock()
    block.id = uuid.uuid4()
    block.role = role
    block.title = title
    block.content = content
    block.enabled = enabled
    block.order_no = order_no
    return block


async def _fake_load_user_profile_context(*args, **kwargs):
    return {"username": "Tester", "persona": "", "signature": "", "birthday": ""}


@pytest.mark.asyncio
async def test_stream_chat_response_reports_inactive_parent_before_message_start(
    monkeypatch,
    mock_db,
):
    from app.services import chat as chat_module

    conversation = Conversation()
    conversation.id = CONV_ID
    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID)
    mock_db.execute = AsyncMock(
        side_effect=[
            _make_scalar_result(CONV_ID),
            _make_scalar_result(False),
        ]
    )
    monkeypatch.setattr(chat_module, "rust_candidate_write_enabled", lambda: False)

    events = [
        (payload["event"], json.loads(payload["data"]))
        async for payload in chat_module.stream_chat_response(
            mock_db,
            USER_ID,
            conversation,
            parent_message,
        )
    ]

    assert events == [
        (
            "error",
            {"message_id": None, "error": "Parent message is no longer active"},
        ),
        ("done", {"message_id": None}),
    ]
    mock_db.rollback.assert_awaited_once()
    mock_db.add.assert_not_called()
    mock_db.flush.assert_not_awaited()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_stream_chat_response_finalizes_when_cancelled_before_message_start(
    monkeypatch,
    mock_db,
):
    from app.services import chat as chat_module

    conversation = Conversation()
    conversation.id = CONV_ID
    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID)
    assistant_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_message.id,
        role="assistant",
        content="",
    )
    creation_started = asyncio.Event()
    release_creation = asyncio.Event()

    async def _create_placeholder(*args, **kwargs):
        creation_started.set()
        await release_creation.wait()
        return assistant_message

    finalize = AsyncMock()
    monkeypatch.setattr(chat_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(chat_module, "_create_assistant_placeholder", _create_placeholder)
    monkeypatch.setattr(chat_module, "_finalize_stream_cancellation", finalize)

    stream = chat_module.stream_chat_response(
        mock_db,
        USER_ID,
        conversation,
        parent_message,
    )
    pending_event = asyncio.create_task(anext(stream))
    await asyncio.wait_for(creation_started.wait(), timeout=1)
    pending_event.cancel()
    release_creation.set()

    with pytest.raises(asyncio.CancelledError):
        await pending_event

    finalize.assert_awaited_once_with(
        mock_db,
        candidate_write_active=True,
        assistant_message_id=assistant_message.id,
        conversation_id=CONV_ID,
        parent_message_id=parent_message.id,
        partial_content="",
        thinking=None,
        restore_message_id=None,
    )


@pytest.mark.asyncio
async def test_stream_chat_response_re_raises_cancellation_when_finalization_fails(
    monkeypatch,
    mock_db,
):
    from app.services import chat as chat_module

    conversation = Conversation()
    conversation.id = CONV_ID
    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID)
    assistant_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_message.id,
        role="assistant",
        content="",
    )
    creation_started = asyncio.Event()
    release_creation = asyncio.Event()

    async def _create_placeholder(*args, **kwargs):
        creation_started.set()
        await release_creation.wait()
        return assistant_message

    finalize = AsyncMock(side_effect=RuntimeError("cleanup failed"))
    monkeypatch.setattr(chat_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(chat_module, "_create_assistant_placeholder", _create_placeholder)
    monkeypatch.setattr(chat_module, "_finalize_stream_cancellation", finalize)

    stream = chat_module.stream_chat_response(
        mock_db,
        USER_ID,
        conversation,
        parent_message,
    )
    pending_event = asyncio.create_task(anext(stream))
    await asyncio.wait_for(creation_started.wait(), timeout=1)
    pending_event.cancel()
    release_creation.set()

    with pytest.raises(asyncio.CancelledError):
        await pending_event

    finalize.assert_awaited_once()


@pytest.mark.asyncio
async def test_stream_chat_response_soft_deletes_empty_placeholder_when_task_is_cancelled(
    monkeypatch,
    mock_db,
):
    from app.services import chat as chat_module

    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()
    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        content="stop before the reply starts",
    )

    created_messages: list = []
    assistant_message_id = uuid.uuid4()
    load_started = asyncio.Event()

    async def _refresh(message):
        message.id = assistant_message_id

    async def _blocking_load(*args, **kwargs):
        load_started.set()
        await asyncio.Event().wait()

    execute_calls = 0

    async def _execute(*args, **kwargs):
        nonlocal execute_calls
        execute_calls += 1
        if execute_calls == 1:
            return _make_scalar_result(CONV_ID)
        if execute_calls == 2:
            return _make_scalar_result(parent_message.id)
        if execute_calls == 3:
            return _make_scalars_result([])
        if execute_calls == 4:
            return _make_scalar_result(CONV_ID)
        if execute_calls == 5:
            return _make_scalar_result(parent_message)
        return _make_scalars_result([created_messages[0]])

    mock_db.add = MagicMock(side_effect=created_messages.append)
    mock_db.commit = AsyncMock()
    mock_db.rollback = AsyncMock()
    mock_db.refresh = AsyncMock(side_effect=_refresh)
    mock_db.execute = AsyncMock(side_effect=_execute)
    monkeypatch.setattr(chat_module, "rust_candidate_write_enabled", lambda: False)
    monkeypatch.setattr(chat_module, "load_conversation_messages", _blocking_load)

    stream = chat_module.stream_chat_response(
        mock_db,
        USER_ID,
        conversation,
        parent_message,
    )
    first_event = await anext(stream)
    pending_event = asyncio.create_task(anext(stream))
    await asyncio.wait_for(load_started.wait(), timeout=1)
    pending_event.cancel()

    with pytest.raises(asyncio.CancelledError):
        await pending_event

    assert first_event["event"] == "message_start"
    assert len(created_messages) == 1
    assert created_messages[0].is_active is False
    assert created_messages[0].is_deleted is True
    assert mock_db.rollback.await_count == 1
    assert mock_db.execute.await_count == 6


@pytest.mark.asyncio
async def test_stream_chat_response_persists_partial_content_when_task_is_cancelled(
    monkeypatch,
    mock_db,
):
    from app.services import chat as chat_module

    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()
    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        content="start a reply",
    )
    assistant_message_id = uuid.uuid4()
    created_messages: list = []
    adapter_waiting = asyncio.Event()

    async def _refresh(message):
        message.id = assistant_message_id

    async def _fake_resolve(*args, **kwargs):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*stream_args, **stream_kwargs):
            yield LLMStreamEvent(type="content", text="visible partial")
            adapter_waiting.set()
            await asyncio.Event().wait()

        adapter.stream = _stream
        return adapter

    async def _fake_load_template_config(*args, **kwargs):
        return {}

    async def _fake_load_bound_template_blocks(*args, **kwargs):
        return [_make_prompt_block(role="user", content="{{chat.current_input}}")]

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = False
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False

    execute_calls = 0

    async def _execute(*args, **kwargs):
        nonlocal execute_calls
        execute_calls += 1
        if execute_calls == 1:
            return _make_scalar_result(CONV_ID)
        if execute_calls == 2:
            return _make_scalar_result(parent_message.id)
        if execute_calls == 3:
            return _make_scalars_result([])
        if execute_calls == 4:
            return _make_scalar_result(character)
        if execute_calls == 5:
            return _make_scalar_result(CONV_ID)
        if execute_calls == 6:
            return _make_scalar_result(parent_message)
        return _make_scalars_result([created_messages[0]])

    mock_db.add = MagicMock(side_effect=created_messages.append)
    mock_db.commit = AsyncMock()
    mock_db.rollback = AsyncMock()
    mock_db.refresh = AsyncMock(side_effect=_refresh)
    mock_db.execute = AsyncMock(side_effect=_execute)
    monkeypatch.setattr(chat_module, "rust_candidate_write_enabled", lambda: False)
    monkeypatch.setattr(
        chat_module,
        "load_conversation_messages",
        AsyncMock(return_value=[parent_message]),
    )
    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)

    stream = chat_module.stream_chat_response(
        mock_db,
        USER_ID,
        conversation,
        parent_message,
    )
    emitted_events = []
    while True:
        event = await anext(stream)
        emitted_events.append(event["event"])
        if event["event"] == "content_chunk":
            break

    pending_event = asyncio.create_task(anext(stream))
    await asyncio.wait_for(adapter_waiting.wait(), timeout=1)
    pending_event.cancel()

    with pytest.raises(asyncio.CancelledError):
        await pending_event

    assert emitted_events == ["message_start", "prompt_inspect", "content_chunk"]
    assert created_messages[0].content == "visible partial"
    assert created_messages[0].is_active is True
    assert created_messages[0].is_deleted is False


@pytest.mark.asyncio
async def test_candidate_stream_finalizes_empty_cancellation_through_rust_owner(
    monkeypatch,
    mock_db,
):
    from app.services import chat as chat_module

    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()
    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID)
    assistant_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_message.id,
        role="assistant",
        content="",
    )
    restore_message_id = uuid.uuid4()
    load_started = asyncio.Event()

    async def _blocking_load(*args, **kwargs):
        load_started.set()
        await asyncio.Event().wait()

    create_start = AsyncMock(return_value={"message_id": str(assistant_message.id)})
    cancel_stream = AsyncMock(return_value={
        "assistant_message_id": str(assistant_message.id),
        "outcome": "soft_deleted",
        "restored_message_id": str(restore_message_id),
    })
    mock_db.rollback = AsyncMock()
    monkeypatch.setattr(chat_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(chat_module, "create_candidate_message_start", create_start)
    monkeypatch.setattr(
        chat_module,
        "load_message_by_id",
        AsyncMock(return_value=assistant_message),
    )
    monkeypatch.setattr(chat_module, "load_conversation_messages", _blocking_load)
    monkeypatch.setattr(chat_module, "cancel_candidate_message_stream", cancel_stream)

    stream = chat_module.stream_chat_response(
        mock_db,
        USER_ID,
        conversation,
        parent_message,
        regen_group_id=uuid.uuid4(),
        cancel_restore_message_id=restore_message_id,
    )
    first_event = await anext(stream)
    pending_event = asyncio.create_task(anext(stream))
    await asyncio.wait_for(load_started.wait(), timeout=1)
    pending_event.cancel()

    with pytest.raises(asyncio.CancelledError):
        await pending_event

    assert first_event["event"] == "message_start"
    cancel_stream.assert_awaited_once_with(
        assistant_message_id=assistant_message.id,
        conversation_id=CONV_ID,
        parent_message_id=parent_message.id,
        partial_content="",
        thinking=None,
        restore_message_id=restore_message_id,
    )
    mock_db.rollback.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_candidate_stream_persists_partial_cancellation_through_rust_owner(
    monkeypatch,
    mock_db,
):
    from app.services import chat as chat_module

    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()
    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="reply")
    assistant_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_message.id,
        role="assistant",
        content="",
    )
    adapter_waiting = asyncio.Event()

    async def _fake_resolve(*args, **kwargs):
        adapter = MagicMock(provider="fake", model="fake-model")

        async def _stream(*stream_args, **stream_kwargs):
            yield LLMStreamEvent(type="content", text="candidate partial")
            adapter_waiting.set()
            await asyncio.Event().wait()

        adapter.stream = _stream
        return adapter

    async def _fake_load_template_config(*args, **kwargs):
        return {}

    async def _fake_load_bound_template_blocks(*args, **kwargs):
        return [_make_prompt_block(role="user", content="{{chat.current_input}}")]

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = False
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False

    cancel_stream = AsyncMock(return_value={
        "assistant_message_id": str(assistant_message.id),
        "outcome": "partial_persisted",
        "restored_message_id": None,
    })
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(character))
    mock_db.commit = AsyncMock()
    mock_db.rollback = AsyncMock()
    monkeypatch.setattr(chat_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        chat_module,
        "create_candidate_message_start",
        AsyncMock(return_value={"message_id": str(assistant_message.id)}),
    )
    monkeypatch.setattr(
        chat_module,
        "load_message_by_id",
        AsyncMock(return_value=assistant_message),
    )
    monkeypatch.setattr(
        chat_module,
        "load_conversation_messages",
        AsyncMock(return_value=[parent_message]),
    )
    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "persist_candidate_message_content", AsyncMock())
    monkeypatch.setattr(chat_module, "cancel_candidate_message_stream", cancel_stream)

    stream = chat_module.stream_chat_response(
        mock_db,
        USER_ID,
        conversation,
        parent_message,
    )
    emitted_events = []
    while True:
        event = await anext(stream)
        emitted_events.append(event["event"])
        if event["event"] == "content_chunk":
            break

    pending_event = asyncio.create_task(anext(stream))
    await asyncio.wait_for(adapter_waiting.wait(), timeout=1)
    pending_event.cancel()

    with pytest.raises(asyncio.CancelledError):
        await pending_event

    assert emitted_events == ["message_start", "prompt_inspect", "content_chunk"]
    cancel_stream.assert_awaited_once_with(
        assistant_message_id=assistant_message.id,
        conversation_id=CONV_ID,
        parent_message_id=parent_message.id,
        partial_content="candidate partial",
        thinking=None,
        restore_message_id=None,
    )


@pytest.mark.asyncio
async def test_candidate_draft_failure_never_commits_through_python(
    monkeypatch,
    mock_db,
):
    from app.services import chat as chat_module

    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()
    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        content="reply",
    )
    assistant_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_message.id,
        role="assistant",
        content="",
    )
    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = False
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False

    async def _fake_resolve(*args, **kwargs):
        return MagicMock(provider="fake", model="fake-model")

    async def _fake_load_template_config(*args, **kwargs):
        return {}

    async def _fake_load_bound_template_blocks(*args, **kwargs):
        return [_make_prompt_block(role="user", content="{{chat.current_input}}")]

    persist_content = AsyncMock(
        side_effect=CandidateWriteClientError(
            "draft rejected",
            status_code=409,
            body={"error": "Assistant message is no longer writable"},
        )
    )
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(character))
    mock_db.commit = AsyncMock()
    mock_db.rollback = AsyncMock()
    monkeypatch.setattr(chat_module, "rust_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        chat_module,
        "create_candidate_message_start",
        AsyncMock(return_value={"message_id": str(assistant_message.id)}),
    )
    monkeypatch.setattr(
        chat_module,
        "load_message_by_id",
        AsyncMock(return_value=assistant_message),
    )
    monkeypatch.setattr(
        chat_module,
        "load_conversation_messages",
        AsyncMock(return_value=[parent_message]),
    )
    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "persist_candidate_message_content", persist_content)

    stream = chat_module.stream_chat_response(
        mock_db,
        USER_ID,
        conversation,
        parent_message,
    )
    assert (await anext(stream))["event"] == "message_start"
    with pytest.raises(CandidateWriteClientError, match="draft rejected"):
        await anext(stream)

    persist_content.assert_awaited_once()
    mock_db.commit.assert_not_awaited()
    mock_db.rollback.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_finalize_cancelled_stream_persists_partial_content(mock_db):
    from app.services import chat as chat_module

    parent_id = uuid.uuid4()
    assistant_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_id,
        role="assistant",
        content="",
    )
    mock_db.rollback = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.execute = AsyncMock(side_effect=[
        _make_scalar_result(CONV_ID),
        _make_scalar_result(make_message(id=parent_id, conversation_id=CONV_ID)),
        _make_scalars_result([assistant_message]),
    ])

    outcome = await chat_module._finalize_cancelled_stream(
        mock_db,
        assistant_message_id=assistant_message.id,
        conversation_id=CONV_ID,
        parent_message_id=parent_id,
        partial_content="visible partial reply",
        thinking="partial reasoning",
        restore_message_id=None,
    )

    assert outcome == "partial_persisted"
    assert assistant_message.content == "visible partial reply"
    assert assistant_message.thinking == "partial reasoning"
    assert assistant_message.is_active is True
    assert assistant_message.is_deleted is False
    mock_db.commit.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_finalize_cancelled_stream_does_not_overwrite_completed_content(mock_db):
    from app.services import chat as chat_module

    parent_id = uuid.uuid4()
    assistant_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_id,
        role="assistant",
        content="completed reply",
    )
    mock_db.rollback = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.execute = AsyncMock(side_effect=[
        _make_scalar_result(CONV_ID),
        _make_scalar_result(make_message(id=parent_id, conversation_id=CONV_ID)),
        _make_scalars_result([assistant_message]),
    ])

    outcome = await chat_module._finalize_cancelled_stream(
        mock_db,
        assistant_message_id=assistant_message.id,
        conversation_id=CONV_ID,
        parent_message_id=parent_id,
        partial_content="stale partial",
        thinking="stale reasoning",
        restore_message_id=None,
    )

    assert outcome == "already_finalized"
    assert assistant_message.content == "completed reply"
    assert assistant_message.thinking is None
    mock_db.commit.assert_not_awaited()
    assert mock_db.rollback.await_count == 2


@pytest.mark.asyncio
async def test_finalize_cancelled_stream_preserves_finalized_empty_content(mock_db):
    from app.services import chat as chat_module

    parent_id = uuid.uuid4()
    assistant_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_id,
        role="assistant",
        content="",
        metadata_={"_stream_lifecycle": "finalized", "sticker_ids": ["sticker-1"]},
    )
    mock_db.rollback = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.execute = AsyncMock(side_effect=[
        _make_scalar_result(CONV_ID),
        _make_scalar_result(make_message(id=parent_id, conversation_id=CONV_ID)),
        _make_scalars_result([assistant_message]),
    ])

    outcome = await chat_module._finalize_cancelled_stream(
        mock_db,
        assistant_message_id=assistant_message.id,
        conversation_id=CONV_ID,
        parent_message_id=parent_id,
        partial_content="",
        thinking=None,
        restore_message_id=None,
    )

    assert outcome == "already_finalized"
    assert assistant_message.is_deleted is False
    assert assistant_message.metadata_["sticker_ids"] == ["sticker-1"]
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_finalize_cancelled_stream_persists_thinking_only_partial(mock_db):
    from app.services import chat as chat_module

    parent_id = uuid.uuid4()
    assistant_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_id,
        role="assistant",
        content="",
    )
    mock_db.rollback = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.execute = AsyncMock(side_effect=[
        _make_scalar_result(CONV_ID),
        _make_scalar_result(make_message(id=parent_id, conversation_id=CONV_ID)),
        _make_scalars_result([assistant_message]),
    ])

    outcome = await chat_module._finalize_cancelled_stream(
        mock_db,
        assistant_message_id=assistant_message.id,
        conversation_id=CONV_ID,
        parent_message_id=parent_id,
        partial_content="",
        thinking="visible reasoning",
        restore_message_id=None,
    )

    assert outcome == "partial_persisted"
    assert assistant_message.content == ""
    assert assistant_message.thinking == "visible reasoning"
    assert assistant_message.metadata_["_stream_lifecycle"] == "cancelled_partial"
    mock_db.commit.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_finalize_cancelled_stream_restores_regenerated_sibling(mock_db):
    from app.services import chat as chat_module

    parent_id = uuid.uuid4()
    regen_group_id = uuid.uuid4()
    assistant_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_id,
        role="assistant",
        content="",
        regen_group_id=regen_group_id,
    )
    original_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_id,
        role="assistant",
        content="original",
        is_active=False,
        regen_group_id=regen_group_id,
    )
    mock_db.rollback = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.execute = AsyncMock(side_effect=[
        _make_scalar_result(CONV_ID),
        _make_scalar_result(make_message(id=parent_id, conversation_id=CONV_ID)),
        _make_scalars_result([assistant_message, original_message]),
    ])

    outcome = await chat_module._finalize_cancelled_stream(
        mock_db,
        assistant_message_id=assistant_message.id,
        conversation_id=CONV_ID,
        parent_message_id=parent_id,
        partial_content="",
        thinking=None,
        restore_message_id=original_message.id,
    )

    assert outcome == "soft_deleted"
    assert assistant_message.is_active is False
    assert assistant_message.is_deleted is True
    assert original_message.is_active is True
    mock_db.commit.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_finalize_cancelled_stream_does_not_restore_wrong_regeneration_group(mock_db):
    from app.services import chat as chat_module

    parent_id = uuid.uuid4()
    assistant_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_id,
        role="assistant",
        content="",
        regen_group_id=uuid.uuid4(),
    )
    original_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_id,
        role="assistant",
        content="original",
        is_active=False,
        regen_group_id=uuid.uuid4(),
    )
    mock_db.rollback = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.execute = AsyncMock(side_effect=[
        _make_scalar_result(CONV_ID),
        _make_scalar_result(make_message(id=parent_id, conversation_id=CONV_ID)),
        _make_scalars_result([assistant_message, original_message]),
    ])

    outcome = await chat_module._finalize_cancelled_stream(
        mock_db,
        assistant_message_id=assistant_message.id,
        conversation_id=CONV_ID,
        parent_message_id=parent_id,
        partial_content="",
        thinking=None,
        restore_message_id=original_message.id,
    )

    assert outcome == "soft_deleted"
    assert original_message.is_active is False
    mock_db.commit.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_finalize_cancelled_stream_does_not_restore_over_active_sibling(mock_db):
    from app.services import chat as chat_module

    parent_id = uuid.uuid4()
    regen_group_id = uuid.uuid4()
    assistant_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_id,
        role="assistant",
        content="",
        regen_group_id=regen_group_id,
    )
    original_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_id,
        role="assistant",
        content="original",
        is_active=False,
        regen_group_id=regen_group_id,
    )
    active_sibling = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_id,
        role="assistant",
        content="newer active reply",
        is_active=True,
    )
    mock_db.rollback = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.execute = AsyncMock(side_effect=[
        _make_scalar_result(CONV_ID),
        _make_scalar_result(make_message(id=parent_id, conversation_id=CONV_ID)),
        _make_scalars_result([assistant_message, original_message, active_sibling]),
    ])

    outcome = await chat_module._finalize_cancelled_stream(
        mock_db,
        assistant_message_id=assistant_message.id,
        conversation_id=CONV_ID,
        parent_message_id=parent_id,
        partial_content="",
        thinking=None,
        restore_message_id=original_message.id,
    )

    assert outcome == "soft_deleted"
    assert original_message.is_active is False
    assert active_sibling.is_active is True
    mock_db.commit.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_finalize_cancelled_stream_cleans_child_of_deleted_parent_without_restore(mock_db):
    from app.services import chat as chat_module

    parent_id = uuid.uuid4()
    regen_group_id = uuid.uuid4()
    assistant_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_id,
        role="assistant",
        content="",
        regen_group_id=regen_group_id,
    )
    original_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        parent_id=parent_id,
        role="assistant",
        content="original",
        is_active=False,
        regen_group_id=regen_group_id,
    )
    deleted_parent = make_message(
        id=parent_id,
        conversation_id=CONV_ID,
        is_deleted=True,
    )
    mock_db.rollback = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.execute = AsyncMock(side_effect=[
        _make_scalar_result(CONV_ID),
        _make_scalar_result(deleted_parent),
        _make_scalars_result([assistant_message, original_message]),
    ])

    outcome = await chat_module._finalize_cancelled_stream(
        mock_db,
        assistant_message_id=assistant_message.id,
        conversation_id=CONV_ID,
        parent_message_id=parent_id,
        partial_content="",
        thinking=None,
        restore_message_id=original_message.id,
    )

    assert outcome == "soft_deleted"
    assert assistant_message.is_deleted is True
    assert original_message.is_active is False
    mock_db.commit.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_stream_chat_response_hides_memory_events_but_keeps_recall_and_write(monkeypatch, mock_db):
    """Recall/write continue while memory_trigger and memory_update are hidden."""
    from app.services import chat as chat_module

    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="remember me")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="hello")

        adapter.stream = _stream
        return adapter

    async def _fake_resolve_from_preset(db, preset_id, *, user_id):
        return await _fake_resolve(db, USER_ID, "main_chat")

    class _MemCtx:
        world_anchor = {"a": 1}
        mental_state = {"mood": "ok"}
        characters = [{"name": "Alice"}]
        chat_summaries = []
        events = []
        tasks = []

        def to_prompt_text(self):
            return "memory context"

    async def _fake_load_memory_context(*args, **kwargs):
        return _MemCtx()

    async def _fake_embed_text(*args, **kwargs):
        return [0.1, 0.2]

    class _Retrieved:
        content = "rag chunk"

    async def _fake_retrieve(*args, **kwargs):
        return [_Retrieved(), _Retrieved()]

    async def _fake_load_template_config(*args, **kwargs):
        return {}

    async def _fake_load_bound_template_blocks(*args, **kwargs):
        return [_make_prompt_block(role="user", content="{{chat.current_input}}")]

    async def _fake_resolve_sticker_markers(db, user_id, content):
        return content, []

    async def _fake_record_usage(*args, **kwargs):
        return None

    # build execute side effects: char lookup + message history query
    character = AICharacter()
    character.id = conversation.character_id
    character.memory_recall_enabled = True
    character.memory_write_enabled = True
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalar_result(CONV_ID),
        _make_scalar_result(parent_message.id),
        _make_scalars_result([]),
        _make_scalars_result([parent_message]),
        _make_scalar_result(character),
    ])
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module.ModelPolicy, "resolve_from_preset", _fake_resolve_from_preset)
    monkeypatch.setattr(chat_module, "load_memory_context", _fake_load_memory_context)
    monkeypatch.setattr(chat_module, "embed_text", _fake_embed_text)
    monkeypatch.setattr(chat_module, "retrieve", _fake_retrieve)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", _fake_record_usage)

    # Mock the direct-Redis-push writeback path (broker + Redis)
    mock_formatter_result = MagicMock()
    mock_formatter_result.labels = {}
    mock_formatter_result.message = b"fake-task-message"

    mock_broker = MagicMock()
    mock_broker.queue_name = "taskiq"
    mock_broker.formatter.dumps.return_value = mock_formatter_result
    mock_broker.connection_pool = MagicMock()

    mock_redis_conn = AsyncMock()
    mock_redis_conn.lpush = AsyncMock(return_value=1)

    mock_redis_cls = MagicMock()
    mock_redis_cls.return_value.__aenter__ = AsyncMock(return_value=mock_redis_conn)
    mock_redis_cls.return_value.__aexit__ = AsyncMock(return_value=False)

    monkeypatch.setattr("app.taskiq_broker.broker", mock_broker)
    monkeypatch.setattr("redis.asyncio.Redis", mock_redis_cls)

    events = []
    async for payload in chat_module.stream_chat_response(
        mock_db,
        USER_ID,
        conversation,
        parent_message,
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    event_names = [name for name, _ in events]
    assert "message_start" in event_names
    assert "content_chunk" in event_names
    assert "done" in event_names
    assert "memory_trigger" not in event_names
    assert "memory_update" not in event_names
    assert mock_redis_conn.lpush.call_count == 1

    character_query = mock_db.execute.await_args_list[4].args[0]
    character_sql = str(
        character_query.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert f"ai_characters.user_id = '{USER_ID}'" in character_sql


@pytest.mark.asyncio
async def test_stream_chat_response_memory_trigger_payload_includes_new_fields(monkeypatch, mock_db):
    """memory_trigger payload contains loaded_tables and vector_hit_count."""
    from app.services import chat as chat_module

    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="remember")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="ok")

        adapter.stream = _stream
        return adapter

    class _MemCtx:
        world_anchor = {"a": 1}
        world_anchor_life_track = None
        mental_state = {"mood": "ok"}
        characters = [{"name": "Alice"}]
        chat_summaries = [{"summary": "S"}]
        events = [{"title": "E"}]
        tasks = [{"title": "T", "status": "pending"}]

        def to_prompt_text(self):
            return "ctx"

    async def _fake_load_memory_context(*args, **kwargs):
        return _MemCtx()

    async def _fake_embed_text(*args, **kwargs):
        return [0.1]

    class _Retrieved:
        content = "x"

    async def _fake_retrieve(*args, **kwargs):
        return [_Retrieved(), _Retrieved(), _Retrieved()]

    async def _fake_load_template_config(*args, **kwargs):
        return {}

    async def _fake_load_bound_template_blocks(*args, **kwargs):
        return [_make_prompt_block(role="user", content="{{chat.current_input}}")]

    async def _fake_resolve_sticker_markers(db, user_id, content):
        return content, []

    async def _fake_record_usage(*args, **kwargs):
        return None

    class _FakeTask:
        async def kiq(self, **kwargs):
            return None

    character = AICharacter()
    character.id = conversation.character_id
    character.memory_recall_enabled = True
    character.memory_write_enabled = True
    character.memory_recall_visible_in_chat = True
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalar_result(CONV_ID),
        _make_scalar_result(parent_message.id),
        _make_scalars_result([]),
        _make_scalars_result([parent_message]),
        _make_scalar_result(character),
    ])
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    from app.services.rag.query_rewriter import RewrittenQuery

    async def _fake_rewrite_query(*args, **kwargs):
        return RewrittenQuery(queries=["remember"], tables_hint=["characters", "events", "tasks"])

    async def _fake_load_recent_summaries(*args, **kwargs):
        return [{"summary": "S", "turn_start": 1, "turn_end": 5}]

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_memory_context", _fake_load_memory_context)
    monkeypatch.setattr(chat_module, "embed_text", _fake_embed_text)
    monkeypatch.setattr(chat_module, "retrieve", _fake_retrieve)
    monkeypatch.setattr(chat_module, "rewrite_query", _fake_rewrite_query)
    monkeypatch.setattr(chat_module, "load_recent_summaries", _fake_load_recent_summaries)

    import app.services.rag.embedding as embedding_module

    async def _fake_embed_texts(*args, **kwargs):
        return [[0.1]]

    monkeypatch.setattr(embedding_module, "embed_texts", _fake_embed_texts)

    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", _fake_record_usage)

    import types
    import sys

    fake_module = types.ModuleType("app.services.rag.writeback")
    fake_module.memory_writeback_task = _FakeTask()
    monkeypatch.setitem(sys.modules, "app.services.rag.writeback", fake_module)

    memory_trigger_payload = None
    async for payload in chat_module.stream_chat_response(
        mock_db,
        USER_ID,
        conversation,
        parent_message,
    ):
        if payload["event"] == "memory_trigger":
            memory_trigger_payload = json.loads(payload["data"])
            break

    assert memory_trigger_payload is not None
    assert memory_trigger_payload["tables_loaded"] is True
    assert set(memory_trigger_payload["loaded_tables"]) == {
        "world_anchor",
        "mental_state",
        "characters",
        "chat_summaries",
        "events",
        "tasks",
    }
    assert memory_trigger_payload["vector_hit_count"] == 3


@pytest.mark.asyncio
async def test_stream_chat_response_vector_retrieve_uses_recall_config(monkeypatch, mock_db):
    """Vector retrieval should honor per-character recall config."""
    from app.services import chat as chat_module

    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="remember")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="ok")

        adapter.stream = _stream
        return adapter

    class _MemCtx:
        world_anchor = None
        mental_state = None
        characters = []
        chat_summaries = []
        events = []
        tasks = []

        def to_prompt_text(self):
            return ""

    memory_context_kwargs: dict = {}

    async def _fake_load_memory_context(*args, **kwargs):
        memory_context_kwargs.update(kwargs)
        return _MemCtx()

    retrieve_kwargs: dict = {}

    async def _fake_retrieve(*args, **kwargs):
        retrieve_kwargs.update(kwargs)
        return []

    async def _fake_load_template_config(*args, **kwargs):
        return {}

    async def _fake_load_bound_template_blocks(*args, **kwargs):
        return [_make_prompt_block(role="user", content="{{chat.current_input}}")]

    async def _fake_resolve_sticker_markers(db, user_id, content):
        return content, []

    async def _fake_record_usage(*args, **kwargs):
        return None

    async def _fake_load_recent_summaries(*args, **kwargs):
        return []

    from app.services.rag.query_rewriter import RewrittenQuery

    async def _fake_rewrite_query(*args, **kwargs):
        return RewrittenQuery(queries=["remember"], tables_hint=["characters", "events", "tasks"])

    character = AICharacter()
    character.id = conversation.character_id
    character.memory_recall_enabled = True
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False
    character.memory_recall_config = {
        "chat_recall_k": 7,
        "vector_max_distance": 0.123,
        "characters_recall_k": 4,
        "events_recall_k": 7,
        "tasks_recall_k": 4,
    }

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalar_result(CONV_ID),
        _make_scalar_result(parent_message.id),
        _make_scalars_result([]),
        _make_scalars_result([parent_message]),
        _make_scalar_result(character),
    ])
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_memory_context", _fake_load_memory_context)
    monkeypatch.setattr(chat_module, "retrieve", _fake_retrieve)
    monkeypatch.setattr(chat_module, "rewrite_query", _fake_rewrite_query)
    monkeypatch.setattr(chat_module, "load_recent_summaries", _fake_load_recent_summaries)

    import app.services.rag.embedding as embedding_module

    async def _fake_embed_texts(*args, **kwargs):
        return [[0.1]]

    monkeypatch.setattr(embedding_module, "embed_texts", _fake_embed_texts)

    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", _fake_record_usage)

    async for _ in chat_module.stream_chat_response(
        mock_db,
        USER_ID,
        conversation,
        parent_message,
    ):
        pass

    assert retrieve_kwargs["top_k"] == 7
    assert retrieve_kwargs["max_distance"] == 0.123
    assert retrieve_kwargs["user_profile_id"] == conversation.user_profile_id
    assert memory_context_kwargs["recall_limits"] == {
        "characters": 4,
        "events": 7,
        "tasks": 4,
    }


@pytest.mark.asyncio
async def test_stream_chat_response_emits_memory_recall_progress_error_status(monkeypatch, mock_db):
    """Recall progress emits error statuses when non-fatal steps fail."""
    from app.services import chat as chat_module

    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="recall")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="hello")

        adapter.stream = _stream
        return adapter

    async def _fake_load_template_config(*args, **kwargs):
        return {}

    async def _fake_load_bound_template_blocks(*args, **kwargs):
        return [_make_prompt_block(role="user", content="{{chat.current_input}}")]

    async def _fake_record_usage(*args, **kwargs):
        return None

    async def _fake_resolve_sticker_markers(db, user_id, content):
        return content, []

    character = AICharacter()
    character.id = conversation.character_id
    character.memory_recall_enabled = True
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = True
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalar_result(CONV_ID),
        _make_scalar_result(parent_message.id),
        _make_scalars_result([]),
        _make_scalars_result([parent_message]),
        _make_scalar_result(character),
    ])
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    async def _raise_rewrite(*args, **kwargs):
        raise RuntimeError("rewrite failed")

    async def _raise_embed(*args, **kwargs):
        raise RuntimeError("embed failed")

    async def _raise_memory_context(*args, **kwargs):
        raise RuntimeError("memory context failed")

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", _fake_record_usage)
    monkeypatch.setattr(chat_module, "rewrite_query", _raise_rewrite)
    monkeypatch.setattr(chat_module, "load_memory_context", _raise_memory_context)

    import app.services.rag.embedding as embedding_module

    monkeypatch.setattr(embedding_module, "embed_texts", _raise_embed)

    events = []
    async for payload in chat_module.stream_chat_response(
        mock_db,
        USER_ID,
        conversation,
        parent_message,
    ):
        if payload["event"] == "memory_recall_progress":
            events.append(json.loads(payload["data"]))

    by_step = {event["step"]: event for event in events}
    assert by_step["query_rewrite"]["status"] == "error"
    assert by_step["embedding"]["status"] == "error"
    assert by_step["structured_retrieval"]["status"] == "error"
    assert by_step["done"]["status"] == "completed"


@pytest.mark.asyncio
async def test_stream_chat_response_emits_thinking_chunk_and_persists_thinking(monkeypatch, mock_db):
    """When thinking is enabled, SSE emits thinking_chunk and message stores thinking text."""
    from app.services import chat as chat_module

    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="think")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="thinking", text="step 1")
            yield LLMStreamEvent(type="content", text="final")
            yield LLMStreamEvent(
                type="usage",
                usage=UsageInfo(
                    provider="fake",
                    model="fake-model",
                    task_type=None,
                    prompt_tokens=12,
                    completion_tokens=6,
                    total_tokens=18,
                ),
            )

        adapter.stream = _stream
        return adapter

    async def _fake_load_template_config(*args, **kwargs):
        return {"enable_thinking": True}

    async def _fake_load_bound_template_blocks(*args, **kwargs):
        return [_make_prompt_block(role="user", content="{{chat.current_input}}")]

    async def _fake_resolve_sticker_markers(db, user_id, content):
        return content, []

    async def _fake_record_usage(*args, **kwargs):
        return None

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = False
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalar_result(CONV_ID),
        _make_scalar_result(parent_message.id),
        _make_scalars_result([]),
        _make_scalars_result([parent_message]),
        _make_scalar_result(character),
    ])
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", _fake_record_usage)

    events = []
    async for payload in chat_module.stream_chat_response(
        mock_db,
        USER_ID,
        conversation,
        parent_message,
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    thinking_events = [data for name, data in events if name == "thinking_chunk"]
    assert len(thinking_events) == 1
    assert thinking_events[0]["content"] == "step 1"

    token_usage_payload = next(data for name, data in events if name == "token_usage")
    assert token_usage_payload["prompt_tokens"] == 12
    assert token_usage_payload["completion_tokens"] == 6
    assert token_usage_payload["total_tokens"] == 18

    assistant_messages = [
        call.args[0]
        for call in mock_db.add.call_args_list
        if isinstance(call.args[0], chat_module.Message) and getattr(call.args[0], "role", None) == "assistant"
    ]
    assert assistant_messages
    assistant_msg = assistant_messages[0]
    assert assistant_msg.content == "final"
    assert assistant_msg.thinking == "step 1"
    assert assistant_msg.metadata_["_stream_lifecycle"] == "finalized"


@pytest.mark.asyncio
async def test_stream_chat_response_estimates_usage_when_stream_omits_usage(monkeypatch, mock_db):
    from app.services import chat as chat_module

    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="estimate")
    captured_usage: dict[str, UsageInfo] = {}

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"
        adapter.pricing = LLMRuntimePricing()

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="123456789012")

        adapter.stream = _stream
        return adapter

    async def _fake_load_template_config(*args, **kwargs):
        return {}

    async def _fake_load_bound_template_blocks(*args, **kwargs):
        return [_make_prompt_block(role="user", content="{{chat.current_input}}")]

    async def _fake_resolve_sticker_markers(db, user_id, content):
        return content, []

    async def _fake_record_usage(db, user_id, usage, **kwargs):
        captured_usage["usage"] = usage
        return None

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = False
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalar_result(CONV_ID),
        _make_scalar_result(parent_message.id),
        _make_scalars_result([]),
        _make_scalars_result([parent_message]),
        _make_scalar_result(character),
    ])
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", _fake_record_usage)

    events = []
    async for payload in chat_module.stream_chat_response(
        mock_db,
        USER_ID,
        conversation,
        parent_message,
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    token_usage_payload = next(data for name, data in events if name == "token_usage")
    assert token_usage_payload["completion_tokens"] == 3
    assert token_usage_payload["total_tokens"] == 3
    assert captured_usage["usage"].completion_tokens == 3
    assert captured_usage["usage"].total_tokens == 3


@pytest.mark.asyncio
async def test_stream_chat_response_uses_template_messages_without_history_injection(monkeypatch, mock_db):
    from app.services import chat as chat_module

    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    older_user = make_message(id=uuid.uuid4(), role="user", content="old user message")
    older_assistant = make_message(id=uuid.uuid4(), role="assistant", content="old assistant reply")
    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        role="user",
        content="current question",
    )

    captured: dict[str, list[LLMMessage]] = {}

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "openai"
        adapter.model = "gpt-4o"
        adapter.base_url = "https://api.openai.com/v1"

        async def _stream(messages, **kwargs):
            captured["messages"] = messages
            yield LLMStreamEvent(type="content", text="ok")

        adapter.stream = _stream
        return adapter

    async def _fake_load_template_config(*args, **kwargs):
        return {}

    async def _fake_load_bound_template_blocks(*args, **kwargs):
        return [
            _make_prompt_block(role="system", content="persona", order_no=0),
            _make_prompt_block(role="user", content="{{chat.current_input}}", order_no=1),
        ]

    async def _fake_resolve_sticker_markers(db, user_id, content):
        return content, []

    async def _fake_record_usage(*args, **kwargs):
        return None

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = False
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalar_result(CONV_ID),
        _make_scalar_result(parent_message.id),
        _make_scalars_result([]),
        _make_scalars_result([older_user, older_assistant, parent_message]),
        _make_scalar_result(character),
    ])
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", _fake_record_usage)

    events = []
    async for payload in chat_module.stream_chat_response(
        mock_db,
        USER_ID,
        conversation,
        parent_message,
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    assert "messages" in captured
    sent_messages = captured["messages"]
    assert [(m.role, m.content) for m in sent_messages] == [
        ("system", "persona"),
        ("user", "current question"),
    ]
    assert all("old user message" not in m.content for m in sent_messages)
    assert all("old assistant reply" not in m.content for m in sent_messages)

    prompt_inspect = next(data for event, data in events if event == "prompt_inspect")
    section_keys = [section["key"] for section in prompt_inspect["sections"]]
    assert "template_messages" in section_keys
    assert "chat_history" not in section_keys
    assert prompt_inspect["messages"][1]["content"] == "current question"
    assert prompt_inspect["model_info"]["base_url"] == "https://api.openai.com/v1"
    assert prompt_inspect["model_info"]["token_estimate_mode"] == "exact_local"
    expected_message_tokens = PromptTokenCountService.count_text(
        "current question",
        provider="openai",
        model="gpt-4o",
        base_url="https://api.openai.com/v1",
    ).count
    assert prompt_inspect["messages"][1]["token_estimate"] == expected_message_tokens
    template_section = next(
        section
        for section in prompt_inspect["sections"]
        if section["key"] == "template_messages"
    )
    expected_template_tokens = PromptTokenCountService.count_text(
        "[system] persona\n[user] current question",
        provider="openai",
        model="gpt-4o",
        base_url="https://api.openai.com/v1",
    ).count
    assert template_section["token_estimate"] == expected_template_tokens


@pytest.mark.asyncio
async def test_stream_chat_response_reports_openai_compat_token_metadata(monkeypatch, mock_db):
    from app.services import chat as chat_module

    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        role="user",
        content="这是一段中文文本，用来测试 token 估算是否偏差很大。",
    )

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "openai"
        adapter.model = "gpt-4o"
        adapter.base_url = "https://compat.example/v1"

        async def _stream(messages, **kwargs):
            yield LLMStreamEvent(type="content", text="ok")

        adapter.stream = _stream
        return adapter

    async def _fake_load_template_config(*args, **kwargs):
        return {}

    async def _fake_load_bound_template_blocks(*args, **kwargs):
        return [
            _make_prompt_block(role="system", content="persona", order_no=0),
            _make_prompt_block(role="user", content="{{chat.current_input}}", order_no=1),
        ]

    async def _fake_resolve_sticker_markers(db, user_id, content):
        return content, []

    async def _fake_record_usage(*args, **kwargs):
        return None

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = False
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalar_result(CONV_ID),
        _make_scalar_result(parent_message.id),
        _make_scalars_result([]),
        _make_scalars_result([parent_message]),
        _make_scalar_result(character),
    ])
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", _fake_record_usage)

    events = []
    async for payload in chat_module.stream_chat_response(
        mock_db,
        USER_ID,
        conversation,
        parent_message,
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    prompt_inspect = next(data for event, data in events if event == "prompt_inspect")
    assert prompt_inspect["model_info"]["base_url"] == "https://compat.example/v1"
    assert prompt_inspect["model_info"]["token_estimate_mode"] == "exact_local"
    assert prompt_inspect["model_info"]["token_estimate_source"] == "tiktoken_openai_compat"
    assert prompt_inspect["model_info"]["token_estimate_reason"] == "encoding:o200k_base_openai_compat"

    expected_message_tokens = PromptTokenCountService.count_text(
        parent_message.content,
        provider="openai",
        model="gpt-4o",
        base_url="https://compat.example/v1",
    ).count
    assert prompt_inspect["messages"][1]["token_estimate"] == expected_message_tokens


def test_format_related_memories_merges_chunk_context_into_chunk_order():
    from app.services.chat import _format_related_memories

    chunk_b = MagicMock(content="B 原文")
    chunk_g = MagicMock(content="G 原文")

    merged = _format_related_memories(
        [chunk_b, chunk_g],
        [
            {"summary": "A 摘要", "position": "before", "chunk_index": 0},
            {"summary": "C 摘要", "position": "after", "chunk_index": 0},
            {"summary": "F 摘要", "position": "before", "chunk_index": 1},
            {"summary": "H 摘要", "position": "after", "chunk_index": 1},
        ],
    )

    assert "[Context Summary] A 摘要" in merged
    assert "[Matched Chat] B 原文" in merged
    assert "[Context Summary] C 摘要" in merged
    assert merged.index("[Context Summary] A 摘要") < merged.index("[Matched Chat] B 原文")
    assert merged.index("[Matched Chat] B 原文") < merged.index("[Context Summary] C 摘要")
    assert merged.index("[Context Summary] F 摘要") < merged.index("[Matched Chat] G 原文")
    assert merged.index("[Matched Chat] G 原文") < merged.index("[Context Summary] H 摘要")


@pytest.mark.asyncio
async def test_stream_chat_response_errors_when_template_has_no_user_message(monkeypatch, mock_db):
    from app.services import chat as chat_module

    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, role="user", content="hello")

    stream_called = False

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            nonlocal stream_called
            stream_called = True
            yield LLMStreamEvent(type="content", text="should-not-run")

        adapter.stream = _stream
        return adapter

    async def _fake_load_template_config(*args, **kwargs):
        return {}

    async def _fake_load_bound_template_blocks(*args, **kwargs):
        return [
            _make_prompt_block(role="system", content="only system", order_no=0),
        ]

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = False
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalar_result(CONV_ID),
        _make_scalar_result(parent_message.id),
        _make_scalars_result([]),
        _make_scalars_result([parent_message]),
        _make_scalar_result(character),
    ])
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)

    events = []
    async for payload in chat_module.stream_chat_response(
        mock_db,
        USER_ID,
        conversation,
        parent_message,
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    event_names = [name for name, _ in events]
    assert event_names == ["message_start", "error", "done"]
    assert stream_called is False

    error_payload = next(data for event, data in events if event == "error")
    assert "at least one non-empty user message" in error_payload["error"]


@pytest.mark.asyncio
async def test_stream_chat_response_injects_sticker_context_into_chat_current_input(monkeypatch, mock_db):
    from app.services import chat as chat_module

    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        role="user",
        content="good morning",
        metadata_={"sticker_label": "Happy", "sticker_emotions": "joy"},
    )

    captured: dict[str, list[LLMMessage]] = {}

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(messages, **kwargs):
            captured["messages"] = messages
            yield LLMStreamEvent(type="content", text="ok")

        adapter.stream = _stream
        return adapter

    async def _fake_load_template_config(*args, **kwargs):
        return {}

    async def _fake_load_bound_template_blocks(*args, **kwargs):
        return [
            _make_prompt_block(role="user", content="{{chat.current_input}}", order_no=0),
        ]

    async def _fake_resolve_sticker_markers(db, user_id, content):
        return content, []

    async def _fake_record_usage(*args, **kwargs):
        return None

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = False
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalar_result(CONV_ID),
        _make_scalar_result(parent_message.id),
        _make_scalars_result([]),
        _make_scalars_result([parent_message]),
        _make_scalar_result(character),
    ])
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", _fake_record_usage)

    async for _ in chat_module.stream_chat_response(
        mock_db,
        USER_ID,
        conversation,
        parent_message,
    ):
        pass

    assert "messages" in captured
    assert len(captured["messages"]) == 1
    user_message = captured["messages"][0]
    assert user_message.role == "user"
    assert "[User sent sticker: Happy" in user_message.content
    assert "joy" in user_message.content
    assert "good morning" in user_message.content
