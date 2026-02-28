from __future__ import annotations

from typing import Any


def is_official_openai(base_url: str) -> bool:
    return "api.openai.com" in base_url.lower()


def resolve_reasoning_effort(
    *,
    model: str,
    reasoning_effort: str | None,
    thinking: bool,
) -> str | None:
    if reasoning_effort is not None:
        return reasoning_effort
    if not thinking:
        return None
    normalized_model = model.lower()
    if normalized_model.startswith("gpt-5-pro"):
        return "high"
    if normalized_model.startswith(("gpt-5.1", "gpt-5", "o1", "o3", "o4")):
        return "medium"
    return None


def _append_text(chunks: list[str], value: Any) -> None:
    if isinstance(value, str) and value:
        chunks.append(value)


def extract_reasoning_chunks(delta: dict[str, Any]) -> list[str]:
    chunks: list[str] = []
    _append_text(chunks, delta.get("reasoning_content"))
    reasoning = delta.get("reasoning")
    if isinstance(reasoning, str):
        chunks.append(reasoning)
    elif isinstance(reasoning, dict):
        _append_text(chunks, reasoning.get("text"))
        _append_text(chunks, reasoning.get("content"))
        summary = reasoning.get("summary")
        if isinstance(summary, list):
            for item in summary:
                if isinstance(item, dict):
                    _append_text(chunks, item.get("text"))
                    _append_text(chunks, item.get("content"))
                else:
                    _append_text(chunks, item)
        elif isinstance(summary, dict):
            _append_text(chunks, summary.get("text"))
            _append_text(chunks, summary.get("content"))
        else:
            _append_text(chunks, summary)
    content = delta.get("content")
    if not isinstance(content, list):
        return chunks
    for part in content:
        if not isinstance(part, dict):
            continue
        part_type = str(part.get("type", "")).lower()
        if part_type in {"reasoning", "reasoning_content", "thinking"}:
            _append_text(chunks, part.get("text"))
            _append_text(chunks, part.get("content"))
    return chunks


def extract_content_chunks(delta: dict[str, Any]) -> list[str]:
    content = delta.get("content")
    chunks: list[str] = []
    if isinstance(content, str):
        chunks.append(content)
        return chunks
    if not isinstance(content, list):
        return chunks
    for part in content:
        if isinstance(part, str):
            chunks.append(part)
            continue
        if not isinstance(part, dict):
            continue
        part_type = str(part.get("type", "")).lower()
        if part_type in {"reasoning", "reasoning_content", "thinking"}:
            continue
        _append_text(chunks, part.get("text"))
        _append_text(chunks, part.get("content"))
    return chunks
