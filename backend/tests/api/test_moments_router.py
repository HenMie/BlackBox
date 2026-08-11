"""Tests for the moments router."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.dialects import postgresql

from app.models.social import AIMoment, AIMomentInteraction
from app.schemas.moments import MomentFeedCursor
from tests.conftest import USER_ID, CHAR_ID


MOMENT_ID = uuid.UUID("00000000-0000-0000-0000-000000000060")
INTERACTION_ID = uuid.UUID("00000000-0000-0000-0000-000000000061")
NEWER_MOMENT_ID = uuid.UUID("00000000-0000-0000-0000-000000000062")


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
async def test_get_moments_feed_uses_id_to_page_across_equal_timestamps(client, mock_db):
    published_at = datetime(2026, 2, 9, 12, 0, tzinfo=timezone.utc)
    newer = _make_moment(id=NEWER_MOMENT_ID, published_at=published_at)
    older = _make_moment(id=MOMENT_ID, published_at=published_at)

    first_feed_result = MagicMock()
    first_feed_result.scalars = MagicMock(
        return_value=MagicMock(all=MagicMock(return_value=[newer, older]))
    )
    second_feed_result = MagicMock()
    second_feed_result.scalars = MagicMock(
        return_value=MagicMock(all=MagicMock(return_value=[older]))
    )
    enrich_result = MagicMock()
    enrich_result.scalars = MagicMock(
        return_value=MagicMock(all=MagicMock(return_value=[]))
    )

    mock_db.execute = AsyncMock(
        side_effect=[first_feed_result, enrich_result, enrich_result]
    )
    first_response = await client.get("/api/v1/moments/feed", params={"limit": 1})

    assert first_response.status_code == 200
    first_data = first_response.json()
    assert [moment["id"] for moment in first_data["moments"]] == [str(NEWER_MOMENT_ID)]
    cursor = MomentFeedCursor.model_validate_json(first_data["next_cursor"])
    assert cursor.published_at == published_at
    assert cursor.id == NEWER_MOMENT_ID

    mock_db.execute = AsyncMock(
        side_effect=[second_feed_result, enrich_result, enrich_result]
    )
    second_response = await client.get(
        "/api/v1/moments/feed",
        params={"limit": 1, "cursor": first_data["next_cursor"]},
    )

    assert second_response.status_code == 200
    second_data = second_response.json()
    assert [moment["id"] for moment in second_data["moments"]] == [str(MOMENT_ID)]
    assert second_data["next_cursor"] is None

    statement = mock_db.execute.await_args_list[0].args[0]
    sql = str(
        statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "ai_moments.published_at <" in sql
    assert "ai_moments.published_at =" in sql
    assert "ai_moments.id <" in sql
    assert "ORDER BY ai_moments.published_at DESC, ai_moments.id DESC" in sql


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "cursor",
    [
        "2026-02-09T12:00:00+00:00",
        (
            '{"published_at":"2026-02-09T12:00:00",'
            f'"id":"{NEWER_MOMENT_ID}"}}'
        ),
    ],
)
async def test_get_moments_feed_rejects_invalid_cursor(client, mock_db, cursor):
    response = await client.get(
        "/api/v1/moments/feed",
        params={"cursor": cursor},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid cursor format"
    mock_db.execute.assert_not_awaited()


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
async def test_generate_moment_rejects_unowned_character(client, mock_db):
    """POST /api/v1/moments/generate rejects a character owned by another user."""
    missing_character = MagicMock()
    missing_character.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=missing_character)

    with patch(
        "app.routers.moments.publish_moment",
        new_callable=AsyncMock,
        return_value={"status": "error", "error": "generation must not start"},
    ) as mock_publish:
        response = await client.post(
            "/api/v1/moments/generate",
            json={"character_id": str(uuid.uuid4()), "trigger_type": "manual"},
        )

    assert response.status_code == 404
    assert response.json()["detail"] == "Ai Character not found"
    mock_publish.assert_not_awaited()


@pytest.mark.asyncio
async def test_generate_moment_checks_character_owner_before_publish(client, mock_db):
    owned_character = MagicMock()
    owned_character.scalar_one_or_none = MagicMock(return_value=MagicMock())

    generated_moment = _make_moment(trigger_type="manual")
    moment_result = MagicMock()
    moment_result.scalar_one = MagicMock(return_value=generated_moment)

    empty_enrichment_result = MagicMock()
    empty_enrichment_result.scalars = MagicMock(
        return_value=MagicMock(all=MagicMock(return_value=[])),
    )
    mock_db.execute = AsyncMock(
        side_effect=[
            owned_character,
            moment_result,
            empty_enrichment_result,
            empty_enrichment_result,
        ],
    )

    with patch(
        "app.routers.moments.publish_moment",
        new_callable=AsyncMock,
        return_value={"status": "ok", "moment_id": str(MOMENT_ID)},
    ) as mock_publish:
        response = await client.post(
            "/api/v1/moments/generate",
            json={"character_id": str(CHAR_ID), "trigger_type": "manual"},
        )

    assert response.status_code == 200
    mock_publish.assert_awaited_once_with(mock_db, USER_ID, CHAR_ID, "manual")

    ownership_statement = mock_db.execute.await_args_list[0].args[0]
    ownership_sql = str(
        ownership_statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert f"ai_characters.id = '{CHAR_ID}'" in ownership_sql
    assert f"ai_characters.user_id = '{USER_ID}'" in ownership_sql


@pytest.mark.asyncio
async def test_moment_not_found(client, mock_db):
    """POST /api/v1/moments/{id}/like returns 404 for nonexistent moment."""
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.post(f"/api/v1/moments/{uuid.uuid4()}/like")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Ai Moment not found"
