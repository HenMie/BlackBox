import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import TaskType
from app.db import get_db
from app.deps import get_admin_user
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

router = APIRouter(
    prefix="/api/v1/admin/model-task-defaults",
    tags=["admin-model-task-defaults"],
    dependencies=[Depends(get_admin_user)],
)

VALID_TASK_TYPES = {str(task_type) for task_type in TaskType}


def _client_ip(request: Request) -> str | None:
    if request.client:
        return request.client.host
    return None


@router.get("", response_model=list[AdminModelTaskDefaultResponse])
async def list_defaults(
    db: AsyncSession = Depends(get_db),
):
    return await list_admin_model_task_defaults(db)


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
    return await get_admin_model_task_default(db, task_type=task_type)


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
    return await set_admin_model_task_default(
        db,
        task_type=task_type,
        model_preset_id=body.model_preset_id,
        admin_id=user.id,
        ip_address=_client_ip(request),
    )
