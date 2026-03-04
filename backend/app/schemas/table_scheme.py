import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.base import TimestampedResponse


# --- Nested structure definitions ---


class TableSchemeColumnDef(BaseModel):
    """Single column definition within a table."""
    key: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=100)
    description: str = ""
    examples: list[str] = Field(default_factory=list)
    typed_field: str | None = None
    ui_type: Literal[
        "text",
        "textarea",
        "date",
        "time",
        "datetime",
        "select",
        "number",
        "boolean",
    ] | None = None
    ui_options: list[str] = Field(default_factory=list)
    ui_placeholder: str | None = None


class TableSchemeRuleDef(BaseModel):
    """CRUD rules for a table."""
    init: str = ""
    insert: str = ""
    update: str = ""
    delete: str = ""


class TableSchemeTableDef(BaseModel):
    """Definition of a single table within a scheme."""
    display_name: str = Field(..., min_length=1, max_length=100)
    description: str = ""
    single_row: bool = False
    columns: list[TableSchemeColumnDef] = Field(default_factory=list)
    rules: TableSchemeRuleDef = Field(default_factory=TableSchemeRuleDef)
    checks: str = ""


# --- API schemas ---


class TableSchemeCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = None
    tables: dict[str, TableSchemeTableDef] = Field(default_factory=dict)


class TableSchemeUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    description: str | None = None
    tables: dict[str, TableSchemeTableDef] | None = None


class TableSchemeResponse(TimestampedResponse):
    user_id: uuid.UUID
    name: str
    description: str | None
    is_system: bool
    tables: dict[str, TableSchemeTableDef]
