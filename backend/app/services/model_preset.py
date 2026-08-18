from __future__ import annotations

from fastapi import HTTPException, status

from app.constants import PresetType
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    materialize_candidate_model_preset_request_filter,
    rust_candidate_write_enabled,
)

VALID_PRESET_TYPES = set(PresetType)


def _resolve_request_preset_type(raw: str | None) -> str:
    if raw not in VALID_PRESET_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f'Invalid preset_type. Must be one of: {sorted(VALID_PRESET_TYPES)}',
        )
    return raw


async def resolve_request_preset_type(raw: str | None) -> str:
    if not rust_candidate_write_enabled():
        return _resolve_request_preset_type(raw)

    body = await materialize_candidate_model_preset_request_filter(
        preset_type='' if raw is None else raw,
    )
    preset_type = body.get('preset_type')
    if not isinstance(preset_type, str):
        raise CandidateWriteClientError(
            'Rust model preset request-filter endpoint returned invalid preset_type',
            body=body,
        )
    return preset_type
