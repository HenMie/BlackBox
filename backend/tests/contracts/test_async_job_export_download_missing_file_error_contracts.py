import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
EXPORT_DOWNLOAD_MISSING_FILE_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_export_download_missing_file_error_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_export_download_missing_file_error_contract(client, mock_db):
    job = MagicMock()
    job.status = "completed"

    with patch("app.routers.backup.get_or_404_by", AsyncMock(return_value=job)), patch(
        "app.routers.backup.export_file_path"
    ) as mock_path:
        mock_file = MagicMock()
        mock_file.exists.return_value = False
        mock_path.return_value = mock_file

        resp = await client.get("/api/v1/data/export/00000000-0000-0000-0000-000000000070/download")

    assert resp.status_code == EXPORT_DOWNLOAD_MISSING_FILE_FIXTURE["missing_file"]["status_code"]
    assert resp.json()["detail"] == EXPORT_DOWNLOAD_MISSING_FILE_FIXTURE["missing_file"]["detail"]
