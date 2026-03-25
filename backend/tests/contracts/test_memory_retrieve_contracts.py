import json
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services.rag.retriever import format_retrieved_context, retrieve
from tests.conftest import CHAR_ID, USER_ID

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
MEMORY_FIXTURE = json.loads((FIXTURES_DIR / "memory_retrieve_contracts.json").read_text())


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
    stmt_sql = str(stmt)
    params = stmt.compile().params

    assert "chat_memory_vectors.user_id" in stmt_sql
    assert "chat_memory_vectors.character_id" in stmt_sql
    assert case["top_k"] in params.values()

    if case["max_distance"] < 1.0:
        assert "cosine_distance" in stmt_sql
        assert case["max_distance"] in params.values()
    if case["source_type"] is not None:
        assert "chat_memory_vectors.source_type" in stmt_sql
        assert case["source_type"] in params.values()
    if case["requires_user_profile_filter"]:
        assert "chat_memory_vectors.user_profile_id" in stmt_sql


@pytest.mark.asyncio
async def test_format_retrieved_context_contract_prefix():
    chunk_a = MagicMock(content="alpha")
    chunk_b = MagicMock(content="beta")

    text = format_retrieved_context([chunk_a, chunk_b])

    expected_prefix = MEMORY_FIXTURE["format_prefix"]
    assert text.splitlines() == [f"{expected_prefix}alpha", f"{expected_prefix}beta"]
