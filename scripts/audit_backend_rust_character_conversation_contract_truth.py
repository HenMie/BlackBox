#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CONTRACTS_RS = REPO_ROOT / "rust/crates/api-shell/src/character_conversation_contracts.rs"
CHARACTER_DELETE_PREFLIGHT_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/character_delete_preflight.rs"
)
CONVERSATION_DELETE_PREFLIGHT_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/conversation_delete_preflight.rs"
)
CONVERSATION_CREATE_PREFLIGHT_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/conversation_create_preflight.rs"
)
CONVERSATION_UPDATE_PREFLIGHT_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/conversation_update_preflight.rs"
)
CONVERSATION_BRANCH_SWITCH_PREFLIGHT_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/conversation_branch_switch_preflight.rs"
)
CONVERSATION_MESSAGE_DELETE_PREFLIGHT_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/conversation_message_delete_preflight.rs"
)
CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/conversation_message_batch_delete_preflight.rs"
)
CONVERSATION_MESSAGE_EDIT_PREFLIGHT_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/conversation_message_edit_preflight.rs"
)
CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/conversation_message_regenerate_preflight.rs"
)
CONVERSATION_MESSAGE_SEND_PREFLIGHT_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/conversation_message_send_preflight.rs"
)
CONVERSATION_CHAT_IMPORT_PREFLIGHT_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/conversation_chat_import_preflight.rs"
)
CONTRACT_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/character_conversation_contracts.json"
)
APP_RS = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
LIB_RS = REPO_ROOT / "rust/crates/api-shell/src/lib.rs"
RUST_PUBLIC_API_MOD = REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
CHARACTERS_PUBLIC_API_RS = REPO_ROOT / "rust/crates/api-shell/src/public_api/characters.rs"
CONVERSATIONS_PUBLIC_API_RS = REPO_ROOT / "rust/crates/api-shell/src/public_api/conversations.rs"
PYTHON_MAIN = REPO_ROOT / "backend/app/main.py"
CHARACTERS_ROUTER = REPO_ROOT / "backend/app/routers/characters.py"
CONVERSATIONS_ROUTER = REPO_ROOT / "backend/app/routers/conversations.py"
CHAT_IMPORT_ROUTER = REPO_ROOT / "backend/app/routers/chat_import.py"
NGINX_CONF = REPO_ROOT / "nginx.conf"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"
RUST_CANDIDATE_WRITE = REPO_ROOT / "backend/app/services/rust_candidate_write.py"
PUBLIC_ROUTE_FAMILY_FIXTURE = (
    REPO_ROOT
    / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
PHASE_C_RECORD = REPO_ROOT / "docs/backend-rust/phase-c-read-internalization-20260411.md"
CHARACTER_CONVERSATION_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/character-conversation-current/summary.json"
)

EXPECTED_ROUTE_FAMILIES = [
    "/api/v1/characters memory-toggle writes",
    "/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles",
    "/api/v1/conversations + chat import",
]

EXPECTED_NON_CLAIMS = [
    "not memory-write side-effect ownership beyond character row/default auto-fill config setup",
    "not table_fill/all runtime ownership",
    "not model-preset CRUD ownership",
    "not generated-image/media Vision side-effect ownership",
    "not schedulers/workers ownership",
    "not storage/artifact handoff",
    "not broad public /api cutover",
    "not Python retirement",
]

EXPECTED_CHARACTER_DELETE_CASCADE_TABLES = [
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

CHARACTER_DELETE_PERMISSION_GATE = (
    "_load_owned_character_or_404(db, character_id, user.id) selects AICharacter where "
    "id == character_id and user_id == user_id before delete"
)
CHARACTER_DELETE_PREFLIGHT_ROUTE = "/_internal/characters/delete-boundary/preflight"
CHARACTER_DELETE_PREFLIGHT_HELPER = (
    "POST /_internal/characters/delete-boundary/preflight in rust/crates/api-shell/src/app.rs"
)
CHARACTER_DELETE_PREFLIGHT_QUERY = (
    "SELECT EXISTS(SELECT 1 FROM ai_characters WHERE id = $1 AND user_id = $2) "
    "AS owned_character_exists"
)
PYTHON_CHARACTER_DELETE_PREFLIGHT_CALL = (
    "await preflight_candidate_character_delete( user_id=user.id, character_id=character_id, )"
)
CHARACTER_DELETE_SIDECAR_QUERY = "DELETE FROM ai_characters WHERE id = $1 AND user_id = $2"
CHARACTER_DETAIL_NGINX_LOCATION = (
    "location ~ \"^/api/v1/characters/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {"
)
CONVERSATION_DELETE_PERMISSION_GATE = (
    "_get_owned_conversation_or_404(db, conversation_id=conversation_id, user_id=user.id) "
    "selects Conversation where id == conversation_id and user_id == user_id before delete"
)
CONVERSATION_DELETE_PREFLIGHT_ROUTE = "/_internal/conversations/delete-boundary/preflight"
CONVERSATION_DELETE_PREFLIGHT_HELPER = (
    "POST /_internal/conversations/delete-boundary/preflight in rust/crates/api-shell/src/app.rs"
)
CONVERSATION_DELETE_PREFLIGHT_QUERY = (
    "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) "
    "AS owned_conversation_exists"
)
PYTHON_CONVERSATION_DELETE_PREFLIGHT_CALL = (
    "await preflight_candidate_conversation_delete( user_id=user.id, "
    "conversation_id=conversation_id, )"
)
PYTHON_CONVERSATION_DELETE_CATCH = (
    "except CandidateWriteClientError as err: "
    "_raise_conversation_control_plane_error(err)"
)
PYTHON_CONVERSATION_DELETE_CLEANUP_CALL = (
    "await cleanup_table_memory_by_message_ids( db, user_id, character_id, msg_ids, )"
)
CONVERSATION_DELETE_MUTATION_SHAPE = "DELETE FROM conversations WHERE id = $1 AND user_id = $2"
CONVERSATION_CREATE_PREFLIGHT_ROUTE = "/_internal/conversations/create-boundary/preflight"
CONVERSATION_CREATE_PREFLIGHT_HELPER = (
    "POST /_internal/conversations/create-boundary/preflight in rust/crates/api-shell/src/app.rs"
)
PYTHON_CONVERSATION_CREATE_PREFLIGHT_CALL = (
    "await preflight_candidate_conversation_create( user_id=user.id, "
    "create_fields=list(request_payload.keys()), )"
)
CONVERSATION_UPDATE_PERMISSION_GATE = (
    "_get_owned_conversation_or_404(db, conversation_id=conversation_id, user_id=user.id) "
    "selects Conversation where id == conversation_id and user_id == user_id before update"
)
CONVERSATION_UPDATE_PREFLIGHT_ROUTE = "/_internal/conversations/update-boundary/preflight"
CONVERSATION_BRANCH_SWITCH_PREFLIGHT_ROUTE = "/_internal/conversations/branch-switch-boundary/preflight"
CONVERSATION_UPDATE_PREFLIGHT_HELPER = (
    "POST /_internal/conversations/update-boundary/preflight in rust/crates/api-shell/src/app.rs"
)
CONVERSATION_UPDATE_PREFLIGHT_QUERY = (
    "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) "
    "AS owned_conversation_exists"
)
PYTHON_CONVERSATION_UPDATE_PREFLIGHT_CALL = (
    "await preflight_candidate_conversation_update( user_id=user.id, "
    "conversation_id=conversation_id, update_fields=list(request_payload.keys()), )"
)
PYTHON_CONVERSATION_BRANCH_SWITCH_PREFLIGHT_CALL = (
    "await preflight_candidate_conversation_branch_switch( user_id=user.id, "
    "conversation_id=conversation_id, message_id=body.message_id, )"
)
CONVERSATION_BRANCH_SWITCH_PREFLIGHT_HELPER = (
    "POST /_internal/conversations/branch-switch-boundary/preflight in rust/crates/api-shell/src/app.rs"
)
CONVERSATION_BRANCH_SWITCH_PREFLIGHT_QUERY = (
    "SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id "
    "WHERE m.id = $1 AND m.conversation_id = $2 AND c.user_id = $3 AND "
    "m.is_deleted = FALSE) AS owned_message_exists"
)
CONVERSATION_MESSAGE_DELETE_PREFLIGHT_ROUTE = "/_internal/conversations/message-delete-boundary/preflight"
CONVERSATION_MESSAGE_DELETE_PREFLIGHT_HELPER = (
    "POST /_internal/conversations/message-delete-boundary/preflight in rust/crates/api-shell/src/app.rs"
)
CONVERSATION_MESSAGE_DELETE_PREFLIGHT_QUERY = (
    "SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id "
    "WHERE m.id = $1 AND m.conversation_id = $2 AND c.user_id = $3 AND "
    "m.is_deleted = FALSE) AS owned_message_exists"
)
PYTHON_CONVERSATION_MESSAGE_DELETE_PREFLIGHT_CALL = (
    "await preflight_candidate_conversation_message_delete( user_id=user.id, "
    "conversation_id=msg.conversation_id, message_id=message_id, )"
)
CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_ROUTE = "/_internal/conversations/message-batch-delete-boundary/preflight"
CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_HELPER = (
    "POST /_internal/conversations/message-batch-delete-boundary/preflight in rust/crates/api-shell/src/app.rs"
)
CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_QUERY = (
    "SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id "
    "WHERE m.id = $1 AND m.conversation_id = $2 AND c.user_id = $3 AND "
    "m.is_deleted = FALSE) AS owned_anchor_exists"
)
PYTHON_CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_CALL = (
    "await preflight_candidate_conversation_message_batch_delete( user_id=user.id, "
    "conversation_id=conversation_id, anchor_message_id=body.message_id, )"
)
CONVERSATION_MESSAGE_EDIT_PREFLIGHT_ROUTE = "/_internal/conversations/message-edit-boundary/preflight"
CONVERSATION_MESSAGE_EDIT_PREFLIGHT_HELPER = (
    "POST /_internal/conversations/message-edit-boundary/preflight in rust/crates/api-shell/src/app.rs"
)
CONVERSATION_MESSAGE_EDIT_PREFLIGHT_QUERY = (
    "SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id "
    "WHERE m.id = $1 AND c.user_id = $2 AND m.is_deleted = FALSE) AS owned_message_exists"
)
PYTHON_CONVERSATION_MESSAGE_EDIT_PREFLIGHT_CALL = (
    "await preflight_candidate_conversation_message_edit( user_id=user.id, "
    'message_id=message_id, update_fields=["content"], )'
)
CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_ROUTE = "/_internal/conversations/message-regenerate-boundary/preflight"
CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_HELPER = (
    "POST /_internal/conversations/message-regenerate-boundary/preflight in rust/crates/api-shell/src/app.rs"
)
CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_QUERY = (
    "SELECT EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id "
    "WHERE m.id = $1 AND c.user_id = $2 AND m.is_deleted = FALSE) AS owned_message_exists, "
    "EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id "
    "WHERE m.id = $1 AND c.user_id = $2 AND m.is_deleted = FALSE AND m.role = 'assistant') "
    "AS assistant_message_exists, EXISTS(SELECT 1 FROM messages m JOIN conversations c ON c.id = m.conversation_id "
    "WHERE m.id = $1 AND c.user_id = $2 AND m.is_deleted = FALSE AND m.role = 'assistant' "
    "AND m.parent_id IS NOT NULL) AS parent_pointer_exists, EXISTS(SELECT 1 FROM messages m "
    "JOIN conversations c ON c.id = m.conversation_id JOIN messages parent ON parent.id = m.parent_id "
    "AND parent.conversation_id = m.conversation_id WHERE m.id = $1 AND c.user_id = $2 "
    "AND m.is_deleted = FALSE AND m.role = 'assistant' AND parent.is_deleted = FALSE) AS parent_message_exists"
)
PYTHON_CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_CALL = (
    "await preflight_candidate_conversation_message_regenerate( user_id=user.id, "
    "message_id=message_id, )"
)
CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE = "/_internal/conversations/message-send-boundary/preflight"
CONVERSATION_MESSAGE_SEND_PREFLIGHT_HELPER = (
    "POST /_internal/conversations/message-send-boundary/preflight in rust/crates/api-shell/src/app.rs"
)
CONVERSATION_MESSAGE_SEND_PREFLIGHT_QUERY = (
    "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) AS owned_conversation_exists, "
    "($3::uuid IS NULL OR EXISTS(SELECT 1 FROM messages m WHERE m.id = $3 AND m.conversation_id = $1 "
    "AND m.is_deleted = FALSE)) AS parent_exists, ($4::uuid IS NULL OR EXISTS(SELECT 1 FROM stickers s "
    "JOIN sticker_packs sp ON sp.id = s.pack_id WHERE s.id = $4 AND sp.user_id = $2)) AS sticker_exists, "
    "NOT EXISTS(SELECT 1 FROM unnest($5::uuid[]) AS requested(asset_id) LEFT JOIN media_assets ma "
    "ON ma.id = requested.asset_id AND ma.user_id = $2 WHERE ma.id IS NULL) AS media_assets_owned"
)
PYTHON_CONVERSATION_MESSAGE_SEND_PREFLIGHT_CALL = (
    "await preflight_candidate_conversation_message_send( user_id=user.id, "
    "conversation_id=conversation_id, parent_id=body.parent_id, has_content=body.content is not None, "
    "sticker_id=body.sticker_id, media_asset_ids=body.media_asset_ids or [], )"
)
CONVERSATION_CHAT_IMPORT_PREFLIGHT_ROUTE = "/_internal/conversations/chat-import-boundary/preflight"
CONVERSATION_CHAT_IMPORT_PREFLIGHT_HELPER = (
    "POST /_internal/conversations/chat-import-boundary/preflight in rust/crates/api-shell/src/app.rs"
)
CONVERSATION_CHAT_IMPORT_PREFLIGHT_QUERY = (
    "SELECT EXISTS(SELECT 1 FROM conversations WHERE id = $1 AND user_id = $2) "
    "AS owned_conversation_exists"
)
PYTHON_CONVERSATION_CHAT_IMPORT_PREFLIGHT_CALL = (
    "await preflight_candidate_conversation_chat_import( user_id=user.id, "
    "conversation_id=conversation_id, import_format=format.value, filename=filename, "
    "file_size_bytes=total_size, )"
)

PUBLIC_PREFIXES = [
    "/api/v1/conversations",
]
CHARACTER_MEMORY_TOGGLE_ROUTER = (
    "PATCH /api/v1/characters/{character_id}/memory-toggles "
    "in rust/crates/api-shell/src/public_api/mod.rs; Python characters router is not mounted"
)
CHARACTER_MEMORY_TOGGLE_GATEWAY_SURFACE = (
    "PATCH path family /api/v1/characters/{character_id}/memory-toggles -> "
    "RUST_API_UPSTREAM; GET/POST/OPTIONS /api/v1/characters and "
    "GET/PATCH/DELETE/OPTIONS /api/v1/characters/{character_id} use their own "
    "RUST_API_UPSTREAM CRUD exceptions; broad location /api/ remains DEFAULT_API_UPSTREAM; "
    "Python app has no mounted characters rollback target"
)
CHARACTER_CRUD_ROUTER = (
    "GET/POST /api/v1/characters plus GET/PATCH/DELETE "
    "/api/v1/characters/{character_id} in rust/crates/api-shell/src/public_api/mod.rs; "
    "create/update/exact DELETE are gateway-routed to Rust; Python characters router is not mounted"
)
CHARACTER_CRUD_GATEWAY_SURFACE = (
    "GET/POST/OPTIONS /api/v1/characters and GET/PATCH/DELETE/OPTIONS "
    "/api/v1/characters/{character_id} -> RUST_API_UPSTREAM exact/regex exceptions "
    "with non-allowed-method fallback to DEFAULT_API_UPSTREAM; character create/update/exact DELETE are Rust-owned among character writes; "
    "Python app has no mounted characters rollback target"
)
CHARACTER_MEMORY_TOGGLE_NGINX_LOCATION = (
    "location ~ \"^/api/v1/characters/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/memory-toggles$\" {"
)
CONVERSATION_READ_ROUTER = (
    "GET/POST/OPTIONS /api/v1/conversations, "
    "GET/PATCH/DELETE/OPTIONS /api/v1/conversations/{conversation_id}, "
    "GET/POST/OPTIONS /api/v1/conversations/{conversation_id}/messages, "
    "GET/OPTIONS /api/v1/conversations/{conversation_id}/branches, "
    "POST/OPTIONS /api/v1/conversations/{conversation_id}/branches/switch, "
    "PATCH/DELETE/OPTIONS /api/v1/conversations/messages/{message_id}, "
    "POST/OPTIONS /api/v1/conversations/messages/{message_id}/regenerate, "
    "POST/OPTIONS /api/v1/conversations/{conversation_id}/messages/delete-from, and "
    "POST/OPTIONS /api/v1/conversations/{conversation_id}/import "
    "in rust/crates/api-shell/src/public_api/mod.rs; "
    "Python conversations/chat_import routers are not mounted"
)
CONVERSATION_READ_GATEWAY_SURFACE = (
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
CONVERSATION_READ_NGINX_LOCATIONS = (
    "location = /api/v1/conversations {",
    "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
    "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/messages$\" {",
    "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/branches$\" {",
    "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/branches/switch$\" {",
    "location ~ \"^/api/v1/conversations/messages/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
    "location ~ \"^/api/v1/conversations/messages/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/regenerate$\" {",
    "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/messages/delete-from$\" {",
    "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/import$\" {",
)



def now_utc_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")



def ensure_artifact_dir(path: Path | None) -> Path:
    if path is not None:
        artifact_dir = path if path.is_absolute() else (REPO_ROOT / path)
        artifact_dir = artifact_dir.resolve()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        return artifact_dir
    artifact_dir = (
        REPO_ROOT
        / ".omx"
        / "artifacts"
        / f"backend-rust-character-conversation-contract-truth-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir



def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)



def _read(path: Path) -> str:
    return path.read_text()



def _read_json(path: Path) -> Any:
    return json.loads(path.read_text())


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        return None
    return payload



def _normalize(text: str) -> str:
    return " ".join(text.split())



def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)




def _section_between(text: str, start_marker: str, end_marker: str) -> str:
    try:
        start = text.index(start_marker)
    except ValueError:
        return ""
    try:
        end = text.index(end_marker, start + len(start_marker))
    except ValueError:
        end = len(text)
    return text[start:end]

def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    try:
        start = lines.index(heading) + 1
    except ValueError:
        return ""
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])



def _table_rows(markdown: str, heading: str) -> list[dict[str, str]]:
    lines = markdown.splitlines()
    start = lines.index(heading)
    table_start = start + 1
    while table_start < len(lines) and not lines[table_start].startswith("|"):
        table_start += 1
    headers = [cell.strip() for cell in lines[table_start].split("|")[1:-1]]
    rows: list[dict[str, str]] = []
    for line in lines[table_start + 2 :]:
        if not line.startswith("|"):
            break
        values = [cell.strip() for cell in line.split("|")[1:-1]]
        rows.append(dict(zip(headers, values, strict=True)))
    return rows



def _location_block(nginx_conf: str, location_line: str) -> str:
    lines = nginx_conf.splitlines()
    for idx, line in enumerate(lines):
        if line.strip() != location_line:
            continue
        block_lines = [line]
        depth = line.count("{") - line.count("}")
        for block_line in lines[idx + 1 :]:
            block_lines.append(block_line)
            depth += block_line.count("{") - block_line.count("}")
            if depth == 0:
                break
        return "\n".join(block_lines)
    return ""



def _location_has_proxy(
    nginx_conf: str,
    location_line: str,
    proxy_upstream: str,
) -> bool:
    return proxy_upstream in _location_block(nginx_conf, location_line)



def _route_family_row(
    public_route_family_fixture: dict[str, Any], route_family: str
) -> dict[str, Any]:
    return next(
        row
        for row in public_route_family_fixture["contracts"]
        if row["route_family"] == route_family
    )


def _row_has_expected_pairs(row: dict[str, Any], expected: dict[str, Any]) -> bool:
    return all(row.get(key) == value for key, value in expected.items())



