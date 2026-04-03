import json
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
HTTP_ERROR_FIXTURE = json.loads(
    (FIXTURES_DIR / "prompt_http_error_contracts.json").read_text()
)


def _make_result(value):
    result = MagicMock()
    result.one_or_none = MagicMock(return_value=value)
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


@pytest.mark.asyncio
async def test_prompt_template_get_not_found_http_error_contract(client, mock_db):
    mock_db.execute = AsyncMock(return_value=_make_result(None))

    resp = await client.get(f"/api/v1/prompts/templates/{uuid.uuid4()}")

    expected = HTTP_ERROR_FIXTURE["template_not_found"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]


@pytest.mark.asyncio
async def test_prompt_block_delete_not_found_http_error_contract(client, mock_db):
    mock_db.execute = AsyncMock(return_value=_make_result(None))

    resp = await client.delete(f"/api/v1/prompts/blocks/{uuid.uuid4()}")

    expected = HTTP_ERROR_FIXTURE["block_not_found"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]


@pytest.mark.asyncio
async def test_prompt_block_update_not_found_http_error_contract(client, mock_db):
    mock_db.execute = AsyncMock(return_value=_make_result(None))

    resp = await client.patch(
        f"/api/v1/prompts/blocks/{uuid.uuid4()}",
        json={"title": "Renamed"},
    )

    expected = HTTP_ERROR_FIXTURE["block_not_found"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]
