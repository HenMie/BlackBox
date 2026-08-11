import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import ValidationError
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.constants import ActorType, InteractionType
from app.db import get_db
from app.deps import get_current_user
from app.models.ai_character import AICharacter
from app.models.social import AIMoment, AIMomentInteraction, AIMomentMedia
from app.models.user import User
from app.shortcuts import get_or_404
from app.schemas.moments import (
    MomentCommentCreate,
    MomentFeedCursor,
    MomentFeedResponse,
    MomentGenerateRequest,
    MomentInteractionResponse,
    MomentMediaResponse,
    MomentResponse,
)
from app.services.moments import moment_ai_reply_task, publish_moment

router = APIRouter(prefix="/api/v1/moments", tags=["moments"])


async def _enrich_moments(
    db: AsyncSession, moments: list[AIMoment], user_id: uuid.UUID
) -> list[MomentResponse]:
    """Convert AIMoment ORM objects to MomentResponse with media, interactions, and counts."""
    if not moments:
        return []

    moment_ids = [m.id for m in moments]

    # Batch load media
    media_result = await db.execute(
        select(AIMomentMedia)
        .where(AIMomentMedia.moment_id.in_(moment_ids))
        .order_by(AIMomentMedia.display_order)
    )
    media_map: dict[uuid.UUID, list[MomentMediaResponse]] = {}
    for mm in media_result.scalars().all():
        media_map.setdefault(mm.moment_id, []).append(
            MomentMediaResponse(
                id=mm.id,
                media_asset_id=mm.media_asset_id,
                display_order=mm.display_order,
            )
        )

    # Batch load interactions
    interaction_result = await db.execute(
        select(AIMomentInteraction)
        .where(AIMomentInteraction.moment_id.in_(moment_ids))
        .order_by(AIMomentInteraction.created_at)
    )
    interaction_map: dict[uuid.UUID, list[MomentInteractionResponse]] = {}
    like_counts: dict[uuid.UUID, int] = {}
    comment_counts: dict[uuid.UUID, int] = {}
    user_likes: set[uuid.UUID] = set()

    for inter in interaction_result.scalars().all():
        interaction_map.setdefault(inter.moment_id, []).append(
            MomentInteractionResponse(
                id=inter.id,
                moment_id=inter.moment_id,
                user_id=inter.user_id,
                interaction_type=inter.interaction_type,
                content=inter.content,
                actor_type=inter.actor_type,
                created_at=inter.created_at,
            )
        )
        if inter.interaction_type == InteractionType.LIKE:
            like_counts[inter.moment_id] = like_counts.get(inter.moment_id, 0) + 1
            if inter.user_id == user_id and inter.actor_type == ActorType.USER:
                user_likes.add(inter.moment_id)
        elif inter.interaction_type == InteractionType.COMMENT:
            comment_counts[inter.moment_id] = comment_counts.get(inter.moment_id, 0) + 1

    return [
        MomentResponse(
            id=m.id,
            user_id=m.user_id,
            character_id=m.character_id,
            content=m.content,
            trigger_type=m.trigger_type,
            published_at=m.published_at,
            created_at=m.created_at,
            media=media_map.get(m.id, []),
            interactions=interaction_map.get(m.id, []),
            like_count=like_counts.get(m.id, 0),
            comment_count=comment_counts.get(m.id, 0),
            user_liked=m.id in user_likes,
        )
        for m in moments
    ]


# ==== 15.4 Feed API (cursor-based pagination) ====

