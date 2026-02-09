"""Tests for the diary router."""

import uuid
from datetime import date, datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.social import AIDiaryEntry
from tests.conftest import USER_ID, CHAR_ID


DIARY_ID = uuid.UUID("00000000-0000-0000-0000-000000000050")


def _make_diary_entry(**overrides) -> AIDiaryEntry:
    defaults = dict(
        id=DIARY_ID,
        user_id=USER_ID,
        character_id=CHAR_ID,
        entry_date=date(2026, 2, 9),
        content="Today was a good day.",
        scope="diary",
        created_at=datetime(2026, 2, 9, 12, 0, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    entry = AIDiaryEntry()
    for k, v in defaults.items():
        setattr(entry, k, v)
    return entry


@pytest.mark.asyncio
async def test_get_diary_by_date(client, mock_db):
    """GET /api/v1/diary?character_id=...&date=... returns an entry."""
    entry = _make_diary_entry()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=entry)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get("/api/v1/diary", params={
        "character_id": str(CHAR_ID),
        "date": "2026-02-09",
    })

    assert resp.status_code == 200
    data = resp.json()
    assert data["content"] == "Today was a good day."
    assert data["entry_date"] == "2026-02-09"


@pytest.mark.asyncio
async def test_get_diary_by_date_not_found(client, mock_db):
    """GET /api/v1/diary returns 404 when no entry exists."""
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get("/api/v1/diary", params={
        "character_id": str(CHAR_ID),
        "date": "2026-02-01",
    })

    assert resp.status_code == 404
    assert "No diary entry" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_list_diary_entries(client, mock_db):
    """GET /api/v1/diary/list returns entries within date range."""
    entries = [_make_diary_entry()]
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=entries)))
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get("/api/v1/diary/list", params={
        "character_id": str(CHAR_ID),
        "from": "2026-02-01",
        "to": "2026-02-28",
    })

    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert len(data["entries"]) == 1


@pytest.mark.asyncio
async def test_list_diary_entries_invalid_range(client, mock_db):
    """GET /api/v1/diary/list with from > to returns 400."""
    resp = await client.get("/api/v1/diary/list", params={
        "character_id": str(CHAR_ID),
        "from": "2026-02-28",
        "to": "2026-02-01",
    })

    assert resp.status_code == 400
    assert "'from' must be <= 'to'" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_list_diary_dates(client, mock_db):
    """GET /api/v1/diary/dates returns a list of dates with entries."""
    result = MagicMock()
    # The router does result.all() which returns a list of (date,) tuples
    result.all = MagicMock(return_value=[(date(2026, 2, 9),), (date(2026, 2, 10),)])
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get("/api/v1/diary/dates", params={
        "character_id": str(CHAR_ID),
        "year": 2026,
        "month": 2,
    })

    assert resp.status_code == 200
    data = resp.json()
    assert len(data["dates"]) == 2
