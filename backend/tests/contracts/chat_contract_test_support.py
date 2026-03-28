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


async def collect_error_payload_events(
    monkeypatch, mock_db
) -> tuple[list[tuple[str, dict]], bool]:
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

    async def fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def stream(*args, **kwargs):
            nonlocal stream_called
            stream_called = True
            yield LLMStreamEvent(type="content", text="should-not-run")

        adapter.stream = stream
        return adapter

    async def error_only_bound_template_blocks(*args, **kwargs):
        block = MagicMock()
        block.id = uuid.uuid4()
        block.role = "system"
        block.title = "System"
        block.content = "only system"
        block.enabled = True
        block.order_no = 0
        return [block]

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
        error_only_bound_template_blocks,
    )
    monkeypatch.setattr(
        chat_module,
        "load_user_profile_context",
        fake_load_user_profile_context,
    )

    events = []
    async for payload in chat_module.stream_chat_response(
        mock_db, USER_ID, conversation, parent_message
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    return events, stream_called


async def collect_message_start_regeneration_events(
    monkeypatch,
    mock_db,
    *,
    regen_group_id,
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
            yield LLMStreamEvent(type="content", text="world")

        adapter.stream = stream
        return adapter

    character = AICharacter()
    character.id = conversation.character_id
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
        mock_db,
        USER_ID,
        conversation,
        parent_message,
        regen_group_id=regen_group_id,
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    return events


async def collect_table_edit_suggestion_events(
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
        content="edit",
    )

    async def fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def stream(*args, **kwargs):
            yield LLMStreamEvent(
                type="content",
                text='Done<tableEdit>{"instructions":[{"op":"insert_row","table":"events","values":{"title":"Tea"}}]}</tableEdit>',
            )

        adapter.stream = stream
        return adapter

    character = AICharacter()
    character.id = conversation.character_id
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


async def collect_memory_update_events(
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
        content="remember me",
    )

    async def fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="hello")

        adapter.stream = stream
        return adapter

    character = AICharacter()
    character.id = conversation.character_id
    character.memory_recall_enabled = True
    character.memory_write_enabled = True
    character.memory_recall_visible_in_chat = False
    character.memory_write_visible_in_chat = True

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
    monkeypatch.setattr("app.taskiq_broker.broker", mock_broker)
    monkeypatch.setattr("redis.asyncio.Redis", mock_redis_cls)

    events = []
    async for payload in chat_module.stream_chat_response(
        mock_db, USER_ID, conversation, parent_message
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    return events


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


async def collect_visible_memory_trigger_events(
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
        role="user",
        content="remember",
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

    async def visible_memory_bound_template_blocks(*args, **kwargs):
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

    class MemCtx:
        world_anchor = {"anchor": "yes"}
        world_anchor_life_track = None
        mental_state = {"mood": "ok"}
        characters = [{"name": "Alice"}, {"name": "Bob"}]
        events = [{"title": "Tea"}]
        tasks = [{"title": "Task", "status": "pending"}]

        def to_prompt_text(self):
            return "structured context"

    class Retrieved:
        def __init__(self, content):
            self.content = content

    async def fake_load_memory_context(*args, **kwargs):
        return MemCtx()

    async def fake_retrieve(*args, **kwargs):
        return [Retrieved("chunk 1"), Retrieved("chunk 2"), Retrieved("chunk 3")]

    async def fake_load_summaries_for_vector_hits(*args, **kwargs):
        return [
            {"chunk_index": 0, "position": "before", "summary": "before context"},
            {"chunk_index": 1, "position": "after", "summary": "after context"},
        ]

    async def fake_load_recent_summaries(*args, **kwargs):
        return [
            {"summary": "recent one", "turn_start": 1, "turn_end": 2},
            {"summary": "recent two", "turn_start": 3, "turn_end": 4},
        ]

    from app.services.rag.query_rewriter import RewrittenQuery
    import app.services.rag.embedding as embedding_module
    import app.services.rag.reranker as reranker_module

    async def fake_rewrite_query(*args, **kwargs):
        return RewrittenQuery(
            queries=["remember"],
            tables_hint=["characters", "events", "tasks"],
        )

    async def fake_embed_texts(*args, **kwargs):
        return [[0.1, 0.2], [0.3, 0.4]]

    async def fake_rerank_structured_candidates(
        db,
        user_id,
        character_id,
        query,
        candidates,
        *,
        keep_by_source,
    ):
        return candidates

    async def fake_rerank_chat_candidates(
        db,
        user_id,
        character_id,
        query,
        candidates,
        *,
        keep_k,
    ):
        return candidates

    monkeypatch.setattr(embedding_module, "embed_texts", fake_embed_texts)
    monkeypatch.setattr(
        reranker_module,
        "rerank_structured_candidates",
        fake_rerank_structured_candidates,
    )
    monkeypatch.setattr(
        reranker_module,
        "rerank_chat_candidates",
        fake_rerank_chat_candidates,
    )

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = True
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = True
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
    monkeypatch.setattr(chat_module, "load_memory_context", fake_load_memory_context)
    monkeypatch.setattr(chat_module, "retrieve", fake_retrieve)
    monkeypatch.setattr(
        chat_module,
        "load_summaries_for_vector_hits",
        fake_load_summaries_for_vector_hits,
    )
    monkeypatch.setattr(chat_module, "load_recent_summaries", fake_load_recent_summaries)
    monkeypatch.setattr(chat_module, "rewrite_query", fake_rewrite_query)
    monkeypatch.setattr(chat_module, "load_template_config", fake_load_template_config)
    monkeypatch.setattr(
        chat_module,
        "load_bound_template_blocks",
        visible_memory_bound_template_blocks,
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


async def collect_visible_memory_recall_progress_error_events(
    monkeypatch, mock_db
) -> list[dict]:
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        role="user",
        content="recall",
    )

    async def fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "openai"
        adapter.model = "gpt-4o"
        adapter.base_url = "https://api.openai.com/v1"

        async def stream(messages, **kwargs):
            yield LLMStreamEvent(type="content", text="hello")

        adapter.stream = stream
        return adapter

    async def visible_memory_bound_template_blocks(*args, **kwargs):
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

    async def fake_raise_rewrite(*args, **kwargs):
        raise RuntimeError("rewrite exploded")

    async def fake_raise_memory_context(*args, **kwargs):
        raise RuntimeError("memory context exploded")

    import app.services.rag.embedding as embedding_module

    async def fake_raise_embed(*args, **kwargs):
        raise RuntimeError("embedding exploded")

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = True
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = True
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
        visible_memory_bound_template_blocks,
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
    monkeypatch.setattr(chat_module, "rewrite_query", fake_raise_rewrite)
    monkeypatch.setattr(chat_module, "load_memory_context", fake_raise_memory_context)
    monkeypatch.setattr(embedding_module, "embed_texts", fake_raise_embed)

    recall_events = []
    async for payload in chat_module.stream_chat_response(
        mock_db, USER_ID, conversation, parent_message
    ):
        if payload["event"] == "memory_recall_progress":
            recall_events.append(json.loads(payload["data"]))

    return recall_events


async def collect_visible_memory_recall_progress_success_events(
    monkeypatch, mock_db
) -> list[dict]:
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        role="user",
        content="recall",
    )

    async def fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "openai"
        adapter.model = "gpt-4o"
        adapter.base_url = "https://api.openai.com/v1"

        async def stream(messages, **kwargs):
            yield LLMStreamEvent(type="content", text="hello")

        adapter.stream = stream
        return adapter

    async def visible_memory_bound_template_blocks(*args, **kwargs):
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

    class MemCtx:
        world_anchor = {"anchor": "yes"}
        world_anchor_life_track = None
        mental_state = {"mood": "ok"}
        characters = [{"name": "Alice"}, {"name": "Bob"}]
        events = [{"title": "Tea"}]
        tasks = [{"title": "Task", "status": "pending"}]

        def to_prompt_text(self):
            return "structured context"

    class Retrieved:
        def __init__(self, content):
            self.content = content

    async def fake_load_memory_context(*args, **kwargs):
        return MemCtx()

    async def fake_retrieve(*args, **kwargs):
        return [Retrieved("chunk 1"), Retrieved("chunk 2"), Retrieved("chunk 3")]

    async def fake_load_summaries_for_vector_hits(*args, **kwargs):
        return [
            {"chunk_index": 0, "position": "before", "summary": "before context"},
            {"chunk_index": 1, "position": "after", "summary": "after context"},
        ]

    async def fake_load_recent_summaries(*args, **kwargs):
        return [
            {"summary": "recent one", "turn_start": 1, "turn_end": 2},
            {"summary": "recent two", "turn_start": 3, "turn_end": 4},
        ]

    from app.services.rag.query_rewriter import RewrittenQuery
    import app.services.rag.embedding as embedding_module
    import app.services.rag.reranker as reranker_module

    async def fake_rewrite_query(*args, **kwargs):
        return RewrittenQuery(
            queries=["recall rewritten"],
            tables_hint=["characters", "events", "tasks"],
        )

    async def fake_embed_texts(*args, **kwargs):
        return [[0.1, 0.2], [0.3, 0.4]]

    async def fake_rerank_structured_candidates(
        db,
        user_id,
        character_id,
        query,
        candidates,
        *,
        keep_by_source,
    ):
        return candidates

    async def fake_rerank_chat_candidates(
        db,
        user_id,
        character_id,
        query,
        candidates,
        *,
        keep_k,
    ):
        return candidates

    monkeypatch.setattr(embedding_module, "embed_texts", fake_embed_texts)
    monkeypatch.setattr(
        reranker_module,
        "rerank_structured_candidates",
        fake_rerank_structured_candidates,
    )
    monkeypatch.setattr(
        reranker_module,
        "rerank_chat_candidates",
        fake_rerank_chat_candidates,
    )

    character = AICharacter()
    character.id = conversation.character_id
    character.name = "Test Character"
    character.memory_recall_enabled = True
    character.memory_write_enabled = False
    character.memory_recall_visible_in_chat = True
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
    monkeypatch.setattr(chat_module, "load_memory_context", fake_load_memory_context)
    monkeypatch.setattr(chat_module, "retrieve", fake_retrieve)
    monkeypatch.setattr(
        chat_module,
        "load_summaries_for_vector_hits",
        fake_load_summaries_for_vector_hits,
    )
    monkeypatch.setattr(chat_module, "load_recent_summaries", fake_load_recent_summaries)
    monkeypatch.setattr(chat_module, "rewrite_query", fake_rewrite_query)
    monkeypatch.setattr(chat_module, "load_template_config", fake_load_template_config)
    monkeypatch.setattr(
        chat_module,
        "load_bound_template_blocks",
        visible_memory_bound_template_blocks,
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

    recall_events = []
    async for payload in chat_module.stream_chat_response(
        mock_db, USER_ID, conversation, parent_message
    ):
        if payload["event"] == "memory_recall_progress":
            recall_events.append(json.loads(payload["data"]))

    return recall_events


async def collect_token_usage_exact_provider_events(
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

    async def exact_provider_template_config(*args, **kwargs):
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
    monkeypatch.setattr(
        chat_module,
        "load_template_config",
        exact_provider_template_config,
    )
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


async def collect_token_usage_estimated_fallback_events(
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
        content="estimate",
    )

    async def fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"
        adapter.pricing = MagicMock()

        async def stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="123456789012")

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


async def _collect_image_job_events(
    monkeypatch,
    mock_db,
    *,
    image_prompt: str,
    initial_result: dict | None,
    execute_image_job_impl,
) -> list[tuple[str, dict]]:
    conversation = Conversation()
    conversation.id = CONV_ID
    conversation.user_id = USER_ID
    conversation.character_id = uuid.uuid4()
    conversation.user_profile_id = uuid.uuid4()

    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=CONV_ID,
        content="draw",
    )

    async def fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def stream(*args, **kwargs):
            yield LLMStreamEvent(
                type="content",
                text=f"Look image###({image_prompt})###",
            )

        adapter.stream = stream
        return adapter

    async def fake_process_image_tags(db, user_id, message_id, conversation_id, content):
        job = MagicMock()
        job.id = uuid.uuid4()
        job.status = "pending"
        job.result = initial_result
        return f"Look [generating_image:{job.id}]", [job]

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
    monkeypatch.setattr(chat_module, "process_image_tags", fake_process_image_tags)
    monkeypatch.setattr(chat_module, "execute_image_job", execute_image_job_impl)

    events = []
    async for payload in chat_module.stream_chat_response(
        mock_db, USER_ID, conversation, parent_message
    ):
        events.append((payload["event"], json.loads(payload["data"])))

    return events


async def collect_image_job_success_events(
    monkeypatch, mock_db
) -> list[tuple[str, dict]]:
    success_result = {
        "media_asset_id": "00000000-0000-0000-0000-000000000123",
        "url": "/v1/media/00000000-0000-0000-0000-000000000123",
    }

    async def fake_execute_image_job(db, job):
        completed = MagicMock()
        completed.id = job.id
        completed.status = "completed"
        completed.result = success_result
        return completed

    return await _collect_image_job_events(
        monkeypatch,
        mock_db,
        image_prompt="sunset",
        initial_result=success_result,
        execute_image_job_impl=fake_execute_image_job,
    )


async def collect_image_job_failed_events(
    monkeypatch, mock_db
) -> list[tuple[str, dict]]:
    async def fake_execute_image_job(db, job):
        raise RuntimeError("provider down")

    return await _collect_image_job_events(
        monkeypatch,
        mock_db,
        image_prompt="storm",
        initial_result=None,
        execute_image_job_impl=fake_execute_image_job,
    )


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
