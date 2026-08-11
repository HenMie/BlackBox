"""Tests for the conversations router (CRUD + branches, skipping SSE)."""

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.dialects import postgresql
from starlette.responses import Response

from app.services.message_branch import (
    effective_active_message_ids_query,
    effective_user_message_ids_query,
)
from app.services.rust_candidate_write import CandidateWriteClientError
from tests.conftest import (
    USER_ID,
    CHAR_ID,
    CONV_ID,
    MSG_ID,
    PROFILE_ID,
    make_conversation,
    make_message,
)


def test_effective_active_message_ids_query_has_scoped_recursive_filters():
    query = effective_active_message_ids_query(CONV_ID)
    sql = str(
        query.select()
        .compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )

    assert "WITH RECURSIVE effective_active_messages" in sql
    assert f"messages.conversation_id = '{CONV_ID}'" in sql
    assert "messages.parent_id IS NULL" in sql
    assert "messages.is_active = true" in sql
    assert "messages.is_deleted = false" in sql
    assert "messages_1.parent_id = effective_active_messages.id" in sql
    assert f"messages_1.conversation_id = '{CONV_ID}'" in sql
    assert "messages_1.is_active = true" in sql
    assert "messages_1.is_deleted = false" in sql


def test_effective_user_message_ids_query_scopes_owned_recursive_chains():
    conversation_ids = [CONV_ID, uuid.uuid4()]
    query = effective_user_message_ids_query(USER_ID, conversation_ids)
    sql = str(
        query.select().compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )

    assert "WITH RECURSIVE effective_active_messages" in sql
    assert "JOIN conversations" in sql
    assert f"conversations.user_id = '{USER_ID}'" in sql
    assert "conversations.id IN" in sql
    assert all(str(conversation_id) in sql for conversation_id in conversation_ids)
    assert "messages.parent_id IS NULL" in sql
    assert "messages.is_active = true" in sql
    assert "messages.is_deleted = false" in sql
    assert "messages_1.parent_id = effective_active_messages.id" in sql
    assert (
        "messages_1.conversation_id = effective_active_messages.conversation_id"
        in sql
    )
    assert "messages_1.is_active = true" in sql
    assert "messages_1.is_deleted = false" in sql
    assert "conversations.status" not in sql


@pytest.mark.asyncio
async def test_create_conversation(client, mock_db):
    """POST /api/v1/conversations creates a conversation and returns 201."""
    profile = MagicMock()
    profile.id = PROFILE_ID
    profile.username = "Default Profile"

    profile_result = MagicMock()
    profile_result.scalar_one_or_none = MagicMock(return_value=profile)
    mock_db.execute = AsyncMock(return_value=profile_result)

    def _refresh_side_effect(obj):
        obj.id = CONV_ID
        obj.user_id = USER_ID
        obj.character_id = CHAR_ID
        obj.title = "My Conversation"
        obj.status = "active"
        obj.user_profile_id = PROFILE_ID
        from datetime import datetime, timezone
        obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        obj.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    resp = await client.post("/api/v1/conversations", json={
        "character_id": str(CHAR_ID),
        "title": "My Conversation",
        "user_profile_id": str(PROFILE_ID),
    })

    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "My Conversation"
    assert data["status"] == "active"
    assert data["user_profile_id"] == str(PROFILE_ID)
    assert data["user_profile_name"] == "Default Profile"


@pytest.mark.asyncio
async def test_create_conversation_rejects_unowned_character(client, mock_db):
    missing_character = MagicMock()
    missing_character.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=missing_character)

    response = await client.post("/api/v1/conversations", json={
        "character_id": str(uuid.uuid4()),
        "title": "Unowned Character",
        "user_profile_id": str(PROFILE_ID),
    })

    assert response.status_code == 404
    assert response.json()["detail"] == "Ai Character not found"
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()

    ownership_statement = mock_db.execute.await_args.args[0]
    ownership_sql = str(
        ownership_statement.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={"literal_binds": True},
        )
    )
    assert "ai_characters.id" in ownership_sql
    assert f"ai_characters.user_id = '{USER_ID}'" in ownership_sql


@pytest.mark.asyncio
async def test_create_conversation_candidate_write_preflights_before_python_insert(
    client,
    mock_db,
):
    profile = MagicMock()
    profile.id = PROFILE_ID
    profile.username = "Default Profile"

    profile_result = MagicMock()
    profile_result.scalar_one_or_none = MagicMock(return_value=profile)

    events: list[str] = []

    async def _execute_side_effect(*_args, **_kwargs):
        events.append("execute")
        return profile_result

    async def _preflight_side_effect(*, user_id, create_fields):
        events.append("preflight")
        assert user_id == USER_ID
        assert create_fields == ["character_id", "title", "user_profile_id"]
        return {
            "create_allowed": True,
            "non_mutating": True,
            "create_fields": create_fields,
        }

    def _add_side_effect(_obj):
        events.append("add")

    async def _commit_side_effect():
        events.append("commit")

    def _refresh_side_effect(obj):
        obj.id = CONV_ID
        obj.user_id = USER_ID
        obj.character_id = CHAR_ID
        obj.title = "My Conversation"
        obj.status = "active"
        obj.user_profile_id = PROFILE_ID
        from datetime import datetime, timezone
        obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        obj.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    mock_db.execute = AsyncMock(side_effect=_execute_side_effect)
    mock_db.add = MagicMock(side_effect=_add_side_effect)
    mock_db.commit = AsyncMock(side_effect=_commit_side_effect)
    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.preflight_candidate_conversation_create",
            new=AsyncMock(side_effect=_preflight_side_effect),
        ) as mock_preflight,
    ):
        resp = await client.post("/api/v1/conversations", json={
            "character_id": str(CHAR_ID),
            "title": "My Conversation",
            "user_profile_id": str(PROFILE_ID),
        })

    assert resp.status_code == 201
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        create_fields=["character_id", "title", "user_profile_id"],
    )
    assert events[:5] == ["execute", "execute", "preflight", "add", "commit"]


