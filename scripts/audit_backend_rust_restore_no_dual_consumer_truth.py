#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
REQUIRED_PATHS = [
    REPO_ROOT / "backend/app/config.py",
    REPO_ROOT / "backend/app/services/backup.py",
    REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs",
    REPO_ROOT / "rust/crates/api-shell/src/runtime_job_queue_contracts.rs",
    REPO_ROOT / "rust/crates/api-shell/src/storage_artifact_handoff_contracts.rs",
]
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
BACKUP_SERVICE_TESTS = REPO_ROOT / "backend/tests/unit/services/test_backup_service.py"
RESTORE_NO_DUAL_CONSUMER_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/restore-no-dual-consumer-current/summary.json"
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
        REPO_ROOT / ".omx" / "artifacts" / f"backend-rust-restore-no-dual-consumer-truth-{now_utc_compact()}"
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


def _snippet(src: str, start: str, end: str) -> str:
    s = src.find(start)
    if s == -1:
        return ""
    e = src.find(end, s)
    return src[s:e if e != -1 else None]


def _ordered(text: str, *needles: str) -> bool:
    cursor = 0
    for needle in needles:
        idx = text.find(needle, cursor)
        if idx == -1:
            return False
        cursor = idx + len(needle)
    return True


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


def audit_py_restore_gating(
    config: str,
    backup_service: str,
    backup_service_tests: str,
) -> dict[str, bool]:
    normalized_config = _normalize(config)
    normalized_service = _normalize(backup_service)
    restore_user_task = _snippet(
        backup_service,
        "async def restore_user_task(",
        "\n\n@broker.task\nasync def export_user_task",
    )
    normalized_restore_user_task = _normalize(restore_user_task)
    restore_worker_disabled_test = _snippet(
        backup_service_tests,
        "async def test_restore_worker_disabled_skips_without_database",
        "\n    @pytest.mark.asyncio\n    async def test_restore_worker_skips_when_rust_restore_executor_is_active",
    )
    normalized_restore_worker_disabled_test = _normalize(restore_worker_disabled_test)

    return {
        "restore_guard_defaults_to_rust_and_requires_mode": _has_all(
            normalized_config,
            "RUST_RESTORE_EXECUTOR_ENABLED: bool = True",
        )
        and _has_all(
            normalized_service,
            "def _rust_restore_executor_enabled_for_settings",
            "getattr(settings, \"RUST_RESTORE_EXECUTOR_ENABLED\", False) is True",
            "getattr(settings, \"RUST_RUNTIME_MODE\", \"shadow\") == \"candidate_write\"",
            "return _rust_restore_executor_enabled_for_settings(get_settings())",
            "if _rust_restore_executor_enabled_for_settings(settings):",
            "\"reason\": \"rust_restore_executor_enabled\"",
            "RUST_RUNTIME_MODE",
            "RUST_RESTORE_EXECUTOR_ENABLED",
        ),
        "restore_user_task_remains_python_rollback_consumer": _has_all(
            normalized_service,
            "async def restore_user_task(",
            "if not settings.PYTHON_RESTORE_WORKER_ENABLED:",
            "\"python_restore_worker_disabled\"",
            "job_result = await db.execute(",
            "select(AsyncJob).where(",
            "restore_from_backup(db, uid, filename)",
        ),
        "python_restore_worker_disabled_gate_is_default_off_and_before_db": _has_all(
            normalized_config,
            "PYTHON_RESTORE_WORKER_ENABLED: bool = False",
        )
        and _has_all(
            normalized_restore_user_task,
            "if not settings.PYTHON_RESTORE_WORKER_ENABLED:",
            "\"reason\": \"python_restore_worker_disabled\"",
            "if _rust_restore_executor_enabled_for_settings(settings):",
            "uid = uuid.UUID(user_id)",
            "async with async_session() as db:",
            "restore_from_backup(db, uid, filename)",
        )
        and _ordered(
            normalized_restore_user_task,
            "if not settings.PYTHON_RESTORE_WORKER_ENABLED:",
            "if _rust_restore_executor_enabled_for_settings(settings):",
            "uid = uuid.UUID(user_id)",
            "async with async_session() as db:",
            "restore_from_backup(db, uid, filename)",
        ),
        "python_restore_worker_disabled_unit_test_proves_no_db_or_restore": _has_all(
            normalized_restore_worker_disabled_test,
            "return_value=MagicMock(PYTHON_RESTORE_WORKER_ENABLED=False)",
            "patch(\"app.services.backup.async_session\") as mock_session",
            "patch( \"app.services.backup.restore_from_backup\"",
            "result = await backup_module.restore_user_task.original_func(",
            "\"reason\": \"python_restore_worker_disabled\"",
            "mock_session.assert_not_called()",
            "mock_restore.assert_not_awaited()",
        ),
    }


