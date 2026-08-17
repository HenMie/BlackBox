from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.dialects import postgresql

from app.services.recent_message_context import (
    load_recent_effective_active_messages_text,
)
from tests.conftest import CHAR_ID, USER_ID


@pytest.mark.asyncio
async def test_recent_message_text_queries_effective_branches_across_all_conversations(
    mock_db,
):
    newest = MagicMock(role="assistant", content="Newest")
    oldest = MagicMock(role="user", content="Oldest")
    scalars = MagicMock()
    scalars.all.return_value = [newest, oldest]
    mock_db.execute = AsyncMock(
        return_value=MagicMock(scalars=MagicMock(return_value=scalars))
    )

    text = await load_recent_effective_active_messages_text(
        mock_db,
        USER_ID,
        CHAR_ID,
        10,
    )

    assert text == "[user] Oldest\n[assistant] Newest"
    query = mock_db.execute.await_args.args[0]
    sql = str(query.compile(dialect=postgresql.dialect()))
    assert "WITH RECURSIVE effective_active_messages" in sql
    assert "conversations.user_id = %(user_id_1)s::UUID" in sql
    assert "conversations.character_id = %(character_id_1)s::UUID" in sql
    assert "conversations.status" not in sql
    assert "conversations.active_message_id = chat_messages.id" in sql
    assert "chat_messages_1.id = effective_active_messages.parent_id" in sql
    assert (
        "chat_messages_1.conversation_id = effective_active_messages.conversation_id"
        in sql
    )
    assert "chat_messages.id = effective_active_messages.id" in sql
    assert "ORDER BY chat_messages.created_at DESC" in sql
    assert "LIMIT %(param_1)s" in sql


@pytest.mark.asyncio
async def test_recent_message_text_returns_empty_for_no_effective_messages(mock_db):
    scalars = MagicMock()
    scalars.all.return_value = []
    mock_db.execute = AsyncMock(
        return_value=MagicMock(scalars=MagicMock(return_value=scalars))
    )

    result = await load_recent_effective_active_messages_text(
        mock_db,
        USER_ID,
        CHAR_ID,
        10,
    )

    assert result == ""
