import json
from pathlib import Path


FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
CONTRACTS = json.loads((FIXTURES_DIR / "memory_route_family_contracts.json").read_text())


def test_memory_route_family_contracts_record_rust_owned_public_memory_without_python_mount():
    assert [surface["route_family"] for surface in CONTRACTS["surfaces"]] == [
        "/api/v1/memory",
    ]

    surface = CONTRACTS["surfaces"][0]
    assert "Python memory FastAPI mount retired" in surface["phase_f_batch"]
    assert surface["rust_public_router"] == 'GET/DELETE /api/v1/memory/vectors/{character_id}, GET /api/v1/memory/vectors/{character_id}/page, GET /api/v1/memory/vectors/{character_id}/{vector_id}, GET/POST /api/v1/memory/table-schemes, PATCH/DELETE /api/v1/memory/table-schemes/{scheme_id}, POST /api/v1/memory/table-schemes/{scheme_id}/duplicate, POST /api/v1/memory/table-fill/generate, POST /api/v1/memory/table-fill/apply, GET/POST /api/v1/memory/table-fill/schemes, PATCH/DELETE /api/v1/memory/table-fill/schemes/{scheme_id}, POST /api/v1/memory/table-fill/schemes/{scheme_id}/duplicate, POST /api/v1/memory/table-fill/schemes/{scheme_id}/blocks, PATCH/DELETE /api/v1/memory/table-fill/schemes/blocks/{block_id}, POST /api/v1/memory/table-fill/schemes/{scheme_id}/blocks/reorder, GET/PUT /api/v1/memory/table-fill/auto-config/{character_id}, GET /api/v1/memory/rebuild/{character_id}/estimate, POST /api/v1/memory/rebuild/{character_id}, GET /api/v1/memory/rebuild/{character_id}/active, GET /api/v1/memory/rebuild/{character_id}/status/{job_id}, POST /api/v1/memory/rebuild/{character_id}/cancel/{job_id}, GET /api/v1/memory/writeback-status/{message_id}, GET /api/v1/memory/writeback-progress/{message_id}, GET /api/v1/memory/{character_id}/writeback-status/{message_id}, GET /api/v1/memory/health/{character_id}, GET /api/v1/memory/audit-log/{character_id}, GET /api/v1/memory/visibility/{character_id}, PATCH /api/v1/memory/visibility/{character_id}/{table_name}, GET /api/v1/memory/{table_name}/{character_id}/search, GET/POST/PATCH/DELETE /api/v1/memory/{table_name}/{id}, and POST /api/v1/memory/{table_name}/{id}/ai-update in rust/crates/api-shell/src/public_api/mod.rs'
    assert surface["gateway_surface"] == 'GET/DELETE/OPTIONS /api/v1/memory/vectors/{character_id}, GET/OPTIONS /api/v1/memory/vectors/{character_id}/page, GET/OPTIONS /api/v1/memory/vectors/{character_id}/{vector_id}, GET/POST/OPTIONS /api/v1/memory/table-schemes, PATCH/DELETE/OPTIONS /api/v1/memory/table-schemes/{scheme_id}, POST/OPTIONS /api/v1/memory/table-schemes/{scheme_id}/duplicate, POST/OPTIONS /api/v1/memory/table-fill/generate, POST/OPTIONS /api/v1/memory/table-fill/apply, GET/POST/OPTIONS /api/v1/memory/table-fill/schemes, PATCH/DELETE/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}, POST/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}/duplicate, POST/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}/blocks, PATCH/DELETE/OPTIONS /api/v1/memory/table-fill/schemes/blocks/{block_id}, POST/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}/blocks/reorder, GET/PUT/OPTIONS /api/v1/memory/table-fill/auto-config/{character_id}, GET/OPTIONS /api/v1/memory/rebuild/{character_id}/estimate, POST/OPTIONS /api/v1/memory/rebuild/{character_id}, GET/OPTIONS /api/v1/memory/rebuild/{character_id}/active, GET/OPTIONS /api/v1/memory/rebuild/{character_id}/status/{job_id}, POST/OPTIONS /api/v1/memory/rebuild/{character_id}/cancel/{job_id}, GET/OPTIONS /api/v1/memory/writeback-status/{message_id}, GET/OPTIONS /api/v1/memory/writeback-progress/{message_id}, GET/OPTIONS /api/v1/memory/{character_id}/writeback-status/{message_id}, GET/OPTIONS /api/v1/memory/health/{character_id}, GET/OPTIONS /api/v1/memory/audit-log/{character_id}, GET/OPTIONS /api/v1/memory/visibility/{character_id}, PATCH/OPTIONS /api/v1/memory/visibility/{character_id}/{table_name}, GET/OPTIONS /api/v1/memory/{table_name}/{character_id}/search, GET/POST/PATCH/DELETE/OPTIONS /api/v1/memory/{table_name}/{id}, and POST/OPTIONS /api/v1/memory/{table_name}/{id}/ai-update -> RUST_API_UPSTREAM exact/regex exceptions; no mounted Python memory rollback target remains. Non-allowed-method fallback stays DEFAULT_API_UPSTREAM only for broad /api safety, not as memory rollback. vector-clear DELETE, table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes, auto-fill config GET/PUT, memory rebuild estimate/start/active/status/cancel control-plane routes, writeback status polling and writeback-progress SSE routes, health/audit/visibility support routes, and memory record CRUD/search/AI-update are Rust-owned among memory public routes; auto_fill_if_due, table_fill/all worker runtime execution, writeback finalize/result shaping, scheduler/worker handoff, and broad location /api/ remain Python-owned/nonclaims'
    assert surface["traffic_owner"].startswith("Rust-owned route-family")
    assert "no mounted Python memory rollback target" in surface["traffic_owner"]
    assert surface["rollback_target"].startswith("No mounted Python memory rollback target")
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

    assert surface["db_write_owner"].startswith("Rust public memory handlers own")
    assert "not a mounted public memory rollback target" in surface["db_write_owner"]
    assert surface["job_emitter_owner"].startswith("hybrid runtime residual")
    assert "Memory public route-family Python rollback dependency is retired" in surface["stop_line"]
    assert (
        "vector list/page/detail, table-scheme list/create/update/delete/duplicate/default materialization, table-fill generate/apply prompt/context loading, parser/application response shaping, token ledger best effort, audit rows, best-effort structured-memory embedding side effects, table-fill scheme list/create/update/delete/duplicate plus block create/update/delete/reorder for custom schemes, auto-fill config GET/PUT row read/upsert, memory rebuild estimate/start/active/status/cancel control-plane routes with vectors-only Rust runtime start gate, writeback status polling Redis snapshot reads and writeback-progress SSE Redis snapshot/PubSub streaming, health/audit/visibility support reads/upsert plus health rebuild_clear audit emission, memory record CRUD/search/AI-update with Rust-side stale embedding NULL clearing for vectorized table mutations, and exact vector-clear DELETE"
        in surface["stop_line"]
    )
    assert "memory record CRUD/search/AI-update" in surface["stop_line"]
    assert "table-fill generate/apply" in surface["stop_line"]
    assert "auto_fill_if_due orchestration" in surface["stop_line"]
    assert "vector-clear ownership covers chat_memory_vectors delete" in surface["stop_line"]
    assert "embedding lock reset ownership" in surface["stop_line"]
    assert "memory audit log write only for DELETE" in surface["stop_line"]
    assert "default table-fill scheme creation/legacy block patching" in surface["stop_line"]
    assert "table_fill/all worker runtime execution" in surface["stop_line"]
    assert "writeback finalize/result shaping follow-up" in surface["stop_line"]
    assert "scheduler/worker ownership" in surface["stop_line"]


def test_memory_route_family_contracts_preserve_runtime_nonclaims_after_public_mount_retirement():
    assert CONTRACTS["non_claims"] == ["not auto_fill_if_due orchestration transfer", "not table_fill/all memory rebuild worker/start compatibility migration", "not table-fill default scheme creation/legacy block patch transfer", "not table_fill/all memory rebuild runtime migration", "not writeback finalize/result shaping transfer", "not scheduler/worker ownership transfer", "not broad public /api cutover", "not storage/artifact ownership handoff", "not approval/review closure", "not Python retirement"]
