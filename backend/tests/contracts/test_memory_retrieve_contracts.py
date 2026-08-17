import json
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.dialects import postgresql

from app.services.rag.retriever import format_retrieved_context, retrieve
from tests.conftest import CHAR_ID, USER_ID

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
MEMORY_FIXTURE = json.loads((FIXTURES_DIR / "memory_retrieve_contracts.json").read_text())
DISTANCE_OPERATOR = MEMORY_FIXTURE["distance_operator"]


def _compile_sql(stmt) -> tuple[str, dict]:
    compiled = stmt.compile(dialect=postgresql.dialect())
    return str(compiled), compiled.params


def _assert_fragment_presence(sql: str, fragment: str, expected: bool) -> None:
    assert (fragment in sql) is expected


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
