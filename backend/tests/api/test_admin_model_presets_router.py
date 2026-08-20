"""Admin model-presets router tests."""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.constants import UserRole
from app.exceptions import NotFoundError
from app.models.admin_audit_log import AdminAuditLog
from app.models.provider import ModelPreset
from app.models.user import User
from app.services.rust_candidate_write import CandidateWriteClientError


ADMIN_ID = uuid.UUID("00000000-0000-0000-0000-0000000000a1")
PRESET_ID = uuid.UUID("00000000-0000-0000-0000-0000000000b1")


def _make_preset(**overrides) -> ModelPreset:
    defaults = dict(
        id=PRESET_ID,
        user_id=None,
        name="Global Primary",
        provider="openai",
        base_url="https://api.openai.com/v1",
        encrypted_key="encrypted-value",
        key_hint="sk-a...7890",
        model_name="gpt-4o-mini",
        catalog_provider_id=None,
        catalog_model_id=None,
        max_output_tokens=65535,
        capabilities={
            "temperature": True,
            "top_p": True,
            "reasoning": False,
            "thinking": False,
            "reasoning_efforts": [],
        },
        is_enabled=True,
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


def _audit_logs(mock_db) -> list[AdminAuditLog]:
    logs: list[AdminAuditLog] = []
    for call in mock_db.add.call_args_list:
        obj = call.args[0]
        if isinstance(obj, AdminAuditLog):
            logs.append(obj)
    return logs


@pytest.fixture
def admin_user() -> User:
    user = User()
    user.id = ADMIN_ID
    user.email = "admin@example.com"
    user.role = UserRole.ADMIN
    user.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    user.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return user


@pytest.fixture
async def admin_client(mock_db, admin_user):
    from httpx import ASGITransport, AsyncClient

    from app.db import get_db
    from app.deps import get_admin_user
    from tests.conftest import create_compat_test_app

    from app.routers import admin_model_presets

    app = create_compat_test_app(routers=(admin_model_presets.router,))

    async def _override_db():
        yield mock_db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_admin_user] = lambda: admin_user

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_admin_create_model_preset_writes_create_audit_log(admin_client, mock_db):
    """POST /admin/model-presets creates preset and writes model_preset.create audit."""

    async def _flush_side_effect():
        preset = mock_db.add.call_args_list[0].args[0]
        preset.id = PRESET_ID
        preset.created_at = datetime(2026, 2, 1, tzinfo=timezone.utc)
        preset.updated_at = datetime(2026, 2, 1, tzinfo=timezone.utc)
        preset.is_valid = False

    mock_db.flush = AsyncMock(side_effect=_flush_side_effect)

    with patch("app.services.admin.encrypt_api_key", return_value="cipher-text"), patch(
        "app.services.admin.make_key_hint", return_value="sk-a...7890"
    ):
        resp = await admin_client.post(
            "/api/v1/admin/model-presets",
            json={
                "name": "Global Image",
                "provider": "openai",
                "api_key": "sk-created",
                "model_name": "dall-e-3",
                "base_url": "https://api.openai.com/v1",
                "max_output_tokens": 4096,
                "capabilities": {
                    "temperature": False,
                    "top_p": False,
                    "reasoning": False,
                    "thinking": False,
                    "reasoning_efforts": [],
                },
                "preset_type": "image_generation",
                "input_price_per_million": 0.8,
                "cache_write_input_price_per_million": 0.2,
                "cache_read_input_price_per_million": 0.05,
                "output_price_per_million": 1.4,
            },
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["id"] == str(PRESET_ID)
    assert data["name"] == "Global Image"
    assert data["preset_type"] == "image_generation"
    assert data["input_price_per_million"] == 0.8
    assert data["cache_write_input_price_per_million"] == 0.2
    assert data["cache_read_input_price_per_million"] == 0.05
    assert data["output_price_per_million"] == 1.4
    assert data["is_global"] is True

    logs = _audit_logs(mock_db)
    assert len(logs) == 1
    assert logs[0].action == "model_preset.create"


@pytest.mark.asyncio
async def test_admin_list_model_presets(admin_client, mock_db):
    """GET /admin/model-presets returns global presets list."""
    preset = _make_preset(id=uuid.uuid4())
    mock_db.execute = AsyncMock(return_value=_make_scalars_result([preset]))

    resp = await admin_client.get("/api/v1/admin/model-presets")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["id"] == str(preset.id)
    assert data[0]["is_global"] is True


@pytest.mark.asyncio
async def test_admin_get_model_preset(admin_client, mock_db):
    """GET /admin/model-presets/{id} returns preset detail."""
    preset = _make_preset(id=PRESET_ID)
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(preset))

    resp = await admin_client.get(f"/api/v1/admin/model-presets/{PRESET_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == str(PRESET_ID)
    assert data["provider"] == "openai"


@pytest.mark.asyncio
async def test_admin_get_model_preset_missing_preset_returns_python_not_found(admin_client, mock_db):
    with patch(
        "app.routers.admin_model_presets.admin_service.get_model_preset",
        new=AsyncMock(side_effect=NotFoundError("Model preset not found")),
    ):
        resp = await admin_client.get(f"/api/v1/admin/model-presets/{PRESET_ID}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Model preset not found"


@pytest.mark.asyncio
async def test_admin_get_model_preset_missing_preset_materializes_rust_detail_when_candidate_write_enabled(
    admin_client,
    mock_db,
):
    with patch(
        "app.routers.admin_model_presets.admin_service.get_model_preset",
        new=AsyncMock(side_effect=NotFoundError("Model preset not found")),
    ), patch(
        "app.routers.admin_model_presets.rust_candidate_write_enabled",
        return_value=True,
    ), patch(
        "app.routers.admin_model_presets.materialize_candidate_model_preset_not_found_detail",
        new=AsyncMock(return_value={"status_code": 404, "detail": "Model Preset not found"}),
    ) as mock_materialize:
        resp = await admin_client.get(f"/api/v1/admin/model-presets/{PRESET_ID}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Model Preset not found"
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_admin_get_model_preset_missing_preset_maps_materialize_control_plane_error(
    admin_client,
    mock_db,
):
    with patch(
        "app.routers.admin_model_presets.admin_service.get_model_preset",
        new=AsyncMock(side_effect=NotFoundError("Model preset not found")),
    ), patch(
        "app.routers.admin_model_presets.rust_candidate_write_enabled",
        return_value=True,
    ), patch(
        "app.routers.admin_model_presets.materialize_candidate_model_preset_not_found_detail",
        new=AsyncMock(
            side_effect=CandidateWriteClientError(
                "rust failed",
                status_code=502,
                body={"error": "Rust model preset bridge unavailable"},
            )
        ),
    ):
        resp = await admin_client.get(f"/api/v1/admin/model-presets/{PRESET_ID}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust model preset bridge unavailable"


@pytest.mark.asyncio
async def test_admin_list_model_presets_maps_rust_control_plane_error(admin_client, mock_db):
    with patch(
        "app.routers.admin_model_presets.admin_service.list_model_presets",
        new=AsyncMock(
            side_effect=CandidateWriteClientError(
                "rust failed",
                status_code=502,
                body={"error": "Rust model preset bridge unavailable"},
            )
        ),
    ):
        resp = await admin_client.get("/api/v1/admin/model-presets")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust model preset bridge unavailable"


@pytest.mark.asyncio
async def test_admin_get_model_preset_maps_rust_control_plane_error(admin_client, mock_db):
    with patch(
        "app.routers.admin_model_presets.admin_service.get_model_preset",
        new=AsyncMock(
            side_effect=CandidateWriteClientError(
                "rust failed",
                status_code=502,
                body={"error": "Rust model preset bridge unavailable"},
            )
        ),
    ):
        resp = await admin_client.get(f"/api/v1/admin/model-presets/{PRESET_ID}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust model preset bridge unavailable"


@pytest.mark.asyncio
async def test_admin_update_model_preset_writes_update_audit_log(admin_client, mock_db):
    """PATCH /admin/model-presets/{id} updates preset and writes model_preset.update audit."""
    preset = _make_preset(id=PRESET_ID)
    mock_db.execute = AsyncMock(side_effect=[
        _make_scalar_result(preset),
        _make_scalars_result([]),
        _make_scalar_result(preset),
        _make_scalars_result([preset]),
        _make_scalars_result([]),
        _make_scalars_result([]),
    ])

    with patch("app.services.admin.encrypt_api_key", return_value="cipher-updated"), patch(
        "app.services.admin.make_key_hint", return_value="sk-u...1234"
    ), patch(
        "app.services.admin.reprice_model_preset_usage",
        new=AsyncMock(),
    ):
        resp = await admin_client.patch(
            f"/api/v1/admin/model-presets/{PRESET_ID}",
            json={
                "name": "Global Secondary",
                "api_key": "sk-updated",
                "model_name": "dall-e-3",
                "preset_type": "image_generation",
                "input_price_per_million": 1.8,
                "cache_write_input_price_per_million": 0.3,
                "cache_read_input_price_per_million": 0.12,
                "output_price_per_million": 2.1,
            },
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Global Secondary"
    assert data["model_name"] == "dall-e-3"
    assert data["preset_type"] == "image_generation"
    assert data["input_price_per_million"] == 1.8
    assert data["cache_write_input_price_per_million"] == 0.3
    assert data["cache_read_input_price_per_million"] == 0.12
    assert data["output_price_per_million"] == 2.1

    logs = _audit_logs(mock_db)
    assert len(logs) == 1
    assert logs[0].action == "model_preset.update"
    assert logs[0].detail["name"] == {"from": "Global Primary", "to": "Global Secondary"}
    assert logs[0].detail["api_key"] == {"updated": True}
    assert logs[0].detail["input_price_per_million"] == {"from": 1.25, "to": 1.8}
    assert logs[0].detail["cache_write_input_price_per_million"] == {
        "from": 0.15,
        "to": 0.3,
    }
    assert logs[0].detail["cache_read_input_price_per_million"] == {
        "from": 0.0,
        "to": 0.12,
    }


@pytest.mark.asyncio
async def test_admin_update_model_preset_rejects_task_default_type_mismatch(admin_client, mock_db):
    preset = _make_preset(
        id=PRESET_ID,
        model_name="dall-e-3",
        preset_type="image_generation",
    )
    mock_db.execute = AsyncMock(return_value=_make_scalars_result(["image_generation"]))

    with patch(
        "app.routers.admin_model_presets.admin_service.get_model_preset",
        new=AsyncMock(return_value=preset),
    ), patch(
        "app.routers.admin_model_presets.admin_service.update_model_preset",
        new=AsyncMock(),
    ) as mock_update:
        resp = await admin_client.patch(
            f"/api/v1/admin/model-presets/{PRESET_ID}",
            json={
                "model_name": "gpt-4o-mini",
                "preset_type": "text",
            },
        )

    assert resp.status_code == 409
    assert "task_type=image_generation" in resp.json()["detail"]
    mock_update.assert_not_awaited()


@pytest.mark.asyncio
async def test_admin_update_model_preset_missing_preset_materializes_rust_detail_when_candidate_write_enabled(
    admin_client,
    mock_db,
):
    with patch(
        "app.routers.admin_model_presets.admin_service.get_model_preset",
        new=AsyncMock(side_effect=NotFoundError("Model preset not found")),
    ), patch(
        "app.routers.admin_model_presets.rust_candidate_write_enabled",
        return_value=True,
    ), patch(
        "app.routers.admin_model_presets.materialize_candidate_model_preset_not_found_detail",
        new=AsyncMock(return_value={"status_code": 404, "detail": "Model Preset not found"}),
    ) as mock_materialize, patch(
        "app.routers.admin_model_presets.admin_service.update_model_preset",
        new=AsyncMock(),
    ) as mock_update:
        resp = await admin_client.patch(
            f"/api/v1/admin/model-presets/{PRESET_ID}",
            json={"name": "Updated"},
        )

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Model Preset not found"
    mock_materialize.assert_awaited_once_with()
    mock_update.assert_not_awaited()


@pytest.mark.asyncio
async def test_admin_delete_model_preset_writes_delete_audit_log(admin_client, mock_db):
    """DELETE /admin/model-presets/{id} deletes preset and writes model_preset.delete audit."""
    preset = _make_preset(id=PRESET_ID)
    mock_db.execute = AsyncMock(
        side_effect=[
            _make_scalar_result(preset),
            _make_scalar_result(preset),
            _make_scalars_result([]),
            MagicMock(),
            MagicMock(),
        ]
    )

    resp = await admin_client.delete(f"/api/v1/admin/model-presets/{PRESET_ID}")

    assert resp.status_code == 204
    mock_db.delete.assert_awaited_once_with(preset)

    logs = _audit_logs(mock_db)
    assert len(logs) == 1
    assert logs[0].action == "model_preset.delete"


@pytest.mark.asyncio
async def test_admin_validate_model_preset_persists_validation_result(admin_client, mock_db):
    """POST /admin/model-presets/{id}/validate persists is_valid flag."""
    preset = _make_preset(id=PRESET_ID, base_url="https://custom-gateway.example/v1", is_valid=False)
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(preset))

    with patch("app.routers.admin_model_presets.decrypt_api_key", return_value="sk-decrypted"), patch(
        "app.routers.admin_model_presets.validate_api_key",
        new=AsyncMock(return_value=(True, "API key is valid")),
    ) as mock_validate:
        resp = await admin_client.post(f"/api/v1/admin/model-presets/{PRESET_ID}/validate")

    assert resp.status_code == 200
    assert resp.json() == {
        "id": str(PRESET_ID),
        "is_valid": True,
        "message": "API key is valid",
    }
    assert preset.is_valid is True
    mock_db.commit.assert_awaited_once()
    mock_db.refresh.assert_awaited_once_with(preset)
    mock_validate.assert_awaited_once_with(
        "openai",
        "sk-decrypted",
        base_url="https://custom-gateway.example/v1",
    )


@pytest.mark.asyncio
async def test_admin_validate_model_preset_uses_rust_control_plane_contracts(admin_client, mock_db):
    preset = _make_preset(id=PRESET_ID, base_url="https://custom-gateway.example/v1", is_valid=False)
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(preset))

    with patch("app.routers.admin_model_presets.rust_candidate_write_enabled", return_value=True), patch(
        "app.routers.admin_model_presets.decrypt_api_key", return_value="sk-decrypted"
    ), patch(
        "app.routers.admin_model_presets.materialize_candidate_provider_validation_plan",
        new=AsyncMock(return_value={"custom_base_url_allowed": True}),
    ) as mock_plan, patch(
        "app.routers.admin_model_presets.validate_api_key",
        new=AsyncMock(return_value=(True, "API key is valid")),
    ) as mock_validate, patch(
        "app.routers.admin_model_presets.materialize_candidate_provider_validation_result",
        new=AsyncMock(return_value={"ok": True, "message": "API key is valid"}),
    ) as mock_result:
        resp = await admin_client.post(f"/api/v1/admin/model-presets/{PRESET_ID}/validate")

    assert resp.status_code == 200
    assert resp.json() == {
        "id": str(PRESET_ID),
        "is_valid": True,
        "message": "API key is valid",
    }
    assert preset.is_valid is True
    mock_db.commit.assert_awaited_once()
    mock_db.refresh.assert_awaited_once_with(preset)
    mock_plan.assert_awaited_once_with(
        provider="openai",
        base_url="https://custom-gateway.example/v1",
    )
    mock_validate.assert_awaited_once_with(
        "openai",
        "sk-decrypted",
        base_url="https://custom-gateway.example/v1",
    )
    mock_result.assert_awaited_once_with(status_code=200)


@pytest.mark.asyncio
async def test_admin_validate_model_preset_short_circuits_on_rust_plan_validation_error(admin_client, mock_db):
    preset = _make_preset(id=PRESET_ID, base_url="https://127.0.0.1:4000/v1", is_valid=False)
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(preset))

    with patch("app.routers.admin_model_presets.rust_candidate_write_enabled", return_value=True), patch(
        "app.routers.admin_model_presets.decrypt_api_key", return_value="sk-decrypted"
    ), patch(
        "app.routers.admin_model_presets.materialize_candidate_provider_validation_plan",
        new=AsyncMock(
            return_value={
                "custom_base_url_allowed": False,
                "validation_error": "Custom base_url validation blocks localhost and private network targets",
            }
        ),
    ) as mock_plan, patch(
        "app.routers.admin_model_presets.validate_api_key",
        new=AsyncMock(),
    ) as mock_validate, patch(
        "app.routers.admin_model_presets.materialize_candidate_provider_validation_result",
        new=AsyncMock(),
    ) as mock_result:
        resp = await admin_client.post(f"/api/v1/admin/model-presets/{PRESET_ID}/validate")

    assert resp.status_code == 200
    assert resp.json() == {
        "id": str(PRESET_ID),
        "is_valid": False,
        "message": "Custom base_url validation blocks localhost and private network targets",
    }
    assert preset.is_valid is False
    mock_db.commit.assert_awaited_once()
    mock_db.refresh.assert_awaited_once_with(preset)
    mock_plan.assert_awaited_once_with(
        provider="openai",
        base_url="https://127.0.0.1:4000/v1",
    )
    mock_validate.assert_not_awaited()
    mock_result.assert_not_awaited()


@pytest.mark.asyncio
async def test_admin_decrypt_model_preset_key(admin_client, mock_db):
    """POST /admin/model-presets/{id}/decrypt returns decrypted key."""
    preset = _make_preset(id=PRESET_ID, encrypted_key="cipher")
    mock_db.execute = AsyncMock(return_value=_make_scalar_result(preset))

    with patch("app.routers.admin_model_presets.decrypt_api_key", return_value="sk-decrypted"):
        resp = await admin_client.post(f"/api/v1/admin/model-presets/{PRESET_ID}/decrypt")

    assert resp.status_code == 200
    assert resp.json() == {
        "id": str(PRESET_ID),
        "api_key": "sk-decrypted",
    }


@pytest.mark.asyncio
async def test_admin_delete_model_preset_skips_prompt_template_conflict_checks(admin_client, mock_db):
    """DELETE /admin/model-presets/{id} ignores prompt-template refs because DB nulls them."""
    preset = _make_preset(id=PRESET_ID)
    mock_db.execute = AsyncMock(
        side_effect=[
            _make_scalar_result(preset),
            _make_scalar_result(preset),
            _make_scalars_result([]),
            MagicMock(),
            MagicMock(),
        ]
    )

    resp = await admin_client.delete(f"/api/v1/admin/model-presets/{PRESET_ID}")

    assert resp.status_code == 204
    assert mock_db.execute.await_count == 5
    mock_db.delete.assert_awaited_once_with(preset)


@pytest.mark.asyncio
async def test_admin_delete_model_preset_skips_prompt_scheme_conflict_checks(admin_client, mock_db):
    """DELETE /admin/model-presets/{id} ignores prompt-scheme refs because DB nulls them."""
    preset = _make_preset(id=PRESET_ID)
    mock_db.execute = AsyncMock(
        side_effect=[
            _make_scalar_result(preset),
            _make_scalar_result(preset),
            _make_scalars_result([]),
            MagicMock(),
            MagicMock(),
        ]
    )

    resp = await admin_client.delete(f"/api/v1/admin/model-presets/{PRESET_ID}")

    assert resp.status_code == 204
    assert mock_db.execute.await_count == 5
    mock_db.delete.assert_awaited_once_with(preset)


@pytest.mark.asyncio
async def test_admin_delete_model_preset_clears_task_defaults(admin_client, mock_db):
    """DELETE /admin/model-presets/{id} removes task defaults and the referenced preset."""
    preset = _make_preset(id=PRESET_ID)
    mock_db.execute = AsyncMock(
        side_effect=[
            _make_scalar_result(preset),
            _make_scalar_result(preset),
            _make_scalars_result(["main_chat", "vision"]),
            MagicMock(),
            MagicMock(),
        ]
    )

    resp = await admin_client.delete(f"/api/v1/admin/model-presets/{PRESET_ID}")

    assert resp.status_code == 204
    mock_db.delete.assert_awaited_once_with(preset)
    logs = _audit_logs(mock_db)
    assert logs[0].detail["cleared_task_defaults"] == ["main_chat", "vision"]


@pytest.mark.asyncio
async def test_admin_delete_model_preset_missing_preset_materializes_rust_detail_when_candidate_write_enabled(
    admin_client,
    mock_db,
):
    with patch(
        "app.routers.admin_model_presets.admin_service.get_model_preset",
        new=AsyncMock(side_effect=NotFoundError("Model preset not found")),
    ), patch(
        "app.routers.admin_model_presets.rust_candidate_write_enabled",
        return_value=True,
    ), patch(
        "app.routers.admin_model_presets.materialize_candidate_model_preset_not_found_detail",
        new=AsyncMock(return_value={"status_code": 404, "detail": "Model Preset not found"}),
    ) as mock_materialize, patch(
        "app.routers.admin_model_presets.admin_service.delete_model_preset",
        new=AsyncMock(),
    ) as mock_delete:
        resp = await admin_client.delete(f"/api/v1/admin/model-presets/{PRESET_ID}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Model Preset not found"
    mock_materialize.assert_awaited_once_with()
    mock_delete.assert_not_awaited()


@pytest.mark.asyncio
async def test_admin_validate_model_preset_missing_preset_materializes_rust_detail_when_candidate_write_enabled(
    admin_client,
    mock_db,
):
    with patch(
        "app.routers.admin_model_presets.admin_service.get_model_preset",
        new=AsyncMock(side_effect=NotFoundError("Model preset not found")),
    ), patch(
        "app.routers.admin_model_presets.rust_candidate_write_enabled",
        return_value=True,
    ), patch(
        "app.routers.admin_model_presets.materialize_candidate_model_preset_not_found_detail",
        new=AsyncMock(return_value={"status_code": 404, "detail": "Model Preset not found"}),
    ) as mock_materialize, patch(
        "app.routers.admin_model_presets.validate_api_key",
        new=AsyncMock(),
    ) as mock_validate:
        resp = await admin_client.post(f"/api/v1/admin/model-presets/{PRESET_ID}/validate")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Model Preset not found"
    mock_materialize.assert_awaited_once_with()
    mock_validate.assert_not_awaited()


@pytest.mark.asyncio
async def test_admin_decrypt_model_preset_missing_preset_materializes_rust_detail_when_candidate_write_enabled(
    admin_client,
    mock_db,
):
    with patch(
        "app.routers.admin_model_presets.admin_service.get_model_preset",
        new=AsyncMock(side_effect=NotFoundError("Model preset not found")),
    ), patch(
        "app.routers.admin_model_presets.rust_candidate_write_enabled",
        return_value=True,
    ), patch(
        "app.routers.admin_model_presets.materialize_candidate_model_preset_not_found_detail",
        new=AsyncMock(return_value={"status_code": 404, "detail": "Model Preset not found"}),
    ) as mock_materialize, patch(
        "app.routers.admin_model_presets.decrypt_api_key",
        return_value="sk-decrypted",
    ) as mock_decrypt:
        resp = await admin_client.post(f"/api/v1/admin/model-presets/{PRESET_ID}/decrypt")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Model Preset not found"
    mock_materialize.assert_awaited_once_with()
    mock_decrypt.assert_not_called()