@pytest.mark.asyncio
async def test_create_conversation_maps_candidate_preflight_error_before_python_insert(
    client,
    mock_db,
):
    profile = MagicMock()
    profile.id = PROFILE_ID
    profile.username = "Default Profile"

    profile_result = MagicMock()
    profile_result.scalar_one_or_none = MagicMock(return_value=profile)
    mock_db.execute = AsyncMock(return_value=profile_result)

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.preflight_candidate_conversation_create",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "preflight failed",
                    status_code=422,
                    body={"error": "Invalid conversation create field"},
                )
            ),
        ) as mock_preflight,
    ):
        resp = await client.post("/api/v1/conversations", json={
            "character_id": str(CHAR_ID),
            "title": "My Conversation",
            "user_profile_id": str(PROFILE_ID),
        })

    assert resp.status_code == 422
    assert resp.json()["detail"] == "Invalid conversation create field"
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        create_fields=["character_id", "title", "user_profile_id"],
    )
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_list_conversations(client, mock_db):
    """GET /api/v1/conversations returns a list with last_message_content."""
    convs = [make_conversation(), make_conversation(id=uuid.uuid4(), title="Second")]

    # First execute: conversation query -> .scalars().all()
    conv_result = MagicMock()
    conv_result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=convs)))

    # Second execute: last message query -> .all() returns Row-like tuples
    msg_row = MagicMock()
    msg_row.conversation_id = convs[0].id
    msg_row.content = "Hello from last message"
    msg_result = MagicMock()
    msg_result.all = MagicMock(return_value=[msg_row])

    # Third execute: message count query -> .all() returns Row-like tuples
    count_row = MagicMock()
    count_row.conversation_id = convs[0].id
    count_row.cnt = 3
    count_result = MagicMock()
    count_result.all = MagicMock(return_value=[count_row])

    profile_row = (PROFILE_ID, "Default Profile")
    profile_result = MagicMock()
    profile_result.all = MagicMock(return_value=[profile_row])

    mock_db.execute = AsyncMock(
        side_effect=[conv_result, profile_result, msg_result, count_result]
    )

    resp = await client.get("/api/v1/conversations")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    data_by_id = {item["id"]: item for item in data}

    assert data_by_id[str(convs[0].id)]["last_message_content"] == "Hello from last message"
    assert data_by_id[str(convs[1].id)]["last_message_content"] is None
    assert data_by_id[str(convs[0].id)]["message_count"] == 3
    assert data_by_id[str(convs[1].id)]["message_count"] == 0
    assert data_by_id[str(convs[0].id)]["user_profile_name"] == "Default Profile"

    preview_sql = str(
        mock_db.execute.await_args_list[2].args[0].compile(
            dialect=postgresql.dialect()
        )
    )
    count_sql = str(
        mock_db.execute.await_args_list[3].args[0].compile(
            dialect=postgresql.dialect()
        )
    )
    for sql in (preview_sql, count_sql):
        assert "WITH RECURSIVE effective_active_messages" in sql
        assert "messages.parent_id IS NULL" in sql
        assert "messages_1.parent_id = effective_active_messages.id" in sql
        assert "messages_1.conversation_id = effective_active_messages.conversation_id" in sql
    assert "ORDER BY messages.conversation_id, messages.created_at DESC, messages.id DESC" in preview_sql
    assert "count(effective_active_messages.id)" in count_sql


@pytest.mark.asyncio
async def test_get_conversation(client, mock_db):
    """GET /api/v1/conversations/{id} returns a single conversation."""
    conv = make_conversation()
    conv_result = MagicMock()
    conv_result.scalar_one_or_none = MagicMock(return_value=conv)

    # _get_message_count query returns 0
    count_result = MagicMock()
    count_result.scalar = MagicMock(return_value=0)

    profile_name_result = MagicMock()
    profile_name_result.scalar_one_or_none = MagicMock(return_value="Default Profile")

    mock_db.execute = AsyncMock(
        side_effect=[conv_result, count_result, profile_name_result]
    )

    resp = await client.get(f"/api/v1/conversations/{CONV_ID}")

    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "Test Conversation"
    assert data["user_profile_id"] == str(PROFILE_ID)
    assert data["user_profile_name"] == "Default Profile"
    assert data["message_count"] == 0

    count_sql = str(
        mock_db.execute.await_args_list[1].args[0].compile(
            dialect=postgresql.dialect()
        )
    )
    assert "WITH RECURSIVE effective_active_messages" in count_sql
    assert "count(effective_active_messages.id)" in count_sql


@pytest.mark.asyncio
async def test_get_conversation_not_found(client, mock_db):
    """GET /api/v1/conversations/{id} returns 404 if missing."""
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    resp = await client.get(f"/api/v1/conversations/{uuid.uuid4()}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Conversation not found"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("get", f"/api/v1/conversations/{CONV_ID}", None),
        ("patch", f"/api/v1/conversations/{CONV_ID}", {"title": "Updated Title"}),
        ("delete", f"/api/v1/conversations/{CONV_ID}", None),
        ("get", f"/api/v1/conversations/{CONV_ID}/messages", None),
        ("get", f"/api/v1/conversations/{CONV_ID}/branches", None),
    ],
)
async def test_conversation_not_found_materializes_rust_helper_when_candidate_write_enabled(
    client,
    mock_db,
    method,
    path,
    payload,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    request = getattr(client, method)
    kwargs = {"json": payload} if payload is not None else {}
    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.materialize_candidate_conversation_not_found_detail",
            new=AsyncMock(return_value={"status_code": 404, "detail": "Conversation not found"}),
        ) as mock_materialize,
    ):
        resp = await request(path, **kwargs)

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Conversation not found"
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("get", f"/api/v1/conversations/{CONV_ID}", None),
        ("patch", f"/api/v1/conversations/{CONV_ID}", {"title": "Updated Title"}),
    ],
)
async def test_conversation_not_found_maps_rust_control_plane_error_when_candidate_write_enabled(
    client,
    mock_db,
    method,
    path,
    payload,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    request = getattr(client, method)
    kwargs = {"json": payload} if payload is not None else {}
    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.materialize_candidate_conversation_not_found_detail",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "transport failed",
                    status_code=502,
                    body={"error": "Rust control-plane request failed"},
                )
            ),
        ),
    ):
        resp = await request(path, **kwargs)

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("path", "payload"),
    [
        (f"/api/v1/conversations/{CONV_ID}/messages", {"content": "hello"}),
        (f"/api/v1/conversations/{CONV_ID}/branches/switch", {"message_id": str(MSG_ID)}),
        (f"/api/v1/conversations/{CONV_ID}/messages/delete-from", {"message_id": str(MSG_ID)}),
    ],
)
async def test_conversation_child_route_not_found_materializes_rust_helper_when_candidate_write_enabled(
    client,
    mock_db,
    path,
    payload,
):
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result)

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.materialize_candidate_conversation_not_found_detail",
            new=AsyncMock(return_value={"status_code": 404, "detail": "Conversation not found"}),
        ) as mock_materialize,
    ):
        resp = await client.post(path, json=payload)

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Conversation not found"
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_regenerate_message_conversation_not_found_materializes_rust_helper_when_candidate_write_enabled(
    client,
    mock_db,
):
    original = make_message(role="assistant", parent_id=uuid.uuid4())
    result_msg = MagicMock()
    result_msg.scalar_one_or_none = MagicMock(return_value=original)
    result_conv = MagicMock()
    result_conv.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(side_effect=[result_msg, result_conv])

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.materialize_candidate_conversation_not_found_detail",
            new=AsyncMock(return_value={"status_code": 404, "detail": "Conversation not found"}),
        ) as mock_materialize,
    ):
        resp = await client.post(f"/api/v1/conversations/messages/{MSG_ID}/regenerate")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Conversation not found"
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_regenerate_message_conversation_not_found_maps_rust_control_plane_error_when_candidate_write_enabled(
    client,
    mock_db,
):
    original = make_message(role="assistant", parent_id=uuid.uuid4())
    result_msg = MagicMock()
    result_msg.scalar_one_or_none = MagicMock(return_value=original)
    result_conv = MagicMock()
    result_conv.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(side_effect=[result_msg, result_conv])

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.materialize_candidate_conversation_not_found_detail",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "transport failed",
                    status_code=502,
                    body={"error": "Rust control-plane request failed"},
                )
            ),
        ),
    ):
        resp = await client.post(f"/api/v1/conversations/messages/{MSG_ID}/regenerate")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"


