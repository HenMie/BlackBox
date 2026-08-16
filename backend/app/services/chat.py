from __future__ import annotations

import asyncio
import json
import logging
import re
import uuid
from typing import AsyncIterator

import anyio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_character import AICharacter
from app.models.conversation import Conversation, Message, MessageMedia
from app.schemas.character import normalize_memory_recall_config
from app.services.llm.base import (
    LLMAdapter,
    LLMMessage,
    UsageInfo,
)
from app.services.llm.gateway import ModelPolicy
from app.services.message_branch import (
    MessageBranchConflictError,
    MessageBranchNotFoundError,
    create_active_assistant_message,
    effective_active_message_ids_query,
)
from app.services.prompt import (
    assemble_prompt,
    collect_template_params,
    get_int_param,
    load_bound_template_blocks,
    load_template_config,
    rendered_blocks_to_messages,
    rendered_blocks_to_text,
)
from app.services.rag.embedding import embed_text
from app.services.rag.retriever import format_retrieved_context, retrieve
from app.services.rag.trigger import load_memory_context, load_recent_summaries, load_summaries_for_vector_hits
from app.services.rag.query_rewriter import rewrite_query
from app.services.prompt_variables import build_variable_context
from app.services.user_profile import load_user_profile_context as _load_user_profile_context
from app.services.image_gen import execute_image_job, parse_image_tags, process_image_tags
from app.services.prompt_metrics import (
    summarize_single_text_metric,
    summarize_text_metrics,
)
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    cancel_candidate_message_stream,
    create_candidate_message_start,
    enqueue_candidate_memory_writeback,
    materialize_candidate_message_not_found_detail,
    persist_candidate_message_content,
    record_candidate_token_usage,
    rust_candidate_write_enabled,
)
from app.services.sticker import build_sticker_context_from_meta, resolve_sticker_markers
from app.services.token_usage_runtime import RuntimeUsageService

logger = logging.getLogger(__name__)

_STREAM_LIFECYCLE_KEY = "_stream_lifecycle"
_STREAM_FINALIZED = "finalized"
_STREAM_CANCELLED_PARTIAL = "cancelled_partial"
_STREAM_CANCELLED_EMPTY = "cancelled_empty"


def _with_stream_lifecycle(
    metadata: dict | None,
    state: str,
) -> dict:
    return {**(metadata or {}), _STREAM_LIFECYCLE_KEY: state}


async def _finalize_cancelled_stream(
    db: AsyncSession,
    *,
    assistant_message_id: uuid.UUID,
    conversation_id: uuid.UUID,
    parent_message_id: uuid.UUID,
    partial_content: str,
    thinking: str | None,
    restore_message_id: uuid.UUID | None,
) -> str:
    """Persist visible partial output or remove an empty stream placeholder."""
    await db.rollback()
    conversation_result = await db.execute(
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .with_for_update()
    )
    conversation = conversation_result.scalar_one_or_none()
    if conversation is None:
        await db.rollback()
        return "already_absent"

    parent_result = await db.execute(
        select(Message)
        .where(
            Message.id == parent_message_id,
            Message.conversation_id == conversation_id,
            Message.role == "user",
        )
        .with_for_update()
    )
    parent_message = parent_result.scalar_one_or_none()
    if parent_message is None:
        await db.rollback()
        return "already_absent"

    siblings_result = await db.execute(
        select(Message)
        .where(
            Message.conversation_id == conversation_id,
            Message.parent_id == parent_message_id,
        )
        .order_by(Message.id)
        .with_for_update()
    )
    siblings = list(siblings_result.scalars().all())
    assistant_message = next(
        (message for message in siblings if message.id == assistant_message_id),
        None,
    )
    if (
        assistant_message is None
        or assistant_message.role != "assistant"
        or assistant_message.is_deleted
    ):
        await db.rollback()
        return "already_absent"
    lifecycle = (assistant_message.metadata_ or {}).get(_STREAM_LIFECYCLE_KEY)
    if assistant_message.content or assistant_message.thinking or lifecycle == _STREAM_FINALIZED:
        await db.rollback()
        return "already_finalized"

    if partial_content or thinking:
        assistant_message.content = partial_content
        assistant_message.thinking = thinking
        assistant_message.status = "cancelled"
        assistant_message.metadata_ = _with_stream_lifecycle(
            assistant_message.metadata_,
            _STREAM_CANCELLED_PARTIAL,
        )
        await db.commit()
        return "partial_persisted"

    assistant_message.is_deleted = True
    assistant_message.status = "cancelled"
    assistant_message.metadata_ = _with_stream_lifecycle(
        assistant_message.metadata_,
        _STREAM_CANCELLED_EMPTY,
    )

    if not parent_message.is_deleted and restore_message_id is not None:
        restore_message = next(
            (
                sibling
                for sibling in siblings
                if sibling.id == restore_message_id
                and sibling.role == "assistant"
                and sibling.regen_group_id == assistant_message.regen_group_id
                and not sibling.is_deleted
            ),
            None,
        )
        conversation.active_message_id = (
            restore_message.id if restore_message is not None else parent_message.id
        )
    elif conversation.active_message_id == assistant_message_id:
        conversation.active_message_id = parent_message.id

    await db.commit()
    return "soft_deleted"


async def _finalize_stream_cancellation(
    db: AsyncSession,
    *,
    candidate_write_active: bool,
    assistant_message_id: uuid.UUID,
    conversation_id: uuid.UUID,
    parent_message_id: uuid.UUID,
    partial_content: str,
    thinking: str | None,
    restore_message_id: uuid.UUID | None,
) -> None:
    if candidate_write_active:
        await cancel_candidate_message_stream(
            assistant_message_id=assistant_message_id,
            conversation_id=conversation_id,
            parent_message_id=parent_message_id,
            partial_content=partial_content,
            thinking=thinking,
            restore_message_id=restore_message_id,
        )
        await db.rollback()
        return

    await _finalize_cancelled_stream(
        db,
        assistant_message_id=assistant_message_id,
        conversation_id=conversation_id,
        parent_message_id=parent_message_id,
        partial_content=partial_content,
        thinking=thinking,
        restore_message_id=restore_message_id,
    )


