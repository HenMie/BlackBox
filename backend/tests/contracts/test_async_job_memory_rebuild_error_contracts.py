import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from tests.conftest import CHAR_ID

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
ERROR_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_memory_rebuild_error_contracts.json").read_text()
)
JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000099")


def _make_result(job):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    return result


def _make_job(raw_error: str):
    job = MagicMock()
    job.id = JOB_ID
    job.status = "failed"
    job.payload = {
        "mode": "all",
        "character_id": str(CHAR_ID),
    }
    job.result = None
    job.error_message = raw_error
    job.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    job.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return job


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ERROR_FIXTURE["cases"], ids=lambda case: case["name"])
async def test_memory_rebuild_status_error_contract(case, client, mock_db):
    mock_db.execute = AsyncMock(return_value=_make_result(_make_job(case["raw_error"])))

    resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/status/{JOB_ID}")

    assert resp.status_code == 200
    assert resp.json()["error"] == case["expected_error"]


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ERROR_FIXTURE["cases"], ids=lambda case: case["name"])
async def test_memory_rebuild_active_error_contract(case, client, mock_db):
    character = MagicMock()
    mock_db.execute = AsyncMock(
        side_effect=[
            _make_result(character),
            _make_result(_make_job(case["raw_error"])),
        ]
    )

    resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/active")

    assert resp.status_code == 200
    assert resp.json()["error"] == case["expected_error"]
