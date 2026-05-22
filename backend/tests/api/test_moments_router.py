"""Tests for the moments router."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.social import AIMoment, AIMomentInteraction
from tests.conftest import USER_ID, CHAR_ID


MOMENT_ID = uuid.UUID("00000000-0000-0000-0000-000000000060")
INTERACTION_ID = uuid.UUID("00000000-0000-0000-0000-000000000061")


def _make_moment(**overrides) -> AIMoment:
    defaults = dict(
        id=MOMENT_ID,
        user_id=USER_ID,
        character_id=CHAR_ID,
        content="Had a wonderful walk today!",
        trigger_type="random",
        published_at=datetime(2026, 2, 9, 12, 0, tzinfo=timezone.utc),
        created_at=datetime(2026, 2, 9, 12, 0, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    moment = AIMoment()
    for k, v in defaults.items():
        setattr(moment, k, v)
    return moment


def _make_interaction(**overrides) -> AIMomentInteraction:
    defaults = dict(
        id=INTERACTION_ID,
        moment_id=MOMENT_ID,
        user_id=USER_ID,
        interaction_type="comment",
        content="Nice!",
        actor_type="user",
        created_at=datetime(2026, 2, 9, 13, 0, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    inter = AIMomentInteraction()
    for k, v in defaults.items():
        setattr(inter, k, v)
    return inter


@pytest.mark.asyncio
async def test_get_moments_feed(client, mock_db):
    """GET /api/v1/moments/feed returns paginated moments."""
    moments = [_make_moment()]

    # Build mock for the main feed query
    feed_result = MagicMock()
    feed_result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=moments)))

    # Build mock for _enrich_moments sub-queries (media + interactions)
    enrich_result = MagicMock()
    enrich_result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))
    enrich_result.all = MagicMock(return_value=[])

    mock_db.execute = AsyncMock(side_effect=[feed_result, enrich_result, enrich_result])

    resp = await client.get("/api/v1/moments/feed")

    assert resp.status_code == 200
    data = resp.json()
    assert "moments" in data
    assert "next_cursor" in data


@pytest.mark.asyncio
async def test_like_moment_toggle(client, mock_db):
    """POST /api/v1/moments/{id}/like creates a like."""
    moment = _make_moment()

    # First call: _get_user_moment returns moment
    result_moment = MagicMock()
    result_moment.scalar_one_or_none = MagicMock(return_value=moment)

    # Second call: check existing like -> None (no prior like)
    result_no_like = MagicMock()
    result_no_like.scalar_one_or_none = MagicMock(return_value=None)

    mock_db.execute = AsyncMock(side_effect=[result_moment, result_no_like])

    resp = await client.post(f"/api/v1/moments/{MOMENT_ID}/like")

    assert resp.status_code == 201
    data = resp.json()
    assert data["liked"] is True


@pytest.mark.asyncio
async def test_comment_on_moment(client, mock_db):
    """POST /api/v1/moments/{id}/comment creates a comment."""
    moment = _make_moment()

    result_moment = MagicMock()
    result_moment.scalar_one_or_none = MagicMock(return_value=moment)
    mock_db.execute = AsyncMock(return_value=result_moment)

    def _refresh_side_effect(obj):
        obj.id = INTERACTION_ID
        obj.moment_id = MOMENT_ID
        obj.user_id = USER_ID
        obj.interaction_type = "comment"
        obj.content = "Great post!"
        obj.actor_type = "user"
        obj.created_at = datetime(2026, 2, 9, 13, 0, tzinfo=timezone.utc)

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    with patch("app.routers.moments.moment_ai_reply_task") as mock_task:
        mock_task.kiq = AsyncMock()

        resp = await client.post(
            f"/api/v1/moments/{MOMENT_ID}/comment",
            json={"content": "Great post!"},
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["content"] == "Great post!"
    assert data["interaction_type"] == "comment"


@pytest.mark.asyncio
async def test_comment_on_moment_python_emitter_gate_skips_ai_reply_enqueue(
    client,
    mock_db,
):
    """POST /api/v1/moments/{id}/comment still stores the comment when AI reply enqueue is disabled."""
    moment = _make_moment()

    result_moment = MagicMock()
    result_moment.scalar_one_or_none = MagicMock(return_value=moment)
    mock_db.execute = AsyncMock(return_value=result_moment)

    def _refresh_side_effect(obj):
        obj.id = INTERACTION_ID
        obj.moment_id = MOMENT_ID
        obj.user_id = USER_ID
        obj.interaction_type = "comment"
        obj.content = "Great post!"
        obj.actor_type = "user"
        obj.created_at = datetime(2026, 2, 9, 13, 0, tzinfo=timezone.utc)

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    with (
        patch(
            "app.routers.moments.get_settings",
            return_value=MagicMock(PYTHON_MOMENTS_EMITTER_ENABLED=False),
        ),
        patch("app.routers.moments.moment_ai_reply_task") as mock_task,
    ):
        mock_task.kiq = AsyncMock()
        resp = await client.post(
            f"/api/v1/moments/{MOMENT_ID}/comment",
            json={"content": "Great post!"},
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["content"] == "Great post!"
    assert data["interaction_type"] == "comment"
    mock_task.kiq.assert_not_awaited()


@pytest.mark.asyncio
async def test_list_interactions(client, mock_db):
    """GET /api/v1/moments/{id}/interactions returns interactions."""
    moment = _make_moment()
    interactions = [_make_interaction()]

    result_moment = MagicMock()
    result_moment.scalar_one_or_none = MagicMock(return_value=moment)

    result_interactions = MagicMock()
    result_interactions.scalars = MagicMock(
        return_value=MagicMock(all=MagicMock(return_value=interactions))
    )

    mock_db.execute = AsyncMock(side_effect=[result_moment, result_interactions])

    resp = await client.get(f"/api/v1/moments/{MOMENT_ID}/interactions")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["interaction_type"] == "comment"


@pytest.mark.asyncio
async def test_moment_not_found(client, mock_db):
    """POST /api/v1/moments/{id}/like returns 404 for nonexistent moment."""
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.post(f"/api/v1/moments/{uuid.uuid4()}/like")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Ai Moment not found"
