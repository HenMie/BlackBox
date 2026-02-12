from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.base import TimestampedResponse


class ModelPresetCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    provider: str = Field(..., min_length=1, max_length=50)
    base_url: str | None = None
    api_key: str = Field(..., min_length=1)
    model_name: str = Field(..., min_length=1, max_length=100)
    preset_type: str = Field("text", max_length=30)


class ModelPresetUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    provider: str | None = Field(None, min_length=1, max_length=50)
    base_url: str | None = None
    api_key: str | None = Field(None, min_length=1)
    model_name: str | None = Field(None, min_length=1, max_length=100)
    preset_type: str | None = Field(None, max_length=30)


class ModelPresetResponse(TimestampedResponse):
    name: str
    provider: str
    base_url: str | None
    key_hint: str | None
    model_name: str
    preset_type: str
    is_valid: bool


class ModelPresetDecryptResponse(BaseModel):
    id: uuid.UUID
    api_key: str


class ModelPresetValidateResponse(BaseModel):
    id: uuid.UUID
    is_valid: bool
    message: str
