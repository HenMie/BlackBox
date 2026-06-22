import json
from pathlib import Path


FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
CONTRACTS = json.loads((FIXTURES_DIR / "character_conversation_contracts.json").read_text())


def test_character_conversation_contracts_keep_f_c_surfaces_owner_scoped():
    assert [surface["route_family"] for surface in CONTRACTS["surfaces"]] == [
        "/api/v1/characters memory-toggle writes",
        "/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles",
        "/api/v1/conversations + chat import",
    ]

    for surface in CONTRACTS["surfaces"]:
        if surface["route_family"].startswith("/api/v1/characters"):
            assert surface["phase_f_batch"].startswith("G031 ")
        else:
            assert surface["phase_f_batch"].startswith(("F-C ", "G033 "))
        assert surface["cutover_ready"] is False
        assert surface["rust_internal_helpers"]

    memory_toggle_surface = CONTRACTS["surfaces"][0]
    assert memory_toggle_surface["traffic_owner"] == (
        "Rust-owned route-family (memory-toggle path regex exception -> Rust; no mounted Python characters rollback target)"
    )
    assert memory_toggle_surface["rollback_target"] == (
        "No Python characters rollback target; restore reviewed Python characters route target or approved service before rollback"
    )
    assert memory_toggle_surface["rust_public_router"] == (
        "PATCH /api/v1/characters/{character_id}/memory-toggles "
        "in rust/crates/api-shell/src/public_api/mod.rs; Python characters router is not mounted"
    )
    assert memory_toggle_surface["gateway_surface"] == (
        "PATCH path family /api/v1/characters/{character_id}/memory-toggles -> "
        "RUST_API_UPSTREAM; GET/POST/OPTIONS /api/v1/characters and "
        "GET/PATCH/DELETE/OPTIONS /api/v1/characters/{character_id} use their own "
        "RUST_API_UPSTREAM CRUD exceptions; broad location /api/ remains DEFAULT_API_UPSTREAM; "
        "Python app has no mounted characters rollback target"
    )

    character_surface = CONTRACTS["surfaces"][1]
    assert character_surface["traffic_owner"] == (
        "Rust-owned route-family (character list/detail GET/OPTIONS plus POST create, PATCH update, "
        "and exact DELETE -> Rust; no mounted Python characters rollback target)"
    )
    assert character_surface["rollback_target"] == (
        "No Python characters rollback target; restore reviewed Python characters route target or approved service before rollback"
    )
    assert character_surface["rust_public_router"] == (
        "GET/POST /api/v1/characters plus GET/PATCH/DELETE "
        "/api/v1/characters/{character_id} in rust/crates/api-shell/src/public_api/mod.rs; "
        "create/update/exact DELETE are gateway-routed to Rust; Python characters router is not mounted"
    )
    assert character_surface["gateway_surface"] == (
        "GET/POST/OPTIONS /api/v1/characters and GET/PATCH/DELETE/OPTIONS "
        "/api/v1/characters/{character_id} -> RUST_API_UPSTREAM exact/regex exceptions "
        "with non-allowed-method fallback to DEFAULT_API_UPSTREAM; character create/update/exact DELETE "
        "are Rust-owned among character writes; Python app has no mounted characters rollback target"
    )

    conversation_surface = CONTRACTS["surfaces"][2]
    assert conversation_surface["traffic_owner"] == (
        "Rust-owned route-family (conversation list/create/detail/update/delete, message read/send, "
        "branch read/switch, message edit/delete/delete-from, message-regenerate, and chat-import "
        "routes -> Rust; no mounted Python conversation/chat-import rollback target)"
    )
    assert conversation_surface["rollback_target"] == (
        "No Python conversation/chat-import rollback target; restore reviewed Python conversation/chat-import "
        "route target or approved service before rollback"
    )
    assert conversation_surface["rust_public_router"] == (
        "GET/POST/OPTIONS /api/v1/conversations, "
        "GET/PATCH/DELETE/OPTIONS /api/v1/conversations/{conversation_id}, "
        "GET/POST/OPTIONS /api/v1/conversations/{conversation_id}/messages, "
        "GET/OPTIONS /api/v1/conversations/{conversation_id}/branches, "
        "POST/OPTIONS /api/v1/conversations/{conversation_id}/branches/switch, "
        "PATCH/DELETE/OPTIONS /api/v1/conversations/messages/{message_id}, "
        "POST/OPTIONS /api/v1/conversations/messages/{message_id}/regenerate, "
        "POST/OPTIONS /api/v1/conversations/{conversation_id}/messages/delete-from, and "
        "POST/OPTIONS /api/v1/conversations/{conversation_id}/import "
        "in rust/crates/api-shell/src/public_api/mod.rs; Python conversations/chat_import routers are not mounted"
    )
    assert conversation_surface["gateway_surface"] == (
        "GET/POST/OPTIONS /api/v1/conversations, "
        "GET/PATCH/DELETE/OPTIONS /api/v1/conversations/{conversation_id}, "
        "GET/POST/OPTIONS /api/v1/conversations/{conversation_id}/messages, "
        "GET/OPTIONS /api/v1/conversations/{conversation_id}/branches, "
        "POST/OPTIONS /api/v1/conversations/{conversation_id}/branches/switch, "
        "PATCH/DELETE/OPTIONS /api/v1/conversations/messages/{message_id}, "
        "POST/OPTIONS /api/v1/conversations/messages/{message_id}/regenerate, "
        "POST/OPTIONS /api/v1/conversations/{conversation_id}/messages/delete-from, and "
        "POST/OPTIONS /api/v1/conversations/{conversation_id}/import -> "
        "RUST_API_UPSTREAM exact/regex exceptions with non-allowed-method fallback "
        "to DEFAULT_API_UPSTREAM; broad location /api/ remains DEFAULT_API_UPSTREAM; "
        "Python app has no mounted conversation/chat-import rollback target"
    )


