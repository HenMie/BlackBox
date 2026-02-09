"""Sticker matching and context injection services.

- match_sticker_by_keyword: find best sticker for a keyword
- resolve_sticker_markers: parse [sticker:keyword] in AI output
- build_sticker_context: generate context string for user-sent stickers
"""
from __future__ import annotations

import re
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.media import Sticker, StickerPack

STICKER_MARKER_RE = re.compile(r"\[sticker:([^\]]+)\]")


async def match_sticker_by_keyword(
    db: AsyncSession,
    user_id: uuid.UUID,
    keyword: str,
) -> Sticker | None:
    """Find the best matching sticker for a keyword across user's packs.

    Scoring: exact match in trigger_keywords scores 1.0,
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
    """Score a sticker against a keyword.

    Checks trigger_keywords (comma-separated) and label.
    """
    score = 0.0

    # Check trigger_keywords
    if sticker.trigger_keywords:
        keywords = [k.strip().lower() for k in sticker.trigger_keywords.split(",") if k.strip()]
        if keyword in keywords:
            return 1.0  # exact match
        for kw in keywords:
            if keyword in kw or kw in keyword:
                overlap = min(len(keyword), len(kw)) / max(len(keyword), len(kw))
                score = max(score, 0.5 + 0.4 * overlap)

    # Check label
    label_lower = sticker.label.lower()
    if keyword == label_lower:
        score = max(score, 0.9)
    elif keyword in label_lower or label_lower in keyword:
        overlap = min(len(keyword), len(label_lower)) / max(len(keyword), len(label_lower))
        score = max(score, 0.3 + 0.3 * overlap)

    return score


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
    """Build context description for a sticker sent by the user.

    Injected into LLM context so the AI understands the sticker.
    """
    parts = [f"[User sent sticker: {sticker.label}"]
    if sticker.emotion_tags:
        parts.append(f"(emotion: {sticker.emotion_tags})")
    parts[-1] += "]"
    return " ".join(parts)


def build_sticker_context_from_meta(meta: dict) -> str:
    """Build context description from message metadata (sticker_label, sticker_emotions)."""
    ctx = f"[User sent sticker: {meta['sticker_label']}"
    if meta.get("sticker_emotions"):
        ctx += f" (emotion: {meta['sticker_emotions']})"
    ctx += "]"
    return ctx
