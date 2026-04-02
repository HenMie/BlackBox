"""Read-only user model-presets router tests."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.provider import ModelPreset
from app.services.rust_candidate_write import CandidateWriteClientError
from tests.conftest import USER_ID


PRESET_ID = uuid.UUID("00000000-0000-0000-0000-000000000080")


def _make_preset(**overrides) -> ModelPreset:
    defaults = dict(
        id=PRESET_ID,
        user_id=USER_ID,
        name="Primary",
        provider="openai",
        base_url="https://example.com/v1",
        encrypted_key="encrypted-value",
        key_hint="sk-a...7890",
        model_name="gpt-4o-mini",
        preset_type="text",
        input_price_per_million=1.25,
        cache_write_input_price_per_million=0.15,
        cache_read_input_price_per_million=0.0,
        output_price_per_million=4.5,
        is_valid=False,
        created_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    preset = ModelPreset()
    for key, value in defaults.items():
        setattr(preset, key, value)
    return preset


def _make_scalar_result(value):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=value)
    return result


def _make_scalars_result(values):
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=values)))
    return result


@pytest.mark.asyncio
async def test_list_presets_returns_global_and_owned(client, mock_db):
    """GET /api/v1/model-presets exposes global + owned presets."""
    global_preset = _make_preset(
        id=uuid.uuid4(),
        user_id=None,
        name="Global Preset",
    )
    own_preset = _make_preset(
        id=uuid.uuid4(),
        user_id=USER_ID,
        name="My Preset",
    )

    captured_stmt = None

    async def _execute(stmt):
        nonlocal captured_stmt
        captured_stmt = stmt
        return _make_scalars_result([global_preset, own_preset])

    mock_db.execute = AsyncMock(side_effect=_execute)

    resp = await client.get("/api/v1/model-presets")

    assert resp.status_code == 200
    data = resp.json()
    assert [row["id"] for row in data] == [str(global_preset.id), str(own_preset.id)]
    assert data[0]["is_global"] is True
    assert data[1]["is_global"] is False

    where_clause = str(captured_stmt.whereclause)
    assert "model_presets.user_id IS NULL" in where_clause
    assert "model_presets.user_id =" in where_clause


@pytest.mark.asyncio
async def test_list_presets_can_filter_with_legacy_alias(client, mock_db):
    """GET /api/v1/model-presets?preset_type=image uses image_generation filter."""
    image_preset = _make_preset(
        id=uuid.uuid4(),
        provider="novelai",
        model_name="nai-diffusion-4-5-full",
        preset_type="text",
    )
    text_preset = _make_preset(
        id=uuid.uuid4(),
        provider="openai",
        model_name="gpt-4o-mini",
        preset_type="text",
    )
    mock_db.execute = AsyncMock(return_value=_make_scalars_result([image_preset, text_preset]))

    resp = await client.get("/api/v1/model-presets?preset_type=image")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["id"] == str(image_preset.id)
    assert data[0]["preset_type"] == "image_generation"


@pytest.mark.asyncio
async def test_get_preset_returns_global_preset(client, mock_db):
    """GET /api/v1/model-presets/{id} can read global preset."""
    preset = _make_preset(
        id=PRESET_ID,
        user_id=None,
        name="Global Preset",
    )
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(preset))

    resp = await client.get(f"/api/v1/model-presets/{PRESET_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == str(PRESET_ID)
    assert data["is_global"] is True


@pytest.mark.asyncio
async def test_get_preset_returns_404_when_not_accessible(client, mock_db):
    """GET /api/v1/model-presets/{id} returns 404 for inaccessible preset."""
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(None))

    resp = await client.get(f"/api/v1/model-presets/{PRESET_ID}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Model Preset not found"


@pytest.mark.asyncio
async def test_get_preset_not_found_materializes_rust_helper_when_candidate_write_enabled(client, mock_db):
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(None))

    with (
        patch("app.routers.model_presets.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.model_presets.materialize_candidate_model_preset_not_found_detail",
            new=AsyncMock(return_value={"status_code": 404, "detail": "Model Preset not found"}),
        ) as mock_materialize,
    ):
        resp = await client.get(f"/api/v1/model-presets/{PRESET_ID}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Model Preset not found"
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_get_preset_not_found_maps_rust_control_plane_error_when_candidate_write_enabled(
    client,
    mock_db,
):
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(None))

    with (
        patch("app.routers.model_presets.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.model_presets.materialize_candidate_model_preset_not_found_detail",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "rust failed",
                    status_code=502,
                    body={"error": "Rust model preset bridge unavailable"},
                )
            ),
        ),
    ):
        resp = await client.get(f"/api/v1/model-presets/{PRESET_ID}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust model preset bridge unavailable"


@pytest.mark.asyncio
async def test_list_presets_maps_rust_control_plane_error(client, mock_db):
    preset = _make_preset(id=uuid.uuid4())
    mock_db.execute = AsyncMock(return_value=_make_scalars_result([preset]))

    with patch(
        "app.routers.model_presets.canonicalize_stored_preset_type",
        new=AsyncMock(
            side_effect=CandidateWriteClientError(
                "rust failed",
                status_code=502,
                body={"error": "Rust model preset bridge unavailable"},
            )
        ),
    ):
        resp = await client.get("/api/v1/model-presets")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust model preset bridge unavailable"


@pytest.mark.asyncio
async def test_get_preset_maps_rust_control_plane_error(client, mock_db):
    preset = _make_preset(id=PRESET_ID, user_id=None)
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(preset))

    with patch(
        "app.routers.model_presets.canonicalize_stored_preset_type",
        new=AsyncMock(
            side_effect=CandidateWriteClientError(
                "rust failed",
                status_code=502,
                body={"error": "Rust model preset bridge unavailable"},
            )
        ),
    ):
        resp = await client.get(f"/api/v1/model-presets/{PRESET_ID}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust model preset bridge unavailable"


@pytest.mark.asyncio
async def test_validate_preset_uses_custom_base_url_without_db_writeback(client, mock_db):
    """POST /validate validates key but keeps router read-only semantics."""
    preset = _make_preset(
        base_url="https://custom-gateway.example/v1",
        encrypted_key="cipher-text",
        is_valid=False,
    )
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(preset))

    with patch("app.routers.model_presets.decrypt_api_key", return_value="sk-decrypted"), patch(
        "app.routers.model_presets.validate_api_key",
        new=AsyncMock(return_value=(True, "API key is valid")),
    ) as mock_validate:
        resp = await client.post(f"/api/v1/model-presets/{PRESET_ID}/validate")

    assert resp.status_code == 200
    assert resp.json() == {
        "id": str(PRESET_ID),
        "is_valid": True,
        "message": "API key is valid",
    }
    mock_validate.assert_awaited_once_with(
        preset.provider,
        "sk-decrypted",
        base_url="https://custom-gateway.example/v1",
    )
    assert preset.is_valid is False
    mock_db.commit.assert_not_awaited()
    mock_db.refresh.assert_not_awaited()
    mock_db.add.assert_not_called()


@pytest.mark.asyncio
async def test_validate_preset_uses_rust_control_plane_contracts_when_candidate_write_enabled(client, mock_db):
    preset = _make_preset(
        base_url="https://custom-gateway.example/v1",
        encrypted_key="cipher-text",
        is_valid=False,
    )
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(preset))

    with patch("app.routers.model_presets.rust_candidate_write_enabled", return_value=True), patch(
        "app.routers.model_presets.decrypt_api_key", return_value="sk-decrypted"
    ), patch(
        "app.routers.model_presets.materialize_candidate_provider_validation_plan",
        new=AsyncMock(return_value={"custom_base_url_allowed": True}),
    ) as mock_plan, patch(
        "app.routers.model_presets.validate_api_key",
        new=AsyncMock(return_value=(False, "API key is invalid: HTTP 401")),
    ) as mock_validate, patch(
        "app.routers.model_presets.materialize_candidate_provider_validation_result",
        new=AsyncMock(return_value={"ok": False, "message": "API key is invalid: HTTP 401"}),
    ) as mock_result:
        resp = await client.post(f"/api/v1/model-presets/{PRESET_ID}/validate")

    assert resp.status_code == 200
    assert resp.json() == {
        "id": str(PRESET_ID),
        "is_valid": False,
        "message": "API key is invalid: HTTP 401",
    }
    mock_plan.assert_awaited_once_with(
        provider=preset.provider,
        base_url="https://custom-gateway.example/v1",
    )
    mock_validate.assert_awaited_once_with(
        preset.provider,
        "sk-decrypted",
        base_url="https://custom-gateway.example/v1",
    )
    mock_result.assert_awaited_once_with(status_code=401)
    mock_db.commit.assert_not_awaited()
    mock_db.refresh.assert_not_awaited()
    mock_db.add.assert_not_called()


@pytest.mark.asyncio
async def test_validate_preset_returns_rust_plan_validation_error_without_live_probe(client, mock_db):
    preset = _make_preset(
        base_url="https://127.0.0.1:4000/v1",
        encrypted_key="cipher-text",
        is_valid=False,
    )
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(preset))

    with patch("app.routers.model_presets.rust_candidate_write_enabled", return_value=True), patch(
        "app.routers.model_presets.decrypt_api_key", return_value="sk-decrypted"
    ), patch(
        "app.routers.model_presets.materialize_candidate_provider_validation_plan",
        new=AsyncMock(
            return_value={
                "custom_base_url_allowed": False,
                "validation_error": "Custom base_url validation blocks localhost and private network targets",
            }
        ),
    ) as mock_plan, patch(
        "app.routers.model_presets.validate_api_key",
        new=AsyncMock(),
    ) as mock_validate, patch(
        "app.routers.model_presets.materialize_candidate_provider_validation_result",
        new=AsyncMock(),
    ) as mock_result:
        resp = await client.post(f"/api/v1/model-presets/{PRESET_ID}/validate")

    assert resp.status_code == 200
    assert resp.json() == {
        "id": str(PRESET_ID),
        "is_valid": False,
        "message": "Custom base_url validation blocks localhost and private network targets",
    }
    mock_plan.assert_awaited_once_with(
        provider=preset.provider,
        base_url="https://127.0.0.1:4000/v1",
    )
    mock_validate.assert_not_awaited()
    mock_result.assert_not_awaited()


@pytest.mark.asyncio
async def test_validate_preset_uses_rust_plan_for_unsupported_provider_without_live_probe(client, mock_db):
    preset = _make_preset(
        provider="custom",
        base_url=None,
        encrypted_key="cipher-text",
        is_valid=False,
    )
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(preset))

    with patch("app.routers.model_presets.rust_candidate_write_enabled", return_value=True), patch(
        "app.routers.model_presets.decrypt_api_key", return_value="sk-decrypted"
    ), patch(
        "app.routers.model_presets.materialize_candidate_provider_validation_plan",
        new=AsyncMock(
            return_value={
                "custom_base_url_allowed": True,
                "unsupported_provider_result": {
                    "ok": True,
                    "message": "Validation not supported for this provider",
                },
            }
        ),
    ) as mock_plan, patch(
        "app.routers.model_presets.validate_api_key",
        new=AsyncMock(),
    ) as mock_validate, patch(
        "app.routers.model_presets.materialize_candidate_provider_validation_result",
        new=AsyncMock(),
    ) as mock_result:
        resp = await client.post(f"/api/v1/model-presets/{PRESET_ID}/validate")

    assert resp.status_code == 200
    assert resp.json() == {
        "id": str(PRESET_ID),
        "is_valid": True,
        "message": "Validation not supported for this provider",
    }
    mock_plan.assert_awaited_once_with(
        provider="custom",
        base_url=None,
    )
    mock_validate.assert_not_awaited()
    mock_result.assert_not_awaited()


@pytest.mark.asyncio
async def test_validate_preset_returns_404_when_not_accessible(client, mock_db):
    """POST /validate returns 404 for inaccessible preset."""
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(None))

    resp = await client.post(f"/api/v1/model-presets/{PRESET_ID}/validate")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Model Preset not found"


@pytest.mark.asyncio
async def test_validate_preset_not_found_materializes_rust_helper_when_candidate_write_enabled(
    client,
    mock_db,
):
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(None))

    with (
        patch("app.routers.model_presets.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.model_presets.materialize_candidate_model_preset_not_found_detail",
            new=AsyncMock(return_value={"status_code": 404, "detail": "Model Preset not found"}),
        ) as mock_materialize,
    ):
        resp = await client.post(f"/api/v1/model-presets/{PRESET_ID}/validate")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Model Preset not found"
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_validate_preset_not_found_maps_rust_control_plane_error_when_candidate_write_enabled(
    client,
    mock_db,
):
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(None))

    with (
        patch("app.routers.model_presets.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.model_presets.materialize_candidate_model_preset_not_found_detail",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "rust failed",
                    status_code=502,
                    body={"error": "Rust model preset bridge unavailable"},
                )
            ),
        ),
    ):
        resp = await client.post(f"/api/v1/model-presets/{PRESET_ID}/validate")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust model preset bridge unavailable"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "payload", "expected_status"),
    [
        ("post", "/api/v1/model-presets", {"name": "ignored"}, 405),
        ("patch", f"/api/v1/model-presets/{PRESET_ID}", {"name": "ignored"}, 405),
        ("delete", f"/api/v1/model-presets/{PRESET_ID}", None, 405),
        ("post", f"/api/v1/model-presets/{PRESET_ID}/decrypt", None, 404),
    ],
)
async def test_user_model_presets_router_is_read_only(client, method, path, payload, expected_status):
    """User route should expose only list/get/validate operations."""
    request = getattr(client, method)
    kwargs = {"json": payload} if payload is not None else {}

    resp = await request(path, **kwargs)

    assert resp.status_code == expected_status
