import json
from pathlib import Path

from app.schemas.conversation import MessagePage, MessageResponse
from tests.conftest import make_message

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
MESSAGE_HISTORY_READ_FIXTURE = json.loads(
    (FIXTURES_DIR / "message_history_read_contracts.json").read_text()
)


def _message_payload(payload: dict) -> dict:
    message = make_message(
        id=payload["id"],
        conversation_id=payload["conversation_id"],
        parent_id=payload["parent_id"],
        regen_group_id=payload["regen_group_id"],
        role=payload["role"],
        content=payload["content"],
        is_active=payload["is_active"],
        is_deleted=payload["is_deleted"],
        created_at=payload["created_at"],
    )
    message.thinking = payload["thinking"]
    message.metadata_ = payload["metadata"]

    return MessageResponse.model_validate(
        {
            "id": message.id,
            "created_at": message.created_at,
            "conversation_id": message.conversation_id,
            "parent_id": message.parent_id,
            "regen_group_id": message.regen_group_id,
            "role": message.role,
            "content": message.content,
            "is_active": message.is_active,
            "is_deleted": message.is_deleted,
            "thinking": message.thinking,
            "metadata": message.metadata_,
            "media": payload["media"],
        }
    ).model_dump(mode="json")


def test_message_history_read_contract_matches_shared_truth_source():
    page = MessagePage.model_validate(
        {
            "messages": [_message_payload(item) for item in MESSAGE_HISTORY_READ_FIXTURE["messages"]],
            "next_cursor": MESSAGE_HISTORY_READ_FIXTURE["next_cursor"],
            "has_more": MESSAGE_HISTORY_READ_FIXTURE["has_more"],
        }
    )

    assert page.model_dump(mode="json") == MESSAGE_HISTORY_READ_FIXTURE
