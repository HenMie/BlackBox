from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.constants import AssignmentMode
from app.schemas.base import TimestampedResponse


# --- Provider Credentials ---

class CredentialCreate(BaseModel):
    provider: str = Field(..., min_length=1, max_length=50)
    api_key: str = Field(..., min_length=1)


class CredentialResponse(TimestampedResponse):
    provider: str
    key_hint: str | None
    is_valid: bool


class CredentialValidateResponse(BaseModel):
    provider: str
    is_valid: bool
    message: str


# --- Model Profiles ---

class GenerationConfig(BaseModel):
    temperature: float | None = Field(None, ge=0, le=2)
    top_p: float | None = Field(None, ge=0, le=1)
    max_tokens: int = Field(65535, ge=1)
    reasoning_effort: str | None = Field(None, min_length=1, max_length=32)
    thinking_mode: Literal["auto", "enabled", "disabled"] = "auto"


class ModelProfileAssignmentUpdate(BaseModel):
    assignment_mode: AssignmentMode
    model_preset_id: uuid.UUID | None = None
    generation_config: GenerationConfig = Field(default_factory=GenerationConfig)

    @model_validator(mode="after")
    def validate_assignment(self) -> "ModelProfileAssignmentUpdate":
        if self.assignment_mode == AssignmentMode.CUSTOM and self.model_preset_id is None:
            raise ValueError("model_preset_id is required when assignment_mode=custom")
        if self.assignment_mode == AssignmentMode.FOLLOW_ADMIN and self.model_preset_id is not None:
            raise ValueError("model_preset_id must be null when assignment_mode=follow_admin")
        return self


class ModelProfileResponse(BaseModel):
    id: uuid.UUID | None = None
    task_type: str
    assignment_mode: AssignmentMode
    provider: str | None = None
    model: str | None = None
    effective_preset_id: uuid.UUID | None = None
    effective_preset_name: str | None = None
    admin_preset_id: uuid.UUID | None = None
    admin_preset_name: str | None = None
    is_admin_default_configured: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None
    warning: str | None = None
    generation_config: GenerationConfig = Field(default_factory=GenerationConfig)
