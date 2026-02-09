import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class MemoryRecordResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    character_id: uuid.UUID
    content: dict | None = None
    version: int
    created_at: datetime
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


class MemoryRecordCreate(BaseModel):
    content: dict = Field(default_factory=dict)


class MemoryRecordUpdate(BaseModel):
    content: dict = Field(default_factory=dict)


class MemoryAICASUpdate(BaseModel):
    content: dict = Field(default_factory=dict)
    expected_version: int


class VisibilityConfigResponse(BaseModel):
    id: uuid.UUID
    table_name: str
    visible: bool
    display_order: int
    trigger_mode: str

    model_config = {"from_attributes": True}


class VisibilityConfigUpdate(BaseModel):
    visible: bool | None = None
    display_order: int | None = None
    trigger_mode: str | None = Field(None, pattern=r"^(always|semantic|manual)$")


class MemoryToggleUpdate(BaseModel):
    memory_recall_enabled: bool | None = None
    memory_write_enabled: bool | None = None
