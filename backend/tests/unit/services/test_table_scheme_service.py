from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.table_scheme import TableScheme
from app.services import table_scheme as table_scheme_module
from tests.conftest import USER_ID


def _make_scalars_result(values):
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=values)))
    return result


def _make_scheme(name: str, *, is_system: bool) -> TableScheme:
    scheme = TableScheme()
    scheme.user_id = USER_ID
    scheme.name = name
    scheme.description = ""
    scheme.is_system = is_system
    scheme.tables = {"tasks": {"display_name": "任务", "columns": []}}
    scheme.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return scheme


@pytest.mark.asyncio
async def test_ensure_default_scheme_demotes_duplicate_system_rows(mock_db):
    primary = _make_scheme("默认表格方案", is_system=True)
    duplicate = _make_scheme("默认表格方案(重复)", is_system=True)

    mock_db.execute = AsyncMock(return_value=_make_scalars_result([primary, duplicate]))

    result = await table_scheme_module.ensure_default_scheme(mock_db, USER_ID)

    assert result is primary
    assert primary.is_system is True
    assert duplicate.is_system is False
    mock_db.commit.assert_awaited_once()
    mock_db.refresh.assert_awaited_once_with(primary)


@pytest.mark.asyncio
async def test_ensure_default_scheme_creates_when_missing(monkeypatch, mock_db):
    mock_db.execute = AsyncMock(return_value=_make_scalars_result([]))
    monkeypatch.setattr(table_scheme_module, "_load_default_tables", lambda: {"tasks": {}})

    result = await table_scheme_module.ensure_default_scheme(mock_db, USER_ID)

    assert result.user_id == USER_ID
    assert result.is_system is True
    assert result.tables == {"tasks": {}}
    mock_db.add.assert_called_once()
    mock_db.commit.assert_awaited_once()
    mock_db.refresh.assert_awaited_once_with(result)


@pytest.mark.asyncio
async def test_list_table_schemes_handles_duplicate_system_rows(mock_db):
    primary = _make_scheme("默认表格方案", is_system=True)
    duplicate = _make_scheme("默认表格方案(重复)", is_system=True)

    mock_db.execute = AsyncMock(side_effect=[
        _make_scalars_result([primary, duplicate]),  # ensure_default_scheme query
        _make_scalars_result([primary, duplicate]),  # list query
    ])

    result = await table_scheme_module.list_table_schemes(mock_db, USER_ID)

    assert len(result) == 2
    assert result[0] is primary
    assert result[1] is duplicate
    assert primary.is_system is True
    assert duplicate.is_system is False
    mock_db.commit.assert_awaited_once()