@pytest.mark.asyncio
async def test_delete_message_conversation_not_found_materializes_rust_helper_when_candidate_write_enabled(
    client,
    mock_db,
):
    msg = make_message()
    result_msg = MagicMock()
    result_msg.scalar_one_or_none = MagicMock(return_value=msg)
    result_conv = MagicMock()
    result_conv.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(side_effect=[result_msg, result_conv])

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.materialize_candidate_conversation_not_found_detail",
            new=AsyncMock(return_value={"status_code": 404, "detail": "Conversation not found"}),
        ) as mock_materialize,
    ):
        resp = await client.delete(f"/api/v1/conversations/messages/{MSG_ID}")

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Conversation not found"
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("post", f"/api/v1/conversations/{CONV_ID}/branches/switch", {"message_id": str(MSG_ID)}),
        ("post", f"/api/v1/conversations/messages/{MSG_ID}/regenerate", None),
        ("patch", f"/api/v1/conversations/messages/{MSG_ID}", {"content": "Edited"}),
        ("delete", f"/api/v1/conversations/messages/{MSG_ID}", None),
        ("post", f"/api/v1/conversations/{CONV_ID}/messages/delete-from", {"message_id": str(MSG_ID)}),
    ],
)
async def test_message_not_found_materializes_rust_helper_when_candidate_write_enabled(
    client,
    mock_db,
    method,
    path,
    payload,
):
    result_msg = MagicMock()
    result_msg.scalar_one_or_none = MagicMock(return_value=None)

    if "branches/switch" in path or "messages/delete-from" in path:
        result_conv = MagicMock()
        result_conv.scalar_one_or_none = MagicMock(return_value=make_conversation())
        mock_db.execute = AsyncMock(side_effect=[result_conv, result_msg])
    else:
        mock_db.execute = AsyncMock(return_value=result_msg)

    request = getattr(client, method)
    kwargs = {"json": payload} if payload is not None else {}
    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.materialize_candidate_message_not_found_detail",
            new=AsyncMock(return_value={"status_code": 404, "detail": "Message not found"}),
        ) as mock_materialize,
    ):
        resp = await request(path, **kwargs)

    assert resp.status_code == 404
    assert resp.json()["detail"] == "Message not found"
    mock_materialize.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_message_not_found_maps_rust_control_plane_error_when_candidate_write_enabled(
    client,
    mock_db,
):
    result_msg = MagicMock()
    result_msg.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(return_value=result_msg)

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.materialize_candidate_message_not_found_detail",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "transport failed",
                    status_code=502,
                    body={"error": "Rust control-plane request failed"},
                )
            ),
        ),
    ):
        resp = await client.patch(
            f"/api/v1/conversations/messages/{MSG_ID}",
            json={"content": "Edited"},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"


@pytest.mark.asyncio
async def test_update_conversation(client, mock_db):
    """PATCH /api/v1/conversations/{id} updates title."""
    conv = make_conversation()
    conv_result = MagicMock()
    conv_result.scalar_one_or_none = MagicMock(return_value=conv)

    # _get_message_count query returns 0
    count_result = MagicMock()
    count_result.scalar = MagicMock(return_value=0)

    profile_name_result = MagicMock()
    profile_name_result.scalar_one_or_none = MagicMock(return_value="Default Profile")

    mock_db.execute = AsyncMock(
        side_effect=[conv_result, count_result, profile_name_result]
    )

    resp = await client.patch(
        f"/api/v1/conversations/{CONV_ID}",
        json={"title": "Updated Title"},
    )

    assert resp.status_code == 200
    assert conv.title == "Updated Title"


@pytest.mark.asyncio
async def test_update_conversation_candidate_write_preflights_before_python_commit(
    client,
    mock_db,
):
    conv = make_conversation()
    conv_result = MagicMock()
    conv_result.scalar_one_or_none = MagicMock(return_value=conv)

    count_result = MagicMock()
    count_result.scalar = MagicMock(return_value=0)

    profile_name_result = MagicMock()
    profile_name_result.scalar_one_or_none = MagicMock(return_value="Default Profile")

    events: list[str] = []

    async def _execute_side_effect(*_args, **_kwargs):
        events.append("execute")
        if events.count("execute") == 1:
            return conv_result
        if events.count("execute") == 2:
            return count_result
        return profile_name_result

    async def _preflight_side_effect(*, user_id, conversation_id, update_fields):
        events.append("preflight")
        assert user_id == USER_ID
        assert conversation_id == CONV_ID
        assert update_fields == ["title"]
        return {
            "owned_conversation_exists": True,
            "update_allowed": True,
            "non_mutating": True,
            "update_fields": update_fields,
        }

    async def _commit_side_effect():
        events.append("commit")

    mock_db.execute = AsyncMock(side_effect=_execute_side_effect)
    mock_db.commit = AsyncMock(side_effect=_commit_side_effect)

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.preflight_candidate_conversation_update",
            new=AsyncMock(side_effect=_preflight_side_effect),
        ) as mock_preflight,
    ):
        resp = await client.patch(
            f"/api/v1/conversations/{CONV_ID}",
            json={"title": "Updated Title"},
        )

    assert resp.status_code == 200
    assert conv.title == "Updated Title"
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        conversation_id=CONV_ID,
        update_fields=["title"],
    )
    assert events[:3] == ["execute", "preflight", "commit"]


