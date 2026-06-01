from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_backup_public_helper_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_backup_public_helper_truth",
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
        "backup_router": (REPO_ROOT / "backend/app/routers/backup.py").read_text(),
        "backup_router_tests": (
            REPO_ROOT / "backend/tests/api/test_backup_router.py"
        ).read_text(),
        "rust_candidate_write": (
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        "rust_api_app": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "rust_public_backup_api": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/backup.rs"
        ).read_text(),
        "rust_public_api_mod": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "rust_contract_texts": {
            "export_start": (
                REPO_ROOT / "rust/crates/api-shell/src/async_job_export_start.rs"
            ).read_text(),
            "restore_start": (
                REPO_ROOT / "rust/crates/api-shell/src/async_job_restore_start.rs"
            ).read_text(),
            "import_success": (
                REPO_ROOT / "rust/crates/api-shell/src/async_job_import_success.rs"
            ).read_text(),
            "export_download_not_ready": (
                REPO_ROOT
                / "rust/crates/api-shell/src/async_job_export_download_not_ready.rs"
            ).read_text(),
            "export_download_missing_file": (
                REPO_ROOT
                / "rust/crates/api-shell/src/async_job_export_download_missing_file.rs"
            ).read_text(),
            "import_error": (
                REPO_ROOT / "rust/crates/api-shell/src/async_job_import_error.rs"
            ).read_text(),
            "restore_error": (
                REPO_ROOT / "rust/crates/api-shell/src/async_job_restore_error.rs"
            ).read_text(),
        },
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_backup_public_helper_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "backup_router_ready": True,
        "rust_candidate_write_ready": True,
        "rust_api_app_ready": True,
        "rust_contracts_ready": True,
        "rust_public_api_ready": True,
        "route_owner_manifest_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "backup_public_helper_truth_ready": True,
    }
    assert "backup public-helper truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert summary["backup_public_helper_current"] == {
        "backup_public_helper_current_ready": False,
        "helper_materializers_current_ready": False,
        "route_owner_boundary_current_ready": False,
        "write_runtime_storage_boundary_ready": False,
        "backup_public_helper_dependency_chain_ready": False,
        "backup_public_helper_nonclaims_preserved": False,
    }


def _backup_public_helper_summary(
    *,
    helper_materializers: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "helper_materializers": helper_materializers
        or {
            "ready": True,
            "evidence_ref": "backup-public-helper/helper-materializers.json",
        },
        "route_owner_boundary": {
            "ready": True,
            "evidence_ref": "backup-public-helper/route-owner-boundary.json",
        },
        "write_runtime_storage_boundary": {
            "ready": True,
            "evidence_ref": (
                "backup-public-helper/write-runtime-storage-boundary.json"
            ),
        },
        "stop_line": stop_line
        or {
            "backup_public_helper_truth_ready": True,
            "backup_public_read_gateway_ready": True,
            "write_runtime_storage_boundaries_preserved": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove backup/export/restore write ownership handoff.",
            "It does not prove backup/export/restore runtime ownership handoff.",
            (
                "It does not prove export file-serving or archive/storage "
                "ownership handoff."
            ),
            "It does not prove restore/import executor handoff.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement.",
        ],
    }


