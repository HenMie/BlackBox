"""Tests for the prompts router (templates + blocks)."""

import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.dialects import postgresql

from app.exceptions import NotFoundError
from app.services.rust_candidate_write import CandidateWriteClientError
from app.models.prompt import PromptTemplate, PromptBlock
from app.services.token_estimation import (
    PromptTokenCountService,
    estimate_text_tokens,
)
from tests.conftest import USER_ID


TPL_ID = uuid.UUID("00000000-0000-0000-0000-000000000020")
BLOCK_ID = uuid.UUID("00000000-0000-0000-0000-000000000021")
PRESET_ID = uuid.UUID("00000000-0000-0000-0000-000000000099")
CHARACTER_ID = uuid.UUID("00000000-0000-0000-0000-000000000098")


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
        is_default=False,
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
        obj.is_default = False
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
    assert data["is_default"] is False


@pytest.mark.asyncio
async def test_create_template_rejects_unowned_character_before_write(
    client,
    mock_db,
):
    missing_character = MagicMock()
    missing_character.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=missing_character)

    response = await client.post(
        "/api/v1/prompts/templates",
        json={
            "name": "Foreign character template",
            "scope": "chat",
            "character_id": str(CHARACTER_ID),
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Ai Character not found"
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()

    ownership_statement = mock_db.execute.await_args.args[0]
    ownership_sql = str(
        ownership_statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert f"ai_characters.id = '{CHARACTER_ID}'" in ownership_sql
    assert f"ai_characters.user_id = '{USER_ID}'" in ownership_sql


@pytest.mark.asyncio
async def test_create_template_rejects_inaccessible_model_preset_before_write(
    client,
    mock_db,
):
    validate_preset = AsyncMock(
        side_effect=NotFoundError("Model Preset not found")
    )

    with patch(
        "app.routers.prompts.get_accessible_model_preset",
        new=validate_preset,
    ):
        resp = await client.post(
            "/api/v1/prompts/templates",
            json={
                "name": "Foreign preset",
                "scope": "chat",
                "model_preset_id": str(PRESET_ID),
            },
        )

    assert resp.status_code == 404
    validate_preset.assert_awaited_once_with(
        mock_db,
        user_id=USER_ID,
        preset_id=PRESET_ID,
    )
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_list_templates(client, mock_db):
    """GET /api/v1/prompts/templates returns templates."""
    tpls = [_make_template()]
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=tpls)))
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.routers.prompts.ensure_default_prompt_templates", AsyncMock()),
        patch("app.routers.prompts._count_template_bindings", AsyncMock(return_value={})),
    ):
        resp = await client.get("/api/v1/prompts/templates")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["name"] == "Test Template"
    assert data[0]["is_default"] is False


@pytest.mark.asyncio
async def test_list_templates_auto_init_when_empty(client, mock_db):
    """GET /api/v1/prompts/templates auto-initializes defaults for empty users."""
    empty_result = MagicMock()
    empty_result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))

    mock_db.execute = AsyncMock(return_value=empty_result)

    with (
        patch("app.routers.prompts.ensure_default_prompt_templates", AsyncMock()) as ensure_mock,
        patch("app.routers.prompts._count_template_bindings", AsyncMock(return_value={})),
    ):
        resp = await client.get("/api/v1/prompts/templates")

    assert resp.status_code == 200
    ensure_mock.assert_awaited_once_with(mock_db, USER_ID)


@pytest.mark.asyncio
async def test_list_templates_returns_is_default(client, mock_db):
    """GET /api/v1/prompts/templates includes is_default in response."""
    default_tpl = _make_template(name="默认对话模板", is_default=True)
    user_tpl = _make_template(
        id=uuid.UUID("00000000-0000-0000-0000-000000000099"),
        name="My Custom",
        is_default=False,
    )
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[default_tpl, user_tpl])))
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.routers.prompts.ensure_default_prompt_templates", AsyncMock()),
        patch("app.routers.prompts._count_template_bindings", AsyncMock(return_value={})),
    ):
        resp = await client.get("/api/v1/prompts/templates")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    assert data[0]["is_default"] is True
    assert data[1]["is_default"] is False


