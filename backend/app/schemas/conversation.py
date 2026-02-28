from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.base import TimestampedResponse, CreatedOnlyResponse, OrmBase


# --- Conversations ---

class ConversationCreate(BaseModel):
    character_id: uuid.UUID
    title: str | None = Field(None, max_length=200)
    user_profile_id: uuid.UUID | None = None


class ConversationUpdate(BaseModel):
    title: str | None = Field(None, max_length=200)
    status: str | None = Field(None, pattern="^(active|archived)$")
    user_profile_id: uuid.UUID | None = None


class ConversationResponse(TimestampedResponse):
    character_id: uuid.UUID
    title: str | None
    status: str
    user_profile_id: uuid.UUID
    user_profile_name: str
    last_message_content: str | None = None
    message_count: int = 0


# --- Messages ---

class MessageCreate(BaseModel):
    content: str | None = Field(None, min_length=1)
    parent_id: uuid.UUID | None = None
    sticker_id: uuid.UUID | None = None
    media_asset_ids: list[uuid.UUID] | None = None


class MessageEdit(BaseModel):
    content: str = Field(..., min_length=1)


class MediaAttachment(OrmBase):
    id: uuid.UUID
    media_asset_id: uuid.UUID
    mime_type: str
    filename: str
    display_order: int


class MessageResponse(CreatedOnlyResponse):
    conversation_id: uuid.UUID
    parent_id: uuid.UUID | None
    regen_group_id: uuid.UUID | None
    role: str
    content: str | None
    is_active: bool
    is_deleted: bool
    thinking: str | None = None
    metadata: dict | None = None
    media: list[MediaAttachment] = []


class BranchInfo(BaseModel):
    regen_group_id: uuid.UUID
    messages: list[MessageResponse]
    active_id: uuid.UUID | None


class BatchDeleteFromHere(BaseModel):
    message_id: uuid.UUID


class BatchDeleteResult(BaseModel):
    deleted_count: int


class BranchSwitch(BaseModel):
    message_id: uuid.UUID


class MessagePage(BaseModel):
    messages: list[MessageResponse]
    next_cursor: str | None = None
    has_more: bool = False
