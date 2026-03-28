import json
from pathlib import Path

from tests.conftest import CHAR_ID

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
PAYLOAD_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_memory_rebuild_payload_contracts.json").read_text()
)


def _build_start_payload(mode: str, start_from: int | None) -> dict:
    return {
        "character_id": str(CHAR_ID),
        "mode": mode,
        "start_from": start_from if start_from is not None else 0,
    }


def _apply_cancel_payload(payload: dict, discard: bool) -> dict:
    updated = dict(payload)
    if discard:
        updated["cancel_discard"] = True
    return updated


def test_memory_rebuild_start_payload_contract():
    case = PAYLOAD_FIXTURE["start_payload"]
    actual = _build_start_payload(case["input"]["mode"], case["input"]["start_from"])
    assert actual == case["expected"]


def test_memory_rebuild_start_payload_defaults_zero_offset():
    case = PAYLOAD_FIXTURE["default_start_payload"]
    actual = _build_start_payload(case["input"]["mode"], case["input"]["start_from"])
    assert actual == case["expected"]


def test_memory_rebuild_cancel_payload_contract():
    case = PAYLOAD_FIXTURE["cancel_payload"]
    actual = _apply_cancel_payload(case["input"], case["discard"])
    assert actual == case["expected"]


def test_memory_rebuild_cancel_payload_noop_without_discard():
    case = PAYLOAD_FIXTURE["cancel_payload_noop"]
    actual = _apply_cancel_payload(case["input"], case["discard"])
    assert actual == case["expected"]
