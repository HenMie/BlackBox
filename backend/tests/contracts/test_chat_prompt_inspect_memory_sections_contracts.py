import json
from pathlib import Path

import pytest

from tests.contracts.test_chat_hidden_memory_recall_contracts import (
    _assert_subset,
    _event_payloads,
    collect_hidden_memory_recall_events,
)

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
PROMPT_INSPECT_FIXTURE = json.loads(
    (
        FIXTURES_DIR / "chat_prompt_inspect_memory_sections_contracts.json"
    ).read_text()
)


@pytest.mark.asyncio
async def test_chat_prompt_inspect_memory_sections_contract(monkeypatch, mock_db):
    events = await collect_hidden_memory_recall_events(monkeypatch, mock_db)
    prompt_inspect = _event_payloads(events, "prompt_inspect")[0]
    section_keys = [section["key"] for section in prompt_inspect["sections"]]
    assert set(PROMPT_INSPECT_FIXTURE["section_keys_all_of"]).issubset(
        set(section_keys)
    )

    sections_by_key = {section["key"]: section for section in prompt_inspect["sections"]}
    for item in PROMPT_INSPECT_FIXTURE["section_expectations"]:
        _assert_subset(
            sections_by_key[item["key"]],
            item["subset"],
            path=f"prompt_inspect.sections[{item['key']}]",
        )
