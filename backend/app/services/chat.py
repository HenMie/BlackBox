from __future__ import annotations

import json
import uuid
from typing import AsyncIterator

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import Conversation, Message, MessageMedia
from app.services.llm.base import LLMMessage
from app.services.llm.gateway import ModelPolicy
from app.services.prompt import (
    assemble_prompt,
    load_active_template_blocks,
    rendered_blocks_to_text,
)
from app.services.sticker import build_sticker_context_from_meta, resolve_sticker_markers


def _sse_event(event: str, data: dict, event_id: str | None = None) -> str:
    """Format a single SSE event."""
    parts = []
    if event_id:
        parts.append(f"id: {event_id}")
    parts.append(f"event: {event}")
    parts.append(f"data: {json.dumps(data, ensure_ascii=False)}")
    parts.append("")
    parts.append("")
    return "\n".join(parts)


async def load_conversation_messages(
    db: AsyncSession,
    conversation_id: uuid.UUID,
) -> list[Message]:
    """Load the active message chain for a conversation (following is_active path)."""
    result = await db.execute(
        select(Message).where(
            Message.conversation_id == conversation_id,
            Message.is_active == True,  # noqa: E712
            Message.is_deleted == False,  # noqa: E712
        ).order_by(Message.created_at)
    )
    return list(result.scalars().all())


def build_llm_messages(
    messages: list[Message],
    system_prompt: str | None = None,
) -> list[LLMMessage]:
    """Convert DB messages to LLMMessage format for the adapter.

    If a message has sticker metadata, inject sticker context so the AI
    understands what the user sent.
    """
    llm_messages = []
    if system_prompt:
        llm_messages.append(LLMMessage(role="system", content=system_prompt))
    for msg in messages:
        content = msg.content or ""

        # Inject sticker context for messages with sticker metadata (12.3)
        meta = msg.metadata_ or {}
        if meta.get("sticker_label"):
            ctx = build_sticker_context_from_meta(meta)
            content = f"{ctx}\n{content}" if content else ctx

        if content:
            llm_messages.append(LLMMessage(role=msg.role, content=content))
    return llm_messages


async def stream_chat_response(
    db: AsyncSession,
    user_id: uuid.UUID,
    conversation: Conversation,
    parent_message: Message,
    *,
    regen_group_id: uuid.UUID | None = None,
) -> AsyncIterator[str]:
    """Stream an AI response as SSE events.

    Used for both normal message send and regeneration.
    Flow: message_start -> N content_chunks -> token_usage -> done

    Args:
        parent_message: The message to attach the assistant reply to (user msg or regen parent).
        regen_group_id: If set, marks this as a regeneration in the given group.
    """
    assistant_msg = Message(
        conversation_id=conversation.id,
        parent_id=parent_message.id,
        regen_group_id=regen_group_id,
        role="assistant",
        content="",
        is_active=True,
    )
    db.add(assistant_msg)
    await db.commit()
    await db.refresh(assistant_msg)

    # Deactivate sibling assistant messages at the same branch point
    await deactivate_siblings(db, parent_message.id, conversation.id, assistant_msg.id)
    await db.commit()

    event_seq = 0

    # message_start
    event_seq += 1
    start_data: dict = {
        "message_id": str(assistant_msg.id),
        "conversation_id": str(conversation.id),
        "role": "assistant",
    }
    if regen_group_id:
        start_data["regen_group_id"] = str(regen_group_id)
    yield _sse_event("message_start", start_data, event_id=str(event_seq))

    # Stream content from LLM
    collected_content: list[str] = []
    try:
        adapter = await ModelPolicy.resolve(db, user_id, "main_chat")
        history = await load_conversation_messages(db, conversation.id)

        # Load and assemble prompt template (9.4)
        blocks = await load_active_template_blocks(
            db, user_id, conversation.character_id, scope="chat",
        )
        system_prompt: str | None = None
        if blocks:
            rendered = assemble_prompt(blocks)
            system_prompt = rendered_blocks_to_text(rendered)

        llm_messages = build_llm_messages(history, system_prompt=system_prompt)

        async for chunk in adapter.stream(llm_messages):
            collected_content.append(chunk)
            event_seq += 1
            yield _sse_event("content_chunk", {
                "message_id": str(assistant_msg.id),
                "content": chunk,
            }, event_id=str(event_seq))

        assistant_msg.content = "".join(collected_content)

        # Resolve [sticker:keyword] markers in AI output (12.2)
        cleaned_text, matched_stickers = await resolve_sticker_markers(
            db, user_id, assistant_msg.content,
        )
        if matched_stickers:
            assistant_msg.content = cleaned_text
            for i, sticker in enumerate(matched_stickers):
                db.add(MessageMedia(
                    message_id=assistant_msg.id,
                    media_asset_id=sticker.media_asset_id,
                    display_order=i,
                ))
            assistant_msg.metadata_ = {
                **(assistant_msg.metadata_ or {}),
                "sticker_ids": [str(s.id) for s in matched_stickers],
            }

        await db.commit()

        event_seq += 1
        yield _sse_event("token_usage", {
            "provider": adapter.provider,
            "model": adapter.model,
        }, event_id=str(event_seq))

    except Exception as e:
        assistant_msg.content = "".join(collected_content) or None
        await db.commit()

        event_seq += 1
        yield _sse_event("error", {
            "message_id": str(assistant_msg.id),
            "error": str(e),
        }, event_id=str(event_seq))

    # done
    event_seq += 1
    yield _sse_event("done", {
        "message_id": str(assistant_msg.id),
    }, event_id=str(event_seq))


async def deactivate_siblings(
    db: AsyncSession,
    parent_id: uuid.UUID | None,
    conversation_id: uuid.UUID,
    keep_active_id: uuid.UUID,
) -> None:
    """Set is_active=False on all sibling messages with the same parent, except keep_active_id."""
    result = await db.execute(
        select(Message).where(
            Message.conversation_id == conversation_id,
            Message.parent_id == parent_id if parent_id else Message.parent_id.is_(None),
            Message.id != keep_active_id,
            Message.is_active == True,  # noqa: E712
        )
    )
    for sibling in result.scalars().all():
        sibling.is_active = False
