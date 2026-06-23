import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.routers import backup as backup_router

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
EXPORT_DOWNLOAD_MISSING_FILE_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_export_download_missing_file_error_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_export_download_missing_file_error_contract():
    materialized_payload = {
        "status_code": EXPORT_DOWNLOAD_MISSING_FILE_FIXTURE["missing_file"]["status_code"],
        "detail": EXPORT_DOWNLOAD_MISSING_FILE_FIXTURE["missing_file"]["detail"],
    }

    with patch(
        "app.routers.backup.materialize_candidate_export_download_missing_file_detail",
        AsyncMock(return_value=materialized_payload),
    ) as mock_materialize:
        status_code, detail = await backup_router._materialize_export_download_missing_file_public_detail()

    assert status_code == EXPORT_DOWNLOAD_MISSING_FILE_FIXTURE["missing_file"]["status_code"]
    assert detail == EXPORT_DOWNLOAD_MISSING_FILE_FIXTURE["missing_file"]["detail"]
    mock_materialize.assert_awaited_once_with()
