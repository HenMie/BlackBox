import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.token_usage import AsyncJob
from app.routers import backup as backup_router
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
async def test_backup_job_status_contract(case):
    job = _make_job(case["job"])

    with patch("app.services.backup_catalog.export_file_path") as mock_path:
        mock_file = MagicMock(spec=Path)
        mock_file.exists.return_value = case["job"]["export_file_exists"]
        mock_path.return_value = mock_file
        with patch(
            "app.routers.backup.materialize_candidate_backup_job_status",
            AsyncMock(return_value=case["expected_response"]),
        ) as mock_materialize:
            response = await backup_router._materialize_backup_job_status_response(job)

    assert response.model_dump(mode="json") == case["expected_response"]
    mock_materialize.assert_awaited_once()


@pytest.mark.asyncio
async def test_backup_job_status_not_found_contract():
    expected = BACKUP_STATUS_FIXTURE["not_found_error"]
    materialized_payload = {
        "status_code": expected["status_code"],
        "detail": expected["detail"],
    }

    with patch(
        "app.routers.backup.materialize_candidate_backup_job_status_not_found_detail",
        AsyncMock(return_value=materialized_payload),
    ) as mock_materialize:
        status_code, detail = await backup_router._materialize_backup_job_status_not_found_public_detail()

    assert status_code == expected["status_code"]
    assert detail == expected["detail"]
    mock_materialize.assert_awaited_once_with()
