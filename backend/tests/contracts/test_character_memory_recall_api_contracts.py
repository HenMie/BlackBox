import json
from pathlib import Path

import pytest

from app.schemas.character import (
    CharacterCreate,
    CharacterResponse,
    CharacterUpdate,
    MEMORY_RECALL_CONFIG_DEFAULTS,
)
from tests.conftest import make_character

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
API_FIXTURE = json.loads(
    (FIXTURES_DIR / "character_memory_recall_api_contracts.json").read_text()
)


def _response_payload(stored_config):
    character = make_character(memory_recall_config=stored_config)
    model = CharacterResponse.model_validate(character)
    return model.model_dump()["memory_recall_config"]


def _simulate_create_write_payload(request: dict) -> dict:
    body = CharacterCreate.model_validate(request)
    create_data = body.model_dump()
    if create_data.get("memory_recall_config") is None:
        create_data["memory_recall_config"] = {**MEMORY_RECALL_CONFIG_DEFAULTS}
    return create_data["memory_recall_config"]


def _simulate_update_write_payload(request: dict) -> dict:
    body = CharacterUpdate.model_validate(request)
    update_data = body.model_dump(exclude_unset=True)
    if "memory_recall_config" in update_data and update_data["memory_recall_config"] is None:
        update_data["memory_recall_config"] = {**MEMORY_RECALL_CONFIG_DEFAULTS}
    return update_data


def test_character_memory_recall_api_defaults_match_shared_truth_source():
    assert MEMORY_RECALL_CONFIG_DEFAULTS == API_FIXTURE["defaults"]


@pytest.mark.parametrize("case", API_FIXTURE["create_cases"], ids=lambda case: case["name"])
def test_character_create_memory_recall_contract(case):
    write_payload = _simulate_create_write_payload(case["request"])

    assert write_payload == case["expected_write"]
    assert _response_payload(write_payload) == case["expected_response"]


@pytest.mark.parametrize("case", API_FIXTURE["update_cases"], ids=lambda case: case["name"])
def test_character_update_memory_recall_contract(case):
    update_data = _simulate_update_write_payload(case["request"])
    expected_kind = case["expected_write_kind"]

    if expected_kind == "omitted":
        assert "memory_recall_config" not in update_data
        stored_config = case["existing_stored"]
    else:
        assert update_data["memory_recall_config"] == case["expected_write"]
        stored_config = update_data["memory_recall_config"]

    assert _response_payload(stored_config) == case["expected_response"]


@pytest.mark.parametrize(
    "case",
    API_FIXTURE["response_round_trip_cases"],
    ids=lambda case: case["name"],
)
def test_character_response_memory_recall_round_trip_contract(case):
    assert _response_payload(case["stored"]) == case["expected"]
