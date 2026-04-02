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
from app.services.crypto import decrypt_api_key, encrypt_api_key, make_key_hint
from app.services.provider_validation import extract_validation_status_code, validate_api_key
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    materialize_candidate_provider_credential_not_found_detail,
    materialize_candidate_provider_validation_plan,
    materialize_candidate_provider_validation_result,
    rust_candidate_write_enabled,
)

# DEPRECATED: Use /api/v1/model-presets instead. Kept for backward compatibility.
router = APIRouter(prefix="/api/v1/providers/credentials", tags=["providers"])


def _raise_provider_control_plane_error(err: CandidateWriteClientError) -> None:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    raise HTTPException(
        status_code=err.status_code or status.HTTP_502_BAD_GATEWAY,
        detail=detail or str(err),
    )


def _validate_provider_credential_http_error_detail(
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


async def _materialize_provider_credential_not_found_detail() -> tuple[int, str]:
    payload = await materialize_candidate_provider_credential_not_found_detail()
    return _validate_provider_credential_http_error_detail(
        payload,
        error_message="Rust provider credential not-found response validation failed",
    )


async def _get_owned_credential_or_404(
    db: AsyncSession,
    *,
    credential_id: uuid.UUID,
    user_id: uuid.UUID,
) -> UserProviderCredential:
    result = await db.execute(
        select(UserProviderCredential).where(
            UserProviderCredential.id == credential_id,
            UserProviderCredential.user_id == user_id,
        )
    )
    credential = result.scalar_one_or_none()
    if credential is not None:
        return credential
    if rust_candidate_write_enabled():
        status_code, detail = await _materialize_provider_credential_not_found_detail()
        raise HTTPException(status_code=status_code, detail=detail)
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="User Provider Credential not found",
    )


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
    try:
        credential = await _get_owned_credential_or_404(
            db,
            credential_id=credential_id,
            user_id=user.id,
        )
    except CandidateWriteClientError as err:
        _raise_provider_control_plane_error(err)
    await db.delete(credential)
    await db.commit()


@router.post("/{credential_id}/validate", response_model=CredentialValidateResponse)
async def validate_credential(
    credential_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        credential = await _get_owned_credential_or_404(
            db,
            credential_id=credential_id,
            user_id=user.id,
        )
        api_key = decrypt_api_key(credential.encrypted_key)
        if rust_candidate_write_enabled():
            plan = await materialize_candidate_provider_validation_plan(
                provider=credential.provider,
                base_url=None,
            )
            if plan.get("validation_error"):
                is_valid = False
                message = plan["validation_error"]
            elif unsupported := plan.get("unsupported_provider_result"):
                is_valid = bool(unsupported["ok"])
                message = unsupported["message"]
            else:
                is_valid, message = await validate_api_key(credential.provider, api_key)
                status_code = extract_validation_status_code(message)
                if status_code is not None:
                    result = await materialize_candidate_provider_validation_result(
                        status_code=status_code,
                    )
                    is_valid = bool(result["ok"])
                    message = result["message"]
        else:
            is_valid, message = await validate_api_key(credential.provider, api_key)
    except CandidateWriteClientError as err:
        _raise_provider_control_plane_error(err)

    credential.is_valid = is_valid
    await db.commit()

    return CredentialValidateResponse(
        provider=credential.provider, is_valid=is_valid, message=message,
    )
