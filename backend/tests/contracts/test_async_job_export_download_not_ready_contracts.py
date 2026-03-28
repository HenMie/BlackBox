import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
EXPORT_DOWNLOAD_NOT_READY_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_export_download_not_ready_contracts.json").read_text()
)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "job_status",
    EXPORT_DOWNLOAD_NOT_READY_FIXTURE["not_ready"]["non_completed_statuses"],
)
async def test_export_download_not_ready_contract(client, mock_db, job_status):
    job = MagicMock()
    job.status = job_status

    with patch("app.routers.backup.get_or_404_by", AsyncMock(return_value=job)):
        resp = await client.get("/api/v1/data/export/00000000-0000-0000-0000-000000000070/download")

    assert resp.status_code == EXPORT_DOWNLOAD_NOT_READY_FIXTURE["not_ready"]["status_code"]
    assert resp.json()["detail"] == EXPORT_DOWNLOAD_NOT_READY_FIXTURE["not_ready"][
        "detail_template"
    ].format(status=job_status)
