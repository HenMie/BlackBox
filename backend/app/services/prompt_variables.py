"""Prompt template variable definitions and context builder.

Provides a centralized variable definition list (Single Source of Truth)
and a shared async function to build the full variable context dict
consumed by `resolve_variables()` in `prompt.py`.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
import zoneinfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_character import AICharacter


# ---------------------------------------------------------------------------
# Variable metadata definitions
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ParameterDefinition:
    """Schema for a single variable parameter."""
    name: str               # e.g. "count"
    type: str               # "int" | "str"
    default: str            # default value as string
    description_key: str    # i18n key for frontend display
    min_value: int | None = None
    max_value: int | None = None


@dataclass(frozen=True)
class VariableDefinition:
    """Metadata for a single template variable."""
    namespace: str              # "system", "user", "memory", etc.
    key: str                    # "date", "character_name", etc.
    description_key: str        # i18n key: "variables.system.date"
    scopes: tuple[str, ...]     # ("chat", "diary", "moment")
    parameters: tuple[ParameterDefinition, ...] = ()

    @property
    def full_key(self) -> str:
        return f"{self.namespace}.{self.key}"


# ---------------------------------------------------------------------------
# Variable definitions — Single Source of Truth
# ---------------------------------------------------------------------------

_UNIFIED_SCOPES = ("chat", "diary", "moment")

VARIABLE_DEFINITIONS: list[VariableDefinition] = [
    # --- system ---
    VariableDefinition("system", "date", "variables.system.date", _UNIFIED_SCOPES),
    VariableDefinition("system", "time", "variables.system.time", _UNIFIED_SCOPES),
    VariableDefinition("system", "timezone", "variables.system.timezone", _UNIFIED_SCOPES),
    VariableDefinition("system", "character_name", "variables.system.characterName", _UNIFIED_SCOPES),
    # --- user ---
    VariableDefinition("user", "username", "variables.user.username", _UNIFIED_SCOPES),
    VariableDefinition("user", "persona", "variables.user.persona", _UNIFIED_SCOPES),
    VariableDefinition("user", "signature", "variables.user.signature", _UNIFIED_SCOPES),
    VariableDefinition("user", "birthday", "variables.user.birthday", _UNIFIED_SCOPES),
    # --- api ---
    VariableDefinition("api", "model", "variables.api.model", _UNIFIED_SCOPES),
    VariableDefinition("api", "provider", "variables.api.provider", _UNIFIED_SCOPES),
    # --- memory ---
    VariableDefinition(
        "memory", "structured_hits", "variables.memory.structuredHits", _UNIFIED_SCOPES,
        parameters=(
            ParameterDefinition("max_tokens", "int", "2000", "variables.params.maxTokens", None, None),
        ),
    ),
    VariableDefinition("memory", "chat_hits", "variables.memory.chatHits", _UNIFIED_SCOPES),
    # --- chat ---
    VariableDefinition(
        "chat", "recent_messages", "variables.chat.recentMessages", _UNIFIED_SCOPES,
        parameters=(
            ParameterDefinition("count", "int", "10", "variables.params.count", 1, 100),
        ),
    ),
    VariableDefinition("chat", "current_input", "variables.chat.currentInput", _UNIFIED_SCOPES),
    VariableDefinition("chat", "recent_summary", "variables.chat.recentSummary", _UNIFIED_SCOPES),
]


def get_variable_definitions(scope: str | None = None) -> list[VariableDefinition]:
    """Return unified variable definitions.

    ``scope`` is accepted only for backward compatibility and does not affect
    the returned catalog.
    """
    _ = scope
    return list(VARIABLE_DEFINITIONS)


# ---------------------------------------------------------------------------
# Shared context builder
# ---------------------------------------------------------------------------

_DEFAULT_TIMEZONE = "UTC"


def _normalize_timezone(timezone_name: str | None) -> str:
    if not timezone_name:
        return _DEFAULT_TIMEZONE
    try:
        zoneinfo.ZoneInfo(timezone_name)
        return timezone_name
    except (zoneinfo.ZoneInfoNotFoundError, ValueError):
        return _DEFAULT_TIMEZONE


def build_system_time_context(timezone_name: str | None) -> dict[str, str]:
    tz_name = _normalize_timezone(timezone_name)
    now_local = datetime.now(timezone.utc).astimezone(zoneinfo.ZoneInfo(tz_name))
    return {
        "date": now_local.strftime("%Y-%m-%d"),
        "time": now_local.strftime("%H:%M"),
        "timezone": tz_name,
    }


async def build_variable_context(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID | None,
    scope: str,
    *,
    user_timezone: str | None = None,
    user_profile_id: uuid.UUID | None = None,
    adapter: object | None = None,
    structured_hits_text: str | None = None,
    chat_hits_text: str | None = None,
    recent_messages_text: str | None = None,
    recent_summary_text: str | None = None,
    current_input_text: str | None = None,
    user_context: dict[str, str] | None = None,
    character_name: str | None = None,
) -> dict[str, dict[str, str]]:
    """Build the full variable context dict for template resolution.

    Callers (chat.py, diary.py) are responsible for loading heavy data
    (structured/chat memory hits) and passing it in via keyword arguments. This function
    assembles the context dict without changing data loading order.
    """
    from app.services.user_profile import load_user_profile_context

    definitions = get_variable_definitions(scope)
    context: dict[str, dict[str, str]] = {}
    for var in definitions:
        context.setdefault(var.namespace, {})[var.key] = ""

    # --- system namespace ---
    system = context["system"]
    system.update(build_system_time_context(user_timezone))
    if character_name is not None:
        system["character_name"] = character_name
    elif character_id:
        result = await db.execute(
            select(AICharacter).where(AICharacter.id == character_id)
        )
        character = result.scalar_one_or_none()
        if character:
            system["character_name"] = character.name

    # --- user namespace ---
    if user_context is None:
        user_context = await load_user_profile_context(db, user_id, user_profile_id)
    context["user"].update(user_context)

    # --- api namespace ---
    if adapter is not None:
        context["api"]["model"] = getattr(adapter, "model", "")
        context["api"]["provider"] = getattr(adapter, "provider", "")

    # --- memory namespace ---
    if structured_hits_text is not None:
        context["memory"]["structured_hits"] = structured_hits_text
    if chat_hits_text is not None:
        context["memory"]["chat_hits"] = chat_hits_text

    # --- chat namespace ---
    if current_input_text is not None:
        context["chat"]["current_input"] = current_input_text
    if recent_messages_text is not None:
        context["chat"]["recent_messages"] = recent_messages_text
    if recent_summary_text is not None:
        context["chat"]["recent_summary"] = recent_summary_text

    return context