@pytest.mark.asyncio
async def test_get_template_not_found(client, mock_db):
    """GET /api/v1/prompts/templates/{id} returns 404 when missing."""
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/prompts/templates/{uuid.uuid4()}")

    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("get", f"/api/v1/prompts/templates/{TPL_ID}", None),
        ("delete", f"/api/v1/prompts/templates/{TPL_ID}", None),
        ("patch", f"/api/v1/prompts/templates/{TPL_ID}", {"name": "Renamed"}),
        ("post", f"/api/v1/prompts/templates/{TPL_ID}/duplicate", None),
        ("get", f"/api/v1/prompts/templates/{TPL_ID}/bound-characters", None),
        (
            "post",
            f"/api/v1/prompts/templates/{TPL_ID}/blocks",
            {"title": "New Block", "content": "Content", "role": "system"},
        ),
        ("get", f"/api/v1/prompts/templates/{TPL_ID}/blocks", None),
        ("post", f"/api/v1/prompts/templates/{TPL_ID}/blocks/reorder", {"block_ids": [str(BLOCK_ID)]}),
        ("post", "/api/v1/prompts/render-preview", {"template_id": str(TPL_ID)}),
    ],
)
async def test_prompt_template_not_found_materializes_rust_helper_when_candidate_write_enabled(
    client,
    mock_db,
    method,
    path,
    payload,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    request = getattr(client, method)
    kwargs = {"json": payload} if payload is not None else {}
    with (
        patch("app.routers.prompts.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.prompts.materialize_candidate_prompt_template_not_found_detail",
            new=AsyncMock(return_value={"status_code": 404, "detail": "Prompt Template not found"}),
        ) as mock_materialize,
    ):
        resp = await request(path, **kwargs)

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Prompt Template not found"
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("get", f"/api/v1/prompts/templates/{TPL_ID}", None),
        ("post", "/api/v1/prompts/render-preview", {"template_id": str(TPL_ID)}),
    ],
)
async def test_prompt_template_not_found_maps_rust_control_plane_error_when_candidate_write_enabled(
    client,
    mock_db,
    method,
    path,
    payload,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    request = getattr(client, method)
    kwargs = {"json": payload} if payload is not None else {}
    with (
        patch("app.routers.prompts.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.prompts.materialize_candidate_prompt_template_not_found_detail",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "transport failed",
                    status_code=502,
                    body={"error": "Rust control-plane request failed"},
                )
            ),
        ),
    ):
        resp = await request(path, **kwargs)

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"


@pytest.mark.asyncio
async def test_get_template_maps_rust_default_scaffolding_error(client, mock_db):
    from app.services.rust_candidate_write import CandidateWriteClientError

    tpl = _make_template(is_default=True)
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=tpl)
    mock_db.execute = AsyncMock(return_value=result)

    with patch(
        "app.routers.prompts.patch_default_template_blocks",
        AsyncMock(side_effect=CandidateWriteClientError(
            "transport failed",
            status_code=502,
            body={"error": "Rust control-plane request failed"},
        )),
    ):
        resp = await client.get(f"/api/v1/prompts/templates/{TPL_ID}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"


@pytest.mark.asyncio
async def test_delete_template(client, mock_db):
    """DELETE /api/v1/prompts/templates/{id} returns 204."""
    tpl = _make_template(is_default=False)
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=tpl)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.delete(f"/api/v1/prompts/templates/{TPL_ID}")

    assert resp.status_code == 204


