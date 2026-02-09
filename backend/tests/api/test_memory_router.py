"""Tests for the memory router."""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tests.conftest import USER_ID, CHAR_ID


@pytest.mark.asyncio
async def test_list_memory_records(client, mock_db):
    """GET /api/v1/memory/{table}/{character_id} returns records."""
    with patch("app.routers.memory.list_records", new_callable=AsyncMock) as mock_list:
        mock_list.return_value = []

        resp = await client.get(f"/api/v1/memory/world_anchor/{CHAR_ID}")

        assert resp.status_code == 200
        assert resp.json() == []


@pytest.mark.asyncio
async def test_list_memory_records_invalid_table(client, mock_db):
    """GET /api/v1/memory/{invalid_table}/{character_id} returns 400."""
    resp = await client.get(f"/api/v1/memory/nonexistent_table/{CHAR_ID}")

    assert resp.status_code == 400
    assert "Invalid table" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_create_memory_record(client, mock_db):
    """POST /api/v1/memory/{table}/{character_id} creates a record."""
    from datetime import datetime, timezone

    mock_record = MagicMock()
    mock_record.id = uuid.uuid4()
    mock_record.user_id = USER_ID
    mock_record.character_id = CHAR_ID
    mock_record.content = {"mood": "happy"}
    mock_record.version = 1
    mock_record.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    mock_record.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    with patch("app.routers.memory.create_record", new_callable=AsyncMock) as mock_create:
        mock_create.return_value = mock_record

        resp = await client.post(
            f"/api/v1/memory/mental_state/{CHAR_ID}",
            json={"content": {"mood": "happy"}},
        )

        assert resp.status_code == 201


@pytest.mark.asyncio
async def test_update_memory_record_not_found(client, mock_db):
    """PATCH /api/v1/memory/{table}/{record_id} returns 404 if not found."""
    record_id = uuid.uuid4()

    with patch("app.routers.memory.user_update_record", new_callable=AsyncMock) as mock_update:
        mock_update.return_value = None

        resp = await client.patch(
            f"/api/v1/memory/world_anchor/{record_id}",
            json={"content": {"setting": "forest"}},
        )

        assert resp.status_code == 404
        assert resp.json()["detail"] == "Record not found"


@pytest.mark.asyncio
async def test_delete_memory_record(client, mock_db):
    """DELETE /api/v1/memory/{table}/{record_id} returns 204."""
    record_id = uuid.uuid4()

    with patch("app.routers.memory.delete_record", new_callable=AsyncMock) as mock_delete:
        mock_delete.return_value = True

        resp = await client.delete(f"/api/v1/memory/characters/{record_id}")

        assert resp.status_code == 204


@pytest.mark.asyncio
async def test_delete_memory_record_not_found(client, mock_db):
    """DELETE /api/v1/memory/{table}/{record_id} returns 404 if not found."""
    record_id = uuid.uuid4()

    with patch("app.routers.memory.delete_record", new_callable=AsyncMock) as mock_delete:
        mock_delete.return_value = False

        resp = await client.delete(f"/api/v1/memory/characters/{record_id}")

        assert resp.status_code == 404
        assert resp.json()["detail"] == "Record not found"