def test_backup_public_helper_summary_can_satisfy_current_gate_only():
    module = _load_module()
    summary = _summary(
        module,
        backup_public_helper_summary=_backup_public_helper_summary(),
    )

    assert summary["backup_public_helper_current"] == {
        "backup_public_helper_current_ready": True,
        "helper_materializers_current_ready": True,
        "route_owner_boundary_current_ready": True,
        "write_runtime_storage_boundary_ready": True,
        "backup_public_helper_dependency_chain_ready": True,
        "backup_public_helper_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["backup_public_helper_truth_ready"] is True
    assert "backup public-helper truth is now explicit" in summary[
        "conclusion"
    ].lower()


def test_backup_public_helper_summary_rejects_missing_materializer_evidence():
    module = _load_module()
    summary = _summary(
        module,
        backup_public_helper_summary=_backup_public_helper_summary(
            helper_materializers={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["backup_public_helper_current"][
        "helper_materializers_current_ready"
    ] is False
    assert summary["backup_public_helper_current"][
        "backup_public_helper_current_ready"
    ] is False
    assert summary["stop_line"]["backup_public_helper_truth_ready"] is True


def test_backup_public_helper_summary_rejects_missing_backup_read_dependency():
    module = _load_module()
    summary = _summary(
        module,
        backup_public_helper_summary=_backup_public_helper_summary(
            stop_line={
                "backup_public_helper_truth_ready": True,
                "backup_public_read_gateway_ready": False,
                "write_runtime_storage_boundaries_preserved": True,
            },
        ),
    )

    assert summary["backup_public_helper_current"][
        "backup_public_helper_dependency_chain_ready"
    ] is False
    assert summary["backup_public_helper_current"][
        "backup_public_helper_current_ready"
    ] is False
    assert summary["stop_line"]["backup_public_helper_truth_ready"] is True


def test_backup_public_helper_summary_rejects_write_owner_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        backup_public_helper_summary=_backup_public_helper_summary(
            non_claims=[
                (
                    "Backup public-helper evidence proves backup/export/restore "
                    "write ownership handoff."
                )
            ],
        ),
    )

    assert summary["backup_public_helper_current"][
        "backup_public_helper_nonclaims_preserved"
    ] is False
    assert summary["backup_public_helper_current"][
        "backup_public_helper_current_ready"
    ] is False
    assert summary["stop_line"]["backup_public_helper_truth_ready"] is True


def test_backup_router_missing_export_start_helper_fails_audit():
    module = _load_module()
    backup_router = (REPO_ROOT / "backend/app/routers/backup.py").read_text()
    summary = _summary(
        module,
        backup_router=backup_router.replace(
            "await materialize_candidate_export_start_response(job_id=str(job_id))",
            "{}",
        ),
    )

    assert summary["stop_line"]["backup_router_ready"] is False
    assert summary["stop_line"]["backup_public_helper_truth_ready"] is False


def test_backup_router_missing_start_response_identity_validation_fails_audit():
    module = _load_module()
    backup_router = (REPO_ROOT / "backend/app/routers/backup.py").read_text()
    summary = _summary(
        module,
        backup_router=backup_router.replace(
            "job_id = _validate_candidate_restore_start_payload(rust_payload)",
            "job_id = uuid.UUID(str(rust_payload.get(\"job_id\")))",
            1,
        ),
    )

    assert summary["stop_line"]["backup_router_ready"] is False
    assert summary["stop_line"]["backup_public_helper_truth_ready"] is False


def test_backup_router_tests_missing_start_type_regression_fails_audit():
    module = _load_module()
    backup_router_tests = (
        REPO_ROOT / "backend/tests/api/test_backup_router.py"
    ).read_text()
    summary = _summary(
        module,
        backup_router_tests=backup_router_tests.replace(
            "test_candidate_start_payload_rejects_non_string_fields",
            "removed_start_payload_type_regression",
            1,
        ),
    )

    assert summary["stop_line"]["backup_router_ready"] is False
    assert summary["stop_line"]["backup_public_helper_truth_ready"] is False


def test_backup_router_missing_candidate_start_string_helper_fails_audit():
    module = _load_module()
    backup_router = (REPO_ROOT / "backend/app/routers/backup.py").read_text()
    summary = _summary(
        module,
        backup_router=backup_router.replace(
            "def _candidate_start_string(",
            "def _candidate_start_string_removed(",
            1,
        ),
    )

    assert summary["stop_line"]["backup_router_ready"] is False
    assert summary["stop_line"]["backup_public_helper_truth_ready"] is False


def test_backup_router_missing_candidate_start_db_identity_guard_fails_audit():
    module = _load_module()
    backup_router = (REPO_ROOT / "backend/app/routers/backup.py").read_text()
    summary = _summary(
        module,
        backup_router=backup_router.replace(
            "async def _validate_candidate_start_job_identity(",
            "async def _validate_candidate_start_job_identity_removed(",
            1,
        ),
    )

    assert summary["stop_line"]["backup_router_ready"] is False
    assert summary["stop_line"]["backup_public_helper_truth_ready"] is False


def test_backup_router_tests_missing_start_identity_regressions_fail_audit():
    module = _load_module()
    backup_router_tests = (
        REPO_ROOT / "backend/tests/api/test_backup_router.py"
    ).read_text()
    summary = _summary(
        module,
        backup_router_tests=backup_router_tests.replace(
            "test_trigger_export_candidate_write_rejects_invalid_persisted_start_job_identity",
            "removed_export_start_identity_regression",
            1,
        ),
    )

    assert summary["stop_line"]["backup_router_ready"] is False
    assert summary["stop_line"]["backup_public_helper_truth_ready"] is False


def test_backup_router_missing_exact_start_key_validation_fails_audit():
    module = _load_module()
    backup_router = (REPO_ROOT / "backend/app/routers/backup.py").read_text()
    summary = _summary(
        module,
        backup_router=backup_router.replace(
            "set(payload.keys()) != expected_keys",
            "False",
            1,
        ),
    )

    assert summary["stop_line"]["backup_router_ready"] is False
    assert summary["stop_line"]["backup_public_helper_truth_ready"] is False


def test_rust_candidate_write_missing_restore_start_endpoint_fails_audit():
    module = _load_module()
    rust_candidate_write = (
        REPO_ROOT / "backend/app/services/rust_candidate_write.py"
    ).read_text()
    summary = _summary(
        module,
        rust_candidate_write=rust_candidate_write.replace(
            "\"/_internal/backup/restore-start/materialize\"",
            "\"/_internal/backup/restore-start/removed\"",
        ),
    )

    assert summary["stop_line"]["rust_candidate_write_ready"] is False
    assert summary["stop_line"]["backup_public_helper_truth_ready"] is False


def test_rust_api_app_missing_restore_start_route_fails_audit():
    module = _load_module()
    rust_api_app = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            "\"/_internal/backup/restore-start/materialize\"",
            "\"/_internal/backup/restore-start/removed\"",
        ),
    )

    assert summary["stop_line"]["rust_api_app_ready"] is False
    assert summary["stop_line"]["backup_public_helper_truth_ready"] is False


def test_rust_public_api_missing_backup_read_route_registration_fails_audit():
    module = _load_module()
    public_api_mod = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_public_api_mod=public_api_mod.replace(
            '.route("/api/v1/data/backups", get(backup::get_backup_list))',
            "",
        ),
    )

    assert summary["stop_line"]["rust_public_api_ready"] is False
    assert summary["stop_line"]["backup_public_helper_truth_ready"] is False


def test_phase5_missing_backup_public_helper_audit_reference_fails_audit():
    module = _load_module()
    phase5_blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=phase5_blockers.replace(
            "scripts/audit_backend_rust_backup_public_helper_truth.py",
            "removed_backup_public_helper_truth.py",
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["backup_public_helper_truth_ready"] is False


def test_readme_missing_backup_public_helper_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "The backup public-helper truth audit is **not** backup/export/restore write\n  ownership handoff",
            "The backup helper audit is not write ownership handoff",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["backup_public_helper_truth_ready"] is False


def test_verification_missing_restore_executor_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove restore/import executor handoff",
            "does **not** prove restore state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["backup_public_helper_truth_ready"] is False
