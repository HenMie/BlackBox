"""Optional reranker for memory retrieval results.

Supports LLM-based scoring and cross-encoder reranking (reserved).
Configured per-character via AICharacter.memory_rerank_method.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.token_usage_runtime import safe_record_usage

logger = logging.getLogger(__name__)


@dataclass
class RankedItem:
    source: str          # "events" | "characters" | "tasks" | "chat_vector"
    content: str         # Text representation for scoring
    score: float = 0.0   # Rerank score 0-1
    metadata: dict = field(default_factory=dict)  # Original record data


async def rerank(
    db: AsyncSession,
    user_id,
    character_id,
    query: str,
    candidates: list[RankedItem],
    top_k: int = 10,
    method: str = "llm",
) -> list[RankedItem]:
    """Rerank candidate memory items by relevance to the query.

    method:
    - "disabled": skip reranking, return original order (default)
    - "llm": LLM-based scoring using dedicated memory_rerank task_type (C2 fix)
    - "cross_encoder": external rerank API (Cohere/Jina, reserved)
    """
    if method == "disabled" or not candidates:
        return candidates[:top_k]

    if method == "cross_encoder":
        return await _rerank_cross_encoder(db, user_id, query, candidates, top_k)

    return await _rerank_llm(db, user_id, character_id, query, candidates, top_k)


async def _rerank_llm(
    db: AsyncSession,
    user_id,
    character_id,
    query: str,
    candidates: list[RankedItem],
    top_k: int,
) -> list[RankedItem]:
    """LLM scoring rerank: ask LLM to rate each candidate 0-10."""
    from app.services.llm.gateway import ModelPolicy
    from app.services.llm.base import LLMMessage

    try:
        adapter = await ModelPolicy.resolve(db, user_id, "memory_rerank")
    except Exception:
        # Fallback to memory_query or main_chat
        try:
            adapter = await ModelPolicy.resolve(db, user_id, "memory_query")
        except Exception:
            try:
                adapter = await ModelPolicy.resolve(db, user_id, "main_chat")
            except Exception:
                return candidates[:top_k]

    # Build scoring prompt
    items_text = "\n".join(
        f"[{i}] ({c.source}) {c.content[:200]}"
        for i, c in enumerate(candidates)
    )

    prompt = f"""\
对以下记忆片段与查询的相关性打分（0-10分）。
只返回 JSON 数组，格式：[{{"index": 0, "score": 8}}, ...]

查询：{query}

候选片段：
{items_text}"""

    try:
        messages = [LLMMessage(role="user", content=prompt)]
        response = await adapter.generate(messages, temperature=0, max_tokens=500)
        await safe_record_usage(
            db,
            user_id,
            response.usage,
            task_type="memory_rerank",
        )
        scores = json.loads(response.content)
        score_map = {s["index"]: s["score"] for s in scores}

        for i, c in enumerate(candidates):
            c.score = score_map.get(i, 0) / 10.0

        candidates.sort(key=lambda x: x.score, reverse=True)
        return candidates[:top_k]
    except Exception as e:
        logger.warning("LLM rerank failed (fallback to original order): %s", e)
        return candidates[:top_k]


async def _rerank_cross_encoder(
    db: AsyncSession,
    user_id,
    query: str,
    candidates: list[RankedItem],
    top_k: int,
) -> list[RankedItem]:
    """Cross-encoder rerank via external API (Cohere/Jina/BGE).

    Reserved interface -- not yet implemented.
    """
    logger.info("Cross-encoder rerank not yet implemented, returning original order")
    return candidates[:top_k]


def build_ranked_candidates(
    mem_ctx,
    retrieved_chunks: list,
) -> list[RankedItem]:
    """Convert structured memory context and chat vectors into RankedItems."""
    candidates: list[RankedItem] = []

    for item in (mem_ctx.characters or []):
        name = item.get("name", "")
        rel = item.get("relationship", "")
        desc = item.get("description", "")
        candidates.append(RankedItem(
            source="characters",
            content=f"{name} ({rel}) {desc}".strip(),
            metadata=item,
        ))

    for item in (mem_ctx.events or []):
        title = item.get("title", "")
        date = item.get("event_date", "")
        desc = item.get("description", "")
        candidates.append(RankedItem(
            source="events",
            content=f"{title} ({date}) {desc}".strip(),
            metadata=item,
        ))

    for item in (mem_ctx.tasks or []):
        title = item.get("title", "")
        status = item.get("status", "")
        candidates.append(RankedItem(
            source="tasks",
            content=f"{title} [{status}]",
            metadata=item,
        ))

    for chunk in retrieved_chunks:
        candidates.append(RankedItem(
            source="chat_vector",
            content=chunk.content,
            metadata={"id": str(chunk.id)},
        ))

    return candidates


def rebuild_memory_context_from_ranked(ranked: list[RankedItem], mem_ctx):
    """Rebuild MemoryContext fields from reranked items, preserving single-row data."""
    from app.services.rag.trigger import MemoryContext

    new_ctx = MemoryContext(
        world_anchor=mem_ctx.world_anchor,
        world_anchor_life_track=mem_ctx.world_anchor_life_track,
        mental_state=mem_ctx.mental_state,
    )

    for item in ranked:
        if item.source == "characters":
            new_ctx.characters.append(item.metadata)
        elif item.source == "events":
            new_ctx.events.append(item.metadata)
        elif item.source == "tasks":
            new_ctx.tasks.append(item.metadata)

    return new_ctx
