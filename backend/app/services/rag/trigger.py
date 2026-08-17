"""Memory context loader with vector-based retrieval for structured tables.

Replaces the old keyword-trigger approach with LLM query rewriting + vector search.
"""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.memory import (
    MemoryCharacter,
    MemoryChatSummary,
    MemoryEvent,
    MemoryMentalState,
    MemoryTask,
    MemoryWorldAnchor,
)
from app.models.memory_config import MemoryVisibilityConfig


def _is_cjk_char(value: str) -> bool:
    code = ord(value)
    return (
        0x4E00 <= code <= 0x9FFF  # CJK Unified Ideographs
        or 0x3400 <= code <= 0x4DBF  # CJK Extension A
        or 0xF900 <= code <= 0xFAFF  # CJK Compatibility Ideographs
        or 0x3040 <= code <= 0x309F  # Hiragana
        or 0x30A0 <= code <= 0x30FF  # Katakana
        or 0xAC00 <= code <= 0xD7AF  # Hangul syllables
    )


def _trim_to_token_budget(text: str, max_tokens: int) -> str:
    if max_tokens <= 0:
        return ""
    budget = max_tokens * 4
    used = 0
    for idx, char in enumerate(text):
        used += 4 if _is_cjk_char(char) else 1
        if used > budget:
            return text[:idx]
    return text


@dataclass
class MemoryContext:
    """Holds loaded memory data for prompt injection."""
    world_anchor: dict | None = None
    world_anchor_life_track: str | None = None
    mental_state: dict | None = None
    tasks: list[dict] = field(default_factory=list)
    characters: list[dict] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)
    chat_summaries: list[dict] = field(default_factory=list)

    def to_prompt_text(self, max_tokens: int | None = None) -> str:
        """Render loaded memory into a text block for the system prompt."""
        sections: list[str] = []

        if self.world_anchor:
            sections.append(f"[World Setting]\n{json.dumps(self.world_anchor, ensure_ascii=False)}")
        if self.world_anchor_life_track:
            sections.append(f"[Recent Life]\n{self.world_anchor_life_track}")
        if self.mental_state:
            sections.append(f"[Mental State]\n{json.dumps(self.mental_state, ensure_ascii=False)}")
        if self.tasks:
            lines = [f"{t.get('title', '')} [{t.get('status', '')}]" for t in self.tasks]
            sections.append("[Tasks]\n" + "\n".join(lines))
        if self.characters:
            lines = []
            for c in self.characters:
                parts = [c.get("name", "")]
                if c.get("relationship"):
                    parts.append(f"({c['relationship']})")
                if c.get("recent_dynamics"):
                    parts.append(f"- {c['recent_dynamics']}")
                lines.append(" ".join(parts))
            sections.append("[Known People]\n" + "\n".join(lines))
        if self.events:
            lines = []
            for e in self.events:
                parts = [e.get("title", "")]
                if e.get("event_date"):
                    parts.append(f"({e['event_date']})")
                lines.append(" ".join(parts))
            sections.append("[Events]\n" + "\n".join(lines))
        if self.chat_summaries:
            lines = [s.get("summary", "") for s in self.chat_summaries if s.get("summary")]
            if lines:
                sections.append("[Chat History Summary]\n" + "\n".join(lines))

        text = "\n\n".join(sections)
        if max_tokens is None:
            return text
        return _trim_to_token_budget(text, max_tokens)


