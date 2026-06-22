#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CONTRACTS_RS = REPO_ROOT / "rust/crates/api-shell/src/memory_route_family_contracts.rs"
CONTRACT_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/memory_route_family_contracts.json"
)
APP_RS = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
LIB_RS = REPO_ROOT / "rust/crates/api-shell/src/lib.rs"
RUST_PUBLIC_API_MOD = REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
MEMORY_PUBLIC_API_RS = REPO_ROOT / "rust/crates/api-shell/src/public_api/memory.rs"
NGINX_CONF = REPO_ROOT / "nginx.conf"
PYTHON_MAIN = REPO_ROOT / "backend/app/main.py"
MEMORY_ROUTER = REPO_ROOT / "backend/app/routers/memory.py"
MEMORY_RETRIEVE_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/memory_retrieve_contracts.json"
)
MEMORY_TABLE_FILL_HTTP_ERROR_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/memory_table_fill_http_error_contracts.json"
)
RUNTIME_DOMAIN_OWNERSHIP = REPO_ROOT / "rust/crates/api-shell/src/runtime_domain_ownership.rs"
RUNTIME_JOB_QUEUE_CONTRACTS = REPO_ROOT / "rust/crates/api-shell/src/runtime_job_queue_contracts.rs"
MEMORY_REBUILD_CONTRACT_CATALOG = (
    REPO_ROOT / "rust/crates/api-shell/src/async_job_memory_rebuild_contract_catalog.rs"
)
MEMORY_TABLE_FILL_SCHEME_PREFLIGHT = (
    REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_scheme_preflight.rs"
)
MEMORY_TABLE_FILL_AUTO_CONFIG_PREFLIGHT = (
    REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_auto_config_preflight.rs"
)
MEMORY_TABLE_SCHEME_PREFLIGHT = (
    REPO_ROOT / "rust/crates/api-shell/src/memory_table_scheme_preflight.rs"
)
MEMORY_VECTOR_CLEAR_PREFLIGHT = (
    REPO_ROOT / "rust/crates/api-shell/src/memory_vector_clear_preflight.rs"
)
MEMORY_RAG = REPO_ROOT / "rust/crates/memory-rag/src/lib.rs"
RUNTIME_KERNEL_TESTS = REPO_ROOT / "rust/crates/runtime-kernel/tests/memory_retrieve_contracts.rs"
RUST_CANDIDATE_WRITE = REPO_ROOT / "backend/app/services/rust_candidate_write.py"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PUBLIC_ROUTE_FAMILY_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
PHASE_D_RUNTIME_PREP = (
    REPO_ROOT / "docs/backend-rust/phase-d-memory-rebuild-table-fill-all-runtime-prep-20260412.md"
)
PHASE_C_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
)
MEMORY_ROUTE_FAMILY_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/memory-route-family-current/summary.json"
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
        / f"backend-rust-memory-route-family-contract-truth-{now_utc_compact()}"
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


def audit_contract_fixture(fixture: dict[str, Any]) -> dict[str, bool]:
    surfaces = fixture.get("surfaces", [])
    memory = surfaces[0] if surfaces else {}
    return {
        "fixture_lists_exact_memory_route_family": [
            surface.get("route_family") for surface in surfaces
        ]
        == ["/api/v1/memory"],
        "fixture_keeps_memory_public_route_family_retired_without_python_mount": all(
            "Python memory FastAPI mount retired" in surface.get("phase_f_batch", "")
            and surface.get("rust_public_router") == "GET/DELETE /api/v1/memory/vectors/{character_id}, GET /api/v1/memory/vectors/{character_id}/page, GET /api/v1/memory/vectors/{character_id}/{vector_id}, GET/POST /api/v1/memory/table-schemes, PATCH/DELETE /api/v1/memory/table-schemes/{scheme_id}, POST /api/v1/memory/table-schemes/{scheme_id}/duplicate, POST /api/v1/memory/table-fill/generate, POST /api/v1/memory/table-fill/apply, GET/POST /api/v1/memory/table-fill/schemes, PATCH/DELETE /api/v1/memory/table-fill/schemes/{scheme_id}, POST /api/v1/memory/table-fill/schemes/{scheme_id}/duplicate, POST /api/v1/memory/table-fill/schemes/{scheme_id}/blocks, PATCH/DELETE /api/v1/memory/table-fill/schemes/blocks/{block_id}, POST /api/v1/memory/table-fill/schemes/{scheme_id}/blocks/reorder, GET/PUT /api/v1/memory/table-fill/auto-config/{character_id}, GET /api/v1/memory/rebuild/{character_id}/estimate, POST /api/v1/memory/rebuild/{character_id}, GET /api/v1/memory/rebuild/{character_id}/active, GET /api/v1/memory/rebuild/{character_id}/status/{job_id}, POST /api/v1/memory/rebuild/{character_id}/cancel/{job_id}, GET /api/v1/memory/writeback-status/{message_id}, GET /api/v1/memory/writeback-progress/{message_id}, GET /api/v1/memory/{character_id}/writeback-status/{message_id}, GET /api/v1/memory/health/{character_id}, GET /api/v1/memory/audit-log/{character_id}, GET /api/v1/memory/visibility/{character_id}, PATCH /api/v1/memory/visibility/{character_id}/{table_name}, GET /api/v1/memory/{table_name}/{character_id}/search, GET/POST/PATCH/DELETE /api/v1/memory/{table_name}/{id}, and POST /api/v1/memory/{table_name}/{id}/ai-update in rust/crates/api-shell/src/public_api/mod.rs"
            and "no mounted Python memory rollback target" in surface.get("gateway_surface", "")
            and surface.get("traffic_owner", "").startswith("Rust-owned route-family")
            and "no mounted Python memory rollback target" in surface.get("traffic_owner", "")
            and surface.get("rollback_target", "").startswith("No mounted Python memory rollback target")
            and surface.get("cutover_ready") is False
            and surface.get("rust_contract_sources")
            and surface.get("rust_internal_helpers")
            for surface in surfaces
        ),
        "fixture_records_memory_gateway_exceptions_with_narrow_vector_clear_transfer": _has_all(
            json.dumps(memory, sort_keys=True),
            "rust/crates/api-shell/src/public_api/memory.rs",
            "rust/crates/api-shell/src/public_api/mod.rs",
            "memory GET/OPTIONS gateway exceptions",
            "Rust public vector-clear DELETE handler",
            "Python memory.py is compatibility/service code only and is not mounted",
            "auto_fill_if_due orchestration, table_fill/all worker runtime execution, writeback finalize/result shaping, scheduler/worker handoff, and Python retirement remain nonclaims",
        )
        and memory.get("rust_public_router") == "GET/DELETE /api/v1/memory/vectors/{character_id}, GET /api/v1/memory/vectors/{character_id}/page, GET /api/v1/memory/vectors/{character_id}/{vector_id}, GET/POST /api/v1/memory/table-schemes, PATCH/DELETE /api/v1/memory/table-schemes/{scheme_id}, POST /api/v1/memory/table-schemes/{scheme_id}/duplicate, POST /api/v1/memory/table-fill/generate, POST /api/v1/memory/table-fill/apply, GET/POST /api/v1/memory/table-fill/schemes, PATCH/DELETE /api/v1/memory/table-fill/schemes/{scheme_id}, POST /api/v1/memory/table-fill/schemes/{scheme_id}/duplicate, POST /api/v1/memory/table-fill/schemes/{scheme_id}/blocks, PATCH/DELETE /api/v1/memory/table-fill/schemes/blocks/{block_id}, POST /api/v1/memory/table-fill/schemes/{scheme_id}/blocks/reorder, GET/PUT /api/v1/memory/table-fill/auto-config/{character_id}, GET /api/v1/memory/rebuild/{character_id}/estimate, POST /api/v1/memory/rebuild/{character_id}, GET /api/v1/memory/rebuild/{character_id}/active, GET /api/v1/memory/rebuild/{character_id}/status/{job_id}, POST /api/v1/memory/rebuild/{character_id}/cancel/{job_id}, GET /api/v1/memory/writeback-status/{message_id}, GET /api/v1/memory/writeback-progress/{message_id}, GET /api/v1/memory/{character_id}/writeback-status/{message_id}, GET /api/v1/memory/health/{character_id}, GET /api/v1/memory/audit-log/{character_id}, GET /api/v1/memory/visibility/{character_id}, PATCH /api/v1/memory/visibility/{character_id}/{table_name}, GET /api/v1/memory/{table_name}/{character_id}/search, GET/POST/PATCH/DELETE /api/v1/memory/{table_name}/{id}, and POST /api/v1/memory/{table_name}/{id}/ai-update in rust/crates/api-shell/src/public_api/mod.rs"
        and "no mounted Python memory rollback target" in memory.get("gateway_surface", "")
        and memory.get("traffic_owner", "").startswith("Rust-owned route-family"),
        "fixture_preserves_memory_route_family_stop_line": _has_all(
            memory.get("stop_line", ""),
            "Memory public route-family Python rollback dependency is retired",
            "vector-clear ownership covers chat_memory_vectors delete",
            "memory audit log write only for DELETE",
            "Rust-owned public memory routes remain limited",
            "table-scheme list/create/update/delete/duplicate/default materialization",
            "auto_fill_if_due orchestration",
            "default table-fill scheme creation/legacy block patching",
            "table_fill/all worker runtime execution",
            "writeback finalize/result shaping follow-up",
            "scheduler/worker ownership",
            "broad /api",
            "Rollback requires a reviewed memory route remount",
            "Python retirement",
        ),
        "fixture_keeps_non_claims_explicit": fixture.get("non_claims")
        == [
            "not auto_fill_if_due orchestration transfer",
            "not table_fill/all memory rebuild worker/start compatibility migration",
            "not table-fill default scheme creation/legacy block patch transfer",
            "not table_fill/all memory rebuild runtime migration",
            "not writeback finalize/result shaping transfer",
            "not scheduler/worker ownership transfer",
            "not broad public /api cutover",
            "not storage/artifact ownership handoff",
            "not approval/review closure",
            "not Python retirement",
        ],
    }


