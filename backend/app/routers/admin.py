import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_admin_user
from app.models.user import User
from app.schemas.admin import (
    AdminAuditLogListResponse,
    AdminAuditLogParams,
    AdminStatsResponse,
    AdminUserCreate,
    AdminUserListResponse,
    AdminUserResponse,
    AdminUserUpdate,
)
from app.services import admin as admin_service

router = APIRouter(
    prefix="/api/v1/admin",
    tags=["admin"],
    dependencies=[Depends(get_admin_user)],
)


def _client_ip(request: Request) -> str | None:
    if request.client:
        return request.client.host
    return None


@router.get("/users", response_model=AdminUserListResponse)
async def list_users(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    search: str | None = None,
    role: str | None = None,
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    users, total = await admin_service.list_users(
        db, page=page, per_page=per_page, search=search, role=role, status=status,
    )
    return AdminUserListResponse(
        items=users, total=total, page=page, per_page=per_page,
    )


@router.get("/users/{user_id}", response_model=AdminUserResponse)
async def get_user(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    return await admin_service.get_user_detail(db, user_id)


@router.post("/users", response_model=AdminUserResponse, status_code=201)
async def create_user(
    body: AdminUserCreate,
    request: Request,
    user: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    return await admin_service.create_user(
        db,
        email=body.email,
        password=body.password,
        username=body.username,
        display_name=body.display_name,
        role=body.role,
        admin_id=user.id,
        ip_address=_client_ip(request),
    )


@router.patch("/users/{user_id}", response_model=AdminUserResponse)
async def update_user(
    user_id: uuid.UUID,
    body: AdminUserUpdate,
    request: Request,
    user: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    return await admin_service.update_user(
        db,
        user_id=user_id,
        admin_id=user.id,
        ip_address=_client_ip(request),
        role=body.role,
        status=body.status,
        username=body.username,
        display_name=body.display_name,
    )


@router.delete("/users/{user_id}", status_code=204)
async def delete_user(
    user_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    await admin_service.delete_user(
        db, user_id=user_id, admin_id=user.id, ip_address=_client_ip(request),
    )


@router.get("/audit-logs", response_model=AdminAuditLogListResponse)
async def list_audit_logs(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    action: str | None = None,
    admin_id: uuid.UUID | None = None,
    db: AsyncSession = Depends(get_db),
):
    logs, total = await admin_service.list_audit_logs(
        db, page=page, per_page=per_page, action=action, admin_id=admin_id,
    )
    return AdminAuditLogListResponse(
        items=logs, total=total, page=page, per_page=per_page,
    )


@router.get("/stats", response_model=AdminStatsResponse)
async def get_stats(db: AsyncSession = Depends(get_db)):
    return await admin_service.get_system_stats(db)
