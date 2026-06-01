from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_restore_closeout_plan_parity_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_restore_closeout_plan_parity_truth",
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
        "rust_restore_closeout_plan": (
            REPO_ROOT / "rust/crates/api-shell/src/restore_closeout_plan.rs"
        ).read_text(),
        "api_shell_app_rs": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "candidate_write_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
        ).read_text(),
        "python_backup_service": (REPO_ROOT / "backend/app/services/backup.py").read_text(),
        "python_rust_candidate_write_tests": (
            REPO_ROOT / "backend/tests/unit/services/test_rust_candidate_write.py"
        ).read_text(),
        "python_backup_service_tests": (
            REPO_ROOT / "backend/tests/unit/services/test_backup_service.py"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_restore_closeout_plan_parity_truth_ready_but_live_handoff_false():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "rust_closeout_plan_shape_ready": True,
        "rust_closeout_plan_route_ready": True,
        "rust_restore_runtime_closeout_path_ready": True,
        "python_closeout_plan_guard_ready": True,
        "closeout_plan_test_coverage_ready": True,
        "docs_index_ready": True,
        "restore_closeout_plan_parity_truth_ready": True,
    }
    assert summary["restore_closeout_plan_gates"] == {
        "restore_closeout_plan_parity_truth_ready": True,
        "restore_status_closeout_parity_plan_ready": True,
        "restore_status_closeout_parity_ready": False,
        "restore_executor_live_handoff_ready": False,
        "python_old_restore_consumer_shutdown_proof_ready": False,
        "queue_drain_no_dual_consumer_observation_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "python_retirement_ready": False,
    }
    assert "plan/parity evidence only" in summary["conclusion"]
    assert "remain false" in summary["conclusion"]


def test_missing_rust_error_truncation_fails_closeout_plan_shape():
    module = _load_module()
    rust_plan = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_closeout_plan.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_restore_closeout_plan=rust_plan.replace(".take(500)", ".take(999)"),
    )

    assert summary["checks"]["rust_closeout_plan"][
        "rust_plans_completed_and_failed_job_closeout_shapes"
    ] is False
    assert summary["stop_line"]["rust_closeout_plan_shape_ready"] is False
    assert summary["stop_line"]["restore_closeout_plan_parity_truth_ready"] is False


def test_missing_internal_route_fails_closeout_plan_route():
    module = _load_module()
    app_source = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        api_shell_app_rs=app_source.replace(
            '"/_internal/candidate-write/restore/closeout-plan"',
            '"/_internal/candidate-write/restore/closeout-plan-removed"',
        ),
    )

    assert summary["checks"]["rust_closeout_plan_route"][
        "internal_candidate_write_route_exposes_closeout_plan_only"
    ] is False
    assert summary["stop_line"]["rust_closeout_plan_route_ready"] is False
    assert summary["stop_line"]["restore_closeout_plan_parity_truth_ready"] is False


def test_missing_python_identity_validation_fails_closeout_guard():
    module = _load_module()
    backup_source = (REPO_ROOT / "backend/app/services/backup.py").read_text()
    summary = _summary(
        module,
        python_backup_service=backup_source.replace(
            'payload["user_id"] != str(user_id)',
            'False  # identity check removed',
        ),
    )

    assert summary["checks"]["python_closeout_plan_guard"][
        "python_validates_exact_closeout_plan_shape_and_identity"
    ] is False
    assert summary["stop_line"]["python_closeout_plan_guard_ready"] is False
    assert summary["stop_line"]["restore_closeout_plan_parity_truth_ready"] is False


def test_missing_rust_runtime_closeout_plan_usage_fails_truth():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "plan_restore_runtime_closeout_for_task",
            "plan_restore_runtime_closeout_bypassed",
            2,
        ),
    )

    assert summary["checks"]["rust_restore_runtime_closeout_path"][
        "rust_restore_runtime_completion_uses_shared_closeout_plan"
    ] is False
    assert summary["stop_line"]["rust_restore_runtime_closeout_path_ready"] is False
    assert summary["stop_line"]["restore_closeout_plan_parity_truth_ready"] is False


def test_docs_missing_nonclaim_fails_closeout_plan_truth():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove live restore/import status closeout handoff",
            "live closeout handoff described elsewhere",
        ),
    )

    assert summary["checks"]["docs"][
        "verification_indexes_closeout_plan_command_and_false_live_gates"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False
    assert summary["stop_line"]["restore_closeout_plan_parity_truth_ready"] is False
