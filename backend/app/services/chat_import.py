"""Chat history import service — SillyTavern JSONL & LobeHub v2.0 JSON.

Parses external chat exports and merges them into an existing BlackBox
conversation, rebuilding the parent_id chain by created_at ordering.
"""

from __future__ import annotations

import json
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import MessageRole
from app.exceptions import NotFoundError, ValidationError
from app.models.conversation import Conversation, Message
from app.services.message_branch import effective_active_message_ids_query

# ── Limits ───────────────────────────────────────────────────────

MAX_IMPORT_MESSAGES = 10_000
MAX_SWIPE_ALTERNATIVES = 50


# ── Internal data class ──────────────────────────────────────────


@dataclass
class ImportedMessage:
    role: str
    content: str
    created_at: datetime
    thinking: str | None = None
    metadata_: dict | None = None
    swipe_alternatives: list[str] | None = None


# ── Format parsers ───────────────────────────────────────────────


def parse_sillytavern(raw: bytes) -> tuple[list[ImportedMessage], int]:
    """Parse a SillyTavern JSONL file.

    Returns (messages, skipped_count).
    """
    lines = raw.decode("utf-8-sig").splitlines()
    if not lines:
        raise ValidationError("Empty JSONL file")

    # Line 0 is chat metadata — skip it
    messages: list[ImportedMessage] = []
    skipped = 0

    for line in lines[1:]:
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValidationError(f"Invalid JSON on line: {exc}")

        # Skip system messages
        if obj.get("is_system"):
            skipped += 1
            continue

        content = (obj.get("mes") or "").strip()
        if not content:
            skipped += 1
            continue

        role = MessageRole.USER if obj.get("is_user") else MessageRole.ASSISTANT

        # Timestamp
        send_date = obj.get("send_date")
        if not send_date:
            skipped += 1
            continue
        created_at = _parse_datetime(send_date)

        # Extra fields
        extra = obj.get("extra") or {}
        thinking = extra.get("reasoning") or None
        if thinking is not None:
            thinking = thinking.strip() or None

        meta: dict = {"source": "sillytavern"}
        if extra.get("model"):
            meta["model"] = extra["model"]

        # Swipes handling
        swipes_raw = obj.get("swipes") or []
        swipe_id = obj.get("swipe_id", 0)
        swipe_alternatives: list[str] | None = None

        if len(swipes_raw) > 1:
            # Collect non-active swipe contents (capped)
            alts = []
            for idx, swipe_content in enumerate(swipes_raw):
                if idx != swipe_id and swipe_content and swipe_content.strip():
                    alts.append(swipe_content.strip())
                    if len(alts) >= MAX_SWIPE_ALTERNATIVES:
                        break
            if alts:
                swipe_alternatives = alts

        messages.append(ImportedMessage(
            role=role,
            content=content,
            created_at=created_at,
            thinking=thinking,
            metadata_=meta,
            swipe_alternatives=swipe_alternatives,
        ))

        if len(messages) >= MAX_IMPORT_MESSAGES:
            break

    return messages, skipped


def parse_lobehub(raw: bytes) -> tuple[list[ImportedMessage], int]:
    """Parse a LobeHub v2.0 JSON export.

    Returns (messages, skipped_count).
    """
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ValidationError(f"Invalid JSON: {exc}")

    version = data.get("version")
    if version != "2.0":
        raise ValidationError(
            f"Unsupported LobeHub export version: {version!r}. Only v2.0 is supported."
        )

    raw_messages = data.get("messages")
    if not isinstance(raw_messages, list):
        raise ValidationError("Missing or invalid 'messages' array")

    messages: list[ImportedMessage] = []
    skipped = 0

    for obj in raw_messages:
        role_str = obj.get("role", "")

        # Skip system and tool messages
        if role_str in ("system", "tool"):
            skipped += 1
            continue

        # Skip assistant messages that are pure tool-call intermediaries
        if role_str == "assistant" and obj.get("tools"):
            content_text = (obj.get("content") or "").strip()
            if not content_text:
                skipped += 1
                continue

        if role_str not in ("user", "assistant"):
            skipped += 1
            continue

        content = (obj.get("content") or "").strip()
        if not content:
            skipped += 1
            continue

        role = MessageRole.USER if role_str == "user" else MessageRole.ASSISTANT

        created_at_str = obj.get("createdAt")
        if not created_at_str:
            skipped += 1
            continue
        created_at = _parse_datetime(created_at_str)

        # Reasoning / thinking
        thinking: str | None = None
        reasoning = obj.get("reasoning")
        if reasoning:
            if isinstance(reasoning, dict):
                thinking = (reasoning.get("content") or "").strip() or None
            elif isinstance(reasoning, str):
                thinking = reasoning.strip() or None

        meta: dict = {"source": "lobehub"}
        if obj.get("model"):
            meta["model"] = obj["model"]
        if obj.get("provider"):
            meta["provider"] = obj["provider"]

        messages.append(ImportedMessage(
            role=role,
            content=content,
            created_at=created_at,
            thinking=thinking,
            metadata_=meta,
        ))

        if len(messages) >= MAX_IMPORT_MESSAGES:
            break

    return messages, skipped


