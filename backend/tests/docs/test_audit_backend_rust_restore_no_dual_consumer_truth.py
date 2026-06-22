from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_restore_no_dual_consumer_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_restore_no_dual_consumer_truth",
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
        "config": (REPO_ROOT / "backend/app/config.py").read_text(),
        "backup_service": (REPO_ROOT / "backend/app/services/backup.py").read_text(),
        "backup_service_tests": (
            REPO_ROOT / "backend/tests/unit/services/test_backup_service.py"
        ).read_text(),
        "rust_candidate_write": (
            REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
        ).read_text(),
        "runtime_job_queue_contracts": (
            REPO_ROOT / "rust/crates/api-shell/src/runtime_job_queue_contracts.rs"
        ).read_text(),
        "storage_artifact_handoff_contracts": (
            REPO_ROOT / "rust/crates/api-shell/src/storage_artifact_handoff_contracts.rs"
        ).read_text(),
        "verification_evidence": (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_restore_no_dual_consumer_truth_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "py_guard_ready": True,
        "rust_slice_ready": True,
        "verification_evidence_ready": True,
        "readme_ready": True,
        "restore_no_dual_consumer_truth_ready": True,
    }
    assert summary["restore_worker_handoff_gates"] == {
        "restore_no_dual_consumer_guard_ready": True,
        "python_old_restore_consumer_shutdown_guard_ready": True,
        "python_old_restore_consumer_shutdown_proof_ready": False,
        "queue_drain_no_dual_consumer_observation_ready": False,
        "restore_executor_live_handoff_ready": False,
        "restore_runtime_handoff_ready": False,
    }
    assert summary["restore_no_dual_consumer_current"] == {
        "restore_no_dual_consumer_current_ready": False,
        "restore_executor_live_handoff_ready": False,
        "python_old_restore_consumer_shutdown_proof_ready": False,
        "queue_drain_no_dual_consumer_observation_ready": False,
        "restore_no_dual_consumer_dependency_chain_ready": False,
        "restore_no_dual_consumer_nonclaims_preserved": False,
    }
    assert "Restore no-dual-consumer guard truth is explicit and executable" in summary["conclusion"]
    assert "unit-level guard evidence only" in summary["conclusion"]


def _restore_no_dual_consumer_summary(
    *,
    restore_executor_live_handoff: dict | None = None,
    python_old_restore_consumer_shutdown_proof: dict | None = None,
    queue_drain_no_dual_consumer_observation: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    evidence = {
        "ready": True,
        "evidence_ref": "restore-no-dual-consumer/evidence.json",
    }
    return {
        "restore_executor_live_handoff": restore_executor_live_handoff
        or dict(evidence),
        "python_old_restore_consumer_shutdown_proof": (
            python_old_restore_consumer_shutdown_proof or dict(evidence)
        ),
        "queue_drain_no_dual_consumer_observation": (
            queue_drain_no_dual_consumer_observation or dict(evidence)
        ),
        "stop_line": stop_line
        or {
            "restore_no_dual_consumer_truth_ready": True,
            "restore_no_dual_consumer_guard_ready": True,
            "python_old_restore_consumer_shutdown_guard_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove restore runtime handoff.",
            "It does not prove restore/import closeout handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove Python retirement.",
        ],
    }


def test_restore_no_dual_consumer_summary_can_satisfy_live_observation_gates_only():
    module = _load_module()
    summary = _summary(
        module,
        restore_no_dual_consumer_summary=_restore_no_dual_consumer_summary(),
    )

    assert summary["restore_no_dual_consumer_current"] == {
        "restore_no_dual_consumer_current_ready": True,
        "restore_executor_live_handoff_ready": True,
        "python_old_restore_consumer_shutdown_proof_ready": True,
        "queue_drain_no_dual_consumer_observation_ready": True,
        "restore_no_dual_consumer_dependency_chain_ready": True,
        "restore_no_dual_consumer_nonclaims_preserved": True,
    }
    assert summary["restore_worker_handoff_gates"][
        "restore_executor_live_handoff_ready"
    ] is True
    assert summary["restore_worker_handoff_gates"][
        "restore_runtime_handoff_ready"
    ] is False


def test_restore_no_dual_consumer_summary_rejects_missing_executor_evidence():
    module = _load_module()
    summary = _summary(
        module,
        restore_no_dual_consumer_summary=_restore_no_dual_consumer_summary(
            restore_executor_live_handoff={
                "ready": True,
                "evidence_ref": "",
            },
        ),
    )

    assert summary["restore_no_dual_consumer_current"][
        "restore_executor_live_handoff_ready"
    ] is False
    assert summary["restore_no_dual_consumer_current"][
        "restore_no_dual_consumer_current_ready"
    ] is False
    assert summary["restore_worker_handoff_gates"][
        "restore_runtime_handoff_ready"
    ] is False


def test_restore_no_dual_consumer_summary_rejects_missing_guard_dependency():
    module = _load_module()
    summary = _summary(
        module,
        restore_no_dual_consumer_summary=_restore_no_dual_consumer_summary(
            stop_line={
                "restore_no_dual_consumer_truth_ready": True,
                "restore_no_dual_consumer_guard_ready": True,
                "python_old_restore_consumer_shutdown_guard_ready": False,
            },
        ),
    )

    assert summary["restore_no_dual_consumer_current"][
        "restore_no_dual_consumer_dependency_chain_ready"
    ] is False
    assert summary["restore_no_dual_consumer_current"][
        "restore_no_dual_consumer_current_ready"
    ] is False


def test_restore_no_dual_consumer_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        restore_no_dual_consumer_summary=_restore_no_dual_consumer_summary(
            non_claims=["Restore runtime handoff is complete."],
        ),
    )

    assert summary["restore_no_dual_consumer_current"][
        "restore_no_dual_consumer_nonclaims_preserved"
    ] is False
    assert summary["restore_no_dual_consumer_current"][
        "restore_no_dual_consumer_current_ready"
    ] is False


