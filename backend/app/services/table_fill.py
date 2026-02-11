from __future__ import annotations

import json
import logging
import re
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_character import AICharacter
from app.models.conversation import Message
from app.models.table_fill_scheme import TableFillScheme, TableFillSchemeBlock
from app.schemas.table_fill import (
    InstructionResult,
    TableFillApplyResult,
    TableFillInstruction,
    TableFillResponse,
)
from app.services.llm.base import LLMMessage
from app.services.llm.gateway import ModelPolicy
from app.services.memory import (
    VALID_TABLE_NAMES,
    TABLE_TYPED_FIELDS,
    _write_audit_log,
    create_record,
    delete_record,
    get_model_class,
    list_records,
    user_update_record,
)

logger = logging.getLogger(__name__)
DEFAULT_TABLE_FILL_SCHEME_NAME = "默认方案"
DEFAULT_TABLE_FILL_SCHEME_NAME_MAP = {
    "zh": "默认方案",
    "zh-CN": "默认方案",
    "en": "Default Scheme",
}


DEFAULT_TABLE_FILL_PROMPT_TEMPLATE = """你是一个记忆管理助手。你的任务是根据角色设定和对话记录，分析并生成记忆表格的填充/更新/删除指令。
## 角色信息
- 名称: {character_name}
- 人设: {character_persona}

## 可操作的记忆表格
{table_desc}

## 输出格式要求
你必须输出严格的 JSON，格式如下：
```json
{{
  "thought": "你的分析思路（简要说明为什么要做这些操作）",
  "instructions": [
    {{
      "op": "insert",
      "table": "表名",
      "data": {{
        "typed_field_name": "值",
        "content": {{"key": "value"}}
      }}
    }},
    {{
      "op": "update",
      "table": "表名",
      "record_id": "要更新的记录UUID",
      "data": {{
        "typed_field_name": "新值",
        "content": {{"key": "value"}}
      }}
    }},
    {{
      "op": "delete",
      "table": "表名",
      "record_id": "要删除的记录UUID"
    }}
  ]
}}
```

## 规则
1. single-row 表(world_anchor, mental_state) 如果已有记录就用 update，没有就用 insert
2. update 和 delete 必须提供 record_id（从当前数据中获取）
3. insert 时不需要 record_id
4. content 字段是 JSONB 自由字段，可以存放任意结构化数据
5. 对于 update 操作，data 中只需包含要修改的字段
6. 不要做无意义的操作，只在确实需要时才生成指令
7. 如果没有需要操作的内容，返回空的 instructions 数组"""


def _serialize_record(record) -> dict:
    """Serialize a memory record to a dict for prompt context."""
    data: dict = {
        "id": str(record.id),
        "version": record.version,
        "content": record.content or {},
    }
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


async def list_table_fill_schemes(
    db: AsyncSession,
    user_id: uuid.UUID,
    locale: str | None = None,
) -> list[TableFillScheme]:
    result = await db.execute(
        select(TableFillScheme)
        .where(TableFillScheme.user_id == user_id)
        .order_by(TableFillScheme.created_at)
    )
    schemes = list(result.scalars().all())
    if schemes:
        return schemes

    default_scheme = await create_table_fill_scheme(
        db, user_id, _resolve_default_scheme_name(locale),
        DEFAULT_TABLE_FILL_PROMPT_TEMPLATE,
    )
    return [default_scheme]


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
    temperature: float = 0.3,
    blocks_data: list[dict] | None = None,
) -> TableFillScheme:
    scheme = TableFillScheme(
        user_id=user_id,
        name=name,
        prompt_text=prompt_text,
        temperature=temperature,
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
        # Auto-create a single system block from prompt_text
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
        select(TableFillSchemeBlock)
        .join(TableFillScheme)
        .where(
            TableFillSchemeBlock.id == block_id,
            TableFillScheme.user_id == user_id,
        )
    )
    block = result.scalar_one_or_none()
    if not block:
        return None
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
        select(TableFillSchemeBlock)
        .join(TableFillScheme)
        .where(
            TableFillSchemeBlock.id == block_id,
            TableFillScheme.user_id == user_id,
        )
    )
    block = result.scalar_one_or_none()
    if not block:
        return False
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
    block_map = {b.id: b for b in scheme.blocks}
    for i, bid in enumerate(block_ids):
        block = block_map.get(bid)
        if block:
            block.order_no = i
    await db.commit()
    return True



# --- Prompt building ---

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



def _build_table_desc(table_names: list[str]) -> str:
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


def _substitute_vars(text: str, character_info: dict, table_desc: str) -> str:
    return (
        text
        .replace("{character_name}", character_info.get("name", "未知"))
        .replace("{character_persona}", character_info.get("persona", ""))
        .replace("{table_desc}", table_desc)
    )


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



