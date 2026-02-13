"""Character-related business logic."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import PromptScope
from app.models.prompt import PromptTemplate
from app.models.prompt_scheme import PromptScheme
from app.exceptions import ValidationError


_TEMPLATE_SCOPE_MAP: dict[str, PromptScope] = {
    "prompt_template_id": PromptScope.CHAT,
    "diary_template_id": PromptScope.DIARY,
    "moment_template_id": PromptScope.MOMENT,
}

_SCHEME_SCOPE_MAP: dict[str, PromptScope] = {
    "chat_scheme_id": PromptScope.CHAT,
    "diary_scheme_id": PromptScope.DIARY,
    "moment_scheme_id": PromptScope.MOMENT,
}

_SCOPE_TO_SCHEME_FIELD: dict[str, str] = {
    "chat": "chat_scheme_id",
    "diary": "diary_scheme_id",
    "moment": "moment_scheme_id",
}


async def fill_default_scheme_ids(
    db: AsyncSession, user_id: uuid.UUID, data: dict,
) -> None:
    """Fill missing scheme IDs with user's default schemes."""
    missing = [
        scope for scope, field in _SCOPE_TO_SCHEME_FIELD.items()
        if not data.get(field)
    ]
    if not missing:
        return

    result = await db.execute(
        select(PromptScheme.id, PromptScheme.scope).where(
            PromptScheme.user_id == user_id,
            PromptScheme.is_default == True,  # noqa: E712
        )
    )
    defaults = {row[1]: row[0] for row in result.all()}

    for scope in missing:
        if scope in defaults:
            data[_SCOPE_TO_SCHEME_FIELD[scope]] = defaults[scope]


async def validate_template_bindings(
    db: AsyncSession, user_id: uuid.UUID, data: dict,
) -> None:
    """Validate that template IDs exist, belong to user, and match expected scope."""
    for field, expected_scope in _TEMPLATE_SCOPE_MAP.items():
        tid = data.get(field)
        if tid is not None:
            result = await db.execute(
                select(PromptTemplate).where(
                    PromptTemplate.id == tid,
                    PromptTemplate.user_id == user_id,
                    PromptTemplate.scope == expected_scope,
                )
            )
            if not result.scalar_one_or_none():
                raise ValidationError(f"Invalid {expected_scope} prompt template")


async def validate_scheme_bindings(
    db: AsyncSession, user_id: uuid.UUID, data: dict,
) -> None:
    """Validate that scheme IDs exist, belong to user, and match expected scope."""
    for field, expected_scope in _SCHEME_SCOPE_MAP.items():
        sid = data.get(field)
        if sid is not None:
            result = await db.execute(
                select(PromptScheme).where(
                    PromptScheme.id == sid,
                    PromptScheme.user_id == user_id,
                    PromptScheme.scope == expected_scope,
                )
            )
            if not result.scalar_one_or_none():
                raise ValidationError(f"Invalid {expected_scope} prompt scheme")