@pytest.mark.asyncio
async def test_delete_default_template_returns_403(client, mock_db):
    """DELETE /api/v1/prompts/templates/{id} returns 403 for default templates."""
    tpl = _make_template(is_default=True)
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=tpl)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.delete(f"/api/v1/prompts/templates/{TPL_ID}")

    assert resp.status_code == 403
    assert "Cannot delete default template" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_update_default_template_name_returns_403(client, mock_db):
    """PATCH /api/v1/prompts/templates/{id} returns 403 for name change on default templates."""
    tpl = _make_template(is_default=True)
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=tpl)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.patch(
        f"/api/v1/prompts/templates/{TPL_ID}",
        json={"name": "Renamed"},
    )

    assert resp.status_code == 403
    assert "Cannot modify default template" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_update_default_template_model_config_succeeds(client, mock_db):
    """PATCH /api/v1/prompts/templates/{id} allows model config fields on default templates."""
    tpl = _make_template(is_default=True)
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=tpl)
    mock_db.execute = AsyncMock(return_value=result)

    def _refresh_side_effect(obj):
        obj.id = TPL_ID
        obj.user_id = USER_ID
        obj.character_id = None
        obj.name = "Test Template"
        obj.scope = "chat"
        obj.model_preset_id = None
        obj.temperature = 0.9
        obj.top_p = 0.8
        obj.max_tokens = 2048
        obj.reasoning_effort = "high"
        obj.enable_thinking = True
        obj.is_default = True
        obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        obj.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    resp = await client.patch(
        f"/api/v1/prompts/templates/{TPL_ID}",
        json={
            "temperature": 0.9,
            "top_p": 0.8,
            "max_tokens": 2048,
            "reasoning_effort": "high",
            "enable_thinking": True,
        },
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["temperature"] == 0.9
    assert data["top_p"] == 0.8
    assert data["max_tokens"] == 2048
    assert data["reasoning_effort"] == "high"
    assert data["enable_thinking"] is True
    assert data["is_default"] is True


@pytest.mark.asyncio
async def test_update_template_rejects_inaccessible_final_model_preset_before_mutation(
    client,
    mock_db,
):
    tpl = _make_template(model_preset_id=PRESET_ID)
    validate_preset = AsyncMock(
        side_effect=NotFoundError("Model Preset not found")
    )

    with (
        patch(
            "app.routers.prompts._get_owned_template_or_404",
            new=AsyncMock(return_value=tpl),
        ),
        patch(
            "app.routers.prompts.get_accessible_model_preset",
            new=validate_preset,
        ),
    ):
        resp = await client.patch(
            f"/api/v1/prompts/templates/{TPL_ID}",
            json={"name": "Renamed"},
        )

    assert resp.status_code == 404
    validate_preset.assert_awaited_once_with(
        mock_db,
        user_id=USER_ID,
        preset_id=PRESET_ID,
    )
    assert tpl.name == "Test Template"
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_update_template_rejects_unowned_character_before_mutation(
    client,
    mock_db,
):
    tpl = _make_template()
    missing_character = MagicMock()
    missing_character.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=missing_character)

    with patch(
        "app.routers.prompts._get_owned_template_or_404",
        new=AsyncMock(return_value=tpl),
    ):
        response = await client.patch(
            f"/api/v1/prompts/templates/{TPL_ID}",
            json={"character_id": str(CHARACTER_ID)},
        )

    assert response.status_code == 404
    assert response.json()["detail"] == "Ai Character not found"
    assert tpl.character_id is None
    mock_db.commit.assert_not_awaited()

    ownership_statement = mock_db.execute.await_args.args[0]
    ownership_sql = str(
        ownership_statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert f"ai_characters.id = '{CHARACTER_ID}'" in ownership_sql
    assert f"ai_characters.user_id = '{USER_ID}'" in ownership_sql


@pytest.mark.asyncio
async def test_update_template_allows_clearing_inaccessible_model_preset(
    client,
    mock_db,
):
    tpl = _make_template(model_preset_id=PRESET_ID)
    validate_preset = AsyncMock()

    with (
        patch(
            "app.routers.prompts._get_owned_template_or_404",
            new=AsyncMock(return_value=tpl),
        ),
        patch(
            "app.routers.prompts.get_accessible_model_preset",
            new=validate_preset,
        ),
    ):
        resp = await client.patch(
            f"/api/v1/prompts/templates/{TPL_ID}",
            json={"model_preset_id": None},
        )

    assert resp.status_code == 200
    assert tpl.model_preset_id is None
    validate_preset.assert_not_awaited()
    mock_db.commit.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_create_block(client, mock_db):
    """POST /api/v1/prompts/templates/{id}/blocks creates a block."""
    tpl = _make_template(is_default=False)

    # First call: get_or_404, second call: refresh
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
async def test_create_block_on_default_template_returns_403(client, mock_db):
    """POST /api/v1/prompts/templates/{id}/blocks returns 403 for default templates."""
    tpl = _make_template(is_default=True)
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=tpl)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.post(f"/api/v1/prompts/templates/{TPL_ID}/blocks", json={
        "title": "New Block",
        "content": "Content",
        "role": "system",
    })

    assert resp.status_code == 403
    assert "Cannot modify default template" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_delete_block(client, mock_db):
    """DELETE /api/v1/prompts/blocks/{id} returns 204."""
    block = _make_block()

    # _get_block now returns tuple (block, is_default)
    result = MagicMock()
    result.one_or_none = MagicMock(return_value=(block, False))
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.delete(f"/api/v1/prompts/blocks/{BLOCK_ID}")

    assert resp.status_code == 204


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("delete", f"/api/v1/prompts/blocks/{BLOCK_ID}", None),
        ("patch", f"/api/v1/prompts/blocks/{BLOCK_ID}", {"title": "Renamed"}),
    ],
)
async def test_prompt_block_not_found_materializes_rust_helper_when_candidate_write_enabled(
    client,
    mock_db,
    method,
    path,
    payload,
):
    result = MagicMock()
    result.one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    request = getattr(client, method)
    kwargs = {"json": payload} if payload is not None else {}
    with (
        patch("app.routers.prompts.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.prompts.materialize_candidate_prompt_block_not_found_detail",
            new=AsyncMock(return_value={"status_code": 404, "detail": "Block not found"}),
        ) as mock_materialize,
    ):
        resp = await request(path, **kwargs)

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Block not found"
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("delete", f"/api/v1/prompts/blocks/{BLOCK_ID}", None),
        ("patch", f"/api/v1/prompts/blocks/{BLOCK_ID}", {"title": "Renamed"}),
    ],
)
async def test_prompt_block_not_found_maps_rust_control_plane_error_when_candidate_write_enabled(
    client,
    mock_db,
    method,
    path,
    payload,
):
    result = MagicMock()
    result.one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    request = getattr(client, method)
    kwargs = {"json": payload} if payload is not None else {}
    with (
        patch("app.routers.prompts.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.prompts.materialize_candidate_prompt_block_not_found_detail",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "transport failed",
                    status_code=502,
                    body={"error": "Rust control-plane request failed"},
                )
            ),
        ),
    ):
        resp = await request(path, **kwargs)

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"


