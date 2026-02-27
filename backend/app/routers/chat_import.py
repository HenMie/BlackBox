"""Chat history import — SillyTavern JSONL & LobeHub v2.0 JSON."""

import uuid

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import ImportFormat
from app.db import get_db
from app.deps import get_current_user
from app.exceptions import ValidationError
from app.models.conversation import Conversation
from app.models.user import User
from app.schemas.chat_import import ChatImportResponse
from app.services.chat_import import (
    merge_into_conversation,
    parse_lobehub,
    parse_sillytavern,
)
from app.shortcuts import get_or_404

router = APIRouter(prefix="/api/v1/conversations", tags=["chat-import"])

MAX_IMPORT_SIZE = 50 * 1024 * 1024  # 50 MB


@router.post("/{conversation_id}/import", response_model=ChatImportResponse)
async def import_chat_history(
    conversation_id: uuid.UUID,
    format: ImportFormat = Query(..., description="Source format: sillytavern or lobehub"),
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Verify conversation ownership
    await get_or_404(db, Conversation, id=conversation_id, user_id=user.id)

    # Validate file extension
    filename = (file.filename or "").lower()
    if format == ImportFormat.SILLYTAVERN and not filename.endswith(".jsonl"):
        raise ValidationError("SillyTavern import requires a .jsonl file")
    if format == ImportFormat.LOBEHUB and not filename.endswith(".json"):
        raise ValidationError("LobeHub import requires a .json file")

    # Read file content with streaming size enforcement
    chunks: list[bytes] = []
    total_size = 0
    while chunk := await file.read(1024 * 1024):  # 1 MB chunks
        total_size += len(chunk)
        if total_size > MAX_IMPORT_SIZE:
            raise ValidationError(f"File too large. Maximum size is {MAX_IMPORT_SIZE // (1024 * 1024)} MB")
        chunks.append(chunk)
    raw = b"".join(chunks)

    # Parse
    if format == ImportFormat.SILLYTAVERN:
        imported, parse_skipped = parse_sillytavern(raw)
    else:
        imported, parse_skipped = parse_lobehub(raw)

    # Merge into conversation
    stats = await merge_into_conversation(db, conversation_id, user.id, imported)

    total_skipped = parse_skipped + stats["skipped_count"]

    return ChatImportResponse(
        imported_count=stats["imported_count"],
        skipped_count=total_skipped,
        source_format=format.value,
        message=f"Successfully imported {stats['imported_count']} messages from {format.value}",
    )
