from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


# --- Prompt Templates ---

class TemplateCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    scope: str = Field("chat", pattern="^(chat|diary|moment)$")
    character_id: uuid.UUID | None = None
    is_active: bool = False


class TemplateUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    scope: str | None = Field(None, pattern="^(chat|diary|moment)$")
    character_id: uuid.UUID | None = None
    is_active: bool | None = None


class TemplateResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    character_id: uuid.UUID | None
    name: str
    scope: str
    is_active: bool
    bound_character_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TemplateWithBlocksResponse(TemplateResponse):
    blocks: list[BlockResponse] = []


# --- Prompt Blocks ---

class BlockCreate(BaseModel):
    role: str = Field("system", pattern="^(system|user|assistant)$")
    title: str = Field(..., min_length=1, max_length=100)
    content: str = Field(..., min_length=1)
    enabled: bool = True
    order_no: int = Field(0, ge=0)
    priority: int = Field(50, ge=0, le=100)


class BlockUpdate(BaseModel):
    role: str | None = Field(None, pattern="^(system|user|assistant)$")
    title: str | None = Field(None, min_length=1, max_length=100)
    content: str | None = None
    enabled: bool | None = None
    order_no: int | None = Field(None, ge=0)
    priority: int | None = Field(None, ge=0, le=100)


class BlockResponse(BaseModel):
    id: uuid.UUID
    template_id: uuid.UUID
    role: str
    title: str
    content: str
    enabled: bool
    order_no: int
    priority: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BlockReorder(BaseModel):
    block_ids: list[uuid.UUID] = Field(..., min_length=1)


# --- Preview ---

class RenderPreviewRequest(BaseModel):
    template_id: uuid.UUID
    character_id: uuid.UUID | None = None
    variables: dict[str, str] = Field(default_factory=dict)
    max_tokens: int | None = Field(None, gt=0)


class RenderPreviewResponse(BaseModel):
    rendered_blocks: list[RenderedBlock]
    total_chars: int
    estimated_tokens: int
    trimmed: bool


class RenderedBlock(BaseModel):
    block_id: uuid.UUID
    role: str
    title: str
    content: str
    priority: int
    trimmed: bool = False


# Fix forward reference
TemplateWithBlocksResponse.model_rebuild()