def audit_rust_restore_slice(candidate_write: str, runtime_contracts: str, handoff: str) -> dict[str, bool]:
    normalized_candidate = _normalize(candidate_write)
    normalized_runtime = _normalize(runtime_contracts)
    normalized_handoff = _normalize(handoff)

    restore_start_block = _snippet(
        candidate_write,
        'pub async fn start_restore_runtime(',
        'pub async fn execute_restore_runtime',
    )

    stop_line = _snippet(
        runtime_contracts,
        'domain: "restore_trigger_to_python_taskiq".to_string()',
        '},\n            domain: "restore_worker_contract"',
    )

    missing_line = _snippet(
        handoff,
        'domain: "restore_artifact".to_string(),',
        'StorageArtifactHandoffContract {\n                domain: "upload_media_generated_image".to_string(),',
    )

    return {
        "rust_start_emitter_is_candidate_write_only_and_non_consumer": _has_all(
            _normalize(restore_start_block),
            "validate_restore_archive_filename(&request.filename)?",
            "forbid_production_write(\"restore trigger job emitter\")",
            "queue.enqueue_restore_runtime(request, job_id)",
        )
        and "build_restore_execute_payload" in normalized_candidate
        and not any(token in _normalize(restore_start_block) for token in [
            "queue.enqueue_backup_runtime",
            "queue.enqueue_restore(",
            "restore_worker",
        ]),
        "runtime_queue_contract_for_restore_keeps_python_rollback_no_dual": _has_all(
            _normalize(stop_line),
            'task_name: "app.services.backup:restore_user_task".to_string()',
            "legacy Python restore trigger rollback only when RUST_RESTORE_EXECUTOR_ENABLED=false and PYTHON_RESTORE_WORKER_ENABLED=true",
            "Python restore_user_task opt-in rollback compatibility",
            "default-disabled through PYTHON_RESTORE_WORKER_ENABLED=false",
            "Python restore runtime/import closeout for rollback compatibility only",
            "forbidden: Rust restore-worker and Python restore_user_task must not run in parallel for the same restore AsyncJob/job_id/filename",
            "Python restore_user_task opt-in rollback fallback (PYTHON_RESTORE_WORKER_ENABLED=true)",
            "drain: active Rust restore job_id finishes through Rust closeout or fails/dead-letters before explicitly enabling Python restore_user_task rollback for new restore jobs",
            "default exact restore trigger emits rust.restore.execute",
        ),
        "restore_handoff_contracts_keep_stage_and_swap_gates": _has_all(
            _normalize(missing_line),
            '"restore_executor_live_handoff_evidence".to_string()',
            '"python_old_restore_consumer_shutdown_proof".to_string()',
            '"queue_drain_no_dual_consumer_observation".to_string()',
            '"stage_and_swap_parity".to_string()',
            '"import_restore_closeout_handoff".to_string()',
            '"uploads_extraction_owner_transfer".to_string()',
            '"rollback_after_rust_restore_effects".to_string()',
            "Rust restore-worker default runtime",
            "Python restore_user_task default-disabled",
            "storage/artifact owner transfer remains below handoff",
        ),
        "restore_contracts_express_no_claims": _has_all(
            normalized_handoff,
            "queue_drain_no_dual_consumer_observation",
            "rollback_after_rust_restore_effects",
            "Rust restore-worker default runtime",
        ),
    }


