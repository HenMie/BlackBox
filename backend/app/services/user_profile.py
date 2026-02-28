"""User profile service: CRUD operations and prompt variable context loading."""
from __future__ import annotations

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import ConflictError, NotFoundError
from app.models.conversation import Conversation
from app.models.user import User
from app.models.user_profile import UserProfile


async def get_user_profile(
    db: AsyncSession,
    profile_id: uuid.UUID,
    user_id: uuid.UUID,
) -> UserProfile:
    result = await db.execute(
        select(UserProfile).where(
            UserProfile.id == profile_id,
            UserProfile.user_id == user_id,
        )
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise NotFoundError("User profile not found")
    return profile


async def list_user_profiles(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> list[UserProfile]:
    result = await db.execute(
        select(UserProfile)
        .where(UserProfile.user_id == user_id)
        .order_by(UserProfile.created_at)
    )
    return list(result.scalars().all())


async def create_user_profile(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    name: str,
    username: str,
    avatar_url: str | None = None,
    persona: str | None = None,
    signature: str | None = None,
    birthday=None,
    is_default: bool = False,
) -> UserProfile:
    if is_default:
        await _clear_default(db, user_id)

    profile = UserProfile(
        user_id=user_id,
        name=name,
        username=username,
        avatar_url=avatar_url,
        persona=persona,
        signature=signature,
        birthday=birthday,
        is_default=is_default,
    )
    db.add(profile)
    await db.commit()
    await db.refresh(profile)
    return profile


async def update_user_profile(
    db: AsyncSession,
    profile: UserProfile,
    data: dict,
) -> UserProfile:
    for key, value in data.items():
        setattr(profile, key, value)
    await db.commit()
    await db.refresh(profile)
    return profile


async def delete_user_profile(
    db: AsyncSession,
    profile: UserProfile,
    user_id: uuid.UUID,
) -> None:
    if profile.is_default:
        raise ConflictError("Cannot delete the default profile")

    count_result = await db.execute(
        select(func.count()).select_from(UserProfile).where(UserProfile.user_id == user_id)
    )
    if count_result.scalar_one() <= 1:
        raise ConflictError("Cannot delete the last profile")

    bound_count_result = await db.execute(
        select(func.count()).select_from(Conversation).where(
            Conversation.user_id == user_id,
            Conversation.user_profile_id == profile.id,
        )
    )
    if bound_count_result.scalar_one() > 0:
        raise ConflictError("Cannot delete a profile bound to conversations")

    await db.delete(profile)
    await db.commit()


async def set_default_profile(
    db: AsyncSession,
    profile: UserProfile,
    user_id: uuid.UUID,
) -> UserProfile:
    await _clear_default(db, user_id)
    profile.is_default = True
    await db.commit()
    await db.refresh(profile)
    return profile


async def _clear_default(db: AsyncSession, user_id: uuid.UUID) -> None:
    await db.execute(
        update(UserProfile)
        .where(UserProfile.user_id == user_id, UserProfile.is_default == True)  # noqa: E712
        .values(is_default=False)
    )


async def load_user_profile_context(
    db: AsyncSession,
    user_id: uuid.UUID,
    user_profile_id: uuid.UUID | None = None,
) -> dict[str, str]:
    """Load user profile context for prompt variable injection.

    Priority: explicit profile_id > user's default profile > fallback from User.username
    """
    profile = None

    # 1. Try explicitly passed profile_id
    if user_profile_id:
        result = await db.execute(
            select(UserProfile).where(
                UserProfile.id == user_profile_id,
                UserProfile.user_id == user_id,
            )
        )
        profile = result.scalar_one_or_none()

    # 2. Fall back to user's default profile
    if not profile:
        result = await db.execute(
            select(UserProfile).where(
                UserProfile.user_id == user_id,
                UserProfile.is_default == True,  # noqa: E712
            )
        )
        profile = result.scalar_one_or_none()

    # 3. Final fallback from User table
    if not profile:
        user_result = await db.execute(
            select(User.username).where(User.id == user_id)
        )
        uname = user_result.scalar_one_or_none() or "用户"
        return {
            "username": uname,
            "avatar": "",
            "persona": "",
            "signature": "",
            "birthday": "",
        }

    return {
        "username": profile.username,
        "avatar": profile.avatar_url or "",
        "persona": profile.persona or "",
        "signature": profile.signature or "",
        "birthday": str(profile.birthday) if profile.birthday else "",
    }
