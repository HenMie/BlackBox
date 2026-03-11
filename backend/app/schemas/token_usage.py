from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel

from app.schemas.base import OrmBase


class TokenUsageEntry(OrmBase):
    id: uuid.UUID
    conversation_id: uuid.UUID | None
    provider: str
    model: str
    task_type: str
    prompt_tokens: int
    cache_write_prompt_tokens: int
    cache_read_prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost: float
    created_at: datetime


class TokenUsageSummary(BaseModel):
    date: str
    task_type: str
    prompt_tokens: int
    cache_write_prompt_tokens: int = 0
    cache_read_prompt_tokens: int = 0
    completion_tokens: int
    total_tokens: int
    estimated_cost: float


class AggregateResult(BaseModel):
    rows_aggregated: int
