import logging
import uuid

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sse_starlette import EventSourceResponse
from sqlalchemy import select, update, desc, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased
from sqlalchemy.sql.selectable import CTE

from app.constants import ConversationStatus, MessageRole
from app.db import get_db
from app.deps import get_current_user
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
from app.services.chat import deactivate_siblings, stream_chat_response
from app.services.memory import (
    cleanup_table_memory_by_message_ids,
    delete_vectors_by_message_ids,
)
from app.services.memory_health import mark_memory_health_stale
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

router = APIRouter(prefix="/api/v1/conversations", tags=["conversations"])

logger = logging.getLogger(__name__)

STREAM_SEND_TIMEOUT_SECONDS = 240


# ---- helpers ----

def _effective_active_message_ids_query(conversation_id: uuid.UUID) -> CTE:
    active_message_ids = (
        select(Message.id.label("id"))
        .where(
            Message.conversation_id == conversation_id,
            Message.parent_id.is_(None),
            Message.is_active == True,  # noqa: E712
            Message.is_deleted == False,  # noqa: E712
        )
        .cte("effective_active_messages", recursive=True)
    )
    child = aliased(Message)
    return active_message_ids.union_all(
        select(child.id.label("id"))
        .join(active_message_ids, child.parent_id == active_message_ids.c.id)
        .where(
            child.conversation_id == conversation_id,
            child.is_active == True,  # noqa: E712
            child.is_deleted == False,  # noqa: E712
        )
    )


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
    return [
        MessageResponse(
            id=m.id,
            conversation_id=m.conversation_id,
            parent_id=m.parent_id,
            regen_group_id=m.regen_group_id,
            role=m.role,
            content=m.content,
            is_active=m.is_active,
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
    last_msg_subq = (
        select(
            Message.conversation_id,
            Message.content,
        )
        .where(
            Message.conversation_id.in_(conv_ids),
            Message.is_deleted == False,  # noqa: E712
            Message.is_active == True,  # noqa: E712
        )
        .order_by(Message.conversation_id, desc(Message.created_at))
        .distinct(Message.conversation_id)
    )
    msg_result = await db.execute(last_msg_subq)
    preview_map: dict[uuid.UUID, str] = {}
    for row in msg_result.all():
        content = row.content
        if content:
            preview_map[row.conversation_id] = content[:100]

    # Batch count messages per conversation
    count_subq = (
        select(
            Message.conversation_id,
            func.count(Message.id).label("cnt"),
        )
        .where(
            Message.conversation_id.in_(conv_ids),
            Message.is_deleted == False,  # noqa: E712
        )
        .group_by(Message.conversation_id)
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
    """Return non-deleted message count for a single conversation."""
    result = await db.execute(
        select(func.count(Message.id)).where(
            Message.conversation_id == conversation_id,
            Message.is_deleted == False,  # noqa: E712
        )
    )
    return result.scalar() or 0


# ==== 7.1 List messages ====

@router.get("/{conversation_id}/messages", response_model=MessagePage)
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

    effective_active_message_ids = _effective_active_message_ids_query(conversation_id)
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

@router.post("/{conversation_id}/messages")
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
        is_active=True,
        metadata_=sticker_meta,
    )
    db.add(user_msg)
    await db.commit()
    await db.refresh(user_msg)

    # Attach sticker as message media
    media_order = 0
    if sticker_media_asset_id:
        db.add(MessageMedia(
            message_id=user_msg.id,
            media_asset_id=sticker_media_asset_id,
            display_order=media_order,
        ))
        media_order += 1

    # Attach user-uploaded media assets
    if body.media_asset_ids:
        for asset_id in body.media_asset_ids:
            db.add(MessageMedia(
                message_id=user_msg.id,
                media_asset_id=asset_id,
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

@router.post("/{conversation_id}/branches/switch", response_model=MessageResponse)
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
    msg.is_active = True
    await db.commit()
    await db.refresh(msg)
    enriched = await _enrich_messages(db, [msg])
    return enriched[0]


# ==== 7.4 List branches at a branch point ====

@router.get("/{conversation_id}/branches", response_model=list[MessageResponse])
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

@router.post("/messages/{message_id}/regenerate")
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

@router.patch("/messages/{message_id}", response_model=MessageResponse)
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

@router.delete("/messages/{message_id}", status_code=status.HTTP_204_NO_CONTENT)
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
            .values(is_deleted=True)
        )
        deleted_count = result.rowcount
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
