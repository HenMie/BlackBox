from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from redis.asyncio import Redis as AsyncRedis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from taskiq import TaskiqMessage

from app.db import get_db
from app.models.conversation import Message
from app.services.rag.chunker import chunk_by_turns
from app.services.rag.writeback import (
    _build_speaker_labels,
    _is_rebuild_in_progress,
    _resolve_profile_id,
)
from app.services.chat import deactivate_siblings
from app.services.llm.base import UsageInfo
from app.services.token_usage import record_usage
from app.taskiq_broker import broker as taskiq_broker

router = APIRouter(tags=["internal-candidate-write"])

_MEMORY_WRITEBACK_TASK_NAME = "app.services.rag.writeback:memory_writeback_task"


class TokenUsageLedgerWritePayload(BaseModel):
    user_id: uuid.UUID
    conversation_id: uuid.UUID | None = None
    model_preset_id: uuid.UUID | None = None
    provider: str
    model: str
    task_type: str
    prompt_tokens: int
    cache_write_prompt_tokens: int
    cache_read_prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost: float


class MemoryWritebackCommandPayload(BaseModel):
    user_id: uuid.UUID
    character_id: uuid.UUID
    conversation_id: uuid.UUID
    user_profile_id: uuid.UUID | None = None
    message_ids: list[uuid.UUID]


class ChatStreamWritePlanPayload(BaseModel):
    assistant_message_id: uuid.UUID
    token_usage: TokenUsageLedgerWritePayload
    memory_writeback: MemoryWritebackCommandPayload | None = None