def audit_contract_fixture(fixture: dict[str, Any]) -> dict[str, bool]:
    surfaces = fixture.get("surfaces", [])
    character_memory_toggle = surfaces[0] if surfaces else {}
    character_crud = surfaces[1] if len(surfaces) > 1 else {}
    conversation = surfaces[2] if len(surfaces) > 2 else {}
    delete_boundary = fixture.get("character_delete_boundary", {})
    conversation_create_boundary = fixture.get("conversation_create_boundary", {})
    conversation_delete_boundary = fixture.get("conversation_delete_boundary", {})
    conversation_update_boundary = fixture.get("conversation_update_boundary", {})
    conversation_branch_switch_boundary = fixture.get("conversation_branch_switch_boundary", {})
    conversation_message_delete_boundary = fixture.get("conversation_message_delete_boundary", {})
    conversation_message_batch_delete_boundary = fixture.get("conversation_message_batch_delete_boundary", {})
    conversation_message_edit_boundary = fixture.get("conversation_message_edit_boundary", {})
    conversation_message_send_boundary = fixture.get("conversation_message_send_boundary", {})
    conversation_chat_import_boundary = fixture.get("conversation_chat_import_boundary", {})
    conversation_message_regenerate_boundary = fixture.get("conversation_message_regenerate_boundary", {})
    return {
        "fixture_lists_exact_f_c_surfaces": [
            surface.get("route_family") for surface in surfaces
        ]
        == EXPECTED_ROUTE_FAMILIES,
        "fixture_keeps_surfaces_owner_scoped_and_not_ready": all(
            (
                surface.get("phase_f_batch", "").startswith("F-C ")
                or surface.get("phase_f_batch", "").startswith("G031 ")
                or surface.get("phase_f_batch", "").startswith("G033 ")
            )
            and surface.get("cutover_ready") is False
            and surface.get("rust_internal_helpers")
            for surface in surfaces
        )
        and character_memory_toggle.get("traffic_owner")
        == "Rust-owned route-family (memory-toggle path regex exception -> Rust; no mounted Python characters rollback target)"
        and character_memory_toggle.get("rollback_target")
        == "No Python characters rollback target; restore reviewed Python characters route target or approved service before rollback"
        and character_memory_toggle.get("rust_public_router") == CHARACTER_MEMORY_TOGGLE_ROUTER
        and character_memory_toggle.get("gateway_surface")
        == CHARACTER_MEMORY_TOGGLE_GATEWAY_SURFACE
        and character_crud.get("traffic_owner")
        == "Rust-owned route-family (character list/detail GET/OPTIONS plus POST create, PATCH update, and exact DELETE -> Rust; no mounted Python characters rollback target)"
        and character_crud.get("rollback_target")
        == "No Python characters rollback target; restore reviewed Python characters route target or approved service before rollback"
        and character_crud.get("rust_public_router") == CHARACTER_CRUD_ROUTER
        and character_crud.get("gateway_surface") == CHARACTER_CRUD_GATEWAY_SURFACE
        and conversation.get("traffic_owner") == "Rust-owned route-family (conversation list/create/detail/update/delete, message read/send, branch read/switch, message edit/delete/delete-from, message-regenerate, and chat-import routes -> Rust; no mounted Python conversation/chat-import rollback target)"
        and conversation.get("rollback_target") == "No Python conversation/chat-import rollback target; restore reviewed Python conversation/chat-import route target or approved service before rollback"
        and conversation.get("rust_public_router") == CONVERSATION_READ_ROUTER
        and conversation.get("gateway_surface") == CONVERSATION_READ_GATEWAY_SURFACE,
        "fixture_preserves_character_memory_toggle_retirement_stop_line": _has_all(
            "\n".join(character_memory_toggle.get("rust_internal_helpers", [])),
            "/_internal/character-memory/toggles/apply",
        )
        and _has_all(
            character_memory_toggle.get("parity_status", ""),
            "memory-toggle write exception is Rust-owned",
            "Python characters router is compatibility/reference only",
        )
        and _has_all(
            character_memory_toggle.get("stop_line", ""),
            "Characters route-family Python rollback dependency is retired",
            "no mounted Python rollback target",
            "memory-write side-effect ownership",
            "broad /api",
            "Python retirement",
        ),
        "fixture_preserves_character_helper_stop_line": _has_all(
            "\n".join(character_crud.get("rust_internal_helpers", [])),
            "/_internal/characters/read-contracts",
            "/_internal/characters/error/not-found/materialize",
            CHARACTER_DELETE_PREFLIGHT_ROUTE,
            "/_internal/character-memory/recall/create-payload",
        )
        and _has_all(
            character_crud.get("stop_line", ""),
            "Characters route-family Python rollback dependency is retired",
            "memory-write side-effect ownership beyond character row/default auto-fill config setup",
            "broad /api",
            "Python retirement",
        ),
        "fixture_preserves_conversation_sse_stop_line": _has_all(
            "\n".join(conversation.get("rust_internal_helpers", [])),
            "/_internal/conversations/read-contracts",
            "/_internal/conversations/message-history/read-contracts",
            CONVERSATION_CREATE_PREFLIGHT_ROUTE,
            CONVERSATION_DELETE_PREFLIGHT_ROUTE,
            CONVERSATION_UPDATE_PREFLIGHT_ROUTE,
            CONVERSATION_BRANCH_SWITCH_PREFLIGHT_ROUTE,
            CONVERSATION_MESSAGE_DELETE_PREFLIGHT_ROUTE,
            CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_ROUTE,
            CONVERSATION_MESSAGE_EDIT_PREFLIGHT_ROUTE,
            CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE,
            CONVERSATION_CHAT_IMPORT_PREFLIGHT_ROUTE,
            CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_ROUTE,
            "/_internal/conversations/error/not-found/materialize",
            "/_internal/candidate-write/message-start",
            "/_internal/candidate-write/chat-finalize",
            "/_internal/candidate-write/message-content",
        )
        and conversation.get("rust_public_router") == CONVERSATION_READ_ROUTER
        and _has_all(
            conversation.get("parity_status", ""),
            "Rust-owned conversation/chat-import route-family",
            "gateway-routed Rust GET/POST/OPTIONS conversation list/create, GET/PATCH/DELETE/OPTIONS detail/update/delete, GET/POST/OPTIONS messages, GET/OPTIONS branches, POST/OPTIONS branch-switch, PATCH/DELETE/OPTIONS message edit/delete, POST/OPTIONS message send/regenerate, POST/OPTIONS delete-from, and POST/OPTIONS chat-import handlers",
            "Python conversations/chat_import routers are compatibility/reference only",
            )
        and conversation.get("db_write_owner")
        == "Rust public conversation/chat-import handlers own conversation create/update/delete row writes, conversation-delete cleanup parity, branch-switch, message edit/delete/delete-from cleanup parity, chat import parser/merge writes, streaming message send/regeneration SSE, token usage events, and writeback enqueue where applicable; Python conversations/chat_import routers not mounted; memory table_fill/all and writeback finalize/result shaping remain outside this route-family retirement slice"
        and _has_all(
            conversation.get("stop_line", ""),
            "Conversation/chat-import route-family Python rollback dependency is retired",
            "not broad /api cutover",
            "not storage/artifact handoff",
            "not schedulers/workers ownership outside current Rust lanes",
            "not table_fill/all or writeback runtime ownership",
            "not approval/review closure",
            "not Python retirement",
        ),
        "fixture_keeps_character_delete_boundary_explicit": delete_boundary.get("route")
        == "DELETE /api/v1/characters/{character_id}"
        and delete_boundary.get("python_route")
        == "backend/app/routers/characters.py:delete_character"
        and delete_boundary.get("python_permission_gate") == CHARACTER_DELETE_PERMISSION_GATE
        and delete_boundary.get("python_delete_shape")
        == [
            "_load_owned_character_or_404(...) before delete",
            "if candidate_write: await preflight_candidate_character_delete(user.id, character_id)",
            "await db.delete(character)",
            "await db.commit()",
        ]
        and delete_boundary.get("rust_internal_preflight_helper")
        == CHARACTER_DELETE_PREFLIGHT_HELPER
        and delete_boundary.get("rust_preflight_query") == CHARACTER_DELETE_PREFLIGHT_QUERY
        and _has_all(
            delete_boundary.get("rust_preflight_stop_line", ""),
            "validates owned-character existence only",
            "non-mutating",
            "must not execute DELETE",
            "issue downstream cleanup deletes",
        )
        and delete_boundary.get("rust_public_sidecar")
        == "rust/crates/api-shell/src/public_api/characters.rs::delete_character"
        and delete_boundary.get("rust_sidecar_query") == CHARACTER_DELETE_SIDECAR_QUERY
        and _has_all(
            delete_boundary.get("gateway_surface", ""),
            "gateway-routed to Rust",
            "GET/DELETE/OPTIONS",
            "non-allowed methods fall back to DEFAULT_API_UPSTREAM",
        )
        and delete_boundary.get("cascade_tables") == EXPECTED_CHARACTER_DELETE_CASCADE_TABLES
        and _has_all(
            delete_boundary.get("cascade_contract", ""),
            "DB-level ondelete=CASCADE",
            "must not issue prompt/conversation/memory/social/calendar/vector/autofill deletes itself",
        )
        and _has_all(
            delete_boundary.get("stop_line", ""),
            "owned delete preflight shape",
            "bounded Rust public DELETE execution",
            "Python route code is compatibility/reference only",
            "not create/update ownership",
            "not manual downstream cleanup ownership beyond DB cascade",
            "not memory-write side-effect ownership",
            "not broad /api cutover",
            "not Python retirement",
        ),
        "fixture_keeps_conversation_create_boundary_explicit": conversation_create_boundary.get("route")
        == "POST /api/v1/conversations"
        and conversation_create_boundary.get("python_route")
        == "backend/app/routers/conversations.py:create_conversation"
        and conversation_create_boundary.get("python_create_shape")
        == [
            "request_payload = body.model_dump(exclude_unset=True)",
            "await _resolve_user_profile_for_conversation(db, user, body.user_profile_id)",
            "if candidate_write: await preflight_candidate_conversation_create(user.id, create_fields=list(request_payload.keys()))",
            "conv = Conversation(user_id=user.id, character_id=body.character_id, title=body.title, user_profile_id=profile.id)",
            "db.add(conv)",
            "await db.commit()",
            "await db.refresh(conv)",
            "ConversationResponse",
        ]
        and conversation_create_boundary.get("rust_internal_preflight_helper")
        == CONVERSATION_CREATE_PREFLIGHT_HELPER
        and _has_all(
            conversation_create_boundary.get("rust_preflight_stop_line", ""),
            "non-mutating internal prep only",
            "required character_id boundary",
            "must not validate character ownership",
            "insert Conversation rows",
            "route gateway traffic",
        )
        and _has_all(
            conversation_create_boundary.get("gateway_surface", ""),
            "gateway-routed to Rust",
            "GET/POST/OPTIONS",
            "fall back to DEFAULT_API_UPSTREAM",
        )
        and _has_all(
            conversation_create_boundary.get("create_contract", ""),
            "Rust public create_conversation owns user-profile resolution",
            "Conversation insertion",
            "default active status",
            "ConversationResponse materialization",
        )
        and _has_all(
            conversation_create_boundary.get("stop_line", ""),
            "gateway-routed Rust POST ownership",
            "user_profile resolution",
            "Conversation insert/default active status",
            "ConversationResponse materialization",
            "gateway-routed Rust POST ownership",
            "not table_fill/all runtime ownership",
            "not broad /api cutover",
            "not Python retirement",
        ),
        "fixture_keeps_conversation_delete_boundary_explicit": conversation_delete_boundary.get("route")
        == "DELETE /api/v1/conversations/{conversation_id}"
        and conversation_delete_boundary.get("python_route")
        == "backend/app/routers/conversations.py:delete_conversation"
        and conversation_delete_boundary.get("python_permission_gate")
        == CONVERSATION_DELETE_PERMISSION_GATE
        and conversation_delete_boundary.get("python_delete_shape")
        == [
            "_get_owned_conversation_or_404(...) before delete",
            "if candidate_write: await preflight_candidate_conversation_delete(user.id, conversation_id)",
            "collect non-deleted Message.id values before delete",
            "await db.delete(conv)",
            "await db.commit()",
            "best-effort mark_memory_health_stale/delete_vectors_by_message_ids/cleanup_table_memory_by_message_ids after commit",
        ]
        and conversation_delete_boundary.get("rust_internal_preflight_helper")
        == CONVERSATION_DELETE_PREFLIGHT_HELPER
        and conversation_delete_boundary.get("rust_preflight_query")
        == CONVERSATION_DELETE_PREFLIGHT_QUERY
        and _has_all(
            conversation_delete_boundary.get("rust_preflight_stop_line", ""),
            "validates owned-conversation existence only",
            "non-mutating",
            "must not execute DELETE",
            "collect message IDs",
            "delete vectors",
            "clean table memory",
        )
        and _has_all(
            conversation_delete_boundary.get("gateway_surface", ""),
            "gateway-routed to Rust",
            "GET/PATCH/DELETE/OPTIONS",
            "fall back to DEFAULT_API_UPSTREAM",
        )
        and _has_all(
            conversation_delete_boundary.get("cleanup_contract", ""),
            "Rust public delete_conversation owns message-id inventory",
            "scoped conversation DELETE",
            "DB cascade reliance",
            "mark_memory_health_stale",
            "delete_vectors_by_message_ids",
            "cleanup_table_memory_by_message_ids",
            "Python route code is compatibility/reference only",
        )
        and _has_all(
            conversation_delete_boundary.get("stop_line", ""),
            "gateway-routed Rust DELETE ownership",
            "owned-conversation gating",
            "non-deleted message inventory",
            "scoped conversation delete",
            "DB cascade reliance",
            "best-effort memory/vector/table cleanup parity",
            "not table_fill/all runtime ownership",
            "not broad /api cutover",
            "not Python retirement",
        ),
        "fixture_keeps_conversation_update_boundary_explicit": conversation_update_boundary.get("route")
        == "PATCH /api/v1/conversations/{conversation_id}"
        and conversation_update_boundary.get("python_route")
        == "backend/app/routers/conversations.py:update_conversation"
        and conversation_update_boundary.get("python_permission_gate")
        == CONVERSATION_UPDATE_PERMISSION_GATE
        and conversation_update_boundary.get("python_update_shape")
        == [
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
        and conversation_update_boundary.get("rust_internal_preflight_helper")
        == CONVERSATION_UPDATE_PREFLIGHT_HELPER
        and conversation_update_boundary.get("rust_preflight_query")
        == CONVERSATION_UPDATE_PREFLIGHT_QUERY
        and _has_all(
            conversation_update_boundary.get("rust_preflight_stop_line", ""),
            "validates owned-conversation existence only",
            "non-mutating",
            "must not execute UPDATE",
            "validate user_profile_id ownership",
            "set title/status/profile bindings",
            "route gateway traffic",
        )
        and _has_all(
            conversation_update_boundary.get("gateway_surface", ""),
            "gateway-routed to Rust",
            "GET/PATCH/OPTIONS",
            "fall back to DEFAULT_API_UPSTREAM",
        )
        and _has_all(
            conversation_update_boundary.get("update_contract", ""),
            "Rust public update_conversation owns user_profile_id null rejection",
            "title/status/profile mutation",
            "message count lookup",
            "message count lookup",
            "ConversationResponse materialization",
        )
        and _has_all(
            conversation_update_boundary.get("stop_line", ""),
            "gateway-routed Rust PATCH ownership",
            "user_profile_id null/ownership validation",
            "sparse title/status/profile mutation",
            "response materialization",
            "gateway-routed Rust PATCH ownership",
            "not table_fill/all runtime ownership",
            "not broad /api cutover",
            "not Python retirement",
        ),
        "fixture_keeps_conversation_branch_switch_boundary_explicit": conversation_branch_switch_boundary.get("route")
        == "POST /api/v1/conversations/{conversation_id}/branches/switch"
        and conversation_branch_switch_boundary.get("python_route")
        == "backend/app/routers/conversations.py:switch_branch"
        and _has_all(
            conversation_branch_switch_boundary.get("python_permission_gate", ""),
            "_get_owned_conversation_or_404",
            "_get_user_message",
            "msg.conversation_id == conversation_id",
        )
        and conversation_branch_switch_boundary.get("python_switch_shape")
        == [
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
        and conversation_branch_switch_boundary.get("rust_internal_preflight_helper")
        == CONVERSATION_BRANCH_SWITCH_PREFLIGHT_HELPER
        and conversation_branch_switch_boundary.get("rust_preflight_query")
        == CONVERSATION_BRANCH_SWITCH_PREFLIGHT_QUERY
        and _has_all(
            conversation_branch_switch_boundary.get("rust_preflight_stop_line", ""),
            "non-mutating internal prep only",
            "owned message-in-conversation",
            "must not deactivate siblings",
            "mark messages active",
            "add a gateway branch-switch POST exception",
        )
        and _has_all(
            conversation_branch_switch_boundary.get("gateway_surface", ""),
            "gateway-routed to Rust",
            "POST/OPTIONS",
            "fall back to DEFAULT_API_UPSTREAM",
        )
        and _has_all(
            conversation_branch_switch_boundary.get("switch_contract", ""),
            "Rust public switch_branch owns _get_owned_conversation_or_404 parity",
            "_get_user_message parity",
            "deactivate_siblings parity",
            "msg.is_active mutation",
            "MessageResponse materialization",
            "Python route code is compatibility/reference only",
        )
        and _has_all(
            conversation_branch_switch_boundary.get("stop_line", ""),
            "gateway-routed Rust POST ownership",
            "owned conversation/message validation",
            "sibling deactivation",
            "active-message mutation",
            "MessageResponse materialization",
            "not table_fill/all runtime ownership",
            "not broad /api cutover",
            "not Python retirement",
        ),
        "fixture_keeps_conversation_message_edit_boundary_explicit": conversation_message_edit_boundary.get("route")
        == "PATCH /api/v1/conversations/messages/{message_id}"
        and conversation_message_edit_boundary.get("python_route")
        == "backend/app/routers/conversations.py:edit_message"
        and _has_all(
            conversation_message_edit_boundary.get("python_permission_gate", ""),
            "_get_user_message",
            "Conversation.user_id == user_id",
            "Message.is_deleted == False",
        )
        and conversation_message_edit_boundary.get("python_edit_shape")
        == [
            "original = await _get_user_message(db, user.id, message_id)",
            "if candidate_write: await preflight_candidate_conversation_message_edit(user.id, message_id, update_fields=['content'])",
            "original.content = body.content",
            "await db.commit()",
            "await db.refresh(original)",
            "enriched = await _enrich_messages(db, [original])",
            "return enriched[0]",
        ]
        and conversation_message_edit_boundary.get("rust_internal_preflight_helper")
        == CONVERSATION_MESSAGE_EDIT_PREFLIGHT_HELPER
        and conversation_message_edit_boundary.get("rust_preflight_query")
        == CONVERSATION_MESSAGE_EDIT_PREFLIGHT_QUERY
        and _has_all(
            conversation_message_edit_boundary.get("rust_preflight_stop_line", ""),
            "non-mutating internal prep only",
            "owned message existence",
            "content edit field allowlist",
            "must not update message content",
            "add a gateway message PATCH exception",
        )
        and _has_all(
            conversation_message_edit_boundary.get("gateway_surface", ""),
            "gateway-routed to Rust",
            "DEFAULT_API_UPSTREAM",
        )
        and _has_all(
            conversation_message_edit_boundary.get("edit_contract", ""),
            "Rust public edit_message owns _get_user_message parity",
            "content validation/mutation",
            "media enrichment",
            "MessageResponse materialization",
            "Python route code is compatibility/reference only",
        )
        and _has_all(
            conversation_message_edit_boundary.get("stop_line", ""),
            "gateway-routed Rust PATCH ownership",
            "owned-message lookup",
            "content validation/mutation",
            "MessageResponse materialization",
            "not table_fill/all runtime ownership",
            "not broad /api cutover",
            "not Python retirement",
        ),
        "fixture_keeps_conversation_message_delete_boundary_explicit": conversation_message_delete_boundary.get("route")
        == "DELETE /api/v1/conversations/messages/{message_id}"
        and conversation_message_delete_boundary.get("python_route")
        == "backend/app/routers/conversations.py:delete_message"
        and _has_all(
            conversation_message_delete_boundary.get("python_permission_gate", ""),
            "_get_user_message",
            "_get_owned_conversation_or_404",
            "before soft-delete mutation",
        )
        and conversation_message_delete_boundary.get("python_delete_shape")
        == [
            "msg = await _get_user_message(db, user.id, message_id)",
            "conv = await _get_owned_conversation_or_404(db, conversation_id=msg.conversation_id, user_id=user.id)",
            "if candidate_write: await preflight_candidate_conversation_message_delete(user.id, msg.conversation_id, message_id)",
            "msg.is_deleted = True",
            "await db.commit()",
            "best-effort mark_memory_health_stale/delete_vectors_by_message_ids/cleanup_table_memory_by_message_ids after commit",
        ]
        and conversation_message_delete_boundary.get("rust_internal_preflight_helper")
        == CONVERSATION_MESSAGE_DELETE_PREFLIGHT_HELPER
        and conversation_message_delete_boundary.get("rust_preflight_query")
        == CONVERSATION_MESSAGE_DELETE_PREFLIGHT_QUERY
        and _has_all(
            conversation_message_delete_boundary.get("rust_preflight_stop_line", ""),
            "non-mutating internal prep only",
            "owned message-in-conversation",
            "must not set is_deleted",
            "mark memory health stale",
            "delete vectors",
            "add a gateway message DELETE exception",
        )
        and _has_all(
            conversation_message_delete_boundary.get("gateway_surface", ""),
            "gateway-routed to Rust",
            "DEFAULT_API_UPSTREAM",
        )
        and _has_all(
            conversation_message_delete_boundary.get("delete_contract", ""),
            "Rust public delete_message owns _get_user_message parity",
            "msg.is_deleted mutation",
            "mark_memory_health_stale",
            "delete_vectors_by_message_ids",
            "cleanup_table_memory_by_message_ids",
            "Python route code is compatibility/reference only",
        )
        and _has_all(
            conversation_message_delete_boundary.get("stop_line", ""),
            "gateway-routed Rust DELETE ownership",
            "owned-message lookup",
            "soft delete",
            "best-effort memory/vector/table cleanup parity",
            "not table_fill/all runtime ownership",
            "not broad /api cutover",
            "not Python retirement",
        ),
        "fixture_keeps_conversation_message_batch_delete_boundary_explicit": conversation_message_batch_delete_boundary.get("route")
        == "POST /api/v1/conversations/{conversation_id}/messages/delete-from"
        and conversation_message_batch_delete_boundary.get("python_route")
        == "backend/app/routers/conversations.py:delete_messages_from"
        and _has_all(
            conversation_message_batch_delete_boundary.get("python_permission_gate", ""),
            "_get_owned_conversation_or_404",
            "_get_user_message",
            "anchor.conversation_id == conversation_id",
            "before batch soft-delete mutation",
        )
        and conversation_message_batch_delete_boundary.get("python_delete_from_shape")
        == [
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
        and conversation_message_batch_delete_boundary.get("rust_internal_preflight_helper")
        == CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_HELPER
        and conversation_message_batch_delete_boundary.get("rust_preflight_query")
        == CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_QUERY
        and _has_all(
            conversation_message_batch_delete_boundary.get("rust_preflight_stop_line", ""),
            "non-mutating internal prep only",
            "owned anchor message-in-conversation",
            "must not collect message ids",
            "update is_deleted",
            "mark memory health stale",
            "delete vectors",
            "add a gateway delete-from exception",
        )
        and _has_all(
            conversation_message_batch_delete_boundary.get("gateway_surface", ""),
            "gateway-routed to Rust",
            "DEFAULT_API_UPSTREAM",
        )
        and _has_all(
            conversation_message_batch_delete_boundary.get("delete_from_contract", ""),
            "Rust public delete_messages_from owns _get_owned_conversation_or_404 parity",
            "_get_user_message parity",
            "anchor conversation validation",
            "message-id inventory",
            "UPDATE messages SET is_deleted",
            "mark_memory_health_stale",
            "delete_vectors_by_message_ids",
            "cleanup_table_memory_by_message_ids",
            "BatchDeleteResult materialization",
            "Python route code is compatibility/reference only",
        )
        and _has_all(
            conversation_message_batch_delete_boundary.get("stop_line", ""),
            "gateway-routed Rust delete-from ownership",
            "owned conversation/anchor validation",
            "message-id inventory",
            "UPDATE messages SET is_deleted",
            "best-effort memory/vector/table cleanup parity",
            "BatchDeleteResult materialization",
            "not table_fill/all runtime ownership",
            "not broad /api cutover",
            "not Python retirement",
        ),

        "fixture_keeps_conversation_message_send_boundary_explicit": conversation_message_send_boundary.get("route")
        == "POST /api/v1/conversations/{conversation_id}/messages"
        and conversation_message_send_boundary.get("python_route")
        == "backend/app/routers/conversations.py:send_message"
        and _has_all(
            conversation_message_send_boundary.get("python_permission_gate", ""),
            "_get_owned_conversation_or_404",
            "non-empty content/sticker/media check",
            "_validate_parent",
            "user-owned MediaAsset lookup",
            "user-owned Sticker/StickerPack lookup",
        )
        and conversation_message_send_boundary.get("python_send_shape")
        == [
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
        and conversation_message_send_boundary.get("rust_internal_preflight_helper")
        == CONVERSATION_MESSAGE_SEND_PREFLIGHT_HELPER
        and conversation_message_send_boundary.get("rust_preflight_query")
        == CONVERSATION_MESSAGE_SEND_PREFLIGHT_QUERY
        and _has_all(
            conversation_message_send_boundary.get("rust_preflight_stop_line", ""),
            "non-mutating validation shared by the Rust public send handler and Python compatibility/reference path",
            "owned conversation",
            "non-empty content/sticker/media boundary",
            "optional parent message",
            "user-owned media assets",
            "user-owned sticker gate",
            "must not insert Message rows",
            "attach MessageMedia rows",
            "call materialize_chat_sse_response",
            "emit SSE",
            "widen broad /api",
            "does not retire Python",
        )
        and _has_all(
            conversation_message_send_boundary.get("gateway_surface", ""),
            "POST/OPTIONS /api/v1/conversations/{conversation_id}/messages is gateway-routed to Rust",
            "GET/OPTIONS on the same path remains the Rust message-history read handler",
            "non-GET/POST/OPTIONS falls back to DEFAULT_API_UPSTREAM",
            "Python send_message is compatibility/reference only; no mounted rollback target remains",
        )
        and _has_all(
            conversation_message_send_boundary.get("send_contract", ""),
            "Rust public send_message owns owned-conversation gating via preflight",
            "empty-send rejection",
            "_validate_parent-compatible parent validation",
            "Message construction",
            "MessageMedia attachment",
            "materialize_chat_sse_response SSE emission",
            "token_usage event emission",
            "memory writeback enqueue where applicable",
            "Python route code is compatibility/reference only",
        )
        and _has_all(
            conversation_message_send_boundary.get("stop_line", ""),
            "gateway-routed Rust POST ownership",
            "owned conversation",
            "non-empty content/sticker/media validation",
            "Message row persistence",
            "MessageMedia attachment",
            "SSE response materialization",
            "token usage event emission",
            "writeback enqueue where applicable",
            "not table_fill/all runtime ownership",
            "not storage/artifact handoff",
            "not schedulers/workers ownership",
            "not broad /api cutover",
            "not Python retirement",
        ),
        "fixture_keeps_conversation_chat_import_boundary_explicit": conversation_chat_import_boundary.get("route")
        == "POST /api/v1/conversations/{conversation_id}/import"
        and conversation_chat_import_boundary.get("python_route")
        == "backend/app/routers/chat_import.py:import_chat_history"
        and _has_all(
            conversation_chat_import_boundary.get("python_permission_gate", ""),
            "get_or_404",
            "ImportFormat",
            "MAX_IMPORT_SIZE",
        )
        and conversation_chat_import_boundary.get("python_import_shape")
        == [
            "await get_or_404(db, Conversation, id=conversation_id, user_id=user.id)",
            "validate filename extension for ImportFormat.SILLYTAVERN or ImportFormat.LOBEHUB",
            "stream UploadFile chunks and enforce MAX_IMPORT_SIZE",
            "if candidate_write: await preflight_candidate_conversation_chat_import(user.id, conversation_id, format.value, filename, total_size)",
            "if format == ImportFormat.SILLYTAVERN: parse_sillytavern(raw) else parse_lobehub(raw)",
            "stats = await merge_into_conversation(db, conversation_id, user.id, imported)",
            "return ChatImportResponse",
        ]
        and conversation_chat_import_boundary.get("rust_internal_preflight_helper")
        == CONVERSATION_CHAT_IMPORT_PREFLIGHT_HELPER
        and conversation_chat_import_boundary.get("rust_preflight_query")
        == CONVERSATION_CHAT_IMPORT_PREFLIGHT_QUERY
        and _has_all(
            conversation_chat_import_boundary.get("rust_preflight_stop_line", ""),
            "non-mutating validation shared by the Rust public import handler and Python compatibility/reference path",
            "allowed import format",
            "filename extension",
            "file size boundary",
            "must not parse uploaded content",
            "call merge_into_conversation",
            "insert or update Message rows",
            "transfer SSE/message send/regeneration ownership",
        )
        and _has_all(
            conversation_chat_import_boundary.get("gateway_surface", ""),
            "gateway-routed to Rust",
            "POST/OPTIONS",
            "DEFAULT_API_UPSTREAM",
        )
        and _has_all(
            conversation_chat_import_boundary.get("import_contract", ""),
            "Rust public import handler owns multipart streaming",
            "parse_sillytavern/parse_lobehub",
            "merge_into_conversation",
            "message insert/update",
            "ChatImportResponse materialization",
        )
        and _has_all(
            conversation_chat_import_boundary.get("stop_line", ""),
            "owned conversation",
            "50MB size enforcement",
            "parser parity",
            "merge_into_conversation message insert/update",
            "parent/regen repair",
            "not table_fill/all runtime ownership",
            "not broad /api cutover",
            "not Python retirement",
        ),
        "fixture_keeps_conversation_message_regenerate_boundary_explicit": conversation_message_regenerate_boundary.get("route")
        == "POST /api/v1/conversations/messages/{message_id}/regenerate"
        and conversation_message_regenerate_boundary.get("python_route")
        == "backend/app/routers/conversations.py:regenerate_message"
        and _has_all(
            conversation_message_regenerate_boundary.get("python_permission_gate", ""),
            "_get_user_message",
            "assistant-role check",
            "_get_owned_conversation_or_404",
            "before regenerate mutation",
        )
        and conversation_message_regenerate_boundary.get("python_regenerate_shape")
        == [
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
        and conversation_message_regenerate_boundary.get("rust_internal_preflight_helper")
        == CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_HELPER
        and conversation_message_regenerate_boundary.get("rust_preflight_query")
        == CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_QUERY
        and _has_all(
            conversation_message_regenerate_boundary.get("rust_preflight_stop_line", ""),
            "non-mutating validation shared by the Rust public regenerate handler and Python compatibility/reference path",
            "owned assistant message",
            "parent-message gate",
            "must not assign regen_group_id",
            "call materialize_chat_sse_response",
            "emit SSE",
            "widen broad /api",
            "does not retire Python",
        )
        and _has_all(
            conversation_message_regenerate_boundary.get("gateway_surface", ""),
            "gateway-routed to Rust",
            "DEFAULT_API_UPSTREAM",
        )
        and _has_all(
            conversation_message_regenerate_boundary.get("regenerate_contract", ""),
            "Rust public regenerate_message owns owned assistant lookup via preflight",
            "assistant-role rejection",
            "owned conversation/parent loading",
            "regen_group_id assignment",
            "original inactive mutation",
            "materialize_chat_sse_response SSE emission",
            "token_usage event emission",
            "memory writeback enqueue where applicable",
            "Python route code is compatibility/reference only",
        )
        and _has_all(
            conversation_message_regenerate_boundary.get("stop_line", ""),
            "gateway-routed Rust POST ownership",
            "owned assistant message and parent-message validation",
            "regen_group_id assignment",
            "original inactive mutation",
            "parent loading",
            "SSE response materialization",
            "token usage event emission",
            "writeback enqueue where applicable",
            "not table_fill/all runtime ownership",
            "not storage/artifact handoff",
            "not schedulers/workers ownership",
            "not broad /api cutover",
            "not Python retirement",
        ),
        "fixture_keeps_non_claims_explicit": fixture.get("non_claims")
        == EXPECTED_NON_CLAIMS,
    }



def audit_rust_contract_surface(
    *,
    contracts_rs: str,
    character_delete_preflight_rs: str,
    conversation_create_preflight_rs: str,
    conversation_delete_preflight_rs: str,
    conversation_update_preflight_rs: str,
    conversation_branch_switch_preflight_rs: str,
    conversation_message_delete_preflight_rs: str,
    conversation_message_batch_delete_preflight_rs: str,
    conversation_message_edit_preflight_rs: str,
    conversation_message_send_preflight_rs: str,
    conversation_chat_import_preflight_rs: str,
    conversation_message_regenerate_preflight_rs: str,
    app_rs: str,
    lib_rs: str,
) -> dict[str, bool]:
    return {
        "rust_contract_module_matches_fixture_and_stop_lines": _has_all(
            contracts_rs,
            "pub struct CharacterConversationSurfaceContract",
            "pub struct CharacterConversationContracts",
            "pub struct CharacterDeleteBoundaryContract",
            "pub struct ConversationCreateBoundaryContract",
            "pub struct ConversationDeleteBoundaryContract",
            "pub struct ConversationUpdateBoundaryContract",
            "pub struct ConversationBranchSwitchBoundaryContract",
            "pub struct ConversationMessageDeleteBoundaryContract",
            "pub struct ConversationMessageBatchDeleteBoundaryContract",
            "pub struct ConversationMessageEditBoundaryContract",
            "pub struct ConversationMessageSendBoundaryContract",
            "pub struct ConversationChatImportBoundaryContract",
            "pub struct ConversationMessageRegenerateBoundaryContract",
            "pub rust_internal_preflight_helper: String",
            "pub rust_preflight_query: String",
            "pub rust_preflight_stop_line: String",
            "pub fn character_conversation_contracts() -> CharacterConversationContracts",
            "character_conversation_contracts_match_shared_truth_source",
            "character_conversation_contracts_keep_f_c_prep_below_public_cutover",
            "character_conversation_contracts_anchor_existing_helper_truth",
            "character_conversation_contracts_lock_character_delete_boundary",
            "character_conversation_contracts_lock_conversation_create_boundary",
            "character_conversation_contracts_lock_conversation_delete_boundary",
            "character_conversation_contracts_lock_conversation_update_boundary",
            "character_conversation_contracts_lock_conversation_branch_switch_boundary",
            "character_conversation_contracts_lock_conversation_message_delete_boundary",
            "character_conversation_contracts_lock_conversation_message_batch_delete_boundary",
            "character_conversation_contracts_lock_conversation_message_edit_boundary",
            "character_conversation_contracts_lock_conversation_message_send_boundary",
            "character_conversation_contracts_lock_conversation_chat_import_boundary",
            "character_conversation_contracts_lock_conversation_message_regenerate_boundary",
            "/api/v1/characters memory-toggle writes",
            CHARACTER_DELETE_PREFLIGHT_ROUTE,
            CONVERSATION_CREATE_PREFLIGHT_ROUTE,
            CONVERSATION_DELETE_PREFLIGHT_ROUTE,
            CONVERSATION_UPDATE_PREFLIGHT_ROUTE,
            CONVERSATION_BRANCH_SWITCH_PREFLIGHT_ROUTE,
            CONVERSATION_MESSAGE_DELETE_PREFLIGHT_ROUTE,
            CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_ROUTE,
            CONVERSATION_MESSAGE_EDIT_PREFLIGHT_ROUTE,
            CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE,
            CONVERSATION_CHAT_IMPORT_PREFLIGHT_ROUTE,
            CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_ROUTE,
            "POST/OPTIONS chat-import handlers",
            "chat import parser/merge writes",
            "gateway-routed Rust PATCH ownership",
            "gateway-routed Rust DELETE ownership",
            "not table_fill/all runtime ownership",
            "gateway-routed Rust POST ownership",
            "gateway-routed Rust PATCH ownership",
            "gateway-routed Rust DELETE ownership",
            "gateway-routed Rust delete-from ownership",
            "not table_fill/all runtime ownership",
            "not table_fill/all runtime ownership",
            "Rust-owned conversation/chat-import route-family",
            "gateway-routed Rust GET/POST/OPTIONS conversation list/create, GET/PATCH/DELETE/OPTIONS detail/update/delete, GET/POST/OPTIONS messages, GET/OPTIONS branches, POST/OPTIONS branch-switch, PATCH/DELETE/OPTIONS message edit/delete, POST/OPTIONS message send/regenerate, POST/OPTIONS delete-from, and POST/OPTIONS chat-import handlers",
            "Python conversations/chat_import routers are compatibility/reference only",
        ),
        "rust_conversation_create_preflight_module_is_non_mutating_create_field_gate": _has_all(
            conversation_create_preflight_rs,
            "pub const CONVERSATION_CREATE_PREFLIGHT_ROUTE",
            CONVERSATION_CREATE_PREFLIGHT_ROUTE,
            "pub const CONVERSATION_CREATE_PREFLIGHT_STOP_LINE",
            "non-mutating internal prep only",
            "does not validate character ownership",
            "does not resolve user_profile_id",
            "does not insert Conversation rows",
            "does not route gateway traffic",
            "pub const CONVERSATION_CREATE_ALLOWED_FIELDS",
            '["character_id", "title", "user_profile_id"]',
            "pub const CONVERSATION_CREATE_REQUIRED_FIELDS",
            '["character_id"]',
            "pub struct ConversationCreatePreflightRequest",
            "pub struct ConversationCreatePreflightResponse",
            "pub fn preflight_conversation_create(",
            "create_allowed: true",
            "non_mutating: true",
            "Public Rust create_conversation owns user-profile resolution",
            "conversation_create_preflight_uses_non_mutating_create_field_allowlist",
            "conversation_create_preflight_response_keeps_stop_line_below_cutover",
            "conversation_create_preflight_rejects_fields_outside_conversation_create",
            "conversation_create_preflight_requires_character_id_boundary",
        )
        and "INSERT INTO conversations" not in conversation_create_preflight_rs
        and "UPDATE conversations" not in conversation_create_preflight_rs
        and "DELETE FROM" not in conversation_create_preflight_rs,
        "rust_delete_preflight_module_is_non_mutating_owned_gate": _has_all(
            character_delete_preflight_rs,
            "pub const CHARACTER_DELETE_PREFLIGHT_ROUTE",
            CHARACTER_DELETE_PREFLIGHT_ROUTE,
            "pub const CHARACTER_DELETE_PREFLIGHT_SELECT_SQL",
            CHARACTER_DELETE_PREFLIGHT_QUERY,
            "pub const CHARACTER_DELETE_MUTATION_SQL_SHAPE",
            CHARACTER_DELETE_SIDECAR_QUERY,
            "pub const CHARACTER_DELETE_PREFLIGHT_STOP_LINE",
            "non-mutating internal prep only",
            "does not execute DELETE",
            "does not add a gateway DELETE exception",
            "pub struct CharacterDeletePreflightRequest",
            "pub struct CharacterDeletePreflightResponse",
            "pub async fn preflight_character_delete(",
            "sqlx::query(CHARACTER_DELETE_PREFLIGHT_SELECT_SQL)",
            "owned_character_exists",
            "CharacterDeletePreflightError::NotFound",
            "character_conversation_delete_preflight_uses_non_mutating_owned_select",
            "character_conversation_delete_preflight_response_keeps_stop_line_below_cutover",
        )
        and "sqlx::query(CHARACTER_DELETE_MUTATION_SQL_SHAPE)" not in character_delete_preflight_rs
        and character_delete_preflight_rs.count("DELETE FROM ai_characters") == 1
        and "DELETE FROM prompt_templates" not in character_delete_preflight_rs
        and "DELETE FROM conversations" not in character_delete_preflight_rs
        and "DELETE FROM memory_" not in character_delete_preflight_rs
        and "DELETE FROM chat_memory_vectors" not in character_delete_preflight_rs
        and "DELETE FROM auto_fill_configs" not in character_delete_preflight_rs,
        "rust_conversation_delete_preflight_module_is_non_mutating_owned_gate": _has_all(
            conversation_delete_preflight_rs,
            "pub const CONVERSATION_DELETE_PREFLIGHT_ROUTE",
            CONVERSATION_DELETE_PREFLIGHT_ROUTE,
            "pub const CONVERSATION_DELETE_PREFLIGHT_SELECT_SQL",
            CONVERSATION_DELETE_PREFLIGHT_QUERY,
            "pub const CONVERSATION_DELETE_MUTATION_SQL_SHAPE",
            CONVERSATION_DELETE_MUTATION_SHAPE,
            "pub const CONVERSATION_DELETE_PREFLIGHT_STOP_LINE",
            "non-mutating internal prep only",
            "does not execute DELETE",
            "does not collect message IDs",
            "does not delete vectors or table memory",
            "production gateway DELETE ownership lives",
            "pub struct ConversationDeletePreflightRequest",
            "pub struct ConversationDeletePreflightResponse",
            "pub async fn preflight_conversation_delete(",
            "sqlx::query(CONVERSATION_DELETE_PREFLIGHT_SELECT_SQL)",
            "owned_conversation_exists",
            "ConversationDeletePreflightError::NotFound",
            "conversation_delete_preflight_uses_non_mutating_owned_select",
            "conversation_delete_preflight_response_keeps_stop_line_below_cutover",
        )
        and "sqlx::query(CONVERSATION_DELETE_MUTATION_SQL_SHAPE)"
        not in conversation_delete_preflight_rs
        and conversation_delete_preflight_rs.count("DELETE FROM conversations") == 1
        and "DELETE FROM messages" not in conversation_delete_preflight_rs
        and "DELETE FROM chat_memory_vectors" not in conversation_delete_preflight_rs
        and "DELETE FROM memory_" not in conversation_delete_preflight_rs,
        "rust_conversation_update_preflight_module_is_non_mutating_owned_gate": _has_all(
            conversation_update_preflight_rs,
            "pub const CONVERSATION_UPDATE_PREFLIGHT_ROUTE",
            CONVERSATION_UPDATE_PREFLIGHT_ROUTE,
            "pub const CONVERSATION_UPDATE_PREFLIGHT_SELECT_SQL",
            CONVERSATION_UPDATE_PREFLIGHT_QUERY,
            "pub const CONVERSATION_UPDATE_PREFLIGHT_STOP_LINE",
            "non-mutating internal prep only",
            "does not execute UPDATE",
            "does not validate user_profile_id ownership",
            "does not set title/status/profile bindings",
            "does not route gateway traffic",
            "pub const CONVERSATION_UPDATE_ALLOWED_FIELDS",
            '["title", "status", "user_profile_id"]',
            "pub struct ConversationUpdatePreflightRequest",
            "pub struct ConversationUpdatePreflightResponse",
            "pub async fn preflight_conversation_update(",
            "sqlx::query(CONVERSATION_UPDATE_PREFLIGHT_SELECT_SQL)",
            "owned_conversation_exists",
            "ConversationUpdatePreflightError::NotFound",
            "ConversationUpdatePreflightError::InvalidField",
            "conversation_update_preflight_uses_non_mutating_owned_select_and_field_allowlist",
            "conversation_update_preflight_response_keeps_stop_line_below_cutover",
            "conversation_update_preflight_rejects_fields_outside_conversation_update",
        )
        and "UPDATE conversations" not in conversation_update_preflight_rs
        and "sqlx::query(\"UPDATE" not in conversation_update_preflight_rs
        and "DELETE FROM" not in conversation_update_preflight_rs,
        "rust_conversation_branch_switch_preflight_module_is_non_mutating_owned_message_gate": _has_all(
            conversation_branch_switch_preflight_rs,
            "pub const CONVERSATION_BRANCH_SWITCH_PREFLIGHT_ROUTE",
            CONVERSATION_BRANCH_SWITCH_PREFLIGHT_ROUTE,
            "pub const CONVERSATION_BRANCH_SWITCH_PREFLIGHT_SELECT_SQL",
            CONVERSATION_BRANCH_SWITCH_PREFLIGHT_QUERY,
            "pub const CONVERSATION_BRANCH_SWITCH_PREFLIGHT_STOP_LINE",
            "non-mutating internal prep only",
            "does not deactivate siblings",
            "does not mark messages active",
            "does not add a gateway branch-switch POST exception",
            "pub struct ConversationBranchSwitchPreflightRequest",
            "pub struct ConversationBranchSwitchPreflightResponse",
            "pub async fn preflight_conversation_branch_switch(",
            "sqlx::query(CONVERSATION_BRANCH_SWITCH_PREFLIGHT_SELECT_SQL)",
            "owned_message_exists",
            "ConversationBranchSwitchPreflightError::NotFound",
            "conversation_branch_switch_preflight_uses_non_mutating_owned_message_select",
            "conversation_branch_switch_preflight_response_keeps_stop_line_below_cutover",
        )
        and "UPDATE messages" not in conversation_branch_switch_preflight_rs
        and "UPDATE conversations" not in conversation_branch_switch_preflight_rs
        and 'sqlx::query("DELETE' not in conversation_branch_switch_preflight_rs
        and "DELETE FROM messages" not in conversation_branch_switch_preflight_rs
        and "DELETE FROM conversations" not in conversation_branch_switch_preflight_rs,
        "rust_conversation_message_delete_preflight_module_is_non_mutating_owned_message_gate": _has_all(
            conversation_message_delete_preflight_rs,
            "pub const CONVERSATION_MESSAGE_DELETE_PREFLIGHT_ROUTE",
            CONVERSATION_MESSAGE_DELETE_PREFLIGHT_ROUTE,
            "pub const CONVERSATION_MESSAGE_DELETE_PREFLIGHT_SELECT_SQL",
            CONVERSATION_MESSAGE_DELETE_PREFLIGHT_QUERY,
            "pub const CONVERSATION_MESSAGE_DELETE_PREFLIGHT_STOP_LINE",
            "non-mutating internal prep only",
            "does not set is_deleted",
            "does not commit or refresh",
            "does not mark memory health stale",
            "does not delete vectors or clean table memory",
            "does not add a gateway message DELETE exception",
            "pub struct ConversationMessageDeletePreflightRequest",
            "pub struct ConversationMessageDeletePreflightResponse",
            "pub async fn preflight_conversation_message_delete(",
            "sqlx::query(CONVERSATION_MESSAGE_DELETE_PREFLIGHT_SELECT_SQL)",
            "owned_message_exists",
            "delete_allowed: true",
            "non_mutating: true",
            "Python remains owner of _get_user_message",
            "ConversationMessageDeletePreflightError::NotFound",
            "conversation_message_delete_preflight_uses_non_mutating_owned_message_select",
            "conversation_message_delete_preflight_response_keeps_stop_line_below_cutover",
        )
        and "UPDATE messages" not in conversation_message_delete_preflight_rs
        and "UPDATE conversations" not in conversation_message_delete_preflight_rs
        and 'sqlx::query("DELETE' not in conversation_message_delete_preflight_rs
        and "DELETE FROM messages" not in conversation_message_delete_preflight_rs
        and "DELETE FROM conversations" not in conversation_message_delete_preflight_rs,
        "rust_conversation_message_batch_delete_preflight_module_is_non_mutating_owned_anchor_gate": _has_all(
            conversation_message_batch_delete_preflight_rs,
            "pub const CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_ROUTE",
            CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_ROUTE,
            "pub const CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_SELECT_SQL",
            CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_QUERY,
            "pub const CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_STOP_LINE",
            "non-mutating internal prep only",
            "does not collect message ids",
            "does not update is_deleted",
            "does not commit or refresh",
            "does not mark memory health stale",
            "does not delete vectors or clean table memory",
            "does not add a gateway delete-from exception",
            "pub struct ConversationMessageBatchDeletePreflightRequest",
            "pub struct ConversationMessageBatchDeletePreflightResponse",
            "pub async fn preflight_conversation_message_batch_delete(",
            "sqlx::query(CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_SELECT_SQL)",
            "owned_anchor_exists",
            "batch_delete_allowed: true",
            "non_mutating: true",
            "Python remains owner of _get_owned_conversation_or_404",
            "ConversationMessageBatchDeletePreflightError::NotFound",
            "conversation_message_batch_delete_preflight_uses_non_mutating_owned_anchor_select",
            "conversation_message_batch_delete_preflight_response_keeps_stop_line_below_cutover",
        )
        and 'sqlx::query("UPDATE' not in conversation_message_batch_delete_preflight_rs
        and 'sqlx::query("DELETE' not in conversation_message_batch_delete_preflight_rs
        and "DELETE FROM messages" not in conversation_message_batch_delete_preflight_rs
        and "DELETE FROM conversations" not in conversation_message_batch_delete_preflight_rs,
        "rust_conversation_message_edit_preflight_module_is_non_mutating_owned_message_gate": _has_all(
            conversation_message_edit_preflight_rs,
            "pub const CONVERSATION_MESSAGE_EDIT_PREFLIGHT_ROUTE",
            CONVERSATION_MESSAGE_EDIT_PREFLIGHT_ROUTE,
            "pub const CONVERSATION_MESSAGE_EDIT_PREFLIGHT_SELECT_SQL",
            CONVERSATION_MESSAGE_EDIT_PREFLIGHT_QUERY,
            "pub const CONVERSATION_MESSAGE_EDIT_PREFLIGHT_STOP_LINE",
            "non-mutating internal prep only",
            "does not update message content",
            "does not commit or refresh",
            "does not enrich media",
            "does not add a gateway message PATCH exception",
            "pub const CONVERSATION_MESSAGE_EDIT_ALLOWED_FIELDS",
            '["content"]',
            "pub struct ConversationMessageEditPreflightRequest",
            "pub struct ConversationMessageEditPreflightResponse",
            "pub async fn preflight_conversation_message_edit(",
            "sqlx::query(CONVERSATION_MESSAGE_EDIT_PREFLIGHT_SELECT_SQL)",
            "owned_message_exists",
            "edit_allowed: true",
            "non_mutating: true",
            "allowed_update_fields: CONVERSATION_MESSAGE_EDIT_ALLOWED_FIELDS.to_vec()",
            "Python remains owner of _get_user_message",
            "ConversationMessageEditPreflightError::NotFound",
            "ConversationMessageEditPreflightError::InvalidField",
            "conversation_message_edit_preflight_uses_non_mutating_owned_message_select_and_field_allowlist",
            "conversation_message_edit_preflight_response_keeps_stop_line_below_cutover",
            "conversation_message_edit_preflight_rejects_fields_outside_content",
        )
        and "UPDATE messages" not in conversation_message_edit_preflight_rs
        and "UPDATE conversations" not in conversation_message_edit_preflight_rs
        and 'sqlx::query("DELETE' not in conversation_message_edit_preflight_rs
        and "DELETE FROM messages" not in conversation_message_edit_preflight_rs
        and "DELETE FROM conversations" not in conversation_message_edit_preflight_rs,
        "rust_conversation_message_send_preflight_module_is_non_mutating_send_gate": _has_all(
            conversation_message_send_preflight_rs,
            "pub const CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE",
            CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE,
            "pub const CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL",
            CONVERSATION_MESSAGE_SEND_PREFLIGHT_QUERY,
            "pub const CONVERSATION_MESSAGE_SEND_PREFLIGHT_STOP_LINE",
            "non-mutating validation shared by the Rust public send handler and Python compatibility/reference path",
            "must not insert Message rows",
            "attach MessageMedia rows",
            "call materialize_chat_sse_response",
            "emit SSE",
            "widen broad /api",
            "does not retire Python",
            "pub struct ConversationMessageSendPreflightRequest",
            "pub struct ConversationMessageSendPreflightResponse",
            "pub async fn preflight_conversation_message_send(",
            "sqlx::query(CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL)",
            "owned_conversation_exists",
            "parent_exists",
            "sticker_exists",
            "media_assets_owned",
            "send_allowed: true",
            "non_mutating: true",
            "Rust public send_message owns owned-conversation gating via preflight",
            "ConversationMessageSendPreflightError::ConversationNotFound",
            "ConversationMessageSendPreflightError::MissingContentOrAttachment",
            "ConversationMessageSendPreflightError::ParentNotFound",
            "ConversationMessageSendPreflightError::MediaAssetsNotFound",
            "ConversationMessageSendPreflightError::StickerNotFound",
            "conversation_message_send_preflight_uses_non_mutating_boundary_select",
            "conversation_message_send_preflight_response_keeps_stop_line_below_cutover",
            "conversation_message_send_preflight_rejects_empty_send_boundary",
        )
        and "INSERT INTO" not in conversation_message_send_preflight_rs
        and "UPDATE messages" not in conversation_message_send_preflight_rs
        and "UPDATE conversations" not in conversation_message_send_preflight_rs
        and 'sqlx::query("DELETE' not in conversation_message_send_preflight_rs
        and "DELETE FROM messages" not in conversation_message_send_preflight_rs
        and "DELETE FROM conversations" not in conversation_message_send_preflight_rs,
        "rust_conversation_chat_import_preflight_module_is_non_mutating_import_gate": _has_all(
            conversation_chat_import_preflight_rs,
            "pub const CONVERSATION_CHAT_IMPORT_PREFLIGHT_ROUTE",
            CONVERSATION_CHAT_IMPORT_PREFLIGHT_ROUTE,
            "pub const CONVERSATION_CHAT_IMPORT_PREFLIGHT_SELECT_SQL",
            CONVERSATION_CHAT_IMPORT_PREFLIGHT_QUERY,
            "pub const CONVERSATION_CHAT_IMPORT_MAX_SIZE_BYTES",
            "pub const CONVERSATION_CHAT_IMPORT_ALLOWED_FORMATS",
            "pub const CONVERSATION_CHAT_IMPORT_PREFLIGHT_STOP_LINE",
            "non-mutating validation",
            "shared by the Rust public import handler and Python compatibility/reference path",
            "does not parse uploaded content",
            "does not call parse_sillytavern or parse_lobehub",
            "does not call merge_into_conversation",
            "does not insert or update Message rows",
            "does not transfer SSE/message send/regeneration ownership",
            "pub struct ConversationChatImportPreflightRequest",
            "pub struct ConversationChatImportPreflightResponse",
            "pub async fn preflight_conversation_chat_import(",
            "sqlx::query(CONVERSATION_CHAT_IMPORT_PREFLIGHT_SELECT_SQL)",
            "owned_conversation_exists",
            "import_allowed: true",
            "non_mutating: true",
            "Rust public import handler owns UploadFile multipart streaming",
            "ConversationChatImportPreflightError::ConversationNotFound",
            "ConversationChatImportPreflightError::InvalidFormat",
            "ConversationChatImportPreflightError::InvalidFilename",
            "ConversationChatImportPreflightError::FileTooLarge",
            "conversation_chat_import_preflight_uses_non_mutating_boundary_select",
            "conversation_chat_import_preflight_response_keeps_stop_line_below_cutover",
            "conversation_chat_import_preflight_rejects_wrong_extension",
            "conversation_chat_import_preflight_rejects_unknown_format",
        )
        and "INSERT INTO" not in conversation_chat_import_preflight_rs
        and "UPDATE messages" not in conversation_chat_import_preflight_rs
        and "UPDATE conversations" not in conversation_chat_import_preflight_rs
        and 'sqlx::query("DELETE' not in conversation_chat_import_preflight_rs
        and "DELETE FROM messages" not in conversation_chat_import_preflight_rs
        and "DELETE FROM conversations" not in conversation_chat_import_preflight_rs,
        "rust_conversation_message_regenerate_preflight_module_is_non_mutating_assistant_parent_gate": _has_all(
            conversation_message_regenerate_preflight_rs,
            "pub const CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_ROUTE",
            CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_ROUTE,
            "pub const CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_SELECT_SQL",
            CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_QUERY,
            "pub const CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_STOP_LINE",
            "non-mutating validation shared by the Rust public regenerate handler and Python compatibility/reference path",
            "must not assign regen_group_id",
            "call materialize_chat_sse_response",
            "emit SSE",
            "widen broad /api",
            "does not retire Python",
            "pub struct ConversationMessageRegeneratePreflightRequest",
            "pub struct ConversationMessageRegeneratePreflightResponse",
            "pub async fn preflight_conversation_message_regenerate(",
            "sqlx::query(CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_SELECT_SQL)",
            "owned_message_exists",
            "assistant_message_exists",
            "parent_pointer_exists",
            "parent_message_exists",
            "regenerate_allowed: true",
            "non_mutating: true",
            "Rust public regenerate_message owns owned assistant lookup via preflight",
            "ConversationMessageRegeneratePreflightError::NotFound",
            "ConversationMessageRegeneratePreflightError::InvalidRole",
            "ConversationMessageRegeneratePreflightError::MissingParentPointer",
            "ConversationMessageRegeneratePreflightError::MissingParentMessage",
            "conversation_message_regenerate_preflight_uses_non_mutating_assistant_parent_select",
            "conversation_message_regenerate_preflight_response_keeps_stop_line_below_cutover",
        )
        and "UPDATE messages" not in conversation_message_regenerate_preflight_rs
        and "UPDATE conversations" not in conversation_message_regenerate_preflight_rs
        and 'sqlx::query("DELETE' not in conversation_message_regenerate_preflight_rs
        and "DELETE FROM messages" not in conversation_message_regenerate_preflight_rs
        and "DELETE FROM conversations" not in conversation_message_regenerate_preflight_rs,
        "rust_parity_payload_and_endpoint_expose_contracts": _has_all(
            app_rs,
            "pub character_conversation_contracts: CharacterConversationContracts",
            "character_conversation_contracts: character_conversation_contracts()",
            "CHARACTER_DELETE_PREFLIGHT_ROUTE",
            "post(character_delete_boundary_preflight)",
            "CONVERSATION_CREATE_PREFLIGHT_ROUTE",
            "post(conversation_create_boundary_preflight)",
            "CONVERSATION_DELETE_PREFLIGHT_ROUTE",
            "post(conversation_delete_boundary_preflight)",
            "CONVERSATION_UPDATE_PREFLIGHT_ROUTE",
            "post(conversation_update_boundary_preflight)",
            "CONVERSATION_BRANCH_SWITCH_PREFLIGHT_ROUTE",
            "post(conversation_branch_switch_boundary_preflight)",
            "CONVERSATION_MESSAGE_DELETE_PREFLIGHT_ROUTE",
            "post(conversation_message_delete_boundary_preflight)",
            "CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_ROUTE",
            "post(conversation_message_batch_delete_boundary_preflight)",
            "CONVERSATION_MESSAGE_EDIT_PREFLIGHT_ROUTE",
            "post(conversation_message_edit_boundary_preflight)",
            "CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE",
            "post(conversation_message_send_boundary_preflight)",
            "CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE",
            "post(conversation_message_send_boundary_preflight)",
            "CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_ROUTE",
            "post(conversation_message_regenerate_boundary_preflight)",
            '"/_internal/character-conversations/contracts"',
            "Json(character_conversation_contracts())",
            "async fn character_delete_boundary_preflight(",
            "preflight_character_delete(pool, &request)",
            "async fn conversation_create_boundary_preflight(",
            "preflight_conversation_create(&request)",
            "async fn conversation_delete_boundary_preflight(",
            "preflight_conversation_delete(pool, &request)",
            "async fn conversation_update_boundary_preflight(",
            "preflight_conversation_update(pool, &request)",
            "async fn conversation_branch_switch_boundary_preflight(",
            "preflight_conversation_branch_switch(pool, &request)",
            "async fn conversation_message_edit_boundary_preflight(",
            "preflight_conversation_message_edit(pool, &request)",
            "map_conversation_message_edit_preflight_error",
            "async fn conversation_message_send_boundary_preflight(",
            "preflight_conversation_message_send(pool, &request)",
            "map_conversation_message_send_preflight_error",
            "async fn conversation_message_regenerate_boundary_preflight(",
            "preflight_conversation_message_regenerate(pool, &request)",
            "map_conversation_message_regenerate_preflight_error",
            "async fn conversation_message_delete_boundary_preflight(",
            "preflight_conversation_message_delete(pool, &request)",
            "map_conversation_message_delete_preflight_error",
            "async fn conversation_message_batch_delete_boundary_preflight(",
            "preflight_conversation_message_batch_delete(pool, &request)",
            "map_conversation_message_batch_delete_preflight_error",
            "router_rejects_internal_character_delete_preflight_without_db_pool",
            "router_serves_internal_conversation_create_preflight_without_db_pool",
            "router_rejects_internal_conversation_delete_preflight_without_db_pool",
            "router_rejects_internal_conversation_update_preflight_without_db_pool",
            "router_rejects_internal_conversation_branch_switch_preflight_without_db_pool",
            "router_rejects_internal_conversation_message_edit_preflight_without_db_pool",
            "router_rejects_internal_conversation_message_send_preflight_without_db_pool",
            "router_rejects_internal_conversation_message_regenerate_preflight_without_db_pool",
            "router_rejects_internal_conversation_message_delete_preflight_without_db_pool",
            "router_rejects_internal_conversation_message_batch_delete_preflight_without_db_pool",
            "router_serves_internal_character_conversation_contracts",
        )
        and _has_all(
            lib_rs,
            "pub mod character_conversation_contracts;",
            "pub mod character_delete_preflight;",
            "pub mod conversation_create_preflight;",
            "pub mod conversation_delete_preflight;",
            "pub mod conversation_update_preflight;",
            "pub mod conversation_branch_switch_preflight;",
            "pub mod conversation_message_delete_preflight;",
            "pub mod conversation_message_batch_delete_preflight;",
            "pub mod conversation_message_edit_preflight;",
            "pub mod conversation_message_send_preflight;",
            "pub mod conversation_message_regenerate_preflight;",
            "CharacterConversationContracts",
            "CharacterConversationSurfaceContract",
            "CharacterDeleteBoundaryContract",
            "ConversationCreateBoundaryContract",
            "ConversationDeleteBoundaryContract",
            "ConversationUpdateBoundaryContract",
            "ConversationBranchSwitchBoundaryContract",
            "ConversationMessageDeleteBoundaryContract",
            "ConversationMessageBatchDeleteBoundaryContract",
            "ConversationMessageEditBoundaryContract",
            "ConversationMessageSendBoundaryContract",
            "ConversationMessageRegenerateBoundaryContract",
            "CharacterDeletePreflightRequest",
            "preflight_character_delete",
            "ConversationCreatePreflightRequest",
            "preflight_conversation_create",
            "CONVERSATION_CREATE_PREFLIGHT_ROUTE",
            "ConversationDeletePreflightRequest",
            "preflight_conversation_delete",
            "ConversationUpdatePreflightRequest",
            "preflight_conversation_update",
            "ConversationBranchSwitchPreflightRequest",
            "preflight_conversation_branch_switch",
            "CONVERSATION_BRANCH_SWITCH_PREFLIGHT_ROUTE",
            "ConversationMessageDeletePreflightRequest",
            "preflight_conversation_message_delete",
            "CONVERSATION_MESSAGE_DELETE_PREFLIGHT_ROUTE",
            "ConversationMessageBatchDeletePreflightRequest",
            "preflight_conversation_message_batch_delete",
            "CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_ROUTE",
            "ConversationMessageEditPreflightRequest",
            "preflight_conversation_message_edit",
            "CONVERSATION_MESSAGE_EDIT_PREFLIGHT_ROUTE",
            "ConversationMessageSendPreflightRequest",
            "preflight_conversation_message_send",
            "CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE",
            "ConversationMessageRegeneratePreflightRequest",
            "preflight_conversation_message_regenerate",
            "CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_ROUTE",
            "character_conversation_contracts",
            "CONVERSATION_DELETE_PREFLIGHT_ROUTE",
            "preflight_conversation_delete",
            "CONVERSATION_UPDATE_PREFLIGHT_ROUTE",
            "preflight_conversation_update",
        ),
    }



def audit_python_gateway_boundary(
    *,
    python_main: str,
    characters_router: str,
    conversations_router: str,
    chat_import_router: str,
    nginx_conf: str,
    entrypoint: str,
    rust_public_api_mod: str,
) -> dict[str, bool]:
    normalized_main = _normalize(python_main)
    normalized_nginx = _normalize(nginx_conf)
    normalized_entrypoint = _normalize(entrypoint)
    normalized_public_api_mod = _normalize(rust_public_api_mod)
    return {
        "python_main_retires_conversation_chat_import_and_character_routers": (
            "app.include_router(chat_import.router)" not in normalized_main
            and "app.include_router(conversations.router)" not in normalized_main
            and " chat_import," not in normalized_main
            and "\n    chat_import," not in python_main
            and " conversations," not in normalized_main
            and "\n    conversations," not in python_main
            and "from app.routers import chat_import" not in python_main
            and "from app.routers import conversations" not in python_main
        )
        and "app.include_router(characters.router)" not in normalized_main
        and " characters," not in normalized_main
        and "\n    characters," not in python_main
        and "from app.routers import characters" not in python_main,
        "python_routers_keep_public_prefixes_as_compatibility_reference": _has_all(
            characters_router,
            'router = APIRouter(prefix="/api/v1/characters", tags=["characters"])',
        )
        and _has_all(
            conversations_router,
            'router = APIRouter(prefix="/api/v1/conversations", tags=["conversations"])',
        )
        and _has_all(
            chat_import_router,
            'router = APIRouter(prefix="/api/v1/conversations", tags=["chat-import"])',
        ),
        "gateway_keeps_f_c_traffic_on_default_python_lane_except_character_crud": _has_all(
            normalized_nginx,
            "location /api/ {",
            "proxy_pass http://${DEFAULT_API_UPSTREAM};",
        )
        and "location ^~ /api/v1/conversations" not in nginx_conf
        and _has_all(
            _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[0]),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[1]),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[2]),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[3]),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[4]),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[5]),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(PATCH|DELETE|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[6]),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[7]),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and CHARACTER_MEMORY_TOGGLE_NGINX_LOCATION in nginx_conf
        and _location_has_proxy(
            nginx_conf,
            CHARACTER_MEMORY_TOGGLE_NGINX_LOCATION,
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and "location = /api/v1/characters" in nginx_conf
        and CHARACTER_DETAIL_NGINX_LOCATION in nginx_conf
        and _has_all(
            _location_block(nginx_conf, CHARACTER_DETAIL_NGINX_LOCATION),
            "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and "location ^~ /api/v1/characters" not in nginx_conf,
        "entrypoint_does_not_create_f_c_rust_upstream_exception": _has_all(
            normalized_entrypoint,
            'export DEFAULT_API_UPSTREAM="${DEFAULT_API_UPSTREAM:-$default_api_upstream}"',
            'export RUST_API_UPSTREAM="${RUST_API_UPSTREAM:-$rust_api_upstream}"',
        )
        and not any(
            key in entrypoint
            for key in [
                "CHARACTERS_API_UPSTREAM",
                "CONVERSATIONS_API_UPSTREAM",
                "CHAT_IMPORT_API_UPSTREAM",
            ]
        ),
        "rust_public_api_limits_f_c_sidecars_to_character_crud_toggle_and_conversation_create_update_reads": _has_all(
            normalized_public_api_mod,
            '"/api/v1/characters", get(characters::list_characters).post(characters::create_character),',
            '"/api/v1/characters/{character_id}"',
            "get(characters::get_character)",
            "patch(characters::update_character)",
            "delete(characters::delete_character)",
            '"/api/v1/characters/{character_id}/memory-toggles"',
            "patch(characters::update_memory_toggles)",
            '"/api/v1/conversations"',
            "get(conversations::list_conversations)",
            '"/api/v1/conversations/{conversation_id}"',
            "get(conversations::get_conversation)",
            "delete(conversations::delete_conversation)",
            '"/api/v1/conversations/{conversation_id}/messages"',
            "get(conversations::list_messages)",
            '"/api/v1/conversations/{conversation_id}/branches"',
            "get(conversations::list_branches)",
            '"/api/v1/conversations/{conversation_id}/branches/switch"',
            "post(conversations::switch_branch)",
            '"/api/v1/conversations/messages/{message_id}"',
            "patch(conversations::edit_message).delete(conversations::delete_message)",
            '"/api/v1/conversations/messages/{message_id}/regenerate"',
            "post(conversations::regenerate_message)",
            '"/api/v1/conversations/{conversation_id}/messages/delete-from"',
            "post(conversations::delete_messages_from)",
        )
        and 'post(characters::create_character)' in rust_public_api_mod
        and 'patch(characters::update_character)' in rust_public_api_mod
        and rust_public_api_mod.count('patch(characters::') == 2
        and rust_public_api_mod.count('delete(characters::delete_character)') == 1
        and 'post(conversations::create_conversation)' in rust_public_api_mod
        and 'patch(conversations::update_conversation)' in rust_public_api_mod
        and 'delete(conversations::delete_conversation)' in rust_public_api_mod
        and 'post(conversations::switch_branch)' in rust_public_api_mod
        and 'patch(conversations::edit_message)' in rust_public_api_mod
        and 'delete(conversations::delete_message)' in rust_public_api_mod
        and 'post(conversations::delete_messages_from)' in rust_public_api_mod
        and 'post(conversations::import_chat_history)' in rust_public_api_mod
        and rust_public_api_mod.count('post(conversations::') == 6
        and rust_public_api_mod.count('patch(conversations::') == 2
        and rust_public_api_mod.count('delete(conversations::') == 2
        and '"/api/v1/conversations/{conversation_id}/import"' in rust_public_api_mod,
    }


def audit_character_conversation_public_handler_prep(
    *,
    characters_public_api_rs: str,
    conversations_public_api_rs: str,
    rust_public_api_mod: str,
    nginx_conf: str,
) -> dict[str, bool]:
    normalized_public_api_mod = _normalize(rust_public_api_mod)
    return {
        "rust_character_public_handler_is_crud_toggle_and_guarded": _has_all(
            characters_public_api_rs,
            "pub async fn list_characters(",
            "pub async fn get_character(",
            "pub async fn create_character(",
            "pub async fn update_character(",
            "preflight_character_create",
            "preflight_character_update",
            "ensure_default_prompt_schemes",
            "fill_default_scheme_ids",
            "validate_template_bindings",
            "validate_scheme_bindings",
            "upsert_auto_fill_config",
            "pub async fn delete_character(",
            "delete_character_query",
            "pub struct CharacterMemoryToggleRequest",
            "pub async fn update_memory_toggles(",
            "update_character_memory_toggles_query",
            "apply_character_memory_toggle_patch",
            "build_character_memory_toggle_patch",
            "response_from_row",
            "character_public_handler_prep_normalizes_default_memory_recall_like_python",
            "character_public_handler_prep_normalizes_legacy_memory_recall_like_python",
            "list_characters_valid_request_reaches_db_pool_boundary",
            "get_character_valid_request_reaches_db_pool_boundary",
            "character_delete_gateway_handler_uses_bounded_owned_delete_shape",
            "delete_character_valid_request_reaches_db_pool_boundary",
            "character_memory_toggle_sidecar_preserves_patch_write_shape",
            "memory_toggles_valid_request_reaches_db_pool_boundary",
        )
        and _has_all(
            normalized_public_api_mod,
            "pub mod characters;",
            '"/api/v1/characters", get(characters::list_characters).post(characters::create_character),',
            '"/api/v1/characters/{character_id}"',
            "get(characters::get_character)",
            "patch(characters::update_character)",
            "delete(characters::delete_character)",
            '"/api/v1/characters/{character_id}/memory-toggles"',
            "patch(characters::update_memory_toggles)",
        )
        and 'post(characters::create_character)' in rust_public_api_mod
        and 'patch(characters::update_character)' in rust_public_api_mod
        and rust_public_api_mod.count('patch(characters::') == 2
        and rust_public_api_mod.count('delete(characters::delete_character)') == 1
        and CHARACTER_MEMORY_TOGGLE_NGINX_LOCATION in nginx_conf
        and "location = /api/v1/characters" in nginx_conf
        and CHARACTER_DETAIL_NGINX_LOCATION in nginx_conf
        and _has_all(
            _location_block(nginx_conf, CHARACTER_DETAIL_NGINX_LOCATION),
            "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and "location ^~ /api/v1/characters" not in nginx_conf,
        "rust_conversation_public_handler_sidecar_is_create_update_read_and_guarded": _has_all(
            conversations_public_api_rs,
            "pub async fn list_conversations(",
            "pub async fn create_conversation(",
            "pub async fn get_conversation(",
            "pub async fn update_conversation(",
            "pub async fn delete_conversation(",
            "pub async fn list_messages(",
            "pub async fn list_branches(",
            "pub async fn switch_branch(",
            "pub async fn edit_message(",
            "pub async fn delete_message(",
            "pub async fn delete_messages_from(",
            "conversation_create_fields_match_python_exclude_unset_for_optional_nulls",
            "conversation_update_fields_distinguish_missing_null_and_value",
            "create_conversation_valid_request_reaches_db_pool_boundary",
            "update_conversation_valid_request_reaches_db_pool_boundary",
            "delete_conversation_valid_request_reaches_db_pool_boundary",
            "switch_branch_valid_request_reaches_db_pool_boundary",
            "edit_message_valid_request_reaches_db_pool_boundary",
            "delete_message_valid_request_reaches_db_pool_boundary",
            "delete_messages_from_valid_request_reaches_db_pool_boundary",
            "edit_message_rejects_empty_content_before_db_pool_boundary",
            "response_from_conversation_row",
            "response_from_message_row",
            "update_message_content_query",
            "soft_delete_message_query",
            "batch_delete_update_query",
            "deactivate_sibling_messages",
            "conversation_public_handler_prep_matches_read_contract_shape",
            "message_public_handler_prep_preserves_history_response_shape",
            "message_branches_public_handler_prep_matches_python_parent_filter",
            "conversation_public_handler_prep_names_read_only_query_shape",
            "list_conversations_valid_request_reaches_db_pool_boundary",
            "get_conversation_valid_request_reaches_db_pool_boundary",
            "list_messages_valid_request_reaches_db_pool_boundary",
            "list_branches_valid_request_reaches_db_pool_boundary",
        )
        and _has_all(
            rust_public_api_mod,
            "pub mod conversations;",
            '"/api/v1/conversations"',
            "get(conversations::list_conversations)",
            "post(conversations::create_conversation)",
            '"/api/v1/conversations/{conversation_id}"',
            "get(conversations::get_conversation)",
            "patch(conversations::update_conversation)",
            "delete(conversations::delete_conversation)",
            '"/api/v1/conversations/{conversation_id}/messages"',
            "get(conversations::list_messages)",
            '"/api/v1/conversations/{conversation_id}/branches"',
            "get(conversations::list_branches)",
            '"/api/v1/conversations/{conversation_id}/branches/switch"',
            "post(conversations::switch_branch)",
            '"/api/v1/conversations/messages/{message_id}"',
            "patch(conversations::edit_message).delete(conversations::delete_message)",
            '"/api/v1/conversations/messages/{message_id}/regenerate"',
            "post(conversations::regenerate_message)",
            '"/api/v1/conversations/{conversation_id}/messages/delete-from"',
            "post(conversations::delete_messages_from)",
        )
        and 'post(conversations::create_conversation)' in rust_public_api_mod
        and 'patch(conversations::update_conversation)' in rust_public_api_mod
        and 'delete(conversations::delete_conversation)' in rust_public_api_mod
        and 'post(conversations::switch_branch)' in rust_public_api_mod
        and 'patch(conversations::edit_message)' in rust_public_api_mod
        and 'delete(conversations::delete_message)' in rust_public_api_mod
        and 'post(conversations::delete_messages_from)' in rust_public_api_mod
        and 'post(conversations::import_chat_history)' in rust_public_api_mod
        and rust_public_api_mod.count('post(conversations::') == 6
        and rust_public_api_mod.count('patch(conversations::') == 2
        and rust_public_api_mod.count('delete(conversations::') == 2
        and "location ^~ /api/v1/conversations" not in nginx_conf
        and _has_all(
            _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[0]),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[1]),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[2]),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[3]),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[4]),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[5]),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(PATCH|DELETE|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[6]),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        ),
    }



