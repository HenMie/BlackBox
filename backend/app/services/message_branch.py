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
        select(
            Message.id.label("id"),
            Message.parent_id.label("parent_id"),
        )
        .join(Conversation, Conversation.active_message_id == Message.id)
        .where(
            Conversation.id == conversation_id,
            Message.is_deleted == False,  # noqa: E712
        )
        .cte("effective_active_messages", recursive=True)
    )
    parent = aliased(Message)
    return active_message_ids.union_all(
        select(
            parent.id.label("id"),
            parent.parent_id.label("parent_id"),
        )
        .join(active_message_ids, parent.id == active_message_ids.c.parent_id)
        .where(
            parent.conversation_id == conversation_id,
            parent.is_deleted == False,  # noqa: E712
        )
    )


def _effective_owned_message_ids_query(
    user_id: uuid.UUID,
    *,
    character_id: uuid.UUID | None,
    conversation_ids: Collection[uuid.UUID] | None = None,
    active_conversations_only: bool,
) -> CTE:
    conversation_filters = [
        Conversation.user_id == user_id,
        Conversation.active_message_id == Message.id,
        Message.is_deleted == False,  # noqa: E712
    ]
    if character_id is not None:
        conversation_filters.append(Conversation.character_id == character_id)
    if conversation_ids is not None:
        conversation_filters.append(Conversation.id.in_(conversation_ids))
    if active_conversations_only:
        conversation_filters.append(Conversation.status == "active")

    active_message_ids = (
        select(
            Message.id.label("id"),
            Message.parent_id.label("parent_id"),
            Message.conversation_id.label("conversation_id"),
        )
        .join(Conversation, Message.conversation_id == Conversation.id)
        .where(*conversation_filters)
        .cte("effective_active_messages", recursive=True)
    )
    parent = aliased(Message)
    return active_message_ids.union_all(
        select(
            parent.id.label("id"),
            parent.parent_id.label("parent_id"),
            parent.conversation_id.label("conversation_id"),
        )
        .join(
            active_message_ids,
            (parent.id == active_message_ids.c.parent_id)
            & (parent.conversation_id == active_message_ids.c.conversation_id),
        )
        .where(
            parent.is_deleted == False,  # noqa: E712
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
    message_id: uuid.UUID | None = None,
) -> Message:
    conversation_result = await db.execute(
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .with_for_update()
    )
    conversation = conversation_result.scalar_one_or_none()
    if conversation is None:
        raise MessageBranchNotFoundError("Conversation not found")

    parent_result = await db.execute(
        select(Message.id)
        .where(
            Message.id == parent_id,
            Message.conversation_id == conversation_id,
            Message.role == "user",
            Message.is_deleted == False,  # noqa: E712
        )
        .with_for_update()
    )
    parent_message_id = parent_result.scalar_one_or_none()
    if parent_message_id is None:
        raise MessageBranchNotFoundError("Parent message not found")
    if conversation.active_message_id != parent_id:
        raise MessageBranchConflictError("Parent message is no longer active")

    assistant_message = Message(
        id=message_id or uuid.uuid4(),
        conversation_id=conversation_id,
        parent_id=parent_id,
        role="assistant",
        parts=[],
        metadata_=(
            {"legacy_regen_group_id": str(regen_group_id)}
            if regen_group_id
            else {}
        ),
        status="running",
        is_deleted=False,
    )
    db.add(assistant_message)
    await db.flush()
    conversation.active_message_id = assistant_message.id
    return assistant_message
