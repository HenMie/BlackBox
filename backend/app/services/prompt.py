"""Prompt template engine: variable resolver and assembler."""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_character import AICharacter
from app.models.prompt import PromptBlock, PromptTemplate
from app.models.prompt_scheme import PromptScheme
from app.exceptions import ValidationError
from app.services.llm.base import LLMMessage


# ---------------------------------------------------------------------------
# Variable resolver (9.3)
# ---------------------------------------------------------------------------

# Supported namespaces: system, api, memory, chat, user, custom
_VAR_PATTERN = re.compile(r"\{\{(\w+)\.(\w+)(?:\(([^)]*)\))?\}\}")

# Immediate-removal variables: fail fast with replacement guidance
_DEPRECATED_VARIABLE_REPLACEMENTS: dict[str, str] = {
    "memory.summary": "memory.structured_hits",
    "rag.context": "memory.chat_hits",
}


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


def _resolve_placeholder_value(
    namespace: str,
    key: str,
    raw_text: str,
    context: dict[str, dict[str, str]],
) -> tuple[str, bool, str | None]:
    full_key = f"{namespace}.{key}"
    if full_key in _DEPRECATED_VARIABLE_REPLACEMENTS:
        replacement = _DEPRECATED_VARIABLE_REPLACEMENTS[full_key]
        raise ValueError(
            f"Deprecated template variable '{{{{{full_key}}}}}' is no longer supported. "
            f"Use '{{{{{replacement}}}}}' instead."
        )

    ns = context.get(namespace)
    if ns is None or key not in ns:
        return raw_text, False, full_key
    return str(ns[key]), True, full_key


def resolve_variables(text: str, context: dict[str, dict[str, str]]) -> str:
    """Replace {{namespace.key}} or {{namespace.key(params)}} placeholders with values from context.

    Context structure: {"system": {"date": "2025-01-01"}, "user": {"name": "Alice"}, ...}
    Parameters in the placeholder are ignored during resolution (they are used
    upstream when building the context). Unknown variables are left as-is.
    """

    def _replace(match: re.Match) -> str:
        value, _, _ = _resolve_placeholder_value(
            namespace=match.group(1),
            key=match.group(2),
            raw_text=match.group(0),
            context=context,
        )
        return value

    return _VAR_PATTERN.sub(_replace, text)


def resolve_variables_with_segments(
    text: str,
    context: dict[str, dict[str, str]],
) -> tuple[str, list[RenderedSegment]]:
    segments: list[RenderedSegment] = []
    cursor = 0

    for match in _VAR_PATTERN.finditer(text):
        if match.start() > cursor:
            segments.append(RenderedSegment(text=text[cursor:match.start()], kind="text"))

        value, is_resolved, full_key = _resolve_placeholder_value(
            namespace=match.group(1),
            key=match.group(2),
            raw_text=match.group(0),
            context=context,
        )
        if is_resolved:
            segments.append(
                RenderedSegment(
                    text=value,
                    kind="resolved_variable",
                    full_key=full_key,
                )
            )
        else:
            segments.append(
                RenderedSegment(
                    text=value,
                    kind="unresolved_variable",
                    full_key=full_key,
                )
            )
        cursor = match.end()

    if cursor < len(text):
        segments.append(RenderedSegment(text=text[cursor:], kind="text"))

    return "".join(segment.text for segment in segments), segments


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
class RenderedSegment:
    text: str
    kind: str
    full_key: str | None = None


@dataclass
class RenderedBlock:
    block_id: uuid.UUID
    role: str
    title: str
    content: str
    order_no: int
    segments: list[RenderedSegment] | None = None


# ---------------------------------------------------------------------------
# Prompt assembler (9.4)
# ---------------------------------------------------------------------------

