import json
from pathlib import Path

import pytest

from tests.contracts.chat_contract_test_support import (
    assert_subset,
    collect_thinking_reply_events,
    event_payloads,
)

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
THINKING_REPLY_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_thinking_reply_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_chat_thinking_reply_contract(monkeypatch, mock_db):
    events = await collect_thinking_reply_events(monkeypatch, mock_db)
    assert [name for name, _ in events] == THINKING_REPLY_FIXTURE["thinking_reply"]
    thinking_payload = event_payloads(events, "thinking_chunk")[0]
    assert_subset(thinking_payload, THINKING_REPLY_FIXTURE["thinking_chunk"]["subset"])
