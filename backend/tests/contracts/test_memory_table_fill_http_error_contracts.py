import json
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
HTTP_ERROR_FIXTURE = json.loads(
    (FIXTURES_DIR / "memory_table_fill_http_error_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_table_fill_scheme_update_not_found_http_error_contract(client, mock_db):
    with patch("app.routers.memory.update_table_fill_scheme", new_callable=AsyncMock) as mock_update:
        mock_update.return_value = None
        resp = await client.patch(
            f"/api/v1/memory/table-fill/schemes/{uuid.uuid4()}",
            json={"name": "updated"},
        )

    expected = HTTP_ERROR_FIXTURE["scheme_not_found"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]


@pytest.mark.asyncio
async def test_table_fill_scheme_duplicate_not_found_http_error_contract(client, mock_db):
    with patch("app.routers.memory.duplicate_table_fill_scheme", new_callable=AsyncMock) as mock_duplicate:
        mock_duplicate.return_value = None
        resp = await client.post(f"/api/v1/memory/table-fill/schemes/{uuid.uuid4()}/duplicate")

    expected = HTTP_ERROR_FIXTURE["scheme_not_found"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]


@pytest.mark.asyncio
async def test_table_fill_block_update_not_found_http_error_contract(client, mock_db):
    with patch("app.routers.memory.update_block", new_callable=AsyncMock) as mock_update:
        mock_update.return_value = None
        resp = await client.patch(
            f"/api/v1/memory/table-fill/schemes/blocks/{uuid.uuid4()}",
            json={"title": "updated"},
        )

    expected = HTTP_ERROR_FIXTURE["block_not_found"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]


@pytest.mark.asyncio
async def test_table_fill_block_delete_not_found_http_error_contract(client, mock_db):
    with patch("app.routers.memory.delete_block", new_callable=AsyncMock) as mock_delete:
        mock_delete.return_value = False
        resp = await client.delete(f"/api/v1/memory/table-fill/schemes/blocks/{uuid.uuid4()}")

    expected = HTTP_ERROR_FIXTURE["block_not_found"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]
