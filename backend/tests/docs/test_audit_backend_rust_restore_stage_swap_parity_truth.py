from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_restore_stage_swap_parity_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_restore_stage_swap_parity_truth",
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
        "rust_restore_archive_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
        ).read_text(),
        "api_shell_app_rs": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "candidate_write_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
        ).read_text(),
        "python_backup_restore_service": (
            REPO_ROOT / "backend/app/services/backup_restore.py"
        ).read_text(),
        "python_rust_candidate_write": (
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        "python_backup_restore_tests": (
            REPO_ROOT / "backend/tests/unit/services/test_backup_restore_service.py"
        ).read_text(),
        "python_rust_candidate_write_tests": (
            REPO_ROOT / "backend/tests/unit/services/test_rust_candidate_write.py"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_restore_stage_swap_parity_truth_ready_but_live_handoff_false():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "rust_stage_swap_helper_ready": True,
        "rust_stage_swap_routes_ready": True,
        "restore_runtime_upload_effect_response_ready": True,
        "python_stage_swap_guard_ready": True,
        "stage_swap_test_coverage_ready": True,
        "docs_index_ready": True,
        "restore_stage_swap_parity_truth_ready": True,
    }
    assert summary["restore_stage_swap_gates"] == {
        "restore_stage_swap_parity_truth_ready": True,
        "stage_and_swap_parity_plan_ready": True,
        "stage_and_swap_parity_ready": False,
        "uploads_extraction_owner_transfer_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "python_retirement_ready": False,
    }
    assert summary["restore_stage_swap_current"] == {
        "restore_stage_swap_parity_current_ready": False,
        "stage_and_swap_parity_ready": False,
        "restore_import_identity_echo_ready": False,
        "python_fallback_visibility_ready": False,
        "restore_stage_swap_dependency_chain_ready": False,
        "restore_stage_swap_nonclaims_preserved": False,
    }
    assert "plan/parity evidence only" in summary["conclusion"]
    assert "remain false" in summary["conclusion"]


def _restore_stage_swap_summary(
    *,
    stage_and_swap_parity: dict | None = None,
    restore_import_identity_echo: dict | None = None,
    python_fallback_visibility: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    evidence = {
        "ready": True,
        "evidence_ref": "restore-stage-swap-parity/evidence.json",
    }
    return {
        "stage_and_swap_parity": stage_and_swap_parity or dict(evidence),
        "restore_import_identity_echo": restore_import_identity_echo
        or dict(evidence),
        "python_fallback_visibility": python_fallback_visibility or dict(evidence),
        "stop_line": stop_line
        or {
            "restore_stage_swap_parity_truth_ready": True,
            "stage_and_swap_parity_plan_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove live uploads extraction owner transfer.",
            "It does not prove restore runtime handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove Python retirement.",
        ],
    }


def test_restore_stage_swap_summary_can_satisfy_parity_gate_only():
    module = _load_module()
    summary = _summary(
        module,
        restore_stage_swap_summary=_restore_stage_swap_summary(),
    )

    assert summary["restore_stage_swap_current"] == {
        "restore_stage_swap_parity_current_ready": True,
        "stage_and_swap_parity_ready": True,
        "restore_import_identity_echo_ready": True,
        "python_fallback_visibility_ready": True,
        "restore_stage_swap_dependency_chain_ready": True,
        "restore_stage_swap_nonclaims_preserved": True,
    }
    assert summary["restore_stage_swap_gates"]["stage_and_swap_parity_ready"] is True
    assert summary["restore_stage_swap_gates"][
        "uploads_extraction_owner_transfer_ready"
    ] is False
    assert summary["restore_stage_swap_gates"][
        "restore_runtime_handoff_ready"
    ] is False


def test_restore_stage_swap_summary_rejects_missing_parity_evidence():
    module = _load_module()
    summary = _summary(
        module,
        restore_stage_swap_summary=_restore_stage_swap_summary(
            stage_and_swap_parity={
                "ready": True,
                "evidence_ref": "",
            },
        ),
    )

    assert summary["restore_stage_swap_current"][
        "stage_and_swap_parity_ready"
    ] is False
    assert summary["restore_stage_swap_current"][
        "restore_stage_swap_parity_current_ready"
    ] is False


def test_restore_stage_swap_summary_rejects_missing_plan_dependency():
    module = _load_module()
    summary = _summary(
        module,
        restore_stage_swap_summary=_restore_stage_swap_summary(
            stop_line={
                "restore_stage_swap_parity_truth_ready": True,
                "stage_and_swap_parity_plan_ready": False,
            },
        ),
    )

    assert summary["restore_stage_swap_current"][
        "restore_stage_swap_dependency_chain_ready"
    ] is False
    assert summary["restore_stage_swap_current"][
        "restore_stage_swap_parity_current_ready"
    ] is False


def test_restore_stage_swap_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        restore_stage_swap_summary=_restore_stage_swap_summary(
            non_claims=["Uploads extraction owner transfer is complete."],
        ),
    )

    assert summary["restore_stage_swap_current"][
        "restore_stage_swap_nonclaims_preserved"
    ] is False
    assert summary["restore_stage_swap_current"][
        "restore_stage_swap_parity_current_ready"
    ] is False


def test_missing_rust_preflight_before_touching_scratch_fails_helper_gate():
    module = _load_module()
    rust_source = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_archive.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_restore_archive_rs=rust_source.replace(
            "let inspection = inspect_restore_archive(archive_path)?;",
            "let inspection = RestoreArchiveInspection::default();",
        ),
    )

    assert summary["checks"]["rust_stage_swap_helper"][
        "rust_stage_helper_preflights_archive_before_touching_scratch_or_uploads"
    ] is False
    assert summary["stop_line"]["rust_stage_swap_helper_ready"] is False
    assert summary["stop_line"]["restore_stage_swap_parity_truth_ready"] is False


