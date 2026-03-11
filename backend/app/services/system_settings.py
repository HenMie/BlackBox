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
    admin_id: uuid.UUID,
    ip_address: str | None = None,
) -> SystemSetting:
    settings = await get_system_settings(db)

    if allow_public_registration is None:
        return settings

    if allow_public_registration == settings.allow_public_registration:
        return settings

    change = {
        "allow_public_registration": {
            "from": settings.allow_public_registration,
            "to": allow_public_registration,
        }
    }
    settings.allow_public_registration = allow_public_registration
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
