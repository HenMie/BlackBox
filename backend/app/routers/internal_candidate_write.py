from __future__ import annotations

import asyncio
import json
import uuid
from dataclasses import dataclass
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from redis.asyncio import Redis as AsyncRedis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from taskiq import TaskiqMessage

from app.db import get_db
from app.models.conversation import Message
from app.models.vector import ChatMemoryVector
from app.redis import redis_client
from app.services.embedding import validate_and_lock_embedding_dim
from app.services.rag.compressor import run_compression
from app.services.rag.chunker import chunk_by_turns
from app.services.rag.embedding import embed_texts
from app.services.rag.writeback_source import load_effective_writeback_messages
from app.services.rag.writeback_validation import validate_embedding_vector_count
from app.services.rag.writeback import (
    _build_speaker_labels,
    _is_rebuild_in_progress,
    _resolve_profile_id,
)
from app.services.message_branch import (
    MessageBranchConflictError,
    MessageBranchNotFoundError,
    create_active_assistant_message,
)
from app.services.llm.gateway import ModelPolicy
from app.services.llm.base import UsageInfo
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    materialize_candidate_message_not_found_detail,
    rust_candidate_write_enabled,
)
from app.services.token_usage import record_usage
from app.services.token_usage_runtime import merge_usage_infos, safe_record_usage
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
    finalize: bool = True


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


class CandidateMemoryWritebackEmbedRequestPayload(BaseModel):
    user_id: uuid.UUID
    character_id: uuid.UUID
    conversation_id: uuid.UUID
    texts: list[str]


class CandidateMemoryWritebackEmbedResponsePayload(BaseModel):
    provider: str
    model: str
    vectors: list[list[float]]
    prompt_tokens: int
    cache_write_prompt_tokens: int
    cache_read_prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost: float


class CandidateMemoryVectorRecordWritePayload(BaseModel):
    user_id: uuid.UUID
    character_id: uuid.UUID
    user_profile_id: uuid.UUID | None = None
    content: str
    embedding: list[float]
    source_type: str
    chunk_metadata_json: str | None = None
    source_message_ids: list[str] | None = None


class CandidateMemoryVectorStoreRequestPayload(BaseModel):
    records: list[CandidateMemoryVectorRecordWritePayload]


class CandidateMemoryVectorStoreResponsePayload(BaseModel):
    stored_count: int


class CandidateMemoryWritebackProgressRequestPayload(BaseModel):
    user_id: uuid.UUID
    message_id: uuid.UUID
    step: str
    status: str
    detail: dict[str, Any] | None = None


class CandidateMemoryWritebackProgressResponsePayload(BaseModel):
    message_id: uuid.UUID
    step: str
    status: str


class CandidateMemoryWritebackExecuteRequestPayload(BaseModel):
    user_id: uuid.UUID
    character_id: uuid.UUID
    conversation_id: uuid.UUID
    message_ids: list[uuid.UUID]
    user_profile_id: uuid.UUID | None = None
    max_chunk_chars: int = 2000


class CandidateMemoryCompressionRequestPayload(BaseModel):
    user_id: uuid.UUID
    character_id: uuid.UUID


class CandidateMemoryCompressionResponsePayload(BaseModel):
    world_anchor_compressed: bool
    character_dynamics_compressed: int


class CandidateMemoryWritebackExecuteResponsePayload(BaseModel):
    progress_message_id: uuid.UUID | None = None
    user_profile_id: uuid.UUID | None = None
    status: str
    chunks_stored: int
    compression: CandidateMemoryCompressionResponsePayload | None = None
    error: str | None = None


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


def _raise_candidate_write_control_plane_error(err: CandidateWriteClientError) -> None:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    raise HTTPException(
        status_code=err.status_code or status.HTTP_502_BAD_GATEWAY,
        detail=detail or str(err),
    )


def _validate_candidate_write_http_error_detail(
    payload: dict[str, object],
    *,
    error_message: str,
) -> tuple[int, str]:
    status_code = payload.get("status_code")
    detail = payload.get("detail")
    if not isinstance(status_code, int) or not isinstance(detail, str):
        raise CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        )
    return status_code, detail


