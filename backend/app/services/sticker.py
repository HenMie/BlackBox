"""Sticker matching and context injection services.

- match_sticker_by_keyword: find best sticker for a keyword
- resolve_sticker_markers: parse [sticker:keyword] in AI output
- build_sticker_context: generate context string for user-sent stickers
"""
from __future__ import annotations

import base64
import re
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.constants import TaskType
from app.models.media import MediaAsset, Sticker, StickerPack
from app.services.llm.base import LLMMessage
from app.services.llm.gateway import ModelPolicy
from app.services.token_usage_runtime import safe_record_usage

STICKER_MARKER_RE = re.compile(r"\[sticker:([^\]]+)\]")


async def match_sticker_by_keyword(
    db: AsyncSession,
    user_id: uuid.UUID,
    keyword: str,
) -> Sticker | None:
    """Find the best matching sticker for a keyword across user's packs.

    Scoring: exact match in tags scores 1.0,
    partial/substring match scores by overlap ratio.
    Returns the highest-scoring sticker or None.
    """
    keyword_lower = keyword.strip().lower()
    if not keyword_lower:
        return None

    result = await db.execute(
        select(Sticker).join(StickerPack, Sticker.pack_id == StickerPack.id).where(
            StickerPack.user_id == user_id,
        )
    )
    stickers = result.scalars().all()

    best: Sticker | None = None
    best_score = 0.0

    for sticker in stickers:
        score = _compute_match_score(sticker, keyword_lower)
        if score > best_score:
            best_score = score
            best = sticker

    return best if best_score > 0 else None


def _compute_match_score(sticker: Sticker, keyword: str) -> float:
    """Score a sticker against a keyword using unified tags."""
    score = 0.0
    if not sticker.tags:
        return score
    tags = [t.strip().lower() for t in sticker.tags.split(",") if t.strip()]
    if keyword in tags:
        return 1.0  # exact match
    for tag in tags:
        if keyword in tag or tag in keyword:
            overlap = min(len(keyword), len(tag)) / max(len(keyword), len(tag))
            score = max(score, 0.5 + 0.4 * overlap)
    return score


compute_match_score = _compute_match_score


async def resolve_sticker_markers(
    db: AsyncSession,
    user_id: uuid.UUID,
    text: str,
) -> tuple[str, list[Sticker]]:
    """Parse [sticker:keyword] markers in AI output text.

    Returns (cleaned_text, matched_stickers).
    Unmatched markers are stripped.
    """
    matches = list(STICKER_MARKER_RE.finditer(text))
    if not matches:
        return text, []

    resolved: list[Sticker] = []
    cleaned = text

    for match in reversed(matches):  # reverse to preserve indices
        keyword = match.group(1)
        sticker = await match_sticker_by_keyword(db, user_id, keyword)
        if sticker:
            resolved.insert(0, sticker)
        # Remove the marker from text
        cleaned = cleaned[:match.start()] + cleaned[match.end():]

    return cleaned.strip(), resolved


def build_sticker_context(sticker: Sticker) -> str:
    """Build context description for a sticker sent by the user."""
    return f"[User sent sticker: {sticker.tags if sticker.tags is not None else 'unknown'}]"


def build_sticker_context_from_meta(meta: dict) -> str:
    """Build context description from message metadata (supports both old and new formats)."""
    if meta.get("sticker_tags"):
        return f"[User sent sticker: {meta['sticker_tags']}]"
    # Legacy fallback
    ctx = f"[User sent sticker: {meta.get('sticker_label', 'unknown')}"
    if meta.get("sticker_emotions"):
        ctx += f" (emotion: {meta['sticker_emotions']})"
    ctx += "]"
    return ctx


async def auto_tag_sticker(
    db: AsyncSession,
    user_id: uuid.UUID,
    asset: MediaAsset,
    locale: str = "zh-CN",
) -> list[str]:
    """Generate tags for a sticker image using Vision LLM.

    Returns empty list if no vision model is configured or on any error.
    """
    # Read and encode image
    settings = get_settings()
    image_path = Path(settings.STORAGE_PATH) / asset.storage_path
    try:
        import aiofiles
        async with aiofiles.open(image_path, "rb") as f:
            image_bytes = await f.read()
    except (FileNotFoundError, OSError):
        return []
    base64_data = base64.b64encode(image_bytes).decode("utf-8")

    # Resolve vision adapter (graceful degradation)
    try:
        adapter = await ModelPolicy.resolve(db, user_id, TaskType.VISION)
    except ValueError:
        return []

    # Build locale-aware prompt
    locale_instruction = {
        "zh-CN": "请用中文生成标签。",
        "en": "Generate tags in English.",
    }.get(locale, "Generate tags in English.")

    msg = LLMMessage(
        role="user",
        content=(
            "Describe this sticker image with 5-10 short tags (single words or short phrases) "
            "that capture its visual content, emotion, and possible usage scenarios. "
            "Return ONLY a comma-separated list of tags, nothing else. "
            f"{locale_instruction} "
            "Example output: happy, cat, waving, greeting, cute"
        ),
        images=[base64_data],
    )

    response = await adapter.generate([msg], temperature=0.3, max_tokens=200)
    await safe_record_usage(
        db,
        user_id,
        response.usage,
        task_type=TaskType.VISION,
    )

    # Robust response parsing
    raw = response.content.strip().strip('"').strip("'")
    raw = raw.replace("\n", ",")
    parts = [t.strip() for t in raw.split(",")]
    parts = [t for t in parts if t and len(t) <= 50]  # discard empty and sentence-length

    # Deduplicate while preserving order
    seen: set[str] = set()
    tags: list[str] = []
    for t in parts:
        t_lower = t.lower()
        if t_lower not in seen:
            seen.add(t_lower)
            tags.append(t)

    return tags
