import json
import logging
import uuid

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sse_starlette import EventSourceResponse
from sqlalchemy import select, update, desc, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import ConversationStatus, MessageRole
from app.db import get_db
from app.deps import get_current_user
from app.models.ai_character import AICharacter
from app.models.conversation import Conversation, Message, MessageMedia
from app.models.media import MediaAsset, Sticker, StickerPack
from app.models.user import User
from app.models.user_profile import UserProfile
from app.schemas.conversation import (
    BatchDeleteFromHere,
    BatchDeleteResult,
    BranchSwitch,
    ConversationCreate,
    ConversationResponse,
    ConversationUpdate,
    MediaAttachment,
    MessageCreate,
    MessageEdit,
    MessagePage,
    MessageResponse,
)
from app.schemas.chat_message import (
    BranchHeadUpdate,
    MessageHistoryPage,
    MessagePartsPatch,
    MessageUpsert,
    RunCreate,
    StoredMessage,
)
from app.services.chat_message_repository import (
    ChatMessageConflictError,
    ChatMessageNotFoundError,
    ChatMessageRepository,
    ChatMessageValidationError,
)
from app.services.chat import deactivate_siblings, stream_chat_response
from app.services.memory import (
    cleanup_table_memory_by_message_ids,
    delete_vectors_by_message_ids,
)
from app.services.memory_health import mark_memory_health_stale
from app.services.message_branch import (
    effective_active_message_ids_query,
    effective_user_message_ids_query,
)
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    materialize_candidate_conversation_not_found_detail,
    materialize_candidate_message_not_found_detail,
    preflight_candidate_conversation_branch_switch,
    preflight_candidate_conversation_create,
    preflight_candidate_conversation_delete,
    preflight_candidate_conversation_message_batch_delete,
    preflight_candidate_conversation_message_delete,
    preflight_candidate_conversation_message_edit,
    preflight_candidate_conversation_message_regenerate,
    preflight_candidate_conversation_message_send,
    preflight_candidate_conversation_update,
    rust_candidate_write_enabled,
)
from app.shortcuts import get_or_404

router = APIRouter(prefix="/api/v1/conversations", tags=["conversations"])

logger = logging.getLogger(__name__)

STREAM_SEND_TIMEOUT_SECONDS = 240


# ---- helpers ----

def _raise_conversation_control_plane_error(err: CandidateWriteClientError) -> None:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    raise HTTPException(
        status_code=err.status_code or status.HTTP_502_BAD_GATEWAY,
        detail=detail or str(err),
    )


def _validate_conversation_http_error_detail(
    payload: dict[str, object],
    *,
    error_message: str,
) -> tuple[int, str]:
    status_code = payload.get("status_code")
    detail = payload.get("detail")
    if not isinstance(status_code, int) or not isinstance(detail, str):
        raise CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        )
    return status_code, detail


async def _materialize_conversation_not_found_detail() -> tuple[int, str]:
    payload = await materialize_candidate_conversation_not_found_detail()
    return _validate_conversation_http_error_detail(
        payload,
        error_message="Rust conversation not-found response validation failed",
    )


async def _get_owned_conversation_or_404(
    db: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Conversation:
    result = await db.execute(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        )
    )
    conversation = result.scalar_one_or_none()
    if conversation is not None:
        return conversation
    if rust_candidate_write_enabled():
        try:
            status_code, detail = await _materialize_conversation_not_found_detail()
        except CandidateWriteClientError as err:
            _raise_conversation_control_plane_error(err)
        raise HTTPException(status_code=status_code, detail=detail)
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Conversation not found",
    )


async def _materialize_message_not_found_detail() -> tuple[int, str]:
    payload = await materialize_candidate_message_not_found_detail()
    return _validate_conversation_http_error_detail(
        payload,
        error_message="Rust conversation message-not-found response validation failed",
    )


async def _get_user_message(
    db: AsyncSession, user_id: uuid.UUID, message_id: uuid.UUID
) -> Message:
    result = await db.execute(
        select(Message)
        .join(Conversation, Message.conversation_id == Conversation.id)
        .where(
            Message.id == message_id,
            Conversation.user_id == user_id,
            Message.is_deleted == False,  # noqa: E712
        )
    )
    msg = result.scalar_one_or_none()
    if not msg:
        if rust_candidate_write_enabled():
            try:
                status_code, detail = await _materialize_message_not_found_detail()
            except CandidateWriteClientError as err:
                _raise_conversation_control_plane_error(err)
            raise HTTPException(status_code=status_code, detail=detail)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")
    return msg