def test_character_conversation_contracts_preserve_character_stop_lines():
    memory_toggle_surface = CONTRACTS["surfaces"][0]
    character_surface = CONTRACTS["surfaces"][1]

    assert memory_toggle_surface["route_family"] == "/api/v1/characters memory-toggle writes"
    assert memory_toggle_surface["python_routers"] == ["backend/app/routers/characters.py (compatibility/reference only; not mounted)"]
    assert "/_internal/character-memory/toggles/apply" in memory_toggle_surface[
        "rust_internal_helpers"
    ]
    assert "memory-toggle write exception is Rust-owned" in memory_toggle_surface[
        "parity_status"
    ]
    assert "character list/detail/create/update/exact DELETE is Rust-owned in the paired CRUD row" in memory_toggle_surface[
        "parity_status"
    ]
    assert "character CRUD is Rust-owned in the paired row with no mounted Python rollback target" in memory_toggle_surface[
        "stop_line"
    ]

    assert character_surface["route_family"] == "/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles"
    assert character_surface["python_routers"] == ["backend/app/routers/characters.py (compatibility/reference only; not mounted)"]
    assert "/_internal/characters/read-contracts" in character_surface["rust_internal_helpers"]
    assert "/_internal/character-memory/toggles/apply" not in character_surface[
        "rust_internal_helpers"
    ]
    assert "Characters route-family Python rollback dependency is retired" in character_surface["stop_line"]
    assert "list/detail/create/update/delete" in character_surface["stop_line"]
    assert "memory-write side effects" in character_surface["stop_line"]


def test_character_conversation_contracts_lock_character_delete_boundary():
    boundary = CONTRACTS["character_delete_boundary"]

    assert boundary["route"] == "DELETE /api/v1/characters/{character_id}"
    assert boundary["python_route"] == "backend/app/routers/characters.py:delete_character"
    assert boundary["python_permission_gate"] == (
        "_load_owned_character_or_404(db, character_id, user.id) selects AICharacter "
        "where id == character_id and user_id == user_id before delete"
    )
    assert boundary["python_delete_shape"] == [
        "_load_owned_character_or_404(...) before delete",
        "if candidate_write: await preflight_candidate_character_delete(user.id, character_id)",
        "await db.delete(character)",
        "await db.commit()",
    ]
    assert boundary["rust_internal_preflight_helper"] == (
        "POST /_internal/characters/delete-boundary/preflight "
        "in rust/crates/api-shell/src/app.rs"
    )
    assert boundary["rust_preflight_query"] == (
        "SELECT EXISTS(SELECT 1 FROM ai_characters WHERE id = $1 AND user_id = $2) "
        "AS owned_character_exists"
    )
    assert "non-mutating internal prep only" in boundary["rust_preflight_stop_line"]
    assert "preflight_candidate_character_delete" in "\n".join(boundary["python_delete_shape"])
    assert "bounded Rust public DELETE execution" in boundary["stop_line"]
    assert boundary["rust_sidecar_query"] == (
        "DELETE FROM ai_characters WHERE id = $1 AND user_id = $2"
    )
    assert "gateway-routed to Rust" in boundary["gateway_surface"]
    assert "non-allowed methods fall back to DEFAULT_API_UPSTREAM" in boundary["gateway_surface"]
    assert boundary["cascade_tables"] == [
        "prompt_templates",
        "memory_world_anchor",
        "memory_mental_state",
        "memory_characters",
        "memory_tasks",
        "memory_chat_summaries",
        "memory_events",
        "memory_visibility_config",
        "memory_audit_log",
        "conversations",
        "ai_diary_entries",
        "ai_moments",
        "chat_memory_vectors",
        "calendar_festival_preferences",
        "auto_fill_configs",
        "memory_generic",
    ]
    assert "DB-level ondelete=CASCADE" in boundary["cascade_contract"]
    assert "must not issue prompt/conversation/memory/social/calendar/vector/autofill deletes" in boundary[
        "cascade_contract"
    ]
    assert "not create/update ownership" in boundary["stop_line"]
    assert "not broad /api cutover" in boundary["stop_line"]