def audit_verification_evidence(ver: str) -> dict[str, bool]:
    normalized = _normalize(ver)
    section = _section(ver, "## Restore no-dual-consumer migration evidence")
    normalized_section = _normalize(section)
    return {
        "evidence_records_exact_guard_command": _has_all(
            normalized_section,
            "python3 scripts/audit_backend_rust_restore_no_dual_consumer_truth.py --artifacts-dir .omx/artifacts/restore-no-dual-consumer-truth",
            "RUST_RESTORE_EXECUTOR_ENABLED",
            "restore_executor_live_handoff_evidence",
            "python_old_restore_consumer_shutdown_proof",
            "queue_drain_no_dual_consumer_observation",
            "default restore trigger/worker path as Rust",
            "Python `restore_user_task` as default-disabled opt-in rollback compatibility",
            "PYTHON_RESTORE_WORKER_ENABLED",
            "python_restore_worker_disabled",
            "unit-level guard evidence",
        ),
        "evidence_keeps_nonclaims": _has_all(
            normalized_section,
            "does **not** prove restore/import storage/artifact ownership handoff",
            "does **not** prove backup/export/restore emitter shutdown",
            "does **not** prove scheduler handoff",
            "does **not** prove broad `/api` cutover",
            "does **not** prove Python retirement",
            "does **not** prove live queue-drain/no-dual observation for an already running deployment",
        ),
        "verification_evidence_exists": _has_all(
            normalized,
            "restore_start",
            "restore_user_task",
            "runtime_job_queue_contracts.rs",
            "storage_artifact_handoff_contracts.rs",
            "runtime queue",
            "consumer_owner",
            "dual_completion_window",
            "test_restore_worker_disabled_skips_without_database",
        ),
    }


