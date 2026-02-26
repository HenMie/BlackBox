import json
import logging
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import ForbiddenError, NotFoundError
from app.models.table_scheme import TableScheme

logger = logging.getLogger(__name__)

_DEFAULT_SCHEME_PATH = Path(__file__).parent / "table_scheme_default.json"
_DEFAULT_SCHEME_NAME = "默认表格方案"
_DEFAULT_SCHEME_DESC = "系统内置默认表格方案，包含6张记忆表的完整结构定义与填表规则。"


def _load_default_tables() -> dict:
    with open(_DEFAULT_SCHEME_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


async def ensure_default_scheme(db: AsyncSession, user_id: uuid.UUID) -> TableScheme:
    """Ensure a single system default table scheme exists for the user."""
    result = await db.execute(
        select(TableScheme)
        .where(
            TableScheme.user_id == user_id,
            TableScheme.is_system == True,
        )
        .order_by(TableScheme.created_at, TableScheme.id)
    )
    system_schemes = list(result.scalars().all())

    if system_schemes:
        primary = system_schemes[0]
        if len(system_schemes) > 1:
            for duplicate in system_schemes[1:]:
                duplicate.is_system = False
            await db.commit()
            await db.refresh(primary)
            logger.warning(
                "Detected %s system table schemes for user %s; kept %s and demoted %s duplicates",
                len(system_schemes),
                user_id,
                primary.id,
                len(system_schemes) - 1,
            )
        return primary

    scheme = TableScheme(
        user_id=user_id,
        name=_DEFAULT_SCHEME_NAME,
        description=_DEFAULT_SCHEME_DESC,
        is_system=True,
        tables=_load_default_tables(),
    )
    db.add(scheme)
    await db.commit()
    await db.refresh(scheme)
    logger.info("Created default table scheme for user %s", user_id)
    return scheme


async def list_table_schemes(db: AsyncSession, user_id: uuid.UUID) -> list[TableScheme]:
    """List all table schemes for a user, ensuring the default exists."""
    await ensure_default_scheme(db, user_id)
    result = await db.execute(
        select(TableScheme)
        .where(TableScheme.user_id == user_id)
        .order_by(TableScheme.is_system.desc(), TableScheme.created_at)
    )
    return list(result.scalars().all())


async def get_table_scheme(
    db: AsyncSession, user_id: uuid.UUID, scheme_id: uuid.UUID,
) -> TableScheme:
    result = await db.execute(
        select(TableScheme).where(
            TableScheme.id == scheme_id,
            TableScheme.user_id == user_id,
        )
    )
    scheme = result.scalar_one_or_none()
    if not scheme:
        raise NotFoundError("Table scheme not found")
    return scheme


async def create_table_scheme(
    db: AsyncSession,
    user_id: uuid.UUID,
    name: str,
    description: str | None = None,
    tables: dict | None = None,
) -> TableScheme:
    scheme = TableScheme(
        user_id=user_id,
        name=name,
        description=description,
        is_system=False,
        tables=tables or {},
    )
    db.add(scheme)
    await db.commit()
    await db.refresh(scheme)
    return scheme


async def update_table_scheme(
    db: AsyncSession,
    user_id: uuid.UUID,
    scheme_id: uuid.UUID,
    *,
    name: str | None = None,
    description: str | None = None,
    tables: dict | None = None,
) -> TableScheme:
    scheme = await get_table_scheme(db, user_id, scheme_id)
    if scheme.is_system:
        raise ForbiddenError("Cannot edit system table scheme")

    if name is not None:
        scheme.name = name
    if description is not None:
        scheme.description = description
    if tables is not None:
        scheme.tables = tables

    await db.commit()
    await db.refresh(scheme)
    return scheme


async def delete_table_scheme(
    db: AsyncSession, user_id: uuid.UUID, scheme_id: uuid.UUID,
) -> bool:
    scheme = await get_table_scheme(db, user_id, scheme_id)
    if scheme.is_system:
        raise ForbiddenError("Cannot delete system table scheme")

    await db.delete(scheme)
    await db.commit()
    return True


async def duplicate_table_scheme(
    db: AsyncSession, user_id: uuid.UUID, scheme_id: uuid.UUID,
) -> TableScheme:
    source = await get_table_scheme(db, user_id, scheme_id)
    new_scheme = TableScheme(
        user_id=user_id,
        name=f"{source.name} (副本)",
        description=source.description,
        is_system=False,
        tables=source.tables,
    )
    db.add(new_scheme)
    await db.commit()
    await db.refresh(new_scheme)
    return new_scheme
