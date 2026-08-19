from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_admin_user
from app.models.user import User
from app.schemas.admin import AdminSystemSettingsResponse, AdminSystemSettingsUpdate
from app.services.system_settings import get_system_settings, update_system_settings

router = APIRouter(
    prefix="/api/v1/admin/system-settings",
    tags=["admin-system-settings"],
    dependencies=[Depends(get_admin_user)],
)


def _client_ip(request: Request) -> str | None:
    if request.client:
        return request.client.host
    return None


@router.get("", response_model=AdminSystemSettingsResponse)
async def read_system_settings(db: AsyncSession = Depends(get_db)):
    return await get_system_settings(db)


@router.patch("", response_model=AdminSystemSettingsResponse)
async def patch_system_settings(
    body: AdminSystemSettingsUpdate,
    request: Request,
    user: User = Depends(get_admin_user),
    db: AsyncSession = Depends(get_db),
):
    return await update_system_settings(
        db,
        allow_public_registration=body.allow_public_registration,
        model_catalog_sync_interval_hours=body.model_catalog_sync_interval_hours,
        admin_id=user.id,
        ip_address=_client_ip(request),
    )
