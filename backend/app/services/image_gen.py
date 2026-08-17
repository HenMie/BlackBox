"""Image generation service — tag parsing, job management, and async execution.

Handles:
- 13.1 TagParser: detect image###(...)### tags
- 13.2 Tag-mode pipeline: parse -> replace with placeholder -> create async_job
- 13.3/13.4 Image generation via NovelAI / Gemini adapters
- 13.5 Detached mode: LLM generates prompt -> async image gen -> independent return
- 13.6 Job state machine: pending -> running -> completed|failed, max 3 retries
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from dataclasses import dataclass
from typing import Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import ChatMessageAsset
from app.models.media import MediaAsset
from app.models.token_usage import AsyncJob
from app.services.llm.gateway import ModelPolicy
from app.services.media import (
    _is_non_nil_uuid,
    build_storage_path_for_runtime,
    compute_checksum,
    create_media_upload_for_candidate_runtime,
    delete_media_upload_for_candidate_runtime,
    get_image_dimensions,
    link_message_media_for_candidate_runtime,
    save_file,
)
from app.services.rust_candidate_write import rust_candidate_write_enabled

logger = logging.getLogger(__name__)

_GENERATED_IMAGE_CANDIDATE_UPLOAD_MARKER = "_rust_candidate_generated_image_upload"


def _mark_generated_image_candidate_upload(asset: MediaAsset) -> None:
    setattr(asset, _GENERATED_IMAGE_CANDIDATE_UPLOAD_MARKER, True)


def _generated_image_candidate_upload_marked(asset: MediaAsset) -> bool:
    return getattr(asset, _GENERATED_IMAGE_CANDIDATE_UPLOAD_MARKER, False) is True


def _validate_generated_image_candidate_upload_rollback_target(
    user_id: uuid.UUID,
    asset: MediaAsset,
) -> None:
    if not _generated_image_candidate_upload_marked(asset):
        raise RuntimeError(
            "Rust generated image upload rollback refused to delete "
            "unmarked generated-image upload"
        )
    if asset.user_id != user_id:
        raise RuntimeError("Rust generated image upload rollback refused owner mismatch")
    if not _is_non_nil_uuid(asset.id):
        raise RuntimeError("Rust generated image upload rollback refused nil asset id")
    if not isinstance(asset.filename, str) or not re.fullmatch(
        r"generated_[0-9a-f]{8}\.(png|jpg)",
        asset.filename,
    ):
        raise RuntimeError("Rust generated image upload rollback refused non-generated filename")
    if not isinstance(asset.storage_path, str):
        raise RuntimeError("Rust generated image upload rollback refused invalid storage path")

    parts = asset.storage_path.split("/")
    if (
        len(parts) != 5
        or parts[0] != "uploads"
        or parts[1] != str(user_id)
        or re.fullmatch(r"\d{4}", parts[2]) is None
        or re.fullmatch(r"\d{2}", parts[3]) is None
        or not 1 <= int(parts[3]) <= 12
        or re.fullmatch(rf"[0-9a-f]{{8}}_{re.escape(asset.filename)}", parts[4]) is None
    ):
        raise RuntimeError("Rust generated image upload rollback refused invalid storage path")


# ---- 13.1 TagParser ----

# Pattern: image###( ... )### — content between parens is the payload
_IMAGE_TAG_RE = re.compile(r"image###\(([\s\S]*?)\)###")


@dataclass
class ImageTag:
    """Parsed image generation tag from AI output."""

    raw: str  # full match including image###(...)###
    payload: str  # content inside parens
    provider_hint: Literal["novelai", "gemini", "auto"]
    # NovelAI structured fields (populated when provider_hint == "novelai")
    prompt: str = ""
    negative_prompt: str = ""
    character_prompts: list[dict] | None = None
    width: int = 832
    height: int = 1216
    steps: int = 28
    cfg_scale: float = 5.0
    seed: int | None = None


def parse_image_tags(text: str) -> list[ImageTag]:
    """Detect all image###(...)### tags in text and parse their payloads.

    Distinguishes between:
    - NovelAI structured format: JSON-like with prompt/negative_prompt/characterPrompts keys
    - Gemini (Nano Banana) natural language: plain text description
    """
    tags: list[ImageTag] = []
    for match in _IMAGE_TAG_RE.finditer(text):
        raw = match.group(0)
        payload = match.group(1).strip()
        tag = _parse_single_tag(raw, payload)
        tags.append(tag)
    return tags


def _parse_single_tag(raw: str, payload: str) -> ImageTag:
    """Parse a single tag payload, detecting whether it's structured (NovelAI) or natural language."""
    # Try JSON parse first (NovelAI structured format)
    try:
        data = json.loads(payload)
        if isinstance(data, dict) and ("prompt" in data or "v4_prompt" in data):
            return _parse_novelai_tag(raw, payload, data)
    except (json.JSONDecodeError, TypeError):
        pass

    # Check for key=value style (simplified structured format)
    if re.search(r"(?:prompt|negative_prompt|width|height)\s*[:=]", payload):
        return _parse_kv_tag(raw, payload)

    # Default: natural language -> Gemini (Nano Banana)
    return ImageTag(
        raw=raw,
        payload=payload,
        provider_hint="gemini",
        prompt=payload,
    )


