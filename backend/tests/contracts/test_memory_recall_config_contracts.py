import json
import re
from pathlib import Path

import pytest

from app.schemas.character import MEMORY_RECALL_CONFIG_DEFAULTS, normalize_memory_recall_config

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
RECALL_FIXTURE = json.loads(
    (FIXTURES_DIR / "memory_recall_config_contracts.json").read_text()
)


def _normalized_subset(config: dict) -> dict:
    return {key: config[key] for key in RECALL_FIXTURE["defaults"]}


def _assert_expected_subset(actual: dict, expected: dict) -> None:
    assert _normalized_subset(actual) == expected


def test_memory_recall_config_defaults_match_shared_truth_source():
    assert _normalized_subset(MEMORY_RECALL_CONFIG_DEFAULTS) == RECALL_FIXTURE["defaults"]


def test_memory_recall_config_legacy_alias_metadata_matches_truth_source():
    aliases = RECALL_FIXTURE["legacy_aliases"]
    assert aliases["vector_top_k"] == "chat_recall_k"
    assert aliases["structured_top_k"] == [
        "characters_recall_k",
        "events_recall_k",
        "tasks_recall_k",
    ]
    assert aliases["summary_skip_turns"] == "recent_summary_skip_turns"
    assert aliases["summary_load_turns"] == "recent_summary_load_turns"


@pytest.mark.parametrize(
    "case",
    RECALL_FIXTURE["normalization_cases"],
    ids=lambda case: case["name"],
)
def test_memory_recall_config_normalization_contract(case):
    normalized = normalize_memory_recall_config(case["input"]).model_dump()
    _assert_expected_subset(normalized, case["expected"])


@pytest.mark.parametrize(
    "case",
    RECALL_FIXTURE["validation_cases"],
    ids=lambda case: case["name"],
)
def test_memory_recall_config_validation_contract(case):
    with pytest.raises(ValueError, match=re.escape(case["expected_error"])):
        normalize_memory_recall_config(case["input"])
