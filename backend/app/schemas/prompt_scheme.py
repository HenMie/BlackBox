from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.base import TimestampedResponse


class PromptSchemeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=100)
    scope: str = Field("chat", pattern="^(chat|diary|moment)$")
    template_id: uuid.UUID | None = None


class PromptSchemeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(None, min_length=1, max_length=100)
    scope: str | None = Field(None, pattern="^(chat|diary|moment)$")
    template_id: uuid.UUID | None = None


class PromptSchemeResponse(TimestampedResponse):
    user_id: uuid.UUID
    name: str
    scope: str
    template_id: uuid.UUID | None
    is_default: bool
    bound_character_count: int = 0