async def _validate_parent(
    db: AsyncSession, conversation_id: uuid.UUID, parent_id: uuid.UUID
) -> Message:
    result = await db.execute(
        select(Message).where(
            Message.id == parent_id,
            Message.conversation_id == conversation_id,
            Message.is_deleted == False,  # noqa: E712
        )
    )
    parent = result.scalar_one_or_none()
    if not parent:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="parent_id not found in this conversation")
    return parent


def _streaming_response(generator):
    return EventSourceResponse(
        generator,
        ping=15,
        headers={"X-Accel-Buffering": "no"},
        send_timeout=STREAM_SEND_TIMEOUT_SECONDS,
    )


async def _resolve_user_profile_for_conversation(
    db: AsyncSession,
    user: User,
    requested_profile_id: uuid.UUID | None,
) -> UserProfile:
    """Resolve a valid user-owned profile for conversation binding."""
    if requested_profile_id is not None:
        result = await db.execute(
            select(UserProfile).where(
                UserProfile.id == requested_profile_id,
                UserProfile.user_id == user.id,
            )
        )
        profile = result.scalar_one_or_none()
        if not profile:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid user_profile_id",
            )
        return profile

    default_result = await db.execute(
        select(UserProfile).where(
            UserProfile.user_id == user.id,
            UserProfile.is_default == True,  # noqa: E712
        )
    )
    profile = default_result.scalar_one_or_none()
    if profile:
        return profile

    first_result = await db.execute(
        select(UserProfile)
        .where(UserProfile.user_id == user.id)
        .order_by(UserProfile.created_at.asc())
        .limit(1)
    )
    profile = first_result.scalar_one_or_none()
    if profile:
        return profile

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="At least one user profile is required",
    )


async def _enrich_messages(db: AsyncSession, messages: list) -> list[MessageResponse]:
    """Convert Message ORM objects to MessageResponse with media attachments."""
    if not messages:
        return []
    msg_ids = [m.id for m in messages]
    result = await db.execute(
        select(MessageMedia, MediaAsset)
        .join(MediaAsset, MessageMedia.media_asset_id == MediaAsset.id)
        .where(MessageMedia.message_id.in_(msg_ids))
        .order_by(MessageMedia.display_order)
    )
    media_map: dict[uuid.UUID, list[MediaAttachment]] = {}
    for mm, asset in result.all():
        media_map.setdefault(mm.message_id, []).append(
            MediaAttachment(
                id=mm.id,
                media_asset_id=mm.media_asset_id,
                mime_type=asset.mime_type,
                filename=asset.filename,
                display_order=mm.display_order,
            )
        )
    active_ids: set[uuid.UUID] = set()
    for conversation_id in {message.conversation_id for message in messages}:
        active_messages = effective_active_message_ids_query(conversation_id)
        active_result = await db.execute(select(active_messages.c.id))
        active_ids.update(active_result.scalars().all())
    return [
        MessageResponse(
            id=m.id,
            conversation_id=m.conversation_id,
            parent_id=m.parent_id,
            regen_group_id=m.regen_group_id,
            role=m.role,
            content=m.content,
            is_active=m.id in active_ids,
            is_deleted=m.is_deleted,
            thinking=m.thinking,
            metadata=m.metadata_,
            media=media_map.get(m.id, []),
            created_at=m.created_at,
        )
        for m in messages
    ]


# ==== 7.1 Conversation CRUD ====

