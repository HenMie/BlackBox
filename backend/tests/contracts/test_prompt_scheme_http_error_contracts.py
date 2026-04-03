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
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


@pytest.mark.asyncio
async def test_prompt_scheme_get_not_found_http_error_contract(client, mock_db):
    mock_db.execute = AsyncMock(return_value=_make_result(None))

    resp = await client.get(f"/api/v1/prompt-schemes/{uuid.uuid4()}")

    expected = HTTP_ERROR_FIXTURE["scheme_not_found"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]
