"""Tests for the calendar router."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.rust_candidate_write import CandidateWriteClientError
from tests.conftest import CHAR_ID, USER_ID, make_character


def _mock_character_exists_result():
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=make_character())
    return result


def _mock_scalars_result(items):
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=items)))
    return result


def _make_event(**overrides):
    event = MagicMock()
    event.id = overrides.get("id", uuid.uuid4())
    event.user_id = USER_ID
    event.character_id = CHAR_ID
    event.title = overrides.get("title", "纪念日")
    event.event_date = overrides.get("event_date")
    event.description = overrides.get("description")
    event.content = overrides.get("content", {"kind": "anniversary"})
    event.created_at = overrides.get("created_at", datetime(2026, 2, 1, tzinfo=timezone.utc))
    event.updated_at = overrides.get("updated_at", datetime(2026, 2, 1, tzinfo=timezone.utc))
    return event


@pytest.mark.asyncio
async def test_get_calendar_month_contains_festival_and_anniversary(client, mock_db):
    """GET /api/v1/calendar/{character_id} returns festivals + anniversaries."""
    event = _make_event(
        title="我们的纪念日",
        event_date=datetime(2025, 2, 14, tzinfo=timezone.utc),
        description="一起看电影",
        content={"kind": "anniversary", "date": "2025-02-14", "note": "一起看电影"},
    )

    mock_db.execute = AsyncMock(
        side_effect=[
            _mock_character_exists_result(),
            _mock_scalars_result([event]),
        ]
    )

    resp = await client.get(f"/api/v1/calendar/{CHAR_ID}?year=2026&month=2")

    assert resp.status_code == 200
    data = resp.json()
    assert data["year"] == 2026
    assert data["month"] == 2
    types = {item["type"] for item in data["items"]}
    assert "festival" in types
    assert "anniversary" in types
    titles = {item["title"] for item in data["items"]}
    assert "情人节" in titles
    assert "我们的纪念日" in titles
    anniversary_item = next(item for item in data["items"] if item["type"] == "anniversary")
    assert anniversary_item["date"] == "2026-02-14"


@pytest.mark.asyncio
async def test_get_calendar_month_feb_29_maps_to_feb_28(client, mock_db):
    """Leap-day anniversaries map to 2/28 in non-leap years."""
    event = _make_event(
        title="闰年纪念",
        event_date=datetime(2024, 2, 29, tzinfo=timezone.utc),
        content={"kind": "anniversary", "date": "2024-02-29"},
    )

    mock_db.execute = AsyncMock(
        side_effect=[
            _mock_character_exists_result(),
            _mock_scalars_result([event]),
        ]
    )

    resp = await client.get(f"/api/v1/calendar/{CHAR_ID}?year=2025&month=2")

    assert resp.status_code == 200
    data = resp.json()
    anniversary_item = next(item for item in data["items"] if item["type"] == "anniversary")
    assert anniversary_item["date"] == "2025-02-28"


@pytest.mark.asyncio
async def test_get_calendar_month_festivals_disabled(client, mock_db):
    """When festivals_enabled=False, no festival items are returned."""
    # Mock character with festivals_enabled=False
    char_mock = MagicMock()
    char_mock.festivals_enabled = False

    char_result = MagicMock()
    char_result.scalar_one_or_none = MagicMock(return_value=char_mock)

    mock_db.execute = AsyncMock(
        side_effect=[
            char_result,
            _mock_scalars_result([]),
        ]
    )

    resp = await client.get(f"/api/v1/calendar/{CHAR_ID}?year=2026&month=2")

    assert resp.status_code == 200
    data = resp.json()
    festival_items = [item for item in data["items"] if item["type"] == "festival"]
    assert len(festival_items) == 0


@pytest.mark.asyncio
async def test_get_calendar_month_not_found_materializes_rust_helper_when_candidate_write_enabled(
    client,
    mock_db,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.routers.calendar.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.calendar.materialize_candidate_character_not_found_detail",
            new=AsyncMock(return_value={"status_code": 404, "detail": "Ai Character not found"}),
        ) as mock_materialize,
    ):
        resp = await client.get(f"/api/v1/calendar/{CHAR_ID}?year=2026&month=2")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Ai Character not found"
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_get_calendar_month_not_found_maps_rust_control_plane_error_when_candidate_write_enabled(
    client,
    mock_db,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.routers.calendar.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.calendar.materialize_candidate_character_not_found_detail",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "transport failed",
                    status_code=502,
                    body={"error": "Rust control-plane request failed"},
                )
            ),
        ),
    ):
        resp = await client.get(f"/api/v1/calendar/{CHAR_ID}?year=2026&month=2")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"


@pytest.mark.asyncio
async def test_anniversary_crud(client, mock_db):
    """Anniversary create/update/delete via memory_events."""
    event_id = uuid.uuid4()
    created_event = _make_event(
        id=event_id,
        title="相识纪念",
        event_date=datetime(2026, 6, 1, tzinfo=timezone.utc),
        description="第一天",
        content={"kind": "anniversary", "date": "2026-06-01", "note": "第一天"},
    )

    found_event_result = MagicMock()
    found_event_result.scalar_one_or_none = MagicMock(return_value=created_event)

    mock_db.execute = AsyncMock(
        side_effect=[
            _mock_character_exists_result(),  # create ensure char
            _mock_character_exists_result(),  # patch ensure char
            found_event_result,  # patch find event
            _mock_character_exists_result(),  # delete ensure char
            found_event_result,  # delete find event
        ]
    )

    async def _refresh_side_effect(obj):
        obj.id = event_id
        obj.created_at = datetime(2026, 6, 1, tzinfo=timezone.utc)
        obj.updated_at = datetime(2026, 6, 1, tzinfo=timezone.utc)

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    create_resp = await client.post(
        f"/api/v1/calendar/{CHAR_ID}/anniversaries",
        json={"title": "相识纪念", "date": "2026-06-01", "note": "第一天"},
    )
    assert create_resp.status_code == 201
    create_body = create_resp.json()
    assert create_body["title"] == "相识纪念"
    assert create_body["date"] == "2026-06-01"

    patch_resp = await client.patch(
        f"/api/v1/calendar/{CHAR_ID}/anniversaries/{event_id}",
        json={"title": "一周年", "note": "一起庆祝"},
    )
    assert patch_resp.status_code == 200
    patch_body = patch_resp.json()
    assert patch_body["title"] == "一周年"
    assert patch_body["note"] == "一起庆祝"

    delete_resp = await client.delete(
        f"/api/v1/calendar/{CHAR_ID}/anniversaries/{event_id}",
    )
    assert delete_resp.status_code == 204


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("post", f"/api/v1/calendar/{CHAR_ID}/anniversaries", {"title": "相识纪念", "date": "2026-06-01"}),
        ("patch", f"/api/v1/calendar/{CHAR_ID}/anniversaries/{uuid.uuid4()}", {"title": "一周年"}),
        ("delete", f"/api/v1/calendar/{CHAR_ID}/anniversaries/{uuid.uuid4()}", None),
    ],
)
async def test_anniversary_character_not_found_materializes_rust_helper_when_candidate_write_enabled(
    client,
    mock_db,
    method,
    path,
    payload,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    request = getattr(client, method)
    kwargs = {"json": payload} if payload is not None else {}
    with (
        patch("app.routers.calendar.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.calendar.materialize_candidate_character_not_found_detail",
            new=AsyncMock(return_value={"status_code": 404, "detail": "Ai Character not found"}),
        ) as mock_materialize,
    ):
        resp = await request(path, **kwargs)

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Ai Character not found"
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("post", f"/api/v1/calendar/{CHAR_ID}/anniversaries", {"title": "相识纪念", "date": "2026-06-01"}),
        ("patch", f"/api/v1/calendar/{CHAR_ID}/anniversaries/{uuid.uuid4()}", {"title": "一周年"}),
        ("delete", f"/api/v1/calendar/{CHAR_ID}/anniversaries/{uuid.uuid4()}", None),
    ],
)
async def test_anniversary_character_not_found_maps_rust_control_plane_error_when_candidate_write_enabled(
    client,
    mock_db,
    method,
    path,
    payload,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    request = getattr(client, method)
    kwargs = {"json": payload} if payload is not None else {}
    with (
        patch("app.routers.calendar.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.calendar.materialize_candidate_character_not_found_detail",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "transport failed",
                    status_code=502,
                    body={"error": "Rust control-plane request failed"},
                )
            ),
        ),
    ):
        resp = await request(path, **kwargs)

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"
