import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.constants import DEFAULT_SCHEME_TEMPERATURE
from app.schemas.base import TimestampedResponse


class TableFillRequest(BaseModel):
    character_id: uuid.UUID
    conversation_id: uuid.UUID | None = None
    table_names: list[str] | None = None  # None = all 6 tables
    scheme_id: uuid.UUID | None = None
    table_scheme_id: uuid.UUID | None = None
    prompt_text: str | None = None
    context_depth: int | None = Field(None, ge=1, le=200)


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
    role: Literal["system", "user", "assistant"] = "system"
    title: str = Field(..., min_length=1, max_length=100)
    content: str = Field(default="")
    enabled: bool = True
    order_no: int = 0


class TableFillSchemeBlockUpdate(BaseModel):
    role: Literal["system", "user", "assistant"] | None = None
    title: str | None = Field(None, min_length=1, max_length=100)
    content: str | None = None
    enabled: bool | None = None
    order_no: int | None = None


class TableFillSchemeBlockResponse(TimestampedResponse):
    scheme_id: uuid.UUID
    role: str
    title: str
    content: str
    enabled: bool
    order_no: int


class BlockReorderRequest(BaseModel):
    block_ids: list[uuid.UUID]


# --- Scheme schemas ---

class TableFillSchemeCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    prompt_text: str = Field(default="", min_length=0)
    temperature: float = Field(DEFAULT_SCHEME_TEMPERATURE, ge=0.0, le=2.0)
    blocks: list[TableFillSchemeBlockCreate] | None = None


class TableFillSchemeUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    prompt_text: str | None = Field(None, min_length=0)
    temperature: float | None = Field(None, ge=0.0, le=2.0)


class TableFillSchemeResponse(TimestampedResponse):
    user_id: uuid.UUID
    name: str
    prompt_text: str
    temperature: float
    is_default: bool
    blocks: list[TableFillSchemeBlockResponse]


# --- AutoFill Config schemas ---

VALID_AUTO_FILL_TABLES = {
    "world_anchor", "mental_state", "characters", "tasks", "chat_summaries", "events",
}


class TableAutoFillConfig(BaseModel):
    """Per-table override configuration."""
    enabled: bool = True
    context_depth: int | None = Field(None, ge=1, le=200)
    update_frequency: int | None = Field(None, ge=1, le=100)


class AutoFillConfigResponse(TimestampedResponse):
    user_id: uuid.UUID
    character_id: uuid.UUID
    enabled: bool
    scheme_id: uuid.UUID | None
    table_scheme_id: uuid.UUID | None
    context_depth: int
    update_frequency: int
    table_configs: dict[str, TableAutoFillConfig]


class AutoFillConfigUpsert(BaseModel):
    enabled: bool = False
    scheme_id: uuid.UUID | None = None
    table_scheme_id: uuid.UUID | None = None
    context_depth: int = Field(3, ge=1, le=200)
    update_frequency: int = Field(1, ge=1, le=100)
    table_configs: dict[str, TableAutoFillConfig] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_table_keys(self) -> "AutoFillConfigUpsert":
        invalid = set(self.table_configs.keys()) - VALID_AUTO_FILL_TABLES
        if invalid:
            raise ValueError(f"Invalid table names: {', '.join(sorted(invalid))}")
        return self
