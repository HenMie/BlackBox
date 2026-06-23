import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.routers import backup as backup_router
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
async def test_export_history_contract(case):
    export_item = _make_export_item(case["record"])
    with patch(
        "app.routers.backup.materialize_candidate_export_history_response",
        AsyncMock(return_value=case["expected_response"]),
    ) as mock_materialize:
        response = await backup_router._materialize_export_history_response([export_item])

    assert response.model_dump(mode="json") == case["expected_response"]
    mock_materialize.assert_awaited_once()