def test_restore_python_guard_missing_mode_flag_fails_audit():
    module = _load_module()
    config = (REPO_ROOT / "backend/app/config.py").read_text()
    summary = _summary(
        module,
        config=config.replace(
            "RUST_RESTORE_EXECUTOR_ENABLED: bool = True",
            "RUST_RESTORE_EXECUTOR_ENABLED: bool = False",
            1,
        ),
    )

    assert summary["stop_line"]["py_guard_ready"] is False
    assert summary["stop_line"]["restore_no_dual_consumer_truth_ready"] is False


def test_restore_skip_reason_removed_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()
    summary = _summary(
        module,
        backup_service=backup_service.replace(
            '"reason": "rust_restore_executor_enabled"',
            '"reason": "other_enablement"',
            1,
        ),
    )

    assert summary["stop_line"]["py_guard_ready"] is False
    assert summary["stop_line"]["restore_no_dual_consumer_truth_ready"] is False


def test_python_restore_worker_disabled_guard_after_database_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()
    summary = _summary(
        module,
        backup_service=backup_service.replace(
            "    if not settings.PYTHON_RESTORE_WORKER_ENABLED:\n"
            "        return {\n"
            '            "status": "skipped",\n'
            '            "reason": "python_restore_worker_disabled",\n'
            "        }\n"
            "    if _rust_restore_executor_enabled_for_settings(settings):",
            "    if _rust_restore_executor_enabled_for_settings(settings):",
            1,
        ),
    )

    assert summary["checks"]["python_guard"][
        "python_restore_worker_disabled_gate_is_default_off_and_before_db"
    ] is False
    assert summary["stop_line"]["py_guard_ready"] is False
    assert summary["stop_line"]["restore_no_dual_consumer_truth_ready"] is False


def test_python_restore_worker_disabled_unit_test_without_no_db_assertion_fails_audit():
    module = _load_module()
    tests = (REPO_ROOT / "backend/tests/unit/services/test_backup_service.py").read_text()
    summary = _summary(
        module,
        backup_service_tests=tests.replace(
            '            "reason": "python_restore_worker_disabled",\n'
            "        }\n"
            "        mock_session.assert_not_called()\n",
            '            "reason": "python_restore_worker_disabled",\n'
            "        }\n",
            1,
        ),
    )

    assert summary["checks"]["python_guard"][
        "python_restore_worker_disabled_unit_test_proves_no_db_or_restore"
    ] is False
    assert summary["stop_line"]["py_guard_ready"] is False
    assert summary["stop_line"]["restore_no_dual_consumer_truth_ready"] is False


def test_runtime_contract_dual_completion_language_missing_fails_audit():
    module = _load_module()
    runtime_contracts = (REPO_ROOT / "rust/crates/api-shell/src/runtime_job_queue_contracts.rs").read_text()
    summary = _summary(
        module,
        runtime_job_queue_contracts=runtime_contracts.replace(
            "forbidden: Rust restore-worker and Python restore_user_task must not run in parallel for the same restore AsyncJob/job_id/filename",
            "parallel restore workers may run",
            1,
        ),
    )

    assert summary["stop_line"]["rust_slice_ready"] is False
    assert summary["stop_line"]["restore_no_dual_consumer_truth_ready"] is False


def test_storage_handoff_missing_restore_required_gates_fails_audit():
    module = _load_module()
    handoff = (REPO_ROOT / "rust/crates/api-shell/src/storage_artifact_handoff_contracts.rs").read_text()
    summary = _summary(
        module,
        storage_artifact_handoff_contracts=handoff.replace(
            'required_missing_gates: vec!["restore_executor_live_handoff_evidence".to_string(),',
            'required_missing_gates: vec!["other_restore_evidence".to_string(),',
            1,
        ),
    )

    assert summary["stop_line"]["rust_slice_ready"] is False
    assert summary["stop_line"]["restore_no_dual_consumer_truth_ready"] is False


def test_readme_missing_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "no-dual-consumer truth audit records Rust restore-worker default runtime only",
            "restore no-dual-consumer audit is not",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["restore_no_dual_consumer_truth_ready"] is False