def test_character_conversation_contracts_preserve_conversation_sse_stop_lines():
    conversation_surface = CONTRACTS["surfaces"][2]

    assert conversation_surface["route_family"] == "/api/v1/conversations + chat import"
    assert conversation_surface["python_routers"] == [
        "backend/app/routers/conversations.py (compatibility/reference only; not mounted)",
        "backend/app/routers/chat_import.py (compatibility/reference only; not mounted)",
    ]
    assert "/_internal/conversations/message-history/read-contracts" in conversation_surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/conversations/create-boundary/preflight" in conversation_surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/conversations/delete-boundary/preflight" in conversation_surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/conversations/update-boundary/preflight" in conversation_surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/conversations/branch-switch-boundary/preflight" in conversation_surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/conversations/message-delete-boundary/preflight" in conversation_surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/conversations/message-batch-delete-boundary/preflight" in conversation_surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/conversations/message-edit-boundary/preflight" in conversation_surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/conversations/message-send-boundary/preflight" in conversation_surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/conversations/chat-import-boundary/preflight" in conversation_surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/conversations/message-regenerate-boundary/preflight" in conversation_surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/candidate-write/message-start" in conversation_surface[
        "rust_internal_helpers"
    ]
    assert "Rust-owned conversation/chat-import route-family with gateway-routed Rust GET/POST/OPTIONS conversation list/create, GET/PATCH/DELETE/OPTIONS detail/update/delete, GET/POST/OPTIONS messages, GET/OPTIONS branches, POST/OPTIONS branch-switch, PATCH/DELETE/OPTIONS message edit/delete, POST/OPTIONS message send/regenerate, POST/OPTIONS delete-from, and POST/OPTIONS chat-import handlers" in conversation_surface[
        "parity_status"
    ]
    assert "Rust-owned conversation/chat-import route-family" in conversation_surface[
        "parity_status"
    ]
    assert conversation_surface["db_write_owner"] == (
        "Rust public conversation/chat-import handlers own conversation create/update/delete row writes, "
        "conversation-delete cleanup parity, branch-switch, message edit/delete/delete-from cleanup parity, "
        "chat import parser/merge writes, streaming message send/regeneration SSE, token usage events, "
        "and writeback enqueue where applicable; Python conversations/chat_import routers not mounted; "
        "memory table_fill/all and writeback finalize/result shaping remain outside this route-family retirement slice"
    )
    assert "Conversation/chat-import route-family Python rollback dependency is retired" in conversation_surface["stop_line"]
    assert "not table_fill/all or writeback runtime ownership" in conversation_surface["stop_line"]
    assert "not broad /api cutover" in conversation_surface["stop_line"]


def test_character_conversation_contracts_lock_conversation_create_boundary():
    boundary = CONTRACTS["conversation_create_boundary"]

    assert boundary["route"] == "POST /api/v1/conversations"
    assert boundary["python_route"] == "backend/app/routers/conversations.py:create_conversation"
    assert boundary["python_create_shape"] == [
        "request_payload = body.model_dump(exclude_unset=True)",
        "await _resolve_user_profile_for_conversation(db, user, body.user_profile_id)",
        "if candidate_write: await preflight_candidate_conversation_create(user.id, create_fields=list(request_payload.keys()))",
        "conv = Conversation(user_id=user.id, character_id=body.character_id, title=body.title, user_profile_id=profile.id)",
        "db.add(conv)",
        "await db.commit()",
        "await db.refresh(conv)",
        "ConversationResponse",
    ]
    assert boundary["rust_internal_preflight_helper"] == (
        "POST /_internal/conversations/create-boundary/preflight "
        "in rust/crates/api-shell/src/app.rs"
    )
    assert "non-mutating internal prep only" in boundary["rust_preflight_stop_line"]
    assert "required character_id boundary" in boundary["rust_preflight_stop_line"]
    assert "must not validate character ownership" in boundary["rust_preflight_stop_line"]
    assert "gateway-routed to Rust" in boundary["gateway_surface"]
    assert "fall back to DEFAULT_API_UPSTREAM" in boundary["gateway_surface"]
    assert "Rust public create_conversation owns user-profile resolution" in boundary["create_contract"]
    assert "gateway-routed Rust POST ownership" in boundary["stop_line"]
    assert "not broad /api cutover" in boundary["stop_line"]


