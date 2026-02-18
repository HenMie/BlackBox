"""Tests for conversation message pagination (GET /{id}/messages -> MessagePage)."""

import uuid
from datetime import datetime, timezone, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

from tests.conftest import (
    USER_ID,
    CONV_ID,
    make_conversation,
    make_message,
)


def _make_messages(count: int, base_time: datetime | None = None) -> list:
    """Create *count* Message objects with sequential created_at timestamps."""
    base = base_time or datetime(2026, 1, 1, tzinfo=timezone.utc)
    return [
        make_message(
            id=uuid.uuid4(),
            content=f"msg-{i}",
            created_at=base + timedelta(minutes=i),
        )
        for i in range(count)
    ]


def _mock_execute_for_messages(mock_db, conv, messages):
    """Wire mock_db.execute to return *conv* on the first call (get_or_404),
    *messages* on the second (message query), and empty media on the third
    (_enrich_messages)."""
    conv_result = MagicMock()
    conv_result.scalar_one_or_none = MagicMock(return_value=conv)

    msg_result = MagicMock()
    msg_result.scalars = MagicMock(
        return_value=MagicMock(all=MagicMock(return_value=messages))
    )

    media_result = MagicMock()
    media_result.all = MagicMock(return_value=[])

    mock_db.execute = AsyncMock(
        side_effect=[conv_result, msg_result, media_result]
    )


# --------------------------------------------------------------------------- #
# 1. Response format
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_list_messages_returns_page_format(client, mock_db):
    """GET /conversations/{id}/messages returns a MessagePage dict
    with 'messages', 'next_cursor', and 'has_more' keys."""
    conv = make_conversation()
    messages = _make_messages(3)
    _mock_execute_for_messages(mock_db, conv, messages)

    resp = await client.get(f"/api/v1/conversations/{CONV_ID}/messages")

    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, dict)
    assert "messages" in data
    assert "next_cursor" in data
    assert "has_more" in data
    assert isinstance(data["messages"], list)


@pytest.mark.asyncio
async def test_list_messages_includes_thinking_field(client, mock_db):
    """Assistant thinking field is serialized in MessagePage responses."""
    conv = make_conversation()
    msg = make_message(
        id=uuid.uuid4(),
        role="assistant",
        content="final answer",
    )
    msg.thinking = "internal chain"
    _mock_execute_for_messages(mock_db, conv, [msg])

    resp = await client.get(f"/api/v1/conversations/{CONV_ID}/messages")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data["messages"]) == 1
    assert data["messages"][0]["thinking"] == "internal chain"


# --------------------------------------------------------------------------- #
# 2. Default limit (<50 messages)
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_list_messages_default_limit(client, mock_db):
    """With fewer than 50 messages, has_more is false and next_cursor is null."""
    conv = make_conversation()
    messages = _make_messages(5)
    _mock_execute_for_messages(mock_db, conv, messages)

    resp = await client.get(f"/api/v1/conversations/{CONV_ID}/messages")

    assert resp.status_code == 200
    data = resp.json()
    assert data["has_more"] is False
    assert data["next_cursor"] is None
    assert len(data["messages"]) == 5


# --------------------------------------------------------------------------- #
# 3. Pagination (has_more + next_cursor + before)
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_list_messages_with_pagination(client, mock_db):
    """When the DB returns more than *limit* rows, has_more is true,
    next_cursor is set, and a second request with before=next_cursor
    returns older messages."""
    conv = make_conversation()
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)

    # The endpoint requests limit+1 rows.  With limit=3, it asks for 4.
    # Returning 4 messages signals has_more=true; the endpoint trims to 3.
    first_page_db = _make_messages(4, base_time=base + timedelta(hours=1))
    # Ordered DESC in the query, so newest first:
    first_page_db_desc = list(reversed(first_page_db))
    _mock_execute_for_messages(mock_db, conv, first_page_db_desc)

    resp1 = await client.get(
        f"/api/v1/conversations/{CONV_ID}/messages?limit=3"
    )

    assert resp1.status_code == 200
    page1 = resp1.json()
    assert page1["has_more"] is True
    assert page1["next_cursor"] is not None
    assert len(page1["messages"]) == 3

    cursor = page1["next_cursor"]

    # Second page: 2 older messages (< limit+1 so has_more=false).
    older_msgs = _make_messages(2, base_time=base)
    older_desc = list(reversed(older_msgs))
    _mock_execute_for_messages(mock_db, conv, older_desc)

    resp2 = await client.get(
        f"/api/v1/conversations/{CONV_ID}/messages",
        params={"limit": 3, "before": cursor},
    )

    assert resp2.status_code == 200
    page2 = resp2.json()
    assert page2["has_more"] is False
    assert page2["next_cursor"] is None
    assert len(page2["messages"]) == 2


# --------------------------------------------------------------------------- #
# 4. Custom limit
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_list_messages_custom_limit(client, mock_db):
    """Passing limit=2 returns at most 2 messages."""
    conv = make_conversation()
    # Return exactly 2 rows (less than limit+1=3), so no has_more.
    messages = _make_messages(2)
    _mock_execute_for_messages(mock_db, conv, messages)

    resp = await client.get(
        f"/api/v1/conversations/{CONV_ID}/messages?limit=2"
    )

    assert resp.status_code == 200
    data = resp.json()
    assert len(data["messages"]) == 2
    assert data["has_more"] is False


# --------------------------------------------------------------------------- #
# 5. Invalid cursor
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_list_messages_invalid_cursor(client, mock_db):
    """Passing before=invalid returns 400 with 'Invalid cursor format'."""
    conv = make_conversation()
    # get_or_404 needs to succeed before the cursor is parsed.
    conv_result = MagicMock()
    conv_result.scalar_one_or_none = MagicMock(return_value=conv)
    mock_db.execute = AsyncMock(return_value=conv_result)

    resp = await client.get(
        f"/api/v1/conversations/{CONV_ID}/messages?before=invalid"
    )

    assert resp.status_code == 400
    assert resp.json()["detail"] == "Invalid cursor format"
