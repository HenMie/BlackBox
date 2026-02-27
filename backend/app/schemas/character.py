import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.base import TimestampedResponse


class MemoryRecallConfig(BaseModel):
    """Configurable parameters for memory recall during chat."""
    vector_top_k: int = Field(5, ge=1, le=50, description="Top-K for chat vector retrieval")
    structured_top_k: int = Field(10, ge=1, le=50, description="Top-K for structured table vector search")
    vector_max_distance: float = Field(0.85, ge=0.1, le=1.0, description="Cosine distance threshold")
    chunk_context_enabled: bool = Field(True, description="Load summaries for vector-hit chunks")
    summary_skip_turns: int = Field(5, ge=0, le=100, description="Number of recent turns to skip when loading summaries (these turns are already in full-text context)")
    summary_load_turns: int = Field(20, ge=1, le=200, description="Number of turns of compressed summaries to load beyond the skipped range")


MEMORY_RECALL_CONFIG_DEFAULTS = MemoryRecallConfig().model_dump()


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
    memory_rerank_method: str = "disabled"
    memory_recall_config: dict | None = None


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
    memory_rerank_method: str | None = Field(None, pattern=r"^(disabled|llm|cross_encoder)$")
    memory_recall_config: dict | None = None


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
    memory_rerank_method: str
    memory_recall_config: dict | None = None