async def _materialize_message_not_found_detail() -> tuple[int, str]:
    payload = await materialize_candidate_message_not_found_detail()
    return _validate_candidate_write_http_error_detail(
        payload,
        error_message="Rust internal candidate-write message-not-found response validation failed",
    )


async def _load_message_or_404(
    db: AsyncSession,
    message_id: uuid.UUID,
    *,
    writable_assistant: bool = False,
) -> Message:
    statement = select(Message).where(Message.id == message_id)
    if writable_assistant:
        statement = statement.where(
            Message.role == "assistant",
            Message.is_deleted == False,  # noqa: E712
        ).with_for_update()
    result = await db.execute(statement)
    message = result.scalar_one_or_none()
    if message is None:
        if rust_candidate_write_enabled():
            try:
                status_code, detail = await _materialize_message_not_found_detail()
            except CandidateWriteClientError as err:
                _raise_candidate_write_control_plane_error(err)
            raise HTTPException(status_code=status_code, detail=detail)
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


@dataclass
class _PreparedMemoryWritebackContext:
    progress_message_id: uuid.UUID | None
    user_profile_id: uuid.UUID | None
    messages: list[Message]
    chunks: list[Any]
    skip_reason: str | None


async def _prepare_memory_writeback_context(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    conversation_id: uuid.UUID,
    message_ids: list[uuid.UUID],
    user_profile_id: uuid.UUID | None,
    max_chunk_chars: int,
) -> _PreparedMemoryWritebackContext:
    progress_message_id = message_ids[-1] if message_ids else None
    if await _is_rebuild_in_progress(db, character_id):
        return _PreparedMemoryWritebackContext(
            progress_message_id=progress_message_id,
            user_profile_id=user_profile_id,
            messages=[],
            chunks=[],
            skip_reason="rebuild_in_progress",
        )

    messages = await load_effective_writeback_messages(
        db,
        user_id=user_id,
        character_id=character_id,
        conversation_id=conversation_id,
        message_ids=message_ids,
    )
    profile_id = await _resolve_profile_id(db, conversation_id, user_profile_id)
    speaker_labels = await _build_speaker_labels(db, user_id, character_id, profile_id)
    return _PreparedMemoryWritebackContext(
        progress_message_id=messages[-1].id if messages else progress_message_id,
        user_profile_id=profile_id,
        messages=messages,
        chunks=chunk_by_turns(
            messages,
            max_chunk_chars=max_chunk_chars,
            speaker_labels=speaker_labels,
        ),
        skip_reason=None,
    )


@router.post(
    "/_internal/candidate-write/message-start",
    response_model=CandidateMessageStartResponsePayload,
)
async def candidate_write_message_start(
    body: CandidateMessageStartRequestPayload,
    db: AsyncSession = Depends(get_db),
):
    try:
        assistant_msg = await create_active_assistant_message(
            db,
            conversation_id=body.conversation_id,
            parent_id=body.parent_id,
            regen_group_id=body.regen_group_id,
        )
    except MessageBranchNotFoundError as err:
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(err)) from err
    except MessageBranchConflictError as err:
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(err)) from err
    await db.commit()
    await db.refresh(assistant_msg)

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
    message = await _load_message_or_404(
        db,
        body.assistant_message_id,
        writable_assistant=True,
    )
    lifecycle = (message.metadata_ or {}).get("_stream_lifecycle")
    if lifecycle in {"cancelled_partial", "cancelled_empty"} or (
        not body.finalize and lifecycle == "finalized"
    ):
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Assistant message is no longer writable",
        )
    message.content = body.final_content
    message.thinking = body.thinking
    metadata = body.metadata if body.metadata is not None else message.metadata_
    message.metadata_ = (
        {**(metadata or {}), "_stream_lifecycle": "finalized"}
        if body.finalize
        else metadata
    )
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
    prepared = await _prepare_memory_writeback_context(
        db,
        user_id=body.user_id,
        character_id=body.character_id,
        conversation_id=body.conversation_id,
        message_ids=body.message_ids,
        user_profile_id=body.user_profile_id,
        max_chunk_chars=body.max_chunk_chars,
    )
    if prepared.skip_reason is not None:
        return CandidateMemoryWritebackPrepareResponsePayload(
            progress_message_id=prepared.progress_message_id,
            user_profile_id=prepared.user_profile_id,
            message_count=0,
            skip_reason=prepared.skip_reason,
            record_plans=[],
        )
    record_plans = [
        CandidateMemoryVectorRecordPlanPayload(
            content=chunk.text,
            chunk_metadata_json=chunk.metadata_json(),
            source_message_ids=list(chunk.metadata.get("message_ids") or []),
            user_profile_id=prepared.user_profile_id,
        )
        for chunk in prepared.chunks
    ]
    return CandidateMemoryWritebackPrepareResponsePayload(
        progress_message_id=prepared.progress_message_id,
        user_profile_id=prepared.user_profile_id,
        message_count=len(prepared.messages),
        skip_reason=None,
        record_plans=record_plans,
    )


