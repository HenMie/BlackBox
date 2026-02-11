from __future__ import annotations

import json
import logging
import re
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_character import AICharacter
from app.models.conversation import Message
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


def _serialize_record(record) -> dict:
    """Serialize a memory record to a dict for prompt context."""
    data: dict = {
        "id": str(record.id),
        "version": record.version,
        "content": record.content or {},
    }
    # Include typed fields if present
    for attr in ("name", "relationship", "description", "recent_dynamics",
                 "title", "status", "summary", "source_date",
                 "event_date", "recent_life_track"):
        val = getattr(record, attr, None)
        if val is not None:
            data[attr] = str(val) if hasattr(val, "isoformat") else val
    return data


def _build_fill_prompt(
    character_info: dict,
    messages: list[dict],
    memory_data: dict[str, list[dict]],
    table_names: list[str],
) -> list[LLMMessage]:
    """Assemble the system + user prompt for table fill generation."""

    table_schemas = {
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

    # Build table structure description
    schema_lines = []
    for tn in table_names:
        schema = table_schemas.get(tn)
        if not schema:
            continue
        schema_lines.append(f"\n### {tn} ({schema['type']})")
        if schema["typed_fields"]:
            schema_lines.append("typed 字段:")
            for fname, fdesc in schema["typed_fields"].items():
                schema_lines.append(f"  - {fname}: {fdesc}")
        schema_lines.append(f"content: {schema['content']}")

    table_desc = "\n".join(schema_lines)

    system_content = f"""你是一个记忆管理助手。你的任务是根据角色设定和对话记录，分析并生成记忆表格的填写/更新/删除指令。

## 角色信息
- 名称: {character_info.get('name', '未知')}
- 人设: {character_info.get('persona', '无')}

## 可操作的记忆表格
{table_desc}

## 输出格式要求
你必须输出严格的 JSON，格式如下:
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
1. single-row 表 (world_anchor, mental_state) 如果已有记录就用 update，没有就用 insert
2. update 和 delete 必须提供 record_id（从当前数据中获取）
3. insert 时不需要 record_id
4. content 字段是 JSONB 自由字段，可以存放任意结构化数据
5. 对于 update 操作，data 中只需包含要修改的字段
6. 不要做无意义的操作，只在确实需要时才生成指令
7. 如果没有需要操作的内容，返回空的 instructions 数组"""

    # Build user prompt with context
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

    user_content = "\n".join(user_parts)

    return [
        LLMMessage(role="system", content=system_content),
        LLMMessage(role="user", content=user_content),
    ]


def _parse_llm_response(content: str) -> TableFillResponse:
    """Parse the LLM response into a TableFillResponse."""
    # Try to extract ```json``` code block first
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
            logger.warning("Skipping %s instruction without record_id for table %s", op, table)
            continue

        instructions.append(TableFillInstruction(
            op=op,
            table=table,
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
) -> TableFillResponse:
    """Load context, call LLM, parse response to generate fill instructions."""

    # Determine which tables to process
    target_tables = list(table_names) if table_names else list(VALID_TABLE_NAMES)
    for tn in target_tables:
        if tn not in VALID_TABLE_NAMES:
            raise ValueError(f"Invalid table name: {tn}")

    # Load memory data for each table
    memory_data: dict[str, list[dict]] = {}
    for tn in target_tables:
        model_cls = get_model_class(tn)
        records = await list_records(db, model_cls, user_id, character_id)
        memory_data[tn] = [_serialize_record(r) for r in records]

    # Load conversation messages if provided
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
        db_messages.reverse()  # Chronological order
        messages = [
            {"role": m.role, "content": m.content or ""}
            for m in db_messages
        ]

    # Load character info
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

    # Build prompt
    llm_messages = _build_fill_prompt(character_info, messages, memory_data, target_tables)

    # Resolve LLM adapter
    adapter = await ModelPolicy.resolve(db, user_id, "table_fill")

    # Call LLM
    response = await adapter.generate(llm_messages, temperature=0.3)

    # Parse response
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
