from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class PromptSchemeCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    scope: str = Field("chat", pattern="^(chat|diary|moment)$")
    template_id: uuid.UUID | None = None
    model_preset_id: uuid.UUID | None = None
    temperature: float = Field(0.7, ge=0, le=2)
    top_p: float = Field(1.0, ge=0, le=1)
    max_tokens: int = Field(4096, ge=1, le=65536)
    reasoning_effort: str | None = Field(None, pattern="^(low|medium|high)$")
    enable_thinking: bool = False


class PromptSchemeUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    scope: str | None = Field(None, pattern="^(chat|diary|moment)$")
    template_id: uuid.UUID | None = None
    model_preset_id: uuid.UUID | None = None
    temperature: float | None = Field(None, ge=0, le=2)
    top_p: float | None = Field(None, ge=0, le=1)
    max_tokens: int | None = Field(None, ge=1, le=65536)
    reasoning_effort: str | None = Field(None, pattern="^(low|medium|high)$")
    enable_thinking: bool | None = None


class PromptSchemeResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    scope: str
    template_id: uuid.UUID | None
    model_preset_id: uuid.UUID | None
    temperature: float
    top_p: float
    max_tokens: int
    reasoning_effort: str | None
    enable_thinking: bool
    bound_character_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