def audit_character_delete_boundary(
    *,
    app_rs: str,
    character_delete_preflight_rs: str,
    characters_router: str,
    characters_public_api_rs: str,
    nginx_conf: str,
    app_models: dict[str, str],
    alembic_versions: dict[str, str],
) -> dict[str, bool]:
    normalized_router = _normalize(characters_router)
    detail_block = _location_block(nginx_conf, CHARACTER_DETAIL_NGINX_LOCATION)
    model_text = "\n".join(app_models.values())
    alembic_text = "\n".join(alembic_versions.values())
    return {
        "python_delete_keeps_owned_permission_gate_before_delete": _has_all(
            normalized_router,
            "async def _load_owned_character_or_404(",
            "select(AICharacter).where(AICharacter.id == character_id, AICharacter.user_id == user_id)",
            "async def delete_character(",
            "character = await _load_owned_character_or_404( db=db, character_id=character_id, user_id=user.id, )",
            PYTHON_CHARACTER_DELETE_PREFLIGHT_CALL,
            "await db.delete(character)",
            "await db.commit()",
        )
        and normalized_router.index(PYTHON_CHARACTER_DELETE_PREFLIGHT_CALL)
        < normalized_router.index("await db.delete(character)"),
        "rust_delete_sidecar_is_single_owned_ai_character_delete_only": _has_all(
            characters_public_api_rs,
            "fn delete_character_query() -> &'static str",
            CHARACTER_DELETE_SIDECAR_QUERY,
            "pub async fn delete_character(",
            ".bind(character_id)",
            ".bind(user.id)",
            "result.rows_affected() == 0",
            'ApiError::not_found("Ai Character not found")',
            "Ok(StatusCode::NO_CONTENT)",
            "character_delete_gateway_handler_uses_bounded_owned_delete_shape",
            "delete_character_valid_request_reaches_db_pool_boundary",
        )
        and characters_public_api_rs.count("DELETE FROM ai_characters") == 2
        and "DELETE FROM prompt_templates" not in characters_public_api_rs
        and "DELETE FROM conversations" not in characters_public_api_rs
        and "DELETE FROM memory_" not in characters_public_api_rs
        and "DELETE FROM ai_moments" not in characters_public_api_rs
        and "DELETE FROM chat_memory_vectors" not in characters_public_api_rs
        and "DELETE FROM auto_fill_configs" not in characters_public_api_rs,
        "rust_delete_preflight_helper_is_internal_non_mutating_owned_gate": _has_all(
            character_delete_preflight_rs,
            "pub async fn preflight_character_delete(",
            "sqlx::query(CHARACTER_DELETE_PREFLIGHT_SELECT_SQL)",
            CHARACTER_DELETE_PREFLIGHT_QUERY,
            "owned_character_exists",
            "delete_allowed: true",
            "non_mutating: true",
            "delete_sql_shape: CHARACTER_DELETE_MUTATION_SQL_SHAPE",
            "DB-level ondelete=CASCADE remains the downstream cleanup contract",
            "must not issue prompt/conversation/memory/social/calendar/vector/autofill deletes itself",
            "character_conversation_delete_preflight_uses_non_mutating_owned_select",
            "character_conversation_delete_preflight_response_keeps_stop_line_below_cutover",
        )
        and _has_all(
            app_rs,
            "CHARACTER_DELETE_PREFLIGHT_ROUTE",
            "post(character_delete_boundary_preflight)",
            "async fn character_delete_boundary_preflight(",
            "Json(request): Json<CharacterDeletePreflightRequest>",
            "preflight_character_delete(pool, &request)",
            "map_character_delete_preflight_error",
            "router_rejects_internal_character_delete_preflight_without_db_pool",
        )
        and "sqlx::query(CHARACTER_DELETE_MUTATION_SQL_SHAPE)" not in character_delete_preflight_rs
        and character_delete_preflight_rs.count("DELETE FROM ai_characters") == 1
        and "delete(characters::delete_character).post" not in app_rs,
        "python_candidate_write_delete_invokes_rust_preflight_before_python_delete": _has_all(
            normalized_router,
            PYTHON_CHARACTER_DELETE_PREFLIGHT_CALL,
            "except CandidateWriteClientError as err: _raise_character_control_plane_error(err)",
            "await db.delete(character)",
            "await db.commit()",
        )
        and normalized_router.index(PYTHON_CHARACTER_DELETE_PREFLIGHT_CALL)
        < normalized_router.index("await db.delete(character)"),
        "gateway_character_delete_routes_to_rust_with_default_fallback_for_other_methods": _has_all(
            detail_block,
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        ),
        "db_cascade_inventory_keeps_character_dependents_explicit": all(
            table in model_text or table in alembic_text
            for table in EXPECTED_CHARACTER_DELETE_CASCADE_TABLES
        )
        and model_text.count('ForeignKey("ai_characters.id", ondelete="CASCADE")') >= 10
        and alembic_text.count('["ai_characters.id"], ondelete="CASCADE"') >= 14
        and 'sa.ForeignKey("ai_characters.id", ondelete="CASCADE")' in alembic_text
        and "prompt_templates" in alembic_text
        and "auto_fill_configs" in alembic_text
        and "memory_generic" in alembic_text,
    }