def audit_rust_contract_surface(*, contracts_rs: str, app_rs: str, lib_rs: str) -> dict[str, bool]:
    return {
        "rust_contract_module_matches_fixture_and_stop_lines": _has_all(
            contracts_rs,
            "pub struct MemoryRouteFamilySurfaceContract",
            "pub struct MemoryRouteFamilyContracts",
            "pub fn memory_route_family_contracts() -> MemoryRouteFamilyContracts",
            "memory_route_family_contracts_match_shared_truth_source",
            "memory_route_family_contracts_record_rust_owned_public_memory_without_python_mount",
            "memory_route_family_contracts_anchor_existing_memory_helper_truth",
            "rust/crates/api-shell/src/memory_table_fill_scheme_preflight.rs",
            "rust/crates/api-shell/src/memory_table_fill_auto_config_preflight.rs",
            "rust/crates/api-shell/src/memory_table_scheme_preflight.rs",
            "rust/crates/api-shell/src/memory_vector_clear_preflight.rs",
            "/_internal/memory/table-fill/schemes/create-boundary/preflight",
            "/_internal/memory/table-fill/schemes/update-boundary/preflight",
            "/_internal/memory/table-fill/schemes/blocks/create-boundary/preflight",
            "/_internal/memory/table-fill/schemes/blocks/update-boundary/preflight",
            "/_internal/memory/table-fill/schemes/blocks/delete-boundary/preflight",
            "/_internal/memory/table-fill/schemes/blocks/reorder-boundary/preflight",
            "/_internal/memory/table-fill/auto-config/upsert-boundary/preflight",
            "/_internal/memory/vectors/clear-boundary/preflight",
            "/_internal/memory/table-schemes/create-boundary/preflight",
            "/_internal/memory/table-schemes/update-boundary/preflight",
            "not table_fill/all memory rebuild runtime migration",
            "rust/crates/api-shell/src/public_api/memory.rs",
            "rust/crates/api-shell/src/public_api/mod.rs",
            "Memory public route-family Python rollback dependency is retired",
            "auto_fill_if_due orchestration",
            "not table-fill default scheme creation/legacy block patch transfer",
        ),
        "rust_parity_payload_and_endpoint_expose_contracts": _has_all(
            app_rs,
            "pub memory_route_family_contracts: MemoryRouteFamilyContracts",
            "memory_route_family_contracts: memory_route_family_contracts()",
            '"/_internal/memory/route-family/contracts"',
            "memory_route_family_contracts_materialize",
            "router_serves_internal_memory_route_family_contracts",
        )
        and _has_all(
            lib_rs,
            "pub mod memory_route_family_contracts;",
            "MemoryRouteFamilyContracts",
            "MemoryRouteFamilySurfaceContract",
            "memory_route_family_contracts",
            "pub mod memory_table_fill_scheme_preflight;",
            "pub mod memory_table_fill_auto_config_preflight;",
            "pub mod memory_table_scheme_preflight;",
            "pub mod memory_vector_clear_preflight;",
            "MemoryVectorClearPreflightRequest",
            "preflight_memory_vector_clear",
            "MemoryTableSchemeCreatePreflightRequest",
            "preflight_memory_table_scheme_create",
            "MemoryTableSchemeUpdatePreflightRequest",
            "preflight_memory_table_scheme_update",
            "MemoryTableSchemeDeletePreflightRequest",
            "preflight_memory_table_scheme_delete",
            "MemoryTableSchemeDuplicatePreflightRequest",
            "preflight_memory_table_scheme_duplicate",
            "MemoryTableFillSchemeCreatePreflightRequest",
            "preflight_memory_table_fill_scheme_create",
            "MemoryTableFillSchemeBlockCreatePreflightRequest",
            "preflight_memory_table_fill_scheme_block_create",
            "MemoryTableFillAutoConfigUpsertPreflightRequest",
            "preflight_memory_table_fill_auto_config_upsert",
        )
        and _has_all(
            app_rs,
            "MEMORY_TABLE_FILL_AUTO_CONFIG_UPSERT_PREFLIGHT_ROUTE",
            "memory_table_fill_auto_config_upsert_boundary_preflight",
            "map_memory_table_fill_auto_config_preflight_error",
            "router_serves_internal_memory_table_fill_auto_config_upsert_preflight_without_db_pool",
            "MEMORY_VECTOR_CLEAR_PREFLIGHT_ROUTE",
            "memory_vector_clear_boundary_preflight",
            "map_memory_vector_clear_preflight_error",
            "MEMORY_TABLE_SCHEME_CREATE_PREFLIGHT_ROUTE",
            "memory_table_scheme_create_boundary_preflight",
            "MEMORY_TABLE_SCHEME_UPDATE_PREFLIGHT_ROUTE",
            "memory_table_scheme_update_boundary_preflight",
            "MEMORY_TABLE_SCHEME_DELETE_PREFLIGHT_ROUTE",
            "memory_table_scheme_delete_boundary_preflight",
            "MEMORY_TABLE_SCHEME_DUPLICATE_PREFLIGHT_ROUTE",
            "memory_table_scheme_duplicate_boundary_preflight",
            "map_memory_table_scheme_preflight_error",
        ),
    }


