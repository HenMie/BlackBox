from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_error_report_contract_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_error_report_contract_truth",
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
        "main_py": (REPO_ROOT / "backend/app/main.py").read_text(),
        "router": (REPO_ROOT / "backend/app/routers/error_reports.py").read_text(),
        "schema": (REPO_ROOT / "backend/app/schemas/error_log.py").read_text(),
        "service": (REPO_ROOT / "backend/app/services/error_log.py").read_text(),
        "model": (REPO_ROOT / "backend/app/models/error_log.py").read_text(),
        "fixture": module._read_json(module.ERROR_REPORT_FIXTURE),
        "contracts_rs": (REPO_ROOT / "rust/crates/api-shell/src/error_report_contracts.rs").read_text(),
        "public_error_reports_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/error_reports.rs"
        ).read_text(),
        "app_rs": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "lib_rs": (REPO_ROOT / "rust/crates/api-shell/src/lib.rs").read_text(),
        "public_route_family_fixture": module._read_json(module.PUBLIC_ROUTE_FAMILY_FIXTURE),
        "route_owner_manifest": (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_error_report_contract_truth_audit_is_ready_and_nonclaim():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "python_frontend_create_reference_not_mounted_ready": True,
        "rust_error_report_contract_ready": True,
        "route_family_boundary_ready": True,
        "docs_index_ready": True,
        "error_report_contract_truth_ready": True,
    }
    assert "not broad public /api cutover" in summary["non_claims"]
    assert "Rust-owned exact-match /api/v1/error-reports" in summary["conclusion"]
    assert "no mounted Python error-report rollback target" in summary["conclusion"]
    assert summary["error_report_current"] == {
        "error_report_current_ready": False,
        "exact_create_exception_ready": False,
        "route_family_boundary_current_ready": False,
        "cleanup_boundary_current_ready": False,
        "error_report_dependency_chain_ready": False,
        "error_report_nonclaims_preserved": False,
    }


def _error_report_summary(
    *,
    cleanup_boundary: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "exact_create_exception": {
            "ready": True,
            "evidence_ref": "error-report/exact-create-exception.json",
        },
        "route_family_boundary": {
            "ready": True,
            "evidence_ref": "error-report/route-family-boundary.json",
        },
        "cleanup_boundary": cleanup_boundary
        or {
            "ready": True,
            "evidence_ref": "error-report/python-cleanup-boundary.json",
        },
        "stop_line": stop_line
        or {
            "error_report_contract_truth_ready": True,
            "broad_api_default_unchanged": True,
            "maintenance_cleanup_boundary_preserved": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove long-tail admin error-log CRUD cutover.",
            "It does not prove broad admin/runtime transfer beyond maintenance cleanup.",
            "It does not prove broad public /api cutover.",
            "It does not prove runtime/scheduler handoff outside maintenance cleanup.",
            "It does not prove approval/review closure.",
            "It does not prove Python retirement.",
        ],
    }


