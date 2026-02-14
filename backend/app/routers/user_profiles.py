import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models.user import User
from app.schemas.user_profile import (
    UserProfileCreate,
    UserProfileResponse,
    UserProfileUpdate,
)
from app.services.user_profile import (
    create_user_profile,
    delete_user_profile,
    get_user_profile,
    list_user_profiles,
    set_default_profile,
    update_user_profile,
)

router = APIRouter(prefix="/api/v1/user-profiles", tags=["user-profiles"])


@router.post("", response_model=UserProfileResponse, status_code=201)
async def create_profile(
    body: UserProfileCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    profile = await create_user_profile(
        db,
        user.id,
        name=body.name,
        username=body.username,
        avatar_url=body.avatar_url,
        persona=body.persona,
        signature=body.signature,
        birthday=body.birthday,
    )
    return profile


@router.get("", response_model=list[UserProfileResponse])
async def list_profiles(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await list_user_profiles(db, user.id)


@router.get("/{profile_id}", response_model=UserProfileResponse)
async def get_profile(
    profile_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_user_profile(db, profile_id, user.id)


@router.patch("/{profile_id}", response_model=UserProfileResponse)
async def update_profile(
    profile_id: uuid.UUID,
    body: UserProfileUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    profile = await get_user_profile(db, profile_id, user.id)
    data = body.model_dump(exclude_unset=True)
    return await update_user_profile(db, profile, data)


@router.delete("/{profile_id}", status_code=204)
async def delete_profile(
    profile_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    profile = await get_user_profile(db, profile_id, user.id)
    await delete_user_profile(db, profile, user.id)


@router.post("/{profile_id}/set-default", response_model=UserProfileResponse)
async def set_default(
    profile_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    profile = await get_user_profile(db, profile_id, user.id)
    return await set_default_profile(db, profile, user.id)
