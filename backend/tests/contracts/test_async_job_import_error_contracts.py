import json
from pathlib import Path
from unittest.mock import patch

import pytest

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
IMPORT_ERROR_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_import_error_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_import_invalid_archive_error_contract(client, mock_db):
    resp = await client.post(
        "/api/v1/data/import",
        files={
            "file": (
                "import.txt",
                b"not a tarball",
                "text/plain",
            ),
        },
    )

    assert resp.status_code == IMPORT_ERROR_FIXTURE["invalid_archive"]["status_code"]
    assert resp.json()["detail"] == IMPORT_ERROR_FIXTURE["invalid_archive"]["detail"]


@pytest.mark.asyncio
async def test_import_too_large_error_contract(client, mock_db):
    with patch("app.routers.backup.MAX_IMPORT_SIZE_BYTES", 3):
        resp = await client.post(
            "/api/v1/data/import",
            files={
                "file": (
                    "import.tar.gz",
                    b"abcd",
                    "application/gzip",
                ),
            },
        )

    assert resp.status_code == IMPORT_ERROR_FIXTURE["archive_too_large"]["status_code"]
    assert resp.json()["detail"] == IMPORT_ERROR_FIXTURE["archive_too_large"]["detail"]
