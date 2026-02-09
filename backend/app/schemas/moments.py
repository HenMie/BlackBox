from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class MomentInteractionResponse(BaseModel):
    id: uuid.UUID
    moment_id: uuid.UUID
    user_id: uuid.UUID
    interaction_type: str
    content: str | None
    actor_type: str
    created_at: datetime

    model_config = {"from_attributes": True}


class MomentMediaResponse(BaseModel):
    id: uuid.UUID
    media_asset_id: uuid.UUID
    display_order: int

    model_config = {"from_attributes": True}


class MomentResponse(BaseModel):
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

    model_config = {"from_attributes": True}


class MomentFeedResponse(BaseModel):
    moments: list[MomentResponse]
    next_cursor: str | None = None


class MomentCommentCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000)


class MomentGenerateRequest(BaseModel):
    character_id: uuid.UUID
    trigger_type: str = Field("manual", pattern="^(manual|random|event)$")
