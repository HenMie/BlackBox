"""Tests for default prompt template initialization service."""

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.prompt import PromptBlock, PromptTemplate
from app.services.prompt_defaults import (
    DEFAULT_PROMPT_TEMPLATE_SEEDS,
    ensure_default_prompt_templates,
)

from tests.conftest import USER_ID


@pytest.mark.asyncio
async def test_ensure_default_prompt_templates_create_when_empty():
    session = AsyncMock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    session.flush = AsyncMock()
    added_objects: list[object] = []
    session.add = MagicMock(side_effect=lambda obj: added_objects.append(obj))

    exists_result = MagicMock()
    exists_result.scalar_one_or_none = MagicMock(return_value=None)
    session.execute.return_value = exists_result

    # 在测试环境里手动模拟 flush 后主键回填，避免 block.template_id 为空
    async def _flush_side_effect():
        for obj in added_objects:
            if isinstance(obj, PromptTemplate) and getattr(obj, "id", None) is None:
                obj.id = uuid.uuid4()

    session.flush = AsyncMock(side_effect=_flush_side_effect)

    created = await ensure_default_prompt_templates(session, USER_ID)

    template_count = sum(isinstance(obj, PromptTemplate) for obj in added_objects)
    block_count = sum(isinstance(obj, PromptBlock) for obj in added_objects)
    expected_block_count = sum(len(seed.blocks) for seed in DEFAULT_PROMPT_TEMPLATE_SEEDS)

    assert created is True
    assert template_count == len(DEFAULT_PROMPT_TEMPLATE_SEEDS)
    assert block_count == expected_block_count
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_ensure_default_prompt_templates_skip_when_exists():
    session = AsyncMock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    session.add = MagicMock()

    exists_result = MagicMock()
    exists_result.scalar_one_or_none = MagicMock(return_value=uuid.uuid4())
    session.execute.return_value = exists_result

    created = await ensure_default_prompt_templates(session, USER_ID)

    assert created is False
    session.add.assert_not_called()
    session.commit.assert_not_called()
