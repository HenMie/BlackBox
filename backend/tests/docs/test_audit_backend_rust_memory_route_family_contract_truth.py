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
        "memory_router": (REPO_ROOT / "backend/app/routers/memory.py").read_text(),
        "retrieve_fixture": (REPO_ROOT / "backend/tests/fixtures/rust_parity/memory_retrieve_contracts.json").read_text(),
        "table_fill_fixture": (REPO_ROOT / "backend/tests/fixtures/rust_parity/memory_table_fill_http_error_contracts.json").read_text(),
        "public_route_family_fixture": module.PUBLIC_ROUTE_FAMILY_FIXTURE.read_text(),
        "runtime_domain_ownership": (REPO_ROOT / "rust/crates/api-shell/src/runtime_domain_ownership.rs").read_text(),
        "runtime_job_queue_contracts": (REPO_ROOT / "rust/crates/api-shell/src/runtime_job_queue_contracts.rs").read_text(),
        "memory_rebuild_contract_catalog": (REPO_ROOT / "rust/crates/api-shell/src/async_job_memory_rebuild_contract_catalog.rs").read_text(),
        "memory_rag": (REPO_ROOT / "rust/crates/memory-rag/src/lib.rs").read_text(),
        "runtime_kernel_tests": (REPO_ROOT / "rust/crates/runtime-kernel/tests/memory_retrieve_contracts.rs").read_text(),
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

    assert summary["stop_line"] == {
        "contract_fixture_ready": True,
        "rust_contract_surface_ready": True,
        "memory_public_handler_prep_ready": True,
        "memory_truth_ready": True,
        "docs_index_ready": True,
        "memory_route_family_contract_truth_ready": True,
    }
    assert "public /api/v1/memory python-owned" in summary["conclusion"].lower()
    assert "table_fill/all" in summary["conclusion"].lower()
    assert "not public /api/v1/memory cutover" in summary["non_claims"]


def test_memory_route_family_contract_truth_rejects_public_owner_claim():
    module = _load_module()
    fixture = module._read_json(
        REPO_ROOT / "backend/tests/fixtures/rust_parity/memory_route_family_contracts.json"
    )
    fixture["surfaces"][0]["traffic_owner"] = "Rust"
    summary = _summary(module, fixture=json.dumps(fixture))

    assert summary["stop_line"]["contract_fixture_ready"] is False
    assert summary["stop_line"]["memory_route_family_contract_truth_ready"] is False


def test_memory_route_family_contract_truth_rejects_memory_public_route_mount():
    module = _load_module()
    public_mod = (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text()
    summary = _summary(
        module,
        rust_public_api_mod=public_mod
        + '\n.route("/api/v1/memory/vectors/{character_id}", get(memory::list_vectors))\n',
    )

    assert summary["checks"]["memory_public_handler_prep"][
        "rust_memory_vector_public_handler_prep_is_unmounted_and_guarded"
    ] is False
    assert summary["stop_line"]["memory_public_handler_prep_ready"] is False


def test_memory_route_family_contract_truth_rejects_missing_db_boundary_guard():
    module = _load_module()
    memory_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/memory.rs").read_text()
    expected_check_by_sentinel = {
        "list_memory_vectors_valid_request_reaches_db_pool_boundary": (
            "rust_memory_vector_public_handler_prep_is_unmounted_and_guarded"
        ),
        "list_memory_vectors_page_valid_request_reaches_db_pool_boundary": (
            "rust_memory_vector_public_handler_prep_is_unmounted_and_guarded"
        ),
        "list_table_schemes_valid_request_reaches_db_pool_boundary": (
            "rust_memory_table_scheme_list_prep_is_existing_rows_only_and_unmounted"
        ),
        "list_table_fill_schemes_valid_request_reaches_db_pool_boundary": (
            "rust_memory_table_fill_scheme_list_prep_is_existing_rows_only_and_unmounted"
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

        assert summary["checks"]["memory_public_handler_prep"][check_name] is False
        assert summary["stop_line"]["memory_public_handler_prep_ready"] is False


def test_memory_route_family_contract_truth_rejects_missing_response_shape_guard():
    module = _load_module()
    memory_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/memory.rs").read_text()
    expected_check_by_sentinel = {
        "memory_vector_public_handler_prep_matches_python_response_shape": (
            "rust_memory_vector_public_handler_prep_is_unmounted_and_guarded"
        ),
        "table_scheme_public_handler_prep_matches_python_response_shape": (
            "rust_memory_table_scheme_list_prep_is_existing_rows_only_and_unmounted"
        ),
        "table_fill_scheme_public_handler_prep_matches_python_response_shape": (
            "rust_memory_table_fill_scheme_list_prep_is_existing_rows_only_and_unmounted"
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

        assert summary["checks"]["memory_public_handler_prep"][check_name] is False
        assert summary["stop_line"]["memory_public_handler_prep_ready"] is False


def test_memory_route_family_contract_truth_rejects_missing_read_only_query_guard():
    module = _load_module()
    memory_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/memory.rs").read_text()
    expected_check_by_sentinel = {
        "memory_vector_public_handler_prep_names_read_only_query_shape": (
            "rust_memory_vector_public_handler_prep_is_unmounted_and_guarded"
        ),
        "table_scheme_public_handler_prep_is_existing_rows_read_only_query_shape": (
            "rust_memory_table_scheme_list_prep_is_existing_rows_only_and_unmounted"
        ),
        "table_fill_scheme_public_handler_prep_is_existing_rows_read_only_query_shape": (
            "rust_memory_table_fill_scheme_list_prep_is_existing_rows_only_and_unmounted"
        ),
    }

    for sentinel, check_name in expected_check_by_sentinel.items():
        summary = _summary(
            module,
            memory_public_api_rs=memory_rs.replace(
                sentinel,
                "memory_read_only_query_guard_removed",
                1,
            ),
        )

        assert summary["checks"]["memory_public_handler_prep"][check_name] is False
        assert summary["stop_line"]["memory_public_handler_prep_ready"] is False


def test_memory_route_family_contract_truth_rejects_contract_surface_cutover_drift():
    module = _load_module()
    contracts_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_route_family_contracts.rs"
    ).read_text()
    summary = _summary(
        module,
        contracts_rs=contracts_rs.replace(
            "memory_route_family_contracts_keep_f_d_prep_below_public_cutover",
            "memory_route_family_contracts_claim_f_d_public_cutover",
            1,
        ),
    )

    assert summary["checks"]["rust_contract_surface"][
        "rust_contract_module_matches_fixture_and_stop_lines"
    ] is False
    assert summary["stop_line"]["rust_contract_surface_ready"] is False