def _serialize_token_usage(usage: UsageInfo) -> dict:
    return {
        "provider": usage.provider,
        "model": usage.model,
        "prompt_tokens": usage.prompt_tokens,
        "cache_write_prompt_tokens": usage.cache_write_prompt_tokens,
        "cache_read_prompt_tokens": usage.cache_read_prompt_tokens,
        "completion_tokens": usage.completion_tokens,
        "total_tokens": usage.total_tokens,
        "estimated_cost": usage.estimated_cost,
    }


def _validate_message_http_error_detail(
    payload: dict[str, object],
    *,
    error_message: str,
) -> str:
    status_code = payload.get("status_code")
    detail = payload.get("detail")
    if not isinstance(status_code, int) or not isinstance(detail, str):
        raise CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        )
    return detail


async def _materialize_message_not_found_detail() -> str:
    payload = await materialize_candidate_message_not_found_detail()
    return _validate_message_http_error_detail(
        payload,
        error_message="Rust chat message-not-found response validation failed",
    )


async def load_user_profile_context(
    db: AsyncSession,
    user_id: uuid.UUID,
    user_profile_id: uuid.UUID | None = None,
) -> dict[str, str]:
    """Compatibility wrapper kept for tests that monkeypatch this symbol."""
    return await _load_user_profile_context(db, user_id, user_profile_id)


async def load_conversation_messages(
    db: AsyncSession,
    conversation_id: uuid.UUID,
) -> list[Message]:
    """Load the effective active message chain for a conversation."""
    effective_active_message_ids = effective_active_message_ids_query(conversation_id)
    result = await db.execute(
        select(Message)
        .join(
            effective_active_message_ids,
            Message.id == effective_active_message_ids.c.id,
        )
        .order_by(Message.created_at)
    )
    return list(result.scalars().all())


async def load_message_by_id(
    db: AsyncSession,
    message_id: uuid.UUID,
) -> Message:
    result = await db.execute(
        select(Message).where(Message.id == message_id)
    )
    message = result.scalar_one_or_none()
    if message is None:
        if rust_candidate_write_enabled():
            detail = await _materialize_message_not_found_detail()
            raise RuntimeError(detail)
        raise RuntimeError(f"Message {message_id} not found after candidate write")
    return message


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
        if meta.get("sticker_tags") or meta.get("sticker_label"):
            ctx = build_sticker_context_from_meta(meta)
            content = f"{ctx}\n{content}" if content else ctx

        if content:
            llm_messages.append(LLMMessage(role=msg.role, content=content))
    return llm_messages


def _build_current_user_input(message: Message) -> str:
    """Build the current user input text for template variable injection."""
    content = message.content or ""
    meta = message.metadata_ or {}
    if meta.get("sticker_tags") or meta.get("sticker_label"):
        ctx = build_sticker_context_from_meta(meta)
        content = f"{ctx}\n{content}" if content else ctx
    return content.strip()


def _summary_identity(summary: dict) -> tuple[str, int | None, int | None, str]:
    return (
        str(summary.get("conversation_id") or ""),
        summary.get("turn_start"),
        summary.get("turn_end"),
        str(summary.get("summary") or ""),
    )


def _dedupe_summaries(
    summaries: list[dict],
    *,
    limit: int | None = None,
    seen: set[tuple[str, int | None, int | None, str]] | None = None,
) -> list[dict]:
    known = seen if seen is not None else set()
    unique: list[dict] = []
    for summary in summaries:
        identity = _summary_identity(summary)
        if identity in known:
            continue
        known.add(identity)
        unique.append(summary)
        if limit is not None and len(unique) >= limit:
            break
    return unique


async def _create_assistant_placeholder(
    db: AsyncSession,
    *,
    candidate_write_active: bool,
    conversation: Conversation,
    parent_message: Message,
    regen_group_id: uuid.UUID | None,
    message_id: uuid.UUID | None,
) -> Message:
    if candidate_write_active:
        start_payload = await create_candidate_message_start(
            conversation_id=conversation.id,
            parent_id=parent_message.id,
            regen_group_id=regen_group_id,
            message_id=message_id,
        )
        return await load_message_by_id(
            db,
            uuid.UUID(start_payload["message_id"]),
        )

    assistant_message = await create_active_assistant_message(
        db,
        conversation_id=conversation.id,
        parent_id=parent_message.id,
        regen_group_id=regen_group_id,
        message_id=message_id,
    )
    await db.commit()
    await db.refresh(assistant_message)
    return assistant_message


def _append_chat_section(sections: list[str], title: str, lines: list[str]) -> None:
    filtered = [line for line in lines if line]
    if filtered:
        sections.append(f"{title}\n" + "\n".join(filtered))


def _format_related_memories(chunks: list, contextual_summaries: list[dict] | None = None) -> str:
    if not chunks:
        return ""
    if not contextual_summaries:
        return format_retrieved_context(chunks)

    summary_map: dict[int, dict[str, list[str]]] = {}
    for item in contextual_summaries:
        chunk_index = item.get("chunk_index")
        position = item.get("position")
        summary_text = str(item.get("summary") or "").strip()
        if not isinstance(chunk_index, int) or position not in {"before", "after"} or not summary_text:
            continue
        slots = summary_map.setdefault(chunk_index, {"before": [], "after": []})
        slots[position].append(summary_text)

    groups: list[str] = []
    for chunk_index, chunk in enumerate(chunks):
        slots = summary_map.get(chunk_index, {"before": [], "after": []})
        lines: list[str] = []
        for summary_text in slots["before"]:
            lines.append(f"[Context Summary] {summary_text}")
        if chunk.content:
            lines.append(f"[Matched Chat] {chunk.content}")
        for summary_text in slots["after"]:
            lines.append(f"[Context Summary] {summary_text}")
        if lines:
            groups.append("\n".join(lines))

    return "\n\n".join(groups) if groups else format_retrieved_context(chunks)


