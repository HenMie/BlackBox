import json
from pathlib import Path

import pytest

from tests.contracts.chat_contract_test_support import (
    assert_subset,
    collect_prompt_inspect_openai_events,
    event_payloads,
)

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
PROMPT_INSPECT_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_prompt_inspect_openai_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_chat_prompt_inspect_openai_contract(monkeypatch, mock_db):
    events = await collect_prompt_inspect_openai_events(monkeypatch, mock_db)
    prompt_inspect = event_payloads(events, "prompt_inspect")[0]
    assert_subset(
        prompt_inspect,
        PROMPT_INSPECT_FIXTURE["subset"],
        path="prompt_inspect",
    )

    section_keys = [section["key"] for section in prompt_inspect["sections"]]
    assert set(PROMPT_INSPECT_FIXTURE["section_keys_all_of"]).issubset(set(section_keys))
    assert not (
        set(PROMPT_INSPECT_FIXTURE["section_keys_none_of"]) & set(section_keys)
    )

    for item in PROMPT_INSPECT_FIXTURE["message_index_expectations"]:
        assert_subset(
            prompt_inspect["messages"][item["index"]],
            item["subset"],
            path=f"prompt_inspect.messages[{item['index']}]",
        )
