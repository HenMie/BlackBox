import uuid

import httpx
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
from app.services.crypto import decrypt_api_key, encrypt_api_key

router = APIRouter(prefix="/api/v1/providers/credentials", tags=["providers"])

_VALIDATION_ENDPOINTS: dict[str, dict] = {
    "openai": {"url": "https://api.openai.com/v1/models", "header": "Authorization", "prefix": "Bearer "},
    "deepseek": {"url": "https://api.deepseek.com/v1/models", "header": "Authorization", "prefix": "Bearer "},
    "claude": {"url": "https://api.anthropic.com/v1/models", "header": "x-api-key", "prefix": "", "extra_headers": {"anthropic-version": "2023-06-01"}},
    "gemini": {"url": "https://generativelanguage.googleapis.com/v1beta/models?key={key}", "header": None, "prefix": ""},
    "novelai": {"url": "https://api.novelai.net/user/information", "header": "Authorization", "prefix": "Bearer "},
}


def _make_key_hint(api_key: str) -> str:
    if len(api_key) <= 8:
        return "****"
    return f"{api_key[:4]}...{api_key[-4:]}"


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
        existing.key_hint = _make_key_hint(body.api_key)
        existing.is_valid = True
        await db.commit()
        await db.refresh(existing)
        return existing

    credential = UserProviderCredential(
        user_id=user.id,
        provider=body.provider,
        encrypted_key=encrypt_api_key(body.api_key),
        key_hint=_make_key_hint(body.api_key),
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
    result = await db.execute(
        select(UserProviderCredential).where(
            UserProviderCredential.id == credential_id,
            UserProviderCredential.user_id == user.id,
        )
    )
    credential = result.scalar_one_or_none()
    if not credential:
        raise HTTPException(status_code=404, detail="Credential not found")
    await db.delete(credential)
    await db.commit()


@router.post("/{credential_id}/validate", response_model=CredentialValidateResponse)
async def validate_credential(
    credential_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(UserProviderCredential).where(
            UserProviderCredential.id == credential_id,
            UserProviderCredential.user_id == user.id,
        )
    )
    credential = result.scalar_one_or_none()
    if not credential:
        raise HTTPException(status_code=404, detail="Credential not found")

    api_key = decrypt_api_key(credential.encrypted_key)
    provider = credential.provider
    config = _VALIDATION_ENDPOINTS.get(provider)

    if not config:
        return CredentialValidateResponse(
            provider=provider, is_valid=True, message="Validation not supported for this provider"
        )

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            url = config["url"].format(key=api_key)
            headers = {}
            if config.get("header"):
                headers[config["header"]] = f"{config['prefix']}{api_key}"
            if extra := config.get("extra_headers"):
                headers.update(extra)
            method = config.get("method", "GET")
            resp = await client.request(method, url, headers=headers)

        if resp.status_code < 400:
            credential.is_valid = True
            await db.commit()
            return CredentialValidateResponse(
                provider=provider, is_valid=True, message="API key is valid"
            )
        else:
            credential.is_valid = False
            await db.commit()
            return CredentialValidateResponse(
                provider=provider, is_valid=False, message=f"Validation failed: HTTP {resp.status_code}"
            )
    except httpx.HTTPError as e:
        return CredentialValidateResponse(
            provider=provider, is_valid=False, message=f"Connection error: {e}"
        )
