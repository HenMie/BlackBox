import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from tests.conftest import CHAR_ID

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
ACTIVE_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_memory_rebuild_active_contracts.json").read_text()
)
JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000099")


def _make_result(job):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    return result


def _make_job(case_job: dict):
    job = MagicMock()
    job.id = JOB_ID
    job.status = case_job["status"]
    job.payload = {
        "mode": case_job["mode"],
        "character_id": str(CHAR_ID),
    }
    job.result = case_job["result"]
    job.error_message = case_job["error_message"]
    job.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    job.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return job


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ACTIVE_FIXTURE["cases"], ids=lambda case: case["name"])
async def test_memory_rebuild_active_contract(case, client, mock_db):
    job = _make_job(case["job"]) if case["job"] is not None else None
    character = MagicMock()
    mock_db.execute = AsyncMock(
        side_effect=[
            _make_result(character),
            _make_result(job),
        ]
    )

    resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/active")

    assert resp.status_code == 200
    assert resp.json() == case["expected_response"]
