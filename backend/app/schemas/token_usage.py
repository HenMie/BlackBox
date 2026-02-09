from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel


class TokenUsageEntry(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID | None
    provider: str
    model: str
    task_type: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost: float
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenUsageSummary(BaseModel):
    date: str
    task_type: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost: float


class AggregateResult(BaseModel):
    rows_aggregated: int