def test_character_conversation_contracts_lock_conversation_delete_boundary():
    boundary = CONTRACTS["conversation_delete_boundary"]

    assert boundary["route"] == "DELETE /api/v1/conversations/{conversation_id}"
    assert boundary["python_route"] == "backend/app/routers/conversations.py:delete_conversation"
    assert "Conversation where id == conversation_id and user_id == user_id" in boundary[
        "python_permission_gate"
    ]
    assert boundary["python_delete_shape"] == [
        "_get_owned_conversation_or_404(...) before delete",
        "if candidate_write: await preflight_candidate_conversation_delete(user.id, conversation_id)",
        "collect non-deleted Message.id values before delete",
        "await db.delete(conv)",
        "await db.commit()",
        "best-effort mark_memory_health_stale/delete_vectors_by_message_ids/cleanup_table_memory_by_message_ids after commit",
    ]
    assert boundary["rust_internal_preflight_helper"] == (
        "POST /_internal/conversations/delete-boundary/preflight "
        "in rust/crates/api-shell/src/app.rs"
    )
    assert boundary["rust_preflight_query"] == (
        "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) "
        "AS owned_conversation_exists"
    )
    assert "non-mutating internal prep only" in boundary["rust_preflight_stop_line"]
    assert "collect message IDs" in boundary["rust_preflight_stop_line"]
    assert "delete vectors" in boundary["rust_preflight_stop_line"]
    assert "is gateway-routed to Rust" in boundary["gateway_surface"]
    assert "GET/PATCH/DELETE/OPTIONS" in boundary["gateway_surface"]
    assert "fall back to DEFAULT_API_UPSTREAM" in boundary["gateway_surface"]
    assert "Rust public delete_conversation owns message-id inventory" in boundary["cleanup_contract"]
    assert "gateway-routed Rust DELETE ownership" in boundary["stop_line"]
    assert "not table_fill/all runtime ownership" in boundary["stop_line"]
    assert "not broad /api cutover" in boundary["stop_line"]


def test_character_conversation_contracts_lock_conversation_update_boundary():
    boundary = CONTRACTS["conversation_update_boundary"]

    assert boundary["route"] == "PATCH /api/v1/conversations/{conversation_id}"
    assert boundary["python_route"] == "backend/app/routers/conversations.py:update_conversation"
    assert "Conversation where id == conversation_id and user_id == user_id" in boundary[
        "python_permission_gate"
    ]
    assert boundary["python_update_shape"] == [
        "_get_owned_conversation_or_404(...) before update",
        "if user_profile_id in body.model_fields_set and body.user_profile_id is None: raise HTTPException",
        "if candidate_write: await preflight_candidate_conversation_update(user.id, conversation_id, update_fields=list(request_payload.keys()))",
        "for key, value in update_data.items(): setattr(conv, key, value)",
        "await _resolve_user_profile_for_conversation(db, user, body.user_profile_id)",
        "conv.user_profile_id = profile.id",
        "await db.commit()",
        "await db.refresh(conv)",
        "await _get_message_count(db, conv.id)",
        "await db.execute(select(UserProfile.username).where(UserProfile.id == conv.user_profile_id, UserProfile.user_id == user.id))",
        "ConversationResponse",
    ]
    assert boundary["rust_internal_preflight_helper"] == (
        "POST /_internal/conversations/update-boundary/preflight "
        "in rust/crates/api-shell/src/app.rs"
    )
    assert boundary["rust_preflight_query"] == (
        "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) "
        "AS owned_conversation_exists"
    )
    assert "non-mutating internal prep only" in boundary["rust_preflight_stop_line"]
    assert "must not execute UPDATE" in boundary["rust_preflight_stop_line"]
    assert "validate user_profile_id ownership" in boundary["rust_preflight_stop_line"]
    assert "gateway-routed to Rust" in boundary["gateway_surface"]
    assert "fall back to DEFAULT_API_UPSTREAM" in boundary["gateway_surface"]
    assert "Rust public update_conversation owns user_profile_id null rejection" in boundary["update_contract"]
    assert "gateway-routed Rust PATCH ownership" in boundary["stop_line"]
    assert "not table_fill/all runtime ownership" in boundary["stop_line"]
    assert "not broad /api cutover" in boundary["stop_line"]


