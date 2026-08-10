"""Tests for memory rebuild API endpoints."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.rust_candidate_write import CandidateWriteClientError
from tests.conftest import USER_ID, CHAR_ID

JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000010")
HTTP_ERROR_FIXTURE = {
    "start_conflict": {
        "status_code": 409,
        "detail": "A rebuild job is already active for this character",
    },
    "status_not_found": {
        "status_code": 404,
        "detail": "Job not found",
    },
    "cancel_not_found": {
        "status_code": 404,
        "detail": "Job not found or not cancellable",
    },
    "start_enqueue_failure": {
        "status_code": 500,
        "detail": "Failed to start rebuild job",
    },
}


@pytest.fixture
async def client(mock_db, mock_user):
    """Local compatibility app for Python memory rebuild endpoint tests.

    The shipped FastAPI app no longer mounts the broad Python memory router
    after Rust route-family cutovers. These tests still exercise the importable
    Python compatibility/rollback router directly so its residual control-plane
    behavior remains regression-covered without restoring production ingress.
    """
    from httpx import ASGITransport, AsyncClient

    from app.db import get_db
    from app.deps import get_current_user
    from app.routers import memory as memory_router
    from tests.conftest import create_compat_test_app

    compat_app = create_compat_test_app(routers=(memory_router.router,))

    async def _override_db():
        yield mock_db

    compat_app.dependency_overrides[get_db] = _override_db
    compat_app.dependency_overrides[get_current_user] = lambda: mock_user

    transport = ASGITransport(app=compat_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    compat_app.dependency_overrides.clear()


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

    with (
        patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get,
        patch(
            "app.services.memory_rebuild.memory_rebuild_task.kiq",
            new_callable=AsyncMock,
        ) as mock_kiq,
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
    mock_kiq.assert_awaited_once()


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
async def test_start_rebuild_table_fill_candidate_write_uses_rust_start_without_python_conflict(
    client,
    mock_db,
):
    existing_job = MagicMock()
    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = existing_job
    mock_db.execute = AsyncMock(return_value=result_mock)

    with (
        patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get,
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.orchestrate_candidate_memory_rebuild_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "mode": "table_fill",
            },
        ) as mock_start,
        patch(
            "app.routers.memory.materialize_candidate_memory_rebuild_start_conflict_error",
            new_callable=AsyncMock,
            return_value=HTTP_ERROR_FIXTURE["start_conflict"],
        ) as mock_materialize,
    ):
        mock_get.return_value = MagicMock()
        resp = await client.post(
            f"/api/v1/memory/rebuild/{CHAR_ID}",
            json={"mode": "table_fill"},
        )

    assert resp.status_code == 201
    assert resp.json() == {
        "job_id": str(JOB_ID),
        "status": "pending",
        "mode": "table_fill",
    }
    mock_get.assert_not_awaited()
    mock_db.execute.assert_not_awaited()
    mock_start.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        mode="table_fill",
        start_from=None,
    )
    mock_materialize.assert_not_awaited()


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
async def test_get_rebuild_status_rejects_job_for_another_character(client, mock_db):
    job = MagicMock()
    job.id = JOB_ID
    job.status = "running"
    job.payload = {"mode": "vectors", "character_id": str(uuid.uuid4())}
    job.result = {"stage": "vectorizing", "processed": 3, "total": 10}
    job.error_message = None
    job.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    job.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = job
    mock_db.execute = AsyncMock(return_value=result_mock)

    with patch("app.routers.memory.rust_candidate_write_enabled", return_value=False):
        resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/status/{JOB_ID}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Job not found"


@pytest.mark.asyncio
async def test_cancel_rebuild(client, mock_db):
    """POST /api/v1/memory/rebuild/{character_id}/cancel/{job_id} returns 200."""
    job = MagicMock()
    job.id = JOB_ID
    job.status = "running"
    job.payload = {"character_id": str(CHAR_ID), "mode": "vectors"}

    select_result = MagicMock()
    select_result.scalar_one_or_none.return_value = job
    update_result = MagicMock()
    update_result.rowcount = 1
    mock_db.execute = AsyncMock(side_effect=[select_result, update_result])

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
        "table_fill_batches": 25,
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
    assert data["table_fill_batches"] == 25


@pytest.mark.asyncio
async def test_cancel_rebuild_with_discard(client, mock_db):
    """POST cancel with ?discard=true returns discard: true and sets payload flag."""
    job = MagicMock()
    job.id = JOB_ID
    job.status = "running"
    job.payload = {"character_id": str(CHAR_ID), "mode": "all"}

    select_result = MagicMock()
    select_result.scalar_one_or_none.return_value = job
    update_result = MagicMock()
    update_result.rowcount = 1
    mock_db.execute = AsyncMock(side_effect=[select_result, update_result])

    resp = await client.post(f"/api/v1/memory/rebuild/{CHAR_ID}/cancel/{JOB_ID}?discard=true")

    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is True
    assert data["discard"] is True


@pytest.mark.asyncio
async def test_start_vectors_rebuild_candidate_write_returns_rust_job_without_python_enqueue(
    client,
    mock_db,
):
    select_result = MagicMock()
    select_result.scalar_one_or_none.return_value = None
    mock_db.execute = AsyncMock(return_value=select_result)

    rust_job_id = uuid.UUID("00000000-0000-0000-0000-000000000099")

    async def _set_id(obj):
        obj.id = rust_job_id

    mock_db.refresh = AsyncMock(side_effect=_set_id)

    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.orchestrate_candidate_memory_rebuild_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(rust_job_id),
                "status": "pending",
                "mode": "vectors",
            },
        ) as mock_start,
        patch(
            "app.services.memory_rebuild.memory_rebuild_task.kiq",
            new_callable=AsyncMock,
        ) as mock_kiq,
    ):
        resp = await client.post(
            f"/api/v1/memory/rebuild/{CHAR_ID}",
            json={"mode": "vectors"},
        )

    assert resp.status_code == 201
    assert resp.json() == {
        "job_id": str(rust_job_id),
        "status": "pending",
        "mode": "vectors",
    }
    mock_start.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        mode="vectors",
        start_from=None,
    )
    mock_kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_cancel_rebuild_returns_404_when_job_stops_being_cancellable_before_update(
    client,
    mock_db,
):
    job = MagicMock()
    job.id = JOB_ID
    job.status = "running"
    job.payload = {"character_id": str(CHAR_ID), "mode": "vectors"}

    select_result = MagicMock()
    select_result.scalar_one_or_none.return_value = job
    update_result = MagicMock()
    update_result.rowcount = 0
    mock_db.execute = AsyncMock(side_effect=[select_result, update_result])

    resp = await client.post(f"/api/v1/memory/rebuild/{CHAR_ID}/cancel/{JOB_ID}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Job not found or not cancellable"


@pytest.mark.asyncio
async def test_get_rebuild_estimate_uses_rust_control_plane_when_candidate_write_enabled(
    client,
    mock_db,
):
    payload = {
        "conversation_count": 10,
        "message_count": 100,
        "context_depth": 5,
        "update_frequency": 2,
        "table_fill_batches": 25,
    }

    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.get_candidate_memory_rebuild_estimate",
            new_callable=AsyncMock,
            return_value=payload,
        ) as mock_estimate,
        patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get,
    ):
        resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/estimate")

    assert resp.status_code == 200
    assert resp.json() == payload
    mock_estimate.assert_awaited_once_with(user_id=USER_ID, character_id=CHAR_ID)
    mock_get.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_rebuild_estimate_skips_rust_control_plane_when_candidate_write_disabled(
    client,
    mock_db,
):
    estimate = {
        "conversation_count": 5,
        "message_count": 120,
        "context_depth": 3,
        "update_frequency": 1,
        "table_fill_batches": 56,
    }

    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=False),
        patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get,
        patch(
            "app.routers.memory.get_candidate_memory_rebuild_estimate",
            new_callable=AsyncMock,
        ) as mock_rust_estimate,
        patch(
            "app.services.memory_rebuild.get_rebuild_estimate",
            new_callable=AsyncMock,
            return_value=estimate,
        ) as mock_estimate,
    ):
        mock_get.return_value = MagicMock()
        resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/estimate")

    assert resp.status_code == 200
    assert resp.json() == estimate
    mock_get.assert_awaited_once()
    mock_estimate.assert_awaited_once_with(mock_db, USER_ID, CHAR_ID)
    mock_rust_estimate.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_active_rebuild_job_uses_rust_control_plane_when_candidate_write_enabled(
    client,
    mock_db,
):
    payload = {
        "job_id": str(JOB_ID),
        "status": "running",
        "mode": "vectors",
        "progress": {"stage": "vectorizing", "processed": 3, "total": 10},
        "result": None,
        "error": None,
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z",
    }

    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.get_candidate_memory_rebuild_active",
            new_callable=AsyncMock,
            return_value=payload,
        ) as mock_active,
    ):
        resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/active")

    assert resp.status_code == 200
    assert resp.json() == payload
    mock_active.assert_awaited_once_with(user_id=USER_ID, character_id=CHAR_ID)


@pytest.mark.asyncio
async def test_get_active_rebuild_job_skips_rust_control_plane_when_candidate_write_disabled(
    client,
    mock_db,
):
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

    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=False),
        patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get,
        patch(
            "app.routers.memory.get_candidate_memory_rebuild_active",
            new_callable=AsyncMock,
        ) as mock_rust_active,
    ):
        mock_get.return_value = MagicMock()
        resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/active")

    assert resp.status_code == 200
    assert resp.json() == {
        "job_id": str(JOB_ID),
        "status": "running",
        "mode": "vectors",
        "progress": {"stage": "vectorizing", "processed": 3, "total": 10},
        "result": None,
        "error": None,
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z",
    }
    mock_get.assert_awaited_once()
    mock_rust_active.assert_not_awaited()


@pytest.mark.asyncio
async def test_get_rebuild_status_uses_rust_control_plane_when_candidate_write_enabled(
    client,
    mock_db,
):
    payload = {
        "job_id": str(JOB_ID),
        "status": "completed",
        "mode": "table_fill",
        "progress": None,
        "result": {"status": "completed", "processed": 10, "total": 10},
        "error": None,
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z",
    }

    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.get_candidate_memory_rebuild_status",
            new_callable=AsyncMock,
            return_value=payload,
        ) as mock_status,
    ):
        resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/status/{JOB_ID}")

    assert resp.status_code == 200
    assert resp.json() == payload
    mock_status.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        job_id=JOB_ID,
    )


@pytest.mark.asyncio
async def test_get_rebuild_status_not_found_materializes_rust_helper_when_candidate_write_enabled(
    client,
    mock_db,
):
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.get_candidate_memory_rebuild_status",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "missing",
                status_code=404,
                body={"error": "Job not found"},
            ),
        ) as mock_status,
        patch(
            "app.routers.memory.materialize_candidate_memory_rebuild_status_not_found_error",
            new_callable=AsyncMock,
            return_value=HTTP_ERROR_FIXTURE["status_not_found"],
        ) as mock_materialize,
    ):
        resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/status/{JOB_ID}")

    assert resp.status_code == HTTP_ERROR_FIXTURE["status_not_found"]["status_code"]
    assert resp.json()["detail"] == HTTP_ERROR_FIXTURE["status_not_found"]["detail"]
    mock_status.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        job_id=JOB_ID,
    )
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_get_rebuild_status_not_found_maps_materialize_control_plane_error_when_candidate_write_enabled(
    client,
    mock_db,
):
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.get_candidate_memory_rebuild_status",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "missing",
                status_code=404,
                body={"error": "Job not found"},
            ),
        ),
        patch(
            "app.routers.memory.materialize_candidate_memory_rebuild_status_not_found_error",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "boom",
                status_code=502,
                body={"error": "Rust control-plane request failed"},
            ),
        ),
    ):
        resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/status/{JOB_ID}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"


@pytest.mark.asyncio
async def test_get_rebuild_status_skips_rust_control_plane_when_candidate_write_disabled(
    client,
    mock_db,
):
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

    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=False),
        patch(
            "app.routers.memory.get_candidate_memory_rebuild_status",
            new_callable=AsyncMock,
        ) as mock_rust_status,
    ):
        resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/status/{JOB_ID}")

    assert resp.status_code == 200
    assert resp.json() == {
        "job_id": str(JOB_ID),
        "status": "running",
        "mode": "vectors",
        "progress": {"stage": "vectorizing", "processed": 3, "total": 10},
        "result": None,
        "error": None,
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z",
    }
    mock_rust_status.assert_not_awaited()


@pytest.mark.asyncio
async def test_memory_rebuild_control_plane_error_surfaces_status_and_detail(
    client,
    mock_db,
):
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.get_candidate_memory_rebuild_estimate",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "boom",
                status_code=404,
                body={"error": "Ai Character not found"},
            ),
        ),
    ):
        resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/estimate")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Ai Character not found"


@pytest.mark.asyncio
async def test_memory_rebuild_control_plane_transport_error_surfaces_gateway_detail(
    client,
    mock_db,
):
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.get_candidate_memory_rebuild_estimate",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "transport failed",
                status_code=502,
                body={"error": "Rust control-plane request failed"},
            ),
        ),
    ):
        resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/estimate")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"


@pytest.mark.asyncio
async def test_start_rebuild_uses_rust_start_payload_when_candidate_write_enabled(
    client,
    mock_db,
):
    select_result = MagicMock()
    select_result.scalar_one_or_none.return_value = None
    mock_db.execute = AsyncMock(return_value=select_result)

    async def _set_id(obj):
        obj.id = JOB_ID

    mock_db.refresh = AsyncMock(side_effect=_set_id)

    payload = {
        "job_id": str(JOB_ID),
        "status": "pending",
        "mode": "vectors",
    }

    with (
        patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get,
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.orchestrate_candidate_memory_rebuild_start",
            new_callable=AsyncMock,
            return_value=payload,
        ) as mock_payload,
        patch(
            "app.services.memory_rebuild.memory_rebuild_task.kiq",
            new_callable=AsyncMock,
        ) as mock_kiq,
    ):
        mock_get.return_value = MagicMock()
        resp = await client.post(
            f"/api/v1/memory/rebuild/{CHAR_ID}",
            json={"mode": "vectors"},
        )

    assert resp.status_code == 201
    assert resp.json()["job_id"] == str(JOB_ID)
    assert resp.json()["status"] == "pending"
    assert resp.json()["mode"] == "vectors"
    mock_get.assert_not_awaited()
    mock_payload.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        mode="vectors",
        start_from=None,
    )
    mock_kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_start_rebuild_skips_rust_start_payload_when_candidate_write_disabled(
    client,
    mock_db,
):
    select_result = MagicMock()
    select_result.scalar_one_or_none.return_value = None
    mock_db.execute = AsyncMock(return_value=select_result)

    async def _set_id(obj):
        obj.id = JOB_ID

    mock_db.refresh = AsyncMock(side_effect=_set_id)

    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=False),
        patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get,
        patch(
            "app.routers.memory.orchestrate_candidate_memory_rebuild_start",
            new_callable=AsyncMock,
        ) as mock_rust_start,
        patch(
            "app.services.memory_rebuild.memory_rebuild_task.kiq",
            new_callable=AsyncMock,
        ) as mock_kiq,
    ):
        mock_get.return_value = MagicMock()
        resp = await client.post(
            f"/api/v1/memory/rebuild/{CHAR_ID}",
            json={"mode": "vectors"},
        )

    assert resp.status_code == 201
    assert resp.json()["job_id"] == str(JOB_ID)
    assert resp.json()["mode"] == "vectors"
    mock_get.assert_awaited_once()
    mock_rust_start.assert_not_awaited()
    mock_kiq.assert_awaited_once()


@pytest.mark.asyncio
async def test_start_rebuild_disabled_python_emitter_fails_before_job_or_kiq(
    client,
    mock_db,
):
    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=False),
        patch(
            "app.routers.memory.get_settings",
            return_value=MagicMock(PYTHON_MEMORY_REBUILD_EMITTER_ENABLED=False),
        ),
        patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get,
        patch(
            "app.services.memory_rebuild.memory_rebuild_task.kiq",
            new_callable=AsyncMock,
        ) as mock_kiq,
    ):
        mock_get.return_value = MagicMock()
        resp = await client.post(
            f"/api/v1/memory/rebuild/{CHAR_ID}",
            json={"mode": "table_fill"},
        )

    assert resp.status_code == 503
    assert resp.json()["detail"] == "Python memory rebuild emitter disabled"
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()
    mock_kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_start_rebuild_surfaces_rust_start_payload_service_error_when_candidate_write_enabled(
    client,
    mock_db,
):
    select_result = MagicMock()
    select_result.scalar_one_or_none.return_value = None
    mock_db.execute = AsyncMock(return_value=select_result)

    with (
        patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get,
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.orchestrate_candidate_memory_rebuild_start",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "service rejected payload",
                status_code=422,
                body={"error": "Ai Character not found"},
            ),
        ) as mock_payload,
        patch(
            "app.services.memory_rebuild.memory_rebuild_task.kiq",
            new_callable=AsyncMock,
        ) as mock_kiq,
    ):
        mock_get.return_value = MagicMock()
        resp = await client.post(
            f"/api/v1/memory/rebuild/{CHAR_ID}",
            json={"mode": "vectors"},
        )

    assert resp.status_code == 422
    assert resp.json()["detail"] == "Ai Character not found"
    mock_get.assert_not_awaited()
    mock_payload.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        mode="vectors",
        start_from=None,
    )
    mock_kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_cancel_rebuild_uses_rust_cancel_payload_when_candidate_write_enabled(
    client,
    mock_db,
):
    mock_db.execute = AsyncMock()

    updated_payload = {"ok": True, "discard": True}

    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.orchestrate_candidate_memory_rebuild_cancel",
            new_callable=AsyncMock,
            return_value=updated_payload,
        ) as mock_cancel,
    ):
        resp = await client.post(f"/api/v1/memory/rebuild/{CHAR_ID}/cancel/{JOB_ID}?discard=true")

    assert resp.status_code == 200
    assert resp.json() == {"ok": True, "discard": True}
    mock_db.execute.assert_not_awaited()
    mock_cancel.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        job_id=JOB_ID,
        discard=True,
    )


@pytest.mark.asyncio
async def test_cancel_rebuild_skips_rust_cancel_payload_when_candidate_write_disabled(
    client,
    mock_db,
):
    job = MagicMock()
    job.id = JOB_ID
    job.status = "running"
    job.payload = {"character_id": str(CHAR_ID), "mode": "vectors"}

    select_result = MagicMock()
    select_result.scalar_one_or_none.return_value = job
    update_result = MagicMock()
    update_result.rowcount = 1
    mock_db.execute = AsyncMock(side_effect=[select_result, update_result])

    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=False),
        patch(
            "app.routers.memory.orchestrate_candidate_memory_rebuild_cancel",
            new_callable=AsyncMock,
        ) as mock_rust_cancel,
    ):
        resp = await client.post(f"/api/v1/memory/rebuild/{CHAR_ID}/cancel/{JOB_ID}")

    assert resp.status_code == 200
    assert resp.json() == {"ok": True, "discard": False}
    mock_rust_cancel.assert_not_awaited()
    assert mock_db.execute.await_count == 2


@pytest.mark.asyncio
async def test_cancel_rebuild_surfaces_rust_cancel_payload_error_when_candidate_write_enabled(
    client,
    mock_db,
):
    mock_db.execute = AsyncMock()

    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.orchestrate_candidate_memory_rebuild_cancel",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "transport failed",
                status_code=502,
                body={"error": "Rust control-plane request failed"},
            ),
        ) as mock_cancel,
    ):
        resp = await client.post(f"/api/v1/memory/rebuild/{CHAR_ID}/cancel/{JOB_ID}?discard=true")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"
    mock_db.execute.assert_not_awaited()
    mock_cancel.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        job_id=JOB_ID,
        discard=True,
    )


@pytest.mark.asyncio
async def test_cancel_rebuild_surfaces_rust_cancel_orchestration_error_when_candidate_write_enabled(
    client,
    mock_db,
):
    mock_db.execute = AsyncMock()

    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.orchestrate_candidate_memory_rebuild_cancel",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "not cancellable",
                status_code=404,
                body={"error": "Job not found or not cancellable"},
            ),
        ) as mock_cancel,
    ):
        resp = await client.post(f"/api/v1/memory/rebuild/{CHAR_ID}/cancel/{JOB_ID}?discard=true")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Job not found or not cancellable"
    mock_db.execute.assert_not_awaited()
    mock_cancel.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        job_id=JOB_ID,
        discard=True,
    )


@pytest.mark.asyncio
async def test_cancel_rebuild_not_found_materializes_rust_helper_when_candidate_write_enabled(
    client,
    mock_db,
):
    update_result = MagicMock()
    update_result.rowcount = 0
    mock_db.execute = AsyncMock(return_value=update_result)

    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.orchestrate_candidate_memory_rebuild_cancel",
            new_callable=AsyncMock,
            return_value={
                "character_id": str(CHAR_ID),
                "mode": "all",
                "start_from": 0,
                "cancel_discard": True,
            },
        ),
        patch(
            "app.routers.memory.materialize_candidate_memory_rebuild_cancel_not_found_error",
            new_callable=AsyncMock,
            return_value=HTTP_ERROR_FIXTURE["cancel_not_found"],
        ) as mock_materialize,
    ):
        resp = await client.post(f"/api/v1/memory/rebuild/{CHAR_ID}/cancel/{JOB_ID}?discard=true")

    assert resp.status_code == HTTP_ERROR_FIXTURE["cancel_not_found"]["status_code"]
    assert resp.json()["detail"] == HTTP_ERROR_FIXTURE["cancel_not_found"]["detail"]
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_start_rebuild_all_candidate_write_uses_rust_start_without_python_enqueue(
    client,
    mock_db,
):
    select_result = MagicMock()
    select_result.scalar_one_or_none.return_value = None
    mock_db.execute = AsyncMock(return_value=select_result)

    async def _set_id(obj):
        obj.id = JOB_ID

    mock_db.refresh = AsyncMock(side_effect=_set_id)

    with (
        patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get,
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.orchestrate_candidate_memory_rebuild_start",
            new_callable=AsyncMock,
            return_value={
                "job_id": str(JOB_ID),
                "status": "pending",
                "mode": "all",
            },
        ) as mock_start,
        patch(
            "app.services.memory_rebuild.memory_rebuild_task.kiq",
            new_callable=AsyncMock,
            side_effect=RuntimeError("queue unavailable"),
        ) as mock_kiq,
        patch(
            "app.routers.memory.materialize_candidate_memory_rebuild_start_enqueue_failure_error",
            new_callable=AsyncMock,
            return_value=HTTP_ERROR_FIXTURE["start_enqueue_failure"],
        ) as mock_materialize,
    ):
        mock_get.return_value = MagicMock()
        resp = await client.post(
            f"/api/v1/memory/rebuild/{CHAR_ID}",
            json={"mode": "all"},
        )

    assert resp.status_code == 201
    assert resp.json() == {
        "job_id": str(JOB_ID),
        "status": "pending",
        "mode": "all",
    }
    mock_get.assert_not_awaited()
    mock_db.execute.assert_not_awaited()
    mock_start.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        mode="all",
        start_from=None,
    )
    mock_kiq.assert_not_awaited()
    mock_materialize.assert_not_awaited()


@pytest.mark.asyncio
async def test_cancel_rebuild_candidate_write_falls_back_to_python_cancel_update_for_non_vectors(
    client,
    mock_db,
):
    update_result = MagicMock()
    update_result.rowcount = 1
    mock_db.execute = AsyncMock(return_value=update_result)

    with (
        patch("app.routers.memory.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.memory.orchestrate_candidate_memory_rebuild_cancel",
            new_callable=AsyncMock,
            return_value={
                "character_id": str(CHAR_ID),
                "mode": "all",
                "start_from": 0,
                "cancel_discard": True,
            },
        ) as mock_cancel,
    ):
        resp = await client.post(f"/api/v1/memory/rebuild/{CHAR_ID}/cancel/{JOB_ID}?discard=true")

    assert resp.status_code == 200
    assert resp.json() == {"ok": True, "discard": True}
    mock_db.execute.assert_awaited_once()
    mock_cancel.assert_awaited_once_with(
        user_id=USER_ID,
        character_id=CHAR_ID,
        job_id=JOB_ID,
        discard=True,
    )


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