@router.post("", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
async def create_conversation(
    body: ConversationCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    request_payload = body.model_dump(exclude_unset=True)
    await get_or_404(
        db,
        AICharacter,
        id=body.character_id,
        user_id=user.id,
    )
    profile = await _resolve_user_profile_for_conversation(
        db, user, body.user_profile_id
    )
    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_conversation_create(
                user_id=user.id,
                create_fields=list(request_payload.keys()),
            )
        except CandidateWriteClientError as err:
            _raise_conversation_control_plane_error(err)
    conv = Conversation(
        user_id=user.id,
        character_id=body.character_id,
        title=body.title,
        user_profile_id=profile.id,
    )
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return ConversationResponse(
        id=conv.id,
        character_id=conv.character_id,
        title=conv.title,
        status=conv.status,
        user_profile_id=conv.user_profile_id,
        user_profile_name=profile.username,
        message_count=0,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


@router.get("", response_model=list[ConversationResponse])
async def list_conversations(
    status_filter: str = ConversationStatus.ACTIVE,
    character_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = (
        select(Conversation)
        .where(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc())
    )
    if character_id is not None:
        query = query.where(Conversation.character_id == character_id)
    if status_filter in (ConversationStatus.ACTIVE, ConversationStatus.ARCHIVED):
        query = query.where(Conversation.status == status_filter)
    result = await db.execute(query)
    convs = list(result.scalars().all())
    if not convs:
        return []

    # Batch load user_profile_name for all conversations
    if any(c.user_profile_id is None for c in convs):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Conversation profile binding is missing",
        )
    profile_ids = {c.user_profile_id for c in convs}

    profile_name_map: dict[uuid.UUID, str] = {}
    profile_result = await db.execute(
        select(UserProfile.id, UserProfile.username).where(
            UserProfile.id.in_(profile_ids),
            UserProfile.user_id == user.id,
        )
    )
    profile_name_map = {row[0]: row[1] for row in profile_result.all()}

    missing_profile_conv = next(
        (c for c in convs if c.user_profile_id not in profile_name_map),
        None,
    )
    if missing_profile_conv:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Conversation is bound to an invalid user profile",
        )

    # Enrich with last message preview (batch IN + map pattern)
    conv_ids = [c.id for c in convs]
    effective_messages = effective_user_message_ids_query(user.id, conv_ids)
    last_msg_subq = (
        select(
            Message.conversation_id,
            Message.parts,
        )
        .join(
            effective_messages,
            (Message.id == effective_messages.c.id)
            & (Message.conversation_id == effective_messages.c.conversation_id),
        )
        .where(Message.conversation_id.in_(conv_ids))
        .order_by(
            Message.conversation_id,
            desc(Message.created_at),
            desc(Message.id),
        )
        .distinct(Message.conversation_id)
    )
    msg_result = await db.execute(last_msg_subq)
    preview_map: dict[uuid.UUID, str] = {}
    for row in msg_result.all():
        content = "".join(
            str(part.get("text") or "")
            for part in (row.parts or [])
            if part.get("type") == "text"
        )
        if content:
            preview_map[row.conversation_id] = content[:100]

    # Batch count messages per conversation
    count_subq = (
        select(
            effective_messages.c.conversation_id,
            func.count(effective_messages.c.id).label("cnt"),
        )
        .where(effective_messages.c.conversation_id.in_(conv_ids))
        .group_by(effective_messages.c.conversation_id)
    )
    count_result = await db.execute(count_subq)
    count_map: dict[uuid.UUID, int] = {
        row.conversation_id: row.cnt for row in count_result.all()
    }

    return [
        ConversationResponse(
            id=c.id,
            character_id=c.character_id,
            title=c.title,
            status=c.status,
            user_profile_id=c.user_profile_id,
            user_profile_name=profile_name_map[c.user_profile_id],
            last_message_content=preview_map.get(c.id),
            message_count=count_map.get(c.id, 0),
            created_at=c.created_at,
            updated_at=c.updated_at,
        )
        for c in convs
    ]


@router.get("/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conv = await _get_owned_conversation_or_404(
        db,
        conversation_id=conversation_id,
        user_id=user.id,
    )
    count = await _get_message_count(db, conv.id)
    p_result = await db.execute(
        select(UserProfile.username).where(
            UserProfile.id == conv.user_profile_id,
            UserProfile.user_id == user.id,
        )
    )
    profile_name = p_result.scalar_one_or_none()
    if profile_name is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Conversation is bound to an invalid user profile",
        )
    return ConversationResponse(
        id=conv.id, character_id=conv.character_id,
        title=conv.title, status=conv.status,
        user_profile_id=conv.user_profile_id,
        user_profile_name=profile_name,
        message_count=count,
        created_at=conv.created_at, updated_at=conv.updated_at,
    )


@router.patch("/{conversation_id}", response_model=ConversationResponse)
async def update_conversation(
    conversation_id: uuid.UUID,
    body: ConversationUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conv = await _get_owned_conversation_or_404(
        db,
        conversation_id=conversation_id,
        user_id=user.id,
    )
    request_payload = body.model_dump(exclude_unset=True)
    update_data = body.model_dump(exclude_unset=True, exclude={"user_profile_id"})

    if "user_profile_id" in body.model_fields_set:
        if body.user_profile_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="user_profile_id cannot be null",
            )

    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_conversation_update(
                user_id=user.id,
                conversation_id=conversation_id,
                update_fields=list(request_payload.keys()),
            )
        except CandidateWriteClientError as err:
            _raise_conversation_control_plane_error(err)

    for key, value in update_data.items():
        setattr(conv, key, value)

    if "user_profile_id" in body.model_fields_set:
        profile = await _resolve_user_profile_for_conversation(
            db, user, body.user_profile_id
        )
        conv.user_profile_id = profile.id

    await db.commit()
    await db.refresh(conv)
    count = await _get_message_count(db, conv.id)
    p_result = await db.execute(
        select(UserProfile.username).where(
            UserProfile.id == conv.user_profile_id,
            UserProfile.user_id == user.id,
        )
    )
    profile_name = p_result.scalar_one_or_none()
    if profile_name is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Conversation is bound to an invalid user profile",
        )
    return ConversationResponse(
        id=conv.id, character_id=conv.character_id,
        title=conv.title, status=conv.status,
        user_profile_id=conv.user_profile_id,
        user_profile_name=profile_name,
        message_count=count,
        created_at=conv.created_at, updated_at=conv.updated_at,
    )


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conv = await _get_owned_conversation_or_404(
        db,
        conversation_id=conversation_id,
        user_id=user.id,
    )
    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_conversation_delete(
                user_id=user.id,
                conversation_id=conversation_id,
            )
        except CandidateWriteClientError as err:
            _raise_conversation_control_plane_error(err)
    # Collect non-deleted message IDs for memory cleanup before CASCADE
    msg_result = await db.execute(
        select(Message.id).where(
            Message.conversation_id == conv.id,
            Message.is_deleted == False,  # noqa: E712
        )
    )
    msg_ids = [row[0] for row in msg_result.all()]
    character_id = conv.character_id
    user_id = user.id
    # Delete conversation first (messages cascade via FK)
    await db.delete(conv)
    await db.commit()
    # Best-effort memory cleanup after successful deletion
    if msg_ids:
        try:
            await mark_memory_health_stale(db, user_id, character_id, msg_ids)
        except Exception:
            logger.exception(
                "Memory health stale marking failed for conversation %s",
                conversation_id,
            )
        try:
            await delete_vectors_by_message_ids(db, user_id, msg_ids)
            await cleanup_table_memory_by_message_ids(
                db, user_id, character_id, msg_ids,
            )
        except Exception:
            logger.exception("Memory cleanup failed for conversation %s", conversation_id)


