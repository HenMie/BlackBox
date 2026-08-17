from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import ChatMessage
from app.services.message_branch import effective_character_message_ids_query


async def load_recent_effective_active_messages_text(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    count: int,
) -> str:
    effective_message_ids = effective_character_message_ids_query(
        user_id,
        character_id,
    )
    result = await db.execute(
        select(ChatMessage)
        .join(
            effective_message_ids,
            (ChatMessage.id == effective_message_ids.c.id)
            & (ChatMessage.conversation_id == effective_message_ids.c.conversation_id),
        )
        .order_by(ChatMessage.created_at.desc())
        .limit(count)
    )
    messages = list(reversed(result.scalars().all()))
    return "\n".join(f"[{message.role}] {message.content or ''}" for message in messages)
