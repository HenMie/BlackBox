import uuid

import pytest

from app.services.chat_message_repository import (
    ChatMessageValidationError,
    message_asset_references,
)


def test_message_asset_references_preserve_part_indexes():
    image_id = uuid.uuid4()
    sticker_id = uuid.uuid4()

    references = message_asset_references(
        [
            {"type": "text", "text": "hello"},
            {
                "type": "image",
                "image": "/media/image",
                "provider_metadata": {
                    "blackbox": {"media_asset_id": str(image_id)}
                },
            },
            {
                "type": "data-sticker",
                "data": {"media_asset_id": str(sticker_id)},
            },
        ]
    )

    assert references == ((1, image_id), (2, sticker_id))


def test_message_asset_references_reject_invalid_ids():
    with pytest.raises(ChatMessageValidationError, match="must be a UUID"):
        message_asset_references(
            [
                {
                    "type": "file",
                    "data": "/media/file",
                    "provider_metadata": {
                        "blackbox": {"media_asset_id": "not-a-uuid"}
                    },
                }
            ]
        )
