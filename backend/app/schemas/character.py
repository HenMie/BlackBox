import uuid

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.base import TimestampedResponse

TIME_OF_DAY_PATTERN = r"^(?:[01]\d|2[0-3]):[0-5]\d$"


LEGACY_STRUCTURED_TABLES = ("characters", "events", "tasks")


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

    vector_max_distance: float = Field(0.85, ge=0.1, le=1.0)
    characters_recall_k: int = Field(8, ge=1, le=50)
    events_recall_k: int = Field(12, ge=1, le=50)
    tasks_recall_k: int = Field(8, ge=1, le=50)
    characters_keep_k: int = Field(4, ge=1, le=50)
    events_keep_k: int = Field(7, ge=1, le=50)
    tasks_keep_k: int = Field(4, ge=1, le=50)
    chat_recall_k: int = Field(10, ge=1, le=50)
    chat_keep_k: int = Field(5, ge=1, le=50)
    chunk_context_enabled: bool = True
    chunk_context_keep_k: int = Field(4, ge=1, le=20)
    recent_summary_skip_turns: int = Field(10, ge=0, le=100)
    recent_summary_load_turns: int = Field(12, ge=1, le=200)
    recent_summary_keep_k: int = Field(6, ge=1, le=50)

    @model_validator(mode="before")
    @classmethod
    def normalize_legacy_shape(cls, value):
        if value is None:
            return {}
        if isinstance(value, cls):
            return value.model_dump()
        if not isinstance(value, dict):
            return value

        normalized = {**value}

        if "vector_top_k" in value and "chat_recall_k" not in normalized:
            normalized["chat_recall_k"] = value["vector_top_k"]

        structured_top_k = value.get("structured_top_k")
        if structured_top_k is not None:
            for table_name in LEGACY_STRUCTURED_TABLES:
                key = f"{table_name}_recall_k"
                normalized.setdefault(key, structured_top_k)

        if "summary_skip_turns" in value and "recent_summary_skip_turns" not in normalized:
            normalized["recent_summary_skip_turns"] = value["summary_skip_turns"]

        if "summary_load_turns" in value and "recent_summary_load_turns" not in normalized:
            normalized["recent_summary_load_turns"] = value["summary_load_turns"]

        return normalized

    @model_validator(mode="after")
    def validate_relationships(self) -> "MemoryRecallConfig":
        per_table_limits = (
            ("characters", self.characters_keep_k, self.characters_recall_k),
            ("events", self.events_keep_k, self.events_recall_k),
            ("tasks", self.tasks_keep_k, self.tasks_recall_k),
        )
        for label, keep_k, recall_k in per_table_limits:
            if keep_k > recall_k:
                raise ValueError(f"{label}_keep_k cannot exceed {label}_recall_k")
        if self.chat_keep_k > self.chat_recall_k:
            raise ValueError("chat_keep_k cannot exceed chat_recall_k")
        if self.recent_summary_keep_k > self.recent_summary_load_turns:
            raise ValueError("recent_summary_keep_k cannot exceed recent_summary_load_turns")
        return self


MEMORY_RECALL_CONFIG_DEFAULTS = MemoryRecallConfig().model_dump()


def normalize_memory_recall_config(raw: MemoryRecallConfig | dict | None) -> MemoryRecallConfig:
    return MemoryRecallConfig.model_validate(raw or {})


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
    memory_recall_config: MemoryRecallConfig | None = None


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
    memory_recall_config: MemoryRecallConfig | None = None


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
    memory_recall_config: MemoryRecallConfig = Field(default_factory=MemoryRecallConfig)

    @field_validator("memory_recall_config", mode="before")
    @classmethod
    def default_memory_recall_config(cls, value):
        return value or {}
