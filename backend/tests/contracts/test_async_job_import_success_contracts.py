import json
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.token_usage import AsyncJob
from tests.conftest import USER_ID

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
IMPORT_SUCCESS_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_import_success_contracts.json").read_text()
)
JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000070")


def _make_result(job):
    result = MagicMock()
    result.scalar_one = MagicMock(return_value=job)
    return result


@pytest.mark.asyncio
async def test_import_success_response_contract_matches_fixture(client, mock_db):
    job = AsyncJob()
    job.id = JOB_ID
    job.user_id = USER_ID
    job.job_type = "import"
    job.status = "running"

    def _refresh_side_effect(obj):
      obj.id = JOB_ID
      obj.user_id = USER_ID
      obj.job_type = "import"
      obj.status = "running"

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)
    mock_db.execute = AsyncMock(return_value=_make_result(job))

    import_result = {
        "status": "ok",
        "message": "Import (replace) completed",
        "warnings": [
            "Failed to queue vector rebuild for character 00000000-0000-0000-0000-000000000012: timeout"
        ],
    }

    with patch(
        "app.routers.backup.import_user_data",
        new_callable=AsyncMock,
        return_value=import_result,
    ):
        resp = await client.post(
            "/api/v1/data/import",
            files={
                "file": (
                    "import.tar.gz",
                    b"fake import archive",
                    "application/gzip",
                ),
            },
        )

    assert resp.status_code == 200
    assert resp.json() == IMPORT_SUCCESS_FIXTURE["response_contract"]
