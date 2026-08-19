import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.schemas.base import OrmBase


# ── Query Params ──────────────────────────────────────────────────


class AdminUserListParams(BaseModel):
    page: int = Field(1, ge=1)
    per_page: int = Field(20, ge=1, le=100)
    search: str | None = None
    role: str | None = None
    status: str | None = None


class AdminAuditLogParams(BaseModel):
    page: int = Field(1, ge=1)
    per_page: int = Field(20, ge=1, le=100)
    action: str | None = None
    admin_id: uuid.UUID | None = None


# ── Request Bodies ────────────────────────────────────────────────


class AdminUserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    username: str = Field(..., min_length=1, max_length=100)
    role: str = "user"


class AdminUserUpdate(BaseModel):
    role: str | None = None
    status: str | None = None
    username: str | None = Field(None, min_length=1, max_length=100)


# ── Response Bodies ───────────────────────────────────────────────


class AdminUserResponse(OrmBase):
    id: uuid.UUID
    email: str
    username: str
    role: str
    status: str
    timezone: str
    last_online_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class AdminUserListResponse(BaseModel):
    items: list[AdminUserResponse]
    total: int
    page: int
    per_page: int


class AdminAuditLogResponse(OrmBase):
    id: uuid.UUID
    admin_id: uuid.UUID | None
    action: str
    target_type: str | None
    target_id: str | None
    detail: dict | None
    ip_address: str | None
    created_at: datetime


class AdminAuditLogListResponse(BaseModel):
    items: list[AdminAuditLogResponse]
    total: int
    page: int
    per_page: int


class AdminStatsResponse(BaseModel):
    total_users: int
    active_users: int
    disabled_users: int
    admin_users: int
    total_conversations: int
    total_messages: int


class AdminSystemSettingsUpdate(BaseModel):
    allow_public_registration: bool | None = None
    model_catalog_sync_interval_hours: int | None = Field(None, ge=0)


class AdminSystemSettingsResponse(OrmBase):
    allow_public_registration: bool
    model_catalog_sync_interval_hours: int
    created_at: datetime
    updated_at: datetime