@pytest.mark.asyncio
async def test_update_conversation_maps_candidate_preflight_error_before_python_commit(
    client,
    mock_db,
):
    conv = make_conversation()
    conv_result = MagicMock()
    conv_result.scalar_one_or_none = MagicMock(return_value=conv)
    mock_db.execute = AsyncMock(return_value=conv_result)

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.preflight_candidate_conversation_update",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "preflight failed",
                    status_code=422,
                    body={"error": "Invalid conversation update field"},
                )
            ),
        ) as mock_preflight,
    ):
        resp = await client.patch(
            f"/api/v1/conversations/{CONV_ID}",
            json={"title": "Updated Title"},
        )

    assert resp.status_code == 422
    assert resp.json()["detail"] == "Invalid conversation update field"
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        conversation_id=CONV_ID,
        update_fields=["title"],
    )
    assert conv.title != "Updated Title"
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_conversation_calls_memory_health_and_cleanup(client, mock_db):
    conv = make_conversation()

    conv_result = MagicMock()
    conv_result.scalar_one_or_none = MagicMock(return_value=conv)

    msg_row_1 = (uuid.uuid4(),)
    msg_row_2 = (uuid.uuid4(),)
    msg_result = MagicMock()
    msg_result.all = MagicMock(return_value=[msg_row_1, msg_row_2])

    mock_db.execute = AsyncMock(side_effect=[conv_result, msg_result])

    with (
        patch("app.routers.conversations.mark_memory_health_stale", new_callable=AsyncMock, return_value=[]) as mock_health,
        patch("app.routers.conversations.delete_vectors_by_message_ids", new_callable=AsyncMock, return_value=2) as mock_vec,
        patch("app.routers.conversations.cleanup_table_memory_by_message_ids", new_callable=AsyncMock, return_value={}) as mock_tbl,
    ):
        resp = await client.delete(f"/api/v1/conversations/{CONV_ID}")

    assert resp.status_code == 204
    mock_db.delete.assert_awaited_once_with(conv)
    mock_health.assert_awaited_once()
    mock_vec.assert_awaited_once()
    mock_tbl.assert_awaited_once()


@pytest.mark.asyncio
async def test_delete_conversation_candidate_write_preflights_before_message_inventory(
    client,
    mock_db,
):
    conv = make_conversation()

    conv_result = MagicMock()
    conv_result.scalar_one_or_none = MagicMock(return_value=conv)

    msg_row = (uuid.uuid4(),)
    msg_result = MagicMock()
    msg_result.all = MagicMock(return_value=[msg_row])

    events: list[str] = []

    async def _execute_side_effect(*_args, **_kwargs):
        events.append("execute")
        if events.count("execute") == 1:
            return conv_result
        return msg_result

    async def _preflight_side_effect(*, user_id, conversation_id):
        events.append("preflight")
        assert user_id == USER_ID
        assert conversation_id == CONV_ID
        return {
            "owned_conversation_exists": True,
            "delete_allowed": True,
            "non_mutating": True,
        }

    mock_db.execute = AsyncMock(side_effect=_execute_side_effect)

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.preflight_candidate_conversation_delete",
            new=AsyncMock(side_effect=_preflight_side_effect),
        ) as mock_preflight,
        patch(
            "app.routers.conversations.mark_memory_health_stale",
            new_callable=AsyncMock,
            return_value=[],
        ),
        patch(
            "app.routers.conversations.delete_vectors_by_message_ids",
            new_callable=AsyncMock,
            return_value=1,
        ),
        patch(
            "app.routers.conversations.cleanup_table_memory_by_message_ids",
            new_callable=AsyncMock,
            return_value={},
        ),
    ):
        resp = await client.delete(f"/api/v1/conversations/{CONV_ID}")

    assert resp.status_code == 204
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        conversation_id=CONV_ID,
    )
    assert mock_db.execute.await_count == 2
    assert events[:3] == ["execute", "preflight", "execute"]
    mock_db.delete.assert_awaited_once_with(conv)


@pytest.mark.asyncio
async def test_delete_conversation_maps_candidate_preflight_error_before_python_delete(
    client,
    mock_db,
):
    conv = make_conversation()
    conv_result = MagicMock()
    conv_result.scalar_one_or_none = MagicMock(return_value=conv)
    mock_db.execute = AsyncMock(return_value=conv_result)

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.preflight_candidate_conversation_delete",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "transport failed",
                    status_code=502,
                    body={"error": "Rust control-plane request failed"},
                )
            ),
        ) as mock_preflight,
    ):
        resp = await client.delete(f"/api/v1/conversations/{CONV_ID}")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        conversation_id=CONV_ID,
    )
    mock_db.delete.assert_not_awaited()
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_send_message_candidate_write_preflights_before_python_message_insert(
    client,
    mock_db,
):
    conv = make_conversation()
    conv_result = MagicMock()
    conv_result.scalar_one_or_none = MagicMock(return_value=conv)

    events: list[str] = []

    async def _execute_side_effect(*_args, **_kwargs):
        events.append("execute")
        return conv_result

    async def _preflight_side_effect(
        *,
        user_id,
        conversation_id,
        parent_id,
        has_content,
        sticker_id,
        media_asset_ids,
    ):
        events.append("preflight")
        assert user_id == USER_ID
        assert conversation_id == CONV_ID
        assert parent_id is None
        assert has_content is True
        assert sticker_id is None
        assert media_asset_ids == []
        return {
            "owned_conversation_exists": True,
            "parent_exists": True,
            "sticker_exists": True,
            "media_assets_owned": True,
            "send_allowed": True,
            "non_mutating": True,
        }

    def _add_side_effect(obj):
        events.append("add")
        obj.id = MSG_ID
        obj.created_at = conv.created_at

    async def _commit_side_effect():
        events.append("commit")

    async def _refresh_side_effect(_obj):
        events.append("refresh")

    mock_db.execute = AsyncMock(side_effect=_execute_side_effect)
    mock_db.add = MagicMock(side_effect=_add_side_effect)
    mock_db.commit = AsyncMock(side_effect=_commit_side_effect)
    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.preflight_candidate_conversation_message_send",
            new=AsyncMock(side_effect=_preflight_side_effect),
        ) as mock_preflight,
        patch("app.routers.conversations.stream_chat_response", return_value=object()) as mock_stream,
        patch(
            "app.routers.conversations._streaming_response",
            return_value=Response(status_code=202),
        ) as mock_streaming_response,
    ):
        resp = await client.post(
            f"/api/v1/conversations/{CONV_ID}/messages",
            json={"content": "hello"},
        )

    assert resp.status_code == 202
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        conversation_id=CONV_ID,
        parent_id=None,
        has_content=True,
        sticker_id=None,
        media_asset_ids=[],
    )
    assert events[:5] == ["execute", "preflight", "add", "commit", "refresh"]
    mock_stream.assert_called_once()
    mock_streaming_response.assert_called_once()


