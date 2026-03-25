import json
from pathlib import Path

import pytest

from app.schemas.memory import MemoryToggleUpdate
from tests.conftest import make_character

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
TOGGLE_FIXTURE = json.loads(
    (FIXTURES_DIR / "character_memory_toggle_api_contracts.json").read_text()
)

TOGGLE_KEYS = tuple(TOGGLE_FIXTURE["default_state"].keys())


def _apply_toggle_request(current_state: dict, request: dict) -> dict:
    body = MemoryToggleUpdate.model_validate(request)
    updated = {**current_state}
    for key in TOGGLE_KEYS:
        value = getattr(body, key)
        if value is not None:
            updated[key] = value
    return updated


def _response_toggle_subset(state: dict) -> dict:
    character = make_character(**state)
    return {key: getattr(character, key) for key in TOGGLE_KEYS}


def test_character_memory_toggle_defaults_match_shared_truth_source():
    assert _response_toggle_subset(TOGGLE_FIXTURE["default_state"]) == TOGGLE_FIXTURE["default_state"]


@pytest.mark.parametrize("case", TOGGLE_FIXTURE["cases"], ids=lambda case: case["name"])
def test_character_memory_toggle_update_contract(case):
    updated = _apply_toggle_request(case["current_state"], case["request"])
    assert updated == case["expected_state"]
    assert _response_toggle_subset(updated) == case["expected_state"]
