import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.token_usage import AsyncJob
from tests.conftest import USER_ID

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
ASYNC_JOB_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_backup_job_public_fields_contracts.json").read_text()
)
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


@pytest.mark.asyncio
async def test_backup_job_status_public_fields_contract(client, mock_db):
    job = _make_backup_job()
    mock_db.execute = AsyncMock(return_value=_make_result(job))

    with patch("app.services.backup_catalog.export_file_path") as mock_path:
        mock_file = MagicMock()
        mock_file.exists.return_value = True
        mock_path.return_value = mock_file
        resp = await client.get(f"/api/v1/data/jobs/{JOB_ID}")

    assert resp.status_code == 200
    data = resp.json()
    public_fields = ASYNC_JOB_FIXTURE["public_fields"]
    for field_name in public_fields:
        assert field_name in data
