from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


# --- Provider Credentials ---

class CredentialCreate(BaseModel):
    provider: str = Field(..., min_length=1, max_length=50)
    api_key: str = Field(..., min_length=1)


class CredentialResponse(BaseModel):
    id: uuid.UUID
    provider: str
    key_hint: str | None
    is_valid: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CredentialValidateResponse(BaseModel):
    provider: str
    is_valid: bool
    message: str


# --- Model Profiles ---

class ModelProfileUpsert(BaseModel):
    provider: str = Field(..., min_length=1, max_length=50)
    model: str = Field(..., min_length=1, max_length=100)
    config: dict | None = None


class ModelProfileResponse(BaseModel):
    id: uuid.UUID
    task_type: str
    provider: str
    model: str
    config: dict | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