def audit_memory_public_hybrid_gateway(
    *,
    memory_public_api_rs: str,
    rust_public_api_mod: str,
    nginx_conf: str,
) -> dict[str, bool]:
    allowed_memory_public_methods = (
        rust_public_api_mod.count("post(memory::") == 12
        and "post(memory::create_table_scheme)" in rust_public_api_mod
        and "post(memory::duplicate_table_scheme)" in rust_public_api_mod
        and "post(memory::generate_table_fill)" in rust_public_api_mod
        and "post(memory::apply_table_fill)" in rust_public_api_mod
        and "post(memory::create_table_fill_scheme)" in rust_public_api_mod
        and "post(memory::duplicate_table_fill_scheme)" in rust_public_api_mod
        and "post(memory::create_table_fill_scheme_block)" in rust_public_api_mod
        and "post(memory::reorder_table_fill_scheme_blocks)" in rust_public_api_mod
        and "post(memory::start_rebuild)" in rust_public_api_mod
        and "post(memory::cancel_rebuild)" in rust_public_api_mod
        and "post(memory::create_memory_record)" in rust_public_api_mod
        and "post(memory::ai_update_memory_record)" in rust_public_api_mod
        and rust_public_api_mod.count("patch(memory::") == 5
        and "patch(memory::update_table_scheme)" in rust_public_api_mod
        and "patch(memory::update_table_fill_scheme)" in rust_public_api_mod
        and "patch(memory::update_table_fill_scheme_block)" in rust_public_api_mod
        and "patch(memory::update_visibility_config)" in rust_public_api_mod
        and "patch(memory::update_memory_record)" in rust_public_api_mod
        and rust_public_api_mod.count("delete(memory::") == 5
        and "delete(memory::clear_vectors)" in rust_public_api_mod
        and "delete(memory::delete_table_scheme)" in rust_public_api_mod
        and "delete(memory::delete_table_fill_scheme)" in rust_public_api_mod
        and "delete(memory::delete_table_fill_scheme_block)" in rust_public_api_mod
        and "delete(memory::delete_memory_record)" in rust_public_api_mod
    )
    return {
        "rust_memory_vector_public_handlers_are_gateway_routed_and_guarded": _has_all(
            memory_public_api_rs,
            "pub struct VectorRecordResponse",
            "pub struct VectorPaginatedResponse",
            "pub async fn list_vectors(",
            "pub async fn list_vectors_page(",
            "pub async fn clear_vectors(",
            "response_from_vector_row",
            "vector_clear_delete_query",
            "vector_clear_structured_embedding_queries",
            "vector_clear_embedding_lock_reset_query",
            "vector_clear_audit_insert_query",
            "memory_vector_public_handler_prep_matches_python_response_shape",
            "memory_vector_public_handler_prep_names_read_only_query_shape",
            "memory_vector_clear_public_handler_matches_python_side_effect_shape",
            "list_memory_vectors_valid_request_reaches_db_pool_boundary",
            "list_memory_vectors_page_valid_request_reaches_db_pool_boundary",
            "get_memory_vector_detail_valid_request_reaches_db_pool_boundary",
            "clear_memory_vectors_valid_request_reaches_db_pool_boundary",
        )
        and _has_all(
            rust_public_api_mod,
            "pub mod memory;",
            '"/api/v1/memory/vectors/{character_id}"',
            "get(memory::list_vectors).delete(memory::clear_vectors)",
            '"/api/v1/memory/vectors/{character_id}/page"',
            "get(memory::list_vectors_page)",
            '"/api/v1/memory/vectors/{character_id}/{vector_id}"',
            "get(memory::get_vector_detail)",
        )
        and "delete(memory::clear_vectors)" in rust_public_api_mod
        and allowed_memory_public_methods
        and _has_all(
            nginx_conf,
            "location ~ \"^/api/v1/memory/vectors/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/memory/vectors/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/page$\" {",
            "location ~ \"^/api/v1/memory/vectors/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|DELETE|OPTIONS)$) {",
            "if ($request_method !~ ^(GET|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        ),
        "rust_memory_table_scheme_crud_gateway_route_is_materializing_and_guarded": _has_all(
            memory_public_api_rs,
            "pub struct TableSchemeResponse",
            "pub async fn list_table_schemes(",
            "pub async fn create_table_scheme(",
            "pub async fn update_table_scheme(",
            "pub async fn delete_table_scheme(",
            "pub async fn duplicate_table_scheme(",
            "ensure_default_table_scheme",
            "response_from_table_scheme_row",
            "table_scheme_public_handler_prep_matches_python_response_shape",
            "table_scheme_public_handler_covers_default_materialization_and_crud_query_shape",
            "list_table_schemes_valid_request_reaches_db_pool_boundary",
            "Failed to list table schemes",
            "Cannot edit system table scheme",
            "Cannot delete system table scheme",
            "INSERT INTO table_schemes",
            "UPDATE table_schemes SET is_system = FALSE",
            "DELETE FROM table_schemes",
        )
        and _has_all(
            rust_public_api_mod,
            "pub mod memory;",
            '"/api/v1/memory/table-schemes"',
            "get(memory::list_table_schemes).post(memory::create_table_scheme)",
            '"/api/v1/memory/table-schemes/{scheme_id}"',
            "patch(memory::update_table_scheme).delete(memory::delete_table_scheme)",
            '"/api/v1/memory/table-schemes/{scheme_id}/duplicate"',
            "post(memory::duplicate_table_scheme)",
        )
        and allowed_memory_public_methods
        and _has_all(
            nginx_conf,
            "location = /api/v1/memory/table-schemes {",
            "location ~ \"^/api/v1/memory/table-schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/memory/table-schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/duplicate$\" {",
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
            "if ($request_method !~ ^(PATCH|DELETE|OPTIONS)$) {",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        ),
        "rust_memory_table_fill_scheme_write_gateway_routes_are_custom_only_and_guarded": _has_all(
            memory_public_api_rs,
            "pub struct TableFillSchemeResponse",
            "pub struct TableFillSchemeBlockResponse",
            "pub async fn list_table_fill_schemes(",
            "pub async fn create_table_fill_scheme(",
            "pub async fn update_table_fill_scheme(",
            "pub async fn delete_table_fill_scheme(",
            "pub async fn duplicate_table_fill_scheme(",
            "pub async fn create_table_fill_scheme_block(",
            "pub async fn update_table_fill_scheme_block(",
            "pub async fn delete_table_fill_scheme_block(",
            "pub async fn reorder_table_fill_scheme_blocks(",
            "table_fill_schemes_query",
            "response_from_table_fill_scheme_row",
            "table_fill_scheme_public_handler_prep_matches_python_response_shape",
            "table_fill_scheme_public_write_queries_match_python_tables",
            "table_fill_scheme_block_write_handlers_validate_then_reach_db_pool_boundary",
            "Cannot modify default scheme",
            "INSERT INTO table_fill_schemes",
            "UPDATE table_fill_schemes SET",
            "DELETE FROM table_fill_scheme_blocks",
        )
        and "ensure_default_fill_scheme" not in memory_public_api_rs
        and "_patch_legacy_default_scheme_blocks" not in memory_public_api_rs
        and "DEFAULT_TABLE_FILL_BLOCKS" not in memory_public_api_rs
        and _has_all(
            rust_public_api_mod,
            "pub mod memory;",
            '"/api/v1/memory/table-fill/schemes"',
            "get(memory::list_table_fill_schemes).post(memory::create_table_fill_scheme)",
            '"/api/v1/memory/table-fill/schemes/{scheme_id}"',
            "patch(memory::update_table_fill_scheme).delete(memory::delete_table_fill_scheme)",
            '"/api/v1/memory/table-fill/schemes/{scheme_id}/duplicate"',
            "post(memory::duplicate_table_fill_scheme)",
            '"/api/v1/memory/table-fill/schemes/{scheme_id}/blocks"',
            "post(memory::create_table_fill_scheme_block)",
            '"/api/v1/memory/table-fill/schemes/blocks/{block_id}"',
            "patch(memory::update_table_fill_scheme_block)",
            "delete(memory::delete_table_fill_scheme_block)",
            '"/api/v1/memory/table-fill/schemes/{scheme_id}/blocks/reorder"',
            "post(memory::reorder_table_fill_scheme_blocks)",
        )
        and allowed_memory_public_methods
        and _has_all(
            nginx_conf,
            "location = /api/v1/memory/table-fill/schemes {",
            'location ~ "^/api/v1/memory/table-fill/schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$" {',
            'location ~ "^/api/v1/memory/table-fill/schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/duplicate$" {',
            'location ~ "^/api/v1/memory/table-fill/schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks$" {',
            'location ~ "^/api/v1/memory/table-fill/schemes/blocks/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$" {',
            'location ~ "^/api/v1/memory/table-fill/schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks/reorder$" {',
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
            "if ($request_method !~ ^(PATCH|DELETE|OPTIONS)$) {",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        ),
        "rust_memory_table_fill_auto_config_get_put_is_gateway_routed_and_guarded": _has_all(
            memory_public_api_rs,
            "pub struct AutoFillConfigResponse",
            "pub struct AutoFillConfigUpsertRequest",
            "pub struct TableAutoFillConfig",
            "pub async fn get_auto_fill_config(",
            "pub async fn upsert_auto_fill_config(",
            "auto_fill_config_query",
            "auto_fill_config_upsert_query",
            "ON CONFLICT ON CONSTRAINT uq_autofill_user_character",
            "normalize_auto_fill_table_configs",
            "validate_auto_fill_config_upsert",
            "response_from_auto_fill_config_row",
            "auto_fill_config_public_handler_prep_matches_python_response_shape",
            "auto_fill_config_public_handler_normalizes_chat_summaries_like_python_service",
            "auto_fill_config_public_handler_validates_python_bounds",
            "auto_fill_config_public_handler_queries_match_python_upsert_contract",
            "auto_fill_config_handlers_validate_then_reach_db_pool_boundary",
        )
        and _has_all(
            rust_public_api_mod,
            "pub mod memory;",
            '"/api/v1/memory/table-fill/auto-config/{character_id}"',
            "get(memory::get_auto_fill_config).put(memory::upsert_auto_fill_config)",
        )
        and allowed_memory_public_methods
        and _has_all(
            nginx_conf,
            'location ~ "^/api/v1/memory/table-fill/auto-config/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$" {',
            "if ($request_method !~ ^(GET|PUT|OPTIONS)$) {",
            "auto_fill_if_due, writeback",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        ),
        "rust_memory_rebuild_control_plane_gateway_routes_are_guarded": _has_all(
            memory_public_api_rs,
            "pub async fn get_rebuild_estimate(",
            "pub async fn start_rebuild(",
            "pub async fn get_active_rebuild_job(",
            "pub async fn get_rebuild_status(",
            "pub async fn cancel_rebuild(",
            "MemoryRebuildEstimateContract",
            "MemoryRebuildControlPlaneResponseContract",
            "CandidateMemoryRebuildRuntimeStartResponse",
            "CandidateMemoryRebuildRuntimeCancelResponse",
            "ensure_character_owned(user.id, path.character_id)",
            "start_memory_rebuild_runtime",
            "cancel_memory_rebuild_runtime",
        )
        and _has_all(
            rust_public_api_mod,
            '"/api/v1/memory/rebuild/{character_id}/estimate"',
            "get(memory::get_rebuild_estimate)",
            '"/api/v1/memory/rebuild/{character_id}"',
            "post(memory::start_rebuild)",
            '"/api/v1/memory/rebuild/{character_id}/active"',
            "get(memory::get_active_rebuild_job)",
            '"/api/v1/memory/rebuild/{character_id}/status/{job_id}"',
            "get(memory::get_rebuild_status)",
            '"/api/v1/memory/rebuild/{character_id}/cancel/{job_id}"',
            "post(memory::cancel_rebuild)",
        )
        and allowed_memory_public_methods
        and _has_all(
            nginx_conf,
            'location ~ "^/api/v1/memory/rebuild/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/estimate$" {',
            'location ~ "^/api/v1/memory/rebuild/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$" {',
            'location ~ "^/api/v1/memory/rebuild/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/active$" {',
            'location ~ "^/api/v1/memory/rebuild/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/status/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$" {',
            'location ~ "^/api/v1/memory/rebuild/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/cancel/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$" {',
            "if ($request_method !~ ^(GET|OPTIONS)$) {",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "memory rebuild estimate control-plane is Rust-owned",
            "memory rebuild start control-plane is Rust-owned",
            "active memory rebuild lookup is Rust-owned",
            "memory rebuild status control-plane is Rust-owned",
            "memory rebuild cancel control-plane is Rust-owned",
            "table_fill/all runtime migration",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        ),
        "rust_memory_writeback_progress_sse_route_matches_python_shape": _has_all(
            memory_public_api_rs,
            "pub async fn stream_writeback_progress(",
            "WRITEBACK_PROGRESS_EVENT_NAME",
            '"writeback_progress"',
            "WRITEBACK_PROGRESS_STREAM_TIMEOUT",
            "Duration::from_secs(120)",
            "WRITEBACK_PROGRESS_KEEPALIVE",
            "Duration::from_secs(10)",
            "writeback_progress_channel(user.id, &path.message_id)",
            "format!(\"writeback_progress:{user_id}:{message_id}\")",
            "read_writeback_progress_snapshot",
            "writeback_status_key(user_id, message_id)",
            "writeback_progress_sse_event",
            ".event(WRITEBACK_PROGRESS_EVENT_NAME)",
            "x-accel-buffering",
            "writeback_progress_channel_matches_python_pubsub_shape",
            "writeback_progress_event_data_preserves_python_json_shape",
            "writeback_progress_done_snapshot_finishes_stream_like_python",
        )
        and _has_all(
            rust_public_api_mod,
            '"/api/v1/memory/writeback-progress/{message_id}"',
            "get(memory::stream_writeback_progress)",
        )
        and _has_all(
            nginx_conf,
            'location ~ "^/api/v1/memory/writeback-progress/[^/]+$" {',
            "GET/OPTIONS memory writeback-progress SSE is Rust-owned",
            "if ($request_method !~ ^(GET|OPTIONS)$) {",
            "proxy_buffering off;",
            "proxy_read_timeout 300s;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
            "writeback finalize/result shaping",
            "Python retirement stay out of scope",
        ),
        "rust_memory_record_crud_search_ai_update_gateway_routes_are_guarded": _has_all(
            memory_public_api_rs,
            "pub struct MemoryRecordResponse",
            "pub struct MemoryPaginatedResponse",
            "pub async fn search_memory_records(",
            "pub async fn list_memory_records(",
            "pub async fn create_memory_record(",
            "pub async fn update_memory_record(",
            "pub async fn ai_update_memory_record(",
            "pub async fn delete_memory_record(",
            "MemoryRecordTable::from_route_name",
            "validate_memory_record_table_name",
            "memory_record_select_sql",
            "memory_audit_insert_query",
            "embedding = NULL",
            "memory_record_public_handler_prep_matches_python_response_shape",
            "memory_record_public_handler_validates_table_and_query_bounds",
            "memory_record_public_handler_maps_builtin_and_custom_tables",
            "memory_record_public_handler_queries_match_python_tables_and_audits",
            "memory_record_public_handler_parses_python_compatible_payloads",
            "memory_record_handlers_validate_then_reach_db_pool_boundary",
        )
        and _has_all(
            rust_public_api_mod,
            "pub mod memory;",
            '"/api/v1/memory/{table_name}/{character_id}/search"',
            "get(memory::search_memory_records)",
            '"/api/v1/memory/{table_name}/{id}"',
            "get(memory::list_memory_records)",
            ".post(memory::create_memory_record)",
            ".patch(memory::update_memory_record)",
            ".delete(memory::delete_memory_record)",
            '"/api/v1/memory/{table_name}/{id}/ai-update"',
            "post(memory::ai_update_memory_record)",
        )
        and allowed_memory_public_methods
        and _has_all(
            nginx_conf,
            'location ~ "^/api/v1/memory/[A-Za-z_][A-Za-z0-9_]{0,99}/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/search$" {',
            'location ~ "^/api/v1/memory/[A-Za-z_][A-Za-z0-9_]{0,99}/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/ai-update$" {',
            'location ~ "^/api/v1/memory/[A-Za-z_][A-Za-z0-9_]{0,99}/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$" {',
            "if ($request_method !~ ^(GET|OPTIONS)$) {",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "if ($request_method !~ ^(GET|POST|PATCH|DELETE|OPTIONS)$) {",
            "memory record CRUD/search/AI-update",
            "table-fill generate/apply",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        ),
        "rust_memory_support_health_audit_visibility_routes_are_guarded": _has_all(
            memory_public_api_rs,
            "pub struct MemoryHealthResponse",
            "pub struct MemoryHealthTableStatus",
            "pub struct AuditLogResponse",
            "pub struct VisibilityConfigResponse",
            "pub struct VisibilityConfigUpdateRequest",
            "pub async fn get_memory_health(",
            "pub async fn get_audit_log(",
            "pub async fn get_visibility_config(",
            "pub async fn update_visibility_config(",
            "ensure_character_owned(pool, path.character_id, user.id).await?",
            "memory_health_latest_events_query",
            "memory_health_completed_rebuild_job_query",
            "memory_health_clear_audit_insert_query",
            "memory_rebuild_job_clears_stale_table_fill",
            "emit_rebuild_clear_events_if_needed",
            "MEMORY_HEALTH_STALE_SOURCE",
            "MEMORY_HEALTH_REBUILD_CLEAR_SOURCE",
            "memory_audit_log_list_base_query",
            "memory_visibility_config_list_query",
            "memory_visibility_config_insert_query",
            "memory_visibility_config_update_query",
            "memory_support_public_handler_prep_matches_python_response_shape",
            "memory_support_public_handler_queries_match_python_health_audit_visibility",
            "memory_support_handlers_validate_then_reach_db_pool_boundary",
        )
        and _has_all(
            rust_public_api_mod,
            '"/api/v1/memory/health/{character_id}"',
            "get(memory::get_memory_health)",
            '"/api/v1/memory/audit-log/{character_id}"',
            "get(memory::get_audit_log)",
            '"/api/v1/memory/visibility/{character_id}"',
            "get(memory::get_visibility_config)",
            '"/api/v1/memory/visibility/{character_id}/{table_name}"',
            "patch(memory::update_visibility_config)",
        )
        and allowed_memory_public_methods
        and _has_all(
            nginx_conf,
            'location ~ "^/api/v1/memory/health/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$" {',
            'location ~ "^/api/v1/memory/audit-log/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$" {',
            'location ~ "^/api/v1/memory/visibility/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$" {',
            'location ~ "^/api/v1/memory/visibility/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/[A-Za-z_][A-Za-z0-9_]{0,99}$" {',
            "if ($request_method !~ ^(GET|OPTIONS)$) {",
            "if ($request_method !~ ^(PATCH|OPTIONS)$) {",
            "memory health support reads are Rust-owned",
            "memory audit-log support reads are Rust-owned",
            "memory visibility config upsert is Rust-owned",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        ),
    }


def audit_memory_truth(*, python_main: str, memory_router: str, retrieve_fixture: dict[str, Any], table_fill_fixture: dict[str, Any], public_route_family_fixture: dict[str, Any], runtime_domain_ownership: str, runtime_job_queue_contracts: str, memory_rebuild_contract_catalog: str, memory_rag: str, runtime_kernel_tests: str, memory_table_fill_scheme_preflight: str, memory_table_fill_auto_config_preflight: str, memory_table_scheme_preflight: str, memory_vector_clear_preflight: str, rust_candidate_write: str) -> dict[str, bool]:
    memory_surface = retrieve_fixture
    public_memory_row = next(
        row
        for row in public_route_family_fixture["contracts"]
        if row["route_family"] == "/api/v1/memory"
    )
    normalized_router = _normalize(memory_router)
    normalized_main = _normalize(python_main)
    normalized_runtime = _normalize(runtime_domain_ownership)
    normalized_queue = _normalize(runtime_job_queue_contracts)
    normalized_catalog = _normalize(memory_rebuild_contract_catalog)
    normalized_rag = _normalize(memory_rag)
    normalized_kernel_tests = _normalize(runtime_kernel_tests)
    return {
        "python_memory_public_fastapi_mount_is_retired": (
            "app.include_router(" not in normalized_main
            and "from app.routers import" not in normalized_main
        ),
        "memory_router_remains_compatibility_service_code": _has_all(
            normalized_router,
            'router = APIRouter(prefix="/api/v1/memory", tags=["memory"])',
            'if rust_candidate_write_enabled():',
            'await db.execute(_text("SELECT pg_advisory_xact_lock(:key)")',
            'await memory_rebuild_task.kiq(',
            'mode=body.mode',
            'if not get_settings().PYTHON_MEMORY_REBUILD_EMITTER_ENABLED:',
        ),
        "memory_retrieve_and_error_contracts_remain_helper_truth": _has_all(
            json.dumps(memory_surface, sort_keys=True),
            '"required_filters": ["user_id", "character_id"]',
            '"distance_operator": "<=>"',
            '"format_prefix": "- "',
            '"chat_retrieve_source_type": "chat"',
        )
        and _has_all(
            json.dumps(table_fill_fixture, sort_keys=True),
            '"Scheme not found"',
            '"Block not found"',
        )
        and _has_all(
            json.dumps(public_memory_row, sort_keys=True),
            '"/api/v1/memory"',
            '"traffic_owner": "Rust-owned route-family (RUST_API_UPSTREAM exact/regex memory exceptions; no mounted Python memory rollback target; auto_fill_if_due, table_fill/all worker runtime execution, writeback finalize/result shaping, scheduler/worker handoff, and broad /api stay Python-owned/nonclaims)"',
            '"cutover_ready": false',
            '"readiness_mode": "route_family_retired_python_rollback"',
            "No mounted Python memory rollback target",
            "table_fill/all",
            "memory GET/OPTIONS gateway exceptions",
            "auto-config upsert",
            "table-scheme list/create/update/delete/duplicate/default materialization",
            "vector-clear preflight plus Rust public vector-clear DELETE handler",
            "default table-fill scheme creation/legacy block patching",
        ),
        "table_fill_scheme_preflight_stays_internal_rollback_boundary": _has_all(
            memory_table_fill_scheme_preflight,
            "MEMORY_TABLE_FILL_SCHEME_CREATE_PREFLIGHT_ROUTE",
            '"/_internal/memory/table-fill/schemes/create-boundary/preflight"',
            "MEMORY_TABLE_FILL_SCHEME_UPDATE_PREFLIGHT_ROUTE",
            '"/_internal/memory/table-fill/schemes/update-boundary/preflight"',
            "MEMORY_TABLE_FILL_SCHEME_BLOCK_CREATE_PREFLIGHT_ROUTE",
            '"/_internal/memory/table-fill/schemes/blocks/create-boundary/preflight"',
            "MEMORY_TABLE_FILL_SCHEME_BLOCK_UPDATE_PREFLIGHT_ROUTE",
            '"/_internal/memory/table-fill/schemes/blocks/update-boundary/preflight"',
            "MEMORY_TABLE_FILL_SCHEME_BLOCK_DELETE_PREFLIGHT_ROUTE",
            '"/_internal/memory/table-fill/schemes/blocks/delete-boundary/preflight"',
            "MEMORY_TABLE_FILL_SCHEME_BLOCK_REORDER_PREFLIGHT_ROUTE",
            '"/_internal/memory/table-fill/schemes/blocks/reorder-boundary/preflight"',
            "MEMORY_TABLE_FILL_SCHEME_UPDATE_SELECT_SQL",
            "SELECT is_default FROM table_fill_schemes WHERE id = $1 AND user_id = $2",
            "MEMORY_TABLE_FILL_SCHEME_BLOCK_SELECT_SQL",
            "JOIN table_fill_schemes s ON s.id = b.scheme_id",
            "does not insert or update table_fill_schemes",
            "does not insert/update/delete table_fill_scheme_blocks",
            "does not mutate block order_no",
            "does not itself own gateway routing",
            "does not migrate table_fill/all runtime ownership",
            "does not retire Python",
        )
        and "INSERT INTO table_fill_schemes" not in memory_table_fill_scheme_preflight
        and "UPDATE table_fill_schemes" not in memory_table_fill_scheme_preflight
        and "DELETE FROM table_fill_schemes" not in memory_table_fill_scheme_preflight
        and "INSERT INTO table_fill_scheme_blocks" not in memory_table_fill_scheme_preflight
        and "UPDATE table_fill_scheme_blocks" not in memory_table_fill_scheme_preflight
        and "DELETE FROM table_fill_scheme_blocks" not in memory_table_fill_scheme_preflight
        and _has_all(
            memory_router,
            "preflight_candidate_memory_table_fill_scheme_create",
            "preflight_candidate_memory_table_fill_scheme_update",
            "preflight_candidate_memory_table_fill_scheme_block_create",
            "preflight_candidate_memory_table_fill_scheme_block_update",
            "preflight_candidate_memory_table_fill_scheme_block_delete",
            "preflight_candidate_memory_table_fill_scheme_block_reorder",
            "await create_table_fill_scheme(",
            "await update_table_fill_scheme(",
            "await create_block(",
            "await update_block(",
            "await delete_block(",
            "await reorder_blocks(",
        )
        and _has_all(
            rust_candidate_write,
            "async def preflight_candidate_memory_table_fill_scheme_create(",
            '"/_internal/memory/table-fill/schemes/create-boundary/preflight"',
            "async def preflight_candidate_memory_table_fill_scheme_update(",
            '"/_internal/memory/table-fill/schemes/update-boundary/preflight"',
            "async def preflight_candidate_memory_table_fill_scheme_block_create(",
            '"/_internal/memory/table-fill/schemes/blocks/create-boundary/preflight"',
            "async def preflight_candidate_memory_table_fill_scheme_block_update(",
            '"/_internal/memory/table-fill/schemes/blocks/update-boundary/preflight"',
            "async def preflight_candidate_memory_table_fill_scheme_block_delete(",
            '"/_internal/memory/table-fill/schemes/blocks/delete-boundary/preflight"',
            "async def preflight_candidate_memory_table_fill_scheme_block_reorder(",
            '"/_internal/memory/table-fill/schemes/blocks/reorder-boundary/preflight"',
        ),
        "table_fill_auto_config_upsert_preflight_stays_internal_rollback_guard": _has_all(
            memory_table_fill_auto_config_preflight,
            "MEMORY_TABLE_FILL_AUTO_CONFIG_UPSERT_PREFLIGHT_ROUTE",
            '"/_internal/memory/table-fill/auto-config/upsert-boundary/preflight"',
            "MEMORY_TABLE_FILL_AUTO_CONFIG_UPSERT_PREFLIGHT_STOP_LINE",
            "context_depth 1..=200",
            "update_frequency 1..=100",
            "preflight_memory_table_fill_auto_config_upsert",
            "Rust public API owns production _ensure_owned_character_exists",
            "PostgreSQL ON CONFLICT upsert into auto_fill_configs",
            "non-mutating rollback guard",
            "does not insert or update auto_fill_configs",
            "does not run auto_fill_if_due",
            "does not own the gateway route by itself",
            "does not migrate table_fill/all or auto-fill orchestration ownership",
            "does not retire Python",
        )
        and "INSERT INTO auto_fill_configs" not in memory_table_fill_auto_config_preflight
        and "UPDATE auto_fill_configs" not in memory_table_fill_auto_config_preflight
        and "DELETE FROM auto_fill_configs" not in memory_table_fill_auto_config_preflight
        and _has_all(
            memory_router,
            "preflight_candidate_memory_table_fill_auto_config_upsert",
            "await preflight_candidate_memory_table_fill_auto_config_upsert(",
            "await _ensure_owned_character_exists(",
            "await upsert_auto_fill_config(",
        )
        and _has_all(
            rust_candidate_write,
            "async def preflight_candidate_memory_table_fill_auto_config_upsert(",
            '"/_internal/memory/table-fill/auto-config/upsert-boundary/preflight"',
            '"table_configs": _candidate_json_safe(table_configs)',
        ),

        "table_scheme_legacy_preflight_still_exists_for_python_rollback": _has_all(
            memory_table_scheme_preflight,
            "MEMORY_TABLE_SCHEME_CREATE_PREFLIGHT_ROUTE",
            '"/_internal/memory/table-schemes/create-boundary/preflight"',
            "MEMORY_TABLE_SCHEME_UPDATE_PREFLIGHT_ROUTE",
            '"/_internal/memory/table-schemes/update-boundary/preflight"',
            "MEMORY_TABLE_SCHEME_DELETE_PREFLIGHT_ROUTE",
            '"/_internal/memory/table-schemes/delete-boundary/preflight"',
            "MEMORY_TABLE_SCHEME_DUPLICATE_PREFLIGHT_ROUTE",
            '"/_internal/memory/table-schemes/duplicate-boundary/preflight"',
            "MEMORY_TABLE_SCHEME_OWNED_SELECT_SQL",
            "MEMORY_TABLE_SCHEME_UPDATE_SELECT_SQL",
            "MEMORY_TABLE_SCHEME_DELETE_SELECT_SQL",
            "MEMORY_TABLE_SCHEME_DUPLICATE_SELECT_SQL",
            "SELECT is_system FROM table_schemes WHERE id = $1 AND user_id = $2",
            "preflight_memory_table_scheme_create",
            "preflight_memory_table_scheme_update",
            "preflight_memory_table_scheme_delete",
            "preflight_memory_table_scheme_duplicate",
            "Python remains owner of TableScheme insert",
            "Python remains owner of TableScheme setattr",
            "Python remains owner of TableScheme delete",
            "Python remains owner of TableScheme source copy",
            "does not insert, update, or delete table_schemes",
            "does not ensure/create/demote default table schemes",
            "does not retire Python",
        )
        and "INSERT INTO table_schemes" not in memory_table_scheme_preflight
        and "UPDATE table_schemes" not in memory_table_scheme_preflight
        and "DELETE FROM table_schemes" not in memory_table_scheme_preflight
        and _has_all(
            memory_router,
            "preflight_candidate_memory_table_scheme_create",
            "await preflight_candidate_memory_table_scheme_create(",
            "await create_table_scheme_svc(",
            "preflight_candidate_memory_table_scheme_update",
            "await preflight_candidate_memory_table_scheme_update(",
            "await update_table_scheme_svc(",
            "preflight_candidate_memory_table_scheme_delete",
            "await preflight_candidate_memory_table_scheme_delete(",
            "await delete_table_scheme_svc(",
            "preflight_candidate_memory_table_scheme_duplicate",
            "await preflight_candidate_memory_table_scheme_duplicate(",
            "await duplicate_table_scheme_svc(",
        )
        and _has_all(
            rust_candidate_write,
            "async def preflight_candidate_memory_table_scheme_create(",
            '"/_internal/memory/table-schemes/create-boundary/preflight"',
            "async def preflight_candidate_memory_table_scheme_update(",
            '"/_internal/memory/table-schemes/update-boundary/preflight"',
            "async def preflight_candidate_memory_table_scheme_delete(",
            '"/_internal/memory/table-schemes/delete-boundary/preflight"',
            "async def preflight_candidate_memory_table_scheme_duplicate(",
            '"/_internal/memory/table-schemes/duplicate-boundary/preflight"',
            '"tables": _candidate_json_safe(tables)',
        ),

        "memory_vector_clear_preflight_stays_internal_rollback_direct_service_only": _has_all(
            memory_vector_clear_preflight,
            "MEMORY_VECTOR_CLEAR_PREFLIGHT_ROUTE",
            '"/_internal/memory/vectors/clear-boundary/preflight"',
            "MEMORY_VECTOR_CLEAR_PREFLIGHT_SELECT_SQL",
            "SELECT EXISTS(SELECT 1 FROM ai_characters WHERE id = $1 AND user_id = $2)",
            "preflight_memory_vector_clear",
            "Python remains rollback/direct-service owner",
            "production gateway DELETE ownership is Rust public clear_vectors",
            "does not delete chat_memory_vectors",
            "does not clear structured table embeddings",
            "does not reset embedding_model/embedding_dim locks",
            "does not write memory audit logs",
            "does not retire Python",
        )
        and "DELETE FROM chat_memory_vectors" not in memory_vector_clear_preflight
        and "UPDATE ai_characters" not in memory_vector_clear_preflight
        and _has_all(
            memory_router,
            "preflight_candidate_memory_vector_clear",
            "await preflight_candidate_memory_vector_clear(",
            "await clear_character_vectors(",
        )
        and _has_all(
            rust_candidate_write,
            "async def preflight_candidate_memory_vector_clear(",
            '"/_internal/memory/vectors/clear-boundary/preflight"',
        ),
        "runtime_truth_keeps_table_fill_all_and_residual_memory_writes_python_owned": _has_all(
            normalized_runtime,
            'domain: "memory_rebuild_runtime".to_string()',
            'public memory rebuild estimate/start/active/status/cancel control-plane routes and vectors-mode rebuild enqueue/cancel run through Rust; explicit table_fill/all worker runtime/orchestration runs through the Rust-owned default memory_rebuild runtime lane; Python memory_rebuild_task table_fill/all remains default-disabled opt-in rollback compatibility. auto_fill_if_due broad orchestration, writeback finalize/result shaping outside the explicit Rust due-case path, scheduler/worker handoff beyond the scoped memory_rebuild runtime lane, storage/artifact handoff, broad public /api cutover, and residual public memory writes outside exact vector-clear DELETE, table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes, auto-fill config GET/PUT row read/upsert, memory rebuild control-plane, writeback status polling and writeback-progress SSE routes, health/audit/visibility support routes, and memory record CRUD/search/AI-update remain Python-owned/nonclaims; memory GET/OPTIONS plus the exact gateway exceptions do not prove full Python retirement',
        )
        and _has_all(
            normalized_queue,
            'domain: "memory_rebuild_table_fill_all".to_string()',
            'producer_owner: "rust candidate_write memory_rebuild_runtime start".to_string()',
            'consumer_owner: "rust memory-rebuild-worker table_fill/all runtime; Python memory_rebuild_task table_fill/all branch is default-disabled opt-in rollback compatibility through PYTHON_MEMORY_REBUILD_WORKER_ENABLED=false".to_string()',
            'stop_line: "Rust memory-rebuild-worker owns table_fill/all default and Python memory_rebuild_task table_fill/all branch is default-disabled rollback compatibility only; this is not auto_fill_if_due broad orchestration, not full scheduler/runtime handoff, not storage/artifact handoff, not broad /api cutover, and not Python retirement.".to_string()',
        )
        and _has_all(
            normalized_catalog,
            'memory_rebuild_contract_catalog()',
            'memory_rebuild_estimate_contract()',
            'vectors',
            'table_fill',
            'all',
        )
        and _has_all(
            normalized_rag,
            'format_retrieved_context',
            'build_retrieve_query_spec',
            'normalize_memory_recall_config',
        )
        and _has_all(
            normalized_kernel_tests,
            'MEMORY_RETRIEVE_CONTRACT',
            'retrieve_sql_matches_shared_truth_source_cases',
            'retrieve_format_prefix_matches_truth_source_contract',
        ),
    }


def audit_docs(*, route_owner_manifest: str, backend_rust_readme: str, verification_evidence: str, phase_d_runtime_prep: str, phase_c_blockers: str) -> dict[str, bool]:
    documents = _normalize(_section(backend_rust_readme, "## Documents"))
    execution_addendum = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    phase_d_section = _normalize(_section(verification_evidence, "## Phase D memory route-family contract truth audit"))
    return {
        "route_owner_manifest_keeps_memory_read_hybrid_write_runtime_python_owned": _has_all(
            route_owner_manifest,
            "| `/api/v1/memory` memory public route-family | Rust-owned route-family (gateway exact/regex memory exceptions → Rust; no mounted Python memory rollback target)",
            "production memory public route-family retirement with runtime residuals",
            "Rust public memory handlers own exact `DELETE /api/v1/memory/vectors/{character_id}` vector-clear, table-scheme CRUD/default materialization, table-fill generate/apply, table-fill scheme/block writes, auto-fill config GET/PUT, memory rebuild control-plane, writeback status/progress, health/audit/visibility support, and memory record CRUD/search/AI-update",
            "Python memory code is compatibility/service only and not a mounted route target",
            "GET/DELETE/OPTIONS /api/v1/memory/vectors/{character_id}",
            "GET/POST/OPTIONS /api/v1/memory/table-schemes",
            "PATCH/DELETE/OPTIONS /api/v1/memory/table-schemes/{scheme_id}",
            "POST/OPTIONS /api/v1/memory/table-schemes/{scheme_id}/duplicate",
            "GET/POST/OPTIONS /api/v1/memory/table-fill/schemes",
            "PATCH/DELETE/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}",
            "POST/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}/duplicate",
            "POST/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}/blocks",
            "PATCH/DELETE/OPTIONS /api/v1/memory/table-fill/schemes/blocks/{block_id}",
            "POST/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}/blocks/reorder",
            "GET/OPTIONS /api/v1/memory/{table_name}/{character_id}/search",
            "GET/POST/PATCH/DELETE/OPTIONS /api/v1/memory/{table_name}/{id}",
            "POST/OPTIONS /api/v1/memory/{table_name}/{id}/ai-update",
            "GET/OPTIONS /api/v1/memory/writeback-progress/{message_id}",
            "broader `/api/` remains on `DEFAULT_API_UPSTREAM`",
            "`backend/app/main.py` no longer imports or mounts `memory.router`",
            "Rollback: restore a reviewed Python memory route remount or approved memory service plus route target before rollback; do not use broad `/api` fallback",
            "auto_fill_if_due/table_fill-all/writeback-finalize runtime residuals",
            "table-scheme CRUD",
            "clear_vectors",
            "search_memory_records",
            "list_memory_records",
            "create_memory_record",
            "update_memory_record",
            "ai_update_memory_record",
            "delete_memory_record",
            "stream_writeback_progress",
        ),
        "readme_indexes_memory_route_family_contract_truth": _has_all(
            documents,
            "memory-rebuild-runtime-phase-c-blockers-20260331.md",
            "phase-d-memory-rebuild-table-fill-all-runtime-prep-20260412.md",
        )
        and _has_all(
            execution_addendum,
            "`audit_backend_rust_memory_route_family_contract_truth.py`",
            "`memory_route_family_contracts.rs`",
            "`memory_route_family_contracts.json`",
            "`rust/crates/api-shell/src/public_api/memory.rs`",
            "`rust/crates/api-shell/src/public_api/mod.rs`",
            "`backend/tests/contracts/test_memory_route_family_contracts.py`",
            "`backend/tests/docs/test_audit_backend_rust_memory_route_family_contract_truth.py`",
            "`route-owner-manifest-v0.md`",
            "`verification-evidence.md`",
            "`phase-d-memory-rebuild-table-fill-all-runtime-prep-20260412.md`",
            "Memory public route-family retirement keeps vector list/page/detail, table-scheme list/create/update/delete/duplicate/default materialization, table-fill generate/apply prompt/context loading, parser/application response shaping, token ledger best effort, audit rows, and best-effort structured-memory embedding side effects Rust-owned with no mounted Python memory rollback target",
        ),
        "verification_evidence_indexes_memory_route_family_audit": _has_all(
            phase_d_section,
            "Run",
            "audit_backend_rust_memory_route_family_contract_truth.py",
            "This verification maps memory route-family contract truth only",
            "rust/crates/api-shell/src/public_api/memory.rs",
            "rust/crates/api-shell/src/public_api/mod.rs",
            "Memory public route-family retirement keeps vector list/page/detail, table-scheme list/create/update/delete/duplicate/default materialization, table-fill generate/apply prompt/context loading, parser/application response shaping, token ledger best effort, audit rows, and best-effort structured-memory embedding side effects Rust-owned with no mounted Python memory rollback target",
        )
        and _has_all(
            verification_evidence,
            "This verification maps memory route-family contract truth only",
            "does **not** prove auto_fill_if_due orchestration",
            "does **not** prove table_fill/all memory rebuild runtime migration",
            "does **not** prove broad public /api cutover",
            "does **not** prove approval/review closure",
            "does **not** prove Python retirement",
        ),
        "phase_d_runtime_prep_indexes_table_fill_owner_flip_primitives": _has_all(
            phase_d_runtime_prep,
            "## Exact missing primitives before a truthful `table_fill` / `all` owner flip",
            "Rust mutation/audit equivalent for table-fill apply semantics",
            "Queue partition / old-emitter shutdown / rollback target for `table_fill` / `all`",
        ),
        "phase_c_blockers_keeps_vectors_only_boundary_narrow": _has_all(
            _normalize(phase_c_blockers),
            "This artifact **does** claim Rust runtime ownership for the **vectors-only** memory rebuild lane.",
            "The cutover is still intentionally narrow: `table_fill` / `all` remain Python-owned",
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


def memory_route_family_current_summary_gates(
    memory_route_family_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not memory_route_family_summary:
        return {
            "memory_route_family_current_ready": False,
            "memory_public_gateway_exception_ready": False,
            "memory_write_boundary_current_ready": False,
            "table_fill_all_runtime_boundary_ready": False,
            "memory_route_family_dependency_chain_ready": False,
            "memory_route_family_nonclaims_preserved": False,
        }

    public_gateway_ready = _evidence_ref_ready(
        memory_route_family_summary.get("memory_public_gateway_exception")
    )
    write_boundary_ready = _evidence_ref_ready(
        memory_route_family_summary.get("memory_write_boundary")
    )
    table_fill_runtime_ready = _evidence_ref_ready(
        memory_route_family_summary.get("table_fill_all_runtime_boundary")
    )

    stop_line = memory_route_family_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("memory_route_family_contract_truth_ready") is True
        and stop_line.get("public_route_family_matrix_truth_ready") is True
        and stop_line.get("runtime_job_queue_contract_truth_ready") is True
        and stop_line.get("storage_artifact_blocker_truth_ready") is True
        and stop_line.get("broad_api_default_unchanged") is True
    )

    non_claims = " ".join(memory_route_family_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove auto_fill_if_due orchestration transfer."
        in non_claims
        and "It does not prove table-fill default scheme creation/legacy block patch transfer."
        in non_claims
        and "It does not prove table_fill/all memory rebuild runtime migration."
        in non_claims
        and "It does not prove broad public /api cutover." in non_claims
        and "It does not prove storage/artifact ownership handoff." in non_claims
        and "It does not prove approval/review closure." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        public_gateway_ready
        and write_boundary_ready
        and table_fill_runtime_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "memory_route_family_current_ready": current_ready,
        "memory_public_gateway_exception_ready": public_gateway_ready,
        "memory_write_boundary_current_ready": write_boundary_ready,
        "table_fill_all_runtime_boundary_ready": table_fill_runtime_ready,
        "memory_route_family_dependency_chain_ready": dependency_ready,
        "memory_route_family_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    fixture: str,
    contracts_rs: str,
    app_rs: str,
    lib_rs: str,
    rust_public_api_mod: str,
    memory_public_api_rs: str,
    nginx_conf: str,
    python_main: str,
    memory_router: str,
    retrieve_fixture: str,
    table_fill_fixture: str,
    public_route_family_fixture: str,
    runtime_domain_ownership: str,
    runtime_job_queue_contracts: str,
    memory_rebuild_contract_catalog: str,
    memory_table_fill_scheme_preflight: str,
    memory_table_fill_auto_config_preflight: str,
    memory_table_scheme_preflight: str,
    memory_vector_clear_preflight: str,
    memory_rag: str,
    runtime_kernel_tests: str,
    rust_candidate_write: str,
    route_owner_manifest: str,
    backend_rust_readme: str,
    verification_evidence: str,
    phase_d_runtime_prep: str,
    phase_c_blockers: str,
    memory_route_family_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    fixture_checks = audit_contract_fixture(json.loads(fixture))
    rust_checks = audit_rust_contract_surface(contracts_rs=contracts_rs, app_rs=app_rs, lib_rs=lib_rs)
    public_handler_checks = audit_memory_public_hybrid_gateway(
        memory_public_api_rs=memory_public_api_rs,
        rust_public_api_mod=rust_public_api_mod,
        nginx_conf=nginx_conf,
    )
    memory_checks = audit_memory_truth(
        memory_router=memory_router,
        python_main=python_main,
        retrieve_fixture=json.loads(retrieve_fixture),
        table_fill_fixture=json.loads(table_fill_fixture),
        public_route_family_fixture=json.loads(public_route_family_fixture),
        runtime_domain_ownership=runtime_domain_ownership,
        runtime_job_queue_contracts=runtime_job_queue_contracts,
        memory_rebuild_contract_catalog=memory_rebuild_contract_catalog,
        memory_table_fill_scheme_preflight=memory_table_fill_scheme_preflight,
        memory_table_fill_auto_config_preflight=memory_table_fill_auto_config_preflight,
        memory_table_scheme_preflight=memory_table_scheme_preflight,
        memory_vector_clear_preflight=memory_vector_clear_preflight,
        memory_rag=memory_rag,
        runtime_kernel_tests=runtime_kernel_tests,
        rust_candidate_write=rust_candidate_write,
    )
    docs_checks = audit_docs(
        route_owner_manifest=route_owner_manifest,
        backend_rust_readme=backend_rust_readme,
        verification_evidence=verification_evidence,
        phase_d_runtime_prep=phase_d_runtime_prep,
        phase_c_blockers=phase_c_blockers,
    )
    memory_route_family_current = memory_route_family_current_summary_gates(
        memory_route_family_summary
    )

    stop_line = {
        "contract_fixture_ready": all(fixture_checks.values()),
        "rust_contract_surface_ready": all(rust_checks.values()),
        "memory_public_hybrid_gateway_ready": all(public_handler_checks.values()),
        "memory_truth_ready": all(memory_checks.values()),
        "docs_index_ready": all(docs_checks.values()),
    }
    stop_line["memory_route_family_contract_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "memory_route_family_contract_truth_ready" and not ok
    ]
    if stop_line["memory_route_family_contract_truth_ready"]:
        conclusion = (
            "Memory route-family contract truth is now explicit and executable. "
            "The repo-backed record keeps memory GET/OPTIONS reads plus exact vector-clear DELETE, table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes, auto-fill config GET/PUT, memory rebuild estimate/start/active/status/cancel control-plane routes, writeback status polling and writeback-progress SSE routes, health/audit/visibility support routes, and memory record CRUD/search/AI-update Rust-owned with no mounted Python memory rollback target while auto_fill_if_due, table_fill/all worker runtime execution, writeback finalize/result shaping, and scheduler/worker handoff stay Python-owned/nonclaims, keeps table_fill/all Python-owned, "
            "records the memory GET/DELETE/OPTIONS gateway exception, and freezes the exact helper, runtime, rollback-remount, and non-claim boundaries that still block broader owner transfer."
        )
    else:
        conclusion = (
            "Memory route-family contract truth is not ready. Failing checks: " + ", ".join(failing_checks)
        )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "inputs": {
            "fixture": display_path(CONTRACT_FIXTURE),
            "contracts_rs": display_path(CONTRACTS_RS),
            "app_rs": display_path(APP_RS),
            "lib_rs": display_path(LIB_RS),
            "rust_public_api_mod": display_path(RUST_PUBLIC_API_MOD),
            "memory_public_api_rs": display_path(MEMORY_PUBLIC_API_RS),
            "nginx_conf": display_path(NGINX_CONF),
            "python_main": display_path(PYTHON_MAIN),
            "memory_router": display_path(MEMORY_ROUTER),
            "retrieve_fixture": display_path(MEMORY_RETRIEVE_FIXTURE),
            "table_fill_fixture": display_path(MEMORY_TABLE_FILL_HTTP_ERROR_FIXTURE),
            "public_route_family_fixture": display_path(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "runtime_domain_ownership": display_path(RUNTIME_DOMAIN_OWNERSHIP),
            "runtime_job_queue_contracts": display_path(RUNTIME_JOB_QUEUE_CONTRACTS),
            "memory_rebuild_contract_catalog": display_path(MEMORY_REBUILD_CONTRACT_CATALOG),
            "memory_table_fill_scheme_preflight": display_path(MEMORY_TABLE_FILL_SCHEME_PREFLIGHT),
            "memory_table_fill_auto_config_preflight": display_path(MEMORY_TABLE_FILL_AUTO_CONFIG_PREFLIGHT),
            "memory_table_scheme_preflight": display_path(MEMORY_TABLE_SCHEME_PREFLIGHT),
            "memory_vector_clear_preflight": display_path(MEMORY_VECTOR_CLEAR_PREFLIGHT),
            "memory_rag": display_path(MEMORY_RAG),
            "runtime_kernel_tests": display_path(RUNTIME_KERNEL_TESTS),
            "rust_candidate_write": display_path(RUST_CANDIDATE_WRITE),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "phase_d_runtime_prep": display_path(PHASE_D_RUNTIME_PREP),
            "phase_c_blockers": display_path(PHASE_C_BLOCKERS),
            "memory_route_family_current_summary": display_path(
                MEMORY_ROUTE_FAMILY_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "contract_fixture": fixture_checks,
            "rust_contract_surface": rust_checks,
            "memory_public_hybrid_gateway": public_handler_checks,
            "memory_truth": memory_checks,
            "docs_index": docs_checks,
            "memory_route_family_current": memory_route_family_current,
        },
        "memory_route_family_current": memory_route_family_current,
        "stop_line": stop_line,
        "non_claims": [
            "not auto_fill_if_due orchestration transfer",
            "not table_fill/all memory rebuild worker/start compatibility migration",
            "not table-fill default scheme creation/legacy block patch transfer",
            "not table_fill/all memory rebuild runtime migration",
            "not writeback finalize/result shaping transfer",
            "not scheduler/worker ownership transfer",
            "not broad public /api cutover",
            "not storage/artifact ownership handoff",
            "not approval/review closure",
            "not Python retirement",
        ],
        "conclusion": conclusion,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts-dir", type=Path, default=None)
    args = parser.parse_args()
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        fixture=_read(CONTRACT_FIXTURE),
        contracts_rs=_read(CONTRACTS_RS),
        app_rs=_read(APP_RS),
        lib_rs=_read(LIB_RS),
        rust_public_api_mod=_read(RUST_PUBLIC_API_MOD),
        memory_public_api_rs=_read(MEMORY_PUBLIC_API_RS),
        nginx_conf=_read(NGINX_CONF),
        python_main=_read(PYTHON_MAIN),
        memory_router=_read(MEMORY_ROUTER),
        retrieve_fixture=_read(MEMORY_RETRIEVE_FIXTURE),
        table_fill_fixture=_read(MEMORY_TABLE_FILL_HTTP_ERROR_FIXTURE),
        public_route_family_fixture=_read(PUBLIC_ROUTE_FAMILY_FIXTURE),
        runtime_domain_ownership=_read(RUNTIME_DOMAIN_OWNERSHIP),
        runtime_job_queue_contracts=_read(RUNTIME_JOB_QUEUE_CONTRACTS),
        memory_rebuild_contract_catalog=_read(MEMORY_REBUILD_CONTRACT_CATALOG),
        memory_table_fill_scheme_preflight=_read(MEMORY_TABLE_FILL_SCHEME_PREFLIGHT),
        memory_table_fill_auto_config_preflight=_read(MEMORY_TABLE_FILL_AUTO_CONFIG_PREFLIGHT),
        memory_table_scheme_preflight=_read(MEMORY_TABLE_SCHEME_PREFLIGHT),
        memory_vector_clear_preflight=_read(MEMORY_VECTOR_CLEAR_PREFLIGHT),
        memory_rag=_read(MEMORY_RAG),
        runtime_kernel_tests=_read(RUNTIME_KERNEL_TESTS),
        rust_candidate_write=_read(RUST_CANDIDATE_WRITE),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        phase_d_runtime_prep=_read(PHASE_D_RUNTIME_PREP),
        phase_c_blockers=_read(PHASE_C_BLOCKERS),
        memory_route_family_summary=_read_json_if_exists(
            MEMORY_ROUTE_FAMILY_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"artifact_dir": str(artifact_dir), "summary": summary}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
