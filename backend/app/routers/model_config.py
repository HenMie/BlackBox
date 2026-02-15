from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import TaskType
from app.db import get_db
from app.deps import get_current_user
from app.models.ai_character import AICharacter
from app.models.provider import UserModelProfile
from app.models.user import User
from app.schemas.provider import ModelProfileResponse, ModelProfileUpsert

router = APIRouter(prefix="/api/v1/settings/models", tags=["model-config"])

VALID_TASK_TYPES = set(TaskType)


@router.get("", response_model=list[ModelProfileResponse])
async def list_model_profiles(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(UserModelProfile)
        .where(UserModelProfile.user_id == user.id)
        .order_by(UserModelProfile.task_type)
    )
    return result.scalars().all()


@router.get("/{task_type}", response_model=ModelProfileResponse)
async def get_model_profile(
    task_type: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if task_type not in VALID_TASK_TYPES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid task_type. Must be one of: {VALID_TASK_TYPES}")

    result = await db.execute(
        select(UserModelProfile).where(
            UserModelProfile.user_id == user.id,
            UserModelProfile.task_type == task_type,
        )
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"No model configured for {task_type}")
    return profile


@router.patch("/{task_type}", response_model=ModelProfileResponse)
async def upsert_model_profile(
    task_type: str,
    body: ModelProfileUpsert,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if task_type not in VALID_TASK_TYPES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid task_type. Must be one of: {VALID_TASK_TYPES}")

    result = await db.execute(
        select(UserModelProfile).where(
            UserModelProfile.user_id == user.id,
            UserModelProfile.task_type == task_type,
        )
    )
    profile = result.scalar_one_or_none()

    if profile:
        profile.provider = body.provider
        profile.model = body.model
        if body.config is not None:
            profile.config = body.config
    else:
        profile = UserModelProfile(
            user_id=user.id,
            task_type=task_type,
            provider=body.provider,
            model=body.model,
            config=body.config,
        )
        db.add(profile)

    await db.commit()
    await db.refresh(profile)

    # For embedding task type, warn if any characters have locked embedding dimensions
    if task_type == "embedding":
        try:
            locked_count_result = await db.execute(
                select(func.count()).select_from(AICharacter).where(
                    AICharacter.user_id == user.id,
                    AICharacter.embedding_model.isnot(None),
                )
            )
            locked_count = locked_count_result.scalar() or 0
            if locked_count > 0:
                response_data = ModelProfileResponse.model_validate(profile)
                return {
                    **response_data.model_dump(mode="json"),
                    "warning": (
                        f"{locked_count} character(s) have existing vectors with a locked embedding model. "
                        "If the new model produces different dimensions, you may need to clear old vectors "
                        "via DELETE /api/v1/memory/vectors/{character_id} before they can generate new embeddings."
                    ),
                }
        except Exception:
            pass  # Warning is best-effort; don't fail the config update

    return profile