@router.post(
    "/_internal/candidate-write/memory-writeback-embed",
    response_model=CandidateMemoryWritebackEmbedResponsePayload,
)
async def candidate_write_memory_writeback_embed(
    body: CandidateMemoryWritebackEmbedRequestPayload,
    db: AsyncSession = Depends(get_db),
):
    if not body.texts:
        return JSONResponse(
            status_code=422,
            content={
                "error": "invalid input: memory writeback embedding texts cannot be empty",
            },
        )

    try:
        adapter = await ModelPolicy.resolve(db, body.user_id, "embedding")
        results = await asyncio.gather(*(adapter.embed(text) for text in body.texts))
        first_usage = results[0].usage
        await validate_and_lock_embedding_dim(
            db,
            body.character_id,
            embedding_dim=len(results[0].vector),
            embedding_model=first_usage.model,
        )
        usage = merge_usage_infos((result.usage for result in results), task_type="embedding")
        merged_usage = usage or first_usage
        await safe_record_usage(
            db,
            body.user_id,
            merged_usage,
            task_type="embedding",
            conversation_id=body.conversation_id,
        )
    except HTTPException as exc:
        detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": detail},
        )
    except Exception as exc:
        return JSONResponse(
            status_code=500,
            content={"error": str(exc)},
        )

    return CandidateMemoryWritebackEmbedResponsePayload(
        provider=merged_usage.provider,
        model=merged_usage.model,
        vectors=[result.vector for result in results],
        prompt_tokens=merged_usage.prompt_tokens,
        cache_write_prompt_tokens=merged_usage.cache_write_prompt_tokens,
        cache_read_prompt_tokens=merged_usage.cache_read_prompt_tokens,
        completion_tokens=merged_usage.completion_tokens,
        total_tokens=merged_usage.total_tokens,
        estimated_cost=merged_usage.estimated_cost,
    )


@router.post(
    "/_internal/candidate-write/memory-writeback-store",
    response_model=CandidateMemoryVectorStoreResponsePayload,
)
async def candidate_write_memory_writeback_store(
    body: CandidateMemoryVectorStoreRequestPayload,
    db: AsyncSession = Depends(get_db),
):
    for record in body.records:
        db.add(ChatMemoryVector(
            user_id=record.user_id,
            character_id=record.character_id,
            user_profile_id=record.user_profile_id,
            content=record.content,
            embedding=record.embedding,
            source_type=record.source_type,
            chunk_metadata=record.chunk_metadata_json,
            source_message_ids=record.source_message_ids,
        ))
    await db.commit()
    return CandidateMemoryVectorStoreResponsePayload(stored_count=len(body.records))


@router.post(
    "/_internal/candidate-write/memory-writeback-progress",
    response_model=CandidateMemoryWritebackProgressResponsePayload,
)
async def candidate_write_memory_writeback_progress(
    body: CandidateMemoryWritebackProgressRequestPayload,
):
    payload = json.dumps(
        {
            "step": body.step,
            "status": body.status,
            "detail": body.detail or {},
        }
    )
    key = f"memory_writeback:{body.user_id}:{body.message_id}"
    channel = f"writeback_progress:{body.user_id}:{body.message_id}"
    await redis_client.setex(key, 120, payload)
    await redis_client.publish(channel, payload)
    return CandidateMemoryWritebackProgressResponsePayload(
        message_id=body.message_id,
        step=body.step,
        status=body.status,
    )


