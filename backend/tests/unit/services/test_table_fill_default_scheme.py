"""Tests for default table-fill scheme migration and readonly behavior."""

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.models.table_fill_scheme import TableFillScheme, TableFillSchemeBlock
from app.services.table_fill import (
    DEFAULT_TABLE_FILL_BLOCKS,
    DEFAULT_TABLE_FILL_PROMPT_TEMPLATE,
    DEFAULT_SCHEME_TEMPERATURE,
    create_block,
    delete_block,
    list_table_fill_schemes,
    reorder_blocks,
    update_block,
)

from tests.conftest import USER_ID


def _make_result(items):
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=items)))
    return result


def _make_default_scheme(*, blocks: list[TableFillSchemeBlock], prompt_text: str) -> TableFillScheme:
    scheme = TableFillScheme()
    scheme.id = USER_ID
    scheme.user_id = USER_ID
    scheme.name = "默认填表方案"
    scheme.prompt_text = prompt_text
    scheme.temperature = DEFAULT_SCHEME_TEMPERATURE
    scheme.is_default = True
    scheme.blocks = blocks
    return scheme


def _make_block(*, block_id: uuid.UUID | None = None, role: str, title: str, content: str, enabled: bool, order_no: int) -> TableFillSchemeBlock:
    block = TableFillSchemeBlock()
    block.id = block_id or uuid.uuid4()
    block.scheme_id = USER_ID
    block.role = role
    block.title = title
    block.content = content
    block.enabled = enabled
    block.order_no = order_no
    return block


@pytest.mark.asyncio
async def test_list_table_fill_schemes_patches_legacy_default_when_blocks_empty():
    session = AsyncMock()
    session.add = MagicMock()
    session.delete = AsyncMock()
    session.commit = AsyncMock()

    legacy_default = _make_default_scheme(
        blocks=[],
        prompt_text=DEFAULT_TABLE_FILL_PROMPT_TEMPLATE,
    )

    session.execute = AsyncMock(side_effect=[
        _make_result([legacy_default]),  # ensure_default_fill_scheme 查询
        _make_result([legacy_default]),  # list 主查询
        _make_result([legacy_default]),  # 修复后重查
    ])

    schemes = await list_table_fill_schemes(session, USER_ID, locale="zh-CN")

    assert len(schemes) == 1
    assert legacy_default.prompt_text == ""
    assert session.commit.await_count == 1

    created_blocks = [
        args[0] for args, _ in session.add.call_args_list
        if isinstance(args[0], TableFillSchemeBlock)
    ]
    assert len(created_blocks) == len(DEFAULT_TABLE_FILL_BLOCKS)


@pytest.mark.asyncio
async def test_list_table_fill_schemes_patches_default_when_blocks_drifted():
    session = AsyncMock()
    session.add = MagicMock()
    session.delete = AsyncMock()
    session.commit = AsyncMock()

    drifted_default = _make_default_scheme(
        blocks=[
            _make_block(
                role="system",
                title="旧标题",
                content="旧内容",
                enabled=True,
                order_no=0,
            )
        ],
        prompt_text="",
    )

    session.execute = AsyncMock(side_effect=[
        _make_result([drifted_default]),  # ensure_default_fill_scheme 查询
        _make_result([drifted_default]),  # list 主查询
        _make_result([drifted_default]),  # 修复后重查
    ])

    schemes = await list_table_fill_schemes(session, USER_ID, locale="zh-CN")

    assert len(schemes) == 1
    assert session.commit.await_count == 1
    assert session.delete.await_count == 1

    created_blocks = [
        args[0] for args, _ in session.add.call_args_list
        if isinstance(args[0], TableFillSchemeBlock)
    ]
    assert len(created_blocks) == len(DEFAULT_TABLE_FILL_BLOCKS)


@pytest.mark.asyncio
async def test_list_table_fill_schemes_keeps_default_when_blocks_match_reference():
    session = AsyncMock()
    session.add = MagicMock()
    session.delete = AsyncMock()
    session.commit = AsyncMock()

    blocks = [
        _make_block(
            role=seed["role"],
            title=seed["title"],
            content=seed["content"],
            enabled=seed["enabled"],
            order_no=seed["order_no"],
        )
        for seed in DEFAULT_TABLE_FILL_BLOCKS
    ]
    aligned_default = _make_default_scheme(blocks=blocks, prompt_text="")

    session.execute = AsyncMock(return_value=_make_result([aligned_default]))

    schemes = await list_table_fill_schemes(session, USER_ID, locale="zh-CN")

    assert len(schemes) == 1
    session.commit.assert_not_called()
    session.add.assert_not_called()
    session.delete.assert_not_called()


@pytest.mark.asyncio
async def test_create_block_rejects_default_scheme():
    session = AsyncMock()
    session.add = MagicMock()

    default_scheme = _make_default_scheme(blocks=[], prompt_text="")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=default_scheme)
    session.execute = AsyncMock(return_value=result)

    with pytest.raises(ValueError, match="Cannot modify default scheme"):
        await create_block(
            session,
            USER_ID,
            USER_ID,
            role="system",
            title="new",
            content="new",
        )

    session.add.assert_not_called()


@pytest.mark.asyncio
async def test_update_block_rejects_default_scheme():
    session = AsyncMock()

    block = _make_block(
        role="system",
        title="title",
        content="content",
        enabled=True,
        order_no=0,
    )
    result = MagicMock()
    result.first = MagicMock(return_value=(block, True))
    session.execute = AsyncMock(return_value=result)

    with pytest.raises(ValueError, match="Cannot modify default scheme"):
        await update_block(session, USER_ID, block.id, title="changed")

    session.commit.assert_not_called()


@pytest.mark.asyncio
async def test_delete_block_rejects_default_scheme():
    session = AsyncMock()

    block = _make_block(
        role="system",
        title="title",
        content="content",
        enabled=True,
        order_no=0,
    )
    result = MagicMock()
    result.first = MagicMock(return_value=(block, True))
    session.execute = AsyncMock(return_value=result)

    with pytest.raises(ValueError, match="Cannot modify default scheme"):
        await delete_block(session, USER_ID, block.id)

    session.commit.assert_not_called()


@pytest.mark.asyncio
async def test_reorder_blocks_rejects_default_scheme():
    session = AsyncMock()

    default_scheme = _make_default_scheme(blocks=[], prompt_text="")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=default_scheme)
    session.execute = AsyncMock(return_value=result)

    with pytest.raises(ValueError, match="Cannot modify default scheme"):
        await reorder_blocks(session, USER_ID, USER_ID, [uuid.uuid4()])

    session.commit.assert_not_called()
