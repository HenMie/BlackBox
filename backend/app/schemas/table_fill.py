import uuid
from datetime import datetime

from pydantic import BaseModel, Field
from typing import Literal


class TableFillRequest(BaseModel):
    character_id: uuid.UUID
    conversation_id: uuid.UUID | None = None
    table_names: list[str] | None = None  # None = all 6 tables
    scheme_id: uuid.UUID | None = None
    prompt_text: str | None = None


class TableFillInstruction(BaseModel):
    op: Literal["insert", "update", "delete"]
    table: str
    record_id: uuid.UUID | None = None
    data: dict | None = None


class TableFillResponse(BaseModel):
    thought: str | None = None
    instructions: list[TableFillInstruction]


class TableFillApplyRequest(BaseModel):
    character_id: uuid.UUID
    instructions: list[TableFillInstruction]


class InstructionResult(BaseModel):
    index: int
    success: bool
    error: str | None = None
    record_id: uuid.UUID | None = None


class TableFillApplyResult(BaseModel):
    results: list[InstructionResult]


class TableFillSchemeCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    prompt_text: str = Field(..., min_length=1)


class TableFillSchemeUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    prompt_text: str | None = Field(None, min_length=1)


class TableFillSchemeResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    prompt_text: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
