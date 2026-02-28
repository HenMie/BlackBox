"""Prompt template variable definitions and context builder.

Provides a centralized variable definition list (Single Source of Truth)
and a shared async function to build the full variable context dict
consumed by `resolve_variables()` in `prompt.py`.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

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

VARIABLE_DEFINITIONS: list[VariableDefinition] = [
    # --- system ---
    VariableDefinition("system", "date", "variables.system.date", ("chat", "diary", "moment")),
    VariableDefinition("system", "time", "variables.system.time", ("chat",)),
    VariableDefinition("system", "timezone", "variables.system.timezone", ("chat",)),
    VariableDefinition("system", "character_name", "variables.system.characterName", ("chat", "diary", "moment")),
    VariableDefinition("system", "character_persona", "variables.system.characterPersona", ("chat", "diary", "moment")),
    # --- user ---
    VariableDefinition("user", "username", "variables.user.username", ("chat", "diary", "moment")),
    VariableDefinition("user", "persona", "variables.user.persona", ("chat", "diary", "moment")),
    VariableDefinition("user", "signature", "variables.user.signature", ("chat", "diary", "moment")),
    VariableDefinition("user", "birthday", "variables.user.birthday", ("chat", "diary", "moment")),
    # --- api ---
    VariableDefinition("api", "model", "variables.api.model", ("chat",)),
    VariableDefinition("api", "provider", "variables.api.provider", ("chat",)),
    # --- memory ---
    VariableDefinition(
        "memory", "structured_hits", "variables.memory.structuredHits", ("chat", "diary", "moment"),
        parameters=(
            ParameterDefinition("max_tokens", "int", "2000", "variables.params.maxTokens", None, None),
        ),
    ),
    VariableDefinition("memory", "chat_hits", "variables.memory.chatHits", ("chat",)),
    # --- chat ---
    VariableDefinition(
        "chat", "recent_messages", "variables.chat.recentMessages", ("chat", "diary", "moment"),
        parameters=(
            ParameterDefinition("count", "int", "10", "variables.params.count", 1, 100),
        ),
    ),
    VariableDefinition("chat", "current_input", "variables.chat.currentInput", ("chat",)),
    VariableDefinition("chat", "recent_summary", "variables.chat.recentSummary", ("diary", "moment")),
]


def get_variable_definitions(scope: str | None = None) -> list[VariableDefinition]:
    """Return variable definitions, optionally filtered by template scope."""
    if scope is None:
        return list(VARIABLE_DEFINITIONS)
    return [v for v in VARIABLE_DEFINITIONS if scope in v.scopes]


# ---------------------------------------------------------------------------
# Shared context builder
# ---------------------------------------------------------------------------

async def build_variable_context(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID | None,
    scope: str,
    *,
    user_profile_id: uuid.UUID | None = None,
    adapter: object | None = None,
    structured_hits_text: str | None = None,
    chat_hits_text: str | None = None,
    recent_messages_text: str | None = None,
    current_input_text: str | None = None,
) -> dict[str, dict[str, str]]:
    """Build the full variable context dict for template resolution.

    Callers (chat.py, diary.py) are responsible for loading heavy data
    (structured/chat memory hits) and passing it in via keyword arguments. This function
    assembles the context dict without changing data loading order.
    """
    from app.services.user_profile import load_user_profile_context

    now = datetime.now(timezone.utc)
    context: dict[str, dict[str, str]] = {}

    # --- system namespace ---
    system: dict[str, str] = {
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M"),
        "timezone": "UTC",
    }
    if character_id:
        result = await db.execute(
            select(AICharacter).where(AICharacter.id == character_id)
        )
        character = result.scalar_one_or_none()
        if character:
            system["character_name"] = character.name
            system["character_persona"] = character.persona or ""
    context["system"] = system

    # --- user namespace ---
    context["user"] = await load_user_profile_context(db, user_id, user_profile_id)

    # --- api namespace ---
    if adapter is not None:
        context["api"] = {
            "model": getattr(adapter, "model", ""),
            "provider": getattr(adapter, "provider", ""),
        }

    # --- memory namespace ---
    memory_ctx: dict[str, str] = {}
    if structured_hits_text:
        memory_ctx["structured_hits"] = structured_hits_text
    if chat_hits_text:
        memory_ctx["chat_hits"] = chat_hits_text
    if memory_ctx:
        context["memory"] = memory_ctx

    # --- chat namespace ---
    chat_ctx: dict[str, str] = {}
    if current_input_text is not None:
        chat_ctx["current_input"] = current_input_text
    if recent_messages_text:
        chat_ctx["recent_messages"] = recent_messages_text
        chat_ctx["recent_summary"] = recent_messages_text
    if chat_ctx:
        context["chat"] = chat_ctx

    return context