def _parse_novelai_tag(raw: str, payload: str, data: dict) -> ImageTag:
    """Parse NovelAI structured JSON tag."""
    char_prompts = None
    raw_chars = data.get("characterPrompts") or data.get("character_prompts")
    if raw_chars and isinstance(raw_chars, list):
        char_prompts = [
            {
                "prompt": cp.get("prompt", ""),
                "negative_prompt": cp.get("negative_prompt", ""),
                "center": cp.get("center", {"x": 0.5, "y": 0.5}),
            }
            for cp in raw_chars
        ]

    return ImageTag(
        raw=raw,
        payload=payload,
        provider_hint="novelai",
        prompt=data.get("prompt", ""),
        negative_prompt=data.get("negative_prompt", ""),
        character_prompts=char_prompts,
        width=data.get("width", 832),
        height=data.get("height", 1216),
        steps=data.get("steps", 28),
        cfg_scale=data.get("cfg_scale", data.get("cfgScale", 5.0)),
        seed=data.get("seed"),
    )


def _parse_kv_tag(raw: str, payload: str) -> ImageTag:
    """Parse key=value style tag (simplified NovelAI format)."""
    fields: dict[str, str] = {}
    for m in re.finditer(r"(\w+)\s*[:=]\s*(.+?)(?=\s+\w+\s*[:=]|$)", payload, re.DOTALL):
        fields[m.group(1).strip().lower()] = m.group(2).strip()

    def _int(key: str, default: int) -> int:
        try:
            return int(fields[key])
        except (KeyError, ValueError):
            return default

    def _float(key: str, default: float) -> float:
        try:
            return float(fields[key])
        except (KeyError, ValueError):
            return default

    seed = None
    if "seed" in fields:
        try:
            seed = int(fields["seed"])
        except ValueError:
            pass

    return ImageTag(
        raw=raw,
        payload=payload,
        provider_hint="novelai" if "negative_prompt" in fields else "auto",
        prompt=fields.get("prompt", payload),
        negative_prompt=fields.get("negative_prompt", ""),
        width=_int("width", 832),
        height=_int("height", 1216),
        steps=_int("steps", 28),
        cfg_scale=_float("cfg_scale", _float("cfgscale", 5.0)),
        seed=seed,
    )


# ---- 13.2 Tag-mode pipeline ----


