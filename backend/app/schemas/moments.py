from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.base import OrmBase


class MomentInteractionResponse(OrmBase):
    id: uuid.UUID
    moment_id: uuid.UUID
    user_id: uuid.UUID
    interaction_type: str
    content: str | None
    actor_type: str
    created_at: datetime


class MomentMediaResponse(OrmBase):
    id: uuid.UUID
    media_asset_id: uuid.UUID
    display_order: int


class MomentResponse(OrmBase):
    id: uuid.UUID
    user_id: uuid.UUID
    character_id: uuid.UUID
    content: str
    trigger_type: str
    published_at: datetime
    created_at: datetime
    media: list[MomentMediaResponse] = []
    interactions: list[MomentInteractionResponse] = []
    like_count: int = 0
    comment_count: int = 0
    user_liked: bool = False


class MomentFeedResponse(BaseModel):
    moments: list[MomentResponse]
    next_cursor: str | None = None


class MomentFeedCursor(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    published_at: datetime
    id: uuid.UUID

    @field_validator("published_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("published_at must include a timezone")
        return value


class MomentCommentCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000)


class MomentGenerateRequest(BaseModel):
    character_id: uuid.UUID
    trigger_type: str = Field("manual", pattern="^(manual|random|event)$")