def _build_fill_prompt(
    character_info: dict,
    messages: list[dict],
    memory_data: dict[str, list[dict]],
    table_names: list[str],
    prompt_text: str | None = None,
    blocks: list[TableFillSchemeBlock] | None = None,
) -> list[LLMMessage]:
    """Assemble LLM messages from blocks or legacy prompt_text."""
    table_desc = _build_table_desc(table_names)
    user_context = _build_user_context(messages, memory_data, table_names)

    # Block-based path: use enabled blocks sorted by order_no
    enabled_blocks = [b for b in (blocks or []) if b.enabled]
    if enabled_blocks:
        enabled_blocks.sort(key=lambda b: b.order_no)
        llm_messages: list[LLMMessage] = []
        for block in enabled_blocks:
            content = _substitute_vars(block.content, character_info, table_desc)
            llm_messages.append(LLMMessage(role=block.role, content=content))
        # Always append user context as the final user message
        llm_messages.append(LLMMessage(role="user", content=user_context))
        return llm_messages

    # Legacy single prompt_text path
    system_content = _substitute_vars(
        prompt_text or DEFAULT_TABLE_FILL_PROMPT_TEMPLATE,
        character_info,
        table_desc,
    )
    return [
        LLMMessage(role="system", content=system_content),
        LLMMessage(role="user", content=user_context),
    ]


def _parse_llm_response(content: str) -> TableFillResponse:
    """Parse the LLM response into a TableFillResponse."""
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
        if table not in VALID_TABLE_NAMES:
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



async def generate_fill_instructions(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    conversation_id: uuid.UUID | None = None,
    table_names: list[str] | None = None,
    prompt_text: str | None = None,
    scheme_id: uuid.UUID | None = None,
) -> TableFillResponse:
    """Load context, call LLM, parse response to generate fill instructions."""
    target_tables = list(table_names) if table_names else list(VALID_TABLE_NAMES)
    for tn in target_tables:
        if tn not in VALID_TABLE_NAMES:
            raise ValueError(f"Invalid table name: {tn}")

    memory_data: dict[str, list[dict]] = {}
    for tn in target_tables:
        model_cls = get_model_class(tn)
        records = await list_records(db, model_cls, user_id, character_id)
        memory_data[tn] = [_serialize_record(r) for r in records]

    messages: list[dict] = []
    if conversation_id:
        result = await db.execute(
            select(Message)
            .where(
                Message.conversation_id == conversation_id,
                Message.is_deleted == False,  # noqa: E712
            )
            .order_by(Message.created_at.desc())
            .limit(50)
        )
        db_messages = list(result.scalars().all())
        db_messages.reverse()
        messages = [
            {"role": m.role, "content": m.content or ""}
            for m in db_messages
        ]

    char_result = await db.execute(
        select(AICharacter).where(
            AICharacter.id == character_id,
            AICharacter.user_id == user_id,
        )
    )
    character = char_result.scalar_one_or_none()
    if not character:
        raise ValueError("Character not found")

    character_info = {
        "name": character.name,
        "persona": character.persona or "",
    }


    # Resolve prompt: blocks from scheme, or legacy prompt_text
    resolved_blocks: list[TableFillSchemeBlock] = []
    resolved_prompt_text = prompt_text
    temperature = 0.3

    if scheme_id and not resolved_prompt_text:
        scheme = await get_table_fill_scheme(db, user_id, scheme_id)
        if not scheme:
            raise ValueError("Scheme not found")
        temperature = scheme.temperature
        if scheme.blocks:
            resolved_blocks = list(scheme.blocks)
        else:
            resolved_prompt_text = scheme.prompt_text

    llm_messages = _build_fill_prompt(
        character_info, messages, memory_data, target_tables,
        prompt_text=resolved_prompt_text or DEFAULT_TABLE_FILL_PROMPT_TEMPLATE,
        blocks=resolved_blocks if resolved_blocks else None,
    )

    adapter = await ModelPolicy.resolve(db, user_id, "table_fill")
    response = await adapter.generate(llm_messages, temperature=temperature)
    return _parse_llm_response(response.content)



async def apply_fill_instructions(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    instructions: list[TableFillInstruction],
) -> TableFillApplyResult:
    """Execute fill instructions one by one, collecting results."""
    results: list[InstructionResult] = []

    for i, inst in enumerate(instructions):
        try:
            model_cls = get_model_class(inst.table)
            if not model_cls:
                results.append(InstructionResult(
                    index=i, success=False, error=f"Invalid table: {inst.table}",
                ))
                continue

            table_name = inst.table

            if inst.op == "insert":
                data = inst.data or {}
                content = data.get("content", {})
                typed_fields = {
                    k: v for k, v in data.items()
                    if k != "content" and k in TABLE_TYPED_FIELDS.get(table_name, [])
                }
                record = await create_record(
                    db, model_cls, user_id, character_id,
                    content, table_name, typed_fields=typed_fields,
                )
                await _write_audit_log(
                    db, user_id, character_id, table_name, record.id,
                    source="ai_table_fill",
                    change_patch={"op": "insert", "data": data},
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
                typed_fields = {
                    k: v for k, v in data.items()
                    if k != "content" and k in TABLE_TYPED_FIELDS.get(table_name, [])
                }
                record = await user_update_record(
                    db, model_cls, inst.record_id, user_id,
                    content, table_name, typed_fields=typed_fields,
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
            results.append(InstructionResult(
                index=i, success=False, error=str(e),
            ))

    return TableFillApplyResult(results=results)