@pytest.mark.asyncio
async def test_delete_block_on_default_template_returns_403(client, mock_db):
    """DELETE /api/v1/prompts/blocks/{id} returns 403 for blocks on default templates."""
    block = _make_block()

    result = MagicMock()
    result.one_or_none = MagicMock(return_value=(block, True))
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.delete(f"/api/v1/prompts/blocks/{BLOCK_ID}")

    assert resp.status_code == 403
    assert "Cannot modify default template" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_update_block_on_default_template_returns_403(client, mock_db):
    """PATCH /api/v1/prompts/blocks/{id} returns 403 for blocks on default templates."""
    block = _make_block()

    result = MagicMock()
    result.one_or_none = MagicMock(return_value=(block, True))
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.patch(
        f"/api/v1/prompts/blocks/{BLOCK_ID}",
        json={"title": "Renamed"},
    )

    assert resp.status_code == 403
    assert "Cannot modify default template" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_reorder_blocks_on_default_template_returns_403(client, mock_db):
    """POST /templates/{id}/blocks/reorder returns 403 for default templates."""
    tpl = _make_template(is_default=True)
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=tpl)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.post(
        f"/api/v1/prompts/templates/{TPL_ID}/blocks/reorder",
        json={"block_ids": [str(BLOCK_ID)]},
    )

    assert resp.status_code == 403
    assert "Cannot modify default template" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_duplicate_default_template_succeeds(client, mock_db):
    """POST /templates/{id}/duplicate succeeds for default templates (copy to unlock)."""
    src = _make_template(is_default=True, name="默认对话模板")
    src_blocks = [_make_block()]

    # get_or_404 returns the src template
    result_tpl = MagicMock()
    result_tpl.scalar_one_or_none = MagicMock(return_value=src)

    # _load_blocks returns blocks
    blocks_result = MagicMock()
    blocks_result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=src_blocks)))

    mock_db.execute = AsyncMock(side_effect=[result_tpl, blocks_result])

    new_tpl_id = uuid.UUID("00000000-0000-0000-0000-000000000030")
    new_block_id = uuid.UUID("00000000-0000-0000-0000-000000000031")

    call_count = 0

    async def _refresh_side_effect(obj):
        nonlocal call_count
        if isinstance(obj, PromptTemplate):
            obj.id = new_tpl_id
            obj.user_id = USER_ID
            obj.character_id = None
            obj.name = "默认对话模板 (副本)"
            obj.scope = "chat"
            obj.model_preset_id = None
            obj.temperature = 0.7
            obj.top_p = 1.0
            obj.max_tokens = 4096
            obj.reasoning_effort = None
            obj.enable_thinking = False
            obj.is_default = False
            obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
            obj.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        elif isinstance(obj, PromptBlock):
            obj.id = new_block_id
            obj.template_id = new_tpl_id
            obj.role = "system"
            obj.title = "Persona"
            obj.content = "You are a helpful assistant."
            obj.enabled = True
            obj.order_no = 0
            obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
            obj.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        call_count += 1

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    resp = await client.post(f"/api/v1/prompts/templates/{TPL_ID}/duplicate")

    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "默认对话模板 (副本)"
    assert data["is_default"] is False
    assert len(data["blocks"]) == 1


