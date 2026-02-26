from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.table_scheme import TableScheme
from tests.conftest import USER_ID


def _make_scalars_result(values):
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=values)))
    return result


def _make_scheme(name: str, *, is_system: bool) -> TableScheme:
    scheme = TableScheme()
    scheme.id = uuid.uuid4()
    scheme.user_id = USER_ID
    scheme.name = name
    scheme.description = ""
    scheme.is_system = is_system
    scheme.tables = {
        "tasks": {
            "display_name": "任务",
            "description": "",
            "single_row": False,
            "columns": [],
            "rules": {"init": "", "insert": "", "update": "", "delete": ""},
            "checks": "",
        }
    }
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    scheme.created_at = now
    scheme.updated_at = now
    return scheme


@pytest.mark.asyncio
async def test_get_table_schemes_handles_duplicate_system_rows(client, mock_db):
    primary = _make_scheme("默认表格方案", is_system=True)
    duplicate = _make_scheme("默认表格方案(重复)", is_system=True)

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalars_result([primary, duplicate]),  # ensure_default_scheme query
        _make_scalars_result([primary, duplicate]),  # list query
    ])

    resp = await client.get("/api/v1/memory/table-schemes")

    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 2
    assert body[0]["is_system"] is True
    assert body[1]["is_system"] is False
    mock_db.commit.assert_awaited_once()
