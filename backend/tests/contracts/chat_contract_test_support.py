import json
import uuid
from unittest.mock import AsyncMock, MagicMock

from app.models.ai_character import AICharacter
from app.models.conversation import Conversation
from app.services import chat as chat_module
from app.services.llm.base import LLMStreamEvent, UsageInfo
from tests.conftest import CONV_ID, USER_ID, make_message


def make_scalar_result(value):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


def make_scalars_result(values):
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=values)))
    return result


async def fake_load_user_profile_context(*args, **kwargs):
    return {"username": "Tester", "persona": "", "signature": "", "birthday": ""}


async def fake_load_template_config(*args, **kwargs):
    return {}


async def fake_load_bound_template_blocks(*args, **kwargs):
    block = MagicMock()
    block.id = uuid.uuid4()
    block.role = "user"
    block.title = "User"
    block.content = "{{chat.current_input}}"
    block.enabled = True
    block.order_no = 0
    return [block]


async def fake_resolve_sticker_markers(db, user_id, content):
    return content, []


async def fake_record_usage(*args, **kwargs):
    return None


def assert_subset(actual, expected, *, path: str = "payload"):
    if isinstance(expected, dict):
        assert isinstance(actual, dict), f"{path} should be dict"
        for key, value in expected.items():
            assert key in actual, f"{path}.{key} should exist"
            assert_subset(actual[key], value, path=f"{path}.{key}")
        return
    assert actual == expected, f"{path} expected {expected!r}, got {actual!r}"


def event_payloads(events: list[tuple[str, dict]], event_name: str) -> list[dict]:
    return [data for name, data in events if name == event_name]


async def collect_prompt_inspect_openai_events(
    monkeypatch, mock_db
) -> list[tuple[str, dict]]:
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    older_user = make_message(
        id=uuid.uuid4(),
        role="user",
        content="old user message",
    )
    older_assistant = make_message(
        id=uuid.uuid4(),
        role="assistant",
        content="old assistant reply",
    )
    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        role="user",
        content="current question",
    )

    async def fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "openai"
        adapter.model = "gpt-4o"
        adapter.base_url = "https://api.openai.com/v1"

        async def stream(messages, **kwargs):
            yield LLMStreamEvent(type="content", text="ok")

        adapter.stream = stream
        return adapter

    async def prompt_inspect_bound_template_blocks(*args, **kwargs):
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

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = False
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(
        side_effect=[
            make_scalars_result([]),
            make_scalars_result([older_user, older_assistant, parent_message]),
            make_scalar_result(character),
        ]
    )
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", fake_load_template_config)
    monkeypatch.setattr(
        chat_module,
        "load_bound_template_blocks",
        prompt_inspect_bound_template_blocks,
    )
    monkeypatch.setattr(
        chat_module,
        "load_user_profile_context",
        fake_load_user_profile_context,
    )
    monkeypatch.setattr(
        chat_module,
        "resolve_sticker_markers",
        fake_resolve_sticker_markers,
    )
    monkeypatch.setattr(
        chat_module.RuntimeUsageService,
        "safe_record_usage",
        fake_record_usage,
    )

    events = []
    async for payload in chat_module.stream_chat_response(
        mock_db, USER_ID, conversation, parent_message
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    return events


async def collect_thinking_reply_events(monkeypatch, mock_db) -> list[tuple[str, dict]]:
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        content="think",
    )

    async def fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def stream(*args, **kwargs):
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

        adapter.stream = stream
        return adapter

    async def thinking_template_config(*args, **kwargs):
        return {"enable_thinking": True}

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = False
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False

    mock_db.execute = AsyncMock(
        side_effect=[
            make_scalars_result([]),
            make_scalars_result([parent_message]),
            make_scalar_result(character),
        ]
    )
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", thinking_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", fake_record_usage)

    events = []
    async for payload in chat_module.stream_chat_response(
        mock_db, USER_ID, conversation, parent_message
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    return events


async def collect_multi_content_reply_events(
    monkeypatch, mock_db
) -> list[tuple[str, dict]]:
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        content="hello",
    )

    async def fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="hello ")
            yield LLMStreamEvent(type="content", text="world")

        adapter.stream = stream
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
            make_scalars_result([]),
            make_scalars_result([parent_message]),
            make_scalar_result(character),
        ]
    )
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", fake_load_template_config)
    monkeypatch.setattr(
        chat_module,
        "load_bound_template_blocks",
        fake_load_bound_template_blocks,
    )
    monkeypatch.setattr(
        chat_module,
        "load_user_profile_context",
        fake_load_user_profile_context,
    )
    monkeypatch.setattr(
        chat_module,
        "resolve_sticker_markers",
        fake_resolve_sticker_markers,
    )
    monkeypatch.setattr(
        chat_module.RuntimeUsageService,
        "safe_record_usage",
        fake_record_usage,
    )

    events = []
    async for payload in chat_module.stream_chat_response(
        mock_db, USER_ID, conversation, parent_message
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    return events
