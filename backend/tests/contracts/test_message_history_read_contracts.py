import json
from pathlib import Path

from app.schemas.chat_message import MessageHistoryPage


FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
MESSAGE_HISTORY_READ_FIXTURE = json.loads(
    (FIXTURES_DIR / "message_history_read_contracts.json").read_text()
)


def test_message_history_read_contract_matches_shared_truth_source():
    page = MessageHistoryPage.model_validate(MESSAGE_HISTORY_READ_FIXTURE)

    assert page.model_dump(mode="json") == MESSAGE_HISTORY_READ_FIXTURE
