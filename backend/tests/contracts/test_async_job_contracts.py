import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.constants import JobStatus
from app.models.token_usage import AsyncJob
from tests.conftest import CHAR_ID, USER_ID

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
ASYNC_JOB_FIXTURE = json.loads((FIXTURES_DIR / "async_job_contracts.json").read_text())
JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000099")


def _make_result(job):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    return result


def _make_backup_job(**overrides):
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
    for key, value in defaults.items():
        setattr(job, key, value)
    return job


def test_async_job_status_enum_matches_fixture():
    assert [status.value for status in JobStatus] == ASYNC_JOB_FIXTURE["job_statuses"]


def test_async_job_model_fields_match_fixture():
    for field_name in ASYNC_JOB_FIXTURE["required_model_fields"]:
        assert hasattr(AsyncJob, field_name)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "shape",
    ASYNC_JOB_FIXTURE["memory_rebuild_status_shapes"],
    ids=lambda shape: shape["status"],
)
async def test_memory_rebuild_status_contracts(client, mock_db, shape):
    job = MagicMock()
    job.id = JOB_ID
    job.status = shape["status"]
    job.payload = {"mode": "vectors", "character_id": str(CHAR_ID)}
    job.result = (
        {"stage": "vectorizing", "processed": 3, "total": 10}
        if shape["status"] == "running"
        else {"status": shape["status"], "processed": 3, "total": 10}
    )
    job.error_message = None
    job.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    job.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    mock_db.execute = AsyncMock(return_value=_make_result(job))

    resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/status/{JOB_ID}")
    assert resp.status_code == 200
    data = resp.json()
    assert (data["progress"] is not None) is shape["progress_expected"]
    assert (data["result"] is not None) is shape["result_expected"]


@pytest.mark.asyncio
async def test_backup_job_status_public_fields_match_fixture(client, mock_db):
    job = _make_backup_job()
    mock_db.execute = AsyncMock(return_value=_make_result(job))

    with patch("app.services.backup_catalog.export_file_path") as mock_path:
        mock_file = MagicMock()
        mock_file.exists.return_value = True
        mock_path.return_value = mock_file
        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 200
    data = resp.json()
    for field_name in ASYNC_JOB_FIXTURE["backup_job_public_fields"]:
        assert field_name in data