@pytest.mark.asyncio
async def test_send_message_maps_candidate_preflight_error_before_python_message_insert(
    client,
    mock_db,
):
    conv = make_conversation()
    conv_result = MagicMock()
    conv_result.scalar_one_or_none = MagicMock(return_value=conv)
    mock_db.execute = AsyncMock(return_value=conv_result)

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.preflight_candidate_conversation_message_send",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "transport failed",
                    status_code=502,
                    body={"error": "Rust control-plane request failed"},
                )
            ),
        ) as mock_preflight,
        patch("app.routers.conversations.stream_chat_response") as mock_stream,
    ):
        resp = await client.post(
            f"/api/v1/conversations/{CONV_ID}/messages",
            json={"content": "hello"},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        conversation_id=CONV_ID,
        parent_id=None,
        has_content=True,
        sticker_id=None,
        media_asset_ids=[],
    )
    mock_db.add.assert_not_called()
    mock_db.commit.assert_not_awaited()
    mock_stream.assert_not_called()


@pytest.mark.asyncio
async def test_switch_branch_candidate_write_preflights_before_python_mutation(
    client,
    mock_db,
):
    conv = make_conversation()
    msg = make_message(is_active=False, thinking=None)
    conv_result = MagicMock()
    conv_result.scalar_one_or_none = MagicMock(return_value=conv)
    msg_result = MagicMock()
    msg_result.scalar_one_or_none = MagicMock(return_value=msg)
    media_result = MagicMock()
    media_result.all = MagicMock(return_value=[])

    events: list[str] = []

    async def _execute_side_effect(*_args, **_kwargs):
        events.append("execute")
        return [conv_result, msg_result, media_result][events.count("execute") - 1]

    async def _preflight_side_effect(*, user_id, conversation_id, message_id):
        events.append("preflight")
        assert user_id == USER_ID
        assert conversation_id == CONV_ID
        assert message_id == MSG_ID
        return {
            "owned_message_exists": True,
            "switch_allowed": True,
            "non_mutating": True,
        }

    async def _deactivate_side_effect(*_args, **_kwargs):
        events.append("deactivate")

    async def _commit_side_effect():
        events.append("commit")

    mock_db.execute = AsyncMock(side_effect=_execute_side_effect)
    mock_db.commit = AsyncMock(side_effect=_commit_side_effect)

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.preflight_candidate_conversation_branch_switch",
            new=AsyncMock(side_effect=_preflight_side_effect),
        ) as mock_preflight,
        patch(
            "app.routers.conversations.deactivate_siblings",
            new=AsyncMock(side_effect=_deactivate_side_effect),
        ) as mock_deactivate,
    ):
        resp = await client.post(
            f"/api/v1/conversations/{CONV_ID}/branches/switch",
            json={"message_id": str(MSG_ID)},
        )

    assert resp.status_code == 200
    assert resp.json()["id"] == str(MSG_ID)
    assert msg.is_active is True
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        conversation_id=CONV_ID,
        message_id=MSG_ID,
    )
    mock_deactivate.assert_awaited_once_with(mock_db, msg.parent_id, CONV_ID, msg.id)
    assert events[:5] == ["execute", "execute", "preflight", "deactivate", "commit"]


@pytest.mark.asyncio
async def test_switch_branch_maps_candidate_preflight_error_before_python_mutation(
    client,
    mock_db,
):
    conv = make_conversation()
    msg = make_message(is_active=False, thinking=None)
    conv_result = MagicMock()
    conv_result.scalar_one_or_none = MagicMock(return_value=conv)
    msg_result = MagicMock()
    msg_result.scalar_one_or_none = MagicMock(return_value=msg)
    mock_db.execute = AsyncMock(side_effect=[conv_result, msg_result])

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.preflight_candidate_conversation_branch_switch",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "transport failed",
                    status_code=502,
                    body={"error": "Rust control-plane request failed"},
                )
            ),
        ) as mock_preflight,
        patch("app.routers.conversations.deactivate_siblings", new_callable=AsyncMock) as mock_deactivate,
    ):
        resp = await client.post(
            f"/api/v1/conversations/{CONV_ID}/branches/switch",
            json={"message_id": str(MSG_ID)},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        conversation_id=CONV_ID,
        message_id=MSG_ID,
    )
    mock_deactivate.assert_not_awaited()
    assert msg.is_active is False
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_regenerate_message_candidate_write_preflights_before_python_mutation(
    client,
    mock_db,
):
    parent_id = uuid.UUID("00000000-0000-0000-0000-000000000006")
    original = make_message(role="assistant", parent_id=parent_id, regen_group_id=None, is_active=True)
    conv = make_conversation()
    parent = make_message(id=parent_id, role="user", thinking=None)

    result_msg = MagicMock()
    result_msg.scalar_one_or_none = MagicMock(return_value=original)
    result_conv = MagicMock()
    result_conv.scalar_one_or_none = MagicMock(return_value=conv)
    result_parent = MagicMock()
    result_parent.scalar_one_or_none = MagicMock(return_value=parent)

    events: list[str] = []

    async def _execute_side_effect(*_args, **_kwargs):
        events.append("execute")
        return [result_msg, result_conv, result_parent][events.count("execute") - 1]

    async def _preflight_side_effect(*, user_id, message_id):
        events.append("preflight")
        assert user_id == USER_ID
        assert message_id == MSG_ID
        return {
            "owned_message_exists": True,
            "assistant_message_exists": True,
            "parent_message_exists": True,
            "regenerate_allowed": True,
            "non_mutating": True,
        }

    async def _commit_side_effect():
        events.append("commit")

    mock_db.execute = AsyncMock(side_effect=_execute_side_effect)
    mock_db.commit = AsyncMock(side_effect=_commit_side_effect)

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.preflight_candidate_conversation_message_regenerate",
            new=AsyncMock(side_effect=_preflight_side_effect),
        ) as mock_preflight,
        patch("app.routers.conversations.stream_chat_response", return_value=object()) as mock_stream,
        patch(
            "app.routers.conversations._streaming_response",
            return_value=Response(status_code=202),
        ) as mock_streaming_response,
    ):
        resp = await client.post(f"/api/v1/conversations/messages/{MSG_ID}/regenerate")

    assert resp.status_code == 202
    mock_preflight.assert_awaited_once_with(user_id=USER_ID, message_id=MSG_ID)
    assert events == ["execute", "execute", "preflight", "commit", "execute"]
    assert original.regen_group_id is not None
    assert original.is_active is True
    mock_stream.assert_called_once_with(
        mock_db,
        USER_ID,
        conv,
        parent,
        regen_group_id=original.regen_group_id,
        cancel_restore_message_id=original.id,
        user_timezone="UTC",
    )
    mock_streaming_response.assert_called_once()


