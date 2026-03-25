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
PROMPT_INSPECT_FIXTURE = json.loads(
    (
        FIXTURES_DIR / "chat_prompt_inspect_openai_token_metadata_contracts.json"
    ).read_text()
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
    blocks = []
    for role, content, order_no in [
        ("system", "persona", 0),
        ("user", "{{chat.current_input}}", 1),
    ]:
        block = MagicMock()
        block.id = uuid.uuid4()
        block.role = role
        block.title = role.title()
        block.content = content
        block.enabled = True
        block.order_no = order_no
        blocks.append(block)
    return blocks


async def _fake_resolve_sticker_markers(db, user_id, content):
    return content, []


async def _fake_record_usage(*args, **kwargs):
    return None


def _assert_subset(actual, expected, *, path: str = "payload"):
    if isinstance(expected, dict):
        assert isinstance(actual, dict), f"{path} should be dict"
        for key, value in expected.items():
            assert key in actual, f"{path}.{key} should exist"
            _assert_subset(actual[key], value, path=f"{path}.{key}")
        return
    assert actual == expected, f"{path} expected {expected!r}, got {actual!r}"


def _event_payloads(events, event_name):
    return [payload for name, payload in events if name == event_name]


@pytest.mark.asyncio
async def test_chat_prompt_inspect_openai_token_metadata_contract(monkeypatch, mock_db):
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    older_user = make_message(id=uuid.uuid4(), role="user", content="old user message")
    older_assistant = make_message(
        id=uuid.uuid4(), role="assistant", content="old assistant reply"
    )
    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        role="user",
        content="current question",
    )

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "openai"
        adapter.model = "gpt-4o"
        adapter.base_url = "https://api.openai.com/v1"

        async def _stream(messages, **kwargs):
            yield LLMStreamEvent(type="content", text="ok")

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
            _make_scalars_result([older_user, older_assistant, parent_message]),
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
    monkeypatch.setattr(
        chat_module,
        "resolve_sticker_markers",
        _fake_resolve_sticker_markers,
    )
    monkeypatch.setattr(
        chat_module.RuntimeUsageService,
        "safe_record_usage",
        _fake_record_usage,
    )

    events = []
    async for payload in chat_module.stream_chat_response(
        mock_db, USER_ID, conversation, parent_message
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    prompt_inspect = _event_payloads(events, "prompt_inspect")[0]
    _assert_subset(
        prompt_inspect,
        PROMPT_INSPECT_FIXTURE["subset"],
        path="prompt_inspect",
    )

    sections_by_key = {section["key"]: section for section in prompt_inspect["sections"]}
    for item in PROMPT_INSPECT_FIXTURE["section_expectations"]:
        _assert_subset(
            sections_by_key[item["key"]],
            item["subset"],
            path=f"prompt_inspect.sections[{item['key']}]",
        )

    for item in PROMPT_INSPECT_FIXTURE["message_index_expectations"]:
        _assert_subset(
            prompt_inspect["messages"][item["index"]],
            item["subset"],
            path=f"prompt_inspect.messages[{item['index']}]",
        )