def test_character_conversation_contracts_lock_conversation_branch_switch_boundary():
    boundary = CONTRACTS["conversation_branch_switch_boundary"]

    assert boundary["route"] == "POST /api/v1/conversations/{conversation_id}/branches/switch"
    assert boundary["python_route"] == "backend/app/routers/conversations.py:switch_branch"
    assert "msg.conversation_id == conversation_id" in boundary["python_permission_gate"]
    assert boundary["python_switch_shape"] == [
        "_get_owned_conversation_or_404(...) before branch switch",
        "msg = await _get_user_message(db, user.id, body.message_id)",
        "if msg.conversation_id != conversation_id: raise HTTPException",
        "if candidate_write: await preflight_candidate_conversation_branch_switch(user.id, conversation_id, body.message_id)",
        "await deactivate_siblings(db, msg.parent_id, conversation_id, msg.id)",
        "msg.is_active = True",
        "await db.commit()",
        "await db.refresh(msg)",
        "enriched = await _enrich_messages(db, [msg])",
        "return enriched[0]",
    ]
    assert boundary["rust_internal_preflight_helper"] == (
        "POST /_internal/conversations/branch-switch-boundary/preflight "
        "in rust/crates/api-shell/src/app.rs"
    )
    assert boundary["rust_preflight_query"] == (
        "SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id "
        "WHERE m.id = $1 AND m.conversation_id = $2 AND c.user_id = $3 AND "
        "m.is_deleted = FALSE) AS owned_message_exists"
    )
    assert "non-mutating internal prep only" in boundary["rust_preflight_stop_line"]
    assert "must not deactivate siblings" in boundary["rust_preflight_stop_line"]
    assert "gateway-routed to Rust" in boundary["gateway_surface"]
    assert "fall back to DEFAULT_API_UPSTREAM" in boundary["gateway_surface"]
    assert "Rust public switch_branch owns _get_owned_conversation_or_404 parity" in boundary["switch_contract"]
    assert "Python route code is compatibility/reference only" in boundary["switch_contract"]
    assert "rollback requires restoring a reviewed Python route target" in boundary["switch_contract"]
    assert "gateway-routed Rust POST ownership" in boundary["stop_line"]
    assert "not broad /api cutover" in boundary["stop_line"]


def test_character_conversation_contracts_lock_conversation_message_delete_boundary():
    boundary = CONTRACTS["conversation_message_delete_boundary"]

    assert boundary["route"] == "DELETE /api/v1/conversations/messages/{message_id}"
    assert boundary["python_route"] == "backend/app/routers/conversations.py:delete_message"
    assert "_get_owned_conversation_or_404" in boundary["python_permission_gate"]
    assert boundary["python_delete_shape"] == [
        "msg = await _get_user_message(db, user.id, message_id)",
        "conv = await _get_owned_conversation_or_404(db, conversation_id=msg.conversation_id, user_id=user.id)",
        "if candidate_write: await preflight_candidate_conversation_message_delete(user.id, msg.conversation_id, message_id)",
        "msg.is_deleted = True",
        "await db.commit()",
        "best-effort mark_memory_health_stale/delete_vectors_by_message_ids/cleanup_table_memory_by_message_ids after commit",
    ]
    assert boundary["rust_internal_preflight_helper"] == (
        "POST /_internal/conversations/message-delete-boundary/preflight "
        "in rust/crates/api-shell/src/app.rs"
    )
    assert boundary["rust_preflight_query"] == (
        "SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id "
        "WHERE m.id = $1 AND m.conversation_id = $2 AND c.user_id = $3 AND "
        "m.is_deleted = FALSE) AS owned_message_exists"
    )
    assert "non-mutating internal prep only" in boundary["rust_preflight_stop_line"]
    assert "must not set is_deleted" in boundary["rust_preflight_stop_line"]
    assert "gateway-routed to Rust" in boundary["gateway_surface"]
    assert "DEFAULT_API_UPSTREAM" in boundary["gateway_surface"]
    assert "Rust public delete_message owns _get_user_message parity" in boundary["delete_contract"]
    assert "Python route code is compatibility/reference only" in boundary["delete_contract"]
    assert "rollback requires restoring a reviewed Python route target" in boundary["delete_contract"]
    assert "gateway-routed Rust DELETE ownership" in boundary["stop_line"]
    assert "not broad /api cutover" in boundary["stop_line"]


