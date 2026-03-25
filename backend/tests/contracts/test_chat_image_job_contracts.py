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
IMAGE_JOB_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_image_job_contracts.json").read_text()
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


def _make_character(character_id):
    character = AICharacter()
    character.id = character_id
    character.name = "Test Character"
    character.memory_recall_enabled = False
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = False
    return character


def _make_conversation():
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()
    return conversation


@pytest.mark.asyncio
async def test_chat_image_job_success_contract(monkeypatch, mock_db):
    conversation = _make_conversation()
    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="draw")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="Look image###(sunset)###")

        adapter.stream = _stream
        return adapter

    async def _fake_process_image_tags(db, user_id, message_id, conversation_id, content):
        job = MagicMock()
        job.id = uuid.uuid4()
        job.status = "pending"
        job.result = {"asset_id": "asset-1", "image_url": "/storage/asset-1.png"}
        return f"Look [generating_image:{job.id}]", [job]

    async def _fake_execute_image_job(db, job):
        completed = MagicMock()
        completed.id = job.id
        completed.status = "completed"
        completed.result = {"asset_id": "asset-1", "image_url": "/storage/asset-1.png"}
        return completed

    mock_db.execute = AsyncMock(
        side_effect=[
            _make_scalars_result([]),
            _make_scalars_result([parent_message]),
            _make_scalar_result(_make_character(conversation.character_id)),
        ]
    )
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", _fake_record_usage)
    monkeypatch.setattr(chat_module, "process_image_tags", _fake_process_image_tags)
    monkeypatch.setattr(chat_module, "execute_image_job", _fake_execute_image_job)

    events = []
    async for payload in chat_module.stream_chat_response(
        mock_db, USER_ID, conversation, parent_message
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    assert [name for name, _ in events] == IMAGE_JOB_FIXTURE["image_job_reply"]
    image_jobs = _event_payloads(events, "image_job")
    assert [payload["status"] for payload in image_jobs] == IMAGE_JOB_FIXTURE["image_job"]["statuses"]
    _assert_subset(
        image_jobs[-1],
        IMAGE_JOB_FIXTURE["image_job_success"]["subset"],
        path="image_job[completed]",
    )


@pytest.mark.asyncio
async def test_chat_image_job_failed_contract(monkeypatch, mock_db):
    conversation = _make_conversation()
    parent_message = make_message(id=uuid.uuid4(), conversation_id=CONV_ID, content="draw")

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="Look image###(storm)###")

        adapter.stream = _stream
        return adapter

    async def _fake_process_image_tags(db, user_id, message_id, conversation_id, content):
        job = MagicMock()
        job.id = uuid.uuid4()
        job.status = "pending"
        job.result = None
        return f"Look [generating_image:{job.id}]", [job]

    async def _fake_execute_image_job(db, job):
        raise RuntimeError("provider down")

    mock_db.execute = AsyncMock(
        side_effect=[
            _make_scalars_result([]),
            _make_scalars_result([parent_message]),
            _make_scalar_result(_make_character(conversation.character_id)),
        ]
    )
    mock_db.refresh = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.add = MagicMock()

    monkeypatch.setattr(chat_module.ModelPolicy, "resolve", _fake_resolve)
    monkeypatch.setattr(chat_module, "load_template_config", _fake_load_template_config)
    monkeypatch.setattr(chat_module, "load_bound_template_blocks", _fake_load_bound_template_blocks)
    monkeypatch.setattr(chat_module, "load_user_profile_context", _fake_load_user_profile_context)
    monkeypatch.setattr(chat_module, "resolve_sticker_markers", _fake_resolve_sticker_markers)
    monkeypatch.setattr(chat_module.RuntimeUsageService, "safe_record_usage", _fake_record_usage)
    monkeypatch.setattr(chat_module, "process_image_tags", _fake_process_image_tags)
    monkeypatch.setattr(chat_module, "execute_image_job", _fake_execute_image_job)

    events = []
    async for payload in chat_module.stream_chat_response(
        mock_db, USER_ID, conversation, parent_message
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    assert [name for name, _ in events] == IMAGE_JOB_FIXTURE["image_job_failed_reply"]
    image_jobs = _event_payloads(events, "image_job")
    assert [payload["status"] for payload in image_jobs] == IMAGE_JOB_FIXTURE["image_job_failed"]["statuses"]
    _assert_subset(
        image_jobs[-1],
        IMAGE_JOB_FIXTURE["image_job_failed"]["subset"],
        path="image_job[failed]",
    )