@pytest.mark.asyncio
async def test_regenerate_message_maps_candidate_preflight_error_before_python_mutation(
    client,
    mock_db,
):
    parent_id = uuid.UUID("00000000-0000-0000-0000-000000000006")
    original = make_message(role="assistant", parent_id=parent_id, regen_group_id=None, is_active=True)
    conv = make_conversation()

    result_msg = MagicMock()
    result_msg.scalar_one_or_none = MagicMock(return_value=original)
    result_conv = MagicMock()
    result_conv.scalar_one_or_none = MagicMock(return_value=conv)
    mock_db.execute = AsyncMock(side_effect=[result_msg, result_conv])

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.preflight_candidate_conversation_message_regenerate",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "transport failed",
                    status_code=502,
                    body={"error": "Rust control-plane request failed"},
                )
            ),
        ) as mock_preflight,
        patch("app.routers.conversations.stream_chat_response") as mock_stream,
    ):
        resp = await client.post(f"/api/v1/conversations/messages/{MSG_ID}/regenerate")

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"
    mock_preflight.assert_awaited_once_with(user_id=USER_ID, message_id=MSG_ID)
    assert original.regen_group_id is None
    assert original.is_active is True
    mock_db.commit.assert_not_awaited()
    mock_stream.assert_not_called()


@pytest.mark.asyncio
async def test_edit_message_candidate_write_preflights_before_python_mutation(
    client,
    mock_db,
):
    msg = make_message(content="Original")
    msg_result = MagicMock()
    msg_result.scalar_one_or_none = MagicMock(return_value=msg)
    media_result = MagicMock()
    media_result.all = MagicMock(return_value=[])

    events: list[str] = []

    async def _execute_side_effect(*_args, **_kwargs):
        events.append("execute")
        return [msg_result, media_result][events.count("execute") - 1]

    async def _preflight_side_effect(*, user_id, message_id, update_fields):
        events.append("preflight")
        assert user_id == USER_ID
        assert message_id == MSG_ID
        assert update_fields == ["content"]
        return {
            "owned_message_exists": True,
            "edit_allowed": True,
            "non_mutating": True,
            "update_fields": update_fields,
        }

    async def _commit_side_effect():
        events.append("commit")

    mock_db.execute = AsyncMock(side_effect=_execute_side_effect)
    mock_db.commit = AsyncMock(side_effect=_commit_side_effect)

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.preflight_candidate_conversation_message_edit",
            new=AsyncMock(side_effect=_preflight_side_effect),
        ) as mock_preflight,
    ):
        resp = await client.patch(
            f"/api/v1/conversations/messages/{MSG_ID}",
            json={"content": "Edited"},
        )

    assert resp.status_code == 200
    assert resp.json()["content"] == "Edited"
    assert msg.content == "Edited"
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        message_id=MSG_ID,
        update_fields=["content"],
    )
    assert events[:3] == ["execute", "preflight", "commit"]


@pytest.mark.asyncio
async def test_edit_message_maps_candidate_preflight_error_before_python_commit(
    client,
    mock_db,
):
    msg = make_message(content="Original")
    msg_result = MagicMock()
    msg_result.scalar_one_or_none = MagicMock(return_value=msg)
    mock_db.execute = AsyncMock(return_value=msg_result)

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.preflight_candidate_conversation_message_edit",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "preflight failed",
                    status_code=422,
                    body={"error": "Invalid conversation message edit field"},
                )
            ),
        ) as mock_preflight,
    ):
        resp = await client.patch(
            f"/api/v1/conversations/messages/{MSG_ID}",
            json={"content": "Edited"},
        )

    assert resp.status_code == 422
    assert resp.json()["detail"] == "Invalid conversation message edit field"
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        message_id=MSG_ID,
        update_fields=["content"],
    )
    assert msg.content == "Original"
    mock_db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_message_candidate_write_preflights_before_python_soft_delete(
    client,
    mock_db,
):
    msg = make_message()
    conv = make_conversation()

    result_msg = MagicMock()
    result_msg.scalar_one_or_none = MagicMock(return_value=msg)
    result_conv = MagicMock()
    result_conv.scalar_one_or_none = MagicMock(return_value=conv)
    mock_db.execute = AsyncMock(side_effect=[result_msg, result_conv])

    events: list[str] = []

    async def _preflight_side_effect(*, user_id, conversation_id, message_id):
        events.append("preflight")
        assert user_id == USER_ID
        assert conversation_id == conv.id
        assert message_id == MSG_ID
        return {
            "owned_message_exists": True,
            "delete_allowed": True,
            "non_mutating": True,
        }

    async def _commit_side_effect():
        events.append("commit")

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.preflight_candidate_conversation_message_delete",
            new=AsyncMock(side_effect=_preflight_side_effect),
        ) as mock_preflight,
        patch("app.routers.conversations.mark_memory_health_stale", new_callable=AsyncMock, return_value=[]), \
        patch("app.routers.conversations.delete_vectors_by_message_ids", new_callable=AsyncMock, return_value=0), \
        patch("app.routers.conversations.cleanup_table_memory_by_message_ids", new_callable=AsyncMock, return_value={}),
    ):
        mock_db.commit = AsyncMock(side_effect=_commit_side_effect)
        resp = await client.delete(f"/api/v1/conversations/messages/{MSG_ID}")

    assert resp.status_code == 204
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        conversation_id=conv.id,
        message_id=MSG_ID,
    )
    assert events[:2] == ["preflight", "commit"]
    assert msg.is_deleted is True


@pytest.mark.asyncio
async def test_delete_message(client, mock_db):
    """DELETE /api/v1/conversations/messages/{id} soft-deletes and returns 204."""
    msg = make_message()
    conv = make_conversation()

    # _get_user_message -> returns msg, get_or_404 -> returns conv
    result_msg = MagicMock()
    result_msg.scalar_one_or_none = MagicMock(return_value=msg)
    result_conv = MagicMock()
    result_conv.scalar_one_or_none = MagicMock(return_value=conv)
    mock_db.execute = AsyncMock(side_effect=[result_msg, result_conv])

    with patch("app.routers.conversations.mark_memory_health_stale", new_callable=AsyncMock, return_value=[]), \
         patch("app.routers.conversations.delete_vectors_by_message_ids", new_callable=AsyncMock, return_value=0), \
         patch("app.routers.conversations.cleanup_table_memory_by_message_ids", new_callable=AsyncMock, return_value={}):
        resp = await client.delete(f"/api/v1/conversations/messages/{MSG_ID}")

    assert resp.status_code == 204
    assert msg.is_deleted is True


