import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.admin_audit_log import AdminAuditLog
from app.models.system_settings import GLOBAL_SYSTEM_SETTINGS_SCOPE, SystemSetting


async def _select_global_settings(db: AsyncSession) -> SystemSetting | None:
    result = await db.execute(
        select(SystemSetting).where(SystemSetting.scope == GLOBAL_SYSTEM_SETTINGS_SCOPE)
    )
    return result.scalar_one_or_none()


async def _create_default_settings(db: AsyncSession) -> SystemSetting:
    settings = SystemSetting(
        scope=GLOBAL_SYSTEM_SETTINGS_SCOPE,
        allow_public_registration=True,
        model_catalog_sync_interval_hours=24,
    )
    db.add(settings)

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        existing = await _select_global_settings(db)
        if existing is not None:
            return existing
        raise

    await db.refresh(settings)
    return settings


async def get_system_settings(db: AsyncSession) -> SystemSetting:
    settings = await _select_global_settings(db)
    if settings is not None:
        return settings
    return await _create_default_settings(db)


async def update_system_settings(
    db: AsyncSession,
    *,
    allow_public_registration: bool | None,
    model_catalog_sync_interval_hours: int | None,
    admin_id: uuid.UUID,
    ip_address: str | None = None,
) -> SystemSetting:
    settings = await get_system_settings(db)

    if allow_public_registration is None and model_catalog_sync_interval_hours is None:
        return settings

    next_registration = (
        settings.allow_public_registration
        if allow_public_registration is None
        else allow_public_registration
    )
    next_interval = (
        settings.model_catalog_sync_interval_hours
        if model_catalog_sync_interval_hours is None
        else model_catalog_sync_interval_hours
    )
    if (
        next_registration == settings.allow_public_registration
        and next_interval == settings.model_catalog_sync_interval_hours
    ):
        return settings

    change: dict[str, dict[str, object]] = {}
    if next_registration != settings.allow_public_registration:
        change["allow_public_registration"] = {
            "from": settings.allow_public_registration,
            "to": next_registration,
        }
    if next_interval != settings.model_catalog_sync_interval_hours:
        change["model_catalog_sync_interval_hours"] = {
            "from": settings.model_catalog_sync_interval_hours,
            "to": next_interval,
        }
    settings.allow_public_registration = next_registration
    settings.model_catalog_sync_interval_hours = next_interval
    db.add(
        AdminAuditLog(
            admin_id=admin_id,
            action="system_settings.update",
            target_type="system_settings",
            target_id=GLOBAL_SYSTEM_SETTINGS_SCOPE,
            detail=change,
            ip_address=ip_address,
        )
    )
    await db.commit()
    await db.refresh(settings)
    return settings
