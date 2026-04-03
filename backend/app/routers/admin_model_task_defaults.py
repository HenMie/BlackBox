from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import TaskType
from app.db import get_db
from app.deps import get_admin_user
from app.exceptions import NotFoundError
from app.models.user import User
from app.schemas.model_task_default import (
    AdminModelTaskDefaultResponse,
    AdminModelTaskDefaultUpdate,
)
from app.services.admin_model_task_default import (
    get_admin_model_task_default,
    list_admin_model_task_defaults,
    set_admin_model_task_default,
)
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    materialize_candidate_model_preset_not_found_detail,
    rust_candidate_write_enabled,
)

router = APIRouter(
    prefix="/api/v1/admin/model-task-defaults",
    tags=["admin-model-task-defaults"],
    dependencies=[Depends(get_admin_user)],
)

VALID_TASK_TYPES = {str(task_type) for task_type in TaskType}


def _raise_admin_model_task_default_control_plane_error(err: CandidateWriteClientError) -> None:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    raise HTTPException(
        status_code=err.status_code or status.HTTP_502_BAD_GATEWAY,
        detail=detail or str(err),
    )


def _validate_model_preset_http_error_detail(
    payload: dict[str, object],
    *,
    error_message: str,
) -> tuple[int, str]:
    status_code = payload.get("status_code")
    detail = payload.get("detail")
    if not isinstance(status_code, int) or not isinstance(detail, str):
        raise CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        )
    return status_code, detail


async def _materialize_model_preset_not_found_detail() -> tuple[int, str]:
    payload = await materialize_candidate_model_preset_not_found_detail()
    return _validate_model_preset_http_error_detail(
        payload,
        error_message="Rust model preset not-found response validation failed",
    )


def _client_ip(request: Request) -> str | None:
    if request.client:
        return request.client.host
    return None


@router.get("", response_model=list[AdminModelTaskDefaultResponse])
async def list_defaults(
    db: AsyncSession = Depends(get_db),
):
    try:
        return await list_admin_model_task_defaults(db)
    except CandidateWriteClientError as err:
        _raise_admin_model_task_default_control_plane_error(err)


@router.get("/{task_type}", response_model=AdminModelTaskDefaultResponse)
async def get_default(
    task_type: str,
    db: AsyncSession = Depends(get_db),
):
    if task_type not in VALID_TASK_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid task_type. Must be one of: {VALID_TASK_TYPES}",
        )
    try:
        return await get_admin_model_task_default(db, task_type=task_type)
    except CandidateWriteClientError as err:
        _raise_admin_model_task_default_control_plane_error(err)


@router.patch("/{task_type}", response_model=AdminModelTaskDefaultResponse)
async def update_default(
    task_type: str,
    body: AdminModelTaskDefaultUpdate,
    request: Request,
    user: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    if task_type not in VALID_TASK_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid task_type. Must be one of: {VALID_TASK_TYPES}",
        )
    try:
        try:
            return await set_admin_model_task_default(
                db,
                task_type=task_type,
                model_preset_id=body.model_preset_id,
                admin_id=user.id,
                ip_address=_client_ip(request),
            )
        except NotFoundError as err:
            if not rust_candidate_write_enabled():
                raise
            try:
                status_code, detail = await _materialize_model_preset_not_found_detail()
            except CandidateWriteClientError as control_plane_err:
                _raise_admin_model_task_default_control_plane_error(control_plane_err)
            raise HTTPException(status_code=status_code, detail=detail) from err
    except CandidateWriteClientError as err:
        _raise_admin_model_task_default_control_plane_error(err)
