import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.constants import ErrorLevel
from app.schemas.base import CreatedOnlyResponse


class ErrorLogListParams(BaseModel):
    page: int = Field(1, ge=1)
    per_page: int = Field(20, ge=1, le=100)
    level: str | None = None
    source: str | None = None
    path: str | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None


class ErrorReportCreate(BaseModel):
    level: ErrorLevel = Field(default=ErrorLevel.ERROR)
    message: str = Field(..., max_length=2000)
    stack_trace: str | None = Field(None, max_length=10000)
    path: str | None = Field(None, max_length=500)
    context: dict | None = None


class ErrorLogResponse(CreatedOnlyResponse):
    level: str
    source: str
    message: str
    stack_trace: str | None
    request_id: str | None
    path: str | None
    method: str | None
    status_code: int | None
    user_id: uuid.UUID | None
    ip_address: str | None
    user_agent: str | None
    context: dict | None


class ErrorLogListResponse(BaseModel):
    items: list[ErrorLogResponse]
    total: int
    page: int
    per_page: int


class ErrorLogStatsResponse(BaseModel):
    total: int
    by_level: dict[str, int]
    last_24h: int


class ErrorLogDeleteRequest(BaseModel):
    ids: list[uuid.UUID] | None = None
    before_date: datetime | None = None


class ErrorLogCleanupRequest(BaseModel):
    retention_days: int = Field(30, ge=1, le=365)