def audit_conversation_delete_boundary(
    *,
    app_rs: str,
    conversation_delete_preflight_rs: str,
    conversations_router: str,
    nginx_conf: str,
) -> dict[str, bool]:
    normalized_router = _normalize(conversations_router)
    delete_handler = _normalize(
        _section_between(
            conversations_router,
            "async def delete_conversation(",
            "async def _get_message_count(",
        )
    )
    conversation_detail_block = _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[1])
    return {
        "python_conversation_delete_keeps_owned_permission_gate_before_delete": _has_all(
            normalized_router,
            "async def _get_owned_conversation_or_404(",
            "Conversation.id == conversation_id, Conversation.user_id == user_id",
        )
        and _has_all(
            delete_handler,
            "conv = await _get_owned_conversation_or_404( db, conversation_id=conversation_id, user_id=user.id, )",
            PYTHON_CONVERSATION_DELETE_PREFLIGHT_CALL,
            "msg_result = await db.execute(",
            "Message.conversation_id == conv.id",
            "msg_ids = [row[0] for row in msg_result.all()]",
            "await db.delete(conv)",
            "await db.commit()",
            "await mark_memory_health_stale(db, user_id, character_id, msg_ids)",
            "await delete_vectors_by_message_ids(db, user_id, msg_ids)",
            PYTHON_CONVERSATION_DELETE_CLEANUP_CALL,
        )
        and delete_handler.index(PYTHON_CONVERSATION_DELETE_PREFLIGHT_CALL)
        < delete_handler.index("msg_result = await db.execute(")
        < delete_handler.index("await db.delete(conv)")
        < delete_handler.index("await db.commit()"),
        "rust_conversation_delete_preflight_helper_is_internal_non_mutating_owned_gate": _has_all(
            conversation_delete_preflight_rs,
            "pub async fn preflight_conversation_delete(",
            "sqlx::query(CONVERSATION_DELETE_PREFLIGHT_SELECT_SQL)",
            CONVERSATION_DELETE_PREFLIGHT_QUERY,
            "owned_conversation_exists",
            "delete_allowed: true",
            "non_mutating: true",
            "delete_sql_shape: CONVERSATION_DELETE_MUTATION_SQL_SHAPE",
            "Rust public delete_conversation owns message-id inventory",
            "conversation_delete_preflight_uses_non_mutating_owned_select",
            "conversation_delete_preflight_response_keeps_stop_line_below_cutover",
        )
        and _has_all(
            app_rs,
            "CONVERSATION_DELETE_PREFLIGHT_ROUTE",
            "post(conversation_delete_boundary_preflight)",
            "async fn conversation_delete_boundary_preflight(",
            "Json(request): Json<ConversationDeletePreflightRequest>",
            "preflight_conversation_delete(pool, &request)",
            "map_conversation_delete_preflight_error",
            "router_rejects_internal_conversation_delete_preflight_without_db_pool",
        )
        and "sqlx::query(CONVERSATION_DELETE_MUTATION_SQL_SHAPE)"
        not in conversation_delete_preflight_rs
        and conversation_delete_preflight_rs.count("DELETE FROM conversations") == 1
        and "DELETE FROM messages" not in conversation_delete_preflight_rs
        and "DELETE FROM chat_memory_vectors" not in conversation_delete_preflight_rs,
        "python_candidate_write_conversation_delete_invokes_rust_preflight_before_python_delete": _has_all(
            delete_handler,
            PYTHON_CONVERSATION_DELETE_PREFLIGHT_CALL,
            PYTHON_CONVERSATION_DELETE_CATCH,
            "msg_result = await db.execute(",
            "await db.delete(conv)",
            "await db.commit()",
        )
        and delete_handler.index(PYTHON_CONVERSATION_DELETE_PREFLIGHT_CALL)
        < delete_handler.index("msg_result = await db.execute(")
        < delete_handler.index("await db.delete(conv)"),
        "gateway_conversation_delete_is_method_gated_to_rust": _has_all(
            conversation_detail_block,
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        ),
    }


