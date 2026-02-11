import uuid
from pydantic import BaseModel
from typing import Literal


class TableFillRequest(BaseModel):
    character_id: uuid.UUID
    conversation_id: uuid.UUID | None = None
    table_names: list[str] | None = None  # None = all 6 tables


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
