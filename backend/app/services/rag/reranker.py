"""LLM reranking helpers for memory recall results."""
from __future__ import annotations

import json
import logging
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.token_usage_runtime import safe_record_usage

logger = logging.getLogger(__name__)


@dataclass
class RankedItem:
    source: str
    content: str
    score: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)


async def _resolve_rerank_adapter(
    db: AsyncSession,
    user_id,
):
    from app.services.llm.gateway import ModelPolicy

    try:
        return await ModelPolicy.resolve(db, user_id, "memory_rerank")
    except Exception:
        try:
            return await ModelPolicy.resolve(db, user_id, "memory_query")
        except Exception:
            try:
                return await ModelPolicy.resolve(db, user_id, "main_chat")
            except Exception:
                return None


async def rerank_candidates(
    db: AsyncSession,
    user_id,
    character_id,
    query: str,
    candidates: list[RankedItem],
    *,
    top_k: int,
) -> list[RankedItem]:
    """Score candidates with the configured rerank model and return the best items."""
    if not candidates:
        return []

    from app.services.llm.base import LLMMessage

    adapter = await _resolve_rerank_adapter(db, user_id)
    if adapter is None:
        return candidates[:top_k]

    prompt = _build_rerank_prompt(query, candidates)
    try:
        response = await adapter.generate(
            [LLMMessage(role="user", content=prompt)],
            temperature=0,
            max_tokens=500,
        )
        await safe_record_usage(
            db,
            user_id,
            response.usage,
            task_type="memory_rerank",
        )
        score_map = _parse_score_map(response.content)
    except Exception as exc:
        logger.warning("LLM rerank failed (fallback to original order): %s", exc)
        return candidates[:top_k]

    ranked = []
    for idx, candidate in enumerate(candidates):
        ranked.append(
            RankedItem(
                source=candidate.source,
                content=candidate.content,
                score=score_map.get(idx, 0) / 10.0,
                metadata=candidate.metadata,
            )
        )
    ranked.sort(key=lambda item: item.score, reverse=True)
    return ranked[:top_k]


def _build_rerank_prompt(query: str, candidates: list[RankedItem]) -> str:
    items_text = "\n".join(
        f"[{index}] ({candidate.source}) {candidate.content[:200]}"
        for index, candidate in enumerate(candidates)
    )
    return f"""\
对以下记忆片段与查询的相关性打分（0-10分）。
只返回 JSON 数组，格式：[{{"index": 0, "score": 8}}, ...]

查询：{query}

候选片段：
{items_text}"""


def _parse_score_map(raw_content: str) -> dict[int, int]:
    scores = json.loads(raw_content)
    if not isinstance(scores, list):
        return {}
    score_map: dict[int, int] = {}
    for item in scores:
        if not isinstance(item, dict):
            continue
        index = item.get("index")
        score = item.get("score")
        if isinstance(index, int) and isinstance(score, (int, float)):
            score_map[index] = int(score)
    return score_map


def build_structured_candidates(mem_ctx) -> list[RankedItem]:
    candidates: list[RankedItem] = []

    for item in (mem_ctx.characters or []):
        name = item.get("name", "")
        relationship = item.get("relationship", "")
        description = item.get("description", "")
        recent_dynamics = item.get("recent_dynamics", "")
        candidates.append(
            RankedItem(
                source="characters",
                content=" ".join(part for part in [name, f"({relationship})" if relationship else "", description, recent_dynamics] if part).strip(),
                metadata=item,
            )
        )

    for item in (mem_ctx.events or []):
        title = item.get("title", "")
        event_date = item.get("event_date", "")
        description = item.get("description", "")
        candidates.append(
            RankedItem(
                source="events",
                content=" ".join(part for part in [title, f"({event_date})" if event_date else "", description] if part).strip(),
                metadata=item,
            )
        )

    for item in (mem_ctx.tasks or []):
        title = item.get("title", "")
        status = item.get("status", "")
        candidates.append(
            RankedItem(
                source="tasks",
                content=f"{title} [{status}]".strip(),
                metadata=item,
            )
        )

    return candidates


def build_chat_candidates(chunks: list) -> list[RankedItem]:
    candidates: list[RankedItem] = []
    for chunk in chunks:
        candidates.append(
            RankedItem(
                source="chat_vector",
                content=chunk.content,
                metadata={"chunk": chunk},
            )
        )
    return candidates


async def rerank_structured_candidates(
    db: AsyncSession,
    user_id,
    character_id,
    query: str,
    candidates: list[RankedItem],
    *,
    keep_by_source: dict[str, int],
) -> list[RankedItem]:
    total_keep = sum(keep_by_source.values())
    ranked = await rerank_candidates(
        db,
        user_id,
        character_id,
        query,
        candidates,
        top_k=len(candidates),
    )
    return apply_keep_limits(ranked, keep_by_source, total_keep)


async def rerank_chat_candidates(
    db: AsyncSession,
    user_id,
    character_id,
    query: str,
    candidates: list[RankedItem],
    *,
    keep_k: int,
) -> list[RankedItem]:
    return await rerank_candidates(
        db,
        user_id,
        character_id,
        query,
        candidates,
        top_k=keep_k,
    )


def apply_keep_limits(
    ranked: list[RankedItem],
    keep_by_source: dict[str, int],
    total_keep: int,
) -> list[RankedItem]:
    if total_keep <= 0:
        return []

    kept: list[RankedItem] = []
    overflow: list[RankedItem] = []
    kept_counts: Counter[str] = Counter()

    for item in ranked:
        source_limit = keep_by_source.get(item.source, 0)
        if kept_counts[item.source] < source_limit:
            kept.append(item)
            kept_counts[item.source] += 1
        else:
            overflow.append(item)

    if len(kept) < total_keep:
        for item in overflow:
            kept.append(item)
            if len(kept) >= total_keep:
                break

    return kept[:total_keep]


def rebuild_memory_context_from_ranked(ranked: list[RankedItem], mem_ctx):
    """Rebuild MemoryContext fields from reranked structured items."""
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


def rebuild_chat_chunks_from_ranked(ranked: list[RankedItem]) -> list:
    chunks = []
    for item in ranked:
        chunk = item.metadata.get("chunk")
        if chunk is not None:
            chunks.append(chunk)
    return chunks


def summarize_ranked_sources(items: list[RankedItem]) -> dict[str, int]:
    return dict(Counter(item.source for item in items))
