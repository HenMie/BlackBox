import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.services import embedding as embedding_module
from app.services.rust_candidate_write import CandidateWriteClientError


def _make_scalar_one_or_none_result(value):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


@pytest.mark.asyncio
async def test_validate_and_lock_embedding_dim_missing_character_keeps_legacy_detail_when_candidate_write_disabled(
    monkeypatch,
    mock_db,
):
    mock_db.execute = AsyncMock(return_value=_make_scalar_one_or_none_result(None))
    monkeypatch.setattr(embedding_module, "_candidate_write_enabled", lambda: False)

    with pytest.raises(HTTPException) as exc_info:
        await embedding_module.validate_and_lock_embedding_dim(
            mock_db,
            uuid.uuid4(),
            embedding_dim=1536,
            embedding_model="text-embedding-3-small",
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Ai Character not found"


@pytest.mark.asyncio
async def test_validate_and_lock_embedding_dim_missing_character_uses_rust_detail_when_candidate_write_enabled(
    monkeypatch,
    mock_db,
):
    mock_db.execute = AsyncMock(return_value=_make_scalar_one_or_none_result(None))
    monkeypatch.setattr(embedding_module, "_candidate_write_enabled", lambda: True)
    materialize = AsyncMock(return_value="Ai Character not found")
    monkeypatch.setattr(
        embedding_module,
        "_materialize_character_not_found_detail",
        materialize,
    )

    with pytest.raises(HTTPException) as exc_info:
        await embedding_module.validate_and_lock_embedding_dim(
            mock_db,
            uuid.uuid4(),
            embedding_dim=1536,
            embedding_model="text-embedding-3-small",
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "Ai Character not found"
    materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_validate_and_lock_embedding_dim_missing_character_rejects_invalid_rust_payload(
    monkeypatch,
    mock_db,
):
    mock_db.execute = AsyncMock(return_value=_make_scalar_one_or_none_result(None))
    monkeypatch.setattr(embedding_module, "_candidate_write_enabled", lambda: True)
    monkeypatch.setattr(
        embedding_module,
        "_materialize_character_not_found_detail",
        AsyncMock(side_effect=CandidateWriteClientError("Rust character not-found response validation failed")),
    )

    with pytest.raises(
        CandidateWriteClientError,
        match="Rust character not-found response validation failed",
    ):
        await embedding_module.validate_and_lock_embedding_dim(
            mock_db,
            uuid.uuid4(),
            embedding_dim=1536,
            embedding_model="text-embedding-3-small",
        )
