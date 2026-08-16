from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from app.models.conversation import MESSAGE_FORMAT_VERSION


class _PartBase(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class TextPart(_PartBase):
    type: Literal["text"]
    text: str


class ReasoningPart(_PartBase):
    type: Literal["reasoning"]
    text: str


class ImagePart(_PartBase):
    type: Literal["image"]
    image: str
    filename: str | None = None
    mime_type: str | None = None
    provider_metadata: dict[str, Any] | None = None


class FilePart(_PartBase):
    type: Literal["file"]
    data: str
    filename: str | None = None
    mime_type: str
    provider_metadata: dict[str, Any] | None = None


class _DataPartBase(_PartBase):
    data: Any


class StickerPart(_DataPartBase):
    type: Literal["data-sticker"]


class PromptInspectPart(_DataPartBase):
    type: Literal["data-prompt-inspect"]


class MemoryRecallPart(_DataPartBase):
    type: Literal["data-memory-recall"]


class MemoryWritePart(_DataPartBase):
    type: Literal["data-memory-write"]


class TokenUsagePart(_DataPartBase):
    type: Literal["data-token-usage"]


class ImageJobPart(_DataPartBase):
    type: Literal["data-image-job"]


class TableEditSuggestionPart(_DataPartBase):
    type: Literal["data-table-edit-suggestion"]


class SourcePart(_PartBase):
    type: Literal["source"]
    id: str
    source_type: Literal["url", "document"]
    title: str | None = None
    url: str | None = None
    metadata: dict[str, Any] | None = None


class ToolCallPart(_PartBase):
    type: Literal["tool-call"]
    tool_call_id: str
    tool_name: str
    args: dict[str, Any]
    result: Any | None = None
    status: Literal["running", "complete", "incomplete", "requires-action"]


MessagePart = Annotated[
    TextPart
    | ReasoningPart
    | ImagePart
    | FilePart
    | StickerPart
    | PromptInspectPart
    | MemoryRecallPart
    | MemoryWritePart
    | TokenUsagePart
    | ImageJobPart
    | TableEditSuggestionPart
    | SourcePart
    | ToolCallPart,
    Field(discriminator="type"),
]

MESSAGE_PARTS_ADAPTER = TypeAdapter(list[MessagePart])


class StoredMessage(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    parent_id: uuid.UUID | None
    role: Literal["user", "assistant", "system"]
    parts: list[MessagePart]
    metadata: dict[str, Any]
    status: Literal["complete", "running", "cancelled", "error", "incomplete"]
    format_version: Literal[MESSAGE_FORMAT_VERSION] = MESSAGE_FORMAT_VERSION
    created_at: datetime
    updated_at: datetime


class MessageUpsert(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    parent_id: uuid.UUID | None = None
    role: Literal["user", "assistant", "system"]
    parts: list[MessagePart]
    metadata: dict[str, Any] = Field(default_factory=dict)
    status: Literal["complete", "running", "cancelled", "error", "incomplete"]
    format_version: Literal[MESSAGE_FORMAT_VERSION] = MESSAGE_FORMAT_VERSION


class MessageHistoryPage(BaseModel):
    head_id: uuid.UUID | None
    messages: list[StoredMessage]
    next_cursor: str | None = None
    has_more: bool = False


class BranchHeadUpdate(BaseModel):
    message_id: uuid.UUID | None


class MessagePartsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    parts: list[MessagePart]
    metadata: dict[str, Any] | None = None


class RunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    parent_id: uuid.UUID | None = None
    user_message_id: uuid.UUID
    assistant_message_id: uuid.UUID
    parts: list[MessagePart]
    model_preset_id: uuid.UUID | None = None
    prompt_template_id: uuid.UUID | None = None
    memory_enabled: bool = True