async def stream_chat_response(
    db: AsyncSession,
    user_id: uuid.UUID,
    conversation: Conversation,
    parent_message: Message,
    *,
    regen_group_id: uuid.UUID | None = None,
    cancel_restore_message_id: uuid.UUID | None = None,
    user_timezone: str | None = None,
    assistant_message_id: uuid.UUID | None = None,
) -> AsyncIterator[dict]:
    """Stream an AI response as SSE events.

    Used for both normal message send and regeneration.
    Flow: message_start -> N content_chunks -> token_usage -> done

    Args:
        parent_message: The message to attach the assistant reply to (user msg or regen parent).
        regen_group_id: If set, marks this as a regeneration in the given group.
        cancel_restore_message_id: Regenerated message to reactivate if cancellation stays empty.
    """
    candidate_write_active = rust_candidate_write_enabled()
    creation_task = asyncio.create_task(
        _create_assistant_placeholder(
            db,
            candidate_write_active=candidate_write_active,
            conversation=conversation,
            parent_message=parent_message,
            regen_group_id=regen_group_id,
            message_id=assistant_message_id,
        )
    )
    try:
        with anyio.CancelScope(shield=True):
            assistant_msg = await asyncio.shield(creation_task)
    except (
        CandidateWriteClientError,
        MessageBranchConflictError,
        MessageBranchNotFoundError,
    ) as err:
        await db.rollback()
        detail = str(err)
        if isinstance(err, CandidateWriteClientError) and isinstance(err.body, dict):
            detail = str(err.body.get("error") or err.body.get("detail") or detail)
        yield {
            "event": "error",
            "data": json.dumps(
                {"message_id": None, "error": detail},
                ensure_ascii=False,
            ),
            "id": "1",
        }
        yield {
            "event": "done",
            "data": json.dumps({"message_id": None}, ensure_ascii=False),
            "id": "2",
        }
        return
    except asyncio.CancelledError:
        with anyio.CancelScope(shield=True):
            try:
                assistant_msg = await creation_task
                await _finalize_stream_cancellation(
                    db,
                    candidate_write_active=candidate_write_active,
                    assistant_message_id=assistant_msg.id,
                    conversation_id=conversation.id,
                    parent_message_id=parent_message.id,
                    partial_content="",
                    thinking=None,
                    restore_message_id=cancel_restore_message_id,
                )
            except Exception:
                logger.exception(
                    "stream creation cancellation finalization failed for conversation=%s",
                    conversation.id,
                )
        raise
    assistant_msg_id = assistant_msg.id

    event_seq = 0

    collected_content: list[str] = []
    collected_thinking: list[str] = []
    finalized_content: str | None = None
    stream_content_finalized = False
    content_write_delegated = False
    try:
        # message_start
        event_seq += 1
        start_data: dict = {
            "message_id": str(assistant_msg.id),
            "conversation_id": str(conversation.id),
            "role": "assistant",
        }
        if regen_group_id:
            start_data["regen_group_id"] = str(regen_group_id)
        yield {"event": "message_start", "data": json.dumps(start_data, ensure_ascii=False), "id": str(event_seq)}

        # Stream content from LLM
        history = await load_conversation_messages(db, conversation.id)

        # Load AI character for memory toggle checks (8.8)
        char_result = await db.execute(
            select(AICharacter).where(
                AICharacter.id == conversation.character_id,
                AICharacter.user_id == user_id,
            )
        )
        character = char_result.scalar_one_or_none()
        recall_enabled = character.memory_recall_enabled if character else False
        write_enabled = character.memory_write_enabled if character else False
        recall_visible_in_chat = (
            character.memory_recall_visible_in_chat if character else False
        )
        write_visible_in_chat = (
            character.memory_write_visible_in_chat if character else False
        )

        recall_cfg = normalize_memory_recall_config(
            character.memory_recall_config if character else None
        ).model_dump()

        # Load template config for preset-based adapter resolution
        tmpl_config = await load_template_config(
            db, user_id, conversation.character_id, scope="chat",
        )

        # Resolve LLM adapter: preset from template config takes priority,
        # then fall back to user's per-task-type model profile.
        adapter: LLMAdapter | None = None
        if tmpl_config.get("model_preset_id"):
            adapter = await ModelPolicy.resolve_from_preset(
                db,
                tmpl_config["model_preset_id"],
                user_id=user_id,
            )
        if adapter is None:
            adapter = await ModelPolicy.resolve(db, user_id, "main_chat")

        # Load and assemble prompt template (9.4)
        blocks = await load_bound_template_blocks(
            db, user_id, conversation.character_id, scope="chat",
        )

        # Extract template variable parameters (e.g. max_tokens, count)
        tmpl_params = collect_template_params(blocks) if blocks else {}
        recent_msg_count = get_int_param(
            tmpl_params, "chat.recent_messages", "count", 10, min_val=1, max_val=100,
        )

        # Memory retrieval — load BEFORE template rendering
        # so {{memory.structured_hits}} and {{memory.chat_hits}} variables can be resolved
        structured_hits_text = ""
        chat_hits_text = ""
        chat_hit_sections: list[str] = []
        loaded_tables: list[str] = []
        vector_hit_count = 0
        chat_kept_count = 0
        vector_status = "ready"
        mem_ctx = None
        retrieved: list = []
        chunk_context_summaries: list[dict] = []
        recent_summaries: list[dict] = []
        if recall_enabled and character:
            user_text = parent_message.content or ""

            # Step 1: LLM query rewriting
            query_rewrite_status = "completed"
            try:
                recent_ctx = [m.content for m in history[-6:] if m.content]
                rewritten = await rewrite_query(
                    db, user_id, conversation.character_id,
                    user_text, recent_ctx,
                )
                query_rewrite_detail = {"queries_count": len(rewritten.queries)}
            except Exception as e:
                logger.warning("Query rewrite failed (non-fatal): %s", e)
                from app.services.rag.query_rewriter import RewrittenQuery, SEARCHABLE_TABLES
                rewritten = RewrittenQuery(
                    queries=[user_text],
                    tables_hint=list(SEARCHABLE_TABLES),
                )
                query_rewrite_status = "error"
                query_rewrite_detail = {
                    "queries_count": len(rewritten.queries),
                    "error": type(e).__name__,
                }

            if recall_visible_in_chat:
                event_seq += 1
                yield {"event": "memory_recall_progress", "data": json.dumps({
                    "message_id": str(assistant_msg.id),
                    "step": "query_rewrite",
                    "status": query_rewrite_status,
                    "detail": query_rewrite_detail,
                }, ensure_ascii=False), "id": str(event_seq)}

            # Step 2: Embed rewritten queries (average all for M1 fix)
            query_vector = None
            embedding_status = "skipped"
            embedding_error = None
            vector_dim = 0
            try:
                if rewritten.queries:
                    from app.services.rag.embedding import embed_texts
                    vectors = await embed_texts(
                        db, user_id, conversation.character_id,
                        rewritten.queries,
                    )
                    if vectors:
                        # Average all query vectors for unified search
                        dim = len(vectors[0])
                        vector_dim = dim
                        avg = [0.0] * dim
                        for v in vectors:
                            for i in range(dim):
                                avg[i] += v[i]
                        query_vector = [x / len(vectors) for x in avg]
                else:
                    query_vector = await embed_text(
                        db, user_id, conversation.character_id, user_text,
                    )
                if query_vector is not None:
                    vector_dim = len(query_vector)
                    embedding_status = "completed"
            except ValueError as e:
                logger.warning("Embedding skipped (no model configured): %s", e)
                vector_status = "no_embedding_model"
                embedding_error = type(e).__name__
            except Exception as e:
                logger.warning("Embedding failed (non-fatal): %s", e)
                vector_status = "error"
                embedding_status = "error"
                embedding_error = type(e).__name__

            embedding_detail = {"vector_status": vector_status, "vector_dim": vector_dim}
            if embedding_error:
                embedding_detail["error"] = embedding_error

            if recall_visible_in_chat:
                event_seq += 1
                yield {"event": "memory_recall_progress", "data": json.dumps({
                    "message_id": str(assistant_msg.id),
                    "step": "embedding",
                    "status": embedding_status,
                    "detail": embedding_detail,
                }, ensure_ascii=False), "id": str(event_seq)}

            # Step 3: Structured memory via vector search
            structured_status = "completed"
            structured_limits = {
                "characters": recall_cfg["characters_recall_k"],
                "events": recall_cfg["events_recall_k"],
                "tasks": recall_cfg["tasks_recall_k"],
            }
            structured_keep_by_source = {
                "characters": recall_cfg["characters_keep_k"],
                "events": recall_cfg["events_keep_k"],
                "tasks": recall_cfg["tasks_keep_k"],
            }
            structured_detail = {"loaded_tables": loaded_tables, "candidate_counts": {}}
            try:
                mem_ctx = await load_memory_context(
                    db, user_id, conversation.character_id, user_text,
                    query_vector=query_vector,
                    tables_hint=rewritten.tables_hint,
                    recall_limits=structured_limits,
                    max_distance=recall_cfg["vector_max_distance"],
                )
                structured_hits_text = mem_ctx.to_prompt_text()
                if mem_ctx.world_anchor is not None:
                    loaded_tables.append("world_anchor")
                if mem_ctx.mental_state is not None:
                    loaded_tables.append("mental_state")
                if mem_ctx.tasks:
                    loaded_tables.append("tasks")
                if mem_ctx.characters:
                    loaded_tables.append("characters")
                if mem_ctx.events:
                    loaded_tables.append("events")
                structured_detail = {
                    "loaded_tables": loaded_tables,
                    "candidate_counts": {
                        "characters": len(mem_ctx.characters),
                        "events": len(mem_ctx.events),
                        "tasks": len(mem_ctx.tasks),
                    },
                }
            except Exception as e:
                logger.warning("Memory context load failed (non-fatal): %s", e)
                structured_status = "error"
                structured_detail = {
                    "loaded_tables": loaded_tables,
                    "candidate_counts": {},
                    "error": type(e).__name__,
                }

            if recall_visible_in_chat:
                event_seq += 1
                yield {"event": "memory_recall_progress", "data": json.dumps({
                    "message_id": str(assistant_msg.id),
                    "step": "structured_retrieval",
                    "status": structured_status,
                    "detail": structured_detail,
                }, ensure_ascii=False), "id": str(event_seq)}

            # Step 4: Chat vector retrieval (reuse query_vector)
            vector_retrieval_status = "skipped"
            vector_retrieval_detail = {
                "retrieved_count": vector_hit_count,
                "vector_status": vector_status,
            }
            if query_vector is not None and vector_status == "ready":
                try:
                    retrieved = await retrieve(
                        db, user_id, conversation.character_id,
                        query_vector,
                        top_k=recall_cfg["chat_recall_k"],
                        max_distance=recall_cfg["vector_max_distance"],
                        source_type="chat",
                        user_profile_id=conversation.user_profile_id,
                    )
                    vector_hit_count = len(retrieved)
                    vector_retrieval_status = "completed" if vector_hit_count > 0 else "skipped"
                    vector_retrieval_detail = {
                        "retrieved_count": vector_hit_count,
                        "vector_status": vector_status,
                    }
                except Exception as e:
                    logger.warning("RAG retrieval failed (non-fatal): %s", e)
                    vector_status = "error"
                    vector_retrieval_status = "error"
                    vector_retrieval_detail = {
                        "retrieved_count": vector_hit_count,
                        "vector_status": vector_status,
                        "error": type(e).__name__,
                    }

            if recall_visible_in_chat:
                event_seq += 1
                yield {"event": "memory_recall_progress", "data": json.dumps({
                    "message_id": str(assistant_msg.id),
                    "step": "vector_retrieval",
                    "status": vector_retrieval_status,
                    "detail": vector_retrieval_detail,
                }, ensure_ascii=False), "id": str(event_seq)}

            from app.services.rag.reranker import (
                build_chat_candidates,
                build_structured_candidates,
                rebuild_chat_chunks_from_ranked,
                rebuild_memory_context_from_ranked,
                rerank_chat_candidates,
                rerank_structured_candidates,
                summarize_ranked_sources,
            )

            # Step 5: Structured reranking
            structured_rerank_status = "skipped"
            structured_rerank_detail = {"candidate_counts": {}, "kept_counts": {}, "total_kept": 0}
            structured_candidates = build_structured_candidates(mem_ctx) if mem_ctx else []
            if structured_candidates:
                try:
                    ranked_structured = await rerank_structured_candidates(
                        db,
                        user_id,
                        conversation.character_id,
                        user_text,
                        structured_candidates,
                        keep_by_source=structured_keep_by_source,
                    )
                    mem_ctx = rebuild_memory_context_from_ranked(ranked_structured, mem_ctx)
                    structured_hits_text = mem_ctx.to_prompt_text()
                    structured_rerank_status = "completed"
                    structured_rerank_detail = {
                        "candidate_counts": summarize_ranked_sources(structured_candidates),
                        "kept_counts": summarize_ranked_sources(ranked_structured),
                        "total_kept": len(ranked_structured),
                    }
                except Exception as e:
                    logger.warning("Structured reranking failed (non-fatal): %s", e)
                    structured_rerank_status = "error"
                    structured_rerank_detail = {
                        "candidate_counts": summarize_ranked_sources(structured_candidates),
                        "kept_counts": {},
                        "total_kept": 0,
                        "error": type(e).__name__,
                    }

            if recall_visible_in_chat:
                event_seq += 1
                yield {"event": "memory_recall_progress", "data": json.dumps({
                    "message_id": str(assistant_msg.id),
                    "step": "structured_rerank",
                    "status": structured_rerank_status,
                    "detail": structured_rerank_detail,
                }, ensure_ascii=False), "id": str(event_seq)}

            # Step 6: Chat chunk reranking
            chat_rerank_status = "skipped"
            chat_rerank_detail = {
                "candidate_count": len(retrieved),
                "kept_count": chat_kept_count,
            }
            chat_candidates = build_chat_candidates(retrieved)
            if chat_candidates:
                try:
                    ranked_chat = await rerank_chat_candidates(
                        db,
                        user_id,
                        conversation.character_id,
                        user_text,
                        chat_candidates,
                        keep_k=recall_cfg["chat_keep_k"],
                    )
                    retrieved = rebuild_chat_chunks_from_ranked(ranked_chat)
                    chat_kept_count = len(retrieved)
                    chat_rerank_status = "completed"
                    chat_rerank_detail = {
                        "candidate_count": len(chat_candidates),
                        "kept_count": chat_kept_count,
                    }
                except Exception as e:
                    logger.warning("Chat reranking failed (non-fatal): %s", e)
                    chat_rerank_status = "error"
                    chat_rerank_detail = {
                        "candidate_count": len(chat_candidates),
                        "kept_count": 0,
                        "error": type(e).__name__,
                    }

            if recall_visible_in_chat:
                event_seq += 1
                yield {"event": "memory_recall_progress", "data": json.dumps({
                    "message_id": str(assistant_msg.id),
                    "step": "chat_rerank",
                    "status": chat_rerank_status,
                    "detail": chat_rerank_detail,
                }, ensure_ascii=False), "id": str(event_seq)}

            # Step 7: Load contextual summaries for final chat chunks
            chunk_context_status = "skipped"
            chunk_context_detail = {"summary_count": 0}
            related_memories_text = ""
            seen_summaries: set[tuple[str, int | None, int | None, str]] = set()
            if retrieved:
                if recall_cfg["chunk_context_enabled"]:
                    try:
                        loaded_chunk_summaries = await load_summaries_for_vector_hits(
                            db, user_id, conversation.character_id, retrieved,
                        )
                        chunk_context_summaries = _dedupe_summaries(
                            loaded_chunk_summaries,
                            limit=recall_cfg["chunk_context_keep_k"],
                            seen=seen_summaries,
                        )
                        related_memories_text = _format_related_memories(
                            retrieved,
                            chunk_context_summaries,
                        )
                        chunk_context_status = "completed" if chunk_context_summaries else "skipped"
                        chunk_context_detail = {"summary_count": len(chunk_context_summaries)}
                    except Exception as e:
                        logger.warning("Chunk context summary loading failed (non-fatal): %s", e)
                        related_memories_text = _format_related_memories(retrieved)
                        chunk_context_status = "error"
                        chunk_context_detail = {
                            "summary_count": len(chunk_context_summaries),
                            "error": type(e).__name__,
                        }
                else:
                    related_memories_text = _format_related_memories(retrieved)

            _append_chat_section(
                chat_hit_sections,
                "[Related Memories]",
                [related_memories_text] if related_memories_text else [],
            )

            if recall_visible_in_chat:
                event_seq += 1
                yield {"event": "memory_recall_progress", "data": json.dumps({
                    "message_id": str(assistant_msg.id),
                    "step": "chunk_context",
                    "status": chunk_context_status,
                    "detail": chunk_context_detail,
                }, ensure_ascii=False), "id": str(event_seq)}

            # Step 8: Load recent summaries for context extension
            recent_summary_status = "skipped"
            recent_summary_detail = {"summary_count": 0}
            try:
                loaded_recent_summaries = await load_recent_summaries(
                    db, user_id, conversation.character_id,
                    conversation.id,
                    skip_turns=max(recall_cfg["recent_summary_skip_turns"], recent_msg_count),
                    load_turns=recall_cfg["recent_summary_load_turns"],
                )
                recent_summaries = _dedupe_summaries(
                    loaded_recent_summaries,
                    limit=recall_cfg["recent_summary_keep_k"],
                    seen=seen_summaries,
                )
                if recent_summaries:
                    loaded_tables.append("chat_summaries")
                    summary_lines = [s["summary"] for s in recent_summaries if s.get("summary")]
                    _append_chat_section(chat_hit_sections, "[Chat History Summary]", summary_lines)
                    recent_summary_status = "completed"
                    recent_summary_detail = {"summary_count": len(recent_summaries)}
            except Exception as e:
                logger.warning("Summary loading failed (non-fatal): %s", e)
                recent_summary_status = "error"
                recent_summary_detail = {
                    "summary_count": len(recent_summaries),
                    "error": type(e).__name__,
                }

            chat_hits_text = "\n\n".join(chat_hit_sections)

            if recall_visible_in_chat:
                event_seq += 1
                yield {"event": "memory_recall_progress", "data": json.dumps({
                    "message_id": str(assistant_msg.id),
                    "step": "recent_summary",
                    "status": recent_summary_status,
                    "detail": recent_summary_detail,
                }, ensure_ascii=False), "id": str(event_seq)}

                event_seq += 1
                yield {"event": "memory_trigger", "data": json.dumps({
                    "message_id": str(assistant_msg.id),
                    "tables_loaded": bool(loaded_tables),
                    "loaded_tables": loaded_tables,
                    "vector_hit_count": vector_hit_count,
                    "chat_kept_count": chat_kept_count,
                    "chunk_context_count": len(chunk_context_summaries),
                    "recent_summary_count": len(recent_summaries),
                    "vector_status": vector_status,
                    "query_rewritten": bool(rewritten.queries),
                }, ensure_ascii=False), "id": str(event_seq)}

                event_seq += 1
                yield {"event": "memory_recall_progress", "data": json.dumps({
                    "message_id": str(assistant_msg.id),
                    "step": "done",
                    "status": "completed",
                    "detail": {
                        "total_tables": len(loaded_tables),
                        "total_vectors": vector_hit_count,
                        "chat_kept_count": chat_kept_count,
                    },
                }, ensure_ascii=False), "id": str(event_seq)}

        # Build context and assemble prompt with all variable data
        if not blocks:
            raise ValueError(
                "Chat template is not configured. Please bind a chat template with at least one user block."
            )

        current_user_input = _build_current_user_input(parent_message)
        recent_messages_text = ""
        if history:
            tail = history[-recent_msg_count:]
            lines = []
            for msg in tail:
                role_tag = msg.role
                lines.append(f"[{role_tag}] {msg.content or ''}")
            recent_messages_text = "\n".join(lines)

        user_ctx = await load_user_profile_context(
            db,
            user_id,
            conversation.user_profile_id,
        )

        context = await build_variable_context(
            db,
            user_id,
            conversation.character_id,
            scope="chat",
            user_timezone=user_timezone,
            user_profile_id=conversation.user_profile_id,
            adapter=adapter,
            structured_hits_text=structured_hits_text,
            chat_hits_text=chat_hits_text,
            recent_messages_text=recent_messages_text,
            current_input_text=current_user_input,
            user_context=user_ctx,
            character_name=(character.name or "") if character else None,
        )

        rendered = assemble_prompt(blocks, context=context)
        llm_messages = rendered_blocks_to_messages(rendered)
        system_prompt = rendered_blocks_to_text(rendered)

        if not any(m.role == "user" and m.content.strip() for m in llm_messages):
            raise ValueError(
                "Chat template must render at least one non-empty user message. Add {{chat.current_input}} to a user block."
            )

        # Build prompt inspect data for debugging / transparency (SillyTavern-style)
        def _prompt_metric(text: str | None):
            return summarize_single_text_metric(
                text,
                provider=adapter.provider,
                model=adapter.model,
                base_url=adapter.base_url,
            )

        inspect_sections: list[dict] = []
        if system_prompt:
            metric = _prompt_metric(system_prompt)
            inspect_sections.append({
                "key": "system_prompt",
                "content": system_prompt,
                "char_count": metric.char_count,
                "token_estimate": metric.token_estimate,
            })
        if structured_hits_text:
            metric = _prompt_metric(structured_hits_text)
            inspect_sections.append({
                "key": "memory_structured_hits",
                "content": structured_hits_text,
                "char_count": metric.char_count,
                "token_estimate": metric.token_estimate,
            })
        if chat_hits_text:
            metric = _prompt_metric(chat_hits_text)
            inspect_sections.append({
                "key": "memory_chat_hits",
                "content": chat_hits_text,
                "char_count": metric.char_count,
                "token_estimate": metric.token_estimate,
            })
        template_messages_text = "\n".join(
            f"[{m.role}] {m.content}" for m in llm_messages
        )
        template_messages_metric = _prompt_metric(template_messages_text)
        inspect_sections.append({
            "key": "template_messages",
            "content": template_messages_text,
            "char_count": template_messages_metric.char_count,
            "token_estimate": template_messages_metric.token_estimate,
            "message_count": len(llm_messages),
        })

        inspect_messages = []
        for message in llm_messages:
            metric = _prompt_metric(message.content)
            inspect_messages.append({
                "role": message.role,
                "content": message.content,
                "token_estimate": metric.token_estimate,
            })
        prompt_metrics = summarize_text_metrics(
            (m.content for m in llm_messages),
            provider=adapter.provider,
            model=adapter.model,
            base_url=adapter.base_url,
        )

        raw_base_url = getattr(adapter, "base_url", None)
        prompt_inspect_base_url = raw_base_url if isinstance(raw_base_url, str) else None

        prompt_inspect_data = {
            "model_info": {
                "provider": adapter.provider,
                "model": adapter.model,
                "base_url": prompt_inspect_base_url,
                "temperature": tmpl_config.get("temperature", 0.7),
                "max_tokens": tmpl_config.get("max_tokens", 4096),
                "top_p": tmpl_config.get("top_p", 1.0),
                "token_estimate_mode": prompt_metrics.mode,
                "token_estimate_source": prompt_metrics.source,
                "token_estimate_reason": prompt_metrics.reason,
            },
            "sections": inspect_sections,
            "messages": inspect_messages,
            "total_token_estimate": prompt_metrics.token_estimate,
        }

        # Store truncated version in metadata to avoid DB bloat;
        # full data is already sent via SSE for the live session.
        _MAX_STORED_CHARS = 5000

        def _truncate_for_storage(data: dict) -> dict:
            return {
                "model_info": data["model_info"],
                "total_token_estimate": data["total_token_estimate"],
                "sections": [
                    {**s, "content": s["content"][:_MAX_STORED_CHARS] + ("…" if len(s["content"]) > _MAX_STORED_CHARS else "")}
                    for s in data["sections"]
                ],
                "messages": [
                    {**m, "content": m["content"][:_MAX_STORED_CHARS] + ("…" if len(m["content"]) > _MAX_STORED_CHARS else "")}
                    for m in data["messages"]
                ],
            }

        assistant_msg.metadata_ = {
            **(assistant_msg.metadata_ or {}),
            "prompt_inspect": _truncate_for_storage(prompt_inspect_data),
        }
        if candidate_write_active:
            await persist_candidate_message_content(
                assistant_message_id=assistant_msg_id,
                final_content=assistant_msg.content or "",
                thinking=assistant_msg.thinking,
                metadata=assistant_msg.metadata_,
                finalize=False,
            )
            await db.rollback()
            assistant_msg = await load_message_by_id(db, assistant_msg_id)
        else:
            await db.commit()

        # Emit prompt_inspect SSE event
        event_seq += 1
        yield {"event": "prompt_inspect", "data": json.dumps({
            "message_id": str(assistant_msg.id),
            **prompt_inspect_data,
        }, ensure_ascii=False), "id": str(event_seq)}

        stream_usage: UsageInfo | None = None
        enable_thinking = tmpl_config.get("enable_thinking", False)
        stream_kwargs = dict(
            temperature=tmpl_config.get("temperature", 0.7),
            max_tokens=tmpl_config.get("max_tokens", 4096),
            top_p=tmpl_config.get("top_p", 1.0),
            reasoning_effort=tmpl_config.get("reasoning_effort"),
            thinking=enable_thinking,
        )

        async for event in adapter.stream(llm_messages, **stream_kwargs):
            if event.type == "usage":
                stream_usage = event.usage
                continue
            if event.type == "thinking":
                collected_thinking.append(event.text)
                event_seq += 1
                yield {"event": "thinking_chunk", "data": json.dumps({
                    "message_id": str(assistant_msg_id),
                    "content": event.text,
                }, ensure_ascii=False), "id": str(event_seq)}
                continue
            if event.type != "content":
                continue
            collected_content.append(event.text)
            event_seq += 1
            yield {"event": "content_chunk", "data": json.dumps({
                "message_id": str(assistant_msg_id),
                "content": event.text,
            }, ensure_ascii=False), "id": str(event_seq)}

        assistant_msg.content = "".join(collected_content)
        if collected_thinking:
            assistant_msg.thinking = "".join(collected_thinking)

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
                    part_index=len(assistant_msg.parts) + i,
                    display_order=i,
                ))
            assistant_msg.metadata_ = {
                **(assistant_msg.metadata_ or {}),
                "sticker_ids": [str(s.id) for s in matched_stickers],
            }

        # Process image###(...)### tags in AI output (13.1-13.2)
        image_jobs = []
        if parse_image_tags(assistant_msg.content or ""):
            modified_text, image_jobs = await process_image_tags(
                db, user_id, assistant_msg_id, conversation.id,
                assistant_msg.content or "",
            )
            assistant_msg.content = modified_text

        finalized_content = assistant_msg.content or ""
        assistant_msg.metadata_ = _with_stream_lifecycle(
            assistant_msg.metadata_,
            _STREAM_FINALIZED,
        )
        assistant_msg.status = "complete"

        content_write_delegated = candidate_write_active and not matched_stickers and not image_jobs
        if content_write_delegated:
            await persist_candidate_message_content(
                assistant_message_id=assistant_msg_id,
                final_content=assistant_msg.content or "",
                thinking=assistant_msg.thinking,
                metadata=assistant_msg.metadata_,
            )
            await db.rollback()
            assistant_msg = await load_message_by_id(db, assistant_msg_id)
        else:
            await db.commit()
        stream_content_finalized = True

        # Execute image generation jobs and send SSE events (13.6-13.7)
        for job in image_jobs:
            event_seq += 1
            yield {"event": "image_job", "data": json.dumps({
                "job_id": str(job.id),
                "message_id": str(assistant_msg_id),
                "status": "running",
            }, ensure_ascii=False), "id": str(event_seq)}

            try:
                completed_job = await execute_image_job(db, job)
                event_seq += 1
                yield {"event": "image_job", "data": json.dumps({
                    "job_id": str(completed_job.id),
                    "message_id": str(assistant_msg_id),
                    "status": completed_job.status,
                    **(completed_job.result or {}),
                }, ensure_ascii=False), "id": str(event_seq)}

                # On success, remove placeholder from message content
                if completed_job.status == "completed":
                    placeholder = f"[generating_image:{completed_job.id}]"
                    assistant_msg.content = (assistant_msg.content or "").replace(placeholder, "").strip()
                    finalized_content = assistant_msg.content
                    await db.commit()

            except Exception as e:
                logger.warning("Image job %s failed (non-fatal): %s", job.id, e)
                event_seq += 1
                yield {"event": "image_job", "data": json.dumps({
                    "job_id": str(job.id),
                    "message_id": str(assistant_msg_id),
                    "status": "failed",
                    "error": "Image generation failed",
                }, ensure_ascii=False), "id": str(event_seq)}

        # Enqueue async memory writeback (8.5) — only if write is enabled
        if write_enabled and assistant_msg.content:
            try:
                message_ids = [parent_message.id, assistant_msg.id]
                if candidate_write_active:
                    await enqueue_candidate_memory_writeback(
                        message_id=assistant_msg.id,
                        user_id=user_id,
                        character_id=conversation.character_id,
                        conversation_id=conversation.id,
                        user_profile_id=conversation.user_profile_id,
                        message_ids=message_ids,
                    )
                    logger.info(
                        "Rust candidate-write memory writeback enqueued for message=%s",
                        assistant_msg.id,
                    )
                else:
                    from taskiq import TaskiqMessage
                    from redis.asyncio import Redis as _AsyncRedis
                    from app.taskiq_broker import broker as _broker

                    # Build a TaskiqMessage manually and push directly to Redis.
                    # taskiq's kiq()/kick() silently fail to persist data when
                    # called from within an SSE async-generator context, while
                    # direct async lpush with the same connection pool works.
                    task_message = TaskiqMessage(
                        task_id=str(uuid.uuid4()),
                        task_name="app.services.rag.writeback:memory_writeback_task",
                        labels={},
                        args=[],
                        kwargs={
                            "user_id": str(user_id),
                            "character_id": str(conversation.character_id),
                            "conversation_id": str(conversation.id),
                            "user_profile_id": str(conversation.user_profile_id),
                            "message_ids": [str(item) for item in message_ids],
                        },
                    )
                    broker_msg = _broker.formatter.dumps(task_message)
                    queue_name = broker_msg.labels.get("queue_name") or _broker.queue_name
                    async with _AsyncRedis(connection_pool=_broker.connection_pool) as conn:
                        _push_result = await conn.lpush(queue_name, broker_msg.message)
                    logger.info("Writeback enqueued: queue=%s", queue_name)

                if write_visible_in_chat:
                    event_seq += 1
                    yield {"event": "memory_update", "data": json.dumps({
                        "message_id": str(assistant_msg_id),
                        "status": "enqueued",
                    }, ensure_ascii=False), "id": str(event_seq)}
            except Exception as e:
                if candidate_write_active:
                    raise
                logger.warning("Memory writeback enqueue failed (non-fatal): %s", e)

        # Record token usage to ledger (16.1)
        usage_result = RuntimeUsageService.finalize_stream_usage(
            adapter,
            stream_usage,
            content=assistant_msg.content or "",
            task_type="main_chat",
        )
        usage_info = usage_result.usage
        if candidate_write_active:
            await record_candidate_token_usage(
                assistant_message_id=assistant_msg_id,
                user_id=user_id,
                conversation_id=conversation.id,
                usage=usage_info,
            )
        else:
            try:
                await RuntimeUsageService.safe_record_usage(
                    db,
                    user_id,
                    usage_info,
                    task_type="main_chat",
                    conversation_id=conversation.id,
                )
            except Exception as e:
                logger.warning("Token usage recording failed (non-fatal): %s", e)

        event_seq += 1
        yield {
            "event": "token_usage",
            "data": json.dumps(_serialize_token_usage(usage_info), ensure_ascii=False),
            "id": str(event_seq),
        }

        # Extract <tableEdit> blocks from AI response (inline table edit suggestion)
        if assistant_msg.content and "<tableEdit>" in assistant_msg.content:
            try:
                te_match = re.search(
                    r"<tableEdit>(.*?)</tableEdit>",
                    assistant_msg.content,
                    re.DOTALL,
                )
                if te_match:
                    te_json_str = te_match.group(1).strip()
                    te_data = json.loads(te_json_str)
                    event_seq += 1
                    yield {"event": "table_edit_suggestion", "data": json.dumps({
                        "message_id": str(assistant_msg_id),
                        "instructions": te_data if isinstance(te_data, list) else te_data.get("instructions", []),
                    }, ensure_ascii=False), "id": str(event_seq)}

                    # Remove the <tableEdit> block from stored content
                    cleaned = re.sub(
                        r"\s*<tableEdit>.*?</tableEdit>\s*",
                        "",
                        assistant_msg.content,
                        flags=re.DOTALL,
                    ).strip()
                    assistant_msg.content = cleaned
                    finalized_content = cleaned
                    if content_write_delegated:
                        await persist_candidate_message_content(
                            assistant_message_id=assistant_msg_id,
                            final_content=assistant_msg.content or "",
                            thinking=assistant_msg.thinking,
                            metadata=assistant_msg.metadata_,
                        )
                        await db.rollback()
                        assistant_msg = await load_message_by_id(db, assistant_msg_id)
                    else:
                        await db.commit()
            except Exception as e:
                logger.warning("tableEdit extraction failed (non-fatal): %s", e)

    except (asyncio.CancelledError, GeneratorExit):
        if not stream_content_finalized:
            partial_content = finalized_content
            if partial_content is None:
                partial_content = "".join(collected_content)
            with anyio.CancelScope(shield=True):
                try:
                    await _finalize_stream_cancellation(
                        db,
                        candidate_write_active=candidate_write_active,
                        assistant_message_id=assistant_msg_id,
                        conversation_id=conversation.id,
                        parent_message_id=parent_message.id,
                        partial_content=partial_content,
                        thinking="".join(collected_thinking) or None,
                        restore_message_id=cancel_restore_message_id,
                    )
                except Exception:
                    logger.exception(
                        "stream cancellation finalization failed for message=%s",
                        assistant_msg_id,
                    )
        raise
    except Exception as e:
        logger.exception("stream_chat_response failed: %s", e)
        assistant_msg.content = "".join(collected_content) or None
        assistant_msg.status = "error"
        if candidate_write_active:
            if isinstance(e, CandidateWriteClientError):
                await db.rollback()
                raise
            await persist_candidate_message_content(
                assistant_message_id=assistant_msg_id,
                final_content=assistant_msg.content or "",
                thinking=assistant_msg.thinking,
                metadata=assistant_msg.metadata_,
                finalize=False,
            )
            await db.rollback()
            assistant_msg = await load_message_by_id(db, assistant_msg_id)
        else:
            await db.commit()

        event_seq += 1
        yield {"event": "error", "data": json.dumps({
            "message_id": str(assistant_msg_id),
            "error": str(e),
        }, ensure_ascii=False), "id": str(event_seq)}

    # done
    event_seq += 1
    yield {"event": "done", "data": json.dumps({
        "message_id": str(assistant_msg.id),
    }, ensure_ascii=False), "id": str(event_seq)}


async def deactivate_siblings(
    db: AsyncSession,
    parent_id: uuid.UUID | None,
    conversation_id: uuid.UUID,
    keep_active_id: uuid.UUID,
) -> None:
    """Persist the selected branch head for the conversation.

    The legacy name is retained until the v1 router migration lands in the same
    release; no sibling rows are mutated in the structured message model.
    """
    conversation_result = await db.execute(
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .with_for_update()
    )
    conversation = conversation_result.scalar_one_or_none()
    if conversation is None:
        return

    if parent_id is not None:
        branch_result = await db.execute(
            select(Message.id)
            .where(
                Message.id == parent_id,
                Message.conversation_id == conversation_id,
                Message.is_deleted == False,  # noqa: E712
            )
            .with_for_update()
        )
        if branch_result.scalar_one_or_none() is None:
            return
    selected_result = await db.execute(
        select(Message.id)
        .where(
            Message.conversation_id == conversation_id,
            Message.id == keep_active_id,
            Message.is_deleted == False,  # noqa: E712
        )
        .with_for_update()
    )
    if selected_result.scalar_one_or_none() is None:
        return
    conversation.active_message_id = keep_active_id
