import json
from pathlib import Path

from app.schemas.memory import MemoryRebuildEstimate
from app.services.memory_rebuild import _build_table_fill_batches

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
ESTIMATE_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_memory_rebuild_estimate_contracts.json").read_text()
)


def test_memory_rebuild_estimate_contract_round_trips_fixture():
    payload = MemoryRebuildEstimate.model_validate(ESTIMATE_FIXTURE)
    assert payload.model_dump() == ESTIMATE_FIXTURE


def test_memory_rebuild_estimate_fixture_matches_python_batch_truth():
    window = max(2, ESTIMATE_FIXTURE["context_depth"] * 2)
    step = max(2, ESTIMATE_FIXTURE["update_frequency"] * 2)

    assert len(_build_table_fill_batches(ESTIMATE_FIXTURE["message_count"], window, step)) == ESTIMATE_FIXTURE[
        "table_fill_batches"
    ]