def audit_readme(readme: str) -> dict[str, bool]:
    normalized = _normalize(readme)
    section = _section(readme, "## Current execution addendum")
    normalized_section = _normalize(section)
    return {
        "readme_indexes_restore_no_dual_scope": _has_all(
            normalized_section,
            "`audit_backend_rust_restore_no_dual_consumer_truth.py`",
            "restore trigger/worker default guard",
            "RUST_RESTORE_EXECUTOR_ENABLED",
            "PYTHON_RESTORE_WORKER_ENABLED",
            "restore_user_task",
            "old-consumer path remains explicit",
            "old-consumer shutdown guard",
            "no-dual-consumer",
            "unit-level evidence",
            "queue drain",
            "rollback",
            "storage/artifact",
        ),
        "readme_keeps_nonclaims": _has_all(
            normalized,
            "restore no-dual-consumer truth audit records Rust restore-worker default runtime only",
            "**not** restore/import storage-artifact owner transfer",
            "**not** backup/export/restore emitter shutdown",
            "**not** scheduler handoff",
            "**not** Python retirement",
            "**not** live queue-drain/no-dual proof for an already running deployment",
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


def restore_no_dual_consumer_current_summary_gates(
    restore_no_dual_consumer_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not restore_no_dual_consumer_summary:
        return {
            "restore_no_dual_consumer_current_ready": False,
            "restore_executor_live_handoff_ready": False,
            "python_old_restore_consumer_shutdown_proof_ready": False,
            "queue_drain_no_dual_consumer_observation_ready": False,
            "restore_no_dual_consumer_dependency_chain_ready": False,
            "restore_no_dual_consumer_nonclaims_preserved": False,
        }

    executor_ready = _evidence_ref_ready(
        restore_no_dual_consumer_summary.get("restore_executor_live_handoff")
    )
    old_consumer_shutdown_ready = _evidence_ref_ready(
        restore_no_dual_consumer_summary.get(
            "python_old_restore_consumer_shutdown_proof"
        )
    )
    queue_no_dual_ready = _evidence_ref_ready(
        restore_no_dual_consumer_summary.get(
            "queue_drain_no_dual_consumer_observation"
        )
    )

    stop_line = restore_no_dual_consumer_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("restore_no_dual_consumer_truth_ready") is True
        and stop_line.get("restore_no_dual_consumer_guard_ready") is True
        and stop_line.get("python_old_restore_consumer_shutdown_guard_ready")
        is True
    )

    non_claims = " ".join(restore_no_dual_consumer_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove restore runtime handoff." in non_claims
        and "It does not prove restore/import closeout handoff." in non_claims
        and "It does not prove storage/artifact ownership handoff." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        executor_ready
        and old_consumer_shutdown_ready
        and queue_no_dual_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "restore_no_dual_consumer_current_ready": current_ready,
        "restore_executor_live_handoff_ready": executor_ready,
        "python_old_restore_consumer_shutdown_proof_ready": old_consumer_shutdown_ready,
        "queue_drain_no_dual_consumer_observation_ready": queue_no_dual_ready,
        "restore_no_dual_consumer_dependency_chain_ready": dependency_ready,
        "restore_no_dual_consumer_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    config: str,
    backup_service: str,
    backup_service_tests: str,
    rust_candidate_write: str,
    runtime_job_queue_contracts: str,
    storage_artifact_handoff_contracts: str,
    verification_evidence: str,
    backend_rust_readme: str,
    restore_no_dual_consumer_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    py_guard = audit_py_restore_gating(config, backup_service, backup_service_tests)
    rs_contract = audit_rust_restore_slice(
        rust_candidate_write,
        runtime_job_queue_contracts,
        storage_artifact_handoff_contracts,
    )
    evidence = audit_verification_evidence(verification_evidence)
    readme = audit_readme(backend_rust_readme)
    restore_no_dual_consumer_current = (
        restore_no_dual_consumer_current_summary_gates(
            restore_no_dual_consumer_summary
        )
    )

    stop_line = {
        "py_guard_ready": all(py_guard.values()),
        "rust_slice_ready": all(rs_contract.values()),
        "verification_evidence_ready": all(evidence.values()),
        "readme_ready": all(readme.values()),
    }
    stop_line["restore_no_dual_consumer_truth_ready"] = all(stop_line.values())
    restore_worker_handoff_gates = {
        "restore_no_dual_consumer_guard_ready": stop_line["restore_no_dual_consumer_truth_ready"],
        "python_old_restore_consumer_shutdown_guard_ready": all(
            [
                py_guard["python_restore_worker_disabled_gate_is_default_off_and_before_db"],
                py_guard["python_restore_worker_disabled_unit_test_proves_no_db_or_restore"],
            ]
        ),
        "python_old_restore_consumer_shutdown_proof_ready": restore_no_dual_consumer_current[
            "python_old_restore_consumer_shutdown_proof_ready"
        ],
        "queue_drain_no_dual_consumer_observation_ready": restore_no_dual_consumer_current[
            "queue_drain_no_dual_consumer_observation_ready"
        ],
        "restore_executor_live_handoff_ready": restore_no_dual_consumer_current[
            "restore_executor_live_handoff_ready"
        ],
        "restore_runtime_handoff_ready": False,
    }

    if stop_line["restore_no_dual_consumer_truth_ready"]:
        conclusion = (
            "Restore no-dual-consumer guard truth is explicit and executable: RUST_RESTORE_EXECUTOR_ENABLED now defaults on for candidate_write restore triggers, PYTHON_RESTORE_WORKER_ENABLED is default-off opt-in rollback compatibility, Python restore_user_task short-circuits before DB/restore work when disabled, and the runtime contracts forbid Rust restore-worker plus Python restore_user_task dual completion for the same restore job. This is default-gate and unit-level guard evidence only, not storage/artifact handoff or live queue-drain proof for an already running deployment."
        )
    else:
        failing = [
            name
            for name, ok in stop_line.items()
            if name != "restore_no_dual_consumer_truth_ready" and not ok
        ]
        conclusion = (
            "Restore no-dual-consumer truth audit still drifts across required gates: "
            + ", ".join(failing)
            + "."
        )

    return {
        "files": {
            "config": display_path(REQUIRED_PATHS[0]),
            "backup_service": display_path(REQUIRED_PATHS[1]),
            "candidate_write": display_path(REQUIRED_PATHS[2]),
            "runtime_job_queue_contracts": display_path(REQUIRED_PATHS[3]),
            "storage_artifact_handoff_contracts": display_path(REQUIRED_PATHS[4]),
            "backup_service_tests": display_path(BACKUP_SERVICE_TESTS),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "backend_rust_readme": "docs/backend-rust/README.md",
            "restore_no_dual_consumer_current_summary": display_path(
                RESTORE_NO_DUAL_CONSUMER_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "python_guard": py_guard,
            "rust_contracts": rs_contract,
            "verification_evidence": evidence,
            "readme": readme,
            "restore_no_dual_consumer_current": restore_no_dual_consumer_current,
        },
        "stop_line": stop_line,
        "restore_no_dual_consumer_current": restore_no_dual_consumer_current,
        "restore_worker_handoff_gates": restore_worker_handoff_gates,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit restore no-dual-consumer guard readiness.")
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        config=_read(REQUIRED_PATHS[0]),
        backup_service=_read(REQUIRED_PATHS[1]),
        backup_service_tests=_read(BACKUP_SERVICE_TESTS),
        rust_candidate_write=_read(REQUIRED_PATHS[2]),
        runtime_job_queue_contracts=_read(REQUIRED_PATHS[3]),
        storage_artifact_handoff_contracts=_read(REQUIRED_PATHS[4]),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        backend_rust_readme=_read(REPO_ROOT / "docs" / "backend-rust" / "README.md"),
        restore_no_dual_consumer_summary=_read_json_if_exists(
            RESTORE_NO_DUAL_CONSUMER_CURRENT_SUMMARY
        ),
    )

    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[restore-no-dual-consumer-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["restore_no_dual_consumer_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
