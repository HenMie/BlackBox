from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import re
from typing import Any
import uuid

from sqlalchemy import func, select, tuple_
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import NotFoundError
from app.models.ai_character import AICharacter
from app.models.conversation import Conversation, Message
from app.models.table_fill_scheme import TableFillScheme, TableFillSchemeBlock
from app.models.auto_fill_config import AutoFillConfig
from app.schemas.table_fill import (
    InstructionResult,
    TableFillApplyResult,
    TableFillInstruction,
    TableFillResponse,
)
from app.services.llm.base import LLMMessage
from app.services.llm.gateway import ModelPolicy
from app.services.message_branch import (
    effective_active_message_ids_query,
    effective_character_message_ids_query,
)
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    apply_candidate_memory_table_fill_embeddings,
    apply_candidate_memory_table_fill_instructions,
    generate_candidate_text,
    materialize_candidate_character_not_found_detail,
    materialize_candidate_memory_table_fill_scheme_not_found_detail,
    parse_candidate_memory_table_fill_response,
    rust_candidate_write_enabled,
)
from app.services.token_usage_runtime import safe_record_usage
from app.services.memory import (
    BUILTIN_TABLE_NAMES,
    VALID_TABLE_NAMES,
    TABLE_TYPED_FIELDS,
    VECTORIZED_TABLES,
    _write_audit_log,
    create_record,
    delete_record,
    get_model_class,
    get_record,
    get_valid_table_names,
    is_builtin_table,
    list_records,
    user_update_record,
)

from app.constants import DEFAULT_SCHEME_TEMPERATURE
from app.services.table_scheme import (
    ensure_default_scheme,
    get_table_scheme as get_table_scheme_record,
)
from app.services.user_profile import load_user_profile_context

logger = logging.getLogger(__name__)
DEFAULT_TABLE_FILL_SCHEME_NAME = "默认填表方案"
DEFAULT_TABLE_FILL_MAX_TOKENS = 4096
DEFAULT_TABLE_FILL_SCHEME_NAME_MAP = {
    "zh": "默认填表方案",
    "zh-CN": "默认填表方案",
    "en": "Default Scheme",
}

DEFAULT_TABLE_FILL_CONFIG_PATH = Path(__file__).with_name("table_fill_default_scheme.json")


def _validate_character_http_error_detail(
    payload: dict[str, object],
    *,
    error_message: str,
) -> str:
    status_code = payload.get("status_code")
    detail = payload.get("detail")
    if not isinstance(status_code, int) or not isinstance(detail, str):
        raise CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        )
    return detail


async def _materialize_character_not_found_detail() -> str:
    payload = await materialize_candidate_character_not_found_detail()
    return _validate_character_http_error_detail(
        payload,
        error_message="Rust character not-found response validation failed",
    )


async def _materialize_table_fill_scheme_not_found_detail() -> str:
    payload = await materialize_candidate_memory_table_fill_scheme_not_found_detail()
    return _validate_character_http_error_detail(
        payload,
        error_message="Rust table-fill scheme not-found response validation failed",
    )


def _normalize_default_block(block: dict, index: int) -> dict:
    required_keys = ("role", "title", "content")
    missing_keys = [key for key in required_keys if key not in block]
    if missing_keys:
        raise RuntimeError(
            f"Invalid default table-fill block at index {index}, missing keys: {', '.join(missing_keys)}"
        )

    return {
        "role": str(block["role"]),
        "title": str(block["title"]),
        "content": str(block["content"]),
        "enabled": bool(block.get("enabled", True)),
        "order_no": int(block.get("order_no", index)),
    }


def _load_default_table_fill_defaults() -> tuple[str, list[dict]]:
    """从独立配置文件加载默认填表模板与块定义。"""
    try:
        payload = json.loads(DEFAULT_TABLE_FILL_CONFIG_PATH.read_text(encoding="utf-8"))
    except OSError as exc:
        raise RuntimeError(
            f"Missing table-fill default config: {DEFAULT_TABLE_FILL_CONFIG_PATH}"
        ) from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Invalid JSON in table-fill default config: {DEFAULT_TABLE_FILL_CONFIG_PATH}"
        ) from exc

    prompt_template = payload.get("prompt_template")
    raw_blocks = payload.get("blocks")

    if not isinstance(prompt_template, str) or not prompt_template.strip():
        raise RuntimeError(
            f"Invalid prompt_template in table-fill default config: {DEFAULT_TABLE_FILL_CONFIG_PATH}"
        )

    if not isinstance(raw_blocks, list) or not raw_blocks:
        raise RuntimeError(
            f"Invalid blocks in table-fill default config: {DEFAULT_TABLE_FILL_CONFIG_PATH}"
        )

    blocks: list[dict] = []
    for index, raw_block in enumerate(raw_blocks):
        if not isinstance(raw_block, dict):
            raise RuntimeError(
                f"Invalid block type at index {index} in {DEFAULT_TABLE_FILL_CONFIG_PATH}"
            )
        blocks.append(_normalize_default_block(raw_block, index))

    return prompt_template.strip(), blocks


DEFAULT_TABLE_FILL_PROMPT_TEMPLATE, DEFAULT_TABLE_FILL_BLOCKS = _load_default_table_fill_defaults()


# ---------------------------------------------------------------------------
# Record serialization
# ---------------------------------------------------------------------------

def _serialize_record(record, column_defs: list[dict] | None = None) -> dict:
    """Serialize a memory record to a dict for prompt context.

    When *column_defs* (from a TableScheme) are available, use typed_field
    mappings to pull ORM attributes.  Otherwise fall back to a static list
    of known attributes for builtin tables.
    """
    data: dict = {
        "id": str(record.id),
        "version": record.version,
        "content": record.content or {},
    }
    if column_defs:
        for col in column_defs:
            tf = col.get("typed_field")
            if tf:
                val = getattr(record, tf, None)
                if val is not None:
                    data[tf] = str(val) if hasattr(val, "isoformat") else val
    else:
        # Fallback: iterate known builtin typed fields
        for attr in ("name", "relationship", "description", "recent_dynamics",
                     "title", "status", "summary", "source_date",
                     "event_date", "recent_life_track"):
            val = getattr(record, attr, None)
            if val is not None:
                data[attr] = str(val) if hasattr(val, "isoformat") else val
    return data


def _resolve_default_scheme_name(locale: str | None) -> str:
    if not locale:
        return DEFAULT_TABLE_FILL_SCHEME_NAME
    normalized = locale.strip()
    if not normalized:
        return DEFAULT_TABLE_FILL_SCHEME_NAME
    if normalized in DEFAULT_TABLE_FILL_SCHEME_NAME_MAP:
        return DEFAULT_TABLE_FILL_SCHEME_NAME_MAP[normalized]
    lang = normalized.split("-", 1)[0]
    return DEFAULT_TABLE_FILL_SCHEME_NAME_MAP.get(lang, DEFAULT_TABLE_FILL_SCHEME_NAME)


# --- Scheme CRUD ---


async def ensure_default_fill_scheme(
    db: AsyncSession,
    user_id: uuid.UUID,
    locale: str | None = None,
) -> TableFillScheme:
    """Ensure the default fill scheme exists for the user. Idempotent."""
    schemes = await _fetch_table_fill_schemes(db, user_id)
    default = next((s for s in schemes if s.is_default), None)
    if default:
        return default
    return await create_table_fill_scheme(
        db,
        user_id,
        _resolve_default_scheme_name(locale),
        "",
        temperature=DEFAULT_SCHEME_TEMPERATURE,
        blocks_data=DEFAULT_TABLE_FILL_BLOCKS,
        is_default=True,
    )


async def list_table_fill_schemes(
    db: AsyncSession,
    user_id: uuid.UUID,
    locale: str | None = None,
) -> list[TableFillScheme]:
    schemes = await _fetch_table_fill_schemes(db, user_id)

    if not any(s.is_default for s in schemes):
        await create_table_fill_scheme(
            db,
            user_id,
            _resolve_default_scheme_name(locale),
            "",
            temperature=DEFAULT_SCHEME_TEMPERATURE,
            blocks_data=DEFAULT_TABLE_FILL_BLOCKS,
            is_default=True,
        )
        schemes = await _fetch_table_fill_schemes(db, user_id)

    patched = await _patch_legacy_default_scheme_blocks(db, schemes)
    if patched:
        schemes = await _fetch_table_fill_schemes(db, user_id)

    return schemes