async def process_image_tags(
    db: AsyncSession,
    user_id: uuid.UUID,
    message_id: uuid.UUID,
    conversation_id: uuid.UUID,
    text: str,
) -> tuple[str, list[AsyncJob]]:
    """Scan text for image tags, replace with placeholders, and create AsyncJob records.

    Returns (modified_text, list_of_created_jobs).
    """
    tags = parse_image_tags(text)
    if not tags:
        return text, []

    jobs: list[AsyncJob] = []
    modified = text

    for tag in tags:
        job = AsyncJob(
            user_id=user_id,
            job_type="image_generation",
            status="pending",
            payload={
                "provider_hint": tag.provider_hint,
                "prompt": tag.prompt,
                "negative_prompt": tag.negative_prompt,
                "character_prompts": tag.character_prompts,
                "width": tag.width,
                "height": tag.height,
                "steps": tag.steps,
                "cfg_scale": tag.cfg_scale,
                "seed": tag.seed,
                "message_id": str(message_id),
                "conversation_id": str(conversation_id),
            },
        )
        db.add(job)
        await db.flush()  # get job.id

        placeholder = f"[generating_image:{job.id}]"
        modified = modified.replace(tag.raw, placeholder, 1)
        jobs.append(job)

    await db.commit()
    return modified, jobs


# ---- 13.5 Detached mode ----