@router.post(
    "/_internal/candidate-write/memory-writeback-compress",
    response_model=CandidateMemoryCompressionResponsePayload,
)
async def candidate_write_memory_writeback_compress(
    body: CandidateMemoryCompressionRequestPayload,
    db: AsyncSession = Depends(get_db),
):
    compression = await run_compression(db, body.user_id, body.character_id)
    return CandidateMemoryCompressionResponsePayload(**compression)


@router.post(
    "/_internal/candidate-write/memory-writeback-execute",
    response_model=CandidateMemoryWritebackExecuteResponsePayload,
)
async def candidate_write_memory_writeback_execute(
    body: CandidateMemoryWritebackExecuteRequestPayload,
    db: AsyncSession = Depends(get_db),
):
    prepared = await _prepare_memory_writeback_context(
        db,
        user_id=body.user_id,
        character_id=body.character_id,
        conversation_id=body.conversation_id,
        message_ids=body.message_ids,
        user_profile_id=body.user_profile_id,
        max_chunk_chars=body.max_chunk_chars,
    )
    if prepared.skip_reason is not None:
        return CandidateMemoryWritebackExecuteResponsePayload(
            progress_message_id=prepared.progress_message_id,
            user_profile_id=prepared.user_profile_id,
            status="skipped_rebuild_in_progress",
            chunks_stored=0,
            compression=None,
            error=None,
        )
    if not prepared.messages:
        return CandidateMemoryWritebackExecuteResponsePayload(
            progress_message_id=prepared.progress_message_id,
            user_profile_id=prepared.user_profile_id,
            status="no_messages",
            chunks_stored=0,
            compression=None,
            error=None,
        )
    if not prepared.chunks:
        return CandidateMemoryWritebackExecuteResponsePayload(
            progress_message_id=prepared.progress_message_id,
            user_profile_id=prepared.user_profile_id,
            status="no_chunks",
            chunks_stored=0,
            compression=None,
            error=None,
        )

    try:
        vectors = await embed_texts(
            db,
            body.user_id,
            body.character_id,
            [chunk.text for chunk in prepared.chunks],
        )
        validate_embedding_vector_count(
            expected=len(prepared.chunks),
            actual=len(vectors),
        )
    except Exception as exc:
        return CandidateMemoryWritebackExecuteResponsePayload(
            progress_message_id=prepared.progress_message_id,
            user_profile_id=prepared.user_profile_id,
            status="embedding_error",
            chunks_stored=0,
            compression=None,
            error=str(exc),
        )

    stored = 0
    for chunk, vector in zip(prepared.chunks, vectors):
        chunk_source_ids = chunk.metadata.get("message_ids")
        if prepared.user_profile_id:
            chunk.metadata["user_profile_id"] = str(prepared.user_profile_id)
        db.add(ChatMemoryVector(
            user_id=body.user_id,
            character_id=body.character_id,
            user_profile_id=prepared.user_profile_id,
            content=chunk.text,
            embedding=vector,
            source_type="chat",
            chunk_metadata=chunk.metadata_json(),
            source_message_ids=chunk_source_ids,
        ))
        stored += 1
    await db.commit()

    try:
        compression = await run_compression(db, body.user_id, body.character_id)
    except Exception as exc:
        return CandidateMemoryWritebackExecuteResponsePayload(
            progress_message_id=prepared.progress_message_id,
            user_profile_id=prepared.user_profile_id,
            status="partial_error",
            chunks_stored=stored,
            compression=None,
            error=str(exc),
        )

    return CandidateMemoryWritebackExecuteResponsePayload(
        progress_message_id=prepared.progress_message_id,
        user_profile_id=prepared.user_profile_id,
        status="ok",
        chunks_stored=stored,
        compression=CandidateMemoryCompressionResponsePayload(**compression),
        error=None,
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
