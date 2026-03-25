import json
from pathlib import Path

import pytest

from tests.contracts.chat_contract_test_support import (
    assert_subset,
    collect_table_edit_suggestion_events,
    event_payloads,
)

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
TABLE_EDIT_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_table_edit_suggestion_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_chat_table_edit_suggestion_contract(monkeypatch, mock_db):
    events = await collect_table_edit_suggestion_events(monkeypatch, mock_db)
    assert [name for name, _ in events] == TABLE_EDIT_FIXTURE["table_edit_reply"]
    suggestion = event_payloads(events, "table_edit_suggestion")[0]
    assert_subset(
        suggestion,
        TABLE_EDIT_FIXTURE["table_edit_suggestion"]["subset"],
        path="table_edit_suggestion",
    )

    instructions = suggestion["instructions"]
    assert [item["op"] for item in instructions] == TABLE_EDIT_FIXTURE[
        "table_edit_suggestion"
    ]["instruction_ops"]
    assert [item["table"] for item in instructions] == TABLE_EDIT_FIXTURE[
        "table_edit_suggestion"
    ]["instruction_tables"]
    assert [item["values"]["title"] for item in instructions] == TABLE_EDIT_FIXTURE[
        "table_edit_suggestion"
    ]["instruction_titles"]
