from __future__ import annotations

import uuid
import datetime as dt

from pydantic import BaseModel, Field


class CalendarItem(BaseModel):
    type: str
    code: str
    title: str
    date: dt.date
    note: str | None = None


class CalendarMonthResponse(BaseModel):
    year: int
    month: int
    items: list[CalendarItem]


class FestivalPreferenceResponse(BaseModel):
    id: uuid.UUID | None = None
    festival_code: str
    enabled: bool
    title_override: str | None = None
    note: str | None = None

    model_config = {"from_attributes": True}


class FestivalPreferenceListResponse(BaseModel):
    items: list[FestivalPreferenceResponse]


class FestivalPreferencePatch(BaseModel):
    enabled: bool | None = None
    title_override: str | None = Field(None, max_length=200)
    note: str | None = None


class AnniversaryCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    date: dt.date
    note: str | None = None


class AnniversaryUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    date: dt.date | None = None
    note: str | None = None


class AnniversaryResponse(BaseModel):
    id: uuid.UUID
    title: str
    date: dt.date | None = None
    note: str | None = None
    created_at: dt.datetime
    updated_at: dt.datetime

    model_config = {"from_attributes": True}
