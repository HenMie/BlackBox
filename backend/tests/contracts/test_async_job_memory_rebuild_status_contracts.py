import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from tests.conftest import CHAR_ID

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
ASYNC_JOB_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_memory_rebuild_status_contracts.json").read_text()
)
JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000099")


def _make_result(job):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=job)
    return result


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "shape",
    ASYNC_JOB_FIXTURE["shapes"],
    ids=lambda shape: shape["status"],
)
async def test_memory_rebuild_status_shape_contract(client, mock_db, shape):
    status = shape["status"]
    job = MagicMock()
    job.id = JOB_ID
    job.status = status
    job.payload = {"mode": "vectors", "character_id": str(CHAR_ID)}
    job.result = (
        {"stage": "vectorizing", "processed": 3, "total": 10}
        if status == "running"
        else {"status": status, "processed": 3, "total": 10}
    )
    job.error_message = None
    job.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    job.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    mock_db.execute = AsyncMock(return_value=_make_result(job))

    resp = await client.get(f"/api/v1/memory/rebuild/{CHAR_ID}/status/{JOB_ID}")
    assert resp.status_code == 200
    data = resp.json()
    assert (data["progress"] is not None) is shape["progress_present"]
    assert (data["result"] is not None) is shape["result_present"]
