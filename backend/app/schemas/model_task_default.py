from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.constants import TaskType


class AdminModelTaskDefaultUpdate(BaseModel):
    model_preset_id: uuid.UUID = Field(...)


class AdminModelTaskDefaultResponse(BaseModel):
    id: uuid.UUID | None = None
    task_type: TaskType
    model_preset_id: uuid.UUID | None = None
    preset_name: str | None = None
    provider: str | None = None
    model_name: str | None = None
    preset_type: str | None = None
    is_configured: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None


class AdminModelTaskDefaultResolved(BaseModel):
    task_type: TaskType
    model_preset_id: uuid.UUID
    preset_name: str = Field(..., min_length=1)
    provider: str = Field(..., min_length=1)
    model_name: str = Field(..., min_length=1)
    preset_type: str = Field(..., min_length=1)
