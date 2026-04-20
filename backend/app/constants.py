"""Centralized string constants using StrEnum for type safety.

Usage:
    from app.constants import UserStatus, MemoryTable, ...
    if user.status == UserStatus.ACTIVE: ...
"""

from enum import StrEnum


class UserStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"
    RESTORING = "restoring"


class UserRole(StrEnum):
    USER = "user"
    ADMIN = "admin"


class ConversationStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"


class MessageRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class PromptScope(StrEnum):
    CHAT = "chat"
    DIARY = "diary"
    MOMENT = "moment"


class TaskType(StrEnum):
    MAIN_CHAT = "main_chat"
    EMBEDDING = "embedding"
    MEMORY_QUERY = "memory_query"
    MEMORY_RERANK = "memory_rerank"
    IMAGE_GENERATION = "image_generation"
    VISION = "vision"
    TABLE_FILL = "table_fill"


class AssignmentMode(StrEnum):
    FOLLOW_ADMIN = "follow_admin"
    CUSTOM = "custom"


class PresetType(StrEnum):
    TEXT = "text"
    EMBEDDING = "embedding"
    IMAGE_GENERATION = "image_generation"
    RERANK = "rerank"


class LLMProvider(StrEnum):
    OPENAI = "openai"
    DEEPSEEK = "deepseek"
    GEMINI = "gemini"
    CLAUDE = "claude"
    NOVELAI = "novelai"


class InteractionType(StrEnum):
    LIKE = "like"
    COMMENT = "comment"


class TriggerMode(StrEnum):
    ON = "on"
    OFF = "off"


class JobStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class MemoryTable(StrEnum):
    WORLD_ANCHOR = "world_anchor"
    MENTAL_STATE = "mental_state"
    CHARACTERS = "characters"
    TASKS = "tasks"
    CHAT_SUMMARIES = "chat_summaries"
    EVENTS = "events"


class MemoryTaskStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class ActorType(StrEnum):
    USER = "user"
    AI = "ai"


class JobType(StrEnum):
    BACKUP = "backup"
    RESTORE = "restore"
    EXPORT = "export"
    IMPORT = "import"
    MEMORY_REBUILD = "memory_rebuild"


class MemoryRebuildMode(StrEnum):
    VECTORS = "vectors"
    TABLE_FILL = "table_fill"
    ALL = "all"


class ImportFormat(StrEnum):
    SILLYTAVERN = "sillytavern"
    LOBEHUB = "lobehub"


class ErrorLevel(StrEnum):
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class ErrorSource(StrEnum):
    BACKEND = "backend"
    FRONTEND = "frontend"


# ---- Numeric defaults ----

DEFAULT_TIMEZONE: str = "Asia/Shanghai"
DEFAULT_SCHEME_TEMPERATURE: float = 0.8
