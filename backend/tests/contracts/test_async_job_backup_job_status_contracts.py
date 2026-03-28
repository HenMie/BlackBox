import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.token_usage import AsyncJob
from tests.conftest import USER_ID

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
BACKUP_STATUS_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_backup_job_status_contracts.json").read_text()
)
JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000099")


def _make_result(job):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    return result


def _make_job(case_job: dict) -> AsyncJob:
    job = AsyncJob()
    job.id = uuid.UUID(case_job["id"])
    job.user_id = USER_ID
    job.job_type = case_job["job_type"]
    job.status = case_job["status"]
    job.payload = None
    job.result = case_job["result"]
    job.error_message = case_job["error_message"]
    job.created_at = datetime(2026, 2, 9, tzinfo=timezone.utc)
    job.updated_at = datetime(2026, 2, 9, tzinfo=timezone.utc)
    return job


@pytest.mark.asyncio
@pytest.mark.parametrize("case", BACKUP_STATUS_FIXTURE["cases"], ids=lambda case: case["name"])
async def test_backup_job_status_contract(case, client, mock_db):
    job = _make_job(case["job"])
    mock_db.execute = AsyncMock(return_value=_make_result(job))

    with patch("app.services.backup_catalog.export_file_path") as mock_path:
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = case["job"]["export_file_exists"]
        mock_path.return_value = mock_file

        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 200
    assert resp.json() == case["expected_response"]


@pytest.mark.asyncio
async def test_backup_job_status_not_found_contract(client, mock_db):
    mock_db.execute = AsyncMock(return_value=_make_result(None))

    resp = await client.get(f"/api/v1/data/jobs/{uuid.uuid4()}")

    expected = BACKUP_STATUS_FIXTURE["not_found_error"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]
