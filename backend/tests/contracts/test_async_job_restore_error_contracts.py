import json
from pathlib import Path
from unittest.mock import patch

import pytest

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
RESTORE_ERROR_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_restore_error_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_restore_backup_not_found_error_contract(client, mock_db):
    with patch("app.routers.backup.list_backups", return_value=[]):
        resp = await client.post(
            "/api/v1/data/restore",
            json={"filename": "nonexistent.tar.gz"},
        )

    assert resp.status_code == RESTORE_ERROR_FIXTURE["backup_not_found"]["status_code"]
    assert resp.json()["detail"] == RESTORE_ERROR_FIXTURE["backup_not_found"]["detail"]