class CandidateTokenLedgerEntryPayload(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID | None = None
    provider: str
    model: str
    task_type: str
    prompt_tokens: int
    cache_write_prompt_tokens: int
    cache_read_prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    has_split_cache_tokens: bool


class CandidateMessageStartRequestPayload(BaseModel):
    conversation_id: uuid.UUID
    parent_id: uuid.UUID
    regen_group_id: uuid.UUID | None = None


class CandidateMessageStartResponsePayload(BaseModel):
    message_id: uuid.UUID
    conversation_id: uuid.UUID
    role: str
    regen_group_id: uuid.UUID | None = None


class CandidateMessageContentRequestPayload(BaseModel):
    assistant_message_id: uuid.UUID
    final_content: str
    thinking: str | None = None
    metadata: dict[str, Any] | None = None


class CandidateMessageContentResponsePayload(BaseModel):
    assistant_message_id: uuid.UUID


class CandidateMemoryUpdateEventPayload(BaseModel):
    message_id: uuid.UUID
    status: str


class CandidateMemoryWritebackRequestPayload(BaseModel):
    message_id: uuid.UUID
    command: MemoryWritebackCommandPayload


class CandidateMemoryWritebackPrepareRequestPayload(BaseModel):
    user_id: uuid.UUID
    character_id: uuid.UUID
    conversation_id: uuid.UUID
    message_ids: list[uuid.UUID]
    user_profile_id: uuid.UUID | None = None
    max_chunk_chars: int = 2000


class CandidateMemoryVectorRecordPlanPayload(BaseModel):
    content: str
    chunk_metadata_json: str
    source_message_ids: list[str]
    user_profile_id: uuid.UUID | None = None


class CandidateMemoryWritebackPrepareResponsePayload(BaseModel):
    progress_message_id: uuid.UUID | None = None
    user_profile_id: uuid.UUID | None = None
    message_count: int
    skip_reason: str | None = None
    record_plans: list[CandidateMemoryVectorRecordPlanPayload]


class CandidateTokenUsageEventPayload(BaseModel):
    provider: str
    model: str
    prompt_tokens: int
    cache_write_prompt_tokens: int
    cache_read_prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost: float


class CandidateChatFinalizeRequestPayload(BaseModel):
    assistant_message_id: uuid.UUID
    final_content: str
    thinking: str | None = None
    metadata: dict[str, Any] | None = None
    plan: ChatStreamWritePlanPayload


class CandidateChatFinalizeResponsePayload(BaseModel):
    assistant_message_id: uuid.UUID
    token_usage_event: CandidateTokenUsageEventPayload
    memory_update_event: CandidateMemoryUpdateEventPayload | None = None


async def _load_message_or_404(
    db: AsyncSession,
    message_id: uuid.UUID,
) -> Message:
    result = await db.execute(select(Message).where(Message.id == message_id))
    message = result.scalar_one_or_none()
    if message is None:
        raise HTTPException(status_code=404, detail="Message not found")
    return message


def _usage_from_payload(payload: TokenUsageLedgerWritePayload) -> UsageInfo:
    return UsageInfo(
        provider=payload.provider,
        model=payload.model,
        task_type=payload.task_type,
        model_preset_id=payload.model_preset_id,
        prompt_tokens=payload.prompt_tokens,
        cache_write_prompt_tokens=payload.cache_write_prompt_tokens,
        cache_read_prompt_tokens=payload.cache_read_prompt_tokens,
        completion_tokens=payload.completion_tokens,
        total_tokens=payload.total_tokens,
        estimated_cost=payload.estimated_cost,
    )


async def _enqueue_memory_writeback(command: MemoryWritebackCommandPayload) -> None:
    task_message = TaskiqMessage(
        task_id=str(uuid.uuid4()),
        task_name=_MEMORY_WRITEBACK_TASK_NAME,
        labels={},
        args=[],
        kwargs={
            "user_id": str(command.user_id),
            "character_id": str(command.character_id),
            "conversation_id": str(command.conversation_id),
            "user_profile_id": (
                str(command.user_profile_id) if command.user_profile_id else None
            ),
            "message_ids": [str(item) for item in command.message_ids],
        },
    )
    broker_message = taskiq_broker.formatter.dumps(task_message)
    queue_name = broker_message.labels.get("queue_name") or taskiq_broker.queue_name
    async with AsyncRedis(connection_pool=taskiq_broker.connection_pool) as conn:
        await conn.lpush(queue_name, broker_message.message)


async def _record_token_usage_ledger(
    db: AsyncSession,
    payload: TokenUsageLedgerWritePayload,
):
    usage = _usage_from_payload(payload)
    return await record_usage(
        db,
        payload.user_id,
        usage,
        conversation_id=payload.conversation_id,
    )


async def _load_candidate_messages(
    db: AsyncSession,
    message_ids: list[uuid.UUID],
) -> list[Message]:
    result = await db.execute(
        select(Message)
        .where(
            Message.id.in_(message_ids),
            Message.is_deleted == False,  # noqa: E712
        )
        .order_by(Message.created_at)
    )
    return list(result.scalars().all())


@router.post(
    "/_internal/candidate-write/message-start",
    response_model=CandidateMessageStartResponsePayload,
)
async def candidate_write_message_start(
    body: CandidateMessageStartRequestPayload,
    db: AsyncSession = Depends(get_db),
):
    assistant_msg = Message(
        conversation_id=body.conversation_id,
        parent_id=body.parent_id,
        regen_group_id=body.regen_group_id,
        role="assistant",
        content="",
        is_active=True,
        is_deleted=False,
    )
    db.add(assistant_msg)
    await db.commit()
    await db.refresh(assistant_msg)

    await deactivate_siblings(
        db,
        body.parent_id,
        body.conversation_id,
        assistant_msg.id,
    )
    await db.commit()

    return CandidateMessageStartResponsePayload(
        message_id=assistant_msg.id,
        conversation_id=assistant_msg.conversation_id,
        role=assistant_msg.role,
        regen_group_id=assistant_msg.regen_group_id,
    )


@router.post(
    "/_internal/candidate-write/message-content",
    response_model=CandidateMessageContentResponsePayload,
)
async def candidate_write_message_content(
    body: CandidateMessageContentRequestPayload,
    db: AsyncSession = Depends(get_db),
):
    message = await _load_message_or_404(db, body.assistant_message_id)
    message.content = body.final_content
    message.thinking = body.thinking
    if body.metadata is not None:
        message.metadata_ = body.metadata
    await db.commit()
    return CandidateMessageContentResponsePayload(
        assistant_message_id=message.id,
    )


@router.post(
    "/_internal/candidate-write/token-usage",
    response_model=CandidateTokenLedgerEntryPayload,
)
async def candidate_write_token_usage(
    body: ChatStreamWritePlanPayload,
    db: AsyncSession = Depends(get_db),
):
    ledger = await _record_token_usage_ledger(db, body.token_usage)
    await db.commit()
    return CandidateTokenLedgerEntryPayload(
        id=ledger.id,
        conversation_id=ledger.conversation_id,
        provider=ledger.provider,
        model=ledger.model,
        task_type=ledger.task_type,
        prompt_tokens=ledger.prompt_tokens,
        cache_write_prompt_tokens=ledger.cache_write_prompt_tokens,
        cache_read_prompt_tokens=ledger.cache_read_prompt_tokens,
        completion_tokens=ledger.completion_tokens,
        total_tokens=ledger.total_tokens,
        has_split_cache_tokens=ledger.has_split_cache_tokens,
    )


@router.post(
    "/_internal/candidate-write/memory-writeback",
    response_model=CandidateMemoryUpdateEventPayload,
)
async def candidate_write_memory_writeback(
    body: CandidateMemoryWritebackRequestPayload,
):
    await _enqueue_memory_writeback(body.command)
    return CandidateMemoryUpdateEventPayload(
        message_id=body.message_id,
        status="enqueued",
    )


@router.post(
    "/_internal/candidate-write/memory-writeback-prepare",
    response_model=CandidateMemoryWritebackPrepareResponsePayload,
)
async def candidate_write_memory_writeback_prepare(
    body: CandidateMemoryWritebackPrepareRequestPayload,
    db: AsyncSession = Depends(get_db),
):
    if await _is_rebuild_in_progress(db, body.character_id):
        return CandidateMemoryWritebackPrepareResponsePayload(
            progress_message_id=body.message_ids[-1] if body.message_ids else None,
            user_profile_id=body.user_profile_id,
            message_count=0,
            skip_reason="rebuild_in_progress",
            record_plans=[],
        )

    messages = await _load_candidate_messages(db, body.message_ids)
    profile_id = await _resolve_profile_id(db, body.conversation_id, body.user_profile_id)
    speaker_labels = await _build_speaker_labels(db, body.user_id, body.character_id, profile_id)
    chunks = chunk_by_turns(
        messages,
        max_chunk_chars=body.max_chunk_chars,
        speaker_labels=speaker_labels,
    )
    record_plans = [
        CandidateMemoryVectorRecordPlanPayload(
            content=chunk.text,
            chunk_metadata_json=chunk.metadata_json(),
            source_message_ids=list(chunk.metadata.get("message_ids") or []),
            user_profile_id=profile_id,
        )
        for chunk in chunks
    ]
    return CandidateMemoryWritebackPrepareResponsePayload(
        progress_message_id=messages[-1].id if messages else None,
        user_profile_id=profile_id,
        message_count=len(messages),
        skip_reason=None,
        record_plans=record_plans,
    )


@router.post(
    "/_internal/candidate-write/chat-finalize",
    response_model=CandidateChatFinalizeResponsePayload,
)
async def candidate_write_chat_finalize(
    body: CandidateChatFinalizeRequestPayload,
    db: AsyncSession = Depends(get_db),
):
    message = await _load_message_or_404(db, body.assistant_message_id)
    message.content = body.final_content
    message.thinking = body.thinking
    message.metadata_ = body.metadata

    ledger = await _record_token_usage_ledger(db, body.plan.token_usage)

    memory_update_event = None
    if body.plan.memory_writeback is not None:
        await _enqueue_memory_writeback(body.plan.memory_writeback)
        memory_update_event = CandidateMemoryUpdateEventPayload(
            message_id=message.id,
            status="enqueued",
        )

    await db.commit()

    return CandidateChatFinalizeResponsePayload(
        assistant_message_id=message.id,
        token_usage_event=CandidateTokenUsageEventPayload(
            provider=ledger.provider,
            model=ledger.model,
            prompt_tokens=ledger.prompt_tokens,
            cache_write_prompt_tokens=ledger.cache_write_prompt_tokens,
            cache_read_prompt_tokens=ledger.cache_read_prompt_tokens,
            completion_tokens=ledger.completion_tokens,
            total_tokens=ledger.total_tokens,
            estimated_cost=body.plan.token_usage.estimated_cost,
        ),
        memory_update_event=memory_update_event,
    )