def test_error_report_summary_can_satisfy_exact_create_exception_only():
    module = _load_module()
    summary = _summary(module, error_report_summary=_error_report_summary())

    assert summary["error_report_current"] == {
        "error_report_current_ready": True,
        "exact_create_exception_ready": True,
        "route_family_boundary_current_ready": True,
        "cleanup_boundary_current_ready": True,
        "error_report_dependency_chain_ready": True,
        "error_report_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["error_report_contract_truth_ready"] is True
    assert "maintenance cleanup" in summary["conclusion"]


def test_error_report_summary_rejects_missing_cleanup_boundary_evidence():
    module = _load_module()
    summary = _summary(
        module,
        error_report_summary=_error_report_summary(
            cleanup_boundary={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["error_report_current"]["cleanup_boundary_current_ready"] is False
    assert summary["error_report_current"]["error_report_current_ready"] is False
    assert summary["stop_line"]["error_report_contract_truth_ready"] is True


def test_error_report_summary_rejects_missing_broad_api_dependency():
    module = _load_module()
    summary = _summary(
        module,
        error_report_summary=_error_report_summary(
            stop_line={
                "error_report_contract_truth_ready": True,
                "broad_api_default_unchanged": False,
                "maintenance_cleanup_boundary_preserved": True,
            },
        ),
    )

    assert summary["error_report_current"][
        "error_report_dependency_chain_ready"
    ] is False
    assert summary["error_report_current"]["error_report_current_ready"] is False
    assert summary["stop_line"]["error_report_contract_truth_ready"] is True


def test_error_report_summary_rejects_cleanup_handoff_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        error_report_summary=_error_report_summary(
            non_claims=[
                "Error-report create exception proves cleanup worker ownership transfer."
            ],
        ),
    )

    assert summary["error_report_current"][
        "error_report_nonclaims_preserved"
    ] is False
    assert summary["error_report_current"]["error_report_current_ready"] is False
    assert summary["stop_line"]["error_report_contract_truth_ready"] is True


def test_error_report_contract_truth_rejects_missing_context_guard():
    module = _load_module()
    fixture = module._read_json(module.ERROR_REPORT_FIXTURE)
    fixture["constraints"]["context_must_be_object"] = False
    summary = _summary(module, fixture=fixture)

    assert summary["checks"]["rust_error_report_contracts"][
        "fixture_locks_create_success_constraints_and_cleanup_boundary"
    ] is False
    assert summary["stop_line"]["rust_error_report_contract_ready"] is False


def test_error_report_contract_truth_rejects_route_family_broad_claim():
    module = _load_module()
    matrix = module._read_json(module.PUBLIC_ROUTE_FAMILY_FIXTURE)
    for row in matrix["contracts"]:
        if row["route_family"] == "/api/v1/error-reports":
            row["parity_status"] = "all long-tail CRUD migrated"
            row["cutover_ready"] = True
            break
    summary = _summary(module, public_route_family_fixture=matrix)

    assert summary["checks"]["route_family_boundary"][
        "matrix_keeps_error_reports_as_exact_match_create_exception"
    ] is False
    assert summary["stop_line"]["route_family_boundary_ready"] is False



def test_error_report_contract_truth_rejects_approval_or_scheduler_handoff_claim():
    module = _load_module()
    matrix = module._read_json(module.PUBLIC_ROUTE_FAMILY_FIXTURE)
    for row in matrix["contracts"]:
        if row["route_family"] == "/api/v1/error-reports":
            row["readiness_mode"] = "rust_owner"
            row["route_owner_approval"] = "approved"
            row["shadow_review_approval"] = "approved"
            row["scheduler_owner"] = "Rust"
            break
    summary = _summary(module, public_route_family_fixture=matrix)

    assert summary["checks"]["route_family_boundary"][
        "matrix_keeps_error_reports_as_exact_match_create_exception"
    ] is False
    assert summary["stop_line"]["route_family_boundary_ready"] is False

def test_error_report_contract_truth_requires_docs_nonclaim_index():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    before_section, heading, section_and_after = verification.partition(
        "## Error report contract truth audit"
    )
    assert heading
    verification_without_broad_nonclaim = (
        before_section
        + heading
        + section_and_after.replace(
            "does **not** prove broad public `/api` cutover",
            "proves broad public `/api` cutover",
            1,
        )
    )
    summary = _summary(module, verification_evidence=verification_without_broad_nonclaim)

    assert summary["checks"]["docs_index"][
        "verification_evidence_indexes_error_report_contract_nonclaim"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False


def test_error_report_contract_truth_keeps_cleanup_narrow_in_readiness_conclusion():
    module = _load_module()
    summary = _summary(module)

    assert "cleanup" not in summary["stop_line"]
    assert "maintenance cleanup" in summary["conclusion"]
    assert "runtime/scheduler handoff outside maintenance cleanup" in summary["conclusion"]
    assert "cleanup ownership transfer" not in summary["conclusion"]
