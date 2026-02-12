from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import TaskType
from app.db import get_db
from app.deps import get_current_user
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
    return profile
