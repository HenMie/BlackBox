import json
from pathlib import Path

import pytest

from app.services.model_preset import _canonicalize_stored_preset_type, _resolve_request_preset_type

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
MODEL_PRESET_FIXTURE = json.loads(
    (FIXTURES_DIR / "model_preset_contracts.json").read_text()
)


@pytest.mark.parametrize(
    "case",
    MODEL_PRESET_FIXTURE["request_filter_cases"],
    ids=lambda case: case["name"],
)
def test_model_preset_request_filter_contracts(case):
    assert _resolve_request_preset_type(case["input"]) == case["expected"]


@pytest.mark.parametrize(
    "case",
    MODEL_PRESET_FIXTURE["stored_type_cases"],
    ids=lambda case: case["name"],
)
def test_model_preset_stored_type_contracts(case):
    assert _canonicalize_stored_preset_type(
        case["preset_type"],
        case["provider"],
        case["model_name"],
    ) == case["expected"]


def test_model_preset_invalid_request_filter_contract():
    case = MODEL_PRESET_FIXTURE["invalid_request_filter"]
    with pytest.raises(Exception, match=case["message_contains"]):
        _resolve_request_preset_type(case["input"])
