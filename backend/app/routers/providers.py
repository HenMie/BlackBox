import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models.provider import UserProviderCredential
from app.models.user import User
from app.schemas.provider import (
    CredentialCreate,
    CredentialResponse,
    CredentialValidateResponse,
)
from app.shortcuts import get_or_404
from app.services.crypto import decrypt_api_key, encrypt_api_key, make_key_hint
from app.services.provider_validation import validate_api_key

# DEPRECATED: Use /api/v1/model-presets instead. Kept for backward compatibility.
router = APIRouter(prefix="/api/v1/providers/credentials", tags=["providers"])


@router.post("", response_model=CredentialResponse, status_code=status.HTTP_201_CREATED)
async def add_credential(
    body: CredentialCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Check for existing credential for this provider
    result = await db.execute(
        select(UserProviderCredential).where(
            UserProviderCredential.user_id == user.id,
            UserProviderCredential.provider == body.provider,
        )
    )
    existing = result.scalar_one_or_none()
    if existing:
        # Update existing
        existing.encrypted_key = encrypt_api_key(body.api_key)
        existing.key_hint = make_key_hint(body.api_key)
        existing.is_valid = True
        await db.commit()
        await db.refresh(existing)
        return existing

    credential = UserProviderCredential(
        user_id=user.id,
        provider=body.provider,
        encrypted_key=encrypt_api_key(body.api_key),
        key_hint=make_key_hint(body.api_key),
        is_valid=True,
    )
    db.add(credential)
    await db.commit()
    await db.refresh(credential)
    return credential


@router.get("", response_model=list[CredentialResponse])
async def list_credentials(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(UserProviderCredential)
        .where(UserProviderCredential.user_id == user.id)
        .order_by(UserProviderCredential.created_at)
    )
    return result.scalars().all()


@router.delete("/{credential_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_credential(
    credential_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    credential = await get_or_404(db, UserProviderCredential, id=credential_id, user_id=user.id)
    await db.delete(credential)
    await db.commit()


@router.post("/{credential_id}/validate", response_model=CredentialValidateResponse)
async def validate_credential(
    credential_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    credential = await get_or_404(db, UserProviderCredential, id=credential_id, user_id=user.id)

    api_key = decrypt_api_key(credential.encrypted_key)
    is_valid, message = await validate_api_key(credential.provider, api_key)

    credential.is_valid = is_valid
    await db.commit()

    return CredentialValidateResponse(
        provider=credential.provider, is_valid=is_valid, message=message,
    )
