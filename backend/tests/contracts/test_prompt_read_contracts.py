import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.schemas.provider import ModelProfileResponse
from app.schemas.prompt import BlockResponse, TemplateResponse, TemplateWithBlocksResponse
from app.schemas.prompt_scheme import PromptSchemeResponse
from app.models.prompt import PromptBlock, PromptTemplate
from app.models.prompt_scheme import PromptScheme

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
PROMPT_READ_FIXTURE = json.loads((FIXTURES_DIR / "prompt_read_contracts.json").read_text())


def _dt(raw: str | None):
    if raw is None:
        return None
    return datetime.fromisoformat(raw.replace("Z", "+00:00"))


def _make_template(payload: dict) -> PromptTemplate:
    template = PromptTemplate()
    template.id = uuid.UUID(payload["id"])
    template.user_id = uuid.UUID(payload["user_id"])
    template.character_id = uuid.UUID(payload["character_id"]) if payload["character_id"] else None
    template.name = payload["name"]
    template.scope = payload["scope"]
    template.is_default = payload["is_default"]
    template.model_preset_id = (
        uuid.UUID(payload["model_preset_id"]) if payload["model_preset_id"] else None
    )
    template.temperature = payload["temperature"]
    template.top_p = payload["top_p"]
    template.max_tokens = payload["max_tokens"]
    template.reasoning_effort = payload["reasoning_effort"]
    template.enable_thinking = payload["enable_thinking"]
    template.created_at = _dt(payload["created_at"])
    template.updated_at = _dt(payload["updated_at"])
    return template


def _make_block(payload: dict) -> PromptBlock:
    block = PromptBlock()
    block.id = uuid.UUID(payload["id"])
    block.template_id = uuid.UUID(payload["template_id"])
    block.role = payload["role"]
    block.title = payload["title"]
    block.content = payload["content"]
    block.enabled = payload["enabled"]
    block.order_no = payload["order_no"]
    block.created_at = _dt(payload["created_at"])
    block.updated_at = _dt(payload["updated_at"])
    return block


def _make_scheme(payload: dict) -> PromptScheme:
    scheme = PromptScheme()
    scheme.id = uuid.UUID(payload["id"])
    scheme.user_id = uuid.UUID(payload["user_id"])
    scheme.name = payload["name"]
    scheme.scope = payload["scope"]
    scheme.template_id = uuid.UUID(payload["template_id"]) if payload["template_id"] else None
    scheme.model_preset_id = (
        uuid.UUID(payload["model_preset_id"]) if payload["model_preset_id"] else None
    )
    scheme.temperature = payload["temperature"]
    scheme.top_p = payload["top_p"]
    scheme.max_tokens = payload["max_tokens"]
    scheme.reasoning_effort = payload["reasoning_effort"]
    scheme.enable_thinking = payload["enable_thinking"]
    scheme.is_default = payload["is_default"]
    scheme.created_at = _dt(payload["created_at"])
    scheme.updated_at = _dt(payload["updated_at"])
    return scheme


def _serialize_template(payload: dict) -> dict:
    response = TemplateResponse.model_validate(_make_template(payload))
    response.bound_character_count = payload["bound_character_count"]
    return response.model_dump(mode="json")


def _serialize_template_detail(payload: dict) -> dict:
    response = TemplateWithBlocksResponse.model_validate(_make_template(payload))
    response.bound_character_count = payload["bound_character_count"]
    response.blocks = [BlockResponse.model_validate(_make_block(block)) for block in payload["blocks"]]
    return response.model_dump(mode="json")


def _serialize_scheme(payload: dict) -> dict:
    response = PromptSchemeResponse.model_validate(_make_scheme(payload))
    response.bound_character_count = payload["bound_character_count"]
    return response.model_dump(mode="json")


def _serialize_model_profile(payload: dict) -> dict:
    return ModelProfileResponse(**payload).model_dump(mode="json")


def test_prompt_template_list_read_contract_matches_shared_truth_source():
    payload = [_serialize_template(item) for item in PROMPT_READ_FIXTURE["template_list_response"]]

    assert payload == PROMPT_READ_FIXTURE["template_list_response"]


def test_prompt_template_detail_read_contract_matches_shared_truth_source():
    assert _serialize_template_detail(
        PROMPT_READ_FIXTURE["template_detail_response"]
    ) == PROMPT_READ_FIXTURE["template_detail_response"]


def test_prompt_scheme_list_read_contract_matches_shared_truth_source():
    payload = [_serialize_scheme(item) for item in PROMPT_READ_FIXTURE["scheme_list_response"]]

    assert payload == PROMPT_READ_FIXTURE["scheme_list_response"]


def test_prompt_scheme_detail_read_contract_matches_shared_truth_source():
    assert _serialize_scheme(PROMPT_READ_FIXTURE["scheme_detail_response"]) == PROMPT_READ_FIXTURE[
        "scheme_detail_response"
    ]


def test_settings_models_list_read_contract_matches_shared_truth_source():
    payload = [
        _serialize_model_profile(item) for item in PROMPT_READ_FIXTURE["settings_models_list_response"]
    ]

    assert payload == PROMPT_READ_FIXTURE["settings_models_list_response"]


def test_settings_model_detail_read_contract_matches_shared_truth_source():
    assert _serialize_model_profile(
        PROMPT_READ_FIXTURE["settings_model_detail_response"]
    ) == PROMPT_READ_FIXTURE["settings_model_detail_response"]