@pytest.mark.asyncio
async def test_duplicate_template_rejects_inaccessible_model_preset_before_write(
    client,
    mock_db,
):
    src = _make_template(model_preset_id=PRESET_ID)
    load_blocks = AsyncMock(return_value=[])
    validate_preset = AsyncMock(
        side_effect=NotFoundError("Model Preset not found")
    )

    with (
        patch(
            "app.routers.prompts._get_owned_template_or_404",
            new=AsyncMock(return_value=src),
        ),
        patch("app.routers.prompts._load_blocks", new=load_blocks),
        patch(
            "app.routers.prompts.get_accessible_model_preset",
            new=validate_preset,
        ),
    ):
        resp = await client.post(f"/api/v1/prompts/templates/{TPL_ID}/duplicate")

    assert resp.status_code == 404
    validate_preset.assert_awaited_once_with(
        mock_db,
        user_id=USER_ID,
        preset_id=PRESET_ID,
    )
    load_blocks.assert_not_awaited()
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()


# ---------------------------------------------------------------------------
# Preview API
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_render_preview_resolves_available_variables(client, mock_db):
    """POST /api/v1/prompts/render-preview resolves fetchable vars only."""
    char_id = uuid.UUID("00000000-0000-0000-0000-0000000000aa")
    tpl = _make_template()
    block = _make_block(
        content=(
            "D={{system.date}} "
            "U={{user.username}} "
            "CN={{system.character_name}} "
            "CI={{chat.current_input}}"
        )
    )
    character = MagicMock()
    character.name = "EVA"

    char_result = MagicMock()
    char_result.scalar_one_or_none = MagicMock(return_value=character)
    mock_db.execute = AsyncMock(return_value=char_result)

    with (
        patch("app.routers.prompts.get_or_404", AsyncMock(return_value=tpl)),
        patch("app.routers.prompts._load_blocks", AsyncMock(return_value=[block])),
        patch(
            "app.routers.prompts.load_user_profile_context",
            AsyncMock(
                return_value={
                    "username": "alice",
                    "persona": "writer",
                    "signature": "sig",
                    "birthday": "2000-01-01",
                }
            ),
        ),
    ):
        resp = await client.post(
            "/api/v1/prompts/render-preview",
            json={
                "template_id": str(TPL_ID),
                "character_id": str(char_id),
            },
        )

    assert resp.status_code == 200
    block = resp.json()["rendered_blocks"][0]
    content = block["content"]
    assert "{{system.date}}" not in content
    assert "U=alice" in content
    assert "CN=EVA" in content
    assert "CI={{chat.current_input}}" in content
    resolved_keys = {
        seg["full_key"]
        for seg in block["segments"]
        if seg["kind"] == "resolved_variable"
    }
    unresolved_keys = {
        seg["full_key"]
        for seg in block["segments"]
        if seg["kind"] == "unresolved_variable"
    }
    assert "system.date" in resolved_keys
    assert "user.username" in resolved_keys
    assert "system.character_name" in resolved_keys
    assert "chat.current_input" in unresolved_keys
    assert resp.json()["total_chars"] == len(content)
    assert resp.json()["total_token_estimate"] == estimate_text_tokens(content)


