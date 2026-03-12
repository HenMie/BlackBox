"""Tests for the backup/data router."""

import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.schemas.backup import ExportHistoryItem
from app.models.token_usage import AsyncJob
from app.services.backup import EXPORT_FAILURE_MESSAGE
from tests.conftest import USER_ID


JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000070")


def _make_job(**overrides) -> AsyncJob:
    defaults = dict(
        id=JOB_ID,
        user_id=USER_ID,
        job_type="export",
        status="completed",
        payload=None,
        result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024},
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
async def test_get_export_history(client, mock_db):
    export_item = ExportHistoryItem(
        job_id=JOB_ID,
        status="completed",
        filename=f"{JOB_ID}.tar.gz",
        size_bytes=2048,
        created_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        error_message=None,
        download_ready=True,
    )
    with patch("app.routers.backup.list_export_records", AsyncMock(return_value=[export_item])):
        resp = await client.get("/api/v1/data/exports")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data["exports"]) == 1
    assert data["exports"][0]["job_id"] == str(JOB_ID)
    assert data["exports"][0]["download_ready"] is True


@pytest.mark.asyncio
async def test_get_export_history_sanitizes_internal_error(client, mock_db):
    export_item = ExportHistoryItem(
        job_id=JOB_ID,
        status="failed",
        filename=None,
        size_bytes=None,
        created_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        error_message=EXPORT_FAILURE_MESSAGE,
        download_ready=False,
    )
    with patch("app.routers.backup.list_export_records", AsyncMock(return_value=[export_item])):
        resp = await client.get("/api/v1/data/exports")

    assert resp.status_code == 200
    data = resp.json()
    assert data["exports"][0]["error_message"] == EXPORT_FAILURE_MESSAGE
    assert "Message" not in data["exports"][0]["error_message"]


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

    with patch("app.services.backup_catalog.export_file_path") as mock_path:
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = True
        mock_path.return_value = mock_file
        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["job_type"] == "export"
    assert data["status"] == "completed"
    assert data["result"] == {
        "filename": f"{JOB_ID}.tar.gz",
        "size_bytes": 1024,
        "download_ready": True,
    }


@pytest.mark.asyncio
async def test_get_job_status_sanitizes_export_error(client, mock_db):
    job = _make_job(
        status="failed",
        error_message="type object 'Message' has no attribute 'user_id'",
    )
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["error_message"] == EXPORT_FAILURE_MESSAGE
    assert "Message" not in data["error_message"]


@pytest.mark.asyncio
async def test_download_export_uses_safe_path(client, mock_db):
    job = _make_job(
        result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024},
    )
    export_path = Path("/tmp") / f"{JOB_ID}.tar.gz"
    export_path.write_bytes(b"test")
    try:
        with patch("app.routers.backup.get_or_404_by", AsyncMock(return_value=job)), patch(
            "app.routers.backup.export_file_path",
            return_value=export_path,
        ) as mock_path:
            resp = await client.get(f"/api/v1/data/export/{JOB_ID}/download")

        assert resp.status_code == 200
        mock_path.assert_called_once()
        assert resp.content == b"test"
    finally:
        export_path.unlink(missing_ok=True)


@pytest.mark.asyncio
async def test_download_export_missing_file_returns_404(client, mock_db):
    job = _make_job(
        result={"filename": f"{JOB_ID}.tar.gz", "size_bytes": 1024},
    )
    with patch("app.routers.backup.get_or_404_by", AsyncMock(return_value=job)), patch(
        "app.routers.backup.export_file_path"
    ) as mock_path:
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = False
        mock_path.return_value = mock_file

        resp = await client.get(f"/api/v1/data/export/{JOB_ID}/download")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Export file not found on disk"


@pytest.mark.asyncio
async def test_get_job_status_not_found(client, mock_db):
    """GET /api/v1/data/jobs/{id} returns 404 if job not found."""
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/data/jobs/{uuid.uuid4()}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Async Job not found"
