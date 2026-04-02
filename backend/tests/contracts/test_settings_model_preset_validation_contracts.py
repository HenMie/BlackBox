import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.exceptions import ValidationError
from app.services.model_config import expected_preset_type, validate_preset_matches_task
from app.services.model_preset import _canonicalize_stored_preset_type

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
SETTINGS_MODEL_FIXTURE = json.loads(
    (FIXTURES_DIR / "settings_model_preset_validation_contracts.json").read_text()
)


@pytest.mark.parametrize(
    "case",
    SETTINGS_MODEL_FIXTURE["cases"],
    ids=lambda case: case["name"],
)
@pytest.mark.asyncio
async def test_settings_model_preset_validation_contracts(case):
    actual_preset_type = _canonicalize_stored_preset_type(
        case["preset_type"],
        case["provider"],
        case["model_name"],
    )
    required_preset_type = expected_preset_type(case["task_type"])
    preset = SimpleNamespace(
        preset_type=case["preset_type"],
        provider=case["provider"],
        model_name=case["model_name"],
    )

    if case["expected"]["compatible"]:
        await validate_preset_matches_task(case["task_type"], preset)
        error = None
    else:
        with pytest.raises(ValidationError, match=case["expected"]["error"]):
            await validate_preset_matches_task(case["task_type"], preset)
        error = case["expected"]["error"]

    assert {
        "task_type": case["task_type"],
        "required_preset_type": required_preset_type,
        "actual_preset_type": actual_preset_type,
        "compatible": actual_preset_type == required_preset_type,
        "error": error,
    } == case["expected"]


def test_settings_model_preset_validation_invalid_task_contract():
    case = SETTINGS_MODEL_FIXTURE["invalid_task"]
    with pytest.raises(ValidationError, match=case["message_equals"]):
        expected_preset_type(case["task_type"])
