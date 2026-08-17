from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation, ChatMessage
from app.services.message_branch import effective_active_message_ids_query


async def load_effective_writeback_messages(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    conversation_id: uuid.UUID,
    message_ids: list[uuid.UUID],
) -> list[ChatMessage]:
    effective_message_ids = effective_active_message_ids_query(conversation_id)
    result = await db.execute(
        select(ChatMessage)
        .join(effective_message_ids, ChatMessage.id == effective_message_ids.c.id)
        .join(Conversation, ChatMessage.conversation_id == Conversation.id)
        .where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
            Conversation.character_id == character_id,
            ChatMessage.id.in_(message_ids),
            ChatMessage.role.in_(("user", "assistant")),
        )
        .order_by(ChatMessage.created_at, ChatMessage.id)
    )
    return list(result.scalars().all())
