import json
from pathlib import Path

import pytest

from tests.contracts.chat_contract_test_support import (
    collect_error_payload_events,
    event_payloads,
)

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
ERROR_PAYLOAD_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_error_payload_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_chat_error_payload_contract(monkeypatch, mock_db):
    events, stream_called = await collect_error_payload_events(monkeypatch, mock_db)
    assert [name for name, _ in events] == ERROR_PAYLOAD_FIXTURE["error_reply"]
    assert stream_called is False
    error_payload = event_payloads(events, "error")[0]
    assert (
        ERROR_PAYLOAD_FIXTURE["error_payload"]["error_contains"]
        in error_payload["error"]
    )
