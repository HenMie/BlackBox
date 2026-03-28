import json
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from tests.conftest import CHAR_ID

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
HTTP_ERROR_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_memory_rebuild_http_error_contracts.json").read_text()
)


def _make_result(value):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


@pytest.mark.asyncio
async def test_memory_rebuild_start_conflict_http_error_contract(client, mock_db):
    mock_db.execute = AsyncMock(return_value=_make_result(MagicMock()))

    with patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = MagicMock()
        resp = await client.post(
            f"/api/v1/memory/rebuild/{CHAR_ID}",
            json={"mode": "vectors"},
        )

    expected = HTTP_ERROR_FIXTURE["start_conflict"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]


@pytest.mark.asyncio
async def test_memory_rebuild_status_not_found_http_error_contract(client, mock_db):
    mock_db.execute = AsyncMock(return_value=_make_result(None))

    resp = await client.get(
        f"/api/v1/memory/rebuild/{CHAR_ID}/status/{uuid.uuid4()}"
    )

    expected = HTTP_ERROR_FIXTURE["status_not_found"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]


@pytest.mark.asyncio
async def test_memory_rebuild_cancel_not_found_http_error_contract(client, mock_db):
    mock_db.execute = AsyncMock(return_value=_make_result(None))

    resp = await client.post(
        f"/api/v1/memory/rebuild/{CHAR_ID}/cancel/{uuid.uuid4()}"
    )

    expected = HTTP_ERROR_FIXTURE["cancel_not_found"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]


@pytest.mark.asyncio
async def test_memory_rebuild_start_enqueue_failure_http_error_contract(client, mock_db):
    select_result = _make_result(None)
    mock_db.execute = AsyncMock(return_value=select_result)

    async def _set_id(obj):
        obj.id = uuid.UUID("00000000-0000-0000-0000-000000000010")

    mock_db.refresh = AsyncMock(side_effect=_set_id)

    with (
        patch("app.routers.memory.get_or_404", new_callable=AsyncMock) as mock_get,
        patch(
            "app.services.memory_rebuild.memory_rebuild_task.kiq",
            new_callable=AsyncMock,
            side_effect=RuntimeError("queue unavailable"),
        ),
    ):
        mock_get.return_value = MagicMock()
        resp = await client.post(
            f"/api/v1/memory/rebuild/{CHAR_ID}",
            json={"mode": "vectors"},
        )

    expected = HTTP_ERROR_FIXTURE["start_enqueue_failure"]
    assert resp.status_code == expected["status_code"]
    assert resp.json()["detail"] == expected["detail"]
