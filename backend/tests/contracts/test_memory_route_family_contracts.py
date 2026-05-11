import json
from pathlib import Path


FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
CONTRACTS = json.loads((FIXTURES_DIR / "memory_route_family_contracts.json").read_text())


def test_memory_route_family_contracts_keep_f_d_surface_python_owned():
    assert [surface["route_family"] for surface in CONTRACTS["surfaces"]] == [
        "/api/v1/memory",
    ]

    surface = CONTRACTS["surfaces"][0]
    assert surface["phase_f_batch"].startswith("F-D ")
    assert surface["rust_public_router"] == ('GET /api/v1/memory/vectors/{character_id}, GET /api/v1/memory/vectors/{character_id}/page, GET /api/v1/memory/vectors/{character_id}/{vector_id}, GET /api/v1/memory/table-schemes, and GET /api/v1/memory/table-fill/schemes in rust/crates/api-shell/src/public_api/mod.rs')
    assert surface["gateway_surface"] == "broad location /api/ -> DEFAULT_API_UPSTREAM; direct Rust sidecar has no nginx exception"
    assert surface["traffic_owner"] == "Python"
    assert surface["rollback_target"] == "Python"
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
    assert "/_internal/memory/route-family/contracts" in surface["rust_internal_helpers"]
    assert "/_internal/memory-rebuild/control-plane/start-orchestration" in surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/memory/table-fill/error/scheme-not-found/materialize" in surface[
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
        "Python public route; Rust owns approved memory writeback and vectors-only rebuild internals only"
    )
    assert surface["job_emitter_owner"] == (
        "Python for public ingress and table_fill/all; Rust for approved vectors/writeback internals only"
    )
    assert "public /api/v1/memory production traffic" in surface["stop_line"]
    assert (
        "direct Rust sidecar vector list/page/detail, existing table-scheme list, and existing table-fill scheme list GET route registration"
        in surface["stop_line"]
    )
    assert "memory CRUD/table-scheme/table-fill write route ownership" in surface["stop_line"]
    assert "default table-scheme materialization/demotion" in surface["stop_line"]
    assert "default table-fill scheme creation/legacy block patching" in surface["stop_line"]
    assert "table_fill/all runtime" in surface["stop_line"]
    assert "writeback status/SSE/result-shaping follow-up" in surface["stop_line"]
    assert "scheduler ownership" in surface["stop_line"]


def test_memory_route_family_contracts_remain_prep_not_public_cutover():
    assert CONTRACTS["non_claims"] == [
        "not public /api/v1/memory cutover",
        "not memory CRUD/table-scheme/table-fill public route ownership transfer",
        "not table-scheme default materialization/demotion transfer",
        "not table-fill default scheme creation/legacy block patch transfer",
        "not table_fill/all memory rebuild runtime migration",
        "not writeback status/SSE/result-shaping follow-up transfer",
        "not scheduler ownership transfer",
        "not broad public /api cutover",
        "not storage/artifact ownership handoff",
        "not Python retirement",
    ]
