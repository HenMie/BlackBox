"""Tests for prompt schemes router."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.exceptions import NotFoundError
from app.services.rust_candidate_write import CandidateWriteClientError
from app.models.prompt_scheme import PromptScheme
from tests.conftest import USER_ID


SCHEME_ID = uuid.UUID("00000000-0000-0000-0000-000000000061")
PRESET_ID = uuid.UUID("00000000-0000-0000-0000-000000000099")


def _make_scheme(**overrides) -> PromptScheme:
    defaults = dict(
        id=SCHEME_ID,
        user_id=USER_ID,
        name="Chat Scheme",
        scope="chat",
        template_id=None,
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
    scheme = PromptScheme()
    for key, value in defaults.items():
        setattr(scheme, key, value)
    return scheme


@pytest.mark.asyncio
async def test_create_prompt_scheme(client, mock_db):
    def _refresh_side_effect(obj):
        obj.id = SCHEME_ID
        obj.user_id = USER_ID
        obj.scope = "chat"
        obj.name = "Main Chat"
        obj.template_id = None
        obj.model_preset_id = None
        obj.temperature = 0.8
        obj.top_p = 0.9
        obj.max_tokens = 2048
        obj.reasoning_effort = "medium"
        obj.enable_thinking = True
        obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        obj.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    count_result = MagicMock()
    count_result.scalar = MagicMock(return_value=0)
    mock_db.execute = AsyncMock(return_value=count_result)

    resp = await client.post(
        "/api/v1/prompt-schemes",
        json={
            "name": "Main Chat",
            "scope": "chat",
            "temperature": 0.8,
            "top_p": 0.9,
            "max_tokens": 2048,
            "reasoning_effort": "medium",
            "enable_thinking": True,
        },
    )

    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Main Chat"
    assert data["scope"] == "chat"
    assert data["temperature"] == 0.8


@pytest.mark.asyncio
async def test_create_prompt_scheme_rejects_inaccessible_model_preset_before_write(
    client,
    mock_db,
):
    validate_preset = AsyncMock(
        side_effect=NotFoundError("Model Preset not found")
    )

    with patch(
        "app.routers.prompt_schemes.get_accessible_model_preset",
        new=validate_preset,
    ):
        resp = await client.post(
            "/api/v1/prompt-schemes",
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
async def test_update_prompt_scheme_rejects_inaccessible_final_model_preset_before_mutation(
    client,
    mock_db,
):
    scheme = _make_scheme(model_preset_id=PRESET_ID)
    validate_preset = AsyncMock(
        side_effect=NotFoundError("Model Preset not found")
    )

    with (
        patch(
            "app.routers.prompt_schemes._get_owned_prompt_scheme_or_404",
            new=AsyncMock(return_value=scheme),
        ),
        patch(
            "app.routers.prompt_schemes.get_accessible_model_preset",
            new=validate_preset,
        ),
    ):
        resp = await client.patch(
            f"/api/v1/prompt-schemes/{SCHEME_ID}",
            json={"name": "Renamed"},
        )

    assert resp.status_code == 404
    validate_preset.assert_awaited_once_with(
        mock_db,
        user_id=USER_ID,
        preset_id=PRESET_ID,
    )
    assert scheme.name == "Chat Scheme"
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_update_prompt_scheme_allows_clearing_inaccessible_model_preset(
    client,
    mock_db,
):
    scheme = _make_scheme(model_preset_id=PRESET_ID)
    validate_preset = AsyncMock()
    count_result = MagicMock()
    count_result.scalar = MagicMock(return_value=0)
    mock_db.execute = AsyncMock(return_value=count_result)

    with (
        patch(
            "app.routers.prompt_schemes._get_owned_prompt_scheme_or_404",
            new=AsyncMock(return_value=scheme),
        ),
        patch(
            "app.routers.prompt_schemes.get_accessible_model_preset",
            new=validate_preset,
        ),
    ):
        resp = await client.patch(
            f"/api/v1/prompt-schemes/{SCHEME_ID}",
            json={"model_preset_id": None},
        )

    assert resp.status_code == 200
    assert scheme.model_preset_id is None
    validate_preset.assert_not_awaited()
    mock_db.commit.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_list_prompt_schemes(client, mock_db):
    scheme = _make_scheme()

    # ensure_default_prompt_templates: select existing default scopes
    ensure_tpl_result = MagicMock()
    ensure_tpl_result.all = MagicMock(return_value=[("chat",), ("diary",), ("moment",)])
    # ensure_default_prompt_schemes: select existing default scheme scopes
    ensure_scheme_scope_result = MagicMock()
    ensure_scheme_scope_result.all = MagicMock(return_value=[("chat",), ("diary",), ("moment",)])
    # ensure_default_prompt_schemes: select default template ids per scope
    ensure_scheme_tpl_result = MagicMock()
    ensure_scheme_tpl_result.all = MagicMock(return_value=[])

    list_result = MagicMock()
    list_result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[scheme])))
    count_result = MagicMock()
    count_result.scalar = MagicMock(return_value=0)
    mock_db.execute = AsyncMock(side_effect=[
        ensure_tpl_result, ensure_scheme_scope_result, ensure_scheme_tpl_result,
        list_result, count_result,
    ])

    resp = await client.get("/api/v1/prompt-schemes?scope=chat")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["name"] == "Chat Scheme"


@pytest.mark.asyncio
async def test_delete_prompt_scheme_in_use_returns_409(client, mock_db):
    scheme = _make_scheme()
    get_result = MagicMock()
    get_result.scalar_one_or_none = MagicMock(return_value=scheme)

    in_use_result = MagicMock()
    in_use_result.scalar_one_or_none = MagicMock(return_value=uuid.uuid4())

    mock_db.execute = AsyncMock(side_effect=[get_result, in_use_result])

    resp = await client.delete(f"/api/v1/prompt-schemes/{SCHEME_ID}")

    assert resp.status_code == 409
    assert "bound" in resp.json()["detail"].lower()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("get", f"/api/v1/prompt-schemes/{SCHEME_ID}", None),
        ("patch", f"/api/v1/prompt-schemes/{SCHEME_ID}", {"name": "Renamed"}),
        ("delete", f"/api/v1/prompt-schemes/{SCHEME_ID}", None),
        ("get", f"/api/v1/prompt-schemes/{SCHEME_ID}/bound-characters", None),
    ],
)
async def test_prompt_scheme_not_found_materializes_rust_helper_when_candidate_write_enabled(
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
        patch("app.routers.prompt_schemes.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.prompt_schemes.materialize_candidate_prompt_scheme_not_found_detail",
            new=AsyncMock(return_value={"status_code": 404, "detail": "Prompt Scheme not found"}),
        ) as mock_materialize,
    ):
        resp = await request(path, **kwargs)

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Prompt Scheme not found"
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("get", f"/api/v1/prompt-schemes/{SCHEME_ID}", None),
        ("patch", f"/api/v1/prompt-schemes/{SCHEME_ID}", {"name": "Renamed"}),
    ],
)
async def test_prompt_scheme_not_found_maps_rust_control_plane_error_when_candidate_write_enabled(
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
        patch("app.routers.prompt_schemes.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.prompt_schemes.materialize_candidate_prompt_scheme_not_found_detail",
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
async def test_list_prompt_schemes_maps_rust_default_scaffolding_error(client, mock_db):
    from unittest.mock import patch
    from app.services.rust_candidate_write import CandidateWriteClientError

    with patch(
        "app.routers.prompt_schemes.ensure_default_prompt_templates",
        AsyncMock(side_effect=CandidateWriteClientError(
            "transport failed",
            status_code=502,
            body={"error": "Rust control-plane request failed"},
        )),
    ):
        resp = await client.get("/api/v1/prompt-schemes?scope=chat")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"