def audit_conversation_create_boundary(
    *,
    app_rs: str,
    conversation_create_preflight_rs: str,
    conversations_router: str,
    nginx_conf: str,
) -> dict[str, bool]:
    create_handler = _normalize(
        _section_between(
            conversations_router,
            "async def create_conversation(",
            '@router.get("", response_model=list[ConversationResponse])',
        )
    )
    conversation_list_block = _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[0])
    profile_index = create_handler.find(
        "profile = await _resolve_user_profile_for_conversation( db, user, body.user_profile_id )"
    )
    preflight_index = create_handler.find(PYTHON_CONVERSATION_CREATE_PREFLIGHT_CALL)
    insert_index = create_handler.find("conv = Conversation(")
    add_index = create_handler.find("db.add(conv)")
    commit_index = create_handler.find("await db.commit()")
    refresh_index = create_handler.find("await db.refresh(conv)")
    return {
        "python_conversation_create_keeps_profile_resolution_before_insert": _has_all(
            create_handler,
            "request_payload = body.model_dump(exclude_unset=True)",
            "profile = await _resolve_user_profile_for_conversation( db, user, body.user_profile_id )",
            PYTHON_CONVERSATION_CREATE_PREFLIGHT_CALL,
            "conv = Conversation(",
            "user_id=user.id",
            "character_id=body.character_id",
            "title=body.title",
            "user_profile_id=profile.id",
            "db.add(conv)",
            "await db.commit()",
            "await db.refresh(conv)",
            "return ConversationResponse(",
            "message_count=0",
        )
        and -1
        not in [
            profile_index,
            preflight_index,
            insert_index,
            add_index,
            commit_index,
            refresh_index,
        ]
        and profile_index < preflight_index < insert_index < add_index < commit_index < refresh_index,
        "rust_conversation_create_preflight_helper_is_internal_non_mutating_field_gate": _has_all(
            conversation_create_preflight_rs,
            "pub fn preflight_conversation_create(",
            "CONVERSATION_CREATE_ALLOWED_FIELDS",
            '["character_id", "title", "user_profile_id"]',
            "CONVERSATION_CREATE_REQUIRED_FIELDS",
            '["character_id"]',
            "create_allowed: true",
            "non_mutating: true",
            "Public Rust create_conversation owns user-profile resolution",
            "conversation_create_preflight_uses_non_mutating_create_field_allowlist",
            "conversation_create_preflight_response_keeps_stop_line_below_cutover",
            "conversation_create_preflight_rejects_fields_outside_conversation_create",
            "conversation_create_preflight_requires_character_id_boundary",
        )
        and _has_all(
            app_rs,
            "CONVERSATION_CREATE_PREFLIGHT_ROUTE",
            "post(conversation_create_boundary_preflight)",
            "async fn conversation_create_boundary_preflight(",
            "Json(request): Json<ConversationCreatePreflightRequest>",
            "preflight_conversation_create(&request)",
            "map_conversation_create_preflight_error",
            "router_serves_internal_conversation_create_preflight_without_db_pool",
        )
        and "INSERT INTO conversations" not in conversation_create_preflight_rs
        and "UPDATE conversations" not in conversation_create_preflight_rs
        and "DELETE FROM" not in conversation_create_preflight_rs,
        "python_candidate_write_conversation_create_invokes_rust_preflight_before_python_insert": _has_all(
            create_handler,
            PYTHON_CONVERSATION_CREATE_PREFLIGHT_CALL,
            PYTHON_CONVERSATION_DELETE_CATCH,
            "conv = Conversation(",
            "db.add(conv)",
            "await db.commit()",
        )
        and -1 not in [preflight_index, insert_index, add_index, commit_index]
        and preflight_index < insert_index < add_index < commit_index,
        "gateway_conversation_post_still_falls_back_to_python_default_lane": _has_all(
            conversation_list_block,
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        ),
    }


def audit_conversation_update_boundary(
    *,
    app_rs: str,
    conversation_update_preflight_rs: str,
    conversations_router: str,
    nginx_conf: str,
) -> dict[str, bool]:
    normalized_router = _normalize(conversations_router)
    update_handler = _normalize(
        _section_between(
            conversations_router,
            "async def update_conversation(",
            '@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)',
        )
    )
    conversation_detail_block = _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[1])
    update_call_index = update_handler.find(PYTHON_CONVERSATION_UPDATE_PREFLIGHT_CALL)
    null_rejection_index = update_handler.find("if body.user_profile_id is None:")
    mutation_index = update_handler.find(
        "for key, value in update_data.items(): setattr(conv, key, value)"
    )
    profile_validation_index = update_handler.find(
        "profile = await _resolve_user_profile_for_conversation( db, user, body.user_profile_id )"
    )
    commit_index = update_handler.find("await db.commit()")
    refresh_index = update_handler.find("await db.refresh(conv)")
    return {
        "python_conversation_update_keeps_owned_permission_gate_before_update": _has_all(
            normalized_router,
            "async def _get_owned_conversation_or_404(",
            "Conversation.id == conversation_id, Conversation.user_id == user_id",
        )
        and _has_all(
            update_handler,
            "conv = await _get_owned_conversation_or_404( db, conversation_id=conversation_id, user_id=user.id, )",
            "request_payload = body.model_dump(exclude_unset=True)",
            'if "user_profile_id" in body.model_fields_set:',
            "if body.user_profile_id is None:",
            PYTHON_CONVERSATION_UPDATE_PREFLIGHT_CALL,
            "for key, value in update_data.items(): setattr(conv, key, value)",
            "profile = await _resolve_user_profile_for_conversation( db, user, body.user_profile_id )",
            "conv.user_profile_id = profile.id",
            "await db.commit()",
            "await db.refresh(conv)",
            "count = await _get_message_count(db, conv.id)",
            "select(UserProfile.username).where( UserProfile.id == conv.user_profile_id, UserProfile.user_id == user.id, )",
            "return ConversationResponse(",
        )
        and -1
        not in [
            null_rejection_index,
            update_call_index,
            mutation_index,
            profile_validation_index,
            commit_index,
            refresh_index,
        ]
        and null_rejection_index
        < update_call_index
        < mutation_index
        < profile_validation_index
        < commit_index
        < refresh_index,
        "rust_conversation_update_preflight_helper_is_internal_non_mutating_owned_gate": _has_all(
            conversation_update_preflight_rs,
            "pub async fn preflight_conversation_update(",
            "sqlx::query(CONVERSATION_UPDATE_PREFLIGHT_SELECT_SQL)",
            CONVERSATION_UPDATE_PREFLIGHT_QUERY,
            "owned_conversation_exists",
            "update_allowed: true",
            "non_mutating: true",
            "allowed_update_fields: CONVERSATION_UPDATE_ALLOWED_FIELDS.to_vec()",
            "Public Rust update_conversation owns user_profile_id null rejection and owner validation",
            "ConversationUpdatePreflightError::InvalidField",
            "conversation_update_preflight_uses_non_mutating_owned_select_and_field_allowlist",
            "conversation_update_preflight_response_keeps_stop_line_below_cutover",
            "conversation_update_preflight_rejects_fields_outside_conversation_update",
        )
        and _has_all(
            app_rs,
            "CONVERSATION_UPDATE_PREFLIGHT_ROUTE",
            "post(conversation_update_boundary_preflight)",
            "CONVERSATION_BRANCH_SWITCH_PREFLIGHT_ROUTE",
            "post(conversation_branch_switch_boundary_preflight)",
            "async fn conversation_update_boundary_preflight(",
            "Json(request): Json<ConversationUpdatePreflightRequest>",
            "preflight_conversation_update(pool, &request)",
            "map_conversation_update_preflight_error",
            "router_rejects_internal_conversation_update_preflight_without_db_pool",
        )
        and "UPDATE conversations" not in conversation_update_preflight_rs
        and "DELETE FROM" not in conversation_update_preflight_rs,
        "python_candidate_write_conversation_update_invokes_rust_preflight_before_python_commit": _has_all(
            update_handler,
            PYTHON_CONVERSATION_UPDATE_PREFLIGHT_CALL,
            PYTHON_CONVERSATION_DELETE_CATCH,
            "for key, value in update_data.items(): setattr(conv, key, value)",
            "await db.commit()",
            "await db.refresh(conv)",
        )
        and -1 not in [update_call_index, mutation_index, commit_index]
        and update_call_index < mutation_index < commit_index,
        "python_still_owns_conversation_update_validation_mutation_and_response": _has_all(
            update_handler,
            'detail="user_profile_id cannot be null"',
            "profile = await _resolve_user_profile_for_conversation( db, user, body.user_profile_id )",
            "conv.user_profile_id = profile.id",
            "await db.commit()",
            "await db.refresh(conv)",
            "count = await _get_message_count(db, conv.id)",
            "profile_name = p_result.scalar_one_or_none()",
            'detail="Conversation is bound to an invalid user profile"',
            "return ConversationResponse(",
        ),
        "gateway_conversation_patch_still_falls_back_to_python_default_lane": _has_all(
            conversation_detail_block,
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        ),
    }


