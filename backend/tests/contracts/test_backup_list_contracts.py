import json
from pathlib import Path
from unittest.mock import patch

import pytest

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
BACKUP_LIST_FIXTURE = json.loads(
    (FIXTURES_DIR / "backup_list_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_backup_list_response_contract_matches_fixture(client, mock_db):
    with patch(
        "app.routers.backup.list_backups",
        return_value=BACKUP_LIST_FIXTURE["response_contract"]["backups"],
    ):
        resp = await client.get("/api/v1/data/backups")

    assert resp.status_code == 200
    assert resp.json() == BACKUP_LIST_FIXTURE["response_contract"]
