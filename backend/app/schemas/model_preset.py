from __future__ import annotations

import uuid

from pydantic import BaseModel, Field, computed_field, model_validator

from app.schemas.base import TimestampedResponse


class ModelPresetCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    provider: str = Field(..., min_length=1, max_length=50)
    base_url: str | None = None
    api_key: str = Field(..., min_length=1)
    model_name: str = Field(..., min_length=1, max_length=100)
    catalog_provider_id: str | None = Field(None, min_length=1, max_length=100)
    catalog_model_id: str | None = Field(None, min_length=1, max_length=200)
    max_output_tokens: int | None = Field(None, ge=1)
    capabilities: dict | None = None
    is_enabled: bool = True
    preset_type: str = Field("text", max_length=30)
    input_price_per_million: float = Field(0.0, ge=0)
    cache_write_input_price_per_million: float = Field(0.0, ge=0)
    cache_read_input_price_per_million: float = Field(0.0, ge=0)
    output_price_per_million: float = Field(0.0, ge=0)

    @model_validator(mode="after")
    def validate_source(self) -> "ModelPresetCreate":
        catalog_pair = (self.catalog_provider_id, self.catalog_model_id)
        if (catalog_pair[0] is None) != (catalog_pair[1] is None):
            raise ValueError("catalog_provider_id and catalog_model_id must be provided together")
        if catalog_pair == (None, None) and (
            self.max_output_tokens is None or self.capabilities is None
        ):
            raise ValueError("custom models require max_output_tokens and capabilities")
        return self


class ModelPresetUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    provider: str | None = Field(None, min_length=1, max_length=50)
    base_url: str | None = None
    api_key: str | None = Field(None, min_length=1)
    model_name: str | None = Field(None, min_length=1, max_length=100)
    max_output_tokens: int | None = Field(None, ge=1)
    capabilities: dict | None = None
    is_enabled: bool | None = None
    preset_type: str | None = Field(None, max_length=30)
    input_price_per_million: float | None = Field(None, ge=0)
    cache_write_input_price_per_million: float | None = Field(None, ge=0)
    cache_read_input_price_per_million: float | None = Field(None, ge=0)
    output_price_per_million: float | None = Field(None, ge=0)


class ModelPresetResponse(TimestampedResponse):
    user_id: uuid.UUID | None = Field(default=None, exclude=True, repr=False)
    name: str
    provider: str
    base_url: str | None
    key_hint: str | None
    model_name: str
    catalog_provider_id: str | None = None
    catalog_model_id: str | None = None
    max_output_tokens: int
    capabilities: dict
    is_enabled: bool
    preset_type: str
    input_price_per_million: float
    cache_write_input_price_per_million: float
    cache_read_input_price_per_million: float
    output_price_per_million: float
    is_valid: bool

    @computed_field
    @property
    def is_global(self) -> bool:
        return self.user_id is None


class ModelPresetDecryptResponse(BaseModel):
    id: uuid.UUID
    api_key: str


class ModelPresetValidateResponse(BaseModel):
    id: uuid.UUID
    is_valid: bool
    message: str
