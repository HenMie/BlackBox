"""Tests for memory rebuild API endpoints."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tests.conftest import USER_ID, CHAR_ID

JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000010")


@pytest.mark.asyncio
async def test_get_rebuild_estimate(client, mock_db):
    """GET /api/v1/memory/rebuild/{character_id}/estimate returns 200 with estimate."""
    estimate = {
        "conversation_count": 5,
        "message_count": 120,
        "context_depth": 3,
        "update_frequency": 1,
        "table_fill_batches": 56,
    }

    with (
        patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get,
        patch(
            "app.services.memory_rebuild.get_rebuild_estimate",
            new_callable=AsyncMock,
        ) as mock_estimate,
    ):
        mock_get.return_value = MagicMock()
        mock_estimate.return_value = estimate

        resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/estimate")

    assert resp.status_code == 200
    data = resp.json()
    assert data["conversation_count"] == 5
    assert data["message_count"] == 120


@pytest.mark.asyncio
async def test_start_rebuild_creates_job(client, mock_db):
    """POST /api/v1/memory/rebuild/{character_id} returns 201 with job info."""
    # SELECT FOR UPDATE returns no existing active job
    select_result = MagicMock()
    select_result.scalar_one_or_none.return_value = None
    mock_db.execute = AsyncMock(return_value=select_result)

    # Set job.id on refresh (SQLAlchemy default not applied without real session)
    async def _set_id(obj):
        obj.id = JOB_ID

    mock_db.refresh = AsyncMock(side_effect=_set_id)

    mock_redis_instance = AsyncMock()

    with (
        patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get,
        patch("redis.asyncio.Redis", return_value=mock_redis_instance),
    ):
        mock_get.return_value = MagicMock()

        resp = await client.post(
            f"/api/v1/memory/rebuild/{CHAR_ID}",
            json={"mode": "vectors"},
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["job_id"] == str(JOB_ID)
    assert data["status"] == "pending"
    assert data["mode"] == "vectors"


@pytest.mark.asyncio
async def test_start_rebuild_conflict(client, mock_db):
    """POST /api/v1/memory/rebuild/{character_id} returns 409 when active job exists."""
    existing_job = MagicMock()
    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = existing_job
    mock_db.execute = AsyncMock(return_value=result_mock)

    with patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = MagicMock()

        resp = await client.post(
            f"/api/v1/memory/rebuild/{CHAR_ID}",
            json={"mode": "vectors"},
        )

    assert resp.status_code == 409
    assert "already active" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_get_rebuild_status(client, mock_db):
    """GET /api/v1/memory/rebuild/{character_id}/status/{job_id} returns job status."""
    job = MagicMock()
    job.id = JOB_ID
    job.status = "running"
    job.payload = {"mode": "vectors", "character_id": str(CHAR_ID)}
    job.result = {"stage": "vectorizing", "processed": 3, "total": 10}
    job.error_message = None
    job.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    job.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = job
    mock_db.execute = AsyncMock(return_value=result_mock)

    resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/status/{JOB_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["job_id"] == str(JOB_ID)
    assert data["status"] == "running"
    assert data["mode"] == "vectors"
    assert data["progress"]["stage"] == "vectorizing"
    assert data["progress"]["processed"] == 3


@pytest.mark.asyncio
async def test_get_rebuild_status_not_found(client, mock_db):
    """GET /api/v1/memory/rebuild/{character_id}/status/{job_id} returns 404."""
    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = None
    mock_db.execute = AsyncMock(return_value=result_mock)

    job_id = uuid.uuid4()
    resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/status/{job_id}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Job not found"


@pytest.mark.asyncio
async def test_cancel_rebuild(client, mock_db):
    """POST /api/v1/memory/rebuild/{character_id}/cancel/{job_id} returns 200."""
    job = MagicMock()
    job.id = JOB_ID
    job.status = "running"
    job.payload = {"character_id": str(CHAR_ID), "mode": "vectors"}

    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = job
    mock_db.execute = AsyncMock(return_value=result_mock)

    resp = await client.post(f"/api/v1/memory/rebuild/{CHAR_ID}/cancel/{JOB_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert data["discard"] is False


@pytest.mark.asyncio
async def test_start_rebuild_with_start_from(client, mock_db):
    """POST /api/v1/memory/rebuild/{character_id} accepts start_from parameter."""
    select_result = MagicMock()
    select_result.scalar_one_or_none.return_value = None
    mock_db.execute = AsyncMock(return_value=select_result)

    async def _set_id(obj):
        obj.id = JOB_ID

    mock_db.refresh = AsyncMock(side_effect=_set_id)

    mock_redis_instance = AsyncMock()

    with (
        patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get,
        patch("redis.asyncio.Redis", return_value=mock_redis_instance),
        patch(
            "app.services.memory_rebuild.memory_rebuild_task.kiq",
            new_callable=AsyncMock,
        ),
    ):
        mock_get.return_value = MagicMock()

        resp = await client.post(
            f"/api/v1/memory/rebuild/{CHAR_ID}",
            json={"mode": "all", "start_from": 50},
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["job_id"] == str(JOB_ID)
    assert data["status"] == "pending"
    assert data["mode"] == "all"


@pytest.mark.asyncio
async def test_start_rebuild_invalid_start_from(client, mock_db):
    """POST /api/v1/memory/rebuild/{character_id} rejects negative start_from."""
    with patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = MagicMock()

        resp = await client.post(
            f"/api/v1/memory/rebuild/{CHAR_ID}",
            json={"mode": "vectors", "start_from": -1},
        )

    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_get_rebuild_estimate_with_auto_fill_config(client, mock_db):
    """GET estimate returns all 5 fields including context_depth, update_frequency, table_fill_batches."""
    estimate = {
        "conversation_count": 10,
        "message_count": 100,
        "context_depth": 5,
        "update_frequency": 2,
        "table_fill_batches": 24,
    }

    with (
        patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get,
        patch(
            "app.services.memory_rebuild.get_rebuild_estimate",
            new_callable=AsyncMock,
        ) as mock_estimate,
    ):
        mock_get.return_value = MagicMock()
        mock_estimate.return_value = estimate

        resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/estimate")

    assert resp.status_code == 200
    data = resp.json()
    assert data["conversation_count"] == 10
    assert data["message_count"] == 100
    assert data["context_depth"] == 5
    assert data["update_frequency"] == 2
    assert data["table_fill_batches"] == 24


@pytest.mark.asyncio
async def test_cancel_rebuild_with_discard(client, mock_db):
    """POST cancel with ?discard=true returns discard: true and sets payload flag."""
    job = MagicMock()
    job.id = JOB_ID
    job.status = "running"
    job.payload = {"character_id": str(CHAR_ID), "mode": "all"}

    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = job
    mock_db.execute = AsyncMock(return_value=result_mock)

    resp = await client.post(f"/api/v1/memory/rebuild/{CHAR_ID}/cancel/{JOB_ID}?discard=true")

    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert data["discard"] is True
    # Verify the job payload was updated with cancel_discard flag
    assert job.payload["cancel_discard"] is True


@pytest.mark.asyncio
async def test_get_rebuild_status_terminal_with_result(client, mock_db):
    """GET status for cancelled job with result returns result field, progress is null."""
    job = MagicMock()
    job.id = JOB_ID
    job.status = "cancelled"
    job.payload = {"mode": "table_fill", "character_id": str(CHAR_ID)}
    job.result = {"cancelled": True, "discarded": True, "batches_processed": 3, "batches_total": 10}
    job.error_message = None
    job.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    job.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = job
    mock_db.execute = AsyncMock(return_value=result_mock)

    resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/status/{JOB_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["job_id"] == str(JOB_ID)
    assert data["status"] == "cancelled"
    assert data["progress"] is None
    assert data["result"] is not None
    assert data["result"]["discarded"] is True
    assert data["result"]["cancelled"] is True
