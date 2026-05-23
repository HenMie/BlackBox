import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_db
from app.deps import get_admin_user
from app.models.user import User
from app.schemas.admin import (
    AdminAuditLogListResponse,
    AdminStatsResponse,
    AdminUserCreate,
    AdminUserListResponse,
    AdminUserResponse,
    AdminUserUpdate,
)
from app.schemas.error_log import (
    ErrorLogCleanupRequest,
    ErrorLogDeleteRequest,
    ErrorLogListResponse,
    ErrorLogResponse,
    ErrorLogStatsResponse,
)
from app.services import admin as admin_service
from app.services import error_log as error_log_service
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    rust_candidate_write_enabled,
    trigger_candidate_error_log_cleanup,
)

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


# ── Error Logs ────────────────────────────────────────────────────


@router.get("/error-logs/stats", response_model=ErrorLogStatsResponse)
async def get_error_stats(db: AsyncSession = Depends(get_db)):
    return await error_log_service.get_error_stats(db)


@router.get("/error-logs", response_model=ErrorLogListResponse)
async def list_error_logs(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    level: str | None = None,
    source: str | None = None,
    path: str | None = None,
    start_date: datetime | None = Query(None),
    end_date: datetime | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    items, total = await error_log_service.list_error_logs(
        db,
        page=page,
        per_page=per_page,
        level=level,
        source=source,
        path=path,
        start_date=start_date,
        end_date=end_date,
    )
    return ErrorLogListResponse(
        items=items, total=total, page=page, per_page=per_page,
    )


@router.get("/error-logs/{error_id}", response_model=ErrorLogResponse)
async def get_error_log(
    error_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    from app.exceptions import NotFoundError

    log = await error_log_service.get_error_log(db, error_id)
    if not log:
        raise NotFoundError("Error log not found")
    return log


@router.delete("/error-logs", status_code=200)
async def delete_error_logs(
    body: ErrorLogDeleteRequest,
    db: AsyncSession = Depends(get_db),
):
    count = await error_log_service.delete_error_logs(
        db, before_date=body.before_date, ids=body.ids,
    )
    return {"deleted": count}


def _raise_admin_candidate_write_error(err: CandidateWriteClientError) -> None:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    raise HTTPException(
        status_code=err.status_code or status.HTTP_502_BAD_GATEWAY,
        detail=detail or str(err),
    ) from err


@router.post("/error-logs/cleanup", status_code=202)
async def cleanup_error_logs(body: ErrorLogCleanupRequest, request: Request):
    if rust_candidate_write_enabled():
        try:
            return await trigger_candidate_error_log_cleanup(
                retention_days=body.retention_days,
                authorization=request.headers.get("authorization"),
            )
        except CandidateWriteClientError as err:
            _raise_admin_candidate_write_error(err)

    if not get_settings().PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Python error-log cleanup emitter disabled",
        )

    await error_log_service.cleanup_error_logs_task.kiq(
        retention_days=body.retention_days,
    )
    return {"status": "cleanup_scheduled", "retention_days": body.retention_days}
