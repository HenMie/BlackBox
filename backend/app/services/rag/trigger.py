from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field

from sqlalchemy import select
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

_TRIGGER_KEYWORDS: dict[str, set[str]] = {
    "world_anchor": {
        "世界", "world", "设定", "setting", "背景", "background",
        "地点", "place", "location", "住", "live", "城市", "city",
        "生活", "life", "日常", "daily",
    },
    "mental_state": {
        "心情", "mood", "感觉", "feel", "情绪", "emotion", "状态", "state",
        "心理", "mental", "压力", "stress", "开心", "happy", "难过", "sad",
        "焦虑", "anxious", "累", "tired",
    },
    "characters": {
        "谁", "who", "人", "person", "朋友", "friend", "关系", "relationship",
        "认识", "know", "名字", "name", "家人", "family", "同事", "colleague",
    },
    "chat_summaries": {
        "之前", "before", "上次", "last time", "聊过", "talked", "说过", "said",
        "记得", "remember", "提到", "mentioned", "讨论", "discussed", "回忆", "recall",
    },
    "events": {
        "事件", "event", "发生", "happened", "日期", "date", "计划", "plan",
        "生日", "birthday", "纪念", "anniversary", "约会", "appointment", "安排", "schedule",
    },
    "tasks": {
        "任务", "task", "待办", "todo", "进度", "progress",
        "完成", "complete", "做", "do", "计划", "plan",
        "安排", "arrange", "提醒", "remind",
    },
}


@dataclass
class MemoryContext:
    """Holds loaded memory data for prompt injection."""
    world_anchor: dict | None = None
    world_anchor_life_track: str | None = None
    mental_state: dict | None = None
    characters: list[dict] = field(default_factory=list)
    chat_summaries: list[dict] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)
    tasks: list[dict] = field(default_factory=list)

    def to_prompt_text(self) -> str:
        """Render loaded memory into a text block for the system prompt."""
        sections: list[str] = []

        if self.world_anchor:
            sections.append(f"[World Setting]\n{json.dumps(self.world_anchor, ensure_ascii=False)}")
        if self.world_anchor_life_track:
            sections.append(f"[Recent Life]\n{self.world_anchor_life_track}")
        if self.mental_state:
            sections.append(f"[Mental State]\n{json.dumps(self.mental_state, ensure_ascii=False)}")
        if self.characters:
            lines = []
            for c in self.characters:
                parts = [c.get("name", "")]
                if c.get("relationship"):
                    parts.append(f"({c['relationship']})")
                if c.get("recent_dynamics"):
                    parts.append(f"- {c['recent_dynamics']}")
                lines.append(" ".join(parts))
            sections.append(f"[Known People]\n" + "\n".join(lines))
        if self.chat_summaries:
            lines = [s.get("summary", "") for s in self.chat_summaries if s.get("summary")]
            if lines:
                sections.append(f"[Chat History Summary]\n" + "\n".join(lines))
        if self.events:
            lines = []
            for e in self.events:
                parts = [e.get("title", "")]
                if e.get("event_date"):
                    parts.append(f"({e['event_date']})")
                lines.append(" ".join(parts))
            sections.append(f"[Events]\n" + "\n".join(lines))
        if self.tasks:
            lines = [f"{t.get('title', '')} [{t.get('status', '')}]" for t in self.tasks]
            sections.append(f"[Tasks]\n" + "\n".join(lines))

        return "\n\n".join(sections)


def detect_triggered_tables(user_message: str) -> set[str]:
    """Detect which memory tables should be loaded based on keyword matching."""
    msg_lower = user_message.lower()
    triggered: set[str] = set()
    for table_name, keywords in _TRIGGER_KEYWORDS.items():
        for kw in keywords:
            if kw in msg_lower:
                triggered.add(table_name)
                break
    return triggered