async def _load_visibility_map(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> dict[str, bool]:
    """Load table visibility map for all configured tables."""
    vis_result = await db.execute(
        select(MemoryVisibilityConfig).where(
            MemoryVisibilityConfig.user_id == user_id,
            MemoryVisibilityConfig.character_id == character_id,
        )
    )
    return {vc.table_name: vc.visible for vc in vis_result.scalars().all()}


async def _vector_search_table(
    db: AsyncSession,
    model_cls,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    query_vector: list[float],
    top_k: int = 10,
    max_distance: float = 0.85,
) -> list:
    """Vector search on a single structured multi-row table.

    Returns up to top_k results within max_distance threshold (M4 fix).
    """
    distance = model_cls.embedding.cosine_distance(query_vector)
    stmt = (
        select(model_cls)
        .where(
            model_cls.user_id == user_id,
            model_cls.character_id == character_id,
            model_cls.embedding.isnot(None),
        )
        .where(distance <= max_distance)
        .order_by(distance)
        .limit(top_k)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


def _character_to_dict(c) -> dict:
    return {
        "name": c.name,
        "relationship": c.relationship,
        "description": c.description,
        "recent_dynamics": c.recent_dynamics,
    }


def _event_to_dict(e) -> dict:
    return {
        "title": e.title,
        "event_date": str(e.event_date) if e.event_date else None,
        "description": e.description,
    }


def _task_to_dict(t) -> dict:
    return {"title": t.title, "status": t.status}


async def load_memory_context(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    user_message: str,
    *,
    query_vector: list[float] | None = None,
    tables_hint: list[str] | None = None,
    recall_limits: dict[str, int] | None = None,
    max_distance: float = 0.85,
) -> MemoryContext:
    """Load memory tables using vector search for multi-row tables.

    Single-row tables (world_anchor, mental_state) are loaded fully
    when visible is true (default).

    Multi-row tables (characters, events, tasks) use per-table vector search
    driven by query_vector and tables_hint from the LLM query rewriter.

    chat_summaries are NOT loaded here -- they use time-indexed loading
    via load_recent_summaries() and load_summaries_for_chunks().
    """
    ctx = MemoryContext()

    # Load visibility config
    vis_map = await _load_visibility_map(db, user_id, character_id)

    # 1. world_anchor (default: visible)
    if vis_map.get("world_anchor", True):
        wa_result = await db.execute(
            select(MemoryWorldAnchor).where(
                MemoryWorldAnchor.user_id == user_id,
                MemoryWorldAnchor.character_id == character_id,
            )
        )
        wa = wa_result.scalar_one_or_none()
        if wa:
            ctx.world_anchor = wa.content
            ctx.world_anchor_life_track = wa.recent_life_track

    # 2. mental_state (default: visible)
    if vis_map.get("mental_state", True):
        ms_result = await db.execute(
            select(MemoryMentalState).where(
                MemoryMentalState.user_id == user_id,
                MemoryMentalState.character_id == character_id,
            )
        )
        ms = ms_result.scalar_one_or_none()
        if ms:
            ctx.mental_state = ms.content

    # 3-5. Multi-row tables: vector search (requires query_vector + tables_hint)
    if query_vector is not None:
        searchable = set(tables_hint or [])
        limits = recall_limits or {}

        if "characters" in searchable and vis_map.get("characters", True):
            results = await _vector_search_table(
                db, MemoryCharacter, user_id, character_id,
                query_vector, limits.get("characters", 10), max_distance,
            )
            ctx.characters = [_character_to_dict(c) for c in results]

        if "events" in searchable and vis_map.get("events", True):
            results = await _vector_search_table(
                db, MemoryEvent, user_id, character_id,
                query_vector, limits.get("events", 10), max_distance,
            )
            ctx.events = [_event_to_dict(e) for e in results]

        if "tasks" in searchable and vis_map.get("tasks", True):
            results = await _vector_search_table(
                db, MemoryTask, user_id, character_id,
                query_vector, limits.get("tasks", 10), max_distance,
            )
            ctx.tasks = [_task_to_dict(t) for t in results]

    return ctx


# ---------------------------------------------------------------------------
# Chat summary loading (time-indexed, not vector search)
# ---------------------------------------------------------------------------

async def load_recent_summaries(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    conversation_id: uuid.UUID,
    skip_turns: int,
    load_turns: int,
) -> list[dict]:
    """Load summaries for turns [skip_turns+1, skip_turns+load_turns].

    Use case A: extend context beyond the recent N rounds of full text
    by including compressed summaries for the preceding M rounds.
    Uses turn_start/turn_end integer range queries (M3 fix).
    """
    stmt = (
        select(MemoryChatSummary)
        .where(
            MemoryChatSummary.user_id == user_id,
            MemoryChatSummary.character_id == character_id,
            MemoryChatSummary.conversation_id == conversation_id,
            MemoryChatSummary.turn_end.isnot(None),
            MemoryChatSummary.turn_end <= skip_turns,
            MemoryChatSummary.turn_start >= (skip_turns - load_turns),
        )
        .order_by(MemoryChatSummary.turn_start.desc())
    )
    result = await db.execute(stmt)
    return [
        {
            "summary": s.summary,
            "turn_start": s.turn_start,
            "turn_end": s.turn_end,
            "conversation_id": str(s.conversation_id),
        }
        for s in result.scalars().all()
    ]


async def load_summaries_for_chunks(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    chunk_turn_ranges: list[tuple[int, int]],
) -> list[dict]:
    """Load summaries that cover the turn ranges of vector-hit chunks.

    Use case B: provide context around vector-retrieved chunks to prevent
    out-of-context issues. Uses turn_start/turn_end range overlap (M3 fix).
    """
    if not chunk_turn_ranges:
        return []

    # Build OR conditions for overlapping turn ranges
    conditions = []
    for turn_start, turn_end in chunk_turn_ranges:
        # Summary overlaps if: summary.turn_start <= chunk.turn_end
        #                  AND  summary.turn_end >= chunk.turn_start
        conditions.append(
            and_(
                MemoryChatSummary.turn_start <= turn_end,
                MemoryChatSummary.turn_end >= turn_start,
            )
        )

    if not conditions:
        return []

    from sqlalchemy import or_
    stmt = (
        select(MemoryChatSummary)
        .where(
            MemoryChatSummary.user_id == user_id,
            MemoryChatSummary.character_id == character_id,
            MemoryChatSummary.turn_start.isnot(None),
            MemoryChatSummary.turn_end.isnot(None),
            or_(*conditions),
        )
        .order_by(MemoryChatSummary.turn_start)
    )
    result = await db.execute(stmt)
    return [
        {
            "summary": s.summary,
            "turn_start": s.turn_start,
            "turn_end": s.turn_end,
        }
        for s in result.scalars().all()
    ]


async def load_summaries_for_vector_hits(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    chunks: list,
) -> list[dict]:
    """Load neighboring summaries for retrieved chunks in ranked-chunk order."""
    from app.models.conversation import ChatMessage
    from sqlalchemy import func

    if not chunks:
        return []

    all_msg_ids: set[uuid.UUID] = set()
    for chunk_index, chunk in enumerate(chunks):
        for mid in chunk.source_message_ids or []:
            try:
                all_msg_ids.add(uuid.UUID(mid) if isinstance(mid, str) else mid)
            except (ValueError, AttributeError):
                continue
    if not all_msg_ids:
        return []

    msg_result = await db.execute(
        select(ChatMessage.id, ChatMessage.conversation_id, ChatMessage.created_at)
        .where(ChatMessage.id.in_(all_msg_ids))
    )
    msg_rows = {
        msg_id: (conv_id, created_at)
        for msg_id, conv_id, created_at in msg_result.all()
    }
    if not msg_rows:
        return []

    summaries: list[dict] = []
    seen_summary_ids: set[uuid.UUID] = set()
    for chunk_index, chunk in enumerate(chunks):
        rows = []
        for mid in chunk.source_message_ids or []:
            try:
                row = msg_rows.get(uuid.UUID(mid) if isinstance(mid, str) else mid)
            except (ValueError, AttributeError):
                row = None
            if row is not None:
                rows.append(row)
        if not rows:
            continue

        conv_id = rows[0][0]
        timestamps = [created_at for row_conv_id, created_at in rows if row_conv_id == conv_id]
        if not timestamps:
            continue
        earliest = min(timestamps)
        latest = max(timestamps)

        before_count_result = await db.execute(
            select(func.count(ChatMessage.id)).where(
                ChatMessage.conversation_id == conv_id,
                ChatMessage.is_deleted == False,  # noqa: E712
                ChatMessage.created_at < earliest,
            )
        )
        before_count = before_count_result.scalar() or 0
        through_count_result = await db.execute(
            select(func.count(ChatMessage.id)).where(
                ChatMessage.conversation_id == conv_id,
                ChatMessage.is_deleted == False,  # noqa: E712
                ChatMessage.created_at <= latest,
            )
        )
        turn_start = before_count // 2 + 1
        turn_end = max(turn_start, ((through_count_result.scalar() or 0) + 1) // 2)

        prev_result = await db.execute(
            select(MemoryChatSummary)
            .where(
                MemoryChatSummary.user_id == user_id,
                MemoryChatSummary.character_id == character_id,
                MemoryChatSummary.conversation_id == conv_id,
                MemoryChatSummary.turn_start.isnot(None),
                MemoryChatSummary.turn_end.isnot(None),
                MemoryChatSummary.turn_end < turn_start,
            )
            .order_by(MemoryChatSummary.turn_end.desc())
            .limit(1)
        )
        next_result = await db.execute(
            select(MemoryChatSummary)
            .where(
                MemoryChatSummary.user_id == user_id,
                MemoryChatSummary.character_id == character_id,
                MemoryChatSummary.conversation_id == conv_id,
                MemoryChatSummary.turn_start.isnot(None),
                MemoryChatSummary.turn_end.isnot(None),
                MemoryChatSummary.turn_start > turn_end,
            )
            .order_by(MemoryChatSummary.turn_start)
            .limit(1)
        )

        for position, summary in (
            ("before", prev_result.scalar_one_or_none()),
            ("after", next_result.scalar_one_or_none()),
        ):
            if summary is None or summary.id in seen_summary_ids:
                continue
            seen_summary_ids.add(summary.id)
            summaries.append({
                "summary": summary.summary,
                "position": position,
                "chunk_index": chunk_index,
                "turn_start": summary.turn_start,
                "turn_end": summary.turn_end,
                "conversation_id": str(summary.conversation_id),
            })

    return summaries
