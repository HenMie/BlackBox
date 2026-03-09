from __future__ import annotations

from dataclasses import replace
import json
import logging
import re
import uuid
from typing import AsyncIterator

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_character import AICharacter
from app.models.conversation import Conversation, Message, MessageMedia
from app.services.llm.base import (
    LLMAdapter,
    LLMMessage,
    LLMRuntimePricing,
    UsageInfo,
)
from app.services.llm.gateway import ModelPolicy
from app.services.llm.pricing import calculate_estimated_cost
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
from app.services.sticker import build_sticker_context_from_meta, resolve_sticker_markers
from app.services.token_usage import record_usage

logger = logging.getLogger(__name__)


def _resolve_runtime_pricing(adapter: LLMAdapter) -> LLMRuntimePricing:
    pricing = getattr(adapter, "pricing", None)
    return pricing if isinstance(pricing, LLMRuntimePricing) else LLMRuntimePricing()


def _estimate_stream_usage(adapter: LLMAdapter, content: str) -> UsageInfo:
    estimated_completion = len(content) // 4
    pricing = _resolve_runtime_pricing(adapter)
    estimated_cost = calculate_estimated_cost(
        prompt_tokens=0,
        cached_prompt_tokens=0,
        completion_tokens=estimated_completion,
        input_price_per_million=0.0,
        cached_input_price_per_million=0.0,
        output_price_per_million=pricing.output_price_per_million,
    )
    return UsageInfo(
        provider=adapter.provider,
        model=adapter.model,
        task_type="main_chat",
        model_preset_id=pricing.model_preset_id,
        completion_tokens=estimated_completion,
        total_tokens=estimated_completion,
        estimated_cost=estimated_cost,
    )


def _finalize_stream_usage(
    adapter: LLMAdapter,
    usage: UsageInfo | None,
    content: str,
) -> UsageInfo:
    if usage is None:
        estimated_usage = _estimate_stream_usage(adapter, content)
        logger.warning(
            "Stream provider %s/%s returned no usage; recording estimated completion tokens=%s",
            adapter.provider,
            adapter.model,
            estimated_usage.completion_tokens,
        )
        return estimated_usage
    return replace(usage, task_type="main_chat")


def _serialize_token_usage(usage: UsageInfo) -> dict:
    return {
        "provider": usage.provider,
        "model": usage.model,
        "prompt_tokens": usage.prompt_tokens,
        "cached_prompt_tokens": usage.cached_prompt_tokens,
        "completion_tokens": usage.completion_tokens,
        "total_tokens": usage.total_tokens,
        "estimated_cost": usage.estimated_cost,
    }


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


