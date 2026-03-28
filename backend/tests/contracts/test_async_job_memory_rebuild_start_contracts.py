import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.schemas.memory import MemoryRebuildJobResponse, MemoryRebuildRequest

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
START_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_memory_rebuild_start_contracts.json").read_text()
)


def test_memory_rebuild_start_accepted_modes_match_shared_truth_source():
    assert START_FIXTURE["accepted_modes"] == ["vectors", "table_fill", "all"]


@pytest.mark.parametrize("case", START_FIXTURE["request_cases"], ids=lambda case: case["name"])
def test_memory_rebuild_start_request_contract(case):
    payload = MemoryRebuildRequest.model_validate(case["request"])
    assert payload.model_dump() == case["expected"]


@pytest.mark.parametrize("case", START_FIXTURE["invalid_cases"], ids=lambda case: case["name"])
def test_memory_rebuild_start_request_validation_contract(case):
    with pytest.raises(ValidationError) as excinfo:
        MemoryRebuildRequest.model_validate(case["request"])

    assert case["expected_error_contains"] in str(excinfo.value)


def test_memory_rebuild_start_response_contract_round_trips_fixture():
    payload = MemoryRebuildJobResponse.model_validate(START_FIXTURE["response_contract"])
    assert payload.model_dump(mode="json") == START_FIXTURE["response_contract"]