def test_character_conversation_contracts_lock_conversation_message_batch_delete_boundary():
    boundary = CONTRACTS["conversation_message_batch_delete_boundary"]

    assert boundary["route"] == "POST /api/v1/conversations/{conversation_id}/messages/delete-from"
    assert boundary["python_route"] == "backend/app/routers/conversations.py:delete_messages_from"
    assert "_get_owned_conversation_or_404" in boundary["python_permission_gate"]
    assert "_get_user_message" in boundary["python_permission_gate"]
    assert "anchor.conversation_id == conversation_id" in boundary["python_permission_gate"]
    assert boundary["python_delete_from_shape"] == [
        "conv = await _get_owned_conversation_or_404(db, conversation_id=conversation_id, user_id=user.id)",
        "anchor = await _get_user_message(db, user.id, body.message_id)",
        "if anchor.conversation_id != conversation_id: raise HTTPException",
        "if candidate_write: await preflight_candidate_conversation_message_batch_delete(user.id, conversation_id, body.message_id)",
        "collect non-deleted Message.id values before update",
        "update(Message).where(Message.conversation_id == conversation_id, Message.is_deleted == False, Message.created_at >= anchor.created_at).values(is_deleted=True)",
        "await db.commit()",
        "best-effort mark_memory_health_stale/delete_vectors_by_message_ids/cleanup_table_memory_by_message_ids after commit",
        "return BatchDeleteResult(deleted_count=result.rowcount)",
    ]
    assert boundary["rust_internal_preflight_helper"] == (
        "POST /_internal/conversations/message-batch-delete-boundary/preflight "
        "in rust/crates/api-shell/src/app.rs"
    )
    assert boundary["rust_preflight_query"] == (
        "SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id "
        "WHERE m.id = $1 AND m.conversation_id = $2 AND c.user_id = $3 AND "
        "m.is_deleted = FALSE) AS owned_anchor_exists"
    )
    assert "non-mutating internal prep only" in boundary["rust_preflight_stop_line"]
    assert "must not collect message ids" in boundary["rust_preflight_stop_line"]
    assert "update is_deleted" in boundary["rust_preflight_stop_line"]
    assert "gateway-routed to Rust" in boundary["gateway_surface"]
    assert "DEFAULT_API_UPSTREAM" in boundary["gateway_surface"]
    assert "Rust public delete_messages_from owns _get_owned_conversation_or_404 parity" in boundary[
        "delete_from_contract"
    ]
    assert "UPDATE messages SET is_deleted" in boundary["delete_from_contract"]
    assert "BatchDeleteResult materialization" in boundary["delete_from_contract"]
    assert "gateway-routed Rust delete-from ownership" in boundary["stop_line"]
    assert "not broad /api cutover" in boundary["stop_line"]


def test_character_conversation_contracts_lock_conversation_message_edit_boundary():
    boundary = CONTRACTS["conversation_message_edit_boundary"]

    assert boundary["route"] == "PATCH /api/v1/conversations/messages/{message_id}"
    assert boundary["python_route"] == "backend/app/routers/conversations.py:edit_message"
    assert "Conversation.user_id == user_id" in boundary["python_permission_gate"]
    assert boundary["python_edit_shape"] == [
        "original = await _get_user_message(db, user.id, message_id)",
        "if candidate_write: await preflight_candidate_conversation_message_edit(user.id, message_id, update_fields=['content'])",
        "original.content = body.content",
        "await db.commit()",
        "await db.refresh(original)",
        "enriched = await _enrich_messages(db, [original])",
        "return enriched[0]",
    ]
    assert boundary["rust_internal_preflight_helper"] == (
        "POST /_internal/conversations/message-edit-boundary/preflight "
        "in rust/crates/api-shell/src/app.rs"
    )
    assert boundary["rust_preflight_query"] == (
        "SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id "
        "WHERE m.id = $1 AND c.user_id = $2 AND m.is_deleted = FALSE) AS owned_message_exists"
    )
    assert "non-mutating internal prep only" in boundary["rust_preflight_stop_line"]
    assert "must not update message content" in boundary["rust_preflight_stop_line"]
    assert "gateway-routed to Rust" in boundary["gateway_surface"]
    assert "DEFAULT_API_UPSTREAM" in boundary["gateway_surface"]
    assert "Rust public edit_message owns _get_user_message parity" in boundary["edit_contract"]
    assert "Python route code is compatibility/reference only" in boundary["edit_contract"]
    assert "rollback requires restoring a reviewed Python route target" in boundary["edit_contract"]
    assert "gateway-routed Rust PATCH ownership" in boundary["stop_line"]
    assert "not broad /api cutover" in boundary["stop_line"]


