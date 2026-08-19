from __future__ import annotations

import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.base import TimestampedResponse


# --- Prompt Templates ---

class TemplateCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=100)
    scope: str = Field("chat", pattern="^(chat|diary|moment)$")
    character_id: uuid.UUID | None = None


class TemplateUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(None, min_length=1, max_length=100)
    scope: str | None = Field(None, pattern="^(chat|diary|moment)$")
    character_id: uuid.UUID | None = None


class TemplateResponse(TimestampedResponse):
    user_id: uuid.UUID
    character_id: uuid.UUID | None
    name: str
    scope: str
    is_default: bool = False
    bound_character_count: int = 0


class TemplateWithBlocksResponse(TemplateResponse):
    blocks: list[BlockResponse] = []


# --- Prompt Blocks ---

class BlockCreate(BaseModel):
    role: str = Field("system", pattern="^(system|user|assistant)$")
    title: str = Field(..., min_length=1, max_length=100)
    content: str = Field(..., min_length=1)
    enabled: bool = True
    order_no: int = Field(0, ge=0)


class BlockUpdate(BaseModel):
    role: str | None = Field(None, pattern="^(system|user|assistant)$")
    title: str | None = Field(None, min_length=1, max_length=100)
    content: str | None = None
    enabled: bool | None = None
    order_no: int | None = Field(None, ge=0)


class BlockResponse(TimestampedResponse):
    template_id: uuid.UUID
    role: str
    title: str
    content: str
    enabled: bool
    order_no: int


class BlockReorder(BaseModel):
    block_ids: list[uuid.UUID] = Field(..., min_length=1)


# --- Preview ---

class RenderPreviewRequest(BaseModel):
    template_id: uuid.UUID
    character_id: uuid.UUID | None = None
    variables: dict[str, str] = Field(default_factory=dict)
    model_preset_id: uuid.UUID | None = None


class RenderPreviewResponse(BaseModel):
    rendered_blocks: list[RenderedBlock]
    total_chars: int
    total_token_estimate: int | None
    token_estimate_available: bool


class RenderedSegment(BaseModel):
    text: str
    kind: str
    full_key: str | None = None


class RenderedBlock(BaseModel):
    block_id: uuid.UUID
    role: str
    title: str
    content: str
    segments: list[RenderedSegment] | None = None


# Fix forward reference
TemplateWithBlocksResponse.model_rebuild()


# --- Variable Catalog ---

class VariableParameterResponse(BaseModel):
    name: str
    type: str
    default: str
    description_key: str
    min_value: int | None = None
    max_value: int | None = None


class VariableResponse(BaseModel):
    key: str
    full_key: str
    description_key: str
    scopes: list[str]
    parameters: list[VariableParameterResponse] | None = None


class VariableNamespaceResponse(BaseModel):
    namespace: str
    description_key: str
    variables: list[VariableResponse]


class VariableCatalogResponse(BaseModel):
    namespaces: list[VariableNamespaceResponse]
