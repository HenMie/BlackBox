import json
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.ai_character import AICharacter
from app.models.conversation import Conversation
from app.services import chat as chat_module
from app.services.llm.base import LLMStreamEvent
from tests.contracts.test_chat_sse_contracts import (
    _assert_subset,
    _event_payloads,
    _fake_load_bound_template_blocks,
    _fake_load_template_config,
    _fake_load_user_profile_context,
    _fake_record_usage,
    _fake_resolve_sticker_markers,
    _make_scalar_result,
    _make_scalars_result,
)
from tests.conftest import CONV_ID, USER_ID, make_message

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
BASIC_REPLY_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_basic_text_reply_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_chat_basic_text_reply_contract(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="hello")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="world")

        adapter.stream = _stream
        return adapter

    character = AICharacter()
    character.id = conversation.character_id
    character.memory_recall_enabled = False
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(side_effect=[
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
        mock_db, USER_ID, conversation, parent_message
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    assert [name for name, _ in events] == BASIC_REPLY_FIXTURE["basic_text_reply"]
    start_payload = _event_payloads(events, "message_start")[0]
    _assert_subset(start_payload, BASIC_REPLY_FIXTURE["message_start"]["subset"])