@pytest.mark.asyncio
async def test_delete_message_calls_memory_cleanup(client, mock_db):
    """DELETE /api/v1/conversations/messages/{id} invokes both memory cleanup functions."""
    msg = make_message()
    conv = make_conversation()

    result_msg = MagicMock()
    result_msg.scalar_one_or_none = MagicMock(return_value=msg)
    result_conv = MagicMock()
    result_conv.scalar_one_or_none = MagicMock(return_value=conv)
    mock_db.execute = AsyncMock(side_effect=[result_msg, result_conv])

    with patch("app.routers.conversations.mark_memory_health_stale", new_callable=AsyncMock, return_value=[]) as mock_health, \
         patch("app.routers.conversations.delete_vectors_by_message_ids", new_callable=AsyncMock, return_value=0) as mock_vec, \
         patch("app.routers.conversations.cleanup_table_memory_by_message_ids", new_callable=AsyncMock, return_value={}) as mock_tbl:
        resp = await client.delete(f"/api/v1/conversations/messages/{MSG_ID}")

    assert resp.status_code == 204
    mock_health.assert_awaited_once()
    mock_vec.assert_awaited_once()
    vec_args = mock_vec.call_args[0]
    assert vec_args[1] == USER_ID  # user_id
    assert MSG_ID in vec_args[2]   # message_ids list

    mock_tbl.assert_awaited_once()
    tbl_args = mock_tbl.call_args[0]
    assert tbl_args[1] == USER_ID      # user_id
    assert tbl_args[2] == CHAR_ID      # character_id
    assert MSG_ID in tbl_args[3]       # message_ids list


@pytest.mark.asyncio
async def test_delete_messages_from_calls_memory_cleanup(client, mock_db):
    """POST delete-from collects message IDs and invokes memory cleanup."""
    conv = make_conversation()
    anchor = make_message()
    anchor_id = anchor.id

    # 1: get_or_404 for conv, 2: _get_user_message for anchor,
    # 3: lock conversation, 4: lock message IDs, 5: UPDATE soft-delete
    result_conv = MagicMock()
    result_conv.scalar_one_or_none = MagicMock(return_value=conv)
    result_anchor = MagicMock()
    result_anchor.scalar_one_or_none = MagicMock(return_value=anchor)

    result_conversation_lock = MagicMock()
    result_conversation_lock.scalar_one_or_none = MagicMock(return_value=CONV_ID)
    result_ids = MagicMock()
    result_ids.scalars.return_value.all.return_value = [anchor_id]

    result_update = MagicMock()
    result_update.rowcount = 1

    mock_db.execute = AsyncMock(
        side_effect=[
            result_conv,
            result_anchor,
            result_conversation_lock,
            result_ids,
            result_update,
        ]
    )

    with patch("app.routers.conversations.mark_memory_health_stale", new_callable=AsyncMock, return_value=[]) as mock_health, \
         patch("app.routers.conversations.delete_vectors_by_message_ids", new_callable=AsyncMock, return_value=1) as mock_vec, \
         patch("app.routers.conversations.cleanup_table_memory_by_message_ids", new_callable=AsyncMock, return_value={}) as mock_tbl:
        resp = await client.post(
            f"/api/v1/conversations/{CONV_ID}/messages/delete-from",
            json={"message_id": str(anchor_id)},
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["deleted_count"] == 1
    mock_health.assert_awaited_once()
    mock_vec.assert_awaited_once()
    mock_tbl.assert_awaited_once()


@pytest.mark.asyncio
async def test_delete_messages_from_candidate_write_preflights_before_python_batch_update(
    client,
    mock_db,
):
    conv = make_conversation()
    anchor = make_message()
    anchor_id = anchor.id

    result_conv = MagicMock()
    result_conv.scalar_one_or_none = MagicMock(return_value=conv)
    result_anchor = MagicMock()
    result_anchor.scalar_one_or_none = MagicMock(return_value=anchor)

    result_conversation_lock = MagicMock()
    result_conversation_lock.scalar_one_or_none = MagicMock(return_value=CONV_ID)
    result_ids = MagicMock()
    result_ids.scalars.return_value.all.return_value = [anchor_id]

    result_update = MagicMock()
    result_update.rowcount = 1

    events: list[str] = []

    async def _execute_side_effect(*_args, **_kwargs):
        events.append("execute")
        return [
            result_conv,
            result_anchor,
            result_conversation_lock,
            result_ids,
            result_update,
        ][
            events.count("execute") - 1
        ]

    async def _preflight_side_effect(*, user_id, conversation_id, anchor_message_id):
        events.append("preflight")
        assert user_id == USER_ID
        assert conversation_id == CONV_ID
        assert anchor_message_id == anchor_id
        return {
            "owned_anchor_exists": True,
            "batch_delete_allowed": True,
            "non_mutating": True,
        }

    async def _commit_side_effect():
        events.append("commit")

    mock_db.execute = AsyncMock(side_effect=_execute_side_effect)
    mock_db.commit = AsyncMock(side_effect=_commit_side_effect)

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.preflight_candidate_conversation_message_batch_delete",
            new=AsyncMock(side_effect=_preflight_side_effect),
        ) as mock_preflight,
        patch("app.routers.conversations.mark_memory_health_stale", new_callable=AsyncMock, return_value=[]),
        patch("app.routers.conversations.delete_vectors_by_message_ids", new_callable=AsyncMock, return_value=1),
        patch("app.routers.conversations.cleanup_table_memory_by_message_ids", new_callable=AsyncMock, return_value={}),
    ):
        resp = await client.post(
            f"/api/v1/conversations/{CONV_ID}/messages/delete-from",
            json={"message_id": str(anchor_id)},
        )

    assert resp.status_code == 200
    assert resp.json()["deleted_count"] == 1
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        conversation_id=CONV_ID,
        anchor_message_id=anchor_id,
    )
    assert events[:6] == [
        "execute",
        "execute",
        "preflight",
        "execute",
        "execute",
        "execute",
    ]
    assert events[6] == "commit"


