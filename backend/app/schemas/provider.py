from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.base import TimestampedResponse


# --- Provider Credentials ---

class CredentialCreate(BaseModel):
    provider: str = Field(..., min_length=1, max_length=50)
    api_key: str = Field(..., min_length=1)


class CredentialResponse(TimestampedResponse):
    provider: str
    key_hint: str | None
    is_valid: bool


class CredentialValidateResponse(BaseModel):
    provider: str
    is_valid: bool
    message: str


# --- Model Profiles ---

class ModelProfileUpsert(BaseModel):
    provider: str = Field(..., min_length=1, max_length=50)
    model: str = Field(..., min_length=1, max_length=100)
    config: dict | None = None


class ModelProfileResponse(TimestampedResponse):
    task_type: str
    provider: str
    model: str
    config: dict | None
