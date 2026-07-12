from __future__ import annotations

import uuid
from collections.abc import Collection

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased
from sqlalchemy.sql.selectable import CTE

from app.models.conversation import Conversation, Message


class MessageBranchNotFoundError(Exception):
    pass


class MessageBranchConflictError(Exception):
    pass


def effective_active_message_ids_query(conversation_id: uuid.UUID) -> CTE:
    active_message_ids = (
        select(Message.id.label("id"))
        .where(
            Message.conversation_id == conversation_id,
            Message.parent_id.is_(None),
            Message.is_active == True,  # noqa: E712
            Message.is_deleted == False,  # noqa: E712
        )
        .cte("effective_active_messages", recursive=True)
    )
    child = aliased(Message)
    return active_message_ids.union_all(
        select(child.id.label("id"))
        .join(active_message_ids, child.parent_id == active_message_ids.c.id)
        .where(
            child.conversation_id == conversation_id,
            child.is_active == True,  # noqa: E712
            child.is_deleted == False,  # noqa: E712
        )
    )


def _effective_owned_message_ids_query(
    user_id: uuid.UUID,
    *,
    character_id: uuid.UUID | None,
    conversation_ids: Collection[uuid.UUID] | None = None,
    active_conversations_only: bool,
) -> CTE:
    root_filters = [
        Conversation.user_id == user_id,
        Message.parent_id.is_(None),
        Message.is_active == True,  # noqa: E712
        Message.is_deleted == False,  # noqa: E712
    ]
    if character_id is not None:
        root_filters.append(Conversation.character_id == character_id)
    if conversation_ids is not None:
        root_filters.append(Conversation.id.in_(conversation_ids))
    if active_conversations_only:
        root_filters.append(Conversation.status == "active")

    active_message_ids = (
        select(
            Message.id.label("id"),
            Message.conversation_id.label("conversation_id"),
        )
        .join(Conversation, Message.conversation_id == Conversation.id)
        .where(*root_filters)
        .cte("effective_active_messages", recursive=True)
    )
    child = aliased(Message)
    return active_message_ids.union_all(
        select(
            child.id.label("id"),
            child.conversation_id.label("conversation_id"),
        )
        .join(
            active_message_ids,
            (child.parent_id == active_message_ids.c.id)
            & (child.conversation_id == active_message_ids.c.conversation_id),
        )
        .where(
            child.is_active == True,  # noqa: E712
            child.is_deleted == False,  # noqa: E712
        )
    )


def effective_active_character_message_ids_query(
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> CTE:
    return _effective_owned_message_ids_query(
        user_id,
        character_id=character_id,
        active_conversations_only=True,
    )


def effective_character_message_ids_query(
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> CTE:
    """Return effective active-branch IDs across all owned conversations."""
    return _effective_owned_message_ids_query(
        user_id,
        character_id=character_id,
        active_conversations_only=False,
    )


def effective_user_message_ids_query(
    user_id: uuid.UUID,
    conversation_ids: Collection[uuid.UUID],
) -> CTE:
    """Return effective active-branch IDs for a user's selected conversations."""
    return _effective_owned_message_ids_query(
        user_id,
        character_id=None,
        conversation_ids=conversation_ids,
        active_conversations_only=False,
    )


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
