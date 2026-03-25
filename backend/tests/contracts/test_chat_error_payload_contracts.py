import json
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.ai_character import AICharacter
from app.models.conversation import Conversation
from app.services import chat as chat_module
from app.services.llm.base import LLMStreamEvent
from tests.conftest import CONV_ID, USER_ID, make_message

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
ERROR_PAYLOAD_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_error_payload_contracts.json").read_text()
)


def _make_scalar_result(value):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


def _make_scalars_result(values):
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=values)))
    return result


async def _fake_load_user_profile_context(*args, **kwargs):
    return {"username": "Tester", "persona": "", "signature": "", "birthday": ""}


async def _fake_load_template_config(*args, **kwargs):
    return {}


async def _fake_load_bound_template_blocks(*args, **kwargs):
    block = MagicMock()
    block.id = uuid.uuid4()
    block.role = "system"
    block.title = "System"
    block.content = "only system"
    block.enabled = True
    block.order_no = 0
    return [block]


def _event_payloads(events: list[tuple[str, dict]], event_name: str) -> list[dict]:
    return [payload for name, payload in events if name == event_name]


@pytest.mark.asyncio
async def test_chat_error_payload_contract(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        role="user",
        content="hello",
    )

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

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = False
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(
        side_effect=[
            _make_scalars_result([]),
            _make_scalars_result([parent_message]),
            _make_scalar_result(character),
        ]
    )
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(
        chat_module,
        "load_bound_template_blocks",
        _fake_load_bound_template_blocks,
    )
    monkeypatch.setattr(
        chat_module,
        "load_user_profile_context",
        _fake_load_user_profile_context,
    )

    events = []
    async for payload in chat_module.stream_chat_response(
        mock_db, USER_ID, conversation, parent_message
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    assert [name for name, _ in events] == ERROR_PAYLOAD_FIXTURE["error_reply"]
    assert stream_called is False
    error_payload = _event_payloads(events, "error")[0]
    assert (
        ERROR_PAYLOAD_FIXTURE["error_payload"]["error_contains"]
        in error_payload["error"]
    )
