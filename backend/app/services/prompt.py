"""Prompt template engine: variable resolver, assembler, and token budget trimmer."""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_character import AICharacter
from app.models.prompt import PromptBlock, PromptTemplate
from app.models.prompt_scheme import PromptScheme


# ---------------------------------------------------------------------------
# Variable resolver (9.3)
# ---------------------------------------------------------------------------

# Supported namespaces: system, api, memory, rag, chat, user, custom
_VAR_PATTERN = re.compile(r"\{\{(\w+)\.(\w+)(?:\(([^)]*)\))?\}\}")


def _parse_params(params_str: str | None) -> dict[str, str]:
    """Parse 'key=value,key2=value2' into a dict."""
    if not params_str:
        return {}
    result: dict[str, str] = {}
    for pair in params_str.split(","):
        pair = pair.strip()
        if "=" in pair:
            k, v = pair.split("=", 1)
            result[k.strip()] = v.strip()
    return result


def resolve_variables(text: str, context: dict[str, dict[str, str]]) -> str:
    """Replace {{namespace.key}} or {{namespace.key(params)}} placeholders with values from context.

    Context structure: {"system": {"date": "2025-01-01"}, "user": {"name": "Alice"}, ...}
    Parameters in the placeholder are ignored during resolution (they are used
    upstream when building the context). Unknown variables are left as-is.
    """

    def _replace(match: re.Match) -> str:
        namespace = match.group(1)
        key = match.group(2)
        ns = context.get(namespace)
        if ns is None:
            return match.group(0)
        return str(ns.get(key, match.group(0)))

    return _VAR_PATTERN.sub(_replace, text)


def extract_variables(text: str) -> list[tuple[str, str]]:
    """Return all (namespace, key) pairs found in text."""
    return [(m.group(1), m.group(2)) for m in _VAR_PATTERN.finditer(text)]


def extract_variables_with_params(text: str) -> list[tuple[str, str, dict[str, str]]]:
    """Return all (namespace, key, params) tuples found in text.

    Params are parsed from the optional ``(k=v,k2=v2)`` suffix.
    """
    results: list[tuple[str, str, dict[str, str]]] = []
    for m in _VAR_PATTERN.finditer(text):
        params = _parse_params(m.group(3))
        results.append((m.group(1), m.group(2), params))
    return results


# ---------------------------------------------------------------------------
# Rendered block dataclass
# ---------------------------------------------------------------------------

@dataclass
class RenderedBlock:
    block_id: uuid.UUID
    role: str
    title: str
    content: str
    priority: int
    order_no: int
    trimmed: bool = False


# ---------------------------------------------------------------------------
# Token estimation (simple char-based, ~4 chars per token)
# ---------------------------------------------------------------------------

