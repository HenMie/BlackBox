"""model-presets 路由测试。"""

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.provider import ModelPreset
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
        is_valid=True,
        created_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 2, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    preset = ModelPreset()
    for key, value in defaults.items():
        setattr(preset, key, value)
    return preset


@pytest.mark.asyncio
async def test_create_preset(client, mock_db):
    """POST /api/v1/model-presets 成功创建预设。"""

    def _refresh_side_effect(obj):
        obj.id = PRESET_ID
        obj.user_id = USER_ID
        obj.name = "Primary"
        obj.provider = "openai"
        obj.base_url = "https://example.com/v1"
        obj.key_hint = "sk-a...7890"
        obj.model_name = "gpt-4o-mini"
        obj.preset_type = "text"
        obj.is_valid = True
        obj.created_at = datetime(2026, 2, 1, tzinfo=timezone.utc)
        obj.updated_at = datetime(2026, 2, 1, tzinfo=timezone.utc)

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    resp = await client.post("/api/v1/model-presets", json={
        "name": "Primary",
        "provider": "openai",
        "api_key": "sk-abcd1234",
        "model_name": "gpt-4o-mini",
        "base_url": "https://example.com/v1",
    })

    assert resp.status_code == 201
    data = resp.json()
    assert data["id"] == str(PRESET_ID)
    assert data["name"] == "Primary"
    assert data["provider"] == "openai"
    assert data["base_url"] == "https://example.com/v1"
    assert data["model_name"] == "gpt-4o-mini"


@pytest.mark.asyncio
async def test_create_preset_rejects_invalid_type(client, mock_db):
    """POST /api/v1/model-presets 对非法 preset_type 返回 400。"""
    resp = await client.post("/api/v1/model-presets", json={
        "name": "Bad Type",
        "provider": "openai",
        "api_key": "sk-abcd1234",
        "model_name": "gpt-4o-mini",
        "preset_type": "unknown_type",
    })

    assert resp.status_code == 400
    assert "Invalid preset_type" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_list_presets(client, mock_db):
    """GET /api/v1/model-presets 返回预设列表。"""
    presets = [_make_preset()]
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=presets)))
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get("/api/v1/model-presets")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["id"] == str(PRESET_ID)
    assert data[0]["provider"] == "openai"


@pytest.mark.asyncio
async def test_list_presets_normalizes_legacy_image_type_and_commits(client, mock_db):
    """GET /api/v1/model-presets 会把历史 image 类型规范化成 image_generation。"""
    legacy = _make_preset(
        provider="openai",
        model_name="dall-e-3",
        preset_type="image",
    )
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[legacy])))
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get("/api/v1/model-presets")

    assert resp.status_code == 200
    data = resp.json()
    assert data[0]["preset_type"] == "image_generation"
    assert legacy.preset_type == "image_generation"
    mock_db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_list_presets_can_filter_with_legacy_alias(client, mock_db):
    """GET /api/v1/model-presets?preset_type=image 应按 image_generation 过滤。"""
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
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[image_preset, text_preset])))
    filtered_result = MagicMock()
    filtered_result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[image_preset])))
    mock_db.execute = AsyncMock(side_effect=[result, filtered_result])

    resp = await client.get("/api/v1/model-presets?preset_type=image")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["id"] == str(image_preset.id)
    assert data[0]["preset_type"] == "image_generation"


@pytest.mark.asyncio
async def test_update_preset(client, mock_db):
    """PATCH /api/v1/model-presets/{id} 更新预设字段。"""
    preset = _make_preset()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=preset)
    mock_db.execute = AsyncMock(return_value=result)

    async def _refresh_side_effect(obj):
        obj.updated_at = datetime(2026, 2, 2, tzinfo=timezone.utc)

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    resp = await client.patch(f"/api/v1/model-presets/{PRESET_ID}", json={
        "name": "Secondary",
        "model_name": "gpt-4.1-mini",
        "base_url": "https://api.openai.com/v1",
    })

    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Secondary"
    assert data["model_name"] == "gpt-4.1-mini"
    assert data["base_url"] == "https://api.openai.com/v1"


@pytest.mark.asyncio
async def test_update_preset_rejects_invalid_type(client, mock_db):
    """PATCH /api/v1/model-presets/{id} 对非法 preset_type 返回 400。"""
    preset = _make_preset()
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=preset)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.patch(f"/api/v1/model-presets/{PRESET_ID}", json={
        "preset_type": "bad_type",
    })

    assert resp.status_code == 400
    assert "Invalid preset_type" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_delete_preset(client, mock_db):
    """DELETE /api/v1/model-presets/{id} 在未被引用时返回 204。"""
    preset = _make_preset()

    result_preset = MagicMock()
    result_preset.scalar_one_or_none = MagicMock(return_value=preset)
    result_ref = MagicMock()
    result_ref.scalar_one_or_none = MagicMock(return_value=None)

    mock_db.execute = AsyncMock(side_effect=[result_preset, result_ref])

    resp = await client.delete(f"/api/v1/model-presets/{PRESET_ID}")

    assert resp.status_code == 204


@pytest.mark.asyncio
async def test_delete_preset_conflict_when_referenced(client, mock_db):
    """DELETE /api/v1/model-presets/{id} 在被引用时返回 409。"""
    preset = _make_preset()

    result_preset = MagicMock()
    result_preset.scalar_one_or_none = MagicMock(return_value=preset)
    result_ref = MagicMock()
    result_ref.scalar_one_or_none = MagicMock(return_value=uuid.uuid4())

    mock_db.execute = AsyncMock(side_effect=[result_preset, result_ref])

    resp = await client.delete(f"/api/v1/model-presets/{PRESET_ID}")

    assert resp.status_code == 409
    assert "referenced" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_decrypt_preset_key(client, mock_db):
    """POST /api/v1/model-presets/{id}/decrypt 返回解密后的 API key。"""
    preset = _make_preset(encrypted_key="cipher-text")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=preset)
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.routers.model_presets.decrypt_api_key", return_value="sk-decrypted"):
        resp = await client.post(f"/api/v1/model-presets/{PRESET_ID}/decrypt")

    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == str(PRESET_ID)
    assert data["api_key"] == "sk-decrypted"


@pytest.mark.asyncio
async def test_validate_preset_uses_custom_base_url(client, mock_db):
    """POST /api/v1/model-presets/{id}/validate 应传递 preset.base_url 做校验。"""
    preset = _make_preset(base_url="https://custom-gateway.example/v1", encrypted_key="cipher-text")
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=preset)
    mock_db.execute = AsyncMock(return_value=result)

    with patch("app.routers.model_presets.decrypt_api_key", return_value="sk-decrypted"), \
         patch("app.routers.model_presets.validate_api_key", new=AsyncMock(return_value=(True, "API key is valid"))) as mock_validate:
        resp = await client.post(f"/api/v1/model-presets/{PRESET_ID}/validate")

    assert resp.status_code == 200
    mock_validate.assert_awaited_once_with(
        preset.provider,
        "sk-decrypted",
        base_url="https://custom-gateway.example/v1",
    )
