from __future__ import annotations

import uuid
import datetime as dt

from pydantic import BaseModel, Field

from app.schemas.base import TimestampedResponse, OrmBase


class CalendarItem(BaseModel):
    type: str
    code: str
    title: str
    date: dt.date
    note: str | None = None
    is_lunar: bool | None = None


class CalendarMonthResponse(BaseModel):
    year: int
    month: int
    items: list[CalendarItem]


class AnniversaryCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    date: dt.date
    note: str | None = None


class AnniversaryUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    date: dt.date | None = None
    note: str | None = None


class AnniversaryResponse(TimestampedResponse):
    title: str
    date: dt.date | None = None
    note: str | None = None
