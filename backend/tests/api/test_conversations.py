"""Contract tests for structured assistant-ui message history."""

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from tests.conftest import CONV_ID, make_conversation, make_message


def _make_messages(count: int, base_time: datetime | None = None) -> list:
    base = base_time or datetime(2026, 1, 1, tzinfo=timezone.utc)
    return [
        make_message(
            id=uuid.uuid4(),
            content=f"msg-{index}",
            created_at=base + timedelta(minutes=index),
            updated_at=base + timedelta(minutes=index),
        )
        for index in range(count)
    ]


def _mock_message_history(mock_db, conversation, messages) -> None:
    conversation_result = MagicMock()
    conversation_result.scalar_one_or_none.return_value = conversation

    messages_result = MagicMock()
    messages_result.scalars.return_value.all.return_value = messages

    mock_db.execute = AsyncMock(
        side_effect=[conversation_result, messages_result]
    )


@pytest.mark.asyncio
async def test_list_messages_returns_structured_history(client, mock_db):
    head_id = uuid.uuid4()
    conversation = make_conversation(active_message_id=head_id)
    messages = _make_messages(3)
    _mock_message_history(mock_db, conversation, messages)

    response = await client.get(f"/api/v1/conversations/{CONV_ID}/messages")

    assert response.status_code == 200
    assert response.json() == {
        "head_id": str(head_id),
        "messages": [
            {
                "id": str(message.id),
                "conversation_id": str(CONV_ID),
                "parent_id": None,
                "role": "user",
                "parts": [{"type": "text", "text": f"msg-{index}"}],
                "metadata": {},
                "status": "complete",
                "format_version": 1,
                "created_at": message.created_at.isoformat().replace("+00:00", "Z"),
                "updated_at": message.updated_at.isoformat().replace("+00:00", "Z"),
            }
            for index, message in enumerate(messages)
        ],
        "next_cursor": None,
        "has_more": False,
    }


@pytest.mark.asyncio
async def test_list_messages_serializes_reasoning_as_part(client, mock_db):
    conversation = make_conversation()
    message = make_message(
        id=uuid.uuid4(),
        role="assistant",
        content="final answer",
        thinking="internal reasoning",
    )
    _mock_message_history(mock_db, conversation, [message])

    response = await client.get(f"/api/v1/conversations/{CONV_ID}/messages")

    assert response.status_code == 200
    assert response.json()["messages"][0]["parts"] == [
        {"type": "reasoning", "text": "internal reasoning"},
        {"type": "text", "text": "final answer"},
    ]


@pytest.mark.asyncio
async def test_list_messages_returns_all_loaded_nodes_without_legacy_pagination(
    client, mock_db
):
    conversation = make_conversation()
    messages = _make_messages(55)
    _mock_message_history(mock_db, conversation, messages)

    response = await client.get(
        f"/api/v1/conversations/{CONV_ID}/messages",
        params={"limit": 2, "before": "legacy-cursor"},
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data["messages"]) == 55
    assert data["next_cursor"] is None
    assert data["has_more"] is False