def estimate_tokens(text: str) -> int:
    """Rough token estimate: ~4 characters per token for mixed CJK/Latin."""
    return max(1, len(text) // 4)


# ---------------------------------------------------------------------------
# Prompt assembler (9.4) + Token budget trimmer (9.5)
# ---------------------------------------------------------------------------

def assemble_prompt(
    blocks: list[PromptBlock],
    context: dict[str, dict[str, str]] | None = None,
    max_tokens: int | None = None,
) -> list[RenderedBlock]:
    """Assemble enabled blocks into rendered prompt, applying variable resolution and token trimming.

    Steps:
    1. Filter to enabled blocks only.
    2. Sort by order_no.
    3. Resolve variables in content.
    4. If max_tokens set, trim from lowest priority blocks first.
    """
    context = context or {}

    # Step 1 + 2: filter enabled, sort by order_no
    enabled = sorted(
        [b for b in blocks if b.enabled],
        key=lambda b: b.order_no,
    )

    # Step 3: resolve variables
    rendered = [
        RenderedBlock(
            block_id=b.id,
            role=b.role,
            title=b.title,
            content=resolve_variables(b.content, context),
            priority=b.priority,
            order_no=b.order_no,
        )
        for b in enabled
    ]

    # Step 4: token budget trimming
    if max_tokens is not None and max_tokens > 0:
        rendered = trim_to_budget(rendered, max_tokens)

    return rendered


def trim_to_budget(
    blocks: list[RenderedBlock],
    max_tokens: int,
) -> list[RenderedBlock]:
    """Drop blocks from lowest priority first until total fits within budget."""
    total = sum(estimate_tokens(b.content) for b in blocks)
    if total <= max_tokens:
        return blocks

    # Sort by priority ascending (lowest = least important = trimmed first)
    by_priority = sorted(enumerate(blocks), key=lambda x: x[1].priority)

    removed_indices: set[int] = set()
    for idx, block in by_priority:
        if total <= max_tokens:
            break
        total -= estimate_tokens(block.content)
        removed_indices.add(idx)
        block.trimmed = True

    # Return blocks in original order, excluding trimmed ones
    return [b for i, b in enumerate(blocks) if i not in removed_indices]


# ---------------------------------------------------------------------------
# High-level helpers for chat integration
# ---------------------------------------------------------------------------

# Mapping from scope to AICharacter FK column name
_SCOPE_FK_MAP: dict[str, str] = {
    "chat": "prompt_template_id",
    "diary": "diary_template_id",
    "moment": "moment_template_id",
}

_SCOPE_SCHEME_FK_MAP: dict[str, str] = {
    "chat": "chat_scheme_id",
    "diary": "diary_scheme_id",
    "moment": "moment_scheme_id",
}


async def _load_bound_scheme(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID | None,
    scope: str,
) -> PromptScheme | None:
    scheme_fk = _SCOPE_SCHEME_FK_MAP.get(scope)
    if not character_id or not scheme_fk:
        return None

    char_result = await db.execute(
        select(getattr(AICharacter, scheme_fk)).where(
            AICharacter.id == character_id,
            AICharacter.user_id == user_id,
        )
    )
    scheme_id = char_result.scalar_one_or_none()
    if not scheme_id:
        return None

    scheme_result = await db.execute(
        select(PromptScheme).where(
            PromptScheme.id == scheme_id,
            PromptScheme.user_id == user_id,
            PromptScheme.scope == scope,
        )
    )
    return scheme_result.scalar_one_or_none()


async def load_bound_template_blocks(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID | None,
    scope: str = "chat",
) -> list[PromptBlock]:
    """Load blocks from the template bound to a character via FK for a given scope."""
    scheme = await _load_bound_scheme(db, user_id, character_id, scope)
    if scheme and scheme.template_id:
        return await _load_blocks(db, scheme.template_id)

    fk_attr = _SCOPE_FK_MAP.get(scope)
    if character_id and fk_attr:
        char_result = await db.execute(
            select(getattr(AICharacter, fk_attr)).where(
                AICharacter.id == character_id,
                AICharacter.user_id == user_id,
            )
        )
        bound_template_id = char_result.scalar_one_or_none()
        if bound_template_id:
            return await _load_blocks(db, bound_template_id)

    return []


async def _load_blocks(db: AsyncSession, template_id: uuid.UUID) -> list[PromptBlock]:
    result = await db.execute(
        select(PromptBlock)
        .where(PromptBlock.template_id == template_id)
        .order_by(PromptBlock.order_no)
    )
    return list(result.scalars().all())


def rendered_blocks_to_text(blocks: list[RenderedBlock]) -> str:
    """Concatenate rendered blocks into a single system prompt string."""
    parts = [b.content for b in blocks if b.role == "system"]
    return "\n\n".join(parts) if parts else ""


async def load_template_config(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID | None,
    scope: str = "chat",
) -> dict:
    """Load model parameters from the template bound to a character for a given scope.

    Returns a dict with: model_preset_id, temperature, top_p, max_tokens,
    reasoning_effort, enable_thinking. Empty dict if no template is bound.
    """
    scheme = await _load_bound_scheme(db, user_id, character_id, scope)
    if scheme:
        preset_id = scheme.model_preset_id
        # Fall back to linked template's model_preset_id when scheme's is null
        if not preset_id and scheme.template_id:
            tmpl_result = await db.execute(
                select(PromptTemplate.model_preset_id).where(
                    PromptTemplate.id == scheme.template_id
                )
            )
            preset_id = tmpl_result.scalar_one_or_none()

        return {
            "model_preset_id": preset_id,
            "temperature": scheme.temperature,
            "top_p": scheme.top_p,
            "max_tokens": scheme.max_tokens,
            "reasoning_effort": scheme.reasoning_effort,
            "enable_thinking": scheme.enable_thinking,
            "template_id": scheme.template_id,
            "scheme_id": scheme.id,
        }

    fk_attr = _SCOPE_FK_MAP.get(scope)
    if not character_id or not fk_attr:
        return {}

    char_result = await db.execute(
        select(getattr(AICharacter, fk_attr)).where(
            AICharacter.id == character_id,
            AICharacter.user_id == user_id,
        )
    )
    bound_template_id = char_result.scalar_one_or_none()
    if not bound_template_id:
        return {}

    tmpl_result = await db.execute(
        select(PromptTemplate).where(PromptTemplate.id == bound_template_id)
    )
    tmpl = tmpl_result.scalar_one_or_none()
    if not tmpl:
        return {}

    return {
        "model_preset_id": tmpl.model_preset_id,
        "temperature": tmpl.temperature,
        "top_p": tmpl.top_p,
        "max_tokens": tmpl.max_tokens,
        "reasoning_effort": tmpl.reasoning_effort,
        "enable_thinking": tmpl.enable_thinking,
    }