async def _get_message_count(db: AsyncSession, conversation_id: uuid.UUID) -> int:
    """Return the effective active-branch message count for a conversation."""
    effective_messages = effective_active_message_ids_query(conversation_id)
    result = await db.execute(
        select(func.count(effective_messages.c.id))
    )
    return result.scalar() or 0


def _stored_message(message: Message) -> StoredMessage:
    created_at = message.created_at or datetime.now().astimezone()
    return StoredMessage(
        id=message.id,
        conversation_id=message.conversation_id,
        parent_id=message.parent_id,
        role=message.role,
        parts=message.parts,
        metadata=message.metadata_ or {},
        status=message.status or "complete",
        format_version=message.format_version or 1,
        created_at=created_at,
        updated_at=message.updated_at or created_at,
    )


def _repository_http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, ChatMessageNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, ChatMessageConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, ChatMessageValidationError):
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    raise exc


def _data_stream_frame(frame_type: str, value: object) -> bytes:
    return f"{frame_type}:{json.dumps(value, ensure_ascii=False, separators=(',', ':'))}\n".encode()


async def _assistant_data_stream(events):
    usage = {"inputTokens": 0, "outputTokens": 0}
    finished = False
    async for event in events:
        event_name = event.get("event")
        try:
            payload = json.loads(event.get("data") or "{}")
        except json.JSONDecodeError as exc:
            yield _data_stream_frame("3", f"Invalid server stream event: {exc}")
            yield _data_stream_frame(
                "d", {"finishReason": "error", "usage": usage}
            )
            return

        if event_name == "message_start":
            yield _data_stream_frame("f", {"messageId": payload["message_id"]})
        elif event_name == "thinking_chunk":
            yield _data_stream_frame("g", payload.get("content", ""))
        elif event_name == "content_chunk":
            yield _data_stream_frame("0", payload.get("content", ""))
        elif event_name == "token_usage":
            usage = {
                "inputTokens": int(payload.get("input_tokens") or 0),
                "outputTokens": int(payload.get("output_tokens") or 0),
            }
            yield _data_stream_frame(
                "aui-data", {"name": "token-usage", "data": payload}
            )
        elif event_name == "memory_recall_progress":
            yield _data_stream_frame(
                "aui-data", {"name": "memory-recall", "data": payload}
            )
        elif event_name in {"memory_trigger", "memory_update"}:
            yield _data_stream_frame(
                "aui-data", {"name": "memory-write", "data": payload}
            )
        elif event_name == "prompt_inspect":
            yield _data_stream_frame(
                "aui-data", {"name": "prompt-inspect", "data": payload}
            )
        elif event_name == "image_job":
            yield _data_stream_frame(
                "aui-data", {"name": "image-job", "data": payload}
            )
        elif event_name == "table_edit_suggestion":
            yield _data_stream_frame(
                "aui-data",
                {"name": "table-edit-suggestion", "data": payload},
            )
        elif event_name == "error":
            yield _data_stream_frame("3", payload.get("error", "Chat run failed"))
            yield _data_stream_frame(
                "d", {"finishReason": "error", "usage": usage}
            )
            finished = True
        elif event_name == "done" and not finished:
            yield _data_stream_frame(
                "d", {"finishReason": "stop", "usage": usage}
            )
            finished = True


