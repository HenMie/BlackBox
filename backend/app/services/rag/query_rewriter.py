"""LLM-based query rewriting for memory retrieval."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.token_usage_runtime import safe_record_usage

logger = logging.getLogger(__name__)

# Searchable multi-row tables (excludes single-row and chat_summaries)
SEARCHABLE_TABLES = {"characters", "events", "tasks"}


@dataclass
class RewrittenQuery:
    queries: list[str] = field(default_factory=list)
    tables_hint: list[str] = field(default_factory=list)


REWRITE_SYSTEM_PROMPT = """\
你是一个搜索查询优化器。根据用户的聊天消息和最近对话上下文，生成适合在记忆库中检索的查询。

任务：
1. 将口语化表达转为信息检索式表达
2. 解析代词指代（根据最近对话上下文）
3. 提取关键实体和事件
4. 判断哪些记忆表可能包含相关信息

可用的记忆表：
- characters: 人物关系、角色描述
- events: 重要事件、里程碑、日程
- tasks: 待办事项、计划、目标

返回格式（严格 JSON，不要其他内容）：
{
  "queries": ["查询1", "查询2"],
  "tables_hint": ["events", "characters"]
}

规则：
- queries 生成 1-3 个，互补覆盖不同角度
- tables_hint 只包含可能相关的表，不相关的不要加
- 如果消息是闲聊/无需记忆检索，返回空 queries 和空 tables_hint"""


async def rewrite_query(
    db: AsyncSession,
    user_id,
    character_id,
    user_message: str,
    recent_context: list[str] | None = None,
) -> RewrittenQuery:
    """Call LLM to rewrite user message into retrieval queries.

    Uses the dedicated 'memory_query' task_type so users can configure
    a lightweight model for this purpose (C2 fix).
    Falls back to raw user message on any failure.
    """
    from app.services.llm.gateway import ModelPolicy
    from app.services.llm.base import LLMMessage

    try:
        adapter = await ModelPolicy.resolve(db, user_id, "memory_query")
    except Exception:
        # Fallback: if no memory_query model configured, try main_chat
        try:
            adapter = await ModelPolicy.resolve(db, user_id, "main_chat")
        except Exception:
            return RewrittenQuery(
                queries=[user_message],
                tables_hint=list(SEARCHABLE_TABLES),
            )

    context_block = ""
    if recent_context:
        context_block = "最近对话：\n" + "\n".join(recent_context[-6:]) + "\n\n"

    user_prompt = f"{context_block}用户消息：{user_message}"

    try:
        messages = [
            LLMMessage(role="system", content=REWRITE_SYSTEM_PROMPT),
            LLMMessage(role="user", content=user_prompt),
        ]
        response = await adapter.generate(messages, temperature=0, max_tokens=200)
        await safe_record_usage(
            db,
            user_id,
            response.usage,
            task_type="memory_query",
        )
        parsed = json.loads(response.content)
        return RewrittenQuery(
            queries=parsed.get("queries", [user_message]),
            tables_hint=[
                t for t in parsed.get("tables_hint", [])
                if t in SEARCHABLE_TABLES
            ],
        )
    except Exception as e:
        logger.warning("Query rewrite failed (fallback to raw text): %s", e)
        return RewrittenQuery(
            queries=[user_message],
            tables_hint=list(SEARCHABLE_TABLES),
        )
