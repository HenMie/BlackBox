from __future__ import annotations


INTERLEAVED_THINKING_BETA = "interleaved-thinking-2025-05-14"
_EFFORT_TO_BUDGET_RATIO = {
    "low": 0.3,
    "medium": 0.5,
    "high": 0.8,
    "minimal": 0.2,
    "xhigh": 0.9,
}


def is_claude4_family(model: str) -> bool:
    normalized = model.lower()
    return normalized.startswith(("claude-opus-4", "claude-sonnet-4"))


def should_use_interleaved_beta(base_url: str, model: str, thinking: bool) -> bool:
    if not thinking:
        return False
    if "api.anthropic.com" not in base_url.lower():
        return False
    return is_claude4_family(model)


def resolve_thinking_budget(max_tokens: int, reasoning_effort: str | None) -> int:
    if not reasoning_effort:
        return max_tokens
    ratio = _EFFORT_TO_BUDGET_RATIO.get(reasoning_effort.lower())
    if ratio is None:
        return max_tokens
    budget = int(max_tokens * ratio)
    budget = max(1024, budget)
    return min(max_tokens, budget)


def extract_stream_chunks(event: dict) -> list[tuple[str, str]]:
    event_type = event.get("type")
    if event_type == "content_block_start":
        block = event.get("content_block", {})
        if not isinstance(block, dict):
            return []
        block_type = block.get("type", "")
        if block_type == "thinking":
            thinking = block.get("thinking")
            return [("thinking", thinking)] if isinstance(thinking, str) and thinking else []
        if block_type == "text":
            text = block.get("text")
            return [("content", text)] if isinstance(text, str) and text else []
        return []
    if event_type != "content_block_delta":
        return []
    delta = event.get("delta", {})
    if not isinstance(delta, dict):
        return []
    delta_type = delta.get("type", "")
    if delta_type == "thinking_delta":
        thinking = delta.get("thinking")
        return [("thinking", thinking)] if isinstance(thinking, str) and thinking else []
    if delta_type == "text_delta":
        text = delta.get("text")
        return [("content", text)] if isinstance(text, str) and text else []
    if delta_type == "signature_delta":
        return []
    chunks: list[tuple[str, str]] = []
    thinking_text = delta.get("thinking")
    text = delta.get("text")
    if isinstance(thinking_text, str) and thinking_text:
        chunks.append(("thinking", thinking_text))
    if isinstance(text, str) and text:
        chunks.append(("content", text))
    return chunks
