import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.routers import backup as backup_router

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
EXPORT_DOWNLOAD_NOT_READY_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_export_download_not_ready_contracts.json").read_text()
)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "job_status",
    EXPORT_DOWNLOAD_NOT_READY_FIXTURE["not_ready"]["non_completed_statuses"],
)
async def test_export_download_not_ready_contract(job_status):
    expected_detail = EXPORT_DOWNLOAD_NOT_READY_FIXTURE["not_ready"][
        "detail_template"
    ].format(status=job_status)
    materialized_payload = {
        "status_code": EXPORT_DOWNLOAD_NOT_READY_FIXTURE["not_ready"]["status_code"],
        "detail": expected_detail,
    }

    with patch(
        "app.routers.backup.materialize_candidate_export_download_not_ready_detail",
        AsyncMock(return_value=materialized_payload),
    ) as mock_materialize:
        status_code, detail = await backup_router._materialize_export_download_not_ready_public_detail(
            job_status
        )

    assert status_code == EXPORT_DOWNLOAD_NOT_READY_FIXTURE["not_ready"]["status_code"]
    assert detail == expected_detail
    mock_materialize.assert_awaited_once_with(status=job_status)
