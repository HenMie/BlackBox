from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel


class DiaryEntryResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    character_id: uuid.UUID
    entry_date: date
    content: str
    scope: str
    created_at: datetime

    model_config = {"from_attributes": True}


class DiaryListResponse(BaseModel):
    entries: list[DiaryEntryResponse]
    total: int


class DiaryDateListResponse(BaseModel):
    dates: list[date]


class DiaryGenerateRequest(BaseModel):
    character_id: uuid.UUID
    target_date: date