def assemble_prompt(
    blocks: list[PromptBlock],
    context: dict[str, dict[str, str]] | None = None,
) -> list[RenderedBlock]:
    """Assemble enabled blocks into rendered prompt, applying variable resolution.

    Steps:
    1. Filter to enabled blocks only.
    2. Sort by order_no.
    3. Resolve variables in content.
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
            order_no=b.order_no,
        )
        for b in enabled
    ]

    return rendered


def assemble_prompt_with_segments(
    blocks: list[PromptBlock],
    context: dict[str, dict[str, str]] | None = None,
) -> list[RenderedBlock]:
    context = context or {}
    enabled = sorted([b for b in blocks if b.enabled], key=lambda b: b.order_no)

    rendered: list[RenderedBlock] = []
    for block in enabled:
        content, segments = resolve_variables_with_segments(block.content, context)
        rendered.append(
            RenderedBlock(
                block_id=block.id,
                role=block.role,
                title=block.title,
                content=content,
                order_no=block.order_no,
                segments=segments,
            )
        )
    return rendered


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
    scheme = scheme_result.scalar_one_or_none()
    if not scheme:
        raise ValidationError(f"Invalid {scope} prompt scheme")
    return scheme


async def _load_owned_template(
    db: AsyncSession,
    user_id: uuid.UUID,
    template_id: uuid.UUID,
    scope: str,
) -> PromptTemplate:
    result = await db.execute(
        select(PromptTemplate).where(
            PromptTemplate.id == template_id,
            PromptTemplate.user_id == user_id,
            PromptTemplate.scope == scope,
        )
    )
    template = result.scalar_one_or_none()
    if not template:
        raise ValidationError(f"Invalid {scope} prompt template")
    return template


async def load_bound_template_blocks(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID | None,
    scope: str = "chat",
) -> list[PromptBlock]:
    """Load blocks from the template bound to a character via FK for a given scope."""
    scheme = await _load_bound_scheme(db, user_id, character_id, scope)
    if scheme and scheme.template_id:
        template = await _load_owned_template(
            db, user_id, scheme.template_id, scope
        )
        return await _load_blocks(db, template.id)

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
            template = await _load_owned_template(
                db, user_id, bound_template_id, scope
            )
            return await _load_blocks(db, template.id)

    return []


async def _load_blocks(db: AsyncSession, template_id: uuid.UUID) -> list[PromptBlock]:
    result = await db.execute(
        select(PromptBlock)
        .where(PromptBlock.template_id == template_id)
        .order_by(PromptBlock.order_no)
    )
    return list(result.scalars().all())


def collect_template_params(blocks: list[PromptBlock]) -> dict[str, dict[str, str]]:
    """Extract all variable parameters from template blocks.

    Returns a ``{full_key: {param: value}}`` mapping.
    When the same variable appears more than once, later parameter values
    override earlier ones.
    """
    combined_text = "\n".join(b.content for b in blocks if b.enabled)
    result: dict[str, dict[str, str]] = {}
    for ns, key, params in extract_variables_with_params(combined_text):
        full_key = f"{ns}.{key}"
        if params:
            result[full_key] = {**result.get(full_key, {}), **params}
    return result


def get_int_param(
    params: dict[str, dict[str, str]],
    full_key: str,
    param_name: str,
    default: int,
    *,
    min_val: int | None = None,
    max_val: int | None = None,
) -> int:
    """Safely read an integer parameter from the collected params mapping.

    Falls back to *default* when the key is missing or the value is not a
    valid integer.  Optional *min_val* / *max_val* clamp the result.
    """
    raw = params.get(full_key, {}).get(param_name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except (ValueError, TypeError):
        return default
    if min_val is not None and value < min_val:
        value = min_val
    if max_val is not None and value > max_val:
        value = max_val
    return value


def rendered_blocks_to_text(blocks: list[RenderedBlock]) -> str:
    """Concatenate rendered blocks into a single system prompt string."""
    parts = [b.content for b in blocks if b.role == "system"]
    return "\n\n".join(parts) if parts else ""


def rendered_blocks_to_messages(blocks: list[RenderedBlock]) -> list[LLMMessage]:
    """Convert rendered blocks to LLM messages in template order.

    Only ``system`` / ``user`` / ``assistant`` roles are supported.
    Empty or whitespace-only block contents are ignored.
    """
    valid_roles = {"system", "user", "assistant"}
    messages: list[LLMMessage] = []
    for block in sorted(blocks, key=lambda b: b.order_no):
        role = (block.role or "").strip().lower()
        if role not in valid_roles:
            continue
        content = (block.content or "").strip()
        if not content:
            continue
        messages.append(LLMMessage(role=role, content=content))
    return messages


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
        template = None
        if scheme.template_id:
            template = await _load_owned_template(
                db, user_id, scheme.template_id, scope
            )
        preset_id = scheme.model_preset_id
        if not preset_id and template:
            preset_id = template.model_preset_id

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

    tmpl = await _load_owned_template(db, user_id, bound_template_id, scope)

    return {
        "model_preset_id": tmpl.model_preset_id,
        "temperature": tmpl.temperature,
        "top_p": tmpl.top_p,
        "max_tokens": tmpl.max_tokens,
        "reasoning_effort": tmpl.reasoning_effort,
        "enable_thinking": tmpl.enable_thinking,
    }
