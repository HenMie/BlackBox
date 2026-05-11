import json
from pathlib import Path


FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
CONTRACTS = json.loads((FIXTURES_DIR / "character_conversation_contracts.json").read_text())


def test_character_conversation_contracts_keep_f_c_surfaces_python_owned():
    assert [surface["route_family"] for surface in CONTRACTS["surfaces"]] == [
        "/api/v1/characters",
        "/api/v1/conversations + chat import",
    ]

    for surface in CONTRACTS["surfaces"]:
        assert surface["phase_f_batch"].startswith("F-C ")
        assert surface["traffic_owner"] == "Python"
        assert surface["rollback_target"] == "Python"
        assert surface["cutover_ready"] is False
        assert surface["rust_internal_helpers"]

    character_surface = CONTRACTS["surfaces"][0]
    assert character_surface["rust_public_router"] == (
        "GET /api/v1/characters, GET /api/v1/characters/{character_id}, and "
        "PATCH /api/v1/characters/{character_id}/memory-toggles "
        "in rust/crates/api-shell/src/public_api/mod.rs"
    )
    assert character_surface["gateway_surface"] == (
        "broad location /api/ -> DEFAULT_API_UPSTREAM; "
        "direct Rust sidecar has no nginx exception"
    )

    conversation_surface = CONTRACTS["surfaces"][1]
    assert conversation_surface["rust_public_router"] == (
        "GET /api/v1/conversations, GET /api/v1/conversations/{conversation_id}, "
        "GET /api/v1/conversations/{conversation_id}/messages, and "
        "GET /api/v1/conversations/{conversation_id}/branches "
        "in rust/crates/api-shell/src/public_api/mod.rs"
    )
    assert conversation_surface["gateway_surface"] == (
        "broad location /api/ -> DEFAULT_API_UPSTREAM; "
        "direct Rust sidecar has no nginx exception"
    )


def test_character_conversation_contracts_preserve_character_stop_lines():
    character_surface = CONTRACTS["surfaces"][0]

    assert character_surface["route_family"] == "/api/v1/characters"
    assert character_surface["python_routers"] == ["backend/app/routers/characters.py"]
    assert "/_internal/characters/read-contracts" in character_surface["rust_internal_helpers"]
    assert "/_internal/character-memory/toggles/apply" in character_surface["rust_internal_helpers"]
    assert "direct Rust sidecar GET plus memory-toggle PATCH registration" in character_surface["stop_line"]
    assert "production gateway traffic" in character_surface["stop_line"]
    assert "character CRUD create/update/delete writes beyond memory toggles" in character_surface["stop_line"]
    assert "memory write side effects" in character_surface["stop_line"]


def test_character_conversation_contracts_preserve_conversation_sse_stop_lines():
    conversation_surface = CONTRACTS["surfaces"][1]

    assert conversation_surface["route_family"] == "/api/v1/conversations + chat import"
    assert conversation_surface["python_routers"] == [
        "backend/app/routers/conversations.py",
        "backend/app/routers/chat_import.py",
    ]
    assert "/_internal/conversations/message-history/read-contracts" in conversation_surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/candidate-write/message-start" in conversation_surface[
        "rust_internal_helpers"
    ]
    assert "direct Rust sidecar conversation list/detail/messages/branches GET route registration" in conversation_surface[
        "parity_status"
    ]
    assert conversation_surface["db_write_owner"] == (
        "Python public route with narrow Rust candidate_write internals for approved chat write primitives"
    )
    assert "SSE event ownership" in conversation_surface["stop_line"]
    assert "message write/regeneration route ownership" in conversation_surface["stop_line"]


def test_character_conversation_contracts_remain_prep_not_public_cutover():
    assert CONTRACTS["non_claims"] == [
        "not public /api/v1/characters cutover",
        "not character CRUD create/update/delete or memory-write ownership transfer",
        "not public /api/v1/conversations or chat import cutover",
        "not conversation/message write/regeneration or SSE ownership transfer",
        "not broad public /api cutover",
        "not storage/artifact ownership handoff",
        "not Python retirement",
    ]
