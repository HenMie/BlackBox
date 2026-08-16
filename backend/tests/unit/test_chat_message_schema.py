import pytest
from pydantic import ValidationError

from app.schemas.chat_message import MessageUpsert


def test_structured_message_accepts_supported_parts():
    message = MessageUpsert.model_validate(
        {
            "role": "assistant",
            "status": "complete",
            "parts": [
                {"type": "reasoning", "text": "plan"},
                {"type": "text", "text": "answer"},
                {"type": "data-memory-recall", "data": {"count": 2}},
                {
                    "type": "source",
                    "id": "doc-1",
                    "source_type": "document",
                },
            ],
        }
    )

    assert [part.type for part in message.parts] == [
        "reasoning",
        "text",
        "data-memory-recall",
        "source",
    ]
    assert message.format_version == 1


@pytest.mark.parametrize(
    "part",
    [
        {"type": "data-unknown", "data": {}},
        {"type": "text", "text": "ok", "unexpected": True},
        {"type": "file", "data": "/file"},
    ],
)
def test_structured_message_rejects_unknown_or_malformed_parts(part):
    with pytest.raises(ValidationError):
        MessageUpsert.model_validate(
            {"role": "assistant", "status": "complete", "parts": [part]}
        )
