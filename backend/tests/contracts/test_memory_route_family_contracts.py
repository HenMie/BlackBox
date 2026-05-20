import json
from pathlib import Path


FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
CONTRACTS = json.loads((FIXTURES_DIR / "memory_route_family_contracts.json").read_text())


def test_memory_route_family_contracts_keep_f_d_hybrid_below_full_cutover():
    assert [surface["route_family"] for surface in CONTRACTS["surfaces"]] == [
        "/api/v1/memory",
    ]

    surface = CONTRACTS["surfaces"][0]
    assert surface["phase_f_batch"].startswith("F-D ")
    assert surface["rust_public_router"] == ('GET/DELETE /api/v1/memory/vectors/{character_id}, GET /api/v1/memory/vectors/{character_id}/page, GET /api/v1/memory/vectors/{character_id}/{vector_id}, GET /api/v1/memory/table-schemes, and GET /api/v1/memory/table-fill/schemes in rust/crates/api-shell/src/public_api/mod.rs')
    assert surface["gateway_surface"] == (
        "GET/DELETE/OPTIONS /api/v1/memory/vectors/{character_id}, "
        "GET/OPTIONS /api/v1/memory/vectors/{character_id}/page, "
        "GET/OPTIONS /api/v1/memory/vectors/{character_id}/{vector_id}, "
        "GET/OPTIONS /api/v1/memory/table-schemes, and "
        "GET/OPTIONS /api/v1/memory/table-fill/schemes -> RUST_API_UPSTREAM "
        "exact/regex exceptions with non-GET/OPTIONS fallback to DEFAULT_API_UPSTREAM; "
        "only vector-clear DELETE is Rust-owned among memory writes; "
        "memory CRUD/table-scheme/table-fill/rebuild/status/runtime and broad location /api/ "
        "remain DEFAULT_API_UPSTREAM"
    )
    assert surface["traffic_owner"] == (
        "hybrid (memory vector/table-scheme/table-fill-scheme GET/OPTIONS reads plus exact "
        "vector-clear DELETE -> Rust; other memory writes/rebuild/status/runtime stay Python)"
    )
    assert surface["rollback_target"] == (
        "Python via removing the memory vector GET/DELETE/OPTIONS and read-only GET/OPTIONS nginx exceptions"
    )
    assert surface["cutover_ready"] is False


def test_memory_route_family_contracts_preserve_helper_sources_and_internal_routes():
    surface = CONTRACTS["surfaces"][0]

    assert "backend/tests/fixtures/rust_parity/memory_retrieve_contracts.json" in surface[
        "rust_contract_sources"
    ]
    assert "rust/crates/memory-rag/src/lib.rs" in surface["rust_contract_sources"]
    assert "rust/crates/api-shell/src/runtime_domain_ownership.rs" in surface[
        "rust_contract_sources"
    ]
    assert "rust/crates/api-shell/src/public_api/memory.rs" in surface[
        "rust_contract_sources"
    ]
    assert "rust/crates/api-shell/src/public_api/mod.rs" in surface[
        "rust_contract_sources"
    ]
    assert "rust/crates/api-shell/src/memory_table_fill_auto_config_preflight.rs" in surface[
        "rust_contract_sources"
    ]
    assert "rust/crates/api-shell/src/memory_vector_clear_preflight.rs" in surface[
        "rust_contract_sources"
    ]
    assert "/_internal/memory/route-family/contracts" in surface["rust_internal_helpers"]
    assert "/_internal/memory-rebuild/control-plane/start-orchestration" in surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/memory/table-fill/error/scheme-not-found/materialize" in surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/memory/table-fill/auto-config/upsert-boundary/preflight" in surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/memory/vectors/clear-boundary/preflight" in surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/memory/table-schemes/delete-boundary/preflight" in surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/memory/table-schemes/duplicate-boundary/preflight" in surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/candidate-write/memory-rebuild-runtime/start" in surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/candidate-write/memory-writeback-execute" in surface[
        "rust_internal_helpers"
    ]


def test_memory_route_family_contracts_preserve_stop_lines():
    surface = CONTRACTS["surfaces"][0]

    assert surface["db_write_owner"] == (
        "hybrid (Rust exact DELETE /api/v1/memory/vectors/{character_id} vector-clear handler; "
        "Python rollback/direct-service owner for clear_character_vectors and all other public memory writes; "
        "Rust read-only vector/table-scheme/table-fill-scheme responses plus approved memory writeback "
        "and vectors-only rebuild internals)"
    )
    assert surface["job_emitter_owner"] == (
        "Python for public ingress, rebuild/status, and table_fill/all; Rust for approved vectors/writeback internals only"
    )
    assert "Memory hybrid routes" in surface["stop_line"]
    assert (
        "vector list/page/detail, table-scheme list, table-fill scheme list, and exact vector-clear DELETE"
        in surface["stop_line"]
    )
    assert "memory CRUD/table-scheme/table-fill write route ownership" in surface["stop_line"]
    assert "auto-fill config PUT ownership" in surface["stop_line"]
    assert "auto_fill_if_due orchestration" in surface["stop_line"]
    assert "vector-clear ownership covers chat_memory_vectors delete" in surface["stop_line"]
    assert "embedding lock reset ownership" in surface["stop_line"]
    assert "memory audit log write only for DELETE" in surface["stop_line"]
    assert "default table-scheme materialization/demotion" in surface["stop_line"]
    assert "default table-fill scheme creation/legacy block patching" in surface["stop_line"]
    assert "table_fill/all runtime" in surface["stop_line"]
    assert "writeback status/SSE/result-shaping follow-up" in surface["stop_line"]
    assert "scheduler ownership" in surface["stop_line"]


def test_memory_route_family_contracts_remain_read_hybrid_not_full_cutover():
    assert CONTRACTS["non_claims"] == [
        "not full public /api/v1/memory route-family cutover",
        "not memory CRUD/table-scheme/table-fill public route ownership transfer beyond vector-clear DELETE",
        "not table-scheme default materialization/demotion transfer",
        "not table-fill default scheme creation/legacy block patch transfer",
        "not table_fill/all memory rebuild runtime migration",
        "not writeback status/SSE/result-shaping follow-up transfer",
        "not scheduler ownership transfer",
        "not broad public /api cutover",
        "not storage/artifact ownership handoff",
        "not Python retirement",
    ]
