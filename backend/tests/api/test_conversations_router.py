"""Tests for the conversations router (CRUD + branches, skipping SSE)."""

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from tests.conftest import (
    USER_ID,
    CHAR_ID,
    CONV_ID,
    MSG_ID,
    make_conversation,
    make_message,
)


@pytest.mark.asyncio
async def test_create_conversation(client, mock_db):
    """POST /api/v1/conversations creates a conversation and returns 201."""

    def _refresh_side_effect(obj):
        obj.id = CONV_ID
        obj.user_id = USER_ID
        obj.character_id = CHAR_ID
        obj.title = "My Conversation"
        obj.status = "active"
        from datetime import datetime, timezone
        obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        obj.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    resp = await client.post("/api/v1/conversations", json={
        "character_id": str(CHAR_ID),
        "title": "My Conversation",
    })

    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "My Conversation"
    assert data["status"] == "active"


@pytest.mark.asyncio
async def test_list_conversations(client, mock_db):
    """GET /api/v1/conversations returns a list with last_message_content."""
    convs = [make_conversation(), make_conversation(id=uuid.uuid4(), title="Second")]

    # First execute: conversation query -> .scalars().all()
    conv_result = MagicMock()
    conv_result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=convs)))

    # Second execute: last message query -> .all() returns Row-like tuples
    msg_row = MagicMock()
    msg_row.conversation_id = convs[0].id
    msg_row.content = "Hello from last message"
    msg_result = MagicMock()
    msg_result.all = MagicMock(return_value=[msg_row])

    mock_db.execute = AsyncMock(side_effect=[conv_result, msg_result])

    resp = await client.get("/api/v1/conversations")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    # First conv has a last message preview
    assert data[0]["last_message_content"] == "Hello from last message"
    # Second conv has no message
    assert data[1]["last_message_content"] is None


@pytest.mark.asyncio
async def test_get_conversation(client, mock_db):
    """GET /api/v1/conversations/{id} returns a single conversation."""
    conv = make_conversation()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=conv)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/conversations/{CONV_ID}")

    assert resp.status_code == 200
    assert resp.json()["title"] == "Test Conversation"


@pytest.mark.asyncio
async def test_get_conversation_not_found(client, mock_db):
    """GET /api/v1/conversations/{id} returns 404 if missing."""
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/conversations/{uuid.uuid4()}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Conversation not found"


@pytest.mark.asyncio
async def test_update_conversation(client, mock_db):
    """PATCH /api/v1/conversations/{id} updates title."""
    conv = make_conversation()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=conv)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.patch(
        f"/api/v1/conversations/{CONV_ID}",
        json={"title": "Updated Title"},
    )

    assert resp.status_code == 200
    assert conv.title == "Updated Title"


@pytest.mark.asyncio
async def test_delete_message(client, mock_db):
    """DELETE /api/v1/conversations/messages/{id} soft-deletes and returns 204."""
    msg = make_message()

    # The _get_user_message helper joins Conversation, so mock two calls:
    # First for message lookup, then no more needed.
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=msg)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.delete(f"/api/v1/conversations/messages/{MSG_ID}")

    assert resp.status_code == 204
    assert msg.is_deleted is True
