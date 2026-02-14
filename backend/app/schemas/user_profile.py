import uuid
from datetime import date

from pydantic import BaseModel, Field

from app.schemas.base import TimestampedResponse


class UserProfileCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    username: str = Field(..., min_length=1, max_length=100)
    avatar_url: str | None = None
    persona: str | None = None
    signature: str | None = Field(None, max_length=500)
    birthday: date | None = None


class UserProfileUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=50)
    username: str | None = Field(None, min_length=1, max_length=100)
    avatar_url: str | None = None
    persona: str | None = None
    signature: str | None = Field(None, max_length=500)
    birthday: date | None = None


class UserProfileResponse(TimestampedResponse):
    name: str
    username: str
    avatar_url: str | None
    persona: str | None
    signature: str | None
    birthday: date | None
    is_default: bool
