from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


# --- Conversations ---

class ConversationCreate(BaseModel):
    character_id: uuid.UUID
    title: str | None = Field(None, max_length=200)


class ConversationUpdate(BaseModel):
    title: str | None = Field(None, max_length=200)
    status: str | None = Field(None, pattern="^(active|archived)$")


class ConversationResponse(BaseModel):
    id: uuid.UUID
    character_id: uuid.UUID
    title: str | None
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# --- Messages ---

class MessageCreate(BaseModel):
    content: str | None = Field(None, min_length=1)
    parent_id: uuid.UUID | None = None
    sticker_id: uuid.UUID | None = None


class MessageEdit(BaseModel):
    content: str = Field(..., min_length=1)


class MessageResponse(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    parent_id: uuid.UUID | None
    regen_group_id: uuid.UUID | None
    role: str
    content: str | None
    is_active: bool
    is_deleted: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class BranchInfo(BaseModel):
    regen_group_id: uuid.UUID
    messages: list[MessageResponse]
    active_id: uuid.UUID | None


class BranchSwitch(BaseModel):
    message_id: uuid.UUID
