"""Tests for the backup/data router."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.token_usage import AsyncJob
from tests.conftest import USER_ID


JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000070")


def _make_job(**overrides) -> AsyncJob:
    defaults = dict(
        id=JOB_ID,
        user_id=USER_ID,
        job_type="export",
        status="completed",
        payload=None,
        result={"path": "/tmp/export.tar.gz"},
        attempts=1,
        max_attempts=3,
        error_message=None,
        created_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    job = AsyncJob()
    for k, v in defaults.items():
        setattr(job, k, v)
    return job


@pytest.mark.asyncio
async def test_list_backups(client, mock_db):
    """GET /api/v1/data/backups returns list of backups."""
    with patch("app.routers.backup.list_backups") as mock_list:
        mock_list.return_value = [
            {"filename": "backup-2026.tar.gz", "date": "2026-02-09", "size_bytes": 1024, "size_human": "1.0 KB"},
        ]

        resp = await client.get("/api/v1/data/backups")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data["backups"]) == 1
    assert data["backups"][0]["filename"] == "backup-2026.tar.gz"


@pytest.mark.asyncio
async def test_trigger_export(client, mock_db):
    """POST /api/v1/data/export creates an export job."""

    def _refresh_side_effect(obj):
        obj.id = JOB_ID
        obj.user_id = USER_ID
        obj.job_type = "export"
        obj.status = "pending"

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    with patch("app.routers.backup.export_user_task") as mock_task:
        mock_task.kiq = AsyncMock()

        resp = await client.post("/api/v1/data/export")

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "pending"
    assert "job_id" in data


@pytest.mark.asyncio
async def test_trigger_restore_backup_not_found(client, mock_db):
    """POST /api/v1/data/restore returns 404 if backup file not found."""
    with patch("app.routers.backup.list_backups") as mock_list:
        mock_list.return_value = []

        resp = await client.post("/api/v1/data/restore", json={
            "filename": "nonexistent.tar.gz",
        })

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Backup not found"


@pytest.mark.asyncio
async def test_trigger_restore_success(client, mock_db):
    """POST /api/v1/data/restore starts a restore job."""

    def _refresh_side_effect(obj):
        obj.id = JOB_ID
        obj.status = "pending"

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    with patch("app.routers.backup.list_backups") as mock_list, \
         patch("app.routers.backup.restore_user_task") as mock_task:
        mock_list.return_value = [
            {"filename": "backup-2026.tar.gz", "date": "2026-02-09", "size_bytes": 1024, "size_human": "1.0 KB"},
        ]
        mock_task.kiq = AsyncMock()

        resp = await client.post("/api/v1/data/restore", json={
            "filename": "backup-2026.tar.gz",
        })

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "pending"


@pytest.mark.asyncio
async def test_get_job_status(client, mock_db):
    """GET /api/v1/data/jobs/{id} returns job status."""
    job = _make_job()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["job_type"] == "export"
    assert data["status"] == "completed"


@pytest.mark.asyncio
async def test_get_job_status_not_found(client, mock_db):
    """GET /api/v1/data/jobs/{id} returns 404 if job not found."""
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/data/jobs/{uuid.uuid4()}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Async Job not found"