async def load_memory_context(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    user_message: str,
    *,
    token_budget: int = 2000,
) -> MemoryContext:
    """Load memory tables based on trigger rules and visibility config.

    All 6 tables respect trigger_mode from MemoryVisibilityConfig:
    - "always": loaded every turn (default for world_anchor, mental_state)
    - "semantic": loaded when keyword match is detected (default for others)
    - "manual": never auto-loaded
    """
    ctx = MemoryContext()

    # Load visibility config for this character
    vis_result = await db.execute(
        select(MemoryVisibilityConfig).where(
            MemoryVisibilityConfig.user_id == user_id,
            MemoryVisibilityConfig.character_id == character_id,
            MemoryVisibilityConfig.visible == True,  # noqa: E712
        )
    )
    visibility_map: dict[str, str] = {}
    for vc in vis_result.scalars().all():
        visibility_map[vc.table_name] = vc.trigger_mode

    # Detect triggered tables from user message
    triggered = detect_triggered_tables(user_message)

    # Table 1: world_anchor (default: always)
    table_mode = visibility_map.get("world_anchor", "always")
    if table_mode == "always" or (table_mode == "semantic" and "world_anchor" in triggered):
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

    # Table 2: mental_state (default: always)
    table_mode = visibility_map.get("mental_state", "always")
    if table_mode == "always" or (table_mode == "semantic" and "mental_state" in triggered):
        ms_result = await db.execute(
            select(MemoryMentalState).where(
                MemoryMentalState.user_id == user_id,
                MemoryMentalState.character_id == character_id,
            )
        )
        ms = ms_result.scalar_one_or_none()
        if ms:
            ctx.mental_state = ms.content

    # Table 3: characters
    table_mode = visibility_map.get("characters", "semantic")
    if table_mode == "always" or (table_mode == "semantic" and "characters" in triggered):
        chars_result = await db.execute(
            select(MemoryCharacter).where(
                MemoryCharacter.user_id == user_id,
                MemoryCharacter.character_id == character_id,
            ).order_by(MemoryCharacter.updated_at.desc()).limit(20)
        )
        for c in chars_result.scalars().all():
            ctx.characters.append({
                "name": c.name,
                "relationship": c.relationship,
                "recent_dynamics": c.recent_dynamics,
            })

    # Table 5: chat_summaries
    table_mode = visibility_map.get("chat_summaries", "semantic")
    if table_mode == "always" or (table_mode == "semantic" and "chat_summaries" in triggered):
        sums_result = await db.execute(
            select(MemoryChatSummary).where(
                MemoryChatSummary.user_id == user_id,
                MemoryChatSummary.character_id == character_id,
            ).order_by(MemoryChatSummary.created_at.desc()).limit(10)
        )
        for s in sums_result.scalars().all():
            ctx.chat_summaries.append({"summary": s.summary})

    # Table 6: events
    table_mode = visibility_map.get("events", "semantic")
    if table_mode == "always" or (table_mode == "semantic" and "events" in triggered):
        events_result = await db.execute(
            select(MemoryEvent).where(
                MemoryEvent.user_id == user_id,
                MemoryEvent.character_id == character_id,
            ).order_by(MemoryEvent.event_date.desc().nulls_last()).limit(10)
        )
        for e in events_result.scalars().all():
            ctx.events.append({
                "title": e.title,
                "event_date": str(e.event_date) if e.event_date else None,
                "description": e.description,
            })

    # Table 4: tasks (load if within budget, respecting trigger mode)
    estimated_chars = len(ctx.to_prompt_text())
    remaining_budget = token_budget * 4 - estimated_chars  # rough char estimate
    if remaining_budget > 200:
        table_mode = visibility_map.get("tasks", "semantic")
        if table_mode == "always" or (table_mode == "semantic" and "tasks" in triggered):
            tasks_result = await db.execute(
                select(MemoryTask).where(
                    MemoryTask.user_id == user_id,
                    MemoryTask.character_id == character_id,
                    MemoryTask.status != "completed",
                ).order_by(MemoryTask.created_at.desc()).limit(10)
            )
            for t in tasks_result.scalars().all():
                ctx.tasks.append({"title": t.title, "status": t.status})

    return ctx
