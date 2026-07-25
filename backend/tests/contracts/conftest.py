import uuid
from unittest.mock import MagicMock

import pytest

from app.services import chat as chat_module
from tests.conftest import make_message


@pytest.fixture(autouse=True)
def isolate_chat_contracts_from_branch_locking(monkeypatch):
    async def create_assistant_message(
        db,
        *,
        conversation_id,
        parent_id,
        regen_group_id,
    ):
        await db.execute(MagicMock())
        message = make_message(
            id=uuid.uuid4(),
            conversation_id=conversation_id,
            parent_id=parent_id,
            regen_group_id=regen_group_id,
            role="assistant",
            content="",
        )
        db.add(message)
        await db.flush()
        return message

    monkeypatch.setattr(
        chat_module,
        "create_active_assistant_message",
        create_assistant_message,
    )