@pytest.mark.asyncio
async def test_render_preview_keeps_unavailable_variables_as_placeholders(client, mock_db):
    """Character variables stay as placeholders when no character can be resolved."""
    tpl = _make_template(character_id=None)
    block = _make_block(content="CN={{system.character_name}}")

    with (
        patch("app.routers.prompts.get_or_404", AsyncMock(return_value=tpl)),
        patch("app.routers.prompts._load_blocks", AsyncMock(return_value=[block])),
        patch(
            "app.routers.prompts.load_user_profile_context",
            AsyncMock(
                return_value={
                    "username": "alice",
                    "persona": "",
                    "signature": "",
                    "birthday": "",
                }
            ),
        ),
    ):
        resp = await client.post(
            "/api/v1/prompts/render-preview",
            json={"template_id": str(TPL_ID)},
        )

    assert resp.status_code == 200
    block = resp.json()["rendered_blocks"][0]
    content = block["content"]
    assert content == "CN={{system.character_name}}"
    assert [seg["kind"] for seg in block["segments"]] == ["text", "unresolved_variable"]
    assert block["segments"][1]["full_key"] == "system.character_name"
    assert resp.json()["total_chars"] == len(content)
    assert resp.json()["total_token_estimate"] == estimate_text_tokens(content)


@pytest.mark.asyncio
async def test_render_preview_manual_variables_override_auto_values(client, mock_db):
    """Body variables should override auto-injected preview variables."""
    tpl = _make_template()
    block = _make_block(
        content="U={{user.username}} D={{system.date}} CI={{chat.current_input}}"
    )

    with (
        patch("app.routers.prompts.get_or_404", AsyncMock(return_value=tpl)),
        patch("app.routers.prompts._load_blocks", AsyncMock(return_value=[block])),
        patch(
            "app.routers.prompts.load_user_profile_context",
            AsyncMock(
                return_value={
                    "username": "alice",
                    "persona": "",
                    "signature": "",
                    "birthday": "",
                }
            ),
        ),
    ):
        resp = await client.post(
            "/api/v1/prompts/render-preview",
            json={
                "template_id": str(TPL_ID),
                "variables": {
                    "user.username": "manual_user",
                    "system.date": "2099-01-01",
                    "chat.current_input": "hello",
                },
            },
        )

    assert resp.status_code == 200
    block = resp.json()["rendered_blocks"][0]
    content = block["content"]
    assert "U=manual_user" in content
    assert "D=2099-01-01" in content
    assert "CI=hello" in content
    resolved_keys = {
        seg["full_key"]
        for seg in block["segments"]
        if seg["kind"] == "resolved_variable"
    }
    assert "chat.current_input" in resolved_keys
    assert resp.json()["total_chars"] == len(content)
    assert resp.json()["total_token_estimate"] == estimate_text_tokens(content)


@pytest.mark.asyncio
async def test_render_preview_uses_user_timezone(client, mock_db, mock_user):
    """system.timezone should reflect the current user's timezone setting."""
    mock_user.timezone = "Asia/Shanghai"
    tpl = _make_template()
    block = _make_block(content="TZ={{system.timezone}}")

    with (
        patch("app.routers.prompts.get_or_404", AsyncMock(return_value=tpl)),
        patch("app.routers.prompts._load_blocks", AsyncMock(return_value=[block])),
        patch(
            "app.routers.prompts.load_user_profile_context",
            AsyncMock(
                return_value={
                    "username": "alice",
                    "persona": "",
                    "signature": "",
                    "birthday": "",
                }
            ),
        ),
    ):
        resp = await client.post(
            "/api/v1/prompts/render-preview",
            json={"template_id": str(TPL_ID)},
        )

    assert resp.status_code == 200
    content = resp.json()["rendered_blocks"][0]["content"]
    assert content == "TZ=Asia/Shanghai"
    assert resp.json()["total_chars"] == len(content)
    assert resp.json()["total_token_estimate"] == estimate_text_tokens(content)