def test_character_conversation_contracts_lock_conversation_message_send_boundary():
    boundary = CONTRACTS["conversation_message_send_boundary"]

    assert boundary["route"] == "POST /api/v1/conversations/{conversation_id}/messages"
    assert boundary["python_route"] == "backend/app/routers/conversations.py:send_message"
    assert "non-empty content/sticker/media check" in boundary["python_permission_gate"]
    assert "user-owned MediaAsset lookup" in boundary["python_permission_gate"]
    assert boundary["python_send_shape"] == [
        "conv = await _get_owned_conversation_or_404(db, conversation_id=conversation_id, user_id=user.id)",
        "if not body.content and not body.sticker_id and not body.media_asset_ids: raise HTTPException",
        "if body.parent_id is not None: await _validate_parent(db, conv.id, body.parent_id)",
        "if body.media_asset_ids: validate MediaAsset.user_id == user.id",
        "if body.sticker_id: validate Sticker joined through StickerPack.user_id == user.id",
        "if candidate_write: await preflight_candidate_conversation_message_send(user.id, conversation_id, body.parent_id, body.content is not None, body.sticker_id, body.media_asset_ids or [])",
        "user_msg = Message(...)",
        "db.add(user_msg)",
        "await db.commit()",
        "await db.refresh(user_msg)",
        "if sticker_media_asset_id or body.media_asset_ids: db.add(MessageMedia(...)); await db.commit()",
        "if body.parent_id is not None: await deactivate_siblings(...); await db.commit()",
        "return _streaming_response(stream_chat_response(...))",
    ]
    assert boundary["rust_internal_preflight_helper"] == (
        "POST /_internal/conversations/message-send-boundary/preflight "
        "in rust/crates/api-shell/src/app.rs"
    )
    assert "AS owned_conversation_exists" in boundary["rust_preflight_query"]
    assert "AS parent_exists" in boundary["rust_preflight_query"]
    assert "AS sticker_exists" in boundary["rust_preflight_query"]
    assert "AS media_assets_owned" in boundary["rust_preflight_query"]
    assert "non-mutating validation shared by the Rust public send handler and Python compatibility/reference path" in boundary["rust_preflight_stop_line"]
    assert "must not insert Message rows" in boundary["rust_preflight_stop_line"]
    assert "MessageMedia rows" in boundary["rust_preflight_stop_line"]
    assert "gateway-routed to Rust" in boundary["gateway_surface"]
    assert "DEFAULT_API_UPSTREAM" in boundary["gateway_surface"]
    assert "Rust public send_message owns owned-conversation gating via preflight" in boundary["send_contract"]
    assert "MessageMedia attachment" in boundary["send_contract"]
    assert "materialize_chat_sse_response" in boundary["send_contract"]
    assert "SSE emission" in boundary["send_contract"]
    assert "not table_fill/all runtime ownership" in boundary["stop_line"]
    assert "not broad /api cutover" in boundary["stop_line"]


