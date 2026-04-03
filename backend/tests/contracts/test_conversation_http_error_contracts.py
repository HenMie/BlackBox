import json
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
HTTP_ERROR_FIXTURE = json.loads(
    (FIXTURES_DIR / "conversation_http_error_contracts.json").read_text()
)


def _make_scalar_result(value):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


@pytest.mark.asyncio
async def test_conversation_get_not_found_http_error_contract(client, mock_db):
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(None))

    resp = await client.get(f"/api/v1/conversations/{uuid.uuid4()}")

    expected = HTTP_ERROR_FIXTURE["not_found"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("get", "/api/v1/conversations/00000000-0000-0000-0000-000000000040/messages", None),
        ("get", "/api/v1/conversations/00000000-0000-0000-0000-000000000040/branches", None),
        ("patch", "/api/v1/conversations/00000000-0000-0000-0000-000000000040", {"title": "Renamed"}),
        ("delete", "/api/v1/conversations/00000000-0000-0000-0000-000000000040", None),
        ("post", "/api/v1/conversations/00000000-0000-0000-0000-000000000040/messages", {"content": "hello"}),
        ("post", "/api/v1/conversations/00000000-0000-0000-0000-000000000040/branches/switch", {"message_id": str(uuid.uuid4())}),
        ("post", "/api/v1/conversations/00000000-0000-0000-0000-000000000040/messages/delete-from", {"message_id": str(uuid.uuid4())}),
    ],
)
async def test_conversation_route_not_found_http_error_contract(client, mock_db, method, path, payload):
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(None))

    request = getattr(client, method)
    kwargs = {"json": payload} if payload is not None else {}
    resp = await request(path, **kwargs)

    expected = HTTP_ERROR_FIXTURE["not_found"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "payload", "mock_side_effect"),
    [
        ("post", "/api/v1/conversations/00000000-0000-0000-0000-000000000041/branches/switch", {"message_id": str(uuid.uuid4())}, [_make_scalar_result(object()), _make_scalar_result(None)]),
        ("post", f"/api/v1/conversations/messages/{uuid.uuid4()}/regenerate", None, [_make_scalar_result(None)]),
        ("patch", f"/api/v1/conversations/messages/{uuid.uuid4()}", {"content": "edited"}, [_make_scalar_result(None)]),
        ("delete", f"/api/v1/conversations/messages/{uuid.uuid4()}", None, [_make_scalar_result(None)]),
        ("post", "/api/v1/conversations/00000000-0000-0000-0000-000000000041/messages/delete-from", {"message_id": str(uuid.uuid4())}, [_make_scalar_result(object()), _make_scalar_result(None)]),
    ],
)
async def test_message_route_not_found_http_error_contract(
    client,
    mock_db,
    method,
    path,
    payload,
    mock_side_effect,
):
    mock_db.execute = AsyncMock(side_effect=mock_side_effect)

    request = getattr(client, method)
    kwargs = {"json": payload} if payload is not None else {}
    resp = await request(path, **kwargs)

    expected = HTTP_ERROR_FIXTURE["message_not_found"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]
