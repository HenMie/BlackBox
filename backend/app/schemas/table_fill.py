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


# --- Block schemas ---

class TableFillSchemeBlockCreate(BaseModel):
    role: str = "system"
    title: str = Field(..., min_length=1, max_length=100)
    content: str = Field(default="")
    enabled: bool = True
    order_no: int = 0


class TableFillSchemeBlockUpdate(BaseModel):
    role: str | None = None
    title: str | None = Field(None, min_length=1, max_length=100)
    content: str | None = None
    enabled: bool | None = None
    order_no: int | None = None


class TableFillSchemeBlockResponse(BaseModel):
    id: uuid.UUID
    scheme_id: uuid.UUID
    role: str
    title: str
    content: str
    enabled: bool
    order_no: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BlockReorderRequest(BaseModel):
    block_ids: list[uuid.UUID]


# --- Scheme schemas ---

class TableFillSchemeCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    prompt_text: str = Field(default="", min_length=0)
    temperature: float = 0.3
    blocks: list[TableFillSchemeBlockCreate] | None = None


class TableFillSchemeUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    prompt_text: str | None = Field(None, min_length=0)
    temperature: float | None = None


class TableFillSchemeResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    prompt_text: str
    temperature: float
    blocks: list[TableFillSchemeBlockResponse]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