async def stream_chat_response(
    db: AsyncSession,
    user_id: uuid.UUID,
    conversation: Conversation,
    parent_message: Message,
    *,
    regen_group_id: uuid.UUID | None = None,
    user_timezone: str | None = None,
) -> AsyncIterator[dict]:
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
    yield {"event": "message_start", "data": json.dumps(start_data, ensure_ascii=False), "id": str(event_seq)}

    # Stream content from LLM
    collected_content: list[str] = []
    try:
        history = await load_conversation_messages(db, conversation.id)

        # Load AI character for memory toggle checks (8.8)
        char_result = await db.execute(
            select(AICharacter).where(AICharacter.id == conversation.character_id)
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

        # Extract configurable recall parameters (with defaults)
        from app.schemas.character import MEMORY_RECALL_CONFIG_DEFAULTS
        _rc = (character.memory_recall_config if character else None) or {}
        recall_cfg = {**MEMORY_RECALL_CONFIG_DEFAULTS, **{k: v for k, v in _rc.items() if v is not None}}

        # Load template config for preset-based adapter resolution
        tmpl_config = await load_template_config(
            db, user_id, conversation.character_id, scope="chat",
        )

        # Resolve LLM adapter: preset from template config takes priority,
        # then fall back to user's per-task-type model profile.
        adapter: LLMAdapter | None = None
        if tmpl_config.get("model_preset_id"):
            adapter = await ModelPolicy.resolve_from_preset(db, tmpl_config["model_preset_id"])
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
            structured_detail = {"loaded_tables": loaded_tables}
            try:
                mem_ctx = await load_memory_context(
                    db, user_id, conversation.character_id, user_text,
                    query_vector=query_vector,
                    tables_hint=rewritten.tables_hint,
                    top_k=recall_cfg["structured_top_k"],
                    max_distance=recall_cfg["vector_max_distance"],
                )
                structured_text = mem_ctx.to_prompt_text()
                if structured_text:
                    structured_hits_text = structured_text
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
                structured_detail = {"loaded_tables": loaded_tables}
            except Exception as e:
                logger.warning("Memory context load failed (non-fatal): %s", e)
                structured_status = "error"
                structured_detail = {
                    "loaded_tables": loaded_tables,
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
            vector_retrieval_detail = {"hit_count": vector_hit_count, "vector_status": vector_status}
            if query_vector is not None and vector_status == "ready":
                try:
                    retrieved = await retrieve(
                        db, user_id, conversation.character_id,
                        query_vector,
                        top_k=recall_cfg["vector_top_k"],
                        max_distance=recall_cfg["vector_max_distance"],
                        source_type="chat",
                        user_profile_id=conversation.user_profile_id,
                    )
                    vector_hit_count = len(retrieved)
                    rag_text = format_retrieved_context(retrieved)
                    if rag_text:
                        chat_hit_sections.append(f"[Related Memories]\n{rag_text}")
                    vector_retrieval_status = "completed" if vector_hit_count > 0 else "skipped"
                    vector_retrieval_detail = {
                        "hit_count": vector_hit_count,
                        "vector_status": vector_status,
                    }
                except Exception as e:
                    logger.warning("RAG retrieval failed (non-fatal): %s", e)
                    vector_status = "error"
                    vector_retrieval_status = "error"
                    vector_retrieval_detail = {
                        "hit_count": vector_hit_count,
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

            # Step 4.5: Load contextual summaries for vector-hit chunks
            chunk_context_status = "skipped"
            chunk_context_detail = {"summary_count": 0}
            if retrieved and recall_cfg["chunk_context_enabled"]:
                try:
                    chunk_context_summaries = await load_summaries_for_vector_hits(
                        db, user_id, conversation.character_id, retrieved,
                    )
                    if chunk_context_summaries:
                        ctx_lines = [s["summary"] for s in chunk_context_summaries if s.get("summary")]
                        if ctx_lines:
                            chunk_ctx_text = "[Chunk Context]\n" + "\n".join(ctx_lines)
                            chat_hit_sections.append(chunk_ctx_text)
                    chunk_context_status = "completed" if chunk_context_summaries else "skipped"
                    chunk_context_detail = {"summary_count": len(chunk_context_summaries)}
                except Exception as e:
                    logger.warning("Chunk context summary loading failed (non-fatal): %s", e)
                    chunk_context_status = "error"
                    chunk_context_detail = {
                        "summary_count": len(chunk_context_summaries),
                        "error": type(e).__name__,
                    }

            if recall_visible_in_chat:
                event_seq += 1
                yield {"event": "memory_recall_progress", "data": json.dumps({
                    "message_id": str(assistant_msg.id),
                    "step": "chunk_context",
                    "status": chunk_context_status,
                    "detail": chunk_context_detail,
                }, ensure_ascii=False), "id": str(event_seq)}

            # Step 5: Load recent summaries for context extension
            try:
                recent_summaries = await load_recent_summaries(
                    db, user_id, conversation.character_id,
                    conversation.id,
                    skip_turns=max(recall_cfg["summary_skip_turns"], recent_msg_count),
                    load_turns=recall_cfg["summary_load_turns"],
                )
                if recent_summaries:
                    loaded_tables.append("chat_summaries")
                    summary_lines = [s["summary"] for s in recent_summaries if s.get("summary")]
                    if summary_lines:
                        summary_text = "[Chat History Summary]\n" + "\n".join(summary_lines)
                        chat_hit_sections.append(summary_text)
            except Exception as e:
                logger.warning("Summary loading failed (non-fatal): %s", e)

            # Step 6: Optional reranking (per-character config)
            rerank_method = getattr(character, "memory_rerank_method", "disabled")
            rerank_status = "skipped"
            rerank_detail = {"method": rerank_method}
            if rerank_method != "disabled" and (mem_ctx or retrieved):
                try:
                    from app.services.rag.reranker import (
                        build_ranked_candidates,
                        rerank,
                        rebuild_memory_context_from_ranked,
                    )
                    ranked_candidates = build_ranked_candidates(mem_ctx, retrieved)
                    if ranked_candidates:
                        ranked = await rerank(
                            db, user_id, conversation.character_id,
                            user_text, ranked_candidates,
                            top_k=10, method=rerank_method,
                        )
                        # Rebuild structured memory from reranked results
                        mem_ctx = rebuild_memory_context_from_ranked(ranked, mem_ctx)
                        reranked_text = mem_ctx.to_prompt_text()
                        if reranked_text:
                            structured_hits_text = reranked_text
                        rerank_status = "completed"
                        rerank_detail = {"method": rerank_method, "candidate_count": len(ranked_candidates)}
                    else:
                        rerank_detail = {"method": rerank_method, "candidate_count": 0}
                except Exception as e:
                    logger.warning("Reranking failed (non-fatal): %s", e)
                    rerank_status = "error"
                    rerank_detail = {
                        "method": rerank_method,
                        "error": type(e).__name__,
                    }

            chat_hits_text = "\n\n".join(chat_hit_sections)

            if recall_visible_in_chat:
                event_seq += 1
                yield {"event": "memory_recall_progress", "data": json.dumps({
                    "message_id": str(assistant_msg.id),
                    "step": "rerank",
                    "status": rerank_status,
                    "detail": rerank_detail,
                }, ensure_ascii=False), "id": str(event_seq)}

                event_seq += 1
                yield {"event": "memory_trigger", "data": json.dumps({
                    "message_id": str(assistant_msg.id),
                    "tables_loaded": bool(loaded_tables),
                    "loaded_tables": loaded_tables,
                    "vector_hit_count": vector_hit_count,
                    "chunk_context_count": len(chunk_context_summaries),
                    "vector_status": vector_status,
                    "query_rewritten": bool(rewritten.queries),
                }, ensure_ascii=False), "id": str(event_seq)}

                event_seq += 1
                yield {"event": "memory_recall_progress", "data": json.dumps({
                    "message_id": str(assistant_msg.id),
                    "step": "done",
                    "status": "completed",
                    "detail": {"total_tables": len(loaded_tables), "total_vectors": vector_hit_count},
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
        def _estimate_tokens(text: str | None) -> int:
            return len(text) // 4 if text else 0

        inspect_sections: list[dict] = []
        if system_prompt:
            inspect_sections.append({
                "key": "system_prompt",
                "content": system_prompt,
                "char_count": len(system_prompt),
                "token_estimate": _estimate_tokens(system_prompt),
            })
        if structured_hits_text:
            inspect_sections.append({
                "key": "memory_structured_hits",
                "content": structured_hits_text,
                "char_count": len(structured_hits_text),
                "token_estimate": _estimate_tokens(structured_hits_text),
            })
        if chat_hits_text:
            inspect_sections.append({
                "key": "memory_chat_hits",
                "content": chat_hits_text,
                "char_count": len(chat_hits_text),
                "token_estimate": _estimate_tokens(chat_hits_text),
            })
        template_messages_text = "\n".join(
            f"[{m.role}] {m.content}" for m in llm_messages
        )
        inspect_sections.append({
            "key": "template_messages",
            "content": template_messages_text,
            "char_count": len(template_messages_text),
            "token_estimate": _estimate_tokens(template_messages_text),
            "message_count": len(llm_messages),
        })

        inspect_messages = [
            {
                "role": m.role,
                "content": m.content,
                "token_estimate": _estimate_tokens(m.content),
            }
            for m in llm_messages
        ]
        total_token_estimate = sum(m["token_estimate"] for m in inspect_messages)

        prompt_inspect_data = {
            "model_info": {
                "provider": adapter.provider,
                "model": adapter.model,
                "temperature": tmpl_config.get("temperature", 0.7),
                "max_tokens": tmpl_config.get("max_tokens", 4096),
                "top_p": tmpl_config.get("top_p", 1.0),
            },
            "sections": inspect_sections,
            "messages": inspect_messages,
            "total_token_estimate": total_token_estimate,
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
        await db.commit()

        # Emit prompt_inspect SSE event
        event_seq += 1
        yield {"event": "prompt_inspect", "data": json.dumps({
            "message_id": str(assistant_msg.id),
            **prompt_inspect_data,
        }, ensure_ascii=False), "id": str(event_seq)}

        # Thinking-aware streaming: use stream_with_thinking() when thinking is enabled
        collected_thinking: list[str] = []
        stream_usage: UsageInfo | None = None
        enable_thinking = tmpl_config.get("enable_thinking", False)
        stream_kwargs = dict(
            temperature=tmpl_config.get("temperature", 0.7),
            max_tokens=tmpl_config.get("max_tokens", 4096),
            top_p=tmpl_config.get("top_p", 1.0),
            reasoning_effort=tmpl_config.get("reasoning_effort"),
            thinking=enable_thinking,
        )

        if enable_thinking:
            async for event in adapter.stream_with_thinking(llm_messages, **stream_kwargs):
                if event.type == "usage":
                    stream_usage = event.usage
                    continue
                if event.type == "thinking":
                    collected_thinking.append(event.text)
                    event_seq += 1
                    yield {"event": "thinking_chunk", "data": json.dumps({
                        "message_id": str(assistant_msg.id),
                        "content": event.text,
                    }, ensure_ascii=False), "id": str(event_seq)}
                elif event.type == "content":
                    collected_content.append(event.text)
                    event_seq += 1
                    yield {"event": "content_chunk", "data": json.dumps({
                        "message_id": str(assistant_msg.id),
                        "content": event.text,
                    }, ensure_ascii=False), "id": str(event_seq)}
        else:
            async for event in adapter.stream(llm_messages, **stream_kwargs):
                if event.type == "usage":
                    stream_usage = event.usage
                    continue
                if event.type != "content":
                    continue
                collected_content.append(event.text)
                event_seq += 1
                yield {"event": "content_chunk", "data": json.dumps({
                    "message_id": str(assistant_msg.id),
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
                db, user_id, assistant_msg.id, conversation.id,
                assistant_msg.content or "",
            )
            assistant_msg.content = modified_text

        await db.commit()

        # Execute image generation jobs and send SSE events (13.6-13.7)
        for job in image_jobs:
            event_seq += 1
            yield {"event": "image_job", "data": json.dumps({
                "job_id": str(job.id),
                "message_id": str(assistant_msg.id),
                "status": "running",
            }, ensure_ascii=False), "id": str(event_seq)}

            try:
                completed_job = await execute_image_job(db, job)
                event_seq += 1
                yield {"event": "image_job", "data": json.dumps({
                    "job_id": str(completed_job.id),
                    "message_id": str(assistant_msg.id),
                    "status": completed_job.status,
                    **(completed_job.result or {}),
                }, ensure_ascii=False), "id": str(event_seq)}

                # On success, remove placeholder from message content
                if completed_job.status == "completed":
                    placeholder = f"[generating_image:{completed_job.id}]"
                    assistant_msg.content = (assistant_msg.content or "").replace(placeholder, "").strip()
                    await db.commit()

            except Exception as e:
                logger.warning("Image job %s failed (non-fatal): %s", job.id, e)
                event_seq += 1
                yield {"event": "image_job", "data": json.dumps({
                    "job_id": str(job.id),
                    "message_id": str(assistant_msg.id),
                    "status": "failed",
                    "error": "Image generation failed",
                }, ensure_ascii=False), "id": str(event_seq)}

        # Enqueue async memory writeback (8.5) — only if write is enabled
        if write_enabled and assistant_msg.content:
            try:
                from taskiq import TaskiqMessage
                from redis.asyncio import Redis as _AsyncRedis
                from app.taskiq_broker import broker as _broker

                message_ids = [str(parent_message.id), str(assistant_msg.id)]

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
                        "message_ids": message_ids,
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
                        "message_id": str(assistant_msg.id),
                        "status": "enqueued",
                    }, ensure_ascii=False), "id": str(event_seq)}
            except Exception as e:
                logger.warning("Memory writeback enqueue failed (non-fatal): %s", e)

        # Record token usage to ledger (16.1)
        usage_info = _finalize_stream_usage(
            adapter,
            stream_usage,
            assistant_msg.content or "",
        )
        try:
            await record_usage(db, user_id, usage_info, conversation_id=conversation.id)
            await db.commit()
        except Exception as e:
            await db.rollback()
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
                        "message_id": str(assistant_msg.id),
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
                    await db.commit()
            except Exception as e:
                logger.warning("tableEdit extraction failed (non-fatal): %s", e)

    except Exception as e:
        logger.exception("stream_chat_response failed: %s", e)
        assistant_msg.content = "".join(collected_content) or None
        await db.commit()

        event_seq += 1
        yield {"event": "error", "data": json.dumps({
            "message_id": str(assistant_msg.id),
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
