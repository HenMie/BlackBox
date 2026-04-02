"""Default prompt template management: auto-create, self-heal, immutability guard.

Mirrors the TableFillScheme default scheme pattern:
- JSON config file as Single Source of Truth
- Auto-create missing defaults on list
- Self-heal drifted blocks on get (detail view)
- ValueError guard for immutable defaults
"""
from __future__ import annotations

import hashlib
import json
import logging
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.prompt import PromptBlock, PromptTemplate
from app.models.prompt_scheme import PromptScheme
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    get_candidate_prompt_default_scaffolding,
    rust_candidate_write_enabled,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Module-level config loading
# ---------------------------------------------------------------------------

DEFAULT_CONFIG_PATH = Path(__file__).with_name("prompt_template_defaults.json")


def _load_default_config() -> list[dict]:
    """Load default template definitions from the JSON config file."""
    with open(DEFAULT_CONFIG_PATH, encoding="utf-8") as f:
        data = json.load(f)
    templates = data["templates"]
    for tpl in templates:
        if not tpl.get("scope") or not tpl.get("name") or not tpl.get("blocks"):
            raise ValueError(f"Invalid default template config: {tpl.get('scope')}")
    return templates


def _compute_blocks_hash(blocks: list[dict]) -> str:
    """Compute a deterministic SHA-256 hash over the block definitions."""
    normalized = [
        {
            "role": b["role"],
            "title": b["title"],
            "content": b["content"],
            "enabled": b["enabled"],
            "order_no": b["order_no"],
            "priority": b.get("priority", 0),
        }
        for b in sorted(blocks, key=lambda x: x["order_no"])
    ]
    return hashlib.sha256(
        json.dumps(normalized, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


DEFAULT_PROMPT_TEMPLATE_CONFIG: list[dict] = _load_default_config()

# Pre-computed blocks hash per scope (used for self-heal comparison)
DEFAULT_BLOCKS_HASH: dict[str, str] = {
    cfg["scope"]: _compute_blocks_hash(cfg["blocks"])
    for cfg in DEFAULT_PROMPT_TEMPLATE_CONFIG
}


def _format_decimal(value: float) -> str:
    return format(value, "g")


def _prompt_default_scaffolding_payload() -> dict[str, list[dict]]:
    return {
        "templates": [
            {
                "scope": config["scope"],
                "name": config["name"],
                "temperature": _format_decimal(config.get("temperature", 0.7)),
                "top_p": _format_decimal(config.get("top_p", 1.0)),
                "max_tokens": config.get("max_tokens", 65535),
                "block_count": len(config["blocks"]),
                "block_titles": [block["title"] for block in config["blocks"]],
                "blocks_hash": DEFAULT_BLOCKS_HASH[config["scope"]],
            }
            for config in DEFAULT_PROMPT_TEMPLATE_CONFIG
        ],
        "schemes": [
            {
                "scope": config["scope"],
                "name": _DEFAULT_SCHEME_NAMES[config["scope"]],
                "template_scope": config["scope"],
                "template_name": config["name"],
                "template_blocks_hash": DEFAULT_BLOCKS_HASH[config["scope"]],
            }
            for config in DEFAULT_PROMPT_TEMPLATE_CONFIG
        ],
    }


async def _assert_prompt_default_scaffolding_contracts() -> None:
    if not rust_candidate_write_enabled():
        return

    body = await get_candidate_prompt_default_scaffolding()
    if body != _prompt_default_scaffolding_payload():
        raise CandidateWriteClientError(
            "Rust prompt default scaffolding endpoint returned mismatched contracts",
            body=body,
        )


# ---------------------------------------------------------------------------
# Auto-create: ensure defaults exist (called from list_templates)
# ---------------------------------------------------------------------------

async def ensure_default_prompt_templates(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> bool:
    """Ensure each scope has exactly one is_default=True template.

    Only checks existence and creates missing defaults.
    Does NOT perform blocks-level self-heal (that happens in get_template).
    """
    await _assert_prompt_default_scaffolding_contracts()

    result = await db.execute(
        select(PromptTemplate.scope)
        .where(
            PromptTemplate.user_id == user_id,
            PromptTemplate.is_default == True,  # noqa: E712
        )
    )
    existing_scopes = {row[0] for row in result.all()}

    created = False
    for cfg in DEFAULT_PROMPT_TEMPLATE_CONFIG:
        if cfg["scope"] in existing_scopes:
            continue

        template = PromptTemplate(
            user_id=user_id,
            name=cfg["name"],
            scope=cfg["scope"],
            temperature=cfg.get("temperature", 0.7),
            top_p=cfg.get("top_p", 1.0),
            max_tokens=cfg.get("max_tokens", 65535),
            is_default=True,
        )
        db.add(template)
        await db.flush()

        for block_cfg in cfg["blocks"]:
            db.add(PromptBlock(
                template_id=template.id,
                role=block_cfg["role"],
                title=block_cfg["title"],
                content=block_cfg["content"],
                enabled=block_cfg["enabled"],
                order_no=block_cfg["order_no"],
                priority=block_cfg.get("priority", 0),
            ))
        created = True

    if created:
        try:
            await db.commit()
        except IntegrityError:
            # Concurrent request already created the defaults; safe to ignore.
            await db.rollback()
    return created


# ---------------------------------------------------------------------------
# Self-heal: repair drifted blocks (called from get_template)
# ---------------------------------------------------------------------------

async def patch_default_template_blocks(
    db: AsyncSession,
    template: PromptTemplate,
) -> bool:
    """Compare a default template's blocks against JSON config; rebuild if drifted.

    Only operates on is_default=True templates. Returns True if blocks were repaired.
    """
    await _assert_prompt_default_scaffolding_contracts()

    if not template.is_default:
        return False

    cfg = next(
        (c for c in DEFAULT_PROMPT_TEMPLATE_CONFIG if c["scope"] == template.scope),
        None,
    )
    if cfg is None:
        return False

    # Compute current blocks hash
    current_blocks = sorted(template.blocks, key=lambda b: b.order_no)
    current_data = [
        {
            "role": b.role,
            "title": b.title,
            "content": b.content,
            "enabled": b.enabled,
            "order_no": b.order_no,
            "priority": b.priority,
        }
        for b in current_blocks
    ]
    current_hash = hashlib.sha256(
        json.dumps(current_data, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()

    expected_hash = DEFAULT_BLOCKS_HASH[template.scope]
    if current_hash == expected_hash:
        return False  # Blocks match, no repair needed

    # Drift detected: delete old blocks, rebuild from config
    for block in current_blocks:
        await db.delete(block)
    await db.flush()

    for block_cfg in cfg["blocks"]:
        db.add(PromptBlock(
            template_id=template.id,
            role=block_cfg["role"],
            title=block_cfg["title"],
            content=block_cfg["content"],
            enabled=block_cfg["enabled"],
            order_no=block_cfg["order_no"],
            priority=block_cfg.get("priority", 0),
        ))

    # Only repair blocks; preserve user-customized model config
    # (model_preset_id, temperature, top_p, max_tokens, etc.)
    template.name = cfg["name"]

    await db.commit()
    await db.refresh(template)
    return True


# ---------------------------------------------------------------------------
# Immutability guard (called from router layer)
# ---------------------------------------------------------------------------

def check_template_not_default(template: PromptTemplate) -> None:
    """Raise ValueError if the template is a default (immutable) template.

    Router layer catches this and returns HTTP 403.
    """
    if template.is_default:
        raise ValueError("Cannot modify default template")


# ---------------------------------------------------------------------------
# Default Prompt Schemes: auto-create (called from list_prompt_schemes)
# ---------------------------------------------------------------------------

# Scheme name map per scope
_DEFAULT_SCHEME_NAMES: dict[str, str] = {
    cfg["scope"]: cfg["name"].replace("模板", "方案")
    for cfg in DEFAULT_PROMPT_TEMPLATE_CONFIG
}


async def ensure_default_prompt_schemes(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> bool:
    """Ensure each scope has exactly one is_default=True prompt scheme.

    Creates missing default schemes linked to the default template for that scope.
    Requires that ensure_default_prompt_templates has already been called.
    """
    await _assert_prompt_default_scaffolding_contracts()

    result = await db.execute(
        select(PromptScheme.scope)
        .where(
            PromptScheme.user_id == user_id,
            PromptScheme.is_default == True,  # noqa: E712
        )
    )
    existing_scopes = {row[0] for row in result.all()}

    # Find default templates per scope (needed for linking)
    tpl_result = await db.execute(
        select(PromptTemplate.id, PromptTemplate.scope)
        .where(
            PromptTemplate.user_id == user_id,
            PromptTemplate.is_default == True,  # noqa: E712
        )
    )
    default_templates = {row[1]: row[0] for row in tpl_result.all()}

    created = False
    for cfg in DEFAULT_PROMPT_TEMPLATE_CONFIG:
        scope = cfg["scope"]
        if scope in existing_scopes:
            continue

        scheme = PromptScheme(
            user_id=user_id,
            name=_DEFAULT_SCHEME_NAMES.get(scope, f"默认{scope}方案"),
            scope=scope,
            template_id=default_templates.get(scope),
            temperature=cfg.get("temperature", 0.7),
            top_p=cfg.get("top_p", 1.0),
            max_tokens=cfg.get("max_tokens", 65535),
            is_default=True,
        )
        db.add(scheme)
        created = True

    if created:
        try:
            await db.commit()
        except IntegrityError:
            # Concurrent request already created the defaults; safe to ignore.
            await db.rollback()
    return created


def check_scheme_not_default(scheme: PromptScheme) -> None:
    """Raise ValueError if the scheme is a default (immutable) scheme.

    Router layer catches this and returns HTTP 403.
    """
    if scheme.is_default:
        raise ValueError("Cannot modify default scheme")
