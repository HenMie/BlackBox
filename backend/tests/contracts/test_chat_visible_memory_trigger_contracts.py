import json
from pathlib import Path

import pytest

from tests.contracts.chat_contract_test_support import (
    assert_subset,
    collect_visible_memory_trigger_events,
)

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
VISIBLE_TRIGGER_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_visible_memory_trigger_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_chat_visible_memory_trigger_contract(monkeypatch, mock_db):
    events = await collect_visible_memory_trigger_events(monkeypatch, mock_db)

    event_names = [name for name, _ in events]
    assert event_names == VISIBLE_TRIGGER_FIXTURE["visible_memory_trigger_reply"]

    recall_steps = [
        data["step"] for name, data in events if name == "memory_recall_progress"
    ]
    assert recall_steps == VISIBLE_TRIGGER_FIXTURE["memory_recall_steps"]

    memory_trigger = next(data for name, data in events if name == "memory_trigger")
    contract = VISIBLE_TRIGGER_FIXTURE["memory_trigger"]
    assert_subset(memory_trigger, contract["subset"], path="memory_trigger")
    assert set(contract["loaded_tables_all_of"]).issubset(
        set(memory_trigger["loaded_tables"])
    )
