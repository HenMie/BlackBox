from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    mark_refresh_token_used_once,
    verify_password,
)
from app.constants import DEFAULT_TIMEZONE, UserRole, UserStatus
from app.db import get_db
from app.deps import get_current_user
from app.models.user import User
from app.models.user_profile import UserProfile
from app.schemas.auth import (
    DEFAULT_DISPLAY_SETTINGS,
    DisplaySettings,
    LoginRequest,
    RegistrationStatusResponse,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
    UserUpdate,
)
from app.services.system_settings import get_system_settings

DUMMY_HASH = hash_password("dummy-password-for-timing")

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _normalized_display_settings(raw: object) -> DisplaySettings:
    if raw is None:
        return DisplaySettings(**DEFAULT_DISPLAY_SETTINGS)
    if isinstance(raw, DisplaySettings):
        return raw
    if isinstance(raw, dict):
        return DisplaySettings.model_validate({**DEFAULT_DISPLAY_SETTINGS, **raw})
    return DisplaySettings.model_validate(raw)


def _to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=str(user.id),
        email=user.email,
        username=user.username or "用户",
        timezone=user.timezone or DEFAULT_TIMEZONE,
        display_settings=_normalized_display_settings(user.display_settings),
        status=str(user.status or UserStatus.ACTIVE),
        role=str(user.role or UserRole.USER),
        last_online_at=user.last_online_at,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    system_settings = await get_system_settings(db)
    if not system_settings.allow_public_registration:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public registration is disabled",
        )

    user = User(
        email=body.email.lower(),
        password_hash=hash_password(body.password),
        username=body.username,
        timezone=DEFAULT_TIMEZONE,
        display_settings=dict(DEFAULT_DISPLAY_SETTINGS),
        last_online_at=datetime.now(timezone.utc),
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    default_profile = UserProfile(
        user_id=user.id,
        username=body.username,
        is_default=True,
    )
    db.add(default_profile)
    await db.commit()
    await db.refresh(user)

    role = user.role or UserRole.USER
    return TokenResponse(
        access_token=create_access_token(str(user.id), role),
        refresh_token=create_refresh_token(str(user.id), role),
    )


@router.get("/register-status", response_model=RegistrationStatusResponse)
async def get_register_status(db: AsyncSession = Depends(get_db)):
    system_settings = await get_system_settings(db)
    return RegistrationStatusResponse(
        allow_public_registration=system_settings.allow_public_registration
    )


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(User).where(User.email == body.email.lower())
    )
    user = result.scalar_one_or_none()

    password_valid = verify_password(
        body.password, user.password_hash if user else DUMMY_HASH
    )

    if not user or not password_valid:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    if user.status != UserStatus.ACTIVE:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")

    user.last_online_at = datetime.now(timezone.utc)
    await db.commit()

    role = user.role or UserRole.USER
    return TokenResponse(
        access_token=create_access_token(str(user.id), role),
        refresh_token=create_refresh_token(str(user.id), role),
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(body: RefreshRequest, db: AsyncSession = Depends(get_db)):
    payload = decode_token(body.refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    jti = payload.get("jti")
    if not jti:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    if not await mark_refresh_token_used_once(jti):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has been revoked")

    user_id = payload["sub"]
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or user.status not in (UserStatus.ACTIVE, UserStatus.RESTORING):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or disabled")

    user.last_online_at = datetime.now(timezone.utc)
    await db.commit()

    role = user.role or UserRole.USER
    return TokenResponse(
        access_token=create_access_token(user_id, role),
        refresh_token=create_refresh_token(user_id, role),
    )


@router.get("/me", response_model=UserResponse)
async def get_me(user: User = Depends(get_current_user)):
    return _to_user_response(user)


@router.patch("/me", response_model=UserResponse)
async def update_me(
    body: UserUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    data = body.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(user, key, value)
    await db.commit()
    await db.refresh(user)
    return _to_user_response(user)
