import json
from pathlib import Path

import pytest

from tests.contracts.chat_contract_test_support import (
    assert_subset,
    collect_memory_update_events,
    event_payloads,
)

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
MEMORY_UPDATE_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_memory_update_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_chat_memory_update_contract(monkeypatch, mock_db):
    events = await collect_memory_update_events(monkeypatch, mock_db)
    assert [name for name, _ in events] == MEMORY_UPDATE_FIXTURE["memory_update_reply"]
    memory_update = event_payloads(events, "memory_update")[0]
    assert_subset(
        memory_update,
        MEMORY_UPDATE_FIXTURE["memory_update"]["subset"],
        path="memory_update",
    )
