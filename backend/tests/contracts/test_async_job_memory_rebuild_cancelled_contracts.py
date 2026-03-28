import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from tests.conftest import CHAR_ID

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
ASYNC_JOB_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_memory_rebuild_cancelled_contracts.json").read_text()
)
JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000099")


def _make_result(job):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    return result


@pytest.mark.asyncio
async def test_memory_rebuild_cancel_response_contract(client, mock_db):
    job = MagicMock()
    job.id = JOB_ID
    job.status = "running"
    job.payload = {"character_id": str(CHAR_ID), "mode": "all"}

    select_result = _make_result(job)
    update_result = MagicMock()
    update_result.rowcount = 1
    mock_db.execute = AsyncMock(side_effect=[select_result, update_result])

    resp = await client.post(f"/api/v1/memory/rebuild/{CHAR_ID}/cancel/{JOB_ID}?discard=true")

    assert resp.status_code == 200
    assert resp.json() == ASYNC_JOB_FIXTURE["cancel_response"]


@pytest.mark.asyncio
async def test_memory_rebuild_cancelled_status_contract(client, mock_db):
    shape = ASYNC_JOB_FIXTURE["cancelled_status_shape"]
    job = MagicMock()
    job.id = JOB_ID
    job.status = shape["status"]
    job.payload = {"mode": "table_fill", "character_id": str(CHAR_ID)}
    job.result = {
        "cancelled": True,
        "discarded": True,
        "batches_processed": 3,
        "batches_total": 10,
    }
    job.error_message = None
    job.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    job.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    mock_db.execute = AsyncMock(return_value=_make_result(job))

    resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/status/{JOB_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == shape["status"]
    assert (data["progress"] is not None) is shape["progress_present"]
    result_data = data["result"]
    assert result_data is not None
    for key in shape["result_required_keys"]:
        assert key in result_data
    assert result_data == shape["expected_result"]
