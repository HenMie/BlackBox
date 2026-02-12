"""Tests for the prompts router (templates + blocks)."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.prompt import PromptTemplate, PromptBlock
from tests.conftest import USER_ID


TPL_ID = uuid.UUID("00000000-0000-0000-0000-000000000020")
BLOCK_ID = uuid.UUID("00000000-0000-0000-0000-000000000021")


def _make_template(**overrides) -> PromptTemplate:
    defaults = dict(
        id=TPL_ID,
        user_id=USER_ID,
        character_id=None,
        name="Test Template",
        scope="chat",
        model_preset_id=None,
        temperature=0.7,
        top_p=1.0,
        max_tokens=4096,
        reasoning_effort=None,
        enable_thinking=False,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    tpl = PromptTemplate()
    for k, v in defaults.items():
        setattr(tpl, k, v)
    return tpl


def _make_block(**overrides) -> PromptBlock:
    defaults = dict(
        id=BLOCK_ID,
        template_id=TPL_ID,
        role="system",
        title="Persona",
        content="You are a helpful assistant.",
        enabled=True,
        order_no=0,
        priority=50,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    block = PromptBlock()
    for k, v in defaults.items():
        setattr(block, k, v)
    return block


@pytest.mark.asyncio
async def test_create_template(client, mock_db):
    """POST /api/v1/prompts/templates creates a template."""

    def _refresh_side_effect(obj):
        obj.id = TPL_ID
        obj.user_id = USER_ID
        obj.character_id = None
        obj.name = "My Template"
        obj.scope = "chat"
        obj.model_preset_id = None
        obj.temperature = 0.7
        obj.top_p = 1.0
        obj.max_tokens = 4096
        obj.reasoning_effort = None
        obj.enable_thinking = False
        obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        obj.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    resp = await client.post("/api/v1/prompts/templates", json={
        "name": "My Template",
        "scope": "chat",
    })

    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "My Template"
    assert data["scope"] == "chat"


@pytest.mark.asyncio
async def test_list_templates(client, mock_db):
    """GET /api/v1/prompts/templates returns templates."""
    tpls = [_make_template()]
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=tpls)))
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get("/api/v1/prompts/templates")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["name"] == "Test Template"


@pytest.mark.asyncio
async def test_list_templates_auto_init_when_empty(client, mock_db):
    """GET /api/v1/prompts/templates auto-initializes defaults for empty users."""
    empty_result = MagicMock()
    empty_result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))

    seeded = _make_template(name="默认对话模板")
    seeded_result = MagicMock()
    seeded_result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[seeded])))

    mock_db.execute = AsyncMock(side_effect=[empty_result, seeded_result])

    with (
        patch("app.routers.prompts.ensure_default_prompt_templates", AsyncMock()) as ensure_mock,
        patch("app.routers.prompts._count_template_bindings", AsyncMock(return_value={})),
    ):
        resp = await client.get("/api/v1/prompts/templates")

    assert resp.status_code == 200
    ensure_mock.assert_awaited_once_with(mock_db, USER_ID)
    data = resp.json()
    assert len(data) == 1
    assert data[0]["name"] == "默认对话模板"


@pytest.mark.asyncio
async def test_get_template_not_found(client, mock_db):
    """GET /api/v1/prompts/templates/{id} returns 404 when missing."""
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/prompts/templates/{uuid.uuid4()}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Template not found"


@pytest.mark.asyncio
async def test_delete_template(client, mock_db):
    """DELETE /api/v1/prompts/templates/{id} returns 204."""
    tpl = _make_template()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=tpl)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.delete(f"/api/v1/prompts/templates/{TPL_ID}")

    assert resp.status_code == 204


@pytest.mark.asyncio
async def test_create_block(client, mock_db):
    """POST /api/v1/prompts/templates/{id}/blocks creates a block."""
    tpl = _make_template()

    # First call: _get_user_template, second call: refresh
    result_tpl = MagicMock()
    result_tpl.scalar_one_or_none = MagicMock(return_value=tpl)
    mock_db.execute = AsyncMock(return_value=result_tpl)

    def _refresh_side_effect(obj):
        obj.id = BLOCK_ID
        obj.template_id = TPL_ID
        obj.role = "system"
        obj.title = "Persona"
        obj.content = "You are helpful."
        obj.enabled = True
        obj.order_no = 0
        obj.priority = 50
        obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        obj.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    resp = await client.post(f"/api/v1/prompts/templates/{TPL_ID}/blocks", json={
        "title": "Persona",
        "content": "You are helpful.",
        "role": "system",
    })

    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "Persona"
    assert data["role"] == "system"


@pytest.mark.asyncio
async def test_delete_block(client, mock_db):
    """DELETE /api/v1/prompts/blocks/{id} returns 204."""
    block = _make_block()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=block)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.delete(f"/api/v1/prompts/blocks/{BLOCK_ID}")

    assert resp.status_code == 204