def test_character_conversation_contracts_lock_conversation_chat_import_boundary():
    boundary = CONTRACTS["conversation_chat_import_boundary"]

    assert boundary["route"] == "POST /api/v1/conversations/{conversation_id}/import"
    assert boundary["python_route"] == "backend/app/routers/chat_import.py:import_chat_history"
    assert "get_or_404" in boundary["python_permission_gate"]
    assert "MAX_IMPORT_SIZE" in boundary["python_permission_gate"]
    assert boundary["python_import_shape"] == [
        "await get_or_404(db, Conversation, id=conversation_id, user_id=user.id)",
        "validate filename extension for ImportFormat.SILLYTAVERN or ImportFormat.LOBEHUB",
        "stream UploadFile chunks and enforce MAX_IMPORT_SIZE",
        "if candidate_write: await preflight_candidate_conversation_chat_import(user.id, conversation_id, format.value, filename, total_size)",
        "if format == ImportFormat.SILLYTAVERN: parse_sillytavern(raw) else parse_lobehub(raw)",
        "stats = await merge_into_conversation(db, conversation_id, user.id, imported)",
        "return ChatImportResponse",
    ]
    assert boundary["rust_internal_preflight_helper"] == (
        "POST /_internal/conversations/chat-import-boundary/preflight "
        "in rust/crates/api-shell/src/app.rs"
    )
    assert boundary["rust_preflight_query"] == (
        "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) "
        "AS owned_conversation_exists"
    )
    assert "non-mutating validation shared by the Rust public import handler and Python compatibility/reference path" in boundary["rust_preflight_stop_line"]
    assert "allowed import format" in boundary["rust_preflight_stop_line"]
    assert "file size boundary" in boundary["rust_preflight_stop_line"]
    assert "must not parse uploaded content" in boundary["rust_preflight_stop_line"]
    assert "call merge_into_conversation" in boundary["rust_preflight_stop_line"]
    assert "insert or update Message rows" in boundary["rust_preflight_stop_line"]
    assert "gateway-routed to Rust" in boundary["gateway_surface"]
    assert "DEFAULT_API_UPSTREAM" in boundary["gateway_surface"]
    assert "Rust public import handler owns multipart streaming" in boundary["import_contract"]
    assert "parse_sillytavern/parse_lobehub" in boundary["import_contract"]
    assert "merge_into_conversation" in boundary["import_contract"]
    assert "ChatImportResponse materialization" in boundary["import_contract"]
    assert "parser parity" in boundary["stop_line"]
    assert "merge_into_conversation message insert/update" in boundary["stop_line"]
    assert "not table_fill/all runtime ownership" in boundary["stop_line"]
    assert "not broad /api cutover" in boundary["stop_line"]


def test_character_conversation_contracts_lock_conversation_message_regenerate_boundary():
    boundary = CONTRACTS["conversation_message_regenerate_boundary"]

    assert boundary["route"] == "POST /api/v1/conversations/messages/{message_id}/regenerate"
    assert boundary["python_route"] == "backend/app/routers/conversations.py:regenerate_message"
    assert "assistant-role check" in boundary["python_permission_gate"]
    assert "_get_owned_conversation_or_404" in boundary["python_permission_gate"]
    assert boundary["python_regenerate_shape"] == [
        "original = await _get_user_message(db, user.id, message_id)",
        "if original.role != MessageRole.ASSISTANT: raise HTTPException",
        "conv = await _get_owned_conversation_or_404(db, conversation_id=original.conversation_id, user_id=user.id)",
        "if candidate_write: await preflight_candidate_conversation_message_regenerate(user.id, message_id)",
        "regen_group = original.regen_group_id or uuid.uuid4()",
        "original.regen_group_id = regen_group when missing",
        "original.is_active = False",
        "await db.commit()",
        "if not original.parent_id: raise HTTPException",
        "parent_msg = await db.execute(select(Message).where(Message.id == original.parent_id))",
        "return _streaming_response(stream_chat_response(...))",
    ]
    assert boundary["rust_internal_preflight_helper"] == (
        "POST /_internal/conversations/message-regenerate-boundary/preflight "
        "in rust/crates/api-shell/src/app.rs"
    )
    assert "AS assistant_message_exists" in boundary["rust_preflight_query"]
    assert "AS parent_pointer_exists" in boundary["rust_preflight_query"]
    assert "AS parent_message_exists" in boundary["rust_preflight_query"]
    assert "non-mutating validation shared by the Rust public regenerate handler and Python compatibility/reference path" in boundary["rust_preflight_stop_line"]
    assert "owned assistant message" in boundary["rust_preflight_stop_line"]
    assert "parent-message gate" in boundary["rust_preflight_stop_line"]
    assert "must not assign regen_group_id" in boundary["rust_preflight_stop_line"]
    assert "call materialize_chat_sse_response" in boundary["rust_preflight_stop_line"]
    assert "gateway-routed to Rust" in boundary["gateway_surface"]
    assert "DEFAULT_API_UPSTREAM" in boundary["gateway_surface"]
    assert "Rust public regenerate_message owns owned assistant lookup via preflight" in boundary["regenerate_contract"]
    assert "materialize_chat_sse_response" in boundary["regenerate_contract"]
    assert "SSE emission" in boundary["regenerate_contract"]
    assert "not table_fill/all runtime ownership" in boundary["stop_line"]
    assert "not broad /api cutover" in boundary["stop_line"]


def test_character_conversation_contracts_remain_prep_not_public_cutover():
    assert CONTRACTS["non_claims"] == [
        "not memory-write side-effect ownership beyond character row/default auto-fill config setup",
        "not table_fill/all runtime ownership",
        "not model-preset CRUD ownership",
        "not generated-image/media Vision side-effect ownership",
        "not schedulers/workers ownership",
        "not storage/artifact handoff",
        "not broad public /api cutover",
        "not Python retirement",
    ]
