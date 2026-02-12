"""Generic resource retrieval shortcuts for router handlers.

Usage:
    from app.shortcuts import get_or_404
    character = await get_or_404(db, AICharacter, id=character_id, user_id=user.id)
"""

import uuid
from typing import TypeVar

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Base

T = TypeVar("T", bound=Base)


async def get_or_404(
    db: AsyncSession,
    model: type[T],
    *,
    id: uuid.UUID,
    user_id: uuid.UUID,
    detail: str | None = None,
) -> T:
    """Fetch a resource by id + user_id, raise 404 if not found."""
    stmt = select(model).where(model.id == id, model.user_id == user_id)
    result = await db.execute(stmt)
    obj = result.scalar_one_or_none()
    if not obj:
        name = model.__tablename__.rstrip("s").replace("_", " ").title()
        raise HTTPException(status_code=404, detail=detail or f"{name} not found")
    return obj


async def get_or_404_by(
    db: AsyncSession,
    model: type[T],
    *,
    detail: str | None = None,
    **filters,
) -> T:
    """Fetch a resource by arbitrary filters, raise 404 if not found."""
    stmt = select(model)
    for attr, value in filters.items():
        stmt = stmt.where(getattr(model, attr) == value)
    result = await db.execute(stmt)
    obj = result.scalar_one_or_none()
    if not obj:
        name = model.__tablename__.rstrip("s").replace("_", " ").title()
        raise HTTPException(status_code=404, detail=detail or f"{name} not found")
    return obj
