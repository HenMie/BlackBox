from pathlib import Path
import json

import pytest

from tests.contracts.chat_contract_test_support import (
    assert_subset,
    collect_visible_memory_recall_progress_success_events,
)

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
SUCCESS_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_visible_memory_recall_progress_success_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_chat_visible_memory_recall_progress_success_contract(
    monkeypatch,
    mock_db,
):
    recall_events = await collect_visible_memory_recall_progress_success_events(
        monkeypatch, mock_db
    )
    step_order = [event["step"] for event in recall_events]
    assert step_order == SUCCESS_FIXTURE["memory_recall_steps"]

    by_step = {event["step"]: event for event in recall_events}

    for item in SUCCESS_FIXTURE["step_expectations"]:
        actual = {
            "status": by_step[item["step"]]["status"],
            "detail": by_step[item["step"]]["detail"],
        }
        assert_subset(
            actual,
            item["subset"],
            path=f"memory_recall_progress[{item['step']}]",
        )

    assert_subset(
        by_step["done"],
        SUCCESS_FIXTURE["done_subset"],
        path="memory_recall_progress[done]",
    )