async def create_detached_image_job(
    db: AsyncSession,
    user_id: uuid.UUID,
    message_id: uuid.UUID,
    conversation_id: uuid.UUID,
    prompt: str,
    *,
    provider_hint: str = "auto",
    negative_prompt: str = "",
    width: int = 832,
    height: int = 1216,
) -> AsyncJob:
    """Create an image generation job in detached mode.

    Used when the LLM generates a prompt separately and image gen runs independently.
    """
    job = AsyncJob(
        user_id=user_id,
        job_type="image_generation",
        status="pending",
        payload={
            "provider_hint": provider_hint,
            "prompt": prompt,
            "negative_prompt": negative_prompt,
            "width": width,
            "height": height,
            "steps": 28,
            "cfg_scale": 5.0,
            "seed": None,
            "message_id": str(message_id),
            "conversation_id": str(conversation_id),
            "mode": "detached",
        },
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    return job


# ---- 13.6 Job state machine + execution ----


async def execute_image_job(
    db: AsyncSession,
    job: AsyncJob,
) -> AsyncJob:
    """Execute a single image generation job with inline retry loop.

    State machine: pending -> running -> completed|failed (max 3 retries).
    """
    while job.status in ("pending", "failed") and job.attempts < job.max_attempts:
        job.status = "running"
        job.attempts += 1
        await db.commit()

        payload = job.payload or {}
        try:
            adapter = await _resolve_image_adapter(db, job.user_id, payload)
            image_resp = await adapter.generate_image(
                payload.get("prompt", ""),
                negative_prompt=payload.get("negative_prompt", ""),
                character_prompts=payload.get("character_prompts"),
                width=payload.get("width", 832),
                height=payload.get("height", 1216),
                steps=payload.get("steps", 28),
                cfg_scale=payload.get("cfg_scale", 5.0),
                seed=payload.get("seed"),
            )

            # Store the generated image as a MediaAsset
            asset = await _store_generated_image(
                db, job.user_id, image_resp.image_data, image_resp.content_type,
            )

            # Link to message via ChatMessageAsset
            message_id = payload.get("message_id")
            if message_id:
                message_uuid = uuid.UUID(message_id)
                if rust_candidate_write_enabled():
                    try:
                        await link_message_media_for_candidate_runtime(
                            user_id=job.user_id,
                            message_id=message_uuid,
                            media_asset_id=asset.id,
                            display_order=0,
                        )
                    except Exception as link_error:
                        try:
                            await _rollback_generated_image_candidate_upload(job.user_id, asset)
                        except Exception as rollback_error:
                            raise RuntimeError(
                                "Rust generated image ChatMessageAsset link failed "
                                "and upload rollback failed: "
                                f"{link_error}; rollback: {rollback_error}"
                            ) from link_error
                        raise
                else:
                    db.add(ChatMessageAsset(
                        message_id=message_uuid,
                        media_asset_id=asset.id,
                        part_index=0,
                        display_order=0,
                    ))

            job.status = "completed"
            job.result = {
                "media_asset_id": str(asset.id),
                "url": f"/v1/media/{asset.id}",
                "width": asset.width,
                "height": asset.height,
            }
            job.error_message = None
            await db.commit()
            return job

        except Exception as e:
            logger.error("Image generation job %s failed (attempt %d): %s", job.id, job.attempts, e)
            job.error_message = str(e)[:500]
            if job.attempts >= job.max_attempts:
                job.status = "failed"
            else:
                job.status = "failed"  # mark failed, loop will retry
            await db.commit()

    # Exhausted retries or already in terminal state
    if job.status != "completed":
        job.status = "failed"
        if not job.error_message:
            job.error_message = "Max retry attempts reached"
        await db.commit()

    return job


async def retry_failed_jobs(db: AsyncSession, user_id: uuid.UUID) -> list[AsyncJob]:
    """Find and retry eligible failed/pending image generation jobs."""
    result = await db.execute(
        select(AsyncJob).where(
            AsyncJob.user_id == user_id,
            AsyncJob.job_type == "image_generation",
            AsyncJob.status.in_(["pending", "failed"]),
        )
    )
    jobs = list(result.scalars().all())
    retried = []
    for job in jobs:
        if job.attempts < job.max_attempts:
            updated = await execute_image_job(db, job)
            retried.append(updated)
    return retried


# ---- Internal helpers ----


async def _resolve_image_adapter(db: AsyncSession, user_id: uuid.UUID, payload: dict):
    """Resolve the image generation adapter based on provider_hint or user config."""
    hint = payload.get("provider_hint", "auto")

    try:
        adapter = await ModelPolicy.resolve(db, user_id, "image_generation")
    except ValueError:
        raise ValueError("No image generation provider configured")

    # Validate that resolved provider matches the hint (unless auto)
    if hint not in ("auto", adapter.provider):
        raise ValueError(
            f"Provider hint '{hint}' does not match configured provider '{adapter.provider}'"
        )

    return adapter


async def _store_generated_image(
    db: AsyncSession,
    user_id: uuid.UUID,
    image_data: bytes,
    content_type: str,
) -> MediaAsset:
    """Store generated image bytes as a MediaAsset."""
    ext = "png" if "png" in content_type else "jpg"
    filename = f"generated_{uuid.uuid4().hex[:8]}.{ext}"

    storage_path = await build_storage_path_for_runtime(user_id, filename, content_type)
    checksum = compute_checksum(image_data)
    width, height = get_image_dimensions(image_data, content_type)

    if rust_candidate_write_enabled():
        asset = await create_media_upload_for_candidate_runtime(
            user_id=user_id,
            filename=filename,
            storage_path=storage_path,
            mime_type=content_type,
            file_size=len(image_data),
            checksum=checksum,
            width=width,
            height=height,
            data=image_data,
        )
        if asset.user_id != user_id:
            raise RuntimeError("Rust generated image upload created asset owner mismatch")
        if not _is_non_nil_uuid(asset.id):
            raise RuntimeError("Rust generated image upload created nil asset id")
        if (
            asset.filename != filename
            or asset.storage_path != storage_path
            or asset.mime_type != content_type
            or asset.file_size != len(image_data)
            or asset.checksum != checksum
            or asset.width != width
            or asset.height != height
        ):
            raise RuntimeError("Rust generated image upload created asset metadata mismatch")
        _mark_generated_image_candidate_upload(asset)
        _validate_generated_image_candidate_upload_rollback_target(user_id, asset)
        return asset

    await save_file(storage_path, image_data)

    asset = MediaAsset(
        user_id=user_id,
        filename=filename,
        storage_path=storage_path,
        mime_type=content_type,
        file_size=len(image_data),
        checksum=checksum,
        width=width,
        height=height,
    )
    db.add(asset)
    await db.flush()
    return asset


async def _rollback_generated_image_candidate_upload(
    user_id: uuid.UUID,
    asset: MediaAsset,
) -> None:
    """Undo a Rust candidate-write generated image upload after link failure."""
    _validate_generated_image_candidate_upload_rollback_target(user_id, asset)
    deleted = await delete_media_upload_for_candidate_runtime(
        user_id=user_id,
        asset_id=asset.id,
        storage_path=asset.storage_path,
    )
    if not deleted:
        raise RuntimeError("Rust generated image upload rollback did not delete visible asset")
