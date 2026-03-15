import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.base import OrmBase


class MemoryRecordResponse(OrmBase):
    id: uuid.UUID
    user_id: uuid.UUID
    character_id: uuid.UUID
    content: dict | None = None
    version: int
    created_at: datetime
    updated_at: datetime | None = None
    # Typed fields (present depending on table type)
    name: str | None = None
    relationship: str | None = None
    description: str | None = None
    recent_dynamics: str | None = None
    title: str | None = None
    status: str | None = None
    summary: str | None = None
    source_date: datetime | None = None
    event_date: datetime | None = None
    recent_life_track: str | None = None
    # chat_summaries fields
    conversation_id: uuid.UUID | None = None
    turn_start: int | None = None
    turn_end: int | None = None


class MemoryPaginatedResponse(BaseModel):
    items: list[MemoryRecordResponse]
    total: int
    limit: int
    offset: int


class MemoryRecordCreate(BaseModel):
    content: dict = Field(default_factory=dict)
    name: str | None = None
    relationship: str | None = None
    description: str | None = None
    recent_dynamics: str | None = None
    title: str | None = None
    status: str | None = None
    summary: str | None = None
    source_date: datetime | None = None
    event_date: datetime | None = None
    recent_life_track: str | None = None
    # chat_summaries fields
    conversation_id: uuid.UUID | None = None
    turn_start: int | None = None
    turn_end: int | None = None


class MemoryRecordUpdate(BaseModel):
    content: dict = Field(default_factory=dict)
    name: str | None = None
    relationship: str | None = None
    description: str | None = None
    recent_dynamics: str | None = None
    title: str | None = None
    status: str | None = None
    summary: str | None = None
    source_date: datetime | None = None
    event_date: datetime | None = None
    recent_life_track: str | None = None


class MemoryAICASUpdate(BaseModel):
    content: dict = Field(default_factory=dict)
    expected_version: int


class VisibilityConfigResponse(OrmBase):
    id: uuid.UUID
    table_name: str
    visible: bool


class VisibilityConfigUpdate(BaseModel):
    visible: bool | None = None


class MemoryToggleUpdate(BaseModel):
    memory_recall_enabled: bool | None = None
    memory_write_enabled: bool | None = None
    memory_recall_visible_in_chat: bool | None = None
    memory_write_visible_in_chat: bool | None = None


class VectorRecordResponse(OrmBase):
    id: uuid.UUID
    content: str
    source_type: str
    chunk_metadata: str | None = None
    user_profile_id: uuid.UUID | None = None
    source_message_ids: list[str] | None = None
    content_preview: str | None = None
    created_at: datetime


class VectorPaginatedResponse(BaseModel):
    items: list[VectorRecordResponse]
    total: int
    limit: int
    offset: int


class AuditLogResponse(OrmBase):
    id: uuid.UUID
    table_name: str
    record_id: uuid.UUID
    source: str
    change_patch: dict | None = None
    created_at: datetime


class MemoryHealthTableStatus(BaseModel):
    table_name: str
    status: str
    reason: str | None = None
    updated_at: datetime
    source: str


class MemoryHealthResponse(BaseModel):
    character_id: uuid.UUID
    is_stale: bool
    stale_tables: list[str]
    tables: list[MemoryHealthTableStatus]


# --- Memory Rebuild ---


class MemoryRebuildRequest(BaseModel):
    mode: str = Field(pattern=r"^(vectors|table_fill|all)$")
    start_from: int | None = Field(default=None, ge=0, description="0-based message offset; when > 0, incremental rebuild without clearing existing data")


class MemoryRebuildEstimate(BaseModel):
    conversation_count: int
    message_count: int
    context_depth: int
    update_frequency: int
    table_fill_batches: int


class MemoryRebuildJobResponse(BaseModel):
    job_id: uuid.UUID
    status: str
    mode: str


class MemoryRebuildStatusResponse(BaseModel):
    job_id: uuid.UUID
    status: str
    mode: str
    progress: dict | None = None
    result: dict | None = None
    error: str | None = None
    created_at: datetime
    updated_at: datetime | None = None


class WritebackStatusResponse(BaseModel):
    step: str
    status: str
    detail: dict = Field(default_factory=dict)
