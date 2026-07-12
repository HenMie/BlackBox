from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation, Message


class MessageBranchNotFoundError(Exception):
    pass


class MessageBranchConflictError(Exception):
    pass


async def create_active_assistant_message(
    db: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    parent_id: uuid.UUID,
    regen_group_id: uuid.UUID | None,
) -> Message:
    conversation_result = await db.execute(
        select(Conversation.id)
        .where(Conversation.id == conversation_id)
        .with_for_update()
    )
    if conversation_result.scalar_one_or_none() is None:
        raise MessageBranchNotFoundError("Conversation not found")

    parent_result = await db.execute(
        select(Message.is_active)
        .where(
            Message.id == parent_id,
            Message.conversation_id == conversation_id,
            Message.role == "user",
            Message.is_deleted == False,  # noqa: E712
        )
        .with_for_update()
    )
    parent_active = parent_result.scalar_one_or_none()
    if parent_active is None:
        raise MessageBranchNotFoundError("Parent message not found")
    if not parent_active:
        raise MessageBranchConflictError("Parent message is no longer active")

    sibling_result = await db.execute(
        select(Message)
        .where(
            Message.conversation_id == conversation_id,
            Message.parent_id == parent_id,
        )
        .order_by(Message.id)
        .with_for_update()
    )
    for sibling in sibling_result.scalars().all():
        if sibling.is_active:
            sibling.is_active = False

    assistant_message = Message(
        id=uuid.uuid4(),
        conversation_id=conversation_id,
        parent_id=parent_id,
        regen_group_id=regen_group_id,
        role="assistant",
        content="",
        is_active=True,
        is_deleted=False,
    )
    db.add(assistant_message)
    await db.flush()
    return assistant_message
