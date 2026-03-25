import json
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.dialects import postgresql

from app.services.llm.base import LLMStreamEvent
from app.services.rag.retriever import format_retrieved_context, retrieve
from tests.conftest import (
    CHAR_ID,
    USER_ID,
    make_character,
    make_conversation,
    make_message,
)

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
MEMORY_FIXTURE = json.loads((FIXTURES_DIR / "memory_retrieve_contracts.json").read_text())
DISTANCE_OPERATOR = MEMORY_FIXTURE["distance_operator"]
CHAT_RECALL_MAPPING = MEMORY_FIXTURE["chat_recall_mapping"]


def _compile_sql(stmt) -> tuple[str, dict]:
    compiled = stmt.compile(dialect=postgresql.dialect())
    return str(compiled), compiled.params


def _assert_fragment_presence(sql: str, fragment: str, expected: bool) -> None:
    assert (fragment in sql) is expected


def _make_scalar_result(value):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


def _make_scalars_result(values):
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=values)))
    return result


def _make_prompt_block(*, role: str, content: str, order_no: int = 0):
    block = MagicMock()
    block.id = uuid.uuid4()
    block.role = role
    block.title = "Block"
    block.content = content
    block.enabled = True
    block.order_no = order_no
    return block


async def _fake_load_user_profile_context(*args, **kwargs):
    return {"username": "Tester", "persona": "", "signature": "", "birthday": ""}


@pytest.mark.asyncio
@pytest.mark.parametrize("case", MEMORY_FIXTURE["cases"], ids=lambda case: case["name"])
async def test_retrieve_query_contract(case, mock_db):
    scalars = MagicMock()
    scalars.all.return_value = []
    mock_db.execute = AsyncMock(return_value=MagicMock(scalars=MagicMock(return_value=scalars)))

    await retrieve(
        mock_db,
        USER_ID,
        CHAR_ID,
        [0.1, 0.2, 0.3],
        top_k=case["top_k"],
        max_distance=case["max_distance"],
        source_type=case["source_type"],
        user_profile_id=(uuid.uuid4() if case["requires_user_profile_filter"] else None),
    )

    stmt = mock_db.execute.await_args.args[0]
    stmt_sql, params = _compile_sql(stmt)

    for filter_name in MEMORY_FIXTURE["required_filters"]:
        assert f"chat_memory_vectors.{filter_name}" in stmt_sql

    assert case["expects_limit"] in params.values()
    assert "LIMIT %(" in stmt_sql

    order_by_fragment = (
        f"ORDER BY chat_memory_vectors.embedding {DISTANCE_OPERATOR} %("
    )
    _assert_fragment_presence(
        stmt_sql,
        order_by_fragment,
        case["expects_order_by_distance"],
    )

    distance_filter_fragment = (
        f"AND (chat_memory_vectors.embedding {DISTANCE_OPERATOR} %("
    )
    _assert_fragment_presence(
        stmt_sql,
        distance_filter_fragment,
        case["expects_distance_filter"],
    )
    if case["expects_distance_filter"]:
        assert case["max_distance"] in params.values()

    source_type_filter_fragment = "AND chat_memory_vectors.source_type = %("
    _assert_fragment_presence(
        stmt_sql,
        source_type_filter_fragment,
        case["expects_source_type_filter"],
    )
    if case["expects_source_type_filter"]:
        assert case["source_type"] in params.values()

    user_profile_filter_fragment = "AND chat_memory_vectors.user_profile_id = %("
    _assert_fragment_presence(
        stmt_sql,
        user_profile_filter_fragment,
        case["expects_user_profile_filter"],
    )


@pytest.mark.asyncio
async def test_format_retrieved_context_contract_prefix():
    chunk_a = MagicMock(content="alpha")
    chunk_b = MagicMock(content="beta")

    text = format_retrieved_context([chunk_a, chunk_b])

    expected_prefix = MEMORY_FIXTURE["format_prefix"]
    assert text.splitlines() == [f"{expected_prefix}alpha", f"{expected_prefix}beta"]


@pytest.mark.asyncio
async def test_stream_chat_response_recall_config_mapping_contract(monkeypatch, mock_db):
    from app.services import chat as chat_module
    import app.services.rag.embedding as embedding_module
    from app.services.rag.query_rewriter import RewrittenQuery

    mapping_case = CHAT_RECALL_MAPPING["case"]
    expected_retrieve = mapping_case["expected_retrieve"]
    conversation = make_conversation(
        character_id=uuid.uuid4(),
        user_profile_id=(uuid.uuid4() if mapping_case["conversation_has_user_profile_id"] else None),
    )
    parent_message = make_message(
        id=uuid.uuid4(),
        conversation_id=conversation.id,
        content="remember",
    )
    character = make_character(
        id=conversation.character_id,
        memory_write_enabled=False,
        memory_recall_visible_in_chat=False,
        memory_write_visible_in_chat=False,
        memory_recall_config=mapping_case["recall_config"],
    )

    memory_context_kwargs: dict = {}

    class _MemCtx:
        world_anchor = None
        mental_state = None
        characters = []
        chat_summaries = []
        events = []
        tasks = []

        def to_prompt_text(self):
            return ""

    async def _fake_load_memory_context(*args, **kwargs):
        memory_context_kwargs.update(kwargs)
        return _MemCtx()

    retrieve_kwargs: dict = {}

    async def _fake_retrieve(*args, **kwargs):
        retrieve_kwargs.update(kwargs)
        return []

    async def _fake_resolve(db, user_id, task_type):
        adapter = MagicMock()
        adapter.provider = "fake"
        adapter.model = "fake-model"

        async def _stream(*args, **kwargs):
            yield LLMStreamEvent(type="content", text="ok")

        adapter.stream = _stream
        return adapter

    async def _fake_rewrite_query(*args, **kwargs):
        return RewrittenQuery(
            queries=["remember"],
            tables_hint=CHAT_RECALL_MAPPING["structured_limit_keys"],
        )

    async def _fake_embed_texts(*args, **kwargs):
        return [[0.1]]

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

    mock_db.execute = AsyncMock(side_effect=[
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

    assert retrieve_kwargs["top_k"] == expected_retrieve["top_k"]
    assert retrieve_kwargs["max_distance"] == expected_retrieve["max_distance"]
    assert retrieve_kwargs["source_type"] == expected_retrieve["source_type"]
    assert retrieve_kwargs["user_profile_id"] == conversation.user_profile_id
    assert memory_context_kwargs["recall_limits"] == mapping_case["expected_structured_limits"]
    assert (
        memory_context_kwargs["max_distance"]
        == mapping_case["expected_structured_max_distance"]
    )
