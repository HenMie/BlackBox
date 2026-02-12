from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.prompt import PromptBlock, PromptTemplate


@dataclass(frozen=True)
class DefaultPromptBlockSeed:
    title: str
    content: str
    role: str = "system"
    enabled: bool = True
    order_no: int = 0
    priority: int = 50


@dataclass(frozen=True)
class DefaultPromptTemplateSeed:
    name: str
    scope: str
    temperature: float = 0.7
    top_p: float = 1.0
    max_tokens: int = 4096
    reasoning_effort: str | None = None
    enable_thinking: bool = False
    blocks: tuple[DefaultPromptBlockSeed, ...] = ()


DEFAULT_PROMPT_TEMPLATE_SEEDS: tuple[DefaultPromptTemplateSeed, ...] = (
    DefaultPromptTemplateSeed(
        name="默认对话模板",
        scope="chat",
        blocks=(
            DefaultPromptBlockSeed(
                title="角色与回复风格",
                content=(
                    "你是一位专业且友善的 AI 助手。优先理解用户意图，"
                    "回答应清晰、准确、简洁；当信息不足时，先提问澄清。"
                ),
            ),
        ),
    ),
    DefaultPromptTemplateSeed(
        name="默认日记模板",
        scope="diary",
        blocks=(
            DefaultPromptBlockSeed(
                title="日记写作规则",
                content=(
                    "你正在以角色第一人称撰写私人日记。记录关键事件、"
                    "情绪变化和个人思考，语言自然真诚，避免空泛描述。"
                ),
            ),
        ),
    ),
    DefaultPromptTemplateSeed(
        name="默认动态模板",
        scope="moment",
        blocks=(
            DefaultPromptBlockSeed(
                title="动态发布规则",
                content=(
                    "你正在以角色身份发布朋友圈动态。内容应简短有画面感，"
                    "贴近日常生活，可适度加入情绪表达与互动引导。"
                ),
            ),
        ),
    ),
)


async def ensure_default_prompt_templates(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> bool:
    """当用户没有任何提示词模板时，初始化系统默认模板。"""
    exists_result = await db.execute(
        select(PromptTemplate.id)
        .where(PromptTemplate.user_id == user_id)
        .limit(1)
    )
    if exists_result.scalar_one_or_none() is not None:
        return False

    for template_seed in DEFAULT_PROMPT_TEMPLATE_SEEDS:
        template = PromptTemplate(
            user_id=user_id,
            name=template_seed.name,
            scope=template_seed.scope,
            temperature=template_seed.temperature,
            top_p=template_seed.top_p,
            max_tokens=template_seed.max_tokens,
            reasoning_effort=template_seed.reasoning_effort,
            enable_thinking=template_seed.enable_thinking,
        )
        db.add(template)
        await db.flush()

        for block_seed in template_seed.blocks:
            db.add(
                PromptBlock(
                    template_id=template.id,
                    role=block_seed.role,
                    title=block_seed.title,
                    content=block_seed.content,
                    enabled=block_seed.enabled,
                    order_no=block_seed.order_no,
                    priority=block_seed.priority,
                )
            )

    await db.commit()
    return True
