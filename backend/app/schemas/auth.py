from pydantic import BaseModel, EmailStr, Field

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


class UserResponse(OrmBase):
    id: str
    email: str
    username: str
    timezone: str
    status: str
    role: str


class UserUpdate(BaseModel):
    username: str | None = Field(None, min_length=1, max_length=100)
    timezone: str | None = None