def audit_conversation_branch_switch_boundary(
    *,
    app_rs: str,
    conversation_branch_switch_preflight_rs: str,
    conversations_public_api_rs: str,
    conversations_router: str,
    nginx_conf: str,
    rust_public_api_mod: str,
) -> dict[str, bool]:
    normalized_router = _normalize(conversations_router)
    switch_handler = _normalize(
        _section_between(
            conversations_router,
            "async def switch_branch(",
            '@router.get("/{conversation_id}/branches", response_model=list[MessageResponse])',
        )
    )
    conversation_branch_switch_block = _location_block(
        nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[4]
    )
    message_lookup_index = switch_handler.find(
        "msg = await _get_user_message(db, user.id, body.message_id)"
    )
    same_conversation_index = switch_handler.find("if msg.conversation_id != conversation_id:")
    preflight_index = switch_handler.find(PYTHON_CONVERSATION_BRANCH_SWITCH_PREFLIGHT_CALL)
    deactivate_index = switch_handler.find(
        "await deactivate_siblings(db, msg.parent_id, conversation_id, msg.id)"
    )
    active_index = switch_handler.find("msg.is_active = True")
    commit_index = switch_handler.find("await db.commit()")
    refresh_index = switch_handler.find("await db.refresh(msg)")
    enrich_index = switch_handler.find("enriched = await _enrich_messages(db, [msg])")
    return {
        "python_conversation_branch_switch_keeps_owned_message_gate_before_mutation": _has_all(
            normalized_router,
            "async def _get_owned_conversation_or_404(",
            "Conversation.id == conversation_id, Conversation.user_id == user_id",
            "async def _get_user_message(",
            "Message.id == message_id",
            "Conversation.user_id == user_id",
            "Message.is_deleted == False",
        )
        and _has_all(
            switch_handler,
            "await _get_owned_conversation_or_404( db, conversation_id=conversation_id, user_id=user.id, )",
            "msg = await _get_user_message(db, user.id, body.message_id)",
            "if msg.conversation_id != conversation_id:",
            PYTHON_CONVERSATION_BRANCH_SWITCH_PREFLIGHT_CALL,
            "await deactivate_siblings(db, msg.parent_id, conversation_id, msg.id)",
            "msg.is_active = True",
            "await db.commit()",
            "await db.refresh(msg)",
            "enriched = await _enrich_messages(db, [msg])",
            "return enriched[0]",
        )
        and -1
        not in [
            message_lookup_index,
            same_conversation_index,
            preflight_index,
            deactivate_index,
            active_index,
            commit_index,
            refresh_index,
            enrich_index,
        ]
        and message_lookup_index
        < same_conversation_index
        < preflight_index
        < deactivate_index
        < active_index
        < commit_index
        < refresh_index
        < enrich_index,
        "rust_conversation_branch_switch_preflight_helper_is_internal_non_mutating_owned_message_gate": _has_all(
            conversation_branch_switch_preflight_rs,
            "pub async fn preflight_conversation_branch_switch(",
            "sqlx::query(CONVERSATION_BRANCH_SWITCH_PREFLIGHT_SELECT_SQL)",
            CONVERSATION_BRANCH_SWITCH_PREFLIGHT_QUERY,
            "owned_message_exists",
            "switch_allowed: true",
            "non_mutating: true",
            "Python remains owner of _get_owned_conversation_or_404",
            "conversation_branch_switch_preflight_uses_non_mutating_owned_message_select",
            "conversation_branch_switch_preflight_response_keeps_stop_line_below_cutover",
        )
        and _has_all(
            app_rs,
            "CONVERSATION_BRANCH_SWITCH_PREFLIGHT_ROUTE",
            "post(conversation_branch_switch_boundary_preflight)",
            "async fn conversation_branch_switch_boundary_preflight(",
            "Json(request): Json<ConversationBranchSwitchPreflightRequest>",
            "preflight_conversation_branch_switch(pool, &request)",
            "map_conversation_branch_switch_preflight_error",
            "router_rejects_internal_conversation_branch_switch_preflight_without_db_pool",
        )
        and "UPDATE messages" not in conversation_branch_switch_preflight_rs
        and "UPDATE conversations" not in conversation_branch_switch_preflight_rs
        and 'sqlx::query("DELETE' not in conversation_branch_switch_preflight_rs
        and "DELETE FROM messages" not in conversation_branch_switch_preflight_rs
        and "DELETE FROM conversations" not in conversation_branch_switch_preflight_rs,
        "python_candidate_write_conversation_branch_switch_invokes_rust_preflight_before_python_mutation": _has_all(
            switch_handler,
            PYTHON_CONVERSATION_BRANCH_SWITCH_PREFLIGHT_CALL,
            PYTHON_CONVERSATION_DELETE_CATCH,
            "await deactivate_siblings(db, msg.parent_id, conversation_id, msg.id)",
            "msg.is_active = True",
            "await db.commit()",
        )
        and -1 not in [preflight_index, deactivate_index, active_index, commit_index]
        and preflight_index < deactivate_index < active_index < commit_index,
        "python_rollback_conversation_branch_switch_preserves_mutation_and_response_shape": _has_all(
            switch_handler,
            'detail="Message does not belong to this conversation"',
            "await deactivate_siblings(db, msg.parent_id, conversation_id, msg.id)",
            "msg.is_active = True",
            "await db.commit()",
            "await db.refresh(msg)",
            "enriched = await _enrich_messages(db, [msg])",
            "return enriched[0]",
        ),
        "rust_conversation_branch_switch_handler_owns_mutation_and_response": _has_all(
            conversations_public_api_rs,
            "pub async fn switch_branch(",
            "ensure_conversation_owned(pool, conversation_id, user.id).await?",
            "let owned = load_owned_message(pool, user.id, body.message_id).await?",
            "Message does not belong to this conversation",
            "preflight_conversation_branch_switch(",
            "deactivate_sibling_messages(",
            "sqlx::query(activate_message_query())",
            "enrich_message(pool, message_row_from_pg(row))",
            "switch_branch_valid_request_reaches_db_pool_boundary",
        ),
        "gateway_conversation_branch_switch_post_is_method_gated_to_rust": _has_all(
            conversation_branch_switch_block,
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and '"/api/v1/conversations/{conversation_id}/branches/switch"' in rust_public_api_mod
        and "post(conversations::switch_branch)" in rust_public_api_mod
        and "location ^~ /api/v1/conversations" not in nginx_conf,
    }


def audit_conversation_message_edit_boundary(
    *,
    app_rs: str,
    conversation_message_edit_preflight_rs: str,
    conversations_router: str,
    nginx_conf: str,
    rust_public_api_mod: str,
) -> dict[str, bool]:
    normalized_router = _normalize(conversations_router)
    edit_handler = _normalize(
        _section_between(
            conversations_router,
            "async def edit_message(",
            '@router.delete("/messages/{message_id}", status_code=status.HTTP_204_NO_CONTENT)',
        )
    )
    broad_api_block = _location_block(nginx_conf, "location /api/ {")
    message_lookup_index = edit_handler.find(
        "original = await _get_user_message(db, user.id, message_id)"
    )
    preflight_index = edit_handler.find(PYTHON_CONVERSATION_MESSAGE_EDIT_PREFLIGHT_CALL)
    content_mutation_index = edit_handler.find("original.content = body.content")
    commit_index = edit_handler.find("await db.commit()")
    refresh_index = edit_handler.find("await db.refresh(original)")
    enrich_index = edit_handler.find("enriched = await _enrich_messages(db, [original])")
    return {
        "python_conversation_message_edit_keeps_owned_message_gate_before_mutation": _has_all(
            normalized_router,
            "async def _get_user_message(",
            "Message.id == message_id",
            "Conversation.user_id == user_id",
            "Message.is_deleted == False",
        )
        and _has_all(
            edit_handler,
            "original = await _get_user_message(db, user.id, message_id)",
            PYTHON_CONVERSATION_MESSAGE_EDIT_PREFLIGHT_CALL,
            "original.content = body.content",
            "await db.commit()",
            "await db.refresh(original)",
            "enriched = await _enrich_messages(db, [original])",
            "return enriched[0]",
        )
        and -1
        not in [
            message_lookup_index,
            preflight_index,
            content_mutation_index,
            commit_index,
            refresh_index,
            enrich_index,
        ]
        and message_lookup_index
        < preflight_index
        < content_mutation_index
        < commit_index
        < refresh_index
        < enrich_index,
        "rust_conversation_message_edit_preflight_helper_is_internal_non_mutating_owned_message_gate": _has_all(
            conversation_message_edit_preflight_rs,
            "pub async fn preflight_conversation_message_edit(",
            "sqlx::query(CONVERSATION_MESSAGE_EDIT_PREFLIGHT_SELECT_SQL)",
            CONVERSATION_MESSAGE_EDIT_PREFLIGHT_QUERY,
            "owned_message_exists",
            "edit_allowed: true",
            "non_mutating: true",
            "allowed_update_fields: CONVERSATION_MESSAGE_EDIT_ALLOWED_FIELDS.to_vec()",
            "Python remains owner of _get_user_message",
            "ConversationMessageEditPreflightError::InvalidField",
            "conversation_message_edit_preflight_uses_non_mutating_owned_message_select_and_field_allowlist",
            "conversation_message_edit_preflight_response_keeps_stop_line_below_cutover",
            "conversation_message_edit_preflight_rejects_fields_outside_content",
        )
        and _has_all(
            app_rs,
            "CONVERSATION_MESSAGE_DELETE_PREFLIGHT_ROUTE",
            "post(conversation_message_delete_boundary_preflight)",
            "CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_ROUTE",
            "post(conversation_message_batch_delete_boundary_preflight)",
            "CONVERSATION_MESSAGE_EDIT_PREFLIGHT_ROUTE",
            "post(conversation_message_edit_boundary_preflight)",
            "CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE",
            "post(conversation_message_send_boundary_preflight)",
            "CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE",
            "post(conversation_message_send_boundary_preflight)",
            "CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_ROUTE",
            "post(conversation_message_regenerate_boundary_preflight)",
            "async fn conversation_message_edit_boundary_preflight(",
            "Json(request): Json<ConversationMessageEditPreflightRequest>",
            "preflight_conversation_message_edit(pool, &request)",
            "map_conversation_message_edit_preflight_error",
            "router_rejects_internal_conversation_message_edit_preflight_without_db_pool",
        )
        and "UPDATE messages" not in conversation_message_edit_preflight_rs
        and "UPDATE conversations" not in conversation_message_edit_preflight_rs
        and 'sqlx::query("DELETE' not in conversation_message_edit_preflight_rs
        and "DELETE FROM messages" not in conversation_message_edit_preflight_rs
        and "DELETE FROM conversations" not in conversation_message_edit_preflight_rs,
        "python_candidate_write_conversation_message_edit_invokes_rust_preflight_before_python_mutation": _has_all(
            edit_handler,
            PYTHON_CONVERSATION_MESSAGE_EDIT_PREFLIGHT_CALL,
            PYTHON_CONVERSATION_DELETE_CATCH,
            "original.content = body.content",
            "await db.commit()",
            "await db.refresh(original)",
        )
        and -1 not in [preflight_index, content_mutation_index, commit_index]
        and preflight_index < content_mutation_index < commit_index,
        "python_still_owns_conversation_message_edit_mutation_and_response": _has_all(
            edit_handler,
            "# Update content in-place (no branching, no AI re-generation)",
            "original.content = body.content",
            "await db.commit()",
            "await db.refresh(original)",
            "enriched = await _enrich_messages(db, [original])",
            "return enriched[0]",
        ),
        "gateway_conversation_message_patch_is_method_gated_to_rust": _has_all(
            _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[5]),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(PATCH|DELETE|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and '"/api/v1/conversations/messages/{message_id}"' in rust_public_api_mod
        and "patch(conversations::edit_message)" in rust_public_api_mod
        and "location ^~ /api/v1/conversations/messages" not in nginx_conf,
    }


def audit_conversation_message_delete_boundary(
    *,
    app_rs: str,
    conversation_message_delete_preflight_rs: str,
    conversations_router: str,
    nginx_conf: str,
    rust_public_api_mod: str,
) -> dict[str, bool]:
    normalized_router = _normalize(conversations_router)
    delete_handler = _normalize(
        _section_between(
            conversations_router,
            "async def delete_message(",
            '@router.post( "/{conversation_id}/messages/delete-from"',
        )
    )
    broad_api_block = _location_block(nginx_conf, "location /api/ {")
    message_lookup_index = delete_handler.find(
        "msg = await _get_user_message(db, user.id, message_id)"
    )
    conversation_lookup_index = delete_handler.find(
        "conv = await _get_owned_conversation_or_404( db, conversation_id=msg.conversation_id, user_id=user.id, )"
    )
    preflight_index = delete_handler.find(PYTHON_CONVERSATION_MESSAGE_DELETE_PREFLIGHT_CALL)
    soft_delete_index = delete_handler.find("msg.is_deleted = True")
    commit_index = delete_handler.find("await db.commit()")
    health_index = delete_handler.find("await mark_memory_health_stale")
    vector_index = delete_handler.find("await delete_vectors_by_message_ids")
    cleanup_index = delete_handler.find("await cleanup_table_memory_by_message_ids(")
    return {
        "python_conversation_message_delete_keeps_owned_message_gate_before_mutation": _has_all(
            normalized_router,
            "async def _get_user_message(",
            "Message.id == message_id",
            "Conversation.user_id == user_id",
            "Message.is_deleted == False",
            "async def _get_owned_conversation_or_404(",
        )
        and _has_all(
            delete_handler,
            "msg = await _get_user_message(db, user.id, message_id)",
            "conv = await _get_owned_conversation_or_404( db, conversation_id=msg.conversation_id, user_id=user.id, )",
            PYTHON_CONVERSATION_MESSAGE_DELETE_PREFLIGHT_CALL,
            "msg.is_deleted = True",
            "await db.commit()",
            "await mark_memory_health_stale(db, user.id, conv.character_id, [message_id])",
            "await delete_vectors_by_message_ids(db, user.id, [message_id])",
            "await cleanup_table_memory_by_message_ids( db, user.id, conv.character_id, [message_id], )",
        )
        and -1
        not in [
            message_lookup_index,
            conversation_lookup_index,
            preflight_index,
            soft_delete_index,
            commit_index,
            health_index,
            vector_index,
            cleanup_index,
        ]
        and message_lookup_index
        < conversation_lookup_index
        < preflight_index
        < soft_delete_index
        < commit_index
        < health_index
        < vector_index
        < cleanup_index,
        "rust_conversation_message_delete_preflight_helper_is_internal_non_mutating_owned_message_gate": _has_all(
            conversation_message_delete_preflight_rs,
            "pub async fn preflight_conversation_message_delete(",
            "sqlx::query(CONVERSATION_MESSAGE_DELETE_PREFLIGHT_SELECT_SQL)",
            CONVERSATION_MESSAGE_DELETE_PREFLIGHT_QUERY,
            "owned_message_exists",
            "delete_allowed: true",
            "non_mutating: true",
            "Python remains owner of _get_user_message",
            "ConversationMessageDeletePreflightError::NotFound",
            "conversation_message_delete_preflight_uses_non_mutating_owned_message_select",
            "conversation_message_delete_preflight_response_keeps_stop_line_below_cutover",
        )
        and _has_all(
            app_rs,
            "CONVERSATION_MESSAGE_DELETE_PREFLIGHT_ROUTE",
            "post(conversation_message_delete_boundary_preflight)",
            "async fn conversation_message_delete_boundary_preflight(",
            "Json(request): Json<ConversationMessageDeletePreflightRequest>",
            "preflight_conversation_message_delete(pool, &request)",
            "map_conversation_message_delete_preflight_error",
            "router_rejects_internal_conversation_message_delete_preflight_without_db_pool",
        )
        and "UPDATE messages" not in conversation_message_delete_preflight_rs
        and "UPDATE conversations" not in conversation_message_delete_preflight_rs
        and 'sqlx::query("DELETE' not in conversation_message_delete_preflight_rs
        and "DELETE FROM messages" not in conversation_message_delete_preflight_rs
        and "DELETE FROM conversations" not in conversation_message_delete_preflight_rs,
        "python_candidate_write_conversation_message_delete_invokes_rust_preflight_before_python_mutation": _has_all(
            delete_handler,
            PYTHON_CONVERSATION_MESSAGE_DELETE_PREFLIGHT_CALL,
            PYTHON_CONVERSATION_DELETE_CATCH,
            "msg.is_deleted = True",
            "await db.commit()",
        )
        and -1 not in [preflight_index, soft_delete_index, commit_index]
        and preflight_index < soft_delete_index < commit_index,
        "python_still_owns_conversation_message_delete_mutation_and_cleanup": _has_all(
            delete_handler,
            "msg.is_deleted = True",
            "await db.commit()",
            "await mark_memory_health_stale(db, user.id, conv.character_id, [message_id])",
            "await delete_vectors_by_message_ids(db, user.id, [message_id])",
            "await cleanup_table_memory_by_message_ids( db, user.id, conv.character_id, [message_id], )",
        ),
        "gateway_conversation_message_delete_is_method_gated_to_rust": _has_all(
            _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[5]),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(PATCH|DELETE|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and '"/api/v1/conversations/messages/{message_id}"' in rust_public_api_mod
        and "delete(conversations::delete_message)" in rust_public_api_mod
        and "location ^~ /api/v1/conversations/messages" not in nginx_conf,
    }


def audit_conversation_message_batch_delete_boundary(
    *,
    app_rs: str,
    conversation_message_batch_delete_preflight_rs: str,
    conversations_router: str,
    nginx_conf: str,
    rust_public_api_mod: str,
) -> dict[str, bool]:
    normalized_router = _normalize(conversations_router)
    delete_from_handler = _normalize(
        _section_between(
            conversations_router,
            "async def delete_messages_from(",
            "@pytest_nonexistent_marker_after_delete_messages_from",
        )
    )
    broad_api_block = _location_block(nginx_conf, "location /api/ {")
    conversation_lookup_index = delete_from_handler.find(
        "conv = await _get_owned_conversation_or_404( db, conversation_id=conversation_id, user_id=user.id, )"
    )
    anchor_lookup_index = delete_from_handler.find(
        "anchor = await _get_user_message(db, user.id, body.message_id)"
    )
    preflight_index = delete_from_handler.find(
        PYTHON_CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_CALL
    )
    id_inventory_index = delete_from_handler.find("id_result = await db.execute")
    update_index = delete_from_handler.find("result = await db.execute( update(Message)")
    commit_index = delete_from_handler.find("await db.commit()")
    health_index = delete_from_handler.find("await mark_memory_health_stale")
    vector_index = delete_from_handler.find("await delete_vectors_by_message_ids")
    cleanup_index = delete_from_handler.find("await cleanup_table_memory_by_message_ids(")
    response_index = delete_from_handler.find("return BatchDeleteResult(")
    return {
        "python_conversation_message_batch_delete_keeps_owned_anchor_gate_before_mutation": _has_all(
            normalized_router,
            "async def _get_user_message(",
            "Message.id == message_id",
            "Conversation.user_id == user_id",
            "Message.is_deleted == False",
            "async def _get_owned_conversation_or_404(",
        )
        and _has_all(
            delete_from_handler,
            "conv = await _get_owned_conversation_or_404( db, conversation_id=conversation_id, user_id=user.id, )",
            "anchor = await _get_user_message(db, user.id, body.message_id)",
            "if anchor.conversation_id != conversation_id",
            PYTHON_CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_CALL,
            "select(Message.id).where(",
            "Message.created_at >= anchor.created_at",
            "update(Message)",
            ".values(is_deleted=True)",
            "await db.commit()",
            "return BatchDeleteResult(deleted_count=result.rowcount)",
        )
        and -1
        not in [
            conversation_lookup_index,
            anchor_lookup_index,
            preflight_index,
            id_inventory_index,
            update_index,
            commit_index,
            health_index,
            vector_index,
            cleanup_index,
            response_index,
        ]
        and conversation_lookup_index
        < anchor_lookup_index
        < preflight_index
        < id_inventory_index
        < update_index
        < commit_index
        < health_index
        < vector_index
        < cleanup_index
        < response_index,
        "rust_conversation_message_batch_delete_preflight_helper_is_internal_non_mutating_owned_anchor_gate": _has_all(
            conversation_message_batch_delete_preflight_rs,
            "pub async fn preflight_conversation_message_batch_delete(",
            "sqlx::query(CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_SELECT_SQL)",
            CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_QUERY,
            "owned_anchor_exists",
            "batch_delete_allowed: true",
            "non_mutating: true",
            "Python remains owner of _get_owned_conversation_or_404",
            "ConversationMessageBatchDeletePreflightError::NotFound",
            "conversation_message_batch_delete_preflight_uses_non_mutating_owned_anchor_select",
            "conversation_message_batch_delete_preflight_response_keeps_stop_line_below_cutover",
        )
        and _has_all(
            app_rs,
            "CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_ROUTE",
            "post(conversation_message_batch_delete_boundary_preflight)",
            "async fn conversation_message_batch_delete_boundary_preflight(",
            "Json(request): Json<ConversationMessageBatchDeletePreflightRequest>",
            "preflight_conversation_message_batch_delete(pool, &request)",
            "map_conversation_message_batch_delete_preflight_error",
            "router_rejects_internal_conversation_message_batch_delete_preflight_without_db_pool",
        )
        and 'sqlx::query("UPDATE' not in conversation_message_batch_delete_preflight_rs
        and 'sqlx::query("DELETE' not in conversation_message_batch_delete_preflight_rs
        and "DELETE FROM messages" not in conversation_message_batch_delete_preflight_rs
        and "DELETE FROM conversations" not in conversation_message_batch_delete_preflight_rs,
        "python_candidate_write_conversation_message_batch_delete_invokes_rust_preflight_before_python_mutation": _has_all(
            delete_from_handler,
            PYTHON_CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_CALL,
            PYTHON_CONVERSATION_DELETE_CATCH,
            "id_result = await db.execute",
            "result = await db.execute( update(Message)",
            "await db.commit()",
        )
        and -1 not in [preflight_index, id_inventory_index, update_index, commit_index]
        and preflight_index < id_inventory_index < update_index < commit_index,
        "python_still_owns_conversation_message_batch_delete_mutation_cleanup_and_response": _has_all(
            delete_from_handler,
            "deleted_msg_ids = [row[0] for row in id_result.all()]",
            "update(Message)",
            ".values(is_deleted=True)",
            "await db.commit()",
            "await mark_memory_health_stale( db, user.id, conv.character_id, deleted_msg_ids, )",
            "await delete_vectors_by_message_ids(db, user.id, deleted_msg_ids)",
            "await cleanup_table_memory_by_message_ids( db, user.id, conv.character_id, deleted_msg_ids, )",
            "return BatchDeleteResult(deleted_count=result.rowcount)",
        ),
        "gateway_conversation_message_batch_delete_is_method_gated_to_rust": _has_all(
            _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[7]),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and '"/api/v1/conversations/{conversation_id}/messages/delete-from"' in rust_public_api_mod
        and "post(conversations::delete_messages_from)" in rust_public_api_mod
        and "location ^~ /api/v1/conversations" not in nginx_conf,
    }


def audit_conversation_message_send_boundary(
    *,
    app_rs: str,
    conversation_message_send_preflight_rs: str,
    conversations_router: str,
    nginx_conf: str,
    rust_public_api_mod: str,
) -> dict[str, bool]:
    normalized_router = _normalize(conversations_router)
    send_handler = _normalize(
        _section_between(
            conversations_router,
            "async def send_message(",
            "# ==== 7.4 Branch switching ====",
        )
    )
    messages_block = _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[2])
    conversation_lookup_index = send_handler.find(
        "conv = await _get_owned_conversation_or_404( db, conversation_id=conversation_id, user_id=user.id, )"
    )
    empty_check_index = send_handler.find("if not body.content and not body.sticker_id and not body.media_asset_ids:")
    parent_index = send_handler.find("if body.parent_id is not None:")
    media_index = send_handler.find("if body.media_asset_ids:")
    sticker_index = send_handler.find("if body.sticker_id:")
    preflight_index = send_handler.find(PYTHON_CONVERSATION_MESSAGE_SEND_PREFLIGHT_CALL)
    message_index = send_handler.find("user_msg = Message(")
    add_index = send_handler.find("db.add(user_msg)")
    commit_index = send_handler.find("await db.commit()")
    refresh_index = send_handler.find("await db.refresh(user_msg)")
    media_attach_index = send_handler.find("db.add(MessageMedia(")
    deactivate_index = send_handler.find("await deactivate_siblings(")
    response_index = send_handler.find("return _streaming_response(")
    stream_index = send_handler.find("stream_chat_response(")
    return {
        "python_conversation_message_send_keeps_owned_content_media_sticker_gate_before_insert": _has_all(
            normalized_router,
            "async def _get_owned_conversation_or_404(",
            "async def _validate_parent(",
            "Message.conversation_id == conversation_id",
            "Message.is_deleted == False",
        )
        and _has_all(
            send_handler,
            "conv = await _get_owned_conversation_or_404( db, conversation_id=conversation_id, user_id=user.id, )",
            "if not body.content and not body.sticker_id and not body.media_asset_ids:",
            'detail="Either content, sticker_id, or media_asset_ids is required"',
            "await _validate_parent(db, conv.id, body.parent_id)",
            "MediaAsset.id.in_(body.media_asset_ids)",
            "MediaAsset.user_id == user.id",
            "select(Sticker) .join(StickerPack, Sticker.pack_id == StickerPack.id)",
            "Sticker.id == body.sticker_id",
            "StickerPack.user_id == user.id",
            PYTHON_CONVERSATION_MESSAGE_SEND_PREFLIGHT_CALL,
            "user_msg = Message(",
            "db.add(user_msg)",
            "await db.commit()",
            "await db.refresh(user_msg)",
            "db.add(MessageMedia(",
            "await deactivate_siblings(",
            "return _streaming_response(",
            "stream_chat_response(",
        )
        and -1 not in [
            conversation_lookup_index,
            empty_check_index,
            parent_index,
            media_index,
            sticker_index,
            preflight_index,
            message_index,
            add_index,
            commit_index,
            refresh_index,
            response_index,
            stream_index,
        ]
        and conversation_lookup_index
        < empty_check_index
        < parent_index
        < media_index
        < sticker_index
        < preflight_index
        < message_index
        < add_index
        < commit_index
        < refresh_index
        < response_index
        < stream_index,
        "rust_conversation_message_send_preflight_helper_is_internal_non_mutating_send_gate": _has_all(
            conversation_message_send_preflight_rs,
            "pub async fn preflight_conversation_message_send(",
            "sqlx::query(CONVERSATION_MESSAGE_SEND_PREFLIGHT_SELECT_SQL)",
            CONVERSATION_MESSAGE_SEND_PREFLIGHT_QUERY,
            "owned_conversation_exists",
            "parent_exists",
            "sticker_exists",
            "media_assets_owned",
            "send_allowed: true",
            "non_mutating: true",
            "Rust public send_message owns owned-conversation gating via preflight",
            "ConversationMessageSendPreflightError::ConversationNotFound",
            "ConversationMessageSendPreflightError::MissingContentOrAttachment",
            "ConversationMessageSendPreflightError::ParentNotFound",
            "ConversationMessageSendPreflightError::MediaAssetsNotFound",
            "ConversationMessageSendPreflightError::StickerNotFound",
            "conversation_message_send_preflight_uses_non_mutating_boundary_select",
            "conversation_message_send_preflight_response_keeps_stop_line_below_cutover",
            "conversation_message_send_preflight_rejects_empty_send_boundary",
        )
        and _has_all(
            app_rs,
            "CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE",
            "post(conversation_message_send_boundary_preflight)",
            "async fn conversation_message_send_boundary_preflight(",
            "Json(request): Json<ConversationMessageSendPreflightRequest>",
            "preflight_conversation_message_send(pool, &request)",
            "map_conversation_message_send_preflight_error",
            "router_rejects_internal_conversation_message_send_preflight_without_db_pool",
        )
        and "INSERT INTO" not in conversation_message_send_preflight_rs
        and "UPDATE messages" not in conversation_message_send_preflight_rs
        and "UPDATE conversations" not in conversation_message_send_preflight_rs
        and 'sqlx::query("DELETE' not in conversation_message_send_preflight_rs
        and "DELETE FROM messages" not in conversation_message_send_preflight_rs
        and "DELETE FROM conversations" not in conversation_message_send_preflight_rs,
        "python_candidate_write_conversation_message_send_invokes_rust_preflight_before_python_insert": _has_all(
            send_handler,
            PYTHON_CONVERSATION_MESSAGE_SEND_PREFLIGHT_CALL,
            PYTHON_CONVERSATION_DELETE_CATCH,
            "user_msg = Message(",
            "db.add(user_msg)",
            "await db.commit()",
        )
        and -1 not in [preflight_index, message_index, add_index, commit_index]
        and preflight_index < message_index < add_index < commit_index,
        "python_rollback_conversation_message_send_shape_remains_available": _has_all(
            send_handler,
            "user_msg = Message(",
            "db.add(user_msg)",
            "await db.commit()",
            "await db.refresh(user_msg)",
            "db.add(MessageMedia(",
            "await deactivate_siblings(",
            "stream_chat_response(",
            "return _streaming_response(",
        ),
        "gateway_conversation_message_send_routes_to_rust_sse_handler_with_default_fallback": _has_all(
            messages_block,
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and '"/api/v1/conversations/{conversation_id}/messages"' in rust_public_api_mod
        and "get(conversations::list_messages).post(conversations::send_message)" in rust_public_api_mod,
    }


def audit_conversation_message_regenerate_boundary(
    *,
    app_rs: str,
    conversation_message_regenerate_preflight_rs: str,
    conversations_router: str,
    nginx_conf: str,
    rust_public_api_mod: str,
) -> dict[str, bool]:
    normalized_router = _normalize(conversations_router)
    regenerate_handler = _normalize(
        _section_between(
            conversations_router,
            "async def regenerate_message(",
            '@router.patch("/messages/{message_id}", response_model=MessageResponse)',
        )
    )
    broad_api_block = _location_block(nginx_conf, "location /api/ {")
    message_lookup_index = regenerate_handler.find(
        "original = await _get_user_message(db, user.id, message_id)"
    )
    role_check_index = regenerate_handler.find("if original.role != MessageRole.ASSISTANT:")
    conversation_lookup_index = regenerate_handler.find(
        "conv = await _get_owned_conversation_or_404( db, conversation_id=original.conversation_id, user_id=user.id, )"
    )
    preflight_index = regenerate_handler.find(PYTHON_CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_CALL)
    regen_group_index = regenerate_handler.find("regen_group = original.regen_group_id or uuid.uuid4()")
    inactive_index = regenerate_handler.find("original.is_active = False")
    commit_index = regenerate_handler.find("await db.commit()")
    parent_pointer_index = regenerate_handler.find("if not original.parent_id:")
    parent_load_index = regenerate_handler.find("select(Message).where(Message.id == original.parent_id)")
    stream_index = regenerate_handler.find("stream_chat_response(")
    response_index = regenerate_handler.find("return _streaming_response(")
    return {
        "python_conversation_message_regenerate_keeps_owned_assistant_parent_gate_before_mutation": _has_all(
            normalized_router,
            "async def _get_user_message(",
            "Message.id == message_id",
            "Conversation.user_id == user_id",
            "Message.is_deleted == False",
            "async def _get_owned_conversation_or_404(",
        )
        and _has_all(
            regenerate_handler,
            "original = await _get_user_message(db, user.id, message_id)",
            "if original.role != MessageRole.ASSISTANT:",
            'detail="Can only regenerate assistant messages"',
            "conv = await _get_owned_conversation_or_404( db, conversation_id=original.conversation_id, user_id=user.id, )",
            PYTHON_CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_CALL,
            "regen_group = original.regen_group_id or uuid.uuid4()",
            "original.regen_group_id = regen_group",
            "original.is_active = False",
            "await db.commit()",
            "if not original.parent_id:",
            "select(Message).where(Message.id == original.parent_id)",
            "return _streaming_response(",
            "stream_chat_response(",
        )
        and -1 not in [
            message_lookup_index,
            role_check_index,
            conversation_lookup_index,
            preflight_index,
            regen_group_index,
            inactive_index,
            commit_index,
            parent_pointer_index,
            parent_load_index,
            stream_index,
            response_index,
        ]
        and message_lookup_index
        < role_check_index
        < conversation_lookup_index
        < preflight_index
        < regen_group_index
        < inactive_index
        < commit_index
        < parent_pointer_index
        < parent_load_index
        < response_index
        < stream_index,
        "rust_conversation_message_regenerate_preflight_helper_is_internal_non_mutating_assistant_parent_gate": _has_all(
            conversation_message_regenerate_preflight_rs,
            "pub async fn preflight_conversation_message_regenerate(",
            "sqlx::query(CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_SELECT_SQL)",
            CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_QUERY,
            "owned_message_exists",
            "assistant_message_exists",
            "parent_pointer_exists",
            "parent_message_exists",
            "regenerate_allowed: true",
            "non_mutating: true",
            "Rust public regenerate_message owns owned assistant lookup via preflight",
            "ConversationMessageRegeneratePreflightError::InvalidRole",
            "ConversationMessageRegeneratePreflightError::MissingParentPointer",
            "ConversationMessageRegeneratePreflightError::MissingParentMessage",
            "conversation_message_regenerate_preflight_uses_non_mutating_assistant_parent_select",
            "conversation_message_regenerate_preflight_response_keeps_stop_line_below_cutover",
        )
        and _has_all(
            app_rs,
            "CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE",
            "post(conversation_message_send_boundary_preflight)",
            "CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE",
            "post(conversation_message_send_boundary_preflight)",
            "CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_ROUTE",
            "post(conversation_message_regenerate_boundary_preflight)",
            "async fn conversation_message_regenerate_boundary_preflight(",
            "Json(request): Json<ConversationMessageRegeneratePreflightRequest>",
            "preflight_conversation_message_regenerate(pool, &request)",
            "map_conversation_message_regenerate_preflight_error",
            "router_rejects_internal_conversation_message_regenerate_preflight_without_db_pool",
        )
        and "UPDATE messages" not in conversation_message_regenerate_preflight_rs
        and "UPDATE conversations" not in conversation_message_regenerate_preflight_rs
        and 'sqlx::query("DELETE' not in conversation_message_regenerate_preflight_rs
        and "DELETE FROM messages" not in conversation_message_regenerate_preflight_rs
        and "DELETE FROM conversations" not in conversation_message_regenerate_preflight_rs,
        "python_candidate_write_conversation_message_regenerate_invokes_rust_preflight_before_python_mutation": _has_all(
            regenerate_handler,
            PYTHON_CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_CALL,
            PYTHON_CONVERSATION_DELETE_CATCH,
            "regen_group = original.regen_group_id or uuid.uuid4()",
            "original.is_active = False",
            "await db.commit()",
        )
        and -1 not in [preflight_index, regen_group_index, inactive_index, commit_index]
        and preflight_index < regen_group_index < inactive_index < commit_index,
        "python_rollback_conversation_message_regenerate_shape_remains_available": _has_all(
            regenerate_handler,
            "regen_group = original.regen_group_id or uuid.uuid4()",
            "original.regen_group_id = regen_group",
            "original.is_active = False",
            "await db.commit()",
            "if not original.parent_id:",
            "parent_msg = result.scalar_one_or_none()",
            "stream_chat_response(",
            "regen_group_id=regen_group",
            "return _streaming_response(",
        ),
        "gateway_conversation_message_regenerate_routes_to_rust_sse_handler_with_default_fallback": _has_all(
            _location_block(nginx_conf, CONVERSATION_READ_NGINX_LOCATIONS[6]),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and '"/api/v1/conversations/messages/{message_id}/regenerate"' in rust_public_api_mod
        and "post(conversations::regenerate_message)" in rust_public_api_mod
        and "location ^~ /api/v1/conversations/messages" not in nginx_conf,
    }

def audit_candidate_helper_truth(*, rust_candidate_write: str, app_rs: str) -> dict[str, bool]:
    normalized_candidate = _normalize(rust_candidate_write)
    normalized_app = _normalize(app_rs)
    return {
        "python_candidate_client_calls_only_internal_character_conversation_helpers": _has_all(
            normalized_candidate,
            "async def preflight_candidate_character_delete(",
            '"/_internal/characters/delete-boundary/preflight"',
            "async def preflight_candidate_conversation_create(",
            '"/_internal/conversations/create-boundary/preflight"',
            "async def preflight_candidate_conversation_delete(",
            '"/_internal/conversations/delete-boundary/preflight"',
            "async def preflight_candidate_conversation_update(",
            '"/_internal/conversations/update-boundary/preflight"',
            "async def preflight_candidate_conversation_branch_switch(",
            '"/_internal/conversations/branch-switch-boundary/preflight"',
            "async def preflight_candidate_conversation_message_delete(",
            '"/_internal/conversations/message-delete-boundary/preflight"',
            "async def preflight_candidate_conversation_message_batch_delete(",
            '"/_internal/conversations/message-batch-delete-boundary/preflight"',
            "async def preflight_candidate_conversation_message_edit(",
            '"/_internal/conversations/message-edit-boundary/preflight"',
            "async def preflight_candidate_conversation_message_send(",
            '"/_internal/conversations/message-send-boundary/preflight"',
            "async def preflight_candidate_conversation_message_regenerate(",
            '"/_internal/conversations/message-regenerate-boundary/preflight"',
            '"/_internal/characters/error/not-found/materialize"',
            '"/_internal/conversations/error/not-found/materialize"',
            '"/_internal/conversations/error/message-not-found/materialize"',
            '"/_internal/candidate-write/message-start"',
            '"/_internal/candidate-write/chat-finalize"',
            '"/_internal/candidate-write/message-content"',
        ),
        "rust_internal_routes_are_helper_contracts_not_public_routes": _has_all(
            normalized_app,
            '"/_internal/characters/read-contracts"',
            "CHARACTER_DELETE_PREFLIGHT_ROUTE",
            "post(character_delete_boundary_preflight)",
            "CONVERSATION_DELETE_PREFLIGHT_ROUTE",
            "post(conversation_delete_boundary_preflight)",
            "CONVERSATION_UPDATE_PREFLIGHT_ROUTE",
            "post(conversation_update_boundary_preflight)",
            "CONVERSATION_BRANCH_SWITCH_PREFLIGHT_ROUTE",
            "post(conversation_branch_switch_boundary_preflight)",
            "CONVERSATION_MESSAGE_DELETE_PREFLIGHT_ROUTE",
            "post(conversation_message_delete_boundary_preflight)",
            "CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_ROUTE",
            "post(conversation_message_batch_delete_boundary_preflight)",
            "CONVERSATION_MESSAGE_EDIT_PREFLIGHT_ROUTE",
            "post(conversation_message_edit_boundary_preflight)",
            "CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE",
            "post(conversation_message_send_boundary_preflight)",
            "CONVERSATION_MESSAGE_SEND_PREFLIGHT_ROUTE",
            "post(conversation_message_send_boundary_preflight)",
            "CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_ROUTE",
            "post(conversation_message_regenerate_boundary_preflight)",
            '"/_internal/character-memory/recall/create-payload"',
            '"/_internal/character-memory/toggles/apply"',
            '"/_internal/conversations/read-contracts"',
            '"/_internal/conversations/message-history/read-contracts"',
            "CONVERSATION_CREATE_PREFLIGHT_ROUTE",
            "post(conversation_create_boundary_preflight)",
            "CONVERSATION_BRANCH_SWITCH_PREFLIGHT_ROUTE",
            "post(conversation_branch_switch_boundary_preflight)",
            '"/_internal/conversations/error/not-found/materialize"',
            '"/_internal/candidate-write/message-start"',
            '"/_internal/candidate-write/chat-finalize"',
            '"/_internal/candidate-write/message-content"',
        ),
    }



def audit_route_matrix_and_manifest(
    *, public_route_family_fixture: dict[str, Any], route_owner_manifest: str
) -> dict[str, bool]:
    character_memory_toggle_row = _route_family_row(
        public_route_family_fixture, "/api/v1/characters memory-toggle writes"
    )
    character_crud_row = _route_family_row(
        public_route_family_fixture, "/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles"
    )
    conversation_row = _route_family_row(
        public_route_family_fixture, "/api/v1/conversations + chat import"
    )
    rows = _table_rows(route_owner_manifest, "## Domain manifest v0")
    conversations_manifest = next(
        row for row in rows if "/api/v1/conversations" in row["Route prefix / domain"]
    )
    long_tail_manifest = next(
        row
        for row in rows
        if "/api/v1/characters` list/detail + exact DELETE + create/update writes except memory toggles" in row["Route prefix / domain"]
    )
    return {
        "public_route_family_matrix_keeps_f_c_rows_owner_scoped": (
            character_memory_toggle_row["traffic_owner"].startswith("Rust-owned route-family")
            and character_crud_row["traffic_owner"].startswith("Rust-owned route-family")
            and "not mounted" in character_memory_toggle_row["python_router"]
            and "not mounted" in character_crud_row["python_router"]
            and character_memory_toggle_row["rollback_target"].startswith("No Python characters rollback target")
            and character_crud_row["rollback_target"].startswith("No Python characters rollback target")
            and character_memory_toggle_row["readiness_mode"] == "route_family_retired_python_rollback"
            and character_crud_row["readiness_mode"] == "route_family_retired_python_rollback"
            and character_memory_toggle_row["cutover_ready"] is False
            and character_crud_row["cutover_ready"] is False
            and "Python app has no mounted characters rollback target"
            in character_memory_toggle_row["gateway_surface"]
            and "Python app has no mounted characters rollback target"
            in character_crud_row["gateway_surface"]
            and "Characters route-family Python rollback dependency is retired"
            in character_memory_toggle_row["stop_line"]
            and "Characters route-family Python rollback dependency is retired"
            in character_crud_row["stop_line"]
            and "not broad /api cutover" in character_memory_toggle_row["stop_line"]
            and "not broad /api cutover" in character_crud_row["stop_line"]
            and "not Python retirement" in character_memory_toggle_row["stop_line"]
            and "not Python retirement" in character_crud_row["stop_line"]
        )
        and _row_has_expected_pairs(
            conversation_row,
            {
            "route_family": "/api/v1/conversations + chat import",
            "phase_f_batch": "G033 conversation/chat-import route-family Rust-owned with no mounted Python rollback target",
            "python_router": "backend/app/routers/conversations.py (compatibility/reference only; not mounted); backend/app/routers/chat_import.py (compatibility/reference only; not mounted)",
            "rust_public_surface": "chat/conversation contract fixtures plus gateway-routed Rust GET/POST/OPTIONS /api/v1/conversations list/create, GET/PATCH/DELETE/OPTIONS detail/update/delete, GET/POST/OPTIONS messages, GET/OPTIONS branches, POST/OPTIONS branch-switch, PATCH/DELETE/OPTIONS message edit/delete, POST/OPTIONS delete-from, POST/OPTIONS message regenerate, and POST/OPTIONS chat-import handlers in rust/crates/api-shell/src/public_api/conversations.rs and rust/crates/api-shell/src/public_api/mod.rs; gateway-routed MESSAGE-SEND/CHAT-IMPORT/MESSAGE-REGENERATE handlers, SSE framing, token usage, writeback enqueue, and candidate_write internals remain Rust-owned/prep truth",
            "gateway_surface": "GET/POST/OPTIONS /api/v1/conversations, GET/PATCH/DELETE/OPTIONS /api/v1/conversations/{conversation_id}, GET/POST/OPTIONS /api/v1/conversations/{conversation_id}/messages, GET/OPTIONS /api/v1/conversations/{conversation_id}/branches, POST/OPTIONS /api/v1/conversations/{conversation_id}/branches/switch, PATCH/DELETE/OPTIONS /api/v1/conversations/messages/{message_id}, POST/OPTIONS /api/v1/conversations/messages/{message_id}/regenerate, POST/OPTIONS /api/v1/conversations/{conversation_id}/messages/delete-from, and POST/OPTIONS /api/v1/conversations/{conversation_id}/import -> RUST_API_UPSTREAM exact/regex exceptions with non-allowed-method fallback to DEFAULT_API_UPSTREAM; broad location /api/ remains DEFAULT_API_UPSTREAM; Python app has no mounted conversation/chat-import rollback target",
            "traffic_owner": "Rust-owned route-family (conversation list/create/detail/update/delete, message read/send, branch read/switch, message edit/delete/delete-from, message-regenerate, and chat-import routes -> Rust; no mounted Python conversation/chat-import rollback target)",
            "db_write_owner": "Rust public conversation/chat-import handlers own conversation create/update/delete row writes, conversation-delete cleanup parity, branch-switch, message edit/delete/delete-from cleanup parity, chat import parser/merge writes, streaming message send/regeneration SSE, token usage events, and writeback enqueue where applicable; Python conversations/chat_import routers not mounted; memory table_fill/all and writeback finalize/result shaping remain outside this route-family retirement slice",
            "job_emitter_owner": "Rust public route for SSE/chat generation; scheduler/worker ownership outside current Rust lanes remains out of scope",
            "scheduler_owner": "n/a",
            "storage_artifact_owner": "Python",
            "rollback_target": "No Python conversation/chat-import rollback target; restore reviewed Python conversation/chat-import route target or approved service before rollback",
            "parity_status": "Rust-owned conversation/chat-import route-family with gateway-routed Rust GET/POST/OPTIONS conversation list/create, GET/PATCH/DELETE/OPTIONS detail/update/delete, GET/POST/OPTIONS messages, GET/OPTIONS branches, POST/OPTIONS branch-switch, PATCH/DELETE/OPTIONS message edit/delete, POST/OPTIONS message send/regenerate, POST/OPTIONS delete-from, and POST/OPTIONS chat-import handlers; internal non-mutating MESSAGE-SEND/CHAT-IMPORT/MESSAGE-REGENERATE preflights remain prep helpers; Python conversations/chat_import routers are compatibility/reference only",
            "cutover_ready": False,
            "stop_line": "Conversation/chat-import route-family Python rollback dependency is retired; this is not broad /api cutover, not storage/artifact handoff, not schedulers/workers ownership outside current Rust lanes, not table_fill/all or writeback runtime ownership, not approval/review closure, and not Python retirement.",
            },
        ),
        "manifest_keeps_character_and_conversations_scoped": conversations_manifest[
            "Traffic owner"
        ]
        == "Rust-owned route-family (gateway exact/regex GET/POST/PATCH/DELETE/OPTIONS → Rust; no mounted Python conversation/chat-import rollback target)"
        and conversations_manifest["DB write owner"]
        == "Rust public conversation/chat-import handlers own conversation create/update/delete row writes, conversation-delete cleanup parity, branch-switch, message edit/delete/delete-from cleanup parity, chat import parser/merge writes, streaming message send/regeneration SSE, token usage events, and writeback enqueue where applicable; Python conversations/chat_import routers not mounted; memory table_fill/all and writeback finalize/result shaping remain outside this route-family retirement slice"
        and conversations_manifest["Rollback target"] == "n/a"
        and "Rust: `rust/crates/api-shell/src/public_api/conversations.rs::{list_conversations,create_conversation,get_conversation,update_conversation,delete_conversation,list_messages,send_message,list_branches,switch_branch,edit_message,delete_message,regenerate_message,delete_messages_from,import_chat_history}`"
        in conversations_manifest["Evidence"]
        and "internal `/_internal/conversations/create-boundary/preflight`"
        in conversations_manifest["Evidence"]
        and "internal `/_internal/conversations/delete-boundary/preflight`"
        in conversations_manifest["Evidence"]
        and "internal `/_internal/conversations/update-boundary/preflight`"
        in conversations_manifest["Evidence"]
        and "internal `/_internal/conversations/message-regenerate-boundary/preflight`"
        in conversations_manifest["Evidence"]
        and "gateway-routed message send/regenerate SSE"
        in conversations_manifest["Evidence"]
        and "no mounted Python conversation/chat-import rollback target"
        in conversations_manifest["Evidence"]
        and long_tail_manifest["Traffic owner"].startswith("Rust-owned route-family")
        and "no mounted Python characters rollback target" in long_tail_manifest["Traffic owner"]
        and "Rust public character CRUD/delete handlers" in long_tail_manifest["DB write owner"]
        and "Python characters router not mounted" in long_tail_manifest["DB write owner"]
        and long_tail_manifest["Rollback target"] == "n/a"
        and "`backend/app/main.py` no longer imports or mounts `characters.router`"
        in long_tail_manifest["Evidence"],
    }



def audit_phase_c_and_docs(
    *, phase_c_record: str, backend_rust_readme: str, verification_evidence: str
) -> dict[str, bool]:
    phase_c = _normalize(phase_c_record)
    readme_addendum = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    readme_all = _normalize(backend_rust_readme)
    verification_section = _normalize(
        _section(verification_evidence, "## Character/conversation F-C contract truth audit")
    )
    command = "audit_backend_rust_character_conversation_contract_truth.py"
    return {
        "phase_c_record_keeps_internal_read_scope_and_stop_lines": _has_all(
            phase_c,
            "characters, conversations, and message history",
            "public `/api/v1/conversations` list/detail/history cutover",
            "conversation/streaming message send or SSE ownership transfer",
            "broad public `/api/v1/memory` cutover",
            "storage/artifact ownership handoff",
            "Python retirement",
            "These routes are repo-backed truth sources for parity / contract verification only. They are not public route-owner transfer proof.",
        ),
        "readme_indexes_f_c_contract_truth_nonclaim": _has_all(
            readme_addendum,
            "`character_conversation_contracts.rs`",
            "`character_conversation_contracts.json`",
            "`rust/crates/api-shell/src/public_api/characters.rs`",
            "`rust/crates/api-shell/src/public_api/conversations.rs`",
            f"`{command}`",
            "F-C character/conversation/message-history contract truth executable",
            "character memory-toggle write hybrid exception plus gateway-routed Rust GET/POST/OPTIONS list/create and GET/PATCH/DELETE/OPTIONS detail exceptions",
            "Rust-owned conversation/chat-import route-family",
            "gateway-routed Rust GET/POST/OPTIONS conversation list/create, GET/PATCH/DELETE/OPTIONS detail/update/delete, GET/POST/OPTIONS messages, GET/OPTIONS branches, POST/OPTIONS branch-switch, PATCH/DELETE/OPTIONS message edit/delete, POST/OPTIONS message send/regenerate, POST/OPTIONS delete-from, and POST/OPTIONS chat-import handlers",
            "Python conversations/chat_import routers are compatibility/reference only",
            "`/_internal/conversations/create-boundary/preflight`",
            "`/_internal/conversations/delete-boundary/preflight`",
            "`/_internal/conversations/update-boundary/preflight`",
            "`/_internal/conversations/branch-switch-boundary/preflight`",
            "`/_internal/conversations/message-delete-boundary/preflight`",
            "`/_internal/conversations/message-edit-boundary/preflight`",
            "`/_internal/conversations/message-send-boundary/preflight`",
            "`/_internal/conversations/message-regenerate-boundary/preflight`",
            "Conversation/chat-import route-family Python rollback dependency is retired",
            "no mounted Python conversation/chat-import rollback target remains",
            "Broad public `/api`, storage/artifact handoff, and Python retirement remain outside this slice",
        )
        and _has_all(
            readme_all,
            "The character/conversation F-C contract truth audit is **not** public",
            "`/api/v1/characters` cutover",
            "Rust-owned conversation/chat-import route-family",
            "branch-switch/message edit/delete/delete-from are gateway-routed to Rust",
            "message send/regenerate SSE is gateway-routed to Rust",
            "**not** broad public `/api` cutover",
            "**not** storage/artifact ownership handoff",
            "**not** Python retirement",
        ),
        "verification_evidence_indexes_f_c_contract_truth_nonclaim": _has_all(
            verification_section,
            f"python3 scripts/{command} --artifacts-dir .omx/artifacts/character-conversation-contract-truth-audit",
            "character_conversation_contracts.json",
            "character_conversation_contracts.rs",
            "rust/crates/api-shell/src/public_api/characters.rs",
            "rust/crates/api-shell/src/public_api/conversations.rs",
            "character_read_contracts.rs",
            "conversation_read_contracts.rs",
            "message_history_read_contracts.rs",
            "character memory-toggle write hybrid exception",
            "gateway-routed Rust GET/POST/OPTIONS list/create and GET/PATCH/DELETE/OPTIONS detail exceptions",
            "character create/update/exact DELETE are Rust-owned among character writes",
            "DELETE boundary is frozen as Python `_load_owned_character_or_404(...)` owner gating",
            "candidate_write preflight invokes Rust internal `/_internal/characters/delete-boundary/preflight` before Python rollback `db.delete/commit`",
            "DELETE FROM ai_characters WHERE id = $1 AND user_id = $2",
            "DB-level `ondelete=CASCADE` inventory for prompt, memory, conversation, diary/moment, vector, calendar, auto-fill, and generic memory dependents",
            "`/_internal/conversations/create-boundary/preflight` helper contract as prep-only evidence",
            "candidate_write preflight invokes Rust internal `/_internal/conversations/create-boundary/preflight`",
            "Rust public `create_conversation` resolves user_profile_id ownership",
            "`/_internal/conversations/delete-boundary/preflight` helper contract as prep-only evidence",
            "candidate_write preflight invokes Rust internal `/_internal/conversations/delete-boundary/preflight` before Python message-id inventory",
            "`mark_memory_health_stale`",
            "`delete_vectors_by_message_ids`",
            "`cleanup_table_memory_by_message_ids`",
            "`/_internal/conversations/update-boundary/preflight` helper contract as prep-only evidence",
            "candidate_write preflight invokes Rust internal `/_internal/conversations/update-boundary/preflight`",
            "Rust public `update_conversation` performs owned-conversation gating",
            "sparse title/status/profile mutation",
            "`/_internal/conversations/branch-switch-boundary/preflight` helper contract as prep-only evidence",
            "candidate_write preflight invokes Rust internal `/_internal/conversations/branch-switch-boundary/preflight`",
            "Python `deactivate_siblings`",
            "`/_internal/conversations/message-delete-boundary/preflight` helper contract as prep-only evidence",
            "candidate_write preflight invokes Rust internal `/_internal/conversations/message-delete-boundary/preflight`",
            "Python `msg.is_deleted`",
            "`/_internal/conversations/message-batch-delete-boundary/preflight` helper contract as prep-only evidence",
            "candidate_write preflight invokes Rust internal `/_internal/conversations/message-batch-delete-boundary/preflight`",
            "Python message-id inventory",
            "`UPDATE messages SET is_deleted`",
            "`BatchDeleteResult`",
            "`/_internal/conversations/message-edit-boundary/preflight` helper contract as prep-only evidence",
            "candidate_write preflight invokes Rust internal `/_internal/conversations/message-edit-boundary/preflight`",
            "Python content mutation",
            "`/_internal/conversations/message-send-boundary/preflight` helper contract as prep-only evidence",
            "candidate_write preflight invokes Rust internal `/_internal/conversations/message-send-boundary/preflight`",
            "Rust public `send_message` inserts the user `Message`",
            "Rust public `send_message` attaches `MessageMedia`",
            "`/_internal/conversations/message-regenerate-boundary/preflight` helper contract as prep-only evidence",
            "candidate_write preflight invokes Rust internal `/_internal/conversations/message-regenerate-boundary/preflight`",
            "Rust public `regenerate_message` assigns `regen_group_id`",
            "Rust public `materialize_chat_sse_response` emits SSE",
            "message count/profile-name lookup",
            "`ConversationResponse` materialization",
            "Public `/api/v1/characters` create/update and exact DELETE are gateway-routed to Rust",
            "public `/api/v1/conversations` create/update/delete plus non-streaming branch-switch/message edit/delete/delete-from and chat-import are gateway-routed to Rust with cleanup/parser parity while SSE/streaming message sends and message regenerate are Rust-owned through the gateway exception",
            "conversation list/create GET/POST/OPTIONS, detail/update/delete GET/PATCH/DELETE/OPTIONS, messages/branches GET/OPTIONS, branch-switch POST/OPTIONS, message PATCH/DELETE/OPTIONS, delete-from POST/OPTIONS, and chat-import POST/OPTIONS exceptions are gateway-routed to Rust",
            "the `/api/v1/conversations` plus chat-import route-family is now Rust-owned with no mounted Python rollback target",
            "does **not** prove broad public `/api` cutover",
            "proves gateway-routed chat-import ownership for parser/merge parity",
            "proves gateway-routed branch-switch/message PATCH/message DELETE/message delete-from ownership for the non-streaming mutation subset",
            "proves gateway-routed message send/regenerate SSE ownership",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Python retirement",
        ),
    }



def _evidence_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def character_conversation_current_summary_gates(
    character_conversation_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not character_conversation_summary:
        return {
            "character_conversation_current_ready": False,
            "character_gateway_boundary_ready": False,
            "conversation_read_boundary_ready": False,
            "conversation_write_sse_boundary_ready": False,
            "character_conversation_dependency_chain_ready": False,
            "character_conversation_nonclaims_preserved": False,
        }

    character_gateway_ready = _evidence_ref_ready(
        character_conversation_summary.get("character_gateway_boundary")
    )
    conversation_read_ready = _evidence_ref_ready(
        character_conversation_summary.get("conversation_read_boundary")
    )
    conversation_write_sse_ready = _evidence_ref_ready(
        character_conversation_summary.get("conversation_write_sse_boundary")
    )

    stop_line = character_conversation_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("character_conversation_contract_truth_ready") is True
        and stop_line.get("public_route_family_matrix_truth_ready") is True
        and stop_line.get("route_owner_manifest_schema_truth_ready") is True
        and stop_line.get("broad_api_default_unchanged") is True
    )

    non_claims = " ".join(character_conversation_summary.get("non_claims", []))
    nonclaims_preserved = (
        "not memory-write side-effect ownership beyond character row/default auto-fill config setup" in non_claims
        and "not table_fill/all runtime ownership" in non_claims
        and "not model-preset CRUD ownership" in non_claims
        and "not generated-image/media Vision side-effect ownership" in non_claims
        and "not schedulers/workers ownership" in non_claims
        and "not full public /api/v1/conversations cutover" in non_claims
        and "not table_fill/all runtime ownership"
        in non_claims
        and "not broad public /api cutover" in non_claims
        and ("not storage/artifact handoff" in non_claims or "not storage/artifact ownership handoff" in non_claims)
        and "not Python retirement" in non_claims
    )
    current_ready = (
        character_gateway_ready
        and conversation_read_ready
        and conversation_write_sse_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "character_conversation_current_ready": current_ready,
        "character_gateway_boundary_ready": character_gateway_ready,
        "conversation_read_boundary_ready": conversation_read_ready,
        "conversation_write_sse_boundary_ready": conversation_write_sse_ready,
        "character_conversation_dependency_chain_ready": dependency_ready,
        "character_conversation_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    fixture: dict[str, Any],
    contracts_rs: str,
    character_delete_preflight_rs: str,
    conversation_create_preflight_rs: str,
    conversation_delete_preflight_rs: str,
    conversation_update_preflight_rs: str,
    conversation_branch_switch_preflight_rs: str,
    conversation_message_delete_preflight_rs: str,
    conversation_message_batch_delete_preflight_rs: str,
    conversation_message_edit_preflight_rs: str,
    conversation_message_send_preflight_rs: str,
    conversation_chat_import_preflight_rs: str,
    conversation_message_regenerate_preflight_rs: str,
    app_rs: str,
    lib_rs: str,
    rust_public_api_mod: str,
    characters_public_api_rs: str,
    conversations_public_api_rs: str,
    python_main: str,
    characters_router: str,
    conversations_router: str,
    chat_import_router: str,
    nginx_conf: str,
    entrypoint: str,
    rust_candidate_write: str,
    public_route_family_fixture: dict[str, Any],
    route_owner_manifest: str,
    phase_c_record: str,
    backend_rust_readme: str,
    verification_evidence: str,
    app_models: dict[str, str],
    alembic_versions: dict[str, str],
    character_conversation_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    contract_checks = audit_contract_fixture(fixture)
    rust_checks = audit_rust_contract_surface(
        contracts_rs=contracts_rs,
        character_delete_preflight_rs=character_delete_preflight_rs,
        conversation_create_preflight_rs=conversation_create_preflight_rs,
        conversation_delete_preflight_rs=conversation_delete_preflight_rs,
        conversation_update_preflight_rs=conversation_update_preflight_rs,
        conversation_branch_switch_preflight_rs=conversation_branch_switch_preflight_rs,
        conversation_message_delete_preflight_rs=conversation_message_delete_preflight_rs,
        conversation_message_batch_delete_preflight_rs=conversation_message_batch_delete_preflight_rs,
        conversation_message_edit_preflight_rs=conversation_message_edit_preflight_rs,
        conversation_message_send_preflight_rs=conversation_message_send_preflight_rs,
        conversation_chat_import_preflight_rs=conversation_chat_import_preflight_rs,
        conversation_message_regenerate_preflight_rs=conversation_message_regenerate_preflight_rs,
        app_rs=app_rs,
        lib_rs=lib_rs,
    )
    python_gateway_checks = audit_python_gateway_boundary(
        python_main=python_main,
        characters_router=characters_router,
        conversations_router=conversations_router,
        chat_import_router=chat_import_router,
        nginx_conf=nginx_conf,
        entrypoint=entrypoint,
        rust_public_api_mod=rust_public_api_mod,
    )
    character_public_handler_checks = audit_character_conversation_public_handler_prep(
        characters_public_api_rs=characters_public_api_rs,
        conversations_public_api_rs=conversations_public_api_rs,
        rust_public_api_mod=rust_public_api_mod,
        nginx_conf=nginx_conf,
    )
    character_delete_boundary_checks = audit_character_delete_boundary(
        app_rs=app_rs,
        character_delete_preflight_rs=character_delete_preflight_rs,
        characters_router=characters_router,
        characters_public_api_rs=characters_public_api_rs,
        nginx_conf=nginx_conf,
        app_models=app_models,
        alembic_versions=alembic_versions,
    )
    conversation_create_boundary_checks = audit_conversation_create_boundary(
        app_rs=app_rs,
        conversation_create_preflight_rs=conversation_create_preflight_rs,
        conversations_router=conversations_router,
        nginx_conf=nginx_conf,
    )
    conversation_delete_boundary_checks = audit_conversation_delete_boundary(
        app_rs=app_rs,
        conversation_delete_preflight_rs=conversation_delete_preflight_rs,
        conversations_router=conversations_router,
        nginx_conf=nginx_conf,
    )
    conversation_update_boundary_checks = audit_conversation_update_boundary(
        app_rs=app_rs,
        conversation_update_preflight_rs=conversation_update_preflight_rs,
        conversations_router=conversations_router,
        nginx_conf=nginx_conf,
    )
    conversation_branch_switch_boundary_checks = audit_conversation_branch_switch_boundary(
        app_rs=app_rs,
        conversation_branch_switch_preflight_rs=conversation_branch_switch_preflight_rs,
        conversations_public_api_rs=conversations_public_api_rs,
        conversations_router=conversations_router,
        nginx_conf=nginx_conf,
        rust_public_api_mod=rust_public_api_mod,
    )
    conversation_message_delete_boundary_checks = audit_conversation_message_delete_boundary(
        app_rs=app_rs,
        conversation_message_delete_preflight_rs=conversation_message_delete_preflight_rs,
        conversations_router=conversations_router,
        nginx_conf=nginx_conf,
        rust_public_api_mod=rust_public_api_mod,
    )
    conversation_message_batch_delete_boundary_checks = audit_conversation_message_batch_delete_boundary(
        app_rs=app_rs,
        conversation_message_batch_delete_preflight_rs=conversation_message_batch_delete_preflight_rs,
        conversations_router=conversations_router,
        nginx_conf=nginx_conf,
        rust_public_api_mod=rust_public_api_mod,
    )
    conversation_message_edit_boundary_checks = audit_conversation_message_edit_boundary(
        app_rs=app_rs,
        conversation_message_edit_preflight_rs=conversation_message_edit_preflight_rs,
        conversations_router=conversations_router,
        nginx_conf=nginx_conf,
        rust_public_api_mod=rust_public_api_mod,
    )
    conversation_message_send_boundary_checks = audit_conversation_message_send_boundary(
        app_rs=app_rs,
        conversation_message_send_preflight_rs=conversation_message_send_preflight_rs,
        conversations_router=conversations_router,
        nginx_conf=nginx_conf,
        rust_public_api_mod=rust_public_api_mod,
    )
    conversation_message_regenerate_boundary_checks = audit_conversation_message_regenerate_boundary(
        app_rs=app_rs,
        conversation_message_regenerate_preflight_rs=conversation_message_regenerate_preflight_rs,
        conversations_router=conversations_router,
        nginx_conf=nginx_conf,
        rust_public_api_mod=rust_public_api_mod,
    )
    helper_checks = audit_candidate_helper_truth(
        rust_candidate_write=rust_candidate_write,
        app_rs=app_rs,
    )
    route_matrix_checks = audit_route_matrix_and_manifest(
        public_route_family_fixture=public_route_family_fixture,
        route_owner_manifest=route_owner_manifest,
    )
    docs_checks = audit_phase_c_and_docs(
        phase_c_record=phase_c_record,
        backend_rust_readme=backend_rust_readme,
        verification_evidence=verification_evidence,
    )
    character_conversation_current = character_conversation_current_summary_gates(
        character_conversation_summary
    )

    stop_line = {
        "contract_fixture_ready": all(contract_checks.values()),
        "rust_contract_surface_ready": all(rust_checks.values()),
        "python_gateway_boundary_ready": all(python_gateway_checks.values()),
        "character_public_handler_prep_ready": all(character_public_handler_checks.values()),
        "character_delete_boundary_ready": all(character_delete_boundary_checks.values()),
        "conversation_create_boundary_ready": all(conversation_create_boundary_checks.values()),
        "conversation_delete_boundary_ready": all(conversation_delete_boundary_checks.values()),
        "conversation_update_boundary_ready": all(conversation_update_boundary_checks.values()),
        "conversation_branch_switch_boundary_ready": all(conversation_branch_switch_boundary_checks.values()),
        "conversation_message_delete_boundary_ready": all(conversation_message_delete_boundary_checks.values()),
        "conversation_message_batch_delete_boundary_ready": all(conversation_message_batch_delete_boundary_checks.values()),
        "conversation_message_edit_boundary_ready": all(conversation_message_edit_boundary_checks.values()),
        "conversation_message_send_boundary_ready": all(conversation_message_send_boundary_checks.values()),
        "conversation_message_regenerate_boundary_ready": all(conversation_message_regenerate_boundary_checks.values()),
        "helper_truth_ready": all(helper_checks.values()),
        "route_matrix_manifest_ready": all(route_matrix_checks.values()),
        "docs_index_ready": all(docs_checks.values()),
    }
    stop_line["character_conversation_contract_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "character_conversation_contract_truth_ready" and not ok
    ]
    if stop_line["character_conversation_contract_truth_ready"]:
        conclusion = (
            "Character/conversation F-C contract truth is explicit and executable: "
            "Rust exposes internal read/error/memory-toggle/memory-recall contracts, "
            "the production character memory-toggle write regex exception, gateway-routed "
            "GET/POST/OPTIONS list/create and GET/PATCH/DELETE/OPTIONS detail exceptions for characters, and "
            "read/error/message-history plus gateway-routed Rust conversation list/create, detail/update/delete, "
            "messages, branches, branch-switch, message edit/delete, and delete-from exceptions. "
            "Python conversation/chat-import route code is compatibility/reference only with no mounted rollback target while gateway traffic for SSE send/regenerate routes to Rust. "
            "The character create/update/delete boundary is now frozen as owned Rust public POST/PATCH/DELETE handlers with no mounted Python characters rollback target, candidate_write Rust preflight shapes, bounded character row writes, Python-compatible defaults, memory_recall_config normalization, and DB-level cascade inventory for delete. "
            "The conversation CREATE boundary is frozen as gateway-routed Rust public POST ownership for user-profile resolution, insert/default status, and response materialization after a non-mutating candidate_write preflight. "
            "The conversation DELETE boundary is frozen as gateway-routed Rust public DELETE ownership for owned-conversation gating, message-id inventory, scoped delete, DB cascade reliance, and best-effort memory/vector/table cleanup parity after a successful delete; Python rollback target is retired and would require a reviewed replacement before rollback. "
            "The conversation UPDATE boundary is frozen as gateway-routed Rust public PATCH ownership for owned-conversation gating, sparse mutation, profile validation, message-count/profile lookup, and response materialization after a non-mutating candidate_write preflight. "
            "The conversation branch-switch boundary is frozen as gateway-routed Rust public POST ownership for owned message-in-conversation validation, sibling deactivation, active-message mutation, commit/refresh, and response materialization. "
            "The conversation message-delete boundary is frozen as gateway-routed Rust public DELETE ownership for owned message gating, soft-delete mutation, commit, and best-effort memory/vector cleanup. "
            "The conversation message batch-delete boundary is frozen as gateway-routed Rust public delete-from POST ownership for owned anchor gating, message-id inventory, batch soft-delete update, commit, cleanup, and BatchDeleteResult materialization. "
            "The conversation message-edit boundary is frozen as gateway-routed Rust public PATCH ownership for owned message gating, content mutation, commit/refresh, enrichment, and response materialization. "
            "This is G033 route-family retirement evidence with character CRUD already Rust-owned and conversation create/update/delete, non-streaming branch-switch/message edit/delete/delete-from, chat import, and gateway-routed SSE message send/regenerate on Rust with no mounted Python conversation/chat-import rollback target; it is not broad /api cutover, not storage/artifact handoff, not schedulers/workers ownership outside current Rust lanes, not table_fill/all or writeback runtime ownership, not approval/review closure, and not Python retirement."
        )
    else:
        conclusion = (
            "Character/conversation F-C contract truth still drifts across repo-facing "
            "artifacts: " + ", ".join(failing_checks) + "."
        )

    return {
        "files": {
            "fixture": display_path(CONTRACT_FIXTURE),
            "contracts_rs": display_path(CONTRACTS_RS),
            "character_delete_preflight_rs": display_path(CHARACTER_DELETE_PREFLIGHT_RS),
            "conversation_create_preflight_rs": display_path(CONVERSATION_CREATE_PREFLIGHT_RS),
            "conversation_delete_preflight_rs": display_path(CONVERSATION_DELETE_PREFLIGHT_RS),
            "conversation_update_preflight_rs": display_path(CONVERSATION_UPDATE_PREFLIGHT_RS),
            "conversation_branch_switch_preflight_rs": display_path(CONVERSATION_BRANCH_SWITCH_PREFLIGHT_RS),
            "conversation_message_delete_preflight_rs": display_path(CONVERSATION_MESSAGE_DELETE_PREFLIGHT_RS),
            "conversation_message_batch_delete_preflight_rs": display_path(CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_RS),
            "conversation_message_edit_preflight_rs": display_path(CONVERSATION_MESSAGE_EDIT_PREFLIGHT_RS),
            "conversation_message_send_preflight_rs": display_path(CONVERSATION_MESSAGE_SEND_PREFLIGHT_RS),
            "conversation_chat_import_preflight_rs": display_path(CONVERSATION_CHAT_IMPORT_PREFLIGHT_RS),
            "conversation_message_regenerate_preflight_rs": display_path(CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_RS),
            "app_rs": display_path(APP_RS),
            "lib_rs": display_path(LIB_RS),
            "rust_public_api_mod": display_path(RUST_PUBLIC_API_MOD),
            "characters_public_api_rs": display_path(CHARACTERS_PUBLIC_API_RS),
            "conversations_public_api_rs": display_path(CONVERSATIONS_PUBLIC_API_RS),
            "python_main": display_path(PYTHON_MAIN),
            "characters_router": display_path(CHARACTERS_ROUTER),
            "conversations_router": display_path(CONVERSATIONS_ROUTER),
            "chat_import_router": display_path(CHAT_IMPORT_ROUTER),
            "nginx_conf": display_path(NGINX_CONF),
            "entrypoint": display_path(DOCKER_ENTRYPOINT),
            "rust_candidate_write": display_path(RUST_CANDIDATE_WRITE),
            "public_route_family_fixture": display_path(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase_c_record": display_path(PHASE_C_RECORD),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "app_models": sorted(app_models),
            "alembic_versions": sorted(alembic_versions),
            "character_conversation_current_summary": display_path(
                CHARACTER_CONVERSATION_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "contract_fixture": contract_checks,
            "rust_contract_surface": rust_checks,
            "python_gateway_boundary": python_gateway_checks,
            "character_public_handler_prep": character_public_handler_checks,
            "character_delete_boundary": character_delete_boundary_checks,
            "conversation_create_boundary": conversation_create_boundary_checks,
            "conversation_delete_boundary": conversation_delete_boundary_checks,
            "conversation_update_boundary": conversation_update_boundary_checks,
            "conversation_branch_switch_boundary": conversation_branch_switch_boundary_checks,
            "conversation_message_delete_boundary": conversation_message_delete_boundary_checks,
            "conversation_message_batch_delete_boundary": conversation_message_batch_delete_boundary_checks,
            "conversation_message_edit_boundary": conversation_message_edit_boundary_checks,
            "conversation_message_send_boundary": conversation_message_send_boundary_checks,
            "conversation_message_regenerate_boundary": conversation_message_regenerate_boundary_checks,
            "helper_truth": helper_checks,
            "route_matrix_manifest": route_matrix_checks,
            "docs_index": docs_checks,
            "character_conversation_current": character_conversation_current,
        },
        "character_conversation_current": character_conversation_current,
        "stop_line": stop_line,
        "non_claims": EXPECTED_NON_CLAIMS,
        "conclusion": conclusion,
    }



def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether character/conversation F-C contract truth stays "
            "executable, rollback-scoped, and non-overclaiming."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        fixture=_read_json(CONTRACT_FIXTURE),
        contracts_rs=_read(CONTRACTS_RS),
        character_delete_preflight_rs=_read(CHARACTER_DELETE_PREFLIGHT_RS),
        conversation_create_preflight_rs=_read(CONVERSATION_CREATE_PREFLIGHT_RS),
        conversation_delete_preflight_rs=_read(CONVERSATION_DELETE_PREFLIGHT_RS),
        conversation_update_preflight_rs=_read(CONVERSATION_UPDATE_PREFLIGHT_RS),
        conversation_branch_switch_preflight_rs=_read(CONVERSATION_BRANCH_SWITCH_PREFLIGHT_RS),
        conversation_message_delete_preflight_rs=_read(CONVERSATION_MESSAGE_DELETE_PREFLIGHT_RS),
        conversation_message_batch_delete_preflight_rs=_read(CONVERSATION_MESSAGE_BATCH_DELETE_PREFLIGHT_RS),
        conversation_message_edit_preflight_rs=_read(CONVERSATION_MESSAGE_EDIT_PREFLIGHT_RS),
        conversation_message_send_preflight_rs=_read(CONVERSATION_MESSAGE_SEND_PREFLIGHT_RS),
        conversation_chat_import_preflight_rs=_read(CONVERSATION_CHAT_IMPORT_PREFLIGHT_RS),
        conversation_message_regenerate_preflight_rs=_read(CONVERSATION_MESSAGE_REGENERATE_PREFLIGHT_RS),
        app_rs=_read(APP_RS),
        lib_rs=_read(LIB_RS),
        rust_public_api_mod=_read(RUST_PUBLIC_API_MOD),
        characters_public_api_rs=_read(CHARACTERS_PUBLIC_API_RS),
        conversations_public_api_rs=_read(CONVERSATIONS_PUBLIC_API_RS),
        python_main=_read(PYTHON_MAIN),
        characters_router=_read(CHARACTERS_ROUTER),
        conversations_router=_read(CONVERSATIONS_ROUTER),
        chat_import_router=_read(CHAT_IMPORT_ROUTER),
        nginx_conf=_read(NGINX_CONF),
        entrypoint=_read(DOCKER_ENTRYPOINT),
        rust_candidate_write=_read(RUST_CANDIDATE_WRITE),
        public_route_family_fixture=_read_json(PUBLIC_ROUTE_FAMILY_FIXTURE),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase_c_record=_read(PHASE_C_RECORD),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        app_models={
            display_path(path): _read(path)
            for path in sorted((REPO_ROOT / "backend/app/models").glob("*.py"))
        },
        alembic_versions={
            display_path(path): _read(path)
            for path in sorted((REPO_ROOT / "backend/alembic/versions").glob("*.py"))
        },
        character_conversation_summary=_read_json_if_exists(
            CHARACTER_CONVERSATION_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[character-conversation-contract-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["character_conversation_contract_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