def test_missing_import_upload_stage_route_fails_route_gate():
    module = _load_module()
    app_source = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        api_shell_app_rs=app_source.replace(
            '"/_internal/candidate-write/restore/import-upload-stage"',
            '"/_internal/candidate-write/restore/import-upload-stage-removed"',
        ),
    )

    assert summary["checks"]["rust_stage_swap_routes"][
        "internal_candidate_write_routes_expose_restore_and_import_upload_stage"
    ] is False
    assert summary["stop_line"]["rust_stage_swap_routes_ready"] is False
    assert summary["stop_line"]["restore_stage_swap_parity_truth_ready"] is False


def test_missing_runtime_upload_effect_response_fails_restore_runtime_effect_gate():
    module = _load_module()
    source = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=source.replace(
            "pub staged_upload_files: Vec<String>",
            "pub upload_effects_removed: Vec<String>",
        ),
    )

    assert summary["checks"]["restore_runtime_upload_effect_response"][
        "restore_execute_response_carries_upload_stage_effects"
    ] is False
    assert summary["stop_line"]["restore_runtime_upload_effect_response_ready"] is False
    assert summary["stop_line"]["restore_stage_swap_parity_truth_ready"] is False


def test_missing_python_visible_file_guard_fails_python_stage_swap_gate():
    module = _load_module()
    restore_source = (
        REPO_ROOT / "backend/app/services/backup_restore.py"
    ).read_text()
    summary = _summary(
        module,
        python_backup_restore_service=restore_source.replace(
            "if not candidate_path.is_relative_to(uploads_root):",
            "if False:",
        ),
    )

    assert summary["checks"]["python_stage_swap_guard"][
        "python_confirms_staged_files_visible_under_uploads_before_skipping_fallback"
    ] is False
    assert summary["stop_line"]["python_stage_swap_guard_ready"] is False
    assert summary["stop_line"]["restore_stage_swap_parity_truth_ready"] is False


def test_missing_restore_stage_visibility_regression_test_fails_coverage_gate():
    module = _load_module()
    tests_source = (
        REPO_ROOT / "backend/tests/unit/services/test_backup_restore_service.py"
    ).read_text()
    summary = _summary(
        module,
        python_backup_restore_tests=tests_source.replace(
            "test_candidate_restore_upload_stage_falls_back_when_staged_files_are_not_visible",
            "test_candidate_restore_upload_stage_visibility_case_removed",
        ),
    )

    assert summary["checks"]["tests"][
        "backup_restore_tests_cover_invalid_identity_drift_invisible_and_visible_restore_stage"
    ] is False
    assert summary["stop_line"]["stage_swap_test_coverage_ready"] is False
    assert summary["stop_line"]["restore_stage_swap_parity_truth_ready"] is False


def test_docs_missing_false_live_gate_fails_stage_swap_truth():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "stage_and_swap_parity_ready=false",
            "stage_and_swap_parity_ready=true",
        ),
    )

    assert summary["checks"]["docs"][
        "verification_indexes_stage_swap_command_and_false_live_gates"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False
    assert summary["stop_line"]["restore_stage_swap_parity_truth_ready"] is False
