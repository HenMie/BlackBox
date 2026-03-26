from __future__ import annotations

import logging
import uuid
from typing import Any

import httpx

from app.config import get_settings
from app.services.llm.base import UsageInfo

logger = logging.getLogger(__name__)

_REQUEST_TIMEOUT_SECONDS = 15


class CandidateWriteClientError(RuntimeError):
    """Raised when the Rust candidate-write lane cannot be reached or rejects a write."""


def rust_candidate_write_enabled() -> bool:
    settings = get_settings()
    return settings.RUST_RUNTIME_MODE == "candidate_write"


def _candidate_write_base_url() -> str:
    settings = get_settings()
    raw = (settings.RUST_CANDIDATE_WRITE_BASE_URL or "").strip()
    if not raw:
        raise CandidateWriteClientError(
            "RUST_CANDIDATE_WRITE_BASE_URL is required when RUST_RUNTIME_MODE=candidate_write",
        )
    return raw.rstrip("/")


async def _post_candidate_write(path: str, payload: dict[str, Any]) -> dict[str, Any]:
    url = f"{_candidate_write_base_url()}{path}"
    async with httpx.AsyncClient(
        timeout=_REQUEST_TIMEOUT_SECONDS,
        follow_redirects=False,
    ) as client:
        response = await client.post(url, json=payload)

    try:
        body = response.json()
    except ValueError:
        body = {"raw_text": response.text}

    if response.is_success:
        if not isinstance(body, dict):
            raise CandidateWriteClientError(
                f"Rust candidate-write endpoint returned non-object JSON for {path}",
            )
        return body

    raise CandidateWriteClientError(
        f"Rust candidate-write endpoint {path} failed with HTTP {response.status_code}: {body}",
    )


async def create_candidate_message_start(
    *,
    conversation_id: uuid.UUID,
    parent_id: uuid.UUID,
    regen_group_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/message-start",
        {
            "conversation_id": str(conversation_id),
            "parent_id": str(parent_id),
            "regen_group_id": str(regen_group_id) if regen_group_id else None,
        },
    )


async def persist_candidate_message_content(
    *,
    assistant_message_id: uuid.UUID,
    final_content: str,
    thinking: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/message-content",
        {
            "assistant_message_id": str(assistant_message_id),
            "final_content": final_content,
            "thinking": thinking,
            "metadata": metadata,
        },
    )


def _token_usage_plan_payload(
    *,
    assistant_message_id: uuid.UUID,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    usage: UsageInfo,
) -> dict[str, Any]:
    return {
        "assistant_message_id": str(assistant_message_id),
        "token_usage": {
            "user_id": str(user_id),
            "conversation_id": str(conversation_id),
            "model_preset_id": (
                str(usage.model_preset_id) if usage.model_preset_id else None
            ),
            "provider": usage.provider,
            "model": usage.model,
            "task_type": usage.task_type or "unknown",
            "prompt_tokens": usage.prompt_tokens,
            "cache_write_prompt_tokens": usage.cache_write_prompt_tokens,
            "cache_read_prompt_tokens": usage.cache_read_prompt_tokens,
            "completion_tokens": usage.completion_tokens,
            "total_tokens": usage.total_tokens,
            "estimated_cost": usage.estimated_cost,
        },
        "memory_writeback": None,
    }


async def record_candidate_token_usage(
    *,
    assistant_message_id: uuid.UUID,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    usage: UsageInfo,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/token-usage",
        _token_usage_plan_payload(
            assistant_message_id=assistant_message_id,
            user_id=user_id,
            conversation_id=conversation_id,
            usage=usage,
        ),
    )


async def enqueue_candidate_memory_writeback(
    *,
    message_id: uuid.UUID,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    conversation_id: uuid.UUID,
    user_profile_id: uuid.UUID | None,
    message_ids: list[uuid.UUID],
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-writeback",
        {
            "message_id": str(message_id),
            "command": {
                "user_id": str(user_id),
                "character_id": str(character_id),
                "conversation_id": str(conversation_id),
                "user_profile_id": (
                    str(user_profile_id) if user_profile_id else None
                ),
                "message_ids": [str(item) for item in message_ids],
            },
        },
    )


async def prepare_candidate_memory_writeback(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    conversation_id: uuid.UUID,
    message_ids: list[uuid.UUID],
    user_profile_id: uuid.UUID | None = None,
    max_chunk_chars: int = 2000,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-writeback-prepare",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
            "conversation_id": str(conversation_id),
            "message_ids": [str(item) for item in message_ids],
            "user_profile_id": str(user_profile_id) if user_profile_id else None,
            "max_chunk_chars": max_chunk_chars,
        },
    )


async def store_candidate_memory_vectors(
    *,
    records: list[dict[str, Any]],
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-writeback-store",
        {
            "records": records,
        },
    )


async def embed_candidate_memory_texts(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    conversation_id: uuid.UUID,
    texts: list[str],
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-writeback-embed",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
            "conversation_id": str(conversation_id),
            "texts": texts,
        },
    )


async def generate_candidate_text(
    *,
    user_id: uuid.UUID,
    task_type: str,
    prompt: str,
    max_tokens: int,
    temperature: float,
    conversation_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/text-generate",
        {
            "user_id": str(user_id),
            "conversation_id": str(conversation_id) if conversation_id else None,
            "task_type": task_type,
            "prompt": prompt,
            "max_tokens": max_tokens,
            "temperature": temperature,
        },
    )


async def write_candidate_memory_writeback_progress(
    *,
    user_id: uuid.UUID,
    message_id: uuid.UUID,
    step: str,
    status: str,
    detail: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-writeback-progress",
        {
            "user_id": str(user_id),
            "message_id": str(message_id),
            "step": step,
            "status": status,
            "detail": detail,
        },
    )


async def compress_candidate_memory_tables(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-writeback-compress",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
        },
    )


async def execute_candidate_memory_writeback(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    conversation_id: uuid.UUID,
    message_ids: list[uuid.UUID],
    user_profile_id: uuid.UUID | None = None,
    max_chunk_chars: int = 2000,
) -> dict[str, Any]:
    return await _post_candidate_write(
        "/_internal/candidate-write/memory-writeback-execute",
        {
            "user_id": str(user_id),
            "character_id": str(character_id),
            "conversation_id": str(conversation_id),
            "message_ids": [str(item) for item in message_ids],
            "user_profile_id": str(user_profile_id) if user_profile_id else None,
            "max_chunk_chars": max_chunk_chars,
        },
    )
