import json
import uuid
from datetime import datetime
from pathlib import Path

from app.models.provider import ModelPreset
from app.schemas.model_preset import ModelPresetResponse

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
MODEL_PRESET_READ_FIXTURE = json.loads(
    (FIXTURES_DIR / "model_preset_read_contracts.json").read_text()
)


def _make_preset(payload: dict) -> ModelPreset:
    preset = ModelPreset()
    preset.id = uuid.UUID(payload["id"])
    preset.user_id = None if payload["is_global"] else uuid.UUID("00000000-0000-0000-0000-000000000001")
    preset.name = payload["name"]
    preset.provider = payload["provider"]
    preset.base_url = payload["base_url"]
    preset.key_hint = payload["key_hint"]
    preset.model_name = payload["model_name"]
    preset.catalog_provider_id = payload["catalog_provider_id"]
    preset.catalog_model_id = payload["catalog_model_id"]
    preset.max_output_tokens = payload["max_output_tokens"]
    preset.capabilities = payload["capabilities"]
    preset.is_enabled = payload["is_enabled"]
    preset.preset_type = payload["preset_type"]
    preset.input_price_per_million = payload["input_price_per_million"]
    preset.cache_write_input_price_per_million = payload["cache_write_input_price_per_million"]
    preset.cache_read_input_price_per_million = payload["cache_read_input_price_per_million"]
    preset.output_price_per_million = payload["output_price_per_million"]
    preset.is_valid = payload["is_valid"]
    preset.created_at = datetime.fromisoformat(payload["created_at"].replace("Z", "+00:00"))
    preset.updated_at = datetime.fromisoformat(payload["updated_at"].replace("Z", "+00:00"))
    return preset


def _serialize(payload: dict) -> dict:
    return ModelPresetResponse.model_validate(_make_preset(payload)).model_dump(mode="json")


def test_model_preset_list_read_contract_matches_shared_truth_source():
    payload = [_serialize(item) for item in MODEL_PRESET_READ_FIXTURE["list_response"]]

    assert payload == MODEL_PRESET_READ_FIXTURE["list_response"]


def test_model_preset_detail_read_contract_matches_shared_truth_source():
    assert _serialize(MODEL_PRESET_READ_FIXTURE["detail_response"]) == MODEL_PRESET_READ_FIXTURE[
        "detail_response"
    ]
