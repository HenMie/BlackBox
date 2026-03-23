from datetime import datetime

import zoneinfo

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.schemas.base import OrmBase


DISPLAY_FONT_SCALES = ("sm", "md", "lg", "xl")
DISPLAY_CHAT_TIMESTAMP_FORMATS = ("time_only", "time_with_date", "relative")
DISPLAY_THEME_PRESETS = ("warm_gold", "ink_amber", "moss_jade")
DEFAULT_DISPLAY_SETTINGS = {
    "font_scale": "md",
    "chat_timestamp_format": "time_only",
    "theme_preset": "warm_gold",
}


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    username: str = Field(..., min_length=1, max_length=100)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RegistrationStatusResponse(BaseModel):
    allow_public_registration: bool


class DisplaySettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    font_scale: str
    chat_timestamp_format: str
    theme_preset: str

    @field_validator("font_scale")
    @classmethod
    def validate_font_scale(cls, value: str) -> str:
        if value not in DISPLAY_FONT_SCALES:
            raise ValueError("Invalid font scale")
        return value

    @field_validator("chat_timestamp_format")
    @classmethod
    def validate_chat_timestamp_format(cls, value: str) -> str:
        if value not in DISPLAY_CHAT_TIMESTAMP_FORMATS:
            raise ValueError("Invalid chat timestamp format")
        return value

    @field_validator("theme_preset")
    @classmethod
    def validate_theme_preset(cls, value: str) -> str:
        if value not in DISPLAY_THEME_PRESETS:
            raise ValueError("Invalid theme preset")
        return value


class UserResponse(OrmBase):
    id: str
    email: str
    username: str
    timezone: str
    display_settings: DisplaySettings
    status: str
    role: str
    last_online_at: datetime | None = None


class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str | None = Field(None, min_length=1, max_length=100)
    timezone: str | None = None
    display_settings: DisplaySettings | None = None

    @model_validator(mode="before")
    @classmethod
    def validate_display_settings_presence(cls, data: object) -> object:
        if not isinstance(data, dict):
            return data
        if "display_settings" in data and data["display_settings"] is None:
            raise ValueError("display_settings cannot be null")
        return data

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return value
        try:
            zoneinfo.ZoneInfo(value)
        except (zoneinfo.ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Invalid timezone") from exc
        return value
