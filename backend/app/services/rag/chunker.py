from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime

from app.models.conversation import ChatMessage


@dataclass
class TextChunk:
    text: str
    metadata: dict = field(default_factory=dict)

    def metadata_json(self) -> str:
        return json.dumps(self.metadata, ensure_ascii=False, default=str)


def chunk_by_turns(
    messages: list[ChatMessage],
    max_chunk_chars: int = 2000,
    speaker_labels: dict[str, str] | None = None,
) -> list[TextChunk]:
    """Split conversation messages into chunks by user+assistant turn pairs.

    Each chunk contains one or more turn pairs, with metadata recording
    the date, time, speakers involved, and source message IDs.
    """
    if not messages:
        return []

    chunks: list[TextChunk] = []
    current_lines: list[str] = []
    current_len = 0
    speakers: set[str] = set()
    first_ts: datetime | None = None
    last_ts: datetime | None = None
    current_message_ids: list[str] = []

    def _flush():
        nonlocal current_lines, current_len, speakers, first_ts, last_ts, current_message_ids
        if not current_lines:
            return
        text = "\n".join(current_lines)
        meta = {
            "speakers": sorted(speakers),
            "turn_count": len(current_lines),
            "message_ids": list(current_message_ids),
        }
        if first_ts:
            meta["date"] = first_ts.strftime("%Y-%m-%d")
            meta["time_start"] = first_ts.strftime("%H:%M")
        if last_ts:
            meta["time_end"] = last_ts.strftime("%H:%M")
        chunks.append(TextChunk(text=text, metadata=meta))
        current_lines = []
        current_len = 0
        speakers = set()
        first_ts = None
        last_ts = None
        current_message_ids = []

    for msg in messages:
        content = (msg.content or "").strip()
        if not content:
            continue

        speaker = speaker_labels.get(msg.role, msg.role) if speaker_labels else msg.role
        line = f"{speaker}: {content}"
        line_len = len(line)

        # Flush if adding this line would exceed limit
        if current_lines and current_len + line_len + 1 > max_chunk_chars:
            _flush()

        current_lines.append(line)
        current_len += line_len + 1  # +1 for newline
        speakers.add(speaker)
        current_message_ids.append(str(msg.id))
        ts = msg.created_at
        if ts:
            if first_ts is None:
                first_ts = ts
            last_ts = ts

        # Flush after assistant reply completes a turn pair
        if msg.role == "assistant" and current_len >= max_chunk_chars // 2:
            _flush()

    _flush()
    return chunks
