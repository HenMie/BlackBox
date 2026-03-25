import json
import uuid
from pathlib import Path

import pytest

from tests.contracts.chat_contract_test_support import (
    assert_subset,
    collect_message_start_regeneration_events,
    event_payloads,
)

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
MESSAGE_START_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_message_start_regeneration_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_chat_message_start_regeneration_contract(monkeypatch, mock_db):
    regen_group_id = uuid.UUID(MESSAGE_START_FIXTURE["subset"]["regen_group_id"])
    events = await collect_message_start_regeneration_events(
        monkeypatch,
        mock_db,
        regen_group_id=regen_group_id,
    )
    start_payload = event_payloads(events, "message_start")[0]
    assert_subset(start_payload, MESSAGE_START_FIXTURE["subset"], path="message_start")
    assert set(MESSAGE_START_FIXTURE["required_keys"]).issubset(start_payload.keys())