@pytest.mark.asyncio
async def test_render_preview_uses_model_preset_context_for_token_estimate(client, mock_db):
    resolve_preset = AsyncMock(
        return_value=SimpleNamespace(
            provider="openai",
            model_name="gpt-4o",
            base_url="https://api.openai.com/v1",
        )
    )

    tpl = _make_template(model_preset_id=PRESET_ID)
    block = _make_block(content="abcdefgh")

    with (
        patch("app.routers.prompts.get_or_404", AsyncMock(return_value=tpl)),
        patch("app.routers.prompts._load_blocks", AsyncMock(return_value=[block])),
        patch(
            "app.routers.prompts.get_accessible_model_preset",
            new=resolve_preset,
        ),
        patch(
            "app.routers.prompts.load_user_profile_context",
            AsyncMock(
                return_value={
                    "username": "alice",
                    "persona": "",
                    "signature": "",
                    "birthday": "",
                }
            ),
        ),
    ):
        resp = await client.post(
            "/api/v1/prompts/render-preview",
            json={"template_id": str(TPL_ID)},
        )

    assert resp.status_code == 200
    resolve_preset.assert_awaited_once_with(
        mock_db,
        user_id=USER_ID,
        preset_id=PRESET_ID,
    )
    assert resp.json()["total_token_estimate"] == PromptTokenCountService.count_text(
        "abcdefgh",
        provider="openai",
        model="gpt-4o",
        base_url="https://api.openai.com/v1",
    ).count


@pytest.mark.asyncio
async def test_render_preview_rejects_inaccessible_model_preset_before_rendering(
    client,
    mock_db,
):
    tpl = _make_template(model_preset_id=PRESET_ID)
    load_blocks = AsyncMock(return_value=[_make_block(content="secret")])
    validate_preset = AsyncMock(
        side_effect=NotFoundError("Model Preset not found")
    )

    with (
        patch(
            "app.routers.prompts._get_owned_template_or_404",
            new=AsyncMock(return_value=tpl),
        ),
        patch("app.routers.prompts._load_blocks", new=load_blocks),
        patch(
            "app.routers.prompts.get_accessible_model_preset",
            new=validate_preset,
        ),
    ):
        resp = await client.post(
            "/api/v1/prompts/render-preview",
            json={"template_id": str(TPL_ID)},
        )

    assert resp.status_code == 404
    validate_preset.assert_awaited_once_with(
        mock_db,
        user_id=USER_ID,
        preset_id=PRESET_ID,
    )
    load_blocks.assert_not_awaited()


@pytest.mark.asyncio
async def test_render_preview_uses_openai_compat_tiktoken_context_for_token_estimate(client, mock_db):
    resolve_preset = AsyncMock(
        return_value=SimpleNamespace(
            provider="openai",
            model_name="gpt-4o",
            base_url="https://compat.example/v1",
        )
    )

    tpl = _make_template(model_preset_id=PRESET_ID)
    block = _make_block(content="这是一段中文文本，用来测试 token 估算是否偏差很大。")

    with (
        patch("app.routers.prompts.get_or_404", AsyncMock(return_value=tpl)),
        patch("app.routers.prompts._load_blocks", AsyncMock(return_value=[block])),
        patch(
            "app.routers.prompts.get_accessible_model_preset",
            new=resolve_preset,
        ),
        patch(
            "app.routers.prompts.load_user_profile_context",
            AsyncMock(
                return_value={
                    "username": "alice",
                    "persona": "",
                    "signature": "",
                    "birthday": "",
                }
            ),
        ),
    ):
        resp = await client.post(
            "/api/v1/prompts/render-preview",
            json={"template_id": str(TPL_ID)},
        )

    assert resp.status_code == 200
    resolve_preset.assert_awaited_once_with(
        mock_db,
        user_id=USER_ID,
        preset_id=PRESET_ID,
    )
    assert resp.json()["total_token_estimate"] == PromptTokenCountService.count_text(
        block.content,
        provider="openai",
        model="gpt-4o",
        base_url="https://compat.example/v1",
    ).count

# ---------------------------------------------------------------------------
# Variable catalog API
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_list_variables_no_scope(client):
    """GET /api/v1/prompts/variables returns full catalog."""
    resp = await client.get("/api/v1/prompts/variables")

    assert resp.status_code == 200
    data = resp.json()
    assert "namespaces" in data
    assert len(data["namespaces"]) > 0

    # Check namespace structure
    ns = data["namespaces"][0]
    assert "namespace" in ns
    assert "description_key" in ns
    assert "variables" in ns
    assert len(ns["variables"]) > 0

    # Check variable structure
    v = ns["variables"][0]
    assert "key" in v
    assert "full_key" in v
    assert "description_key" in v
    assert "scopes" in v


