import json
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
HTTP_ERROR_FIXTURE = json.loads(
    (FIXTURES_DIR / "character_http_error_contracts.json").read_text()
)


def _make_scalar_result(value):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


@pytest.mark.asyncio
async def test_character_get_not_found_http_error_contract(client, mock_db):
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(None))

    resp = await client.get(f"/api/v1/characters/{uuid.uuid4()}")

    expected = HTTP_ERROR_FIXTURE["not_found"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("delete", "/api/v1/characters/00000000-0000-0000-0000-000000000020", None),
        (
            "patch",
            "/api/v1/characters/00000000-0000-0000-0000-000000000020",
            {"name": "Renamed"},
        ),
        (
            "patch",
            "/api/v1/characters/00000000-0000-0000-0000-000000000020/memory-toggles",
            {"memory_recall_enabled": False},
        ),
    ],
)
async def test_character_route_not_found_http_error_contract(
    client,
    mock_db,
    method,
    path,
    payload,
):
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(None))

    request = getattr(client, method)
    kwargs = {"json": payload} if payload is not None else {}
    resp = await request(path, **kwargs)

    expected = HTTP_ERROR_FIXTURE["not_found"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]
