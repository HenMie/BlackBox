import json
import uuid
from datetime import date
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from tests.conftest import USER_ID

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
BACKUP_START_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_backup_start_contracts.json").read_text()
)
JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000070")


@pytest.mark.asyncio
async def test_backup_start_response_contract_matches_fixture(client, mock_db):
    def _refresh_side_effect(obj):
        obj.id = JOB_ID
        obj.user_id = USER_ID
        obj.job_type = "backup"
        obj.status = "pending"

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    with patch("app.routers.backup.backup_user_task") as mock_task:
        mock_task.kiq = AsyncMock()

        resp = await client.post(
            "/api/v1/data/backup",
            json={"target_date": date(2026, 4, 15).isoformat()},
        )

    assert resp.status_code == 200
    assert resp.json() == BACKUP_START_FIXTURE["response_contract"]