# ── Merge algorithm ──────────────────────────────────────────────


async def merge_into_conversation(
    db: AsyncSession,
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
    imported: list[ImportedMessage],
) -> dict:
    """Merge imported messages into an existing conversation by timestamp.

    Returns a dict with ``imported_count`` and ``skipped_count``.
    """
    lock_result = await db.execute(
        select(Conversation)
        .where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        )
        .with_for_update()
    )
    conversation = lock_result.scalar_one_or_none()
    if conversation is None:
        raise NotFoundError("Conversation not found")

    if not imported:
        await db.commit()
        return {"imported_count": 0, "skipped_count": 0}

    # 1. Load and lock only the branch reachable through active ancestors.
    effective_message_ids = effective_active_message_ids_query(conversation_id)
    result = await db.execute(
        select(Message)
        .join(effective_message_ids, Message.id == effective_message_ids.c.id)
        .where(
            Message.conversation_id == conversation_id,
        )
        .order_by(Message.created_at, Message.id)
        .with_for_update(of=Message)
    )
    existing: list[Message] = list(result.scalars().all())

    # Build a set of (content, created_at) for deduplication
    existing_fingerprints: set[tuple[str, datetime]] = set()
    for msg in existing:
        if msg.content:
            existing_fingerprints.add((msg.content.strip(), msg.created_at))

    # 2. Filter out duplicates from imported messages
    unique_imported: list[ImportedMessage] = []
    skipped = 0
    for imp in imported:
        if (imp.content, imp.created_at) in existing_fingerprints:
            skipped += 1
        else:
            unique_imported.append(imp)

    if not unique_imported:
        await db.commit()
        return {"imported_count": 0, "skipped_count": skipped}

    # 3. Resolve timestamp collisions — deterministic O(N) using a counter
    ts_counter: Counter[datetime] = Counter()
    for m in existing:
        ts_counter[m.created_at] = 1  # mark existing timestamps as occupied

    for imp in unique_imported:
        base_ts = imp.created_at
        offset = ts_counter.get(base_ts, 0)
        if offset > 0:
            imp.created_at = base_ts + timedelta(microseconds=offset)
        ts_counter[base_ts] = offset + 1

    # 4. Create Message ORM instances for imported messages
    new_messages: list[Message] = []
    # Also track regen groups for swipes
    swipe_extra_messages: list[Message] = []

    for imp in unique_imported:
        msg = Message(
            id=uuid.uuid4(),
            conversation_id=conversation_id,
            role=imp.role,
            content=imp.content,
            is_deleted=False,
            thinking=imp.thinking,
            metadata_=dict(imp.metadata_ or {}),
            status="complete",
            created_at=imp.created_at,
            updated_at=imp.created_at,
        )
        new_messages.append(msg)

        # Imported swipes are represented as sibling nodes with the same parent.
        if imp.swipe_alternatives:
            for alt_content in imp.swipe_alternatives:
                alt_msg = Message(
                    id=uuid.uuid4(),
                    conversation_id=conversation_id,
                    role=imp.role,
                    content=alt_content,
                    is_deleted=False,
                    thinking=None,
                    metadata_={
                        **dict(imp.metadata_ or {}),
                        "imported_swipe_sibling_of": str(msg.id),
                    },
                    status="complete",
                    created_at=imp.created_at,
                    updated_at=imp.created_at,
                )
                swipe_extra_messages.append(alt_msg)

    # 5. Merge-sort existing + new by created_at, rebuild parent_id chain
    all_active: list[Message] = existing + new_messages
    all_active.sort(key=lambda m: m.created_at)

    # Rebuild parent_id chain
    prev: Message | None = None
    for msg in all_active:
        new_parent_id = prev.id if prev else None
        if msg.parent_id != new_parent_id:
            msg.parent_id = new_parent_id
        prev = msg

    active_message_by_id = {message.id: message for message in new_messages}
    for alt_msg in swipe_extra_messages:
        sibling_id = uuid.UUID(alt_msg.metadata_["imported_swipe_sibling_of"])
        alt_msg.parent_id = active_message_by_id[sibling_id].parent_id

    # 6. Persist
    for msg in new_messages:
        db.add(msg)
    for msg in swipe_extra_messages:
        db.add(msg)

    if all_active:
        conversation.active_message_id = all_active[-1].id

    await db.commit()

    imported_count = len(new_messages) + len(swipe_extra_messages)
    return {"imported_count": imported_count, "skipped_count": skipped}


# ── Helpers ──────────────────────────────────────────────────────


def _parse_datetime(value: str) -> datetime:
    """Parse an ISO 8601 or numeric Unix-ms timestamp string."""
    # Handle numeric Unix timestamps in milliseconds (e.g. "1738885605200")
    if value.isdigit() and len(value) >= 10:
        try:
            epoch_seconds = int(value) / 1000
            return datetime.fromtimestamp(epoch_seconds, tz=timezone.utc)
        except (ValueError, OverflowError, OSError):
            raise ValidationError(f"Invalid numeric timestamp: {value!r}")

    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        raise ValidationError(f"Invalid datetime: {value!r}")
    # Ensure timezone-aware (default to UTC)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt
