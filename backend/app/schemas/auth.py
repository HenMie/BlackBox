from datetime import datetime

import zoneinfo

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.base import OrmBase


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


class UserResponse(OrmBase):
    id: str
    email: str
    username: str
    timezone: str
    status: str
    role: str
    last_online_at: datetime | None = None


class UserUpdate(BaseModel):
    username: str | None = Field(None, min_length=1, max_length=100)
    timezone: str | None = None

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
