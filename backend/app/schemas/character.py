import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.base import TimestampedResponse


class CharacterCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    avatar_url: str | None = None
    persona: str | None = None
    embedding_model: str | None = None
    embedding_dim: int = 4096
    prompt_template_id: uuid.UUID | None = None
    diary_template_id: uuid.UUID | None = None
    moment_template_id: uuid.UUID | None = None
    chat_scheme_id: uuid.UUID | None = None
    diary_scheme_id: uuid.UUID | None = None
    moment_scheme_id: uuid.UUID | None = None
    user_profile_id: uuid.UUID | None = None
    diary_enabled: bool = True
    moment_enabled: bool = True
    festivals_enabled: bool = True


class CharacterUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    avatar_url: str | None = None
    persona: str | None = None
    prompt_template_id: uuid.UUID | None = None
    diary_template_id: uuid.UUID | None = None
    moment_template_id: uuid.UUID | None = None
    chat_scheme_id: uuid.UUID | None = None
    diary_scheme_id: uuid.UUID | None = None
    moment_scheme_id: uuid.UUID | None = None
    user_profile_id: uuid.UUID | None = None
    diary_enabled: bool | None = None
    moment_enabled: bool | None = None
    festivals_enabled: bool | None = None


class CharacterResponse(TimestampedResponse):
    name: str
    avatar_url: str | None
    persona: str | None
    is_default: bool
    embedding_model: str | None
    embedding_dim: int
    memory_recall_enabled: bool
    memory_write_enabled: bool
    memory_recall_visible_in_chat: bool
    memory_write_visible_in_chat: bool
    prompt_template_id: uuid.UUID | None
    diary_template_id: uuid.UUID | None
    moment_template_id: uuid.UUID | None
    chat_scheme_id: uuid.UUID | None
    diary_scheme_id: uuid.UUID | None
    moment_scheme_id: uuid.UUID | None
    user_profile_id: uuid.UUID | None
    diary_enabled: bool
    moment_enabled: bool
    festivals_enabled: bool
