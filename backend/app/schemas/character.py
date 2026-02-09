import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class CharacterCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    avatar_url: str | None = None
    persona: str | None = None
    embedding_model: str | None = None
    embedding_dim: int = 4096


class CharacterUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    avatar_url: str | None = None
    persona: str | None = None


class CharacterResponse(BaseModel):
    id: uuid.UUID
    name: str
    avatar_url: str | None
    persona: str | None
    is_default: bool
    embedding_model: str | None
    embedding_dim: int
    memory_recall_enabled: bool
    memory_write_enabled: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
