import json
from pathlib import Path

from app.schemas.memory import MemoryRebuildEstimate

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
ESTIMATE_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_memory_rebuild_estimate_contracts.json").read_text()
)


def test_memory_rebuild_estimate_contract_round_trips_fixture():
    payload = MemoryRebuildEstimate.model_validate(ESTIMATE_FIXTURE)
    assert payload.model_dump() == ESTIMATE_FIXTURE
