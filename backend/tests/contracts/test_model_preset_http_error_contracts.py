import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
HTTP_ERROR_FIXTURE = json.loads(
    (FIXTURES_DIR / "model_preset_http_error_contracts.json").read_text()
)


def _make_scalar_result(value):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


@pytest.mark.asyncio
async def test_model_preset_get_not_found_http_error_contract(client, mock_db):
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(None))

    resp = await client.get("/api/v1/model-presets/00000000-0000-0000-0000-000000000080")

    expected = HTTP_ERROR_FIXTURE["not_found"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]


@pytest.mark.asyncio
async def test_model_preset_validate_not_found_http_error_contract(client, mock_db):
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(None))

    resp = await client.post("/api/v1/model-presets/00000000-0000-0000-0000-000000000080/validate")

    expected = HTTP_ERROR_FIXTURE["not_found"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]
