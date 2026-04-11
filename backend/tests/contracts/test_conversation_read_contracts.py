import json
import uuid
from pathlib import Path

from app.schemas.conversation import ConversationResponse
from tests.conftest import make_conversation

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
CONVERSATION_READ_FIXTURE = json.loads(
    (FIXTURES_DIR / "conversation_read_contracts.json").read_text()
)


def _conversation_from_fixture(payload: dict):
    return make_conversation(
        id=uuid.UUID(payload["id"]),
        character_id=uuid.UUID(payload["character_id"]),
        title=payload["title"],
        status=payload["status"],
        user_profile_id=uuid.UUID(payload["user_profile_id"]),
    )


def _response_payload(conversation, *, user_profile_name: str, message_count: int, last_message_content):
    return ConversationResponse.model_validate(
        {
            "id": conversation.id,
            "created_at": conversation.created_at,
            "updated_at": conversation.updated_at,
            "character_id": conversation.character_id,
            "title": conversation.title,
            "status": conversation.status,
            "user_profile_id": conversation.user_profile_id,
            "user_profile_name": user_profile_name,
            "last_message_content": last_message_content,
            "message_count": message_count,
        }
    ).model_dump(mode="json")


def test_conversation_list_read_contract_matches_shared_truth_source():
    payload = []
    for item in CONVERSATION_READ_FIXTURE["list_response"]:
        conversation = _conversation_from_fixture(item)
        payload.append(
            _response_payload(
                conversation,
                user_profile_name=item["user_profile_name"],
                message_count=item["message_count"],
                last_message_content=item["last_message_content"],
            )
        )

    assert payload == CONVERSATION_READ_FIXTURE["list_response"]


def test_conversation_detail_read_contract_matches_shared_truth_source():
    item = CONVERSATION_READ_FIXTURE["detail_response"]
    conversation = _conversation_from_fixture(item)

    assert (
        _response_payload(
            conversation,
            user_profile_name=item["user_profile_name"],
            message_count=item["message_count"],
            last_message_content=item["last_message_content"],
        )
        == item
    )