async def _fetch_table_fill_schemes(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> list[TableFillScheme]:
    result = await db.execute(
        select(TableFillScheme)
        .where(TableFillScheme.user_id == user_id)
        .order_by(TableFillScheme.created_at)
    )
    return list(result.scalars().all())


async def _patch_legacy_default_scheme_blocks(
    db: AsyncSession,
    schemes: list[TableFillScheme],
) -> bool:
    """确保默认方案内容与参考文件一致，并修复历史数据。"""
    patched = False
    expected_blocks = DEFAULT_TABLE_FILL_BLOCKS

    for scheme in schemes:
        if not scheme.is_default:
            continue

        # Migrate legacy name "默认方案" -> "默认填表方案"
        expected_name = _resolve_default_scheme_name(None)
        if scheme.name != expected_name:
            scheme.name = expected_name
            patched = True

        actual_blocks = [
            {
                "role": block.role,
                "title": block.title,
                "content": block.content,
                "enabled": block.enabled,
                "order_no": block.order_no,
            }
            for block in sorted(scheme.blocks, key=lambda item: item.order_no)
        ]

        if (scheme.prompt_text or "").strip() == "" and actual_blocks == expected_blocks:
            continue

        for block in list(scheme.blocks):
            await db.delete(block)
        await db.flush()

        for block in expected_blocks:
            db.add(
                TableFillSchemeBlock(
                    scheme_id=scheme.id,
                    role=block["role"],
                    title=block["title"],
                    content=block["content"],
                    enabled=block["enabled"],
                    order_no=block["order_no"],
                )
            )

        scheme.prompt_text = ""
        patched = True

    if patched:
        await db.commit()
    return patched


async def get_table_fill_scheme(
    db: AsyncSession,
    user_id: uuid.UUID,
    scheme_id: uuid.UUID,
) -> TableFillScheme | None:
    result = await db.execute(
        select(TableFillScheme).where(
            TableFillScheme.id == scheme_id,
            TableFillScheme.user_id == user_id,
        )
    )
    return result.scalar_one_or_none()


async def create_table_fill_scheme(
    db: AsyncSession,
    user_id: uuid.UUID,
    name: str,
    prompt_text: str,
    temperature: float = DEFAULT_SCHEME_TEMPERATURE,
    blocks_data: list[dict] | None = None,
    is_default: bool = False,
) -> TableFillScheme:
    if is_default:
        prompt_text = ""
        blocks_data = DEFAULT_TABLE_FILL_BLOCKS

    scheme = TableFillScheme(
        user_id=user_id,
        name=name,
        prompt_text=prompt_text,
        temperature=temperature,
        is_default=is_default,
    )
    db.add(scheme)
    await db.flush()

    if blocks_data:
        for i, bd in enumerate(blocks_data):
            block = TableFillSchemeBlock(
                scheme_id=scheme.id,
                role=bd.get("role", "system"),
                title=bd.get("title", f"Block {i}"),
                content=bd.get("content", ""),
                enabled=bd.get("enabled", True),
                order_no=bd.get("order_no", i),
            )
            db.add(block)
    else:
        block = TableFillSchemeBlock(
            scheme_id=scheme.id,
            role="system",
            title="Main Prompt",
            content=prompt_text,
            enabled=True,
            order_no=0,
        )
        db.add(block)

    await db.commit()
    await db.refresh(scheme)
    return scheme


async def update_table_fill_scheme(
    db: AsyncSession,
    user_id: uuid.UUID,
    scheme_id: uuid.UUID,
    name: str | None = None,
    prompt_text: str | None = None,
    temperature: float | None = None,
) -> TableFillScheme | None:
    scheme = await get_table_fill_scheme(db, user_id, scheme_id)
    if not scheme:
        return None
    if scheme.is_default and (name is not None or prompt_text is not None):
        raise ValueError("Cannot modify default scheme name or prompt")
    if name is not None:
        scheme.name = name
    if prompt_text is not None:
        scheme.prompt_text = prompt_text
    if temperature is not None:
        scheme.temperature = temperature
    await db.commit()
    await db.refresh(scheme)
    return scheme


async def delete_table_fill_scheme(
    db: AsyncSession,
    user_id: uuid.UUID,
    scheme_id: uuid.UUID,
) -> bool:
    scheme = await get_table_fill_scheme(db, user_id, scheme_id)
    if not scheme:
        return False
    if scheme.is_default:
        raise ValueError("Cannot delete default scheme")
    await db.delete(scheme)
    await db.commit()
    return True


async def duplicate_table_fill_scheme(
    db: AsyncSession,
    user_id: uuid.UUID,
    scheme_id: uuid.UUID,
) -> TableFillScheme | None:
    source = await get_table_fill_scheme(db, user_id, scheme_id)
    if not source:
        return None

    duplicate = TableFillScheme(
        user_id=user_id,
        name=f"{source.name} (副本)",
        prompt_text=source.prompt_text,
        temperature=source.temperature,
    )
    db.add(duplicate)
    await db.flush()

    for src_block in source.blocks:
        dup_block = TableFillSchemeBlock(
            scheme_id=duplicate.id,
            role=src_block.role,
            title=src_block.title,
            content=src_block.content,
            enabled=src_block.enabled,
            order_no=src_block.order_no,
        )
        db.add(dup_block)

    await db.commit()
    await db.refresh(duplicate)
    return duplicate


# --- Block CRUD ---


async def create_block(
    db: AsyncSession,
    user_id: uuid.UUID,
    scheme_id: uuid.UUID,
    role: str,
    title: str,
    content: str,
    enabled: bool = True,
    order_no: int = 0,
) -> TableFillSchemeBlock | None:
    scheme = await get_table_fill_scheme(db, user_id, scheme_id)
    if not scheme:
        return None
    if scheme.is_default:
        raise ValueError("Cannot modify default scheme")

    block = TableFillSchemeBlock(
        scheme_id=scheme_id,
        role=role,
        title=title,
        content=content,
        enabled=enabled,
        order_no=order_no,
    )
    db.add(block)
    await db.commit()
    await db.refresh(block)
    return block


async def update_block(
    db: AsyncSession,
    user_id: uuid.UUID,
    block_id: uuid.UUID,
    **kwargs,
) -> TableFillSchemeBlock | None:
    result = await db.execute(
        select(TableFillSchemeBlock, TableFillScheme.is_default)
        .join(TableFillScheme)
        .where(
            TableFillSchemeBlock.id == block_id,
            TableFillScheme.user_id == user_id,
        )
    )
    row = result.first()
    if not row:
        return None

    block, is_default = row
    if is_default:
        raise ValueError("Cannot modify default scheme")

    for key, value in kwargs.items():
        if value is not None:
            setattr(block, key, value)
    await db.commit()
    await db.refresh(block)
    return block


async def delete_block(
    db: AsyncSession,
    user_id: uuid.UUID,
    block_id: uuid.UUID,
) -> bool:
    result = await db.execute(
        select(TableFillSchemeBlock, TableFillScheme.is_default)
        .join(TableFillScheme)
        .where(
            TableFillSchemeBlock.id == block_id,
            TableFillScheme.user_id == user_id,
        )
    )
    row = result.first()
    if not row:
        return False

    block, is_default = row
    if is_default:
        raise ValueError("Cannot modify default scheme")

    await db.delete(block)
    await db.commit()
    return True


async def reorder_blocks(
    db: AsyncSession,
    user_id: uuid.UUID,
    scheme_id: uuid.UUID,
    block_ids: list[uuid.UUID],
) -> bool:
    scheme = await get_table_fill_scheme(db, user_id, scheme_id)
    if not scheme:
        return False
    if scheme.is_default:
        raise ValueError("Cannot modify default scheme")

    block_map = {b.id: b for b in scheme.blocks}
    for i, bid in enumerate(block_ids):
        block = block_map.get(bid)
        if block:
            block.order_no = i
    await db.commit()
    return True


# ---------------------------------------------------------------------------
# Prompt building — legacy TABLE_SCHEMAS fallback
# ---------------------------------------------------------------------------

TABLE_SCHEMAS = {
    "world_anchor": {
        "type": "single-row",
        "typed_fields": {"recent_life_track": "string - 近期生活轨迹摘要"},
        "content": "JSONB 自由字段 - 存放世界/环境状态的结构化数据",
    },
    "mental_state": {
        "type": "single-row",
        "typed_fields": {},
        "content": "JSONB 自由字段 - 存放角色心理/情绪状态的结构化数据",
    },
    "characters": {
        "type": "multi-row",
        "typed_fields": {
            "name": "string (required) - 人物名称",
            "relationship": "string - 与用户的关系",
            "description": "string - 人物描述",
            "recent_dynamics": "string - 近期动态",
        },
        "content": "JSONB 自由字段 - 额外信息",
    },
    "tasks": {
        "type": "multi-row",
        "typed_fields": {
            "title": "string (required) - 任务标题",
            "status": "string - 任务状态 (pending/in_progress/done)",
        },
        "content": "JSONB 自由字段 - 任务详情",
    },
    "chat_summaries": {
        "type": "multi-row",
        "typed_fields": {
            "summary": "string (required) - 对话摘要内容",
            "source_date": "datetime - 摘要对应的日期",
        },
        "content": "JSONB 自由字段 - 额外元数据",
    },
    "events": {
        "type": "multi-row",
        "typed_fields": {
            "title": "string (required) - 事件标题",
            "event_date": "datetime - 事件日期",
            "description": "string - 事件描述",
        },
        "content": "JSONB 自由字段 - 额外信息",
    },
}


def _build_table_desc(
    table_names: list[str],
    table_scheme_tables: dict | None = None,
) -> str:
    """Build table description for LLM prompt.

    If *table_scheme_tables* is provided (from a TableScheme), use its rich
    column definitions and fill rules.  Otherwise fall back to the legacy
    TABLE_SCHEMAS dict.
    """
    if table_scheme_tables:
        return _build_table_desc_from_scheme(table_names, table_scheme_tables)

    schema_lines = []
    for tn in table_names:
        schema = TABLE_SCHEMAS.get(tn)
        if not schema:
            continue
        schema_lines.append(f"\n### {tn} ({schema['type']})")
        if schema["typed_fields"]:
            schema_lines.append("typed 字段:")
            for fname, fdesc in schema["typed_fields"].items():
                schema_lines.append(f"  - {fname}: {fdesc}")
        schema_lines.append(f"content: {schema['content']}")
    return "\n".join(schema_lines)


def _build_table_desc_from_scheme(
    table_names: list[str],
    scheme_tables: dict,
) -> str:
    """Build rich table description from a TableScheme's tables definition."""
    lines: list[str] = []
    for tn in table_names:
        tdef = scheme_tables.get(tn)
        if not tdef:
            # Fall back to legacy schema for tables not in scheme
            schema = TABLE_SCHEMAS.get(tn)
            if schema:
                lines.append(f"\n### {tn} ({schema['type']})")
                if schema["typed_fields"]:
                    lines.append("typed 字段:")
                    for fname, fdesc in schema["typed_fields"].items():
                        lines.append(f"  - {fname}: {fdesc}")
                lines.append(f"content: {schema['content']}")
            continue

        row_type = "single-row" if tdef.get("single_row") else "multi-row"
        display = tdef.get("display_name", tn)
        lines.append(f"\n### {tn} - {display} ({row_type})")
        if tdef.get("description"):
            lines.append(f"说明: {tdef['description']}")

        # Column definitions
        columns = tdef.get("columns", [])
        if columns:
            lines.append("列定义:")
            for i, col in enumerate(columns):
                name = col.get("name", col.get("key", f"列{i}"))
                key = col.get("key", f"col_{i}")
                desc = col.get("description", "")
                lines.append(f"  - [列{i}] {key} ({name}): {desc}")
                examples = col.get("examples", [])
                if examples:
                    lines.append(f"    示例: {', '.join(str(e) for e in examples)}")

        # Fill rules
        rules = tdef.get("rules", {})
        if rules:
            lines.append("填表规则:")
            for rule_key in ("init", "insert", "update", "delete"):
                rule_text = rules.get(rule_key, "")
                if rule_text:
                    lines.append(f"  - {rule_key}: {rule_text}")

        # Checks
        checks = tdef.get("checks", "")
        if checks:
            lines.append(f"检查: {checks}")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CoAT data formatting
# ---------------------------------------------------------------------------


def _record_to_coat_row(record_data: dict, columns: list[dict]) -> dict:
    """Convert a serialized record to CoAT column-index format: {"0": val, "1": val, ...}"""
    row: dict[str, str] = {}
    content = record_data.get("content", {})
    for i, col in enumerate(columns):
        key = col.get("key", "")
        tf = col.get("typed_field")
        idx = str(i)
        # Try typed_field first (from record top-level), then content JSONB
        if tf and tf in record_data:
            val = record_data[tf]
            row[idx] = str(val) if val is not None else ""
        elif key in content:
            val = content[key]
            row[idx] = str(val) if val is not None else ""
        else:
            row[idx] = ""
    return row


def _build_coat_table_data(
    table_names: list[str],
    memory_data: dict[str, list[dict]],
    scheme_tables: dict,
) -> str:
    """Build CoAT-format <当前表格数据> content for {{table_data}} variable."""
    parts: list[str] = []
    for idx, tn in enumerate(table_names):
        tdef = scheme_tables.get(tn, {})
        display = tdef.get("display_name", tn)
        columns = tdef.get("columns", [])
        rules = tdef.get("rules", {})
        checks = tdef.get("checks", "")

        parts.append(f"[{idx}:{display}]")

        # Column definitions
        if columns:
            for ci, col in enumerate(columns):
                col_key = col.get("key", "")
                col_name = col.get("name", "")
                col_desc = col.get("description", "")
                parts.append(f"  [列{ci}] {col_key} ({col_name}): {col_desc}")

        # Rules
        rule_lines: list[str] = []
        for rk in ("init", "insert", "update", "delete"):
            rv = rules.get(rk, "")
            if rv:
                rule_lines.append(f"  {rk}: {rv}")
        if rule_lines:
            parts.append("填表规则:")
            parts.extend(rule_lines)
        if checks:
            parts.append(f"检查: {checks}")

        # Data rows
        records = memory_data.get(tn, [])
        if not records:
            parts.append("(该表格为空，请进行初始化。)")
        else:
            for ri, rec in enumerate(records):
                row_data = _record_to_coat_row(rec, columns)
                parts.append(f"Row {ri}: {json.dumps(row_data, ensure_ascii=False)}")
        parts.append("")  # blank line separator
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# Magic variable mapping ({{name}} format)
# ---------------------------------------------------------------------------

# Canonical magic variable names used in fill scheme blocks.
MAGIC_VAR_TABLE_DATA = "{{table_data}}"
MAGIC_VAR_CONVERSATION = "{{conversation}}"
MAGIC_VAR_USER_PROFILE = "{{user_profile}}"
MAGIC_VAR_USER_NAME = "{{user_name}}"
MAGIC_VAR_CHARACTER_EXTRA = "{{character_extra}}"
MAGIC_VAR_EXTENSION = "{{extension}}"

# Backward-compatible mapping from legacy $X placeholders to {{name}} vars.
_LEGACY_TO_MAGIC: dict[str, str] = {
    "$0": MAGIC_VAR_TABLE_DATA,
    "$1": MAGIC_VAR_CONVERSATION,
    "$U": MAGIC_VAR_USER_PROFILE,
    "$4": MAGIC_VAR_CHARACTER_EXTRA,
    "$8": MAGIC_VAR_EXTENSION,
}

# Regex matching both new {{name}} format and legacy $X format (single-pass).
_MAGIC_VAR_RE = re.compile(r'\{\{(\w+)\}\}|\$([01U48])')

# Detection regex: checks whether block content uses magic variables (either format).
_MAGIC_DETECT_RE = re.compile(r'\{\{\w+\}\}|\$[0148U](?![a-zA-Z0-9_])')


# ---------------------------------------------------------------------------
# Variable substitution (supports {{name}} magic vars + legacy $X compat)
# ---------------------------------------------------------------------------


def _substitute_vars(
    text: str,
    character_info: dict,
    table_desc: str,
    coat_vars: dict[str, str] | None = None,
) -> str:
    # Magic variable replacement FIRST to avoid conflicting with legacy
    # single-brace placeholders.
    result = text
    if coat_vars:
        # Single-pass replacement to prevent expansion injection:
        # e.g. if {{table_data}} expands to content containing "{{conversation}}",
        # that inner reference must NOT be expanded again.
        # Supports both new {{name}} and legacy $X formats.
        def _replace(m: re.Match) -> str:
            if m.group(1):
                # New {{name}} format
                key = "{{" + m.group(1) + "}}"
                return coat_vars.get(key, m.group(0))
            else:
                # Legacy $X format → map to new key
                legacy_key = "$" + m.group(2)
                new_key = _LEGACY_TO_MAGIC.get(legacy_key)
                if new_key:
                    return coat_vars.get(new_key, m.group(0))
                return m.group(0)
        result = _MAGIC_VAR_RE.sub(_replace, result)

    # Legacy single-brace template variable replacement
    result = (
        result
        .replace("{character_name}", character_info.get("name", "未知"))
        .replace("{table_desc}", table_desc)
    )
    return result


def _build_coat_vars(
    messages: list[dict],
    memory_data: dict[str, list[dict]],
    table_names: list[str],
    character_info: dict,
    table_scheme_tables: dict | None,
    user_context: dict[str, str] | None = None,
) -> dict[str, str]:
    """Build the magic variable mapping for fill scheme blocks."""
    # {{table_data}} — current table data in CoAT format
    coat_table_data = ""
    if table_scheme_tables:
        coat_table_data = _build_coat_table_data(table_names, memory_data, table_scheme_tables)

    # {{conversation}} — recent conversation text
    conversation_parts: list[str] = []
    for msg in messages:
        role = msg.get("role", "unknown")
        content = msg.get("content", "")
        conversation_parts.append(f"[{role}] {content}")
    conversation_text = "\n".join(conversation_parts)

    user_ctx = user_context or {}
    user_name = str(user_ctx.get("username") or "").strip() or "用户"
    user_persona = str(user_ctx.get("persona") or "").strip()
    user_signature = str(user_ctx.get("signature") or "").strip()
    user_birthday = str(user_ctx.get("birthday") or "").strip()
    character_name = str(character_info.get("name") or "").strip() or "角色"

    user_profile_lines = [
        f"当前会话绑定人设用户名：{user_name}",
        f"当前会话绑定角色名：{character_name}",
    ]
    if user_persona:
        user_profile_lines.append(f"人设个性：{user_persona}")
    if user_signature:
        user_profile_lines.append(f"人设签名：{user_signature}")
    if user_birthday:
        user_profile_lines.append(f"人设生日：{user_birthday}")
    user_profile_lines.append(
        f"写作硬规则：涉及双方互动的记忆文本必须使用“{user_name}”与“{character_name}”作为主体，不得使用“User”或“用户”等泛称。"
    )
    user_profile_text = "\n".join(user_profile_lines)

    return {
        MAGIC_VAR_TABLE_DATA: coat_table_data,
        MAGIC_VAR_CONVERSATION: conversation_text,
        MAGIC_VAR_USER_PROFILE: user_profile_text,
        MAGIC_VAR_USER_NAME: user_name,
        MAGIC_VAR_CHARACTER_EXTRA: "",  # reserved
        MAGIC_VAR_EXTENSION: "",  # reserved
    }


# ---------------------------------------------------------------------------
# User context (legacy JSON path)
# ---------------------------------------------------------------------------


def _build_user_context(
    messages: list[dict],
    memory_data: dict[str, list[dict]],
    table_names: list[str],
) -> str:
    user_parts = []
    if messages:
        user_parts.append("## 近期对话记录")
        for msg in messages:
            role = msg.get("role", "unknown")
            content = msg.get("content", "")
            user_parts.append(f"[{role}] {content}")
    user_parts.append("\n## 当前记忆数据")
    for tn in table_names:
        records = memory_data.get(tn, [])
        user_parts.append(f"\n### {tn}")
        if records:
            user_parts.append(json.dumps(records, ensure_ascii=False, indent=2))
        else:
            user_parts.append("(空)")
    user_parts.append("\n请分析以上信息，生成需要执行的记忆表格操作指令。")
    return "\n".join(user_parts)


# ---------------------------------------------------------------------------
# Prompt assembly
# ---------------------------------------------------------------------------


def _build_fill_prompt(
    character_info: dict,
    messages: list[dict],
    memory_data: dict[str, list[dict]],
    table_names: list[str],
    prompt_text: str | None = None,
    blocks: list[TableFillSchemeBlock] | None = None,
    table_scheme_tables: dict | None = None,
    user_context: dict[str, str] | None = None,
) -> list[LLMMessage]:
    """Assemble LLM messages from blocks or legacy prompt_text."""
    table_desc = _build_table_desc(table_names, table_scheme_tables)

    # Block-based path: use enabled blocks sorted by order_no
    enabled_blocks = [b for b in (blocks or []) if b.enabled]
    if enabled_blocks:
        enabled_blocks.sort(key=lambda b: b.order_no)

        # Check if blocks contain magic variable placeholders ({{name}} or legacy $X).
        has_coat_placeholders = any(
            _MAGIC_DETECT_RE.search(b.content)
            for b in enabled_blocks
        )

        if has_coat_placeholders:
            # CoAT path: inject data via placeholders, don't append user_context
            coat_vars = _build_coat_vars(
                messages, memory_data, table_names,
                character_info, table_scheme_tables, user_context=user_context,
            )
            llm_messages: list[LLMMessage] = []
            for block in enabled_blocks:
                content = _substitute_vars(block.content, character_info, table_desc, coat_vars=coat_vars)
                llm_messages.append(LLMMessage(role=block.role, content=content))
            return llm_messages
        else:
            # Normal blocks path: append user_context as final user message
            user_context = _build_user_context(messages, memory_data, table_names)
            llm_messages = []
            for block in enabled_blocks:
                content = _substitute_vars(block.content, character_info, table_desc)
                llm_messages.append(LLMMessage(role=block.role, content=content))
            llm_messages.append(LLMMessage(role="user", content=user_context))
            return llm_messages

    # Legacy single prompt_text path
    user_context = _build_user_context(messages, memory_data, table_names)
    system_content = _substitute_vars(
        prompt_text or DEFAULT_TABLE_FILL_PROMPT_TEMPLATE,
        character_info,
        table_desc,
    )
    return [
        LLMMessage(role="system", content=system_content),
        LLMMessage(role="user", content=user_context),
    ]


def _render_candidate_text_prompt(messages: list[LLMMessage]) -> str:
    """Flatten chat-style prompt messages into one explicit prompt string."""
    rendered_parts: list[str] = []
    for message in messages:
        content = message.content.strip()
        if not content:
            continue
        rendered_parts.append(f"[{message.role}]\n{content}")
    return "\n\n".join(rendered_parts)


def _candidate_table_fill_parse_context(
    *,
    valid_tables: set[str],
    table_index_map: dict[int, str],
    row_id_map: dict[str, list[uuid.UUID]],
    column_maps: dict[str, list[dict]],
) -> dict[str, object]:
    """Build the JSON-safe context expected by Rust table-fill parser prep."""
    return {
        "valid_tables": sorted(valid_tables),
        "builtin_tables": sorted(BUILTIN_TABLE_NAMES),
        "table_index_map": {str(index): table for index, table in table_index_map.items()},
        "row_id_map": {
            table: [str(record_id) for record_id in record_ids]
            for table, record_ids in row_id_map.items()
        },
        "column_maps": {
            table: [
                {
                    "key": str(column.get("key", f"col_{index}")),
                    "typed_field": (
                        str(column["typed_field"])
                        if column.get("typed_field") is not None
                        else None
                    ),
                }
                for index, column in enumerate(columns)
                if isinstance(column, dict)
            ]
            for table, columns in column_maps.items()
        },
    }


def _table_fill_response_from_candidate_parse(payload: dict[str, object]) -> TableFillResponse:
    parsed = payload.get("parsed")
    if not isinstance(parsed, dict):
        raise CandidateWriteClientError(
            "Rust table-fill parse endpoint returned missing parsed payload",
            status_code=502,
            body=payload,
        )

    raw_instructions = parsed.get("instructions", [])
    if not isinstance(raw_instructions, list):
        raise CandidateWriteClientError(
            "Rust table-fill parse endpoint returned invalid instructions",
            status_code=502,
            body=payload,
        )

    return TableFillResponse(
        thought=parsed.get("thought") if isinstance(parsed.get("thought"), str) else None,
        instructions=[TableFillInstruction.model_validate(item) for item in raw_instructions],
    )


def _candidate_table_fill_apply_instructions(
    instructions: list[TableFillInstruction],
) -> list[dict[str, Any]]:
    return [instruction.model_dump(mode="json") for instruction in instructions]


def _candidate_source_message_ids(source_message_ids: list[str] | None) -> list[uuid.UUID]:
    parsed_ids: list[uuid.UUID] = []
    for message_id in source_message_ids or []:
        try:
            parsed_ids.append(uuid.UUID(str(message_id)))
        except (TypeError, ValueError) as exc:
            raise CandidateWriteClientError(
                "Rust table-fill apply requires UUID source_message_ids",
                status_code=502,
                body={"source_message_id": str(message_id)},
            ) from exc
    return parsed_ids


def _table_fill_apply_result_from_candidate_apply(
    payload: dict[str, object],
) -> TableFillApplyResult:
    raw_results = payload.get("results")
    if not isinstance(raw_results, list):
        raise CandidateWriteClientError(
            "Rust table-fill apply endpoint returned invalid results",
            status_code=502,
            body=payload,
        )
    return TableFillApplyResult(
        results=[InstructionResult.model_validate(item) for item in raw_results],
    )


def _candidate_apply_typed_fields_by_index(
    payload: dict[str, object],
) -> dict[int, dict[str, Any]]:
    raw_results = payload.get("results")
    if not isinstance(raw_results, list):
        return {}

    typed_by_index: dict[int, dict[str, Any]] = {}
    for item in raw_results:
        if not isinstance(item, dict):
            continue
        index = item.get("index")
        typed_fields = item.get("typed_fields")
        if isinstance(index, int) and isinstance(typed_fields, dict):
            typed_by_index[index] = typed_fields
    return typed_by_index


def _candidate_table_fill_embedding_candidates(
    instructions: list[TableFillInstruction],
    apply_result: TableFillApplyResult,
    result_typed_fields_by_index: dict[int, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    result_by_index = {result.index: result for result in apply_result.results}
    for index, instruction in enumerate(instructions):
        result = result_by_index.get(index)
        if (
            instruction.table not in VECTORIZED_TABLES
            or instruction.op not in {"insert", "update"}
            or result is None
            or not result.success
            or result.record_id is None
        ):
            continue

        data = instruction.data or {}
        typed_fields = (result_typed_fields_by_index or {}).get(index)
        if typed_fields is None:
            typed_fields = _extract_typed_fields(instruction.table, data)
        candidates.append({
            "index": index,
            "op": instruction.op,
            "table": instruction.table,
            "record_id": result.record_id,
            "typed_fields": typed_fields,
        })
    return candidates


def _candidate_table_fill_apply_needs_embedding_context(
    instructions: list[TableFillInstruction],
) -> bool:
    return any(
        instruction.table in VECTORIZED_TABLES and instruction.op in {"insert", "update"}
        for instruction in instructions
    )


def _candidate_table_fill_apply_can_use_rust(
    instructions: list[TableFillInstruction],
    chat_summary_metadata: dict,
) -> bool:
    return (
        not _candidate_table_fill_apply_needs_embedding_context(instructions)
        or chat_summary_metadata.get("conversation_id") is not None
    )


async def _apply_candidate_table_fill_with_embeddings(
    *,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    instructions: list[TableFillInstruction],
    source_message_ids: list[str] | None,
    chat_summary_metadata: dict,
) -> TableFillApplyResult:
    payload = await apply_candidate_memory_table_fill_instructions(
        user_id=user_id,
        character_id=character_id,
        instructions=_candidate_table_fill_apply_instructions(instructions),
        source_message_ids=_candidate_source_message_ids(source_message_ids),
        chat_summary_metadata=chat_summary_metadata,
    )
    apply_result = _table_fill_apply_result_from_candidate_apply(payload)
    embedding_candidates = _candidate_table_fill_embedding_candidates(
        instructions,
        apply_result,
        _candidate_apply_typed_fields_by_index(payload),
    )
    if embedding_candidates:
        try:
            await apply_candidate_memory_table_fill_embeddings(
                user_id=user_id,
                character_id=character_id,
                conversation_id=chat_summary_metadata.get("conversation_id"),
                candidates=embedding_candidates,
            )
        except Exception as exc:  # pragma: no cover - defensive parity with Python auto-embed
            logger.warning("Rust table-fill embedding side effects failed (non-fatal): %s", exc)
    return apply_result


# ---------------------------------------------------------------------------
# Response parsing — CoAT format
# ---------------------------------------------------------------------------

_DELETE_RE = re.compile(r'deleteRow\(\s*(\d+)\s*,\s*(\d+)\s*\)')


def _extract_coat_call(text: str, start: int) -> dict | None:
    """Extract JSON object from a CoAT function call using json.JSONDecoder.

    Handles nested braces and values containing ')' correctly.
    ``start`` should point at the opening '{'.
    """
    decoder = json.JSONDecoder()
    try:
        obj, end_idx = decoder.raw_decode(text, start)
        return obj
    except json.JSONDecodeError:
        return None


def _parse_coat_instructions(edit_content: str) -> list[tuple[str, list]]:
    """Parse all insertRow/updateRow/deleteRow calls from edit_content.

    Returns list of (op_type, args) tuples:
      - ("insert", [table_idx, data_dict])
      - ("update", [table_idx, row_idx, data_dict])
      - ("delete", [table_idx, row_idx])
    """
    results: list[tuple[str, list]] = []
    i = 0
    while i < len(edit_content):
        # Find next function call
        insert_pos = edit_content.find("insertRow(", i)
        update_pos = edit_content.find("updateRow(", i)
        delete_pos = edit_content.find("deleteRow(", i)

        positions = []
        if insert_pos >= 0:
            positions.append(("insert", insert_pos, len("insertRow(")))
        if update_pos >= 0:
            positions.append(("update", update_pos, len("updateRow(")))
        if delete_pos >= 0:
            positions.append(("delete", delete_pos, len("deleteRow(")))

        if not positions:
            break

        op_type, pos, prefix_len = min(positions, key=lambda x: x[1])
        args_start = pos + prefix_len

        if op_type == "delete":
            # deleteRow(tableIdx, rowIdx)
            close = edit_content.find(")", args_start)
            if close < 0:
                i = args_start
                continue
            args_str = edit_content[args_start:close]
            parts = [p.strip() for p in args_str.split(",")]
            if len(parts) == 2:
                try:
                    results.append(("delete", [int(parts[0]), int(parts[1])]))
                except ValueError:
                    pass
            i = close + 1

        elif op_type == "insert":
            # insertRow(tableIdx, {json})
            comma = edit_content.find(",", args_start)
            if comma < 0:
                i = args_start
                continue
            try:
                table_idx = int(edit_content[args_start:comma].strip())
            except ValueError:
                i = comma + 1
                continue
            # Find the opening brace for JSON
            brace_pos = edit_content.find("{", comma + 1)
            if brace_pos < 0:
                i = comma + 1
                continue
            data = _extract_coat_call(edit_content, brace_pos)
            if data is not None:
                results.append(("insert", [table_idx, data]))
            i = brace_pos + 1

        elif op_type == "update":
            # updateRow(tableIdx, rowIdx, {json})
            first_comma = edit_content.find(",", args_start)
            if first_comma < 0:
                i = args_start
                continue
            second_comma = edit_content.find(",", first_comma + 1)
            if second_comma < 0:
                i = first_comma + 1
                continue
            try:
                table_idx = int(edit_content[args_start:first_comma].strip())
                row_idx = int(edit_content[first_comma + 1:second_comma].strip())
            except ValueError:
                i = second_comma + 1
                continue
            brace_pos = edit_content.find("{", second_comma + 1)
            if brace_pos < 0:
                i = second_comma + 1
                continue
            data = _extract_coat_call(edit_content, brace_pos)
            if data is not None:
                results.append(("update", [table_idx, row_idx, data]))
            i = brace_pos + 1

    return results


def _map_coat_data(
    raw_data: dict,
    columns: list[dict],
    builtin: bool = True,
) -> dict:
    """Map CoAT column-index data {"0": val, "1": val} to typed_field/content split.

    For builtin tables, typed_field values go top-level (ORM columns).
    For custom tables, typed_field values are merged into content (no ORM columns).
    """
    result_typed: dict = {}
    result_content: dict = {}
    for idx_str, value in raw_data.items():
        try:
            idx = int(idx_str)
        except (ValueError, TypeError):
            result_content[idx_str] = value
            continue
        if idx < len(columns):
            col = columns[idx]
            tf = col.get("typed_field")
            if tf and builtin:
                result_typed[tf] = value
            else:
                result_content[col.get("key", f"col_{idx}")] = value
        else:
            result_content[f"col_{idx_str}"] = value

    # Merge: typed fields go top-level, rest goes into content
    result = dict(result_typed)
    result["content"] = result_content
    return result


def _parse_coat_response(
    content: str,
    table_index_map: dict[int, str],
    row_id_map: dict[str, list[uuid.UUID]],
    column_maps: dict[str, list[dict]],
) -> TableFillResponse:
    """Parse CoAT-format LLM response with <tableEdit> instructions."""
    # Extract thought
    thought = None
    thought_match = re.search(r'<thought>(.*?)</thought>', content, re.DOTALL)
    if not thought_match:
        thought_match = re.search(r'<think>(.*?)</think>', content, re.DOTALL)
    if thought_match:
        thought = thought_match.group(1).strip()

    # Extract tableEdit block content (inside HTML comments or not)
    edit_content = ""
    edit_match = re.search(r'<tableEdit>(.*?)</tableEdit>', content, re.DOTALL)
    if edit_match:
        edit_content = edit_match.group(1)
        # Strip HTML comment markers if present
        edit_content = edit_content.replace("<!--", "").replace("-->", "")

    instructions: list[TableFillInstruction] = []

    # Parse all CoAT instructions using robust JSON decoder
    parsed_calls = _parse_coat_instructions(edit_content)
    for op_type, args in parsed_calls:
        if op_type == "insert":
            table_idx, raw_data = args
            table_name = table_index_map.get(table_idx)
            if not table_name:
                logger.warning("CoAT: unknown table index %d in insertRow", table_idx)
                continue
            columns = column_maps.get(table_name, [])
            mapped = _map_coat_data(raw_data, columns, builtin=is_builtin_table(table_name))
            instructions.append(TableFillInstruction(
                op="insert", table=table_name,
                record_id=None, data=mapped,
            ))

        elif op_type == "update":
            table_idx, row_idx, raw_data = args
            table_name = table_index_map.get(table_idx)
            if not table_name:
                logger.warning("CoAT: unknown table index %d in updateRow", table_idx)
                continue
            rows = row_id_map.get(table_name, [])
            if row_idx >= len(rows):
                logger.warning("CoAT: row index %d out of range for table %s (has %d rows)",
                               row_idx, table_name, len(rows))
                continue
            record_id = rows[row_idx]
            columns = column_maps.get(table_name, [])
            mapped = _map_coat_data(raw_data, columns, builtin=is_builtin_table(table_name))
            instructions.append(TableFillInstruction(
                op="update", table=table_name,
                record_id=record_id, data=mapped,
            ))

        elif op_type == "delete":
            table_idx, row_idx = args
            table_name = table_index_map.get(table_idx)
            if not table_name:
                logger.warning("CoAT: unknown table index %d in deleteRow", table_idx)
                continue
            rows = row_id_map.get(table_name, [])
            if row_idx >= len(rows):
                logger.warning("CoAT: row index %d out of range for table %s", row_idx, table_name)
                continue
            instructions.append(TableFillInstruction(
                op="delete", table=table_name,
                record_id=rows[row_idx], data=None,
            ))

    return TableFillResponse(thought=thought, instructions=instructions)


# ---------------------------------------------------------------------------
# Response parsing — JSON format (legacy)
# ---------------------------------------------------------------------------


def _parse_json_response(content: str, valid_tables: set[str] | None = None) -> TableFillResponse:
    """Parse legacy JSON-format LLM response."""
    if valid_tables is None:
        valid_tables = VALID_TABLE_NAMES

    json_match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", content, re.DOTALL)
    if json_match:
        json_str = json_match.group(1).strip()
    else:
        json_str = content.strip()

    try:
        data = json.loads(json_str)
    except json.JSONDecodeError as e:
        logger.warning("Failed to parse LLM response as JSON: %s", e)
        return TableFillResponse(thought=None, instructions=[])

    thought = data.get("thought")
    raw_instructions = data.get("instructions", [])

    instructions: list[TableFillInstruction] = []
    for item in raw_instructions:
        table = item.get("table", "")
        if table not in valid_tables:
            logger.warning("Skipping instruction with invalid table: %s", table)
            continue
        op = item.get("op")
        record_id = item.get("record_id")
        if op in ("update", "delete") and not record_id:
            logger.warning("Skipping %s without record_id for %s", op, table)
            continue
        instructions.append(TableFillInstruction(
            op=op, table=table,
            record_id=uuid.UUID(record_id) if record_id else None,
            data=item.get("data"),
        ))

    return TableFillResponse(thought=thought, instructions=instructions)


# ---------------------------------------------------------------------------
# Smart format detection
# ---------------------------------------------------------------------------


def _parse_llm_response(
    content: str,
    table_index_map: dict[int, str] | None = None,
    row_id_map: dict[str, list[uuid.UUID]] | None = None,
    column_maps: dict[str, list[dict]] | None = None,
    valid_tables: set[str] | None = None,
) -> TableFillResponse:
    """Auto-detect CoAT vs JSON format and parse accordingly."""
    if "<tableEdit>" in content and table_index_map:
        return _parse_coat_response(
            content,
            table_index_map,
            row_id_map or {},
            column_maps or {},
        )
    return _parse_json_response(content, valid_tables=valid_tables)


# ---------------------------------------------------------------------------
# Main generation entry point
# ---------------------------------------------------------------------------


async def _load_effective_table_fill_messages(
    db: AsyncSession,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    context_depth: int,
) -> list[dict]:
    effective_message_ids = effective_active_message_ids_query(conversation_id)
    result = await db.execute(
        select(Message)
        .join(Conversation, Message.conversation_id == Conversation.id)
        .join(
            effective_message_ids,
            Message.id == effective_message_ids.c.id,
        )
        .where(
            Message.conversation_id == conversation_id,
            Conversation.user_id == user_id,
        )
        .order_by(Message.created_at.desc())
        .limit(context_depth * 2)
    )
    messages = list(reversed(result.scalars().all()))
    return [
        {"role": message.role, "content": message.content or ""}
        for message in messages
    ]


async def generate_fill_instructions(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    conversation_id: uuid.UUID | None = None,
    table_names: list[str] | None = None,
    prompt_text: str | None = None,
    scheme_id: uuid.UUID | None = None,
    context_depth: int | None = None,
    table_scheme_id: uuid.UUID | None = None,
    messages_override: list[dict] | None = None,
) -> TableFillResponse:
    """Load context, call LLM, parse response to generate fill instructions."""

    # Load table scheme if specified, otherwise auto-load default
    table_scheme_tables: dict | None = None
    if table_scheme_id:
        try:
            ts_record = await get_table_scheme_record(db, user_id, table_scheme_id)
            table_scheme_tables = ts_record.tables
        except Exception:
            logger.warning("Failed to load table scheme %s, using legacy schema", table_scheme_id)
    else:
        try:
            ts_record = await ensure_default_scheme(db, user_id)
            table_scheme_tables = ts_record.tables
            table_scheme_id = ts_record.id
        except Exception:
            logger.warning("Failed to load default table scheme, using legacy schema")

    # Determine valid table names and target tables
    valid_names = get_valid_table_names(table_scheme_tables)

    if table_scheme_tables:
        all_scheme_tables = list(table_scheme_tables.keys())
    else:
        all_scheme_tables = list(BUILTIN_TABLE_NAMES)

    target_tables = list(table_names) if table_names else all_scheme_tables
    for tn in target_tables:
        if tn not in valid_names:
            raise ValueError(f"Invalid table name: {tn}")

    # Load memory data
    memory_data: dict[str, list[dict]] = {}
    column_defs_for_table: dict[str, list[dict]] = {}
    for tn in target_tables:
        model_cls = get_model_class(tn)
        records = await list_records(db, model_cls, user_id, character_id, table_name=tn)

        # Get column definitions from table scheme if available
        col_defs = None
        if table_scheme_tables:
            tdef = table_scheme_tables.get(tn, {})
            col_defs = tdef.get("columns", [])
            column_defs_for_table[tn] = col_defs

        memory_data[tn] = [_serialize_record(r, column_defs=col_defs) for r in records]

    # Load conversation messages
    messages: list[dict] = []
    bound_user_profile_id: uuid.UUID | None = None
    if conversation_id:
        conv_profile_result = await db.execute(
            select(Conversation.user_profile_id).where(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
            )
        )
        bound_user_profile_id = conv_profile_result.scalar_one_or_none()

    if messages_override is not None:
        messages = messages_override
    elif conversation_id:
        messages = await _load_effective_table_fill_messages(
            db,
            user_id,
            conversation_id,
            context_depth or 3,
        )

    # Load character info
    char_result = await db.execute(
        select(AICharacter).where(
            AICharacter.id == character_id,
            AICharacter.user_id == user_id,
        )
    )
    character = char_result.scalar_one_or_none()
    if not character:
        if rust_candidate_write_enabled():
            detail = await _materialize_character_not_found_detail()
            raise ValueError(detail)
        raise ValueError("Ai Character not found")

    character_info = {
        "name": character.name,
    }

    # Resolve prompt: blocks from scheme, or legacy prompt_text
    resolved_blocks: list[TableFillSchemeBlock] = []
    resolved_prompt_text = prompt_text
    temperature = DEFAULT_SCHEME_TEMPERATURE

    if scheme_id and not resolved_prompt_text:
        scheme = await get_table_fill_scheme(db, user_id, scheme_id)
        if not scheme:
            if rust_candidate_write_enabled():
                detail = await _materialize_table_fill_scheme_not_found_detail()
                raise ValueError(detail)
            raise ValueError("Scheme not found")

        temperature = scheme.temperature
        # Use blocks if available, otherwise prompt_text, otherwise default template
        if scheme.blocks:
            resolved_blocks = list(scheme.blocks)
        elif scheme.prompt_text:
            resolved_prompt_text = scheme.prompt_text
        else:
            resolved_prompt_text = DEFAULT_TABLE_FILL_PROMPT_TEMPLATE

    llm_messages = _build_fill_prompt(
        character_info, messages, memory_data, target_tables,
        prompt_text=resolved_prompt_text or DEFAULT_TABLE_FILL_PROMPT_TEMPLATE,
        blocks=resolved_blocks if resolved_blocks else None,
        table_scheme_tables=table_scheme_tables,
        user_context=await load_user_profile_context(
            db, user_id, bound_user_profile_id,
        ),
    )

    use_candidate_write = rust_candidate_write_enabled()
    if use_candidate_write:
        response = await generate_candidate_text(
            user_id=user_id,
            conversation_id=conversation_id,
            task_type="table_fill",
            prompt=_render_candidate_text_prompt(llm_messages),
            max_tokens=DEFAULT_TABLE_FILL_MAX_TOKENS,
            temperature=temperature,
        )
        response_content = str(response["content"])
    else:
        adapter = await ModelPolicy.resolve(db, user_id, "table_fill")
        response = await adapter.generate(
            llm_messages,
            temperature=temperature,
            max_tokens=DEFAULT_TABLE_FILL_MAX_TOKENS,
        )
        response_content = response.content
        await safe_record_usage(
            db,
            user_id,
            response.usage,
            task_type="table_fill",
        )

    # Build CoAT parse context
    table_index_map = {i: tn for i, tn in enumerate(target_tables)}
    row_id_map: dict[str, list[uuid.UUID]] = {}
    for tn in target_tables:
        row_id_map[tn] = [
            uuid.UUID(rec["id"]) for rec in memory_data.get(tn, []) if "id" in rec
        ]
    column_maps: dict[str, list[dict]] = column_defs_for_table

    if use_candidate_write:
        parsed_payload = await parse_candidate_memory_table_fill_response(
            user_id=user_id,
            character_id=character_id,
            content=response_content,
            context=_candidate_table_fill_parse_context(
                valid_tables=valid_names,
                table_index_map=table_index_map,
                row_id_map=row_id_map,
                column_maps=column_maps,
            ),
            source_message_ids=[],
            chat_summary_metadata={},
        )
        return _table_fill_response_from_candidate_parse(parsed_payload)

    return _parse_llm_response(
        response_content,
        table_index_map=table_index_map,
        row_id_map=row_id_map,
        column_maps=column_maps,
        valid_tables=valid_names,
    )


# ---------------------------------------------------------------------------
# Apply fill instructions
# ---------------------------------------------------------------------------

# Mapping from table-scheme column keys to DB typed field names.
# When the LLM outputs data inside ``content`` using scheme column keys,
# this mapping lets us extract the correct typed field values.
_CONTENT_KEY_TO_TYPED_FIELD: dict[str, dict[str, str]] = {
    "tasks": {
        "task_code": "title",
        "title": "title",
        "status": "status",
    },
    "events": {
        "event_name": "title",
        "title": "title",
        "event_time": "event_date",
        "event_date": "event_date",
        "event_details": "description",
        "description": "description",
    },
    "characters": {
        "name": "name",
        "relationship": "relationship",
        "user_relationship": "relationship",
        "character_relationship": "relationship",
        "description": "description",
        "recent_dynamics": "recent_dynamics",
    },
    "chat_summaries": {
        "summary": "summary",
        "deep_record": "summary",
        "source_date": "source_date",
    },
    "world_anchor": {
        "recent_life_track": "recent_life_track",
    },
}


def _extract_typed_fields(table_name: str, data: dict) -> dict:
    """Extract typed fields from instruction data.

    Checks the top level of *data* first (original behaviour), then falls
    back to *data["content"]* using the alias mapping above.
    """
    allowed = set(TABLE_TYPED_FIELDS.get(table_name, []))
    if not allowed:
        return {}

    typed: dict = {}

    # 1) Top-level keys (original path — when LLM follows legacy format)
    for k, v in data.items():
        if k != "content" and k in allowed:
            typed[k] = v

    # 2) Fall back to content using alias mapping
    content = data.get("content")
    if isinstance(content, dict):
        mapping = _CONTENT_KEY_TO_TYPED_FIELD.get(table_name, {})
        for content_key, content_val in content.items():
            db_field = mapping.get(content_key)
            if db_field and db_field in allowed and db_field not in typed:
                typed[db_field] = content_val

    return typed


_CHAT_SUMMARY_REQUIRED_FIELDS = (
    "conversation_id",
    "message_id_start",
    "message_id_end",
    "turn_start",
    "turn_end",
)


def _normalize_chat_summaries_config(table_configs: dict | None) -> dict | None:
    """Ensure chat_summaries table stays enabled in auto-fill config."""
    if table_configs is None:
        return None
    normalized = dict(table_configs)
    raw_chat_cfg = normalized.get("chat_summaries")
    chat_cfg = raw_chat_cfg if isinstance(raw_chat_cfg, dict) else {}
    normalized["chat_summaries"] = {**chat_cfg, "enabled": True}
    return normalized


def _merge_chat_summary_metadata(typed_fields: dict, metadata: dict) -> dict:
    """Inject system-generated chat summary metadata.

    Conversation/message/turn range fields are always sourced from messages,
    while source_date only falls back to message time when missing.
    """
    if not metadata:
        return typed_fields

    merged = dict(typed_fields)
    for field in _CHAT_SUMMARY_REQUIRED_FIELDS:
        value = metadata.get(field)
        if value is not None:
            merged[field] = value

    if not merged.get("source_date") and metadata.get("source_date") is not None:
        merged["source_date"] = metadata["source_date"]

    return merged


async def _build_chat_summary_source_context(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    source_message_ids: list[str] | None,
    conversation_id: uuid.UUID | None = None,
) -> tuple[list[str], dict]:
    """Normalize effective source IDs and derive chat-summary metadata."""
    if not source_message_ids:
        return [], {}

    parsed_ids: list[uuid.UUID] = []
    for mid in source_message_ids:
        try:
            parsed_ids.append(uuid.UUID(str(mid)))
        except (ValueError, TypeError):
            continue

    if not parsed_ids:
        return [], {}

    effective_message_ids = effective_character_message_ids_query(user_id, character_id)
    source_filters = [Message.id.in_(parsed_ids)]
    if conversation_id is not None:
        source_filters.append(Message.conversation_id == conversation_id)
    msg_result = await db.execute(
        select(Message)
        .join(
            effective_message_ids,
            (Message.id == effective_message_ids.c.id)
            & (Message.conversation_id == effective_message_ids.c.conversation_id),
        )
        .where(*source_filters)
        .order_by(Message.created_at, Message.id)
    )
    messages = list(msg_result.scalars().all())
    if not messages:
        return [], {}

    resolved_conversation_id = conversation_id or messages[0].conversation_id
    same_conversation_messages = [
        message
        for message in messages
        if message.conversation_id == resolved_conversation_id
    ]
    if len(same_conversation_messages) != len(messages):
        raise ValueError("source_message_ids must belong to one effective conversation")

    first_msg = same_conversation_messages[0]
    last_msg = same_conversation_messages[-1]

    conversation_message_ids = effective_active_message_ids_query(resolved_conversation_id)
    first_pos_result = await db.execute(
        select(func.count(Message.id))
        .join(conversation_message_ids, Message.id == conversation_message_ids.c.id)
        .where(
            Message.conversation_id == resolved_conversation_id,
            tuple_(Message.created_at, Message.id)
            <= tuple_(first_msg.created_at, first_msg.id),
        )
    )
    last_pos_result = await db.execute(
        select(func.count(Message.id))
        .join(conversation_message_ids, Message.id == conversation_message_ids.c.id)
        .where(
            Message.conversation_id == resolved_conversation_id,
            tuple_(Message.created_at, Message.id)
            <= tuple_(last_msg.created_at, last_msg.id),
        )
    )

    first_pos = int(first_pos_result.scalar() or 0)
    last_pos = int(last_pos_result.scalar() or 0)
    turn_start = (first_pos + 1) // 2 if first_pos > 0 else None
    turn_end = (last_pos + 1) // 2 if last_pos > 0 else None

    metadata = {
        "conversation_id": resolved_conversation_id,
        "message_id_start": first_msg.id,
        "message_id_end": last_msg.id,
        "turn_start": turn_start,
        "turn_end": turn_end,
        "source_date": last_msg.created_at,
    }
    normalized_source_message_ids = [
        str(message.id) for message in same_conversation_messages
    ]
    return normalized_source_message_ids, metadata


async def apply_fill_instructions(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    instructions: list[TableFillInstruction],
    source_message_ids: list[str] | None = None,
    conversation_id: uuid.UUID | None = None,
) -> TableFillApplyResult:
    """Execute fill instructions one by one, collecting results.

    Each instruction commits independently via ``create_record`` /
    ``user_update_record``.  If one fails the session is rolled back so
    subsequent instructions can still proceed.
    """
    results: list[InstructionResult] = []
    normalized_source_message_ids, chat_summary_metadata = (
        await _build_chat_summary_source_context(
            db,
            user_id,
            character_id,
            source_message_ids,
            conversation_id,
        )
    )
    effective_source_message_ids = (
        normalized_source_message_ids if source_message_ids is not None else None
    )

    if rust_candidate_write_enabled() and _candidate_table_fill_apply_can_use_rust(
        instructions,
        chat_summary_metadata,
    ):
        return await _apply_candidate_table_fill_with_embeddings(
            user_id=user_id,
            character_id=character_id,
            instructions=instructions,
            source_message_ids=effective_source_message_ids,
            chat_summary_metadata=chat_summary_metadata,
        )

    for i, inst in enumerate(instructions):
        try:
            model_cls = get_model_class(inst.table)
            table_name = inst.table

            if inst.op == "insert":
                data = inst.data or {}
                content = data.get("content", {})
                if is_builtin_table(table_name):
                    typed_fields = _extract_typed_fields(table_name, data)
                else:
                    typed_fields = {}
                if table_name == "chat_summaries":
                    typed_fields = _merge_chat_summary_metadata(typed_fields, chat_summary_metadata)
                record = await create_record(
                    db, model_cls, user_id, character_id,
                    content, table_name, typed_fields=typed_fields,
                    source_message_ids=effective_source_message_ids,
                )
                await _write_audit_log(
                    db, user_id, character_id, table_name, record.id,
                    source="ai_table_fill",
                    change_patch={"op": "insert", "data": data},
                    source_message_ids=effective_source_message_ids,
                )
                results.append(InstructionResult(
                    index=i, success=True, record_id=record.id,
                ))

            elif inst.op == "update":
                if not inst.record_id:
                    results.append(InstructionResult(
                        index=i, success=False, error="record_id required for update",
                    ))
                    continue
                data = inst.data or {}
                content = data.get("content", {})
                if is_builtin_table(table_name):
                    typed_fields = _extract_typed_fields(table_name, data)
                else:
                    typed_fields = {}
                if table_name == "chat_summaries":
                    typed_fields = _merge_chat_summary_metadata(typed_fields, chat_summary_metadata)
                # Merge new content into existing to preserve unchanged fields
                existing = await get_record(db, model_cls, inst.record_id, user_id)
                if existing and existing.content:
                    content = {**existing.content, **content}
                # Merge source_message_ids (union semantics)
                if (
                    effective_source_message_ids
                    and existing
                    and hasattr(existing, 'source_message_ids')
                ):
                    prev_ids = existing.source_message_ids or []
                    merged = list(dict.fromkeys(prev_ids + effective_source_message_ids))
                    existing.source_message_ids = merged
                record = await user_update_record(
                    db, model_cls, inst.record_id, user_id,
                    content, table_name, typed_fields=typed_fields,
                    audit_source="ai_table_fill",
                    source_message_ids=effective_source_message_ids,
                )
                if not record:
                    results.append(InstructionResult(
                        index=i, success=False, error="Record not found",
                    ))
                    continue
                results.append(InstructionResult(
                    index=i, success=True, record_id=inst.record_id,
                ))

            elif inst.op == "delete":
                if not inst.record_id:
                    results.append(InstructionResult(
                        index=i, success=False, error="record_id required for delete",
                    ))
                    continue
                deleted = await delete_record(db, model_cls, inst.record_id, user_id)
                if not deleted:
                    results.append(InstructionResult(
                        index=i, success=False, error="Record not found",
                    ))
                    continue
                await _write_audit_log(
                    db, user_id, character_id, table_name, inst.record_id,
                    source="ai_table_fill",
                    change_patch={"op": "delete"},
                    source_message_ids=effective_source_message_ids,
                )
                results.append(InstructionResult(
                    index=i, success=True, record_id=inst.record_id,
                ))

            else:
                results.append(InstructionResult(
                    index=i, success=False, error=f"Unknown op: {inst.op}",
                ))

        except Exception as e:
            logger.exception("Failed to apply instruction %d: %s", i, e)
            # Rollback the session so subsequent instructions are not blocked
            # by a previous flush/commit failure.
            await db.rollback()
            results.append(InstructionResult(
                index=i, success=False, error=str(e),
            ))

    return TableFillApplyResult(results=results)


# --- AutoFill Config ---


async def get_auto_fill_config(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> AutoFillConfig | None:
    result = await db.execute(
        select(AutoFillConfig).where(
            AutoFillConfig.user_id == user_id,
            AutoFillConfig.character_id == character_id,
        )
    )
    return result.scalar_one_or_none()


async def upsert_auto_fill_config(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    *,
    enabled: bool = True,
    scheme_id: uuid.UUID | None = None,
    table_scheme_id: uuid.UUID | None = None,
    context_depth: int = 3,
    update_frequency: int = 1,
    table_configs: dict | None = None,
) -> AutoFillConfig:
    if scheme_id is not None:
        scheme = await get_table_fill_scheme(db, user_id, scheme_id)
        if scheme is None:
            raise NotFoundError("Scheme not found")
    if table_scheme_id is not None:
        await get_table_scheme_record(db, user_id, table_scheme_id)

    values = {
        "enabled": enabled,
        "scheme_id": scheme_id,
        "table_scheme_id": table_scheme_id,
        "context_depth": context_depth,
        "update_frequency": update_frequency,
    }
    if table_configs is not None:
        values["table_configs"] = _normalize_chat_summaries_config(table_configs)

    stmt = pg_insert(AutoFillConfig).values(
        user_id=user_id,
        character_id=character_id,
        **values,
    )
    stmt = stmt.on_conflict_do_update(
        constraint="uq_autofill_user_character",
        set_=values,
    )
    await db.execute(stmt)
    await db.commit()

    config = await get_auto_fill_config(db, user_id, character_id)
    return config  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Auto fill (triggered from writeback)
# ---------------------------------------------------------------------------


async def _count_messages_since(
    db: AsyncSession,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    since: datetime | None,
) -> int:
    """Count effective active-branch messages since a given timestamp."""
    effective_message_ids = effective_active_message_ids_query(conversation_id)
    stmt = (
        select(func.count())
        .select_from(Message)
        .join(Conversation, Message.conversation_id == Conversation.id)
        .join(
            effective_message_ids,
            Message.id == effective_message_ids.c.id,
        )
        .where(
            Message.conversation_id == conversation_id,
            Conversation.user_id == user_id,
        )
    )
    if since:
        stmt = stmt.where(Message.created_at > since)
    result = await db.execute(stmt)
    return result.scalar() or 0


async def auto_fill_if_due(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    conversation_id: uuid.UUID,
    source_message_ids: list[str] | None = None,
) -> dict | None:
    """Check AutoFillConfig; if trigger conditions are met, execute table fill.

    Returns a summary dict on success, or None if not triggered.
    """
    config = await get_auto_fill_config(db, user_id, character_id)
    if not config or not config.enabled or not config.scheme_id:
        return None

    # Keep chat_summaries writable: this table is required for summary recall.
    current_table_configs = config.table_configs or {}
    normalized_table_configs = _normalize_chat_summaries_config(current_table_configs)
    if normalized_table_configs is not None and normalized_table_configs != current_table_configs:
        config.table_configs = normalized_table_configs
        await db.commit()

    # Count messages since last fill (using config.updated_at as the marker)
    msg_count = await _count_messages_since(
        db,
        user_id,
        conversation_id,
        config.updated_at,
    )
    # update_frequency is in "rounds" (one round = user + assistant = 2 messages)
    if msg_count < config.update_frequency * 2:
        return None

    # Trigger fill
    result = await generate_fill_instructions(
        db, user_id, character_id,
        conversation_id=conversation_id,
        scheme_id=config.scheme_id,
        table_scheme_id=config.table_scheme_id,
        context_depth=config.context_depth,
    )

    if result.instructions:
        apply_result = await apply_fill_instructions(
            db, user_id, character_id, result.instructions,
            source_message_ids=source_message_ids,
            conversation_id=conversation_id,
        )
        # Update config.updated_at to mark this trigger
        config.updated_at = datetime.now(timezone.utc)
        await db.commit()
        return {"thought": result.thought, "applied": len(apply_result.results)}

    return None
