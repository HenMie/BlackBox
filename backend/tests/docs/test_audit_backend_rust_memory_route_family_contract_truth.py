from __future__ import annotations

import json
import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_memory_route_family_contract_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_memory_route_family_contract_truth",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _summary(module, **overrides):
    payload = {
        "fixture": (REPO_ROOT / "backend/tests/fixtures/rust_parity/memory_route_family_contracts.json").read_text(),
        "contracts_rs": (REPO_ROOT / "rust/crates/api-shell/src/memory_route_family_contracts.rs").read_text(),
        "app_rs": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "lib_rs": (REPO_ROOT / "rust/crates/api-shell/src/lib.rs").read_text(),
        "rust_public_api_mod": (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text(),
        "memory_public_api_rs": (REPO_ROOT / "rust/crates/api-shell/src/public_api/memory.rs").read_text(),
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
        "python_main": (REPO_ROOT / "backend/app/main.py").read_text(),
        "memory_router": (REPO_ROOT / "backend/app/routers/memory.py").read_text(),
        "retrieve_fixture": (REPO_ROOT / "backend/tests/fixtures/rust_parity/memory_retrieve_contracts.json").read_text(),
        "table_fill_fixture": (REPO_ROOT / "backend/tests/fixtures/rust_parity/memory_table_fill_http_error_contracts.json").read_text(),
        "public_route_family_fixture": module.PUBLIC_ROUTE_FAMILY_FIXTURE.read_text(),
        "runtime_domain_ownership": (REPO_ROOT / "rust/crates/api-shell/src/runtime_domain_ownership.rs").read_text(),
        "runtime_job_queue_contracts": (REPO_ROOT / "rust/crates/api-shell/src/runtime_job_queue_contracts.rs").read_text(),
        "memory_rebuild_contract_catalog": (REPO_ROOT / "rust/crates/api-shell/src/async_job_memory_rebuild_contract_catalog.rs").read_text(),
        "memory_table_fill_scheme_preflight": (REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_scheme_preflight.rs").read_text(),
        "memory_table_fill_auto_config_preflight": (REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_auto_config_preflight.rs").read_text(),
        "memory_table_scheme_preflight": (REPO_ROOT / "rust/crates/api-shell/src/memory_table_scheme_preflight.rs").read_text(),
        "memory_vector_clear_preflight": (REPO_ROOT / "rust/crates/api-shell/src/memory_vector_clear_preflight.rs").read_text(),
        "memory_rag": (REPO_ROOT / "rust/crates/memory-rag/src/lib.rs").read_text(),
        "runtime_kernel_tests": (REPO_ROOT / "rust/crates/runtime-kernel/tests/memory_retrieve_contracts.rs").read_text(),
        "rust_candidate_write": (REPO_ROOT / "backend/app/services/rust_candidate_write.py").read_text(),
        "route_owner_manifest": (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text(),
        "phase_d_runtime_prep": (REPO_ROOT / "docs/backend-rust/phase-d-memory-rebuild-table-fill-all-runtime-prep-20260412.md").read_text(),
        "phase_c_blockers": (REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md").read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_memory_route_family_contract_truth_audit_is_ready_and_nonclaim():
    module = _load_module()
    summary = _summary(module)
    expected_non_claims = ["not auto_fill_if_due orchestration transfer", "not table_fill/all memory rebuild worker/start compatibility migration", "not table-fill default scheme creation/legacy block patch transfer", "not table_fill/all memory rebuild runtime migration", "not writeback finalize/result shaping transfer", "not scheduler/worker ownership transfer", "not broad public /api cutover", "not storage/artifact ownership handoff", "not approval/review closure", "not Python retirement"]

    assert summary["stop_line"] == {
        "contract_fixture_ready": True,
        "rust_contract_surface_ready": True,
        "memory_public_hybrid_gateway_ready": True,
        "memory_truth_ready": True,
        "docs_index_ready": True,
        "memory_route_family_contract_truth_ready": True,
    }
    assert "memory get/options reads plus exact vector-clear delete, table-scheme crud, table-fill generate/apply, table-fill scheme/block writes, auto-fill config get/put, memory rebuild estimate/start/active/status/cancel control-plane routes, writeback status polling and writeback-progress sse routes, health/audit/visibility support routes, and memory record crud/search/ai-update rust-owned with no mounted python memory rollback target" in summary["conclusion"].lower()
    assert "table_fill/all" in summary["conclusion"].lower()
    assert summary["non_claims"] == expected_non_claims
    assert "broad /api fallback is rollback evidence" not in summary["conclusion"].lower()
    assert "table_fill/all memory rebuild runtime migration" not in summary["conclusion"].lower()
    assert "python retirement" not in summary["conclusion"].lower()
    assert summary["memory_route_family_current"] == {
        "memory_route_family_current_ready": False,
        "memory_public_gateway_exception_ready": False,
        "memory_write_boundary_current_ready": False,
        "table_fill_all_runtime_boundary_ready": False,
        "memory_route_family_dependency_chain_ready": False,
        "memory_route_family_nonclaims_preserved": False,
    }


def _memory_route_family_summary(
    *,
    memory_public_gateway_exception: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "memory_public_gateway_exception": memory_public_gateway_exception
        or {
            "ready": True,
            "evidence_ref": "memory-route-family/public-gateway-exception.json",
        },
        "memory_write_boundary": {
            "ready": True,
            "evidence_ref": "memory-route-family/write-boundary.json",
        },
        "table_fill_all_runtime_boundary": {
            "ready": True,
            "evidence_ref": "memory-route-family/table-fill-all-runtime-boundary.json",
        },
        "stop_line": stop_line
        or {
            "memory_route_family_contract_truth_ready": True,
            "public_route_family_matrix_truth_ready": True,
            "runtime_job_queue_contract_truth_ready": True,
            "storage_artifact_blocker_truth_ready": True,
            "broad_api_default_unchanged": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove auto_fill_if_due orchestration transfer.",
            "It does not prove table-fill default scheme creation/legacy block patch transfer.",
            "It does not prove table_fill/all memory rebuild runtime migration.",
            "It does not prove broad public /api cutover.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove approval/review closure.",
            "It does not prove Python retirement.",
        ],
    }


def test_memory_route_family_summary_can_satisfy_current_gate_only():
    module = _load_module()
    summary = _summary(
        module,
        memory_route_family_summary=_memory_route_family_summary(),
    )

    assert summary["memory_route_family_current"] == {
        "memory_route_family_current_ready": True,
        "memory_public_gateway_exception_ready": True,
        "memory_write_boundary_current_ready": True,
        "table_fill_all_runtime_boundary_ready": True,
        "memory_route_family_dependency_chain_ready": True,
        "memory_route_family_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["memory_route_family_contract_truth_ready"] is True


def test_memory_route_family_summary_rejects_missing_gateway_evidence():
    module = _load_module()
    summary = _summary(
        module,
        memory_route_family_summary=_memory_route_family_summary(
            memory_public_gateway_exception={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["memory_route_family_current"][
        "memory_public_gateway_exception_ready"
    ] is False
    assert summary["memory_route_family_current"][
        "memory_route_family_current_ready"
    ] is False
    assert summary["stop_line"]["memory_route_family_contract_truth_ready"] is True


def test_memory_route_family_summary_rejects_missing_runtime_dependency():
    module = _load_module()
    summary = _summary(
        module,
        memory_route_family_summary=_memory_route_family_summary(
            stop_line={
                "memory_route_family_contract_truth_ready": True,
                "public_route_family_matrix_truth_ready": True,
                "runtime_job_queue_contract_truth_ready": False,
                "storage_artifact_blocker_truth_ready": True,
                "broad_api_default_unchanged": True,
            },
        ),
    )

    assert summary["memory_route_family_current"][
        "memory_route_family_dependency_chain_ready"
    ] is False
    assert summary["memory_route_family_current"][
        "memory_route_family_current_ready"
    ] is False
    assert summary["stop_line"]["memory_route_family_contract_truth_ready"] is True


def test_memory_route_family_summary_rejects_memory_route_cutover_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        memory_route_family_summary=_memory_route_family_summary(
            non_claims=[
            "Memory route-family evidence proves auto_fill_if_due orchestration transfer."
            ],
        ),
    )

    assert summary["memory_route_family_current"][
        "memory_route_family_nonclaims_preserved"
    ] is False
    assert summary["memory_route_family_current"][
        "memory_route_family_current_ready"
    ] is False
    assert summary["stop_line"]["memory_route_family_contract_truth_ready"] is True


def test_memory_route_family_contract_truth_rejects_public_owner_claim():
    module = _load_module()
    fixture = module._read_json(
        REPO_ROOT / "backend/tests/fixtures/rust_parity/memory_route_family_contracts.json"
    )
    fixture["surfaces"][0]["traffic_owner"] = "Rust"
    summary = _summary(module, fixture=json.dumps(fixture))

    assert summary["stop_line"]["contract_fixture_ready"] is False
    assert summary["stop_line"]["memory_route_family_contract_truth_ready"] is False


def test_memory_route_family_contract_truth_rejects_memory_public_write_route_mount():
    module = _load_module()
    public_mod = (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text()
    summary = _summary(
        module,
        rust_public_api_mod=public_mod
        + '\n.route("/api/v1/memory/vectors/{character_id}", post(memory::list_vectors))\n',
    )

    assert summary["checks"]["memory_public_hybrid_gateway"][
        "rust_memory_vector_public_handlers_are_gateway_routed_and_guarded"
    ] is False
    assert summary["checks"]["memory_public_hybrid_gateway"][
            "rust_memory_table_scheme_crud_gateway_route_is_materializing_and_guarded"
    ] is False
    assert summary["checks"]["memory_public_hybrid_gateway"][
        "rust_memory_table_fill_scheme_write_gateway_routes_are_custom_only_and_guarded"
    ] is False
    assert summary["stop_line"]["memory_public_hybrid_gateway_ready"] is False


def test_memory_route_family_contract_truth_rejects_missing_db_boundary_guard():
    module = _load_module()
    memory_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/memory.rs").read_text()
    expected_check_by_sentinel = {
        "list_memory_vectors_valid_request_reaches_db_pool_boundary": (
            "rust_memory_vector_public_handlers_are_gateway_routed_and_guarded"
        ),
        "list_memory_vectors_page_valid_request_reaches_db_pool_boundary": (
            "rust_memory_vector_public_handlers_are_gateway_routed_and_guarded"
        ),
        "list_table_schemes_valid_request_reaches_db_pool_boundary": (
            "rust_memory_table_scheme_crud_gateway_route_is_materializing_and_guarded"
        ),
        "table_fill_scheme_block_write_handlers_validate_then_reach_db_pool_boundary": (
            "rust_memory_table_fill_scheme_write_gateway_routes_are_custom_only_and_guarded"
        ),
    }

    for sentinel, check_name in expected_check_by_sentinel.items():
        summary = _summary(
            module,
            memory_public_api_rs=memory_rs.replace(
                sentinel,
                "memory_db_boundary_guard_removed",
                1,
            ),
        )

        assert summary["checks"]["memory_public_hybrid_gateway"][check_name] is False
        assert summary["stop_line"]["memory_public_hybrid_gateway_ready"] is False


def test_memory_route_family_contract_truth_rejects_missing_response_shape_guard():
    module = _load_module()
    memory_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/memory.rs").read_text()
    expected_check_by_sentinel = {
        "memory_vector_public_handler_prep_matches_python_response_shape": (
            "rust_memory_vector_public_handlers_are_gateway_routed_and_guarded"
        ),
        "table_scheme_public_handler_prep_matches_python_response_shape": (
            "rust_memory_table_scheme_crud_gateway_route_is_materializing_and_guarded"
        ),
        "table_fill_scheme_public_handler_prep_matches_python_response_shape": (
            "rust_memory_table_fill_scheme_write_gateway_routes_are_custom_only_and_guarded"
        ),
    }

    for sentinel, check_name in expected_check_by_sentinel.items():
        summary = _summary(
            module,
            memory_public_api_rs=memory_rs.replace(
                sentinel,
                "memory_response_shape_guard_removed",
                1,
            ),
        )

        assert summary["checks"]["memory_public_hybrid_gateway"][check_name] is False
        assert summary["stop_line"]["memory_public_hybrid_gateway_ready"] is False


def test_memory_route_family_contract_truth_rejects_missing_read_only_query_guard():
    module = _load_module()
    memory_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/memory.rs").read_text()
    expected_check_by_sentinel = {
        "memory_vector_public_handler_prep_names_read_only_query_shape": (
            "rust_memory_vector_public_handlers_are_gateway_routed_and_guarded"
        ),
        "table_scheme_public_handler_covers_default_materialization_and_crud_query_shape": (
            "rust_memory_table_scheme_crud_gateway_route_is_materializing_and_guarded"
        ),
        "table_fill_scheme_public_write_queries_match_python_tables": (
            "rust_memory_table_fill_scheme_write_gateway_routes_are_custom_only_and_guarded"
        ),
    }

    for sentinel, check_name in expected_check_by_sentinel.items():
        summary = _summary(
            module,
            memory_public_api_rs=memory_rs.replace(
                sentinel,
                "memory_table_scheme_crud_query_guard_removed",
                1,
            ),
        )

        assert summary["checks"]["memory_public_hybrid_gateway"][check_name] is False
        assert summary["stop_line"]["memory_public_hybrid_gateway_ready"] is False


def test_memory_route_family_contract_truth_rejects_contract_surface_cutover_drift():
    module = _load_module()
    contracts_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_route_family_contracts.rs"
    ).read_text()
    summary = _summary(
        module,
        contracts_rs=contracts_rs.replace(
            "memory_route_family_contracts_record_rust_owned_public_memory_without_python_mount",
            "memory_route_family_contracts_claim_mounted_python_memory_rollback",
            1,
        ),
    )

    assert summary["checks"]["rust_contract_surface"][
        "rust_contract_module_matches_fixture_and_stop_lines"
    ] is False
    assert summary["stop_line"]["rust_contract_surface_ready"] is False


def test_memory_route_family_contract_truth_rejects_missing_route_owner_manifest_row():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| `/api/v1/memory` memory public route-family | Rust-owned route-family (gateway exact/regex memory exceptions → Rust; no mounted Python memory rollback target)",
            "| `/api/v1/memory` memory public route-family | Rust",
            1,
        ),
    )

    assert summary["checks"]["docs_index"][
        "route_owner_manifest_keeps_memory_read_hybrid_write_runtime_python_owned"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False
    assert summary["stop_line"]["memory_route_family_contract_truth_ready"] is False


def test_memory_route_family_contract_truth_rejects_missing_readme_index():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`memory-route-family-contract-truth-20260507.md`",
            "`removed-memory-route-family-contract-truth.md`",
            1,
        ).replace(
            "`phase-d-memory-rebuild-table-fill-all-runtime-prep-20260412.md`",
            "`removed-phase-d-memory-rebuild-table-fill-all-runtime-prep.md`",
            1,
        ),
    )

    assert summary["checks"]["docs_index"][
        "readme_indexes_memory_route_family_contract_truth"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False
    assert summary["stop_line"]["memory_route_family_contract_truth_ready"] is False


def test_memory_route_family_contract_truth_rejects_missing_verification_nonclaim():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove full public /api/v1/memory route-family cutover",
            "does **not** prove memory route-family state",
            1,
        ).replace(
            "This verification maps memory route-family contract truth only",
            "This verification maps memory route-family contract state only",
            1,
        ),
    )

    assert summary["checks"]["docs_index"][
        "verification_evidence_indexes_memory_route_family_audit"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False
    assert summary["stop_line"]["memory_route_family_contract_truth_ready"] is False


def test_memory_route_family_contract_truth_rejects_missing_phase_d_runtime_prep():
    module = _load_module()
    phase_d_runtime_prep = (
        REPO_ROOT / "docs/backend-rust/phase-d-memory-rebuild-table-fill-all-runtime-prep-20260412.md"
    ).read_text()
    summary = _summary(
        module,
        phase_d_runtime_prep=phase_d_runtime_prep.replace(
            "Rust mutation/audit equivalent for table-fill apply semantics",
            "Rust mutation semantics for table-fill apply semantics",
            1,
        ),
    )

    assert summary["checks"]["docs_index"][
        "phase_d_runtime_prep_indexes_table_fill_owner_flip_primitives"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False
    assert summary["stop_line"]["memory_route_family_contract_truth_ready"] is False


def test_memory_route_family_contract_truth_rejects_missing_phase_c_blockers():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
    ).read_text()
    summary = _summary(
        module,
        phase_c_blockers=blockers.replace(
            "The cutover is still intentionally narrow: `table_fill` / `all` remain",
            "The cutover is still intentionally broad: `table_fill` / `all` remain",
            1,
        ),
    )

    assert summary["checks"]["docs_index"][
        "phase_c_blockers_keeps_vectors_only_boundary_narrow"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False
    assert summary["stop_line"]["memory_route_family_contract_truth_ready"] is False