@pytest.mark.asyncio
async def test_list_variables_with_scope(client):
    """GET /api/v1/prompts/variables?scope=chat returns unified catalog."""
    resp = await client.get("/api/v1/prompts/variables?scope=chat")

    assert resp.status_code == 200
    data = resp.json()
    assert "namespaces" in data

    # Unified catalog: variables include all scopes
    all_keys = set()
    for ns in data["namespaces"]:
        for v in ns["variables"]:
            assert v["scopes"] == ["chat", "diary", "moment"]
            all_keys.add(v["full_key"])

    assert "chat.current_input" in all_keys


@pytest.mark.asyncio
async def test_list_variables_with_scope_diary(client):
    """GET /api/v1/prompts/variables?scope=diary keeps unified catalog."""
    resp = await client.get("/api/v1/prompts/variables?scope=diary")

    assert resp.status_code == 200
    data = resp.json()

    all_keys = {v["full_key"] for ns in data["namespaces"] for v in ns["variables"]}
    assert "api.model" in all_keys
    assert "api.provider" in all_keys


@pytest.mark.asyncio
async def test_list_variables_parameterized(client):
    """Variables with parameters include parameter metadata."""
    resp = await client.get("/api/v1/prompts/variables?scope=chat")

    assert resp.status_code == 200
    data = resp.json()

    recent_messages = None
    for ns in data["namespaces"]:
        for v in ns["variables"]:
            if v["full_key"] == "chat.recent_messages":
                recent_messages = v
                break

    assert recent_messages is not None
    assert recent_messages["parameters"] is not None
    assert len(recent_messages["parameters"]) == 1
    p = recent_messages["parameters"][0]
    assert p["name"] == "count"
    assert p["type"] == "int"
    assert p["default"] == "10"


@pytest.mark.asyncio
async def test_list_variables_scope_is_ignored(client):
    """Different scope query values should return the same key set."""
    chat_resp = await client.get("/api/v1/prompts/variables?scope=chat")
    diary_resp = await client.get("/api/v1/prompts/variables?scope=diary")
    moment_resp = await client.get("/api/v1/prompts/variables?scope=moment")

    assert chat_resp.status_code == 200
    assert diary_resp.status_code == 200
    assert moment_resp.status_code == 200

    chat_keys = {
        v["full_key"]
        for ns in chat_resp.json()["namespaces"]
        for v in ns["variables"]
    }
    diary_keys = {
        v["full_key"]
        for ns in diary_resp.json()["namespaces"]
        for v in ns["variables"]
    }
    moment_keys = {
        v["full_key"]
        for ns in moment_resp.json()["namespaces"]
        for v in ns["variables"]
    }

    assert chat_keys == diary_keys == moment_keys


@pytest.mark.asyncio
async def test_list_variables_uses_rust_control_plane_when_candidate_write_enabled(client):
    payload = {
        "namespaces": [
            {
                "namespace": "system",
                "description_key": "variables.ns.system",
                "variables": [
                    {
                        "key": "date",
                        "full_key": "system.date",
                        "description_key": "variables.system.date",
                        "scopes": ["chat", "diary", "moment"],
                        "parameters": None,
                    }
                ],
            }
        ]
    }

    with (
        patch("app.routers.prompts.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.prompts.get_candidate_prompt_variable_catalog",
            new_callable=AsyncMock,
            return_value=payload,
        ) as mock_catalog,
        patch("app.routers.prompts.get_variable_definitions") as mock_defs,
    ):
        resp = await client.get("/api/v1/prompts/variables?scope=chat")

    assert resp.status_code == 200
    assert resp.json() == payload
    mock_catalog.assert_awaited_once_with()
    mock_defs.assert_not_called()


@pytest.mark.asyncio
async def test_list_variables_maps_rust_control_plane_error(client):
    from app.services.rust_candidate_write import CandidateWriteClientError

    with (
        patch("app.routers.prompts.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.prompts.get_candidate_prompt_variable_catalog",
            new_callable=AsyncMock,
            side_effect=CandidateWriteClientError(
                "transport failed",
                status_code=502,
                body={"error": "Rust control-plane request failed"},
            ),
        ) as mock_catalog,
    ):
        resp = await client.get("/api/v1/prompts/variables")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"
    mock_catalog.assert_awaited_once_with()
