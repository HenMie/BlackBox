import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.routers import backup as backup_router

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
BACKUP_LIST_FIXTURE = json.loads(
    (FIXTURES_DIR / "backup_list_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_backup_list_response_contract_matches_fixture():
    with patch(
        "app.routers.backup.materialize_candidate_backup_list_response",
        AsyncMock(return_value=BACKUP_LIST_FIXTURE["response_contract"]),
    ) as mock_materialize:
        response = await backup_router._materialize_backup_list_response(
            BACKUP_LIST_FIXTURE["response_contract"]["backups"]
        )

    assert response.model_dump(mode="json") == BACKUP_LIST_FIXTURE["response_contract"]
    mock_materialize.assert_awaited_once_with(
        backups=[
            {
                "filename": item["filename"],
                "size_bytes": item["size_bytes"],
            }
            for item in BACKUP_LIST_FIXTURE["response_contract"]["backups"]
        ]
    )