@router.get("/feed", response_model=MomentFeedResponse)
async def get_moments_feed(
    character_id: uuid.UUID | None = Query(None),
    cursor: str | None = Query(None),
    limit: int = Query(20, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get moments feed with cursor-based pagination.

    Cursor contains the published_at and id of the last item.
    """
    query = (
        select(AIMoment)
        .where(AIMoment.user_id == user.id)
        .order_by(AIMoment.published_at.desc(), AIMoment.id.desc())
    )

    if character_id:
        query = query.where(AIMoment.character_id == character_id)

    if cursor:
        try:
            cursor_value = MomentFeedCursor.model_validate_json(cursor)
        except ValidationError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid cursor format",
            ) from None
        query = query.where(
            or_(
                AIMoment.published_at < cursor_value.published_at,
                and_(
                    AIMoment.published_at == cursor_value.published_at,
                    AIMoment.id < cursor_value.id,
                ),
            )
        )

    query = query.limit(limit + 1)  # Fetch one extra to determine if there's a next page

    result = await db.execute(query)
    moments = list(result.scalars().all())

    has_more = len(moments) > limit
    if has_more:
        moments = moments[:limit]

    enriched = await _enrich_moments(db, moments, user.id)

    next_cursor = (
        MomentFeedCursor(
            published_at=moments[-1].published_at,
            id=moments[-1].id,
        ).model_dump_json()
        if has_more and moments
        else None
    )

    return MomentFeedResponse(moments=enriched, next_cursor=next_cursor)


# ==== 15.2 Like ====

@router.post("/{moment_id}/like", status_code=status.HTTP_201_CREATED)
async def like_moment(
    moment_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Like a moment. Idempotent — liking again removes the like (toggle)."""
    await get_or_404(db, AIMoment, id=moment_id, user_id=user.id)

    # Check if already liked
    existing = await db.execute(
        select(AIMomentInteraction).where(
            AIMomentInteraction.moment_id == moment_id,
            AIMomentInteraction.user_id == user.id,
            AIMomentInteraction.interaction_type == InteractionType.LIKE,
            AIMomentInteraction.actor_type == ActorType.USER,
        )
    )
    like = existing.scalar_one_or_none()

    if like:
        await db.delete(like)
        await db.commit()
        return {"liked": False}

    interaction = AIMomentInteraction(
        moment_id=moment_id,
        user_id=user.id,
        interaction_type=InteractionType.LIKE,
        actor_type=ActorType.USER,
    )
    db.add(interaction)
    await db.commit()
    return {"liked": True}


# ==== 15.2 Comment ====

@router.post(
    "/{moment_id}/comment",
    response_model=MomentInteractionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def comment_on_moment(
    moment_id: uuid.UUID,
    body: MomentCommentCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Comment on a moment. Triggers async AI reply."""
    moment = await get_or_404(db, AIMoment, id=moment_id, user_id=user.id)

    interaction = AIMomentInteraction(
        moment_id=moment_id,
        user_id=user.id,
        interaction_type=InteractionType.COMMENT,
        content=body.content,
        actor_type=ActorType.USER,
    )
    db.add(interaction)
    await db.commit()
    await db.refresh(interaction)

    if not get_settings().PYTHON_MOMENTS_EMITTER_ENABLED:
        return interaction

    # Trigger async AI reply
    await moment_ai_reply_task.kiq(
        str(user.id),
        str(moment.character_id),
        str(moment_id),
        str(interaction.id),
        moment.content,
        body.content,
    )

    return interaction


# ==== 15.2 List interactions for a moment ====

@router.get("/{moment_id}/interactions", response_model=list[MomentInteractionResponse])
async def list_interactions(
    moment_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all interactions (likes + comments) for a moment."""
    await get_or_404(db, AIMoment, id=moment_id, user_id=user.id)

    result = await db.execute(
        select(AIMomentInteraction)
        .where(AIMomentInteraction.moment_id == moment_id)
        .order_by(AIMomentInteraction.created_at)
    )
    return result.scalars().all()


# ==== Manual trigger for testing ====

@router.post("/generate", response_model=MomentResponse)
async def trigger_moment_generation(
    body: MomentGenerateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Manually trigger moment generation for a character."""
    await get_or_404(db, AICharacter, id=body.character_id, user_id=user.id)
    result = await publish_moment(db, user.id, body.character_id, body.trigger_type)

    if result["status"] == "error":
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=result.get("error", "Unknown error"),
        )

    moment_result = await db.execute(
        select(AIMoment).where(AIMoment.id == uuid.UUID(result["moment_id"]))
    )
    moment = moment_result.scalar_one()
    enriched = await _enrich_moments(db, [moment], user.id)
    return enriched[0]