# ==== Structured assistant-ui message protocol ====

@router.get("/{conversation_id}/messages", response_model=MessageHistoryPage)
async def get_message_history(
    conversation_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repository = ChatMessageRepository(db)
    try:
        conversation = await repository.get_owned_conversation(
            conversation_id=conversation_id,
            user_id=user.id,
        )
    except Exception as exc:
        raise _repository_http_error(exc) from exc

    result = await db.execute(
        select(Message)
        .where(
            Message.conversation_id == conversation_id,
            Message.deleted_at.is_(None),
        )
        .order_by(Message.created_at.asc(), Message.id.asc())
    )
    messages = list(result.scalars().all())
    return MessageHistoryPage(
        head_id=conversation.active_message_id,
        messages=[_stored_message(message) for message in messages],
    )


@router.put(
    "/{conversation_id}/messages/{message_id}",
    response_model=StoredMessage,
)
async def upsert_message(
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
    body: MessageUpsert,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repository = ChatMessageRepository(db)
    try:
        conversation = await repository.get_owned_conversation(
            conversation_id=conversation_id,
            user_id=user.id,
            for_update=True,
        )
        message = await repository.upsert(
            conversation=conversation,
            user_id=user.id,
            message_id=message_id,
            payload=body,
        )
        await db.commit()
        await db.refresh(message)
        return _stored_message(message)
    except Exception as exc:
        await db.rollback()
        raise _repository_http_error(exc) from exc


@router.post("/{conversation_id}/runs")
async def create_run(
    conversation_id: uuid.UUID,
    body: RunCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repository = ChatMessageRepository(db)
    try:
        conversation = await repository.get_owned_conversation(
            conversation_id=conversation_id,
            user_id=user.id,
            for_update=True,
        )
        if conversation.active_message_id != body.parent_id:
            raise ChatMessageConflictError(
                "Run parent_id is no longer the active conversation head"
            )
        user_message = await repository.upsert(
            conversation=conversation,
            user_id=user.id,
            message_id=body.user_message_id,
            payload=MessageUpsert(
                parent_id=body.parent_id,
                role="user",
                parts=body.parts,
                metadata={},
                status="complete",
            ),
        )
        await repository.set_active_head(
            conversation=conversation,
            message_id=user_message.id,
        )
        await db.commit()
    except Exception as exc:
        await db.rollback()
        raise _repository_http_error(exc) from exc

    stream = stream_chat_response(
        db,
        user.id,
        conversation,
        user_message,
        user_timezone=user.timezone,
        assistant_message_id=body.assistant_message_id,
    )
    return StreamingResponse(
        _assistant_data_stream(stream),
        media_type="text/plain; charset=utf-8",
        headers={
            "x-vercel-ai-data-stream": "v1",
            "X-Accel-Buffering": "no",
            "Cache-Control": "no-cache, no-transform",
        },
    )


@router.post("/{conversation_id}/branches/head", status_code=status.HTTP_204_NO_CONTENT)
async def update_branch_head(
    conversation_id: uuid.UUID,
    body: BranchHeadUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repository = ChatMessageRepository(db)
    try:
        conversation = await repository.get_owned_conversation(
            conversation_id=conversation_id,
            user_id=user.id,
            for_update=True,
        )
        await repository.set_active_head(
            conversation=conversation,
            message_id=body.message_id,
        )
        await db.commit()
    except Exception as exc:
        await db.rollback()
        raise _repository_http_error(exc) from exc


@router.patch(
    "/{conversation_id}/messages/{message_id}",
    response_model=StoredMessage,
)
async def patch_structured_message(
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
    body: MessagePartsPatch,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repository = ChatMessageRepository(db)
    try:
        conversation = await repository.get_owned_conversation(
            conversation_id=conversation_id,
            user_id=user.id,
            for_update=True,
        )
        original = await repository.get_message(
            conversation_id=conversation_id,
            message_id=message_id,
        )
        message = await repository.upsert(
            conversation=conversation,
            user_id=user.id,
            message_id=message_id,
            payload=MessageUpsert(
                parent_id=original.parent_id,
                role=original.role,
                parts=body.parts,
                metadata=body.metadata if body.metadata is not None else original.metadata_,
                status=original.status,
            ),
        )
        await db.commit()
        await db.refresh(message)
        return _stored_message(message)
    except Exception as exc:
        await db.rollback()
        raise _repository_http_error(exc) from exc


@router.delete(
    "/{conversation_id}/messages/{message_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_structured_message(
    conversation_id: uuid.UUID,
    message_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    repository = ChatMessageRepository(db)
    try:
        conversation = await repository.get_owned_conversation(
            conversation_id=conversation_id,
            user_id=user.id,
            for_update=True,
        )
        message = await repository.get_message(
            conversation_id=conversation_id,
            message_id=message_id,
        )
        message.is_deleted = True
        if conversation.active_message_id == message.id:
            conversation.active_message_id = message.parent_id
        await db.commit()
    except Exception as exc:
        await db.rollback()
        raise _repository_http_error(exc) from exc

    try:
        await mark_memory_health_stale(db, user.id, conversation.character_id, [message_id])
        await delete_vectors_by_message_ids(db, user.id, [message_id])
        await cleanup_table_memory_by_message_ids(
            db, user.id, conversation.character_id, [message_id]
        )
    except Exception:
        logger.exception("Memory cleanup failed for deleted message %s", message_id)


# ==== 7.1 List messages ====

async def list_messages(
    conversation_id: uuid.UUID,
    before: str | None = Query(None, description="Cursor: created_at ISO timestamp, fetch messages before this time"),
    limit: int = Query(50, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_owned_conversation_or_404(
        db,
        conversation_id=conversation_id,
        user_id=user.id,
    )

    effective_active_message_ids = effective_active_message_ids_query(conversation_id)
    query = select(Message).join(
        effective_active_message_ids,
        Message.id == effective_active_message_ids.c.id,
    )

    if before:
        try:
            cursor_dt = datetime.fromisoformat(before)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid cursor format",
            )
        query = query.where(Message.created_at < cursor_dt)

    query = query.order_by(Message.created_at.desc()).limit(limit + 1)

    result = await db.execute(query)
    messages = list(result.scalars().all())

    has_more = len(messages) > limit
    if has_more:
        messages = messages[:limit]

    messages.reverse()

    enriched = await _enrich_messages(db, messages)
    next_cursor = messages[0].created_at.isoformat() if has_more and messages else None

    return MessagePage(messages=enriched, next_cursor=next_cursor, has_more=has_more)


# ==== 7.2 + 7.3 Send message + SSE streaming ====

async def send_message(
    conversation_id: uuid.UUID,
    body: MessageCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conv = await _get_owned_conversation_or_404(
        db,
        conversation_id=conversation_id,
        user_id=user.id,
    )

    if not body.content and not body.sticker_id and not body.media_asset_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Either content, sticker_id, or media_asset_ids is required")

    # Validate parent_id if provided
    if body.parent_id is not None:
        await _validate_parent(db, conv.id, body.parent_id)

    # Validate media_asset_ids belong to the user
    if body.media_asset_ids:
        result = await db.execute(
            select(MediaAsset).where(
                MediaAsset.id.in_(body.media_asset_ids),
                MediaAsset.user_id == user.id,
            )
        )
        found = {a.id for a in result.scalars().all()}
        missing = set(body.media_asset_ids) - found
        if missing:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Media assets not found: {[str(m) for m in missing]}")

    # Resolve sticker metadata if sending a sticker
    sticker_meta: dict | None = None
    sticker_media_asset_id: uuid.UUID | None = None
    if body.sticker_id:
        sticker_result = await db.execute(
            select(Sticker)
            .join(StickerPack, Sticker.pack_id == StickerPack.id)
            .where(Sticker.id == body.sticker_id, StickerPack.user_id == user.id)
        )
        sticker = sticker_result.scalar_one_or_none()
        if not sticker:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sticker not found")
        sticker_meta = {
            "sticker_id": str(sticker.id),
            "sticker_tags": sticker.tags,
        }
        sticker_media_asset_id = sticker.media_asset_id

    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_conversation_message_send(
                user_id=user.id,
                conversation_id=conversation_id,
                parent_id=body.parent_id,
                has_content=body.content is not None,
                sticker_id=body.sticker_id,
                media_asset_ids=body.media_asset_ids or [],
            )
        except CandidateWriteClientError as err:
            _raise_conversation_control_plane_error(err)

    # Persist user message
    user_msg = Message(
        conversation_id=conv.id,
        parent_id=body.parent_id,
        role=MessageRole.USER,
        content=body.content,
        metadata_=sticker_meta or {},
        status="complete",
    )
    db.add(user_msg)
    await db.flush()
    conv.active_message_id = user_msg.id
    await db.commit()
    await db.refresh(user_msg)

    # Attach sticker as message media
    media_order = 0
    if sticker_media_asset_id:
        db.add(MessageMedia(
            message_id=user_msg.id,
            media_asset_id=sticker_media_asset_id,
            part_index=len(user_msg.parts),
            display_order=media_order,
        ))
        media_order += 1

    # Attach user-uploaded media assets
    if body.media_asset_ids:
        for asset_id in body.media_asset_ids:
            db.add(MessageMedia(
                message_id=user_msg.id,
                media_asset_id=asset_id,
                part_index=len(user_msg.parts) + media_order,
                display_order=media_order,
            ))
            media_order += 1

    if media_order > 0:
        await db.commit()

    # Deactivate sibling user messages at the same branch point
    if body.parent_id is not None:
        await deactivate_siblings(db, body.parent_id, conv.id, user_msg.id)
        await db.commit()

    return _streaming_response(
        stream_chat_response(db, user.id, conv, user_msg, user_timezone=user.timezone)
    )


# ==== 7.4 Branch switching ====

async def switch_branch(
    conversation_id: uuid.UUID,
    body: BranchSwitch,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_owned_conversation_or_404(
        db,
        conversation_id=conversation_id,
        user_id=user.id,
    )
    msg = await _get_user_message(db, user.id, body.message_id)

    if msg.conversation_id != conversation_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Message does not belong to this conversation")

    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_conversation_branch_switch(
                user_id=user.id,
                conversation_id=conversation_id,
                message_id=body.message_id,
            )
        except CandidateWriteClientError as err:
            _raise_conversation_control_plane_error(err)

    await deactivate_siblings(db, msg.parent_id, conversation_id, msg.id)
    await db.commit()
    await db.refresh(msg)
    enriched = await _enrich_messages(db, [msg])
    return enriched[0]


# ==== 7.4 List branches at a branch point ====

async def list_branches(
    conversation_id: uuid.UUID,
    parent_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_owned_conversation_or_404(
        db,
        conversation_id=conversation_id,
        user_id=user.id,
    )
    query = select(Message).where(
        Message.conversation_id == conversation_id,
        Message.is_deleted == False,  # noqa: E712
    )
    if parent_id:
        query = query.where(Message.parent_id == parent_id)
    else:
        query = query.where(Message.parent_id.is_(None))
    query = query.order_by(Message.created_at)
    result = await db.execute(query)
    messages = list(result.scalars().all())
    return await _enrich_messages(db, messages)


# ==== 7.5 Regenerate ====

async def regenerate_message(
    message_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    original = await _get_user_message(db, user.id, message_id)
    if original.role != MessageRole.ASSISTANT:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Can only regenerate assistant messages")

    conv = await _get_owned_conversation_or_404(
        db,
        conversation_id=original.conversation_id,
        user_id=user.id,
    )

    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_conversation_message_regenerate(
                user_id=user.id,
                message_id=message_id,
            )
        except CandidateWriteClientError as err:
            _raise_conversation_control_plane_error(err)

    # Assign regen group
    regen_group = original.regen_group_id or uuid.uuid4()
    if not original.regen_group_id:
        original.regen_group_id = regen_group

    await db.commit()

    # Find the parent (user) message
    if not original.parent_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot regenerate: no parent message found")

    result = await db.execute(
        select(Message).where(Message.id == original.parent_id)
    )
    parent_msg = result.scalar_one_or_none()
    if not parent_msg:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot regenerate: parent message not found")

    return _streaming_response(
        stream_chat_response(
            db,
            user.id,
            conv,
            parent_msg,
            regen_group_id=regen_group,
            cancel_restore_message_id=original.id,
            user_timezone=user.timezone,
        )
    )


# ==== 7.6 Edit message ====

async def edit_message(
    message_id: uuid.UUID,
    body: MessageEdit,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    original = await _get_user_message(db, user.id, message_id)

    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_conversation_message_edit(
                user_id=user.id,
                message_id=message_id,
                update_fields=["content"],
            )
        except CandidateWriteClientError as err:
            _raise_conversation_control_plane_error(err)

    # Update content in-place (no branching, no AI re-generation)
    original.content = body.content
    await db.commit()
    await db.refresh(original)

    enriched = await _enrich_messages(db, [original])
    return enriched[0]


# ==== 7.6 Delete message (soft) ====

async def delete_message(
    message_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    msg = await _get_user_message(db, user.id, message_id)
    # Get character_id for memory cleanup
    conv = await _get_owned_conversation_or_404(
        db,
        conversation_id=msg.conversation_id,
        user_id=user.id,
    )
    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_conversation_message_delete(
                user_id=user.id,
                conversation_id=msg.conversation_id,
                message_id=message_id,
            )
        except CandidateWriteClientError as err:
            _raise_conversation_control_plane_error(err)

    msg.is_deleted = True
    if conv.active_message_id == msg.id:
        conv.active_message_id = msg.parent_id
    await db.commit()
    # Cleanup associated memory data (best-effort; deletion already committed)
    try:
        await mark_memory_health_stale(db, user.id, conv.character_id, [message_id])
    except Exception:
        logger.exception(
            "Memory health stale marking failed for deleted message %s",
            message_id,
        )
    try:
        await delete_vectors_by_message_ids(db, user.id, [message_id])
        await cleanup_table_memory_by_message_ids(
            db, user.id, conv.character_id, [message_id],
        )
    except Exception:
        logger.exception("Memory cleanup failed for deleted message %s", message_id)


@router.post(
    "/{conversation_id}/messages/delete-from",
    response_model=BatchDeleteResult,
)
async def delete_messages_from(
    conversation_id: uuid.UUID,
    body: BatchDeleteFromHere,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conv = await _get_owned_conversation_or_404(
        db,
        conversation_id=conversation_id,
        user_id=user.id,
    )
    anchor = await _get_user_message(db, user.id, body.message_id)
    if anchor.conversation_id != conversation_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message does not belong to this conversation",
        )
    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_conversation_message_batch_delete(
                user_id=user.id,
                conversation_id=conversation_id,
                anchor_message_id=body.message_id,
            )
        except CandidateWriteClientError as err:
            _raise_conversation_control_plane_error(err)

    conversation_lock = await db.execute(
        select(Conversation.id)
        .where(
            Conversation.id == conversation_id,
            Conversation.user_id == user.id,
        )
        .with_for_update()
    )
    if conversation_lock.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    # Stable row locking keeps batch deletion in the shared branch mutation order.
    id_result = await db.execute(
        select(Message.id)
        .where(
            Message.conversation_id == conversation_id,
            Message.is_deleted == False,  # noqa: E712
            Message.created_at >= anchor.created_at,
        )
        .order_by(Message.id)
        .with_for_update()
    )
    deleted_msg_ids = list(id_result.scalars().all())

    deleted_count = 0
    if deleted_msg_ids:
        result = await db.execute(
            update(Message)
            .where(
                Message.id.in_(deleted_msg_ids),
                Message.conversation_id == conversation_id,
                Message.is_deleted == False,  # noqa: E712
            )
            .values(deleted_at=func.now())
        )
        deleted_count = result.rowcount
        conv.active_message_id = anchor.parent_id
    await db.commit()
    # Cleanup associated memory data (best-effort; deletion already committed)
    if deleted_msg_ids:
        try:
            await mark_memory_health_stale(
                db, user.id, conv.character_id, deleted_msg_ids,
            )
        except Exception:
            logger.exception(
                "Memory health stale marking failed for batch-deleted messages in conversation %s",
                conversation_id,
            )
        try:
            await delete_vectors_by_message_ids(db, user.id, deleted_msg_ids)
            await cleanup_table_memory_by_message_ids(
                db, user.id, conv.character_id, deleted_msg_ids,
            )
        except Exception:
            logger.exception("Memory cleanup failed for batch-deleted messages in conversation %s", conversation_id)
    return BatchDeleteResult(deleted_count=deleted_count)
