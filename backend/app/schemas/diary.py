from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel

from app.schemas.base import OrmBase


class DiaryEntryResponse(OrmBase):
    id: uuid.UUID
    user_id: uuid.UUID
    character_id: uuid.UUID
    entry_date: date
    content: str
    scope: str
    created_at: datetime


class DiaryListResponse(BaseModel):
    entries: list[DiaryEntryResponse]
    total: int


class DiaryDateListResponse(BaseModel):
    dates: list[date]


class DiaryGenerateRequest(BaseModel):
    character_id: uuid.UUID
    target_date: date