@pytest.mark.asyncio
async def test_delete_messages_from_maps_candidate_preflight_error_before_python_batch_update(
    client,
    mock_db,
):
    conv = make_conversation()
    anchor = make_message()
    anchor_id = anchor.id

    result_conv = MagicMock()
    result_conv.scalar_one_or_none = MagicMock(return_value=conv)
    result_anchor = MagicMock()
    result_anchor.scalar_one_or_none = MagicMock(return_value=anchor)
    mock_db.execute = AsyncMock(side_effect=[result_conv, result_anchor])

    with (
        patch("app.routers.conversations.rust_candidate_write_enabled", return_value=True),
        patch(
            "app.routers.conversations.preflight_candidate_conversation_message_batch_delete",
            new=AsyncMock(
                side_effect=CandidateWriteClientError(
                    "transport failed",
                    status_code=502,
                    body={"error": "Rust control-plane request failed"},
                )
            ),
        ) as mock_preflight,
        patch("app.routers.conversations.mark_memory_health_stale", new_callable=AsyncMock) as mock_health,
        patch("app.routers.conversations.delete_vectors_by_message_ids", new_callable=AsyncMock) as mock_vec,
        patch("app.routers.conversations.cleanup_table_memory_by_message_ids", new_callable=AsyncMock) as mock_tbl,
    ):
        resp = await client.post(
            f"/api/v1/conversations/{CONV_ID}/messages/delete-from",
            json={"message_id": str(anchor_id)},
        )

    assert resp.status_code == 502
    assert resp.json()["detail"] == "Rust control-plane request failed"
    mock_preflight.assert_awaited_once_with(
        user_id=USER_ID,
        conversation_id=CONV_ID,
        anchor_message_id=anchor_id,
    )
    assert mock_db.execute.await_count == 2
    mock_db.commit.assert_not_awaited()
    mock_health.assert_not_awaited()
    mock_vec.assert_not_awaited()
    mock_tbl.assert_not_awaited()


@pytest.mark.asyncio
async def test_create_conversation_with_user_profile_id(client, mock_db):
    """POST /api/v1/conversations with user_profile_id stores it on the conversation."""
    profile_id = uuid.uuid4()
    profile = MagicMock()
    profile.id = profile_id
    profile.username = "My Profile"

    profile_result = MagicMock()
    profile_result.scalar_one_or_none = MagicMock(return_value=profile)
    mock_db.execute = AsyncMock(return_value=profile_result)

    def _refresh_side_effect(obj):
        obj.id = CONV_ID
        obj.user_id = USER_ID
        obj.character_id = CHAR_ID
        obj.title = "Profile Conv"
        obj.status = "active"
        obj.user_profile_id = profile_id
        from datetime import datetime, timezone
        obj.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        obj.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    mock_db.refresh = AsyncMock(side_effect=_refresh_side_effect)

    resp = await client.post("/api/v1/conversations", json={
        "character_id": str(CHAR_ID),
        "title": "Profile Conv",
        "user_profile_id": str(profile_id),
    })

    assert resp.status_code == 201
    data = resp.json()
    assert data["user_profile_id"] == str(profile_id)
    assert data["user_profile_name"] == "My Profile"


@pytest.mark.asyncio
async def test_list_conversations_returns_user_profile_name(client, mock_db):
    """GET /api/v1/conversations enriches response with user_profile_name."""
    profile_id = uuid.uuid4()
    convs = [make_conversation(user_profile_id=profile_id)]

    # 1. Conversation query
    conv_result = MagicMock()
    conv_result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=convs)))

    # 2. Profile name query (batch)
    profile_row = (profile_id, "Test Profile")
    profile_result = MagicMock()
    profile_result.all = MagicMock(return_value=[profile_row])

    # 3. Last message query
    msg_result = MagicMock()
    msg_result.all = MagicMock(return_value=[])

    # 4. Message count query
    count_result = MagicMock()
    count_result.all = MagicMock(return_value=[])

    mock_db.execute = AsyncMock(side_effect=[conv_result, profile_result, msg_result, count_result])

    resp = await client.get("/api/v1/conversations")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["user_profile_id"] == str(profile_id)
    assert data[0]["user_profile_name"] == "Test Profile"


@pytest.mark.asyncio
async def test_update_conversation_user_profile_id(client, mock_db):
    """PATCH /api/v1/conversations/{id} can set user_profile_id."""
    profile_id = uuid.uuid4()
    conv = make_conversation()

    conv_result = MagicMock()
    conv_result.scalar_one_or_none = MagicMock(return_value=conv)

    selected_profile = MagicMock()
    selected_profile.id = profile_id
    profile_result = MagicMock()
    profile_result.scalar_one_or_none = MagicMock(return_value=selected_profile)

    count_result = MagicMock()
    count_result.scalar = MagicMock(return_value=0)

    profile_name_result = MagicMock()
    profile_name_result.scalar_one_or_none = MagicMock(return_value="My Profile")

    mock_db.execute = AsyncMock(
        side_effect=[conv_result, profile_result, count_result, profile_name_result]
    )

    resp = await client.patch(
        f"/api/v1/conversations/{CONV_ID}",
        json={"user_profile_id": str(profile_id)},
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["user_profile_id"] == str(profile_id)
    assert data["user_profile_name"] == "My Profile"


@pytest.mark.asyncio
async def test_create_conversation_rejects_invalid_user_profile(client, mock_db):
    """POST /api/v1/conversations rejects non-owned profile id."""
    owned_character_result = MagicMock()
    owned_character_result.scalar_one_or_none = MagicMock(return_value=MagicMock())
    profile_result = MagicMock()
    profile_result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(
        side_effect=[owned_character_result, profile_result]
    )

    resp = await client.post("/api/v1/conversations", json={
        "character_id": str(CHAR_ID),
        "title": "Invalid Profile",
        "user_profile_id": str(uuid.uuid4()),
    })

    assert resp.status_code == 400
    assert resp.json()["detail"] == "Invalid user_profile_id"


@pytest.mark.asyncio
async def test_update_conversation_rejects_null_user_profile_id(client, mock_db):
    """PATCH /api/v1/conversations/{id} rejects null profile binding."""
    conv = make_conversation()
    conv_result = MagicMock()
    conv_result.scalar_one_or_none = MagicMock(return_value=conv)
    mock_db.execute = AsyncMock(return_value=conv_result)

    resp = await client.patch(
        f"/api/v1/conversations/{CONV_ID}",
        json={"user_profile_id": None},
    )

    assert resp.status_code == 400
    assert resp.json()["detail"] == "user_profile_id cannot be null"


@pytest.mark.asyncio
async def test_update_conversation_rejects_invalid_user_profile(client, mock_db):
    """PATCH /api/v1/conversations/{id} rejects non-owned profile id."""
    conv = make_conversation()
    conv_result = MagicMock()
    conv_result.scalar_one_or_none = MagicMock(return_value=conv)

    profile_result = MagicMock()
    profile_result.scalar_one_or_none = MagicMock(return_value=None)
    mock_db.execute = AsyncMock(side_effect=[conv_result, profile_result])

    resp = await client.patch(
        f"/api/v1/conversations/{CONV_ID}",
        json={"user_profile_id": str(uuid.uuid4())},
    )

    assert resp.status_code == 400
    assert resp.json()["detail"] == "Invalid user_profile_id"
