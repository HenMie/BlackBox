from pathlib import Path
import json

import pytest

from tests.contracts.chat_contract_test_support import (
    assert_subset,
    collect_visible_memory_recall_progress_error_events,
)

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
ERROR_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_visible_memory_recall_progress_error_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_chat_visible_memory_recall_progress_error_contract(
    monkeypatch,
    mock_db,
):
    recall_events = await collect_visible_memory_recall_progress_error_events(
        monkeypatch, mock_db
    )
    by_step = {event["step"]: event for event in recall_events}
    assert set(by_step) >= {"query_rewrite", "embedding", "structured_retrieval", "done"}
    for item in ERROR_FIXTURE["step_expectations"]:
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
        ERROR_FIXTURE["done_subset"],
        path="memory_recall_progress[done]",
    )
