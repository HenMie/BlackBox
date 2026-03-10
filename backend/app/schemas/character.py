import uuid
from datetime import datetime

from pydantic import BaseModel, Field, model_validator

from app.schemas.base import TimestampedResponse

TIME_OF_DAY_PATTERN = r"^(?:[01]\d|2[0-3]):[0-5]\d$"


def _time_to_minutes(value: str) -> int:
    hour, minute = value.split(":")
    return int(hour) * 60 + int(minute)


class MomentFixedTimeConfig(BaseModel):
    time: str = Field("20:00", pattern=TIME_OF_DAY_PATTERN)


class MomentProbabilityConfig(BaseModel):
    interval_minutes: int = Field(60, ge=1, le=1440)
    probability: float = Field(0.3, ge=0.0, le=1.0)


class MomentRandomWindowConfig(BaseModel):
    start_time: str = Field("09:00", pattern=TIME_OF_DAY_PATTERN)
    end_time: str = Field("22:00", pattern=TIME_OF_DAY_PATTERN)
    posts_per_day: int = Field(1, ge=1, le=5)

    @model_validator(mode="after")
    def validate_window(self) -> "MomentRandomWindowConfig":
        if _time_to_minutes(self.end_time) <= _time_to_minutes(self.start_time):
            raise ValueError("end_time must be later than start_time")
        return self


class MomentAutoRule(BaseModel):
    mode: str = Field("fixed_time", pattern=r"^(fixed_time|probability|random_window)$")
    daily_max_posts: int = Field(1, ge=1, le=5)
    fixed_time: MomentFixedTimeConfig = Field(default_factory=MomentFixedTimeConfig)
    probability: MomentProbabilityConfig = Field(default_factory=MomentProbabilityConfig)
    random_window: MomentRandomWindowConfig = Field(default_factory=MomentRandomWindowConfig)

    @model_validator(mode="after")
    def validate_mode_limits(self) -> "MomentAutoRule":
        if self.mode == "random_window" and self.random_window.posts_per_day > self.daily_max_posts:
            raise ValueError("posts_per_day cannot exceed daily_max_posts")
        return self


DEFAULT_MOMENT_AUTO_RULE = MomentAutoRule().model_dump()


class DiaryAutoRule(BaseModel):
    time: str = Field("23:00", pattern=TIME_OF_DAY_PATTERN)


DEFAULT_DIARY_AUTO_RULE = DiaryAutoRule().model_dump()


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
    embedding_model: str | None = None
    embedding_dim: int = 4096
    prompt_template_id: uuid.UUID | None = None
    diary_template_id: uuid.UUID | None = None
    moment_template_id: uuid.UUID | None = None
    chat_scheme_id: uuid.UUID | None = None
    diary_scheme_id: uuid.UUID | None = None
    moment_scheme_id: uuid.UUID | None = None
    diary_enabled: bool = True
    diary_auto_rule: DiaryAutoRule | None = None
    moment_enabled: bool = True
    moment_auto_rule: MomentAutoRule | None = None
    festivals_enabled: bool = True
    memory_rerank_method: str = "disabled"
    memory_recall_config: dict | None = None


class CharacterUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    avatar_url: str | None = None
    prompt_template_id: uuid.UUID | None = None
    diary_template_id: uuid.UUID | None = None
    moment_template_id: uuid.UUID | None = None
    chat_scheme_id: uuid.UUID | None = None
    diary_scheme_id: uuid.UUID | None = None
    moment_scheme_id: uuid.UUID | None = None
    diary_enabled: bool | None = None
    diary_auto_rule: DiaryAutoRule | None = None
    moment_enabled: bool | None = None
    moment_auto_rule: MomentAutoRule | None = None
    festivals_enabled: bool | None = None
    memory_rerank_method: str | None = Field(None, pattern=r"^(disabled|llm|cross_encoder)$")
    memory_recall_config: dict | None = None


class CharacterResponse(TimestampedResponse):
    name: str
    avatar_url: str | None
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
    diary_enabled: bool
    diary_auto_rule: DiaryAutoRule
    moment_enabled: bool
    moment_auto_rule: MomentAutoRule
    festivals_enabled: bool
    memory_rerank_method: str
    memory_recall_config: dict | None = None
