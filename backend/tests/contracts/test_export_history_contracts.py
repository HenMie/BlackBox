import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.schemas.backup import ExportHistoryItem

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
EXPORT_HISTORY_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_export_history_contracts.json").read_text()
)


def _make_export_item(record: dict) -> ExportHistoryItem:
    return ExportHistoryItem(
        job_id=record["job_id"],
        status=record["status"],
        filename=record["filename"],
        size_bytes=record["size_bytes"],
        created_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 9, tzinfo=timezone.utc),
        error_message=record["error_message"],
        download_ready=record["download_ready"],
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("case", EXPORT_HISTORY_FIXTURE["cases"], ids=lambda case: case["name"])
async def test_export_history_contract(case, client, mock_db):
    export_item = _make_export_item(case["record"])
    with patch("app.routers.backup.list_export_records", AsyncMock(return_value=[export_item])):
        resp = await client.get("/api/v1/data/exports")

    assert resp.status_code == 200
    assert resp.json() == case["expected_response"]
