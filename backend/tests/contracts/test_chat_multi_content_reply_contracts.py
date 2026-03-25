import json
from pathlib import Path

import pytest

from tests.contracts.chat_contract_test_support import (
    collect_multi_content_reply_events,
    event_payloads,
)

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
MULTI_CONTENT_REPLY_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_multi_content_reply_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_chat_multi_content_reply_contract(monkeypatch, mock_db):
    events = await collect_multi_content_reply_events(monkeypatch, mock_db)
    assert [name for name, _ in events] == MULTI_CONTENT_REPLY_FIXTURE["multi_content_reply"]
    content_chunks = [
        payload["content"] for payload in event_payloads(events, "content_chunk")
    ]
    assert (
        content_chunks
        == MULTI_CONTENT_REPLY_FIXTURE["multi_content_chunks"]["content_sequence"]
    )
