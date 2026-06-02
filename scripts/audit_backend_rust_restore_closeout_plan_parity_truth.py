#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
RUST_RESTORE_CLOSEOUT_PLAN = REPO_ROOT / "rust/crates/api-shell/src/restore_closeout_plan.rs"
API_SHELL_APP_RS = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
CANDIDATE_WRITE_RS = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
PYTHON_BACKUP_SERVICE = REPO_ROOT / "backend/app/services/backup.py"
PYTHON_RUST_CANDIDATE_WRITE_TESTS = REPO_ROOT / "backend/tests/unit/services/test_rust_candidate_write.py"
PYTHON_BACKUP_SERVICE_TESTS = REPO_ROOT / "backend/tests/unit/services/test_backup_service.py"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
RESTORE_HANDOFF_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/restore-handoff-current/summary.json"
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
        / f"backend-rust-restore-closeout-plan-parity-truth-{now_utc_compact()}"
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


def audit_rust_closeout_plan(rust_restore_closeout_plan: str) -> dict[str, bool]:
    source = _normalize(rust_restore_closeout_plan)
    return {
        "rust_plans_completed_and_failed_job_closeout_shapes": _has_all(
            source,
            "pub struct RestoreJobCloseoutPlan",
            "pub job_status: String",
            "pub job_result: Option<Value>",
            "pub error_message: Option<String>",
            "pub fn plan_restore_job_closeout(result: Value) -> RestoreJobCloseoutPlan",
            'job_status: "completed".to_string()',
            "job_result: Some(result)",
            "error_message: None",
            'job_status: "failed".to_string()',
            "job_result: None",
            "error_message: Some(error_message)",
            ".chars()",
            ".take(500)",
        ),
        "rust_plans_non_mutating_runtime_status_reset_shape": _has_all(
            source,
            "pub struct RestoreRuntimeCloseoutPlan",
            "pub user_id: Option<String>",
            "pub job_id: Option<String>",
            "pub user_status_during_execution: String",
            "pub user_status_after_closeout: String",
            "pub job_closeout: RestoreJobCloseoutPlan",
            "pub fn plan_restore_runtime_closeout(result: Value) -> RestoreRuntimeCloseoutPlan",
            'user_status_during_execution: "restoring".to_string()',
            'user_status_after_closeout: "active".to_string()',
            "pub fn plan_restore_runtime_closeout_for_task",
            "user_id: Some(user_id.into())",
            "job_id: Some(job_id.into())",
        ),
        "rust_unit_tests_cover_success_failure_truncation_and_identity_echo": _has_all(
            source,
            "plan_restore_job_closeout_preserves_success_result",
            "plan_restore_job_closeout_truncates_failed_error_message",
            "plan_restore_job_closeout_uses_empty_failed_error_when_missing",
            "plan_restore_runtime_closeout_previews_success_user_status_reset",
            "plan_restore_runtime_closeout_previews_failed_user_status_reset",
            "plan_restore_runtime_closeout_for_task_echoes_restore_task_identity",
        ),
    }


def audit_rust_route(api_shell_app_rs: str) -> dict[str, bool]:
    source = _normalize(api_shell_app_rs)
    return {
        "internal_candidate_write_route_exposes_closeout_plan_only": _has_all(
            source,
            '"/_internal/candidate-write/restore/closeout-plan"',
            "post(candidate_write_restore_closeout_plan)",
            "struct RestoreCloseoutPlanRequest",
            "user_id: uuid::Uuid",
            "job_id: uuid::Uuid",
            "result: Value",
            "async fn candidate_write_restore_closeout_plan",
            "Json(plan_restore_runtime_closeout_for_task(",
        ),
        "router_test_preflights_closeout_without_mutating_rows": _has_all(
            source,
            "router_preflights_restore_closeout_plan_without_mutating_rows",
            '"/_internal/candidate-write/restore/closeout-plan"',
            "assert_eq!(json[\"user_id\"], user_id.to_string())",
            "assert_eq!(json[\"job_id\"], job_id.to_string())",
            "assert_eq!(json[\"user_status_during_execution\"], \"restoring\")",
            "assert_eq!(json[\"user_status_after_closeout\"], \"active\")",
            "assert_eq!(json[\"job_closeout\"][\"job_status\"], \"completed\")",
        ),
    }


def audit_rust_runtime_closeout_path(candidate_write_rs: str) -> dict[str, bool]:
    source = _normalize(candidate_write_rs)
    return {
        "rust_restore_runtime_completion_uses_shared_closeout_plan": _has_all(
            source,
            "use crate::restore_closeout_plan::plan_restore_runtime_closeout_for_task",
            "async fn mark_restore_runtime_completed(",
            "SELECT user_id",
            "WHERE id = $1",
            "AND job_type = 'restore'",
            "Restore job not found",
            "plan_restore_runtime_closeout_for_task(",
            "user_id.to_string()",
            "job_id.to_string()",
            "result_json",
            "let user_status_after_closeout = closeout_plan.user_status_after_closeout",
            "let job_closeout = closeout_plan.job_closeout",
            "SET status = $2",
            "job_closeout.job_status == \"completed\"",
            "job_closeout.job_result.unwrap_or(Value::Null)",
            "job_closeout.error_message.unwrap_or_default()",
        ),
        "rust_restore_runtime_test_records_closeout_execution_path": _has_all(
            source,
            "execute_restore_runtime_enqueues_vector_rebuilds_and_marks_completion",
            "restore_completed:{}:ok:2",
        ),
    }


def audit_python_restore_closeout_guard(backup_py: str) -> dict[str, bool]:
    source = _normalize(backup_py)
    return {
        "python_validates_exact_closeout_plan_shape_and_identity": _has_all(
            source,
            "def _validate_candidate_restore_closeout_plan(",
            '"user_id"',
            '"job_id"',
            '"user_status_during_execution"',
            '"user_status_after_closeout"',
            '"job_closeout"',
            "payload[\"user_id\"] != str(user_id)",
            "payload[\"job_id\"] != str(job_id)",
            "payload[\"user_status_during_execution\"] != \"restoring\"",
            "payload[\"user_status_after_closeout\"] != \"active\"",
            "set(job_closeout.keys()) != {\"job_status\", \"job_result\", \"error_message\"}",
        ),
        "python_validates_success_and_failure_semantics_against_result": _has_all(
            source,
            "if result.get(\"status\") == \"ok\":" ,
            "job_closeout[\"job_status\"] != \"completed\"",
            "job_closeout[\"job_result\"] != result",
            "job_closeout[\"error_message\"] is not None",
            "job_closeout[\"job_status\"] != \"failed\"",
            "job_closeout[\"job_result\"] is not None",
            "job_closeout[\"error_message\"] != _restore_error_message(result)",
            "return job_closeout",
        ),
        "python_falls_back_to_python_closeout_when_candidate_plan_absent_or_invalid": _has_all(
            source,
            "async def _candidate_restore_closeout_plan_or_none(",
            "if not rust_candidate_write_enabled():",
            "plan = await plan_candidate_restore_closeout(",
            "return _validate_candidate_restore_closeout_plan(",
            "except (CandidateWriteClientError, ValueError) as exc:",
            "falling back to Python restore closeout",
            "return None",
            "def _apply_restore_job_closeout(",
            "closeout_plan: dict[str, object] | None = None",
            "if closeout_plan is None:",
            "job.status = str(closeout_plan[\"job_status\"])",
        ),
    }


def audit_tests(
    *,
    python_rust_candidate_write_tests: str,
    python_backup_service_tests: str,
) -> dict[str, bool]:
    candidate_tests = _normalize(python_rust_candidate_write_tests)
    backup_tests = _normalize(python_backup_service_tests)
    return {
        "python_candidate_write_tests_cover_endpoint_and_malformed_shape": _has_all(
            candidate_tests,
            "test_restore_closeout_plan_posts_result_to_generic_candidate_write_upstream",
            "/_internal/candidate-write/restore/closeout-plan",
            "test_restore_closeout_plan_rejects_malformed_job_closeout_shape",
            "restore closeout plan response validation failed",
        ),
        "backup_service_tests_cover_candidate_shape_guard_and_fallbacks": _has_all(
            backup_tests,
            "test_restore_user_task_uses_rust_closeout_plan_as_candidate_write_shape_guard",
            "test_restore_user_task_falls_back_when_rust_closeout_plan_identity_mismatches",
            "test_restore_user_task_keeps_python_failed_closeout_owner",
            "test_restore_user_task_falls_back_to_python_closeout_when_rust_plan_invalid",
            "mock_plan.assert_awaited_once_with(user_id=USER_ID, job_id=job.id, result=restore_result)",
        ),
    }


def audit_docs(backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_section = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    evidence_section = _normalize(
        _section(verification_evidence, "## Restore closeout plan parity proof-gate")
    )
    return {
        "readme_indexes_closeout_plan_parity_nonclaim": _has_all(
            readme_section,
            "audit_backend_rust_restore_closeout_plan_parity_truth.py",
            "restore closeout plan parity proof-gate",
            "restore_closeout_plan.rs",
            "Rust restore runtime completion path",
            "_validate_candidate_restore_closeout_plan",
            "_apply_restore_job_closeout",
            "restore_status_closeout_parity_plan_ready=true",
            "restore_status_closeout_parity_ready=false",
            "not live restore/import status closeout handoff",
            "not restore runtime ownership handoff",
            "not storage/artifact ownership handoff",
            "not Python retirement",
        ),
        "verification_indexes_closeout_plan_command_and_false_live_gates": _has_all(
            evidence_section,
            "python3 scripts/audit_backend_rust_restore_closeout_plan_parity_truth.py --artifacts-dir .omx/artifacts/restore-closeout-plan-parity-truth-audit",
            "restore_closeout_plan_parity_truth_ready",
            "Rust restore runtime completion path",
            "restore_status_closeout_parity_plan_ready",
            "restore_status_closeout_parity_ready=false",
            "restore_runtime_handoff_ready=false",
            "storage_artifact_handoff_ready=false",
            "python_retirement_ready=false",
            "does **not** prove live restore/import status closeout handoff",
            "does **not** prove restore runtime ownership handoff",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Python retirement",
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


def restore_closeout_current_gates(
    restore_handoff_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not restore_handoff_summary:
        return {
            "restore_closeout_current_ready": False,
            "closeout_plan_parity_evidence_ready": False,
            "restore_status_closeout_parity_evidence_ready": False,
            "restore_executor_live_handoff_evidence_ready": False,
            "queue_drain_no_dual_consumer_evidence_ready": False,
            "restore_closeout_dependency_chain_ready": False,
            "restore_closeout_nonclaims_preserved": False,
        }

    closeout_plan_ready = _evidence_ref_ready(
        restore_handoff_summary.get("closeout_plan_parity_evidence")
    )
    status_closeout_ready = _evidence_ref_ready(
        restore_handoff_summary.get("restore_status_closeout_parity_evidence")
    )
    executor_handoff_ready = _evidence_ref_ready(
        restore_handoff_summary.get("restore_executor_live_handoff_evidence")
    )
    no_dual_ready = _evidence_ref_ready(
        restore_handoff_summary.get("queue_drain_no_dual_consumer_evidence")
    )

    stop_line = restore_handoff_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("restore_closeout_plan_parity_truth_ready") is True
        and stop_line.get("restore_handoff_evidence_truth_ready") is True
        and stop_line.get("restore_runtime_handoff_ready") is False
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("python_retirement_ready") is False
    )

    non_claims = " ".join(restore_handoff_summary.get("non_claims", []))
    nonclaims_preserved = (
        "not restore/import status closeout handoff" in non_claims
        and "not restore runtime handoff" in non_claims
        and "not storage/artifact ownership handoff" in non_claims
        and "not Python retirement" in non_claims
    )
    current_ready = (
        closeout_plan_ready
        and status_closeout_ready
        and executor_handoff_ready
        and no_dual_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "restore_closeout_current_ready": current_ready,
        "closeout_plan_parity_evidence_ready": closeout_plan_ready,
        "restore_status_closeout_parity_evidence_ready": status_closeout_ready,
        "restore_executor_live_handoff_evidence_ready": executor_handoff_ready,
        "queue_drain_no_dual_consumer_evidence_ready": no_dual_ready,
        "restore_closeout_dependency_chain_ready": dependency_ready,
        "restore_closeout_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    rust_restore_closeout_plan: str,
    api_shell_app_rs: str,
    candidate_write_rs: str,
    python_backup_service: str,
    python_rust_candidate_write_tests: str,
    python_backup_service_tests: str,
    backend_rust_readme: str,
    verification_evidence: str,
    restore_handoff_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    rust_plan = audit_rust_closeout_plan(rust_restore_closeout_plan)
    rust_route = audit_rust_route(api_shell_app_rs)
    rust_runtime = audit_rust_runtime_closeout_path(candidate_write_rs)
    python_guard = audit_python_restore_closeout_guard(python_backup_service)
    tests = audit_tests(
        python_rust_candidate_write_tests=python_rust_candidate_write_tests,
        python_backup_service_tests=python_backup_service_tests,
    )
    docs = audit_docs(backend_rust_readme, verification_evidence)
    restore_closeout_current = restore_closeout_current_gates(restore_handoff_summary)

    stop_line = {
        "rust_closeout_plan_shape_ready": all(rust_plan.values()),
        "rust_closeout_plan_route_ready": all(rust_route.values()),
        "rust_restore_runtime_closeout_path_ready": all(rust_runtime.values()),
        "python_closeout_plan_guard_ready": all(python_guard.values()),
        "closeout_plan_test_coverage_ready": all(tests.values()),
        "docs_index_ready": all(docs.values()),
    }
    stop_line["restore_closeout_plan_parity_truth_ready"] = all(stop_line.values())

    gates = {
        "restore_closeout_plan_parity_truth_ready": stop_line[
            "restore_closeout_plan_parity_truth_ready"
        ],
        "restore_status_closeout_parity_plan_ready": stop_line[
            "restore_closeout_plan_parity_truth_ready"
        ],
        "restore_status_closeout_parity_ready": False,
        "restore_executor_live_handoff_ready": False,
        "python_old_restore_consumer_shutdown_proof_ready": False,
        "queue_drain_no_dual_consumer_observation_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "python_retirement_ready": False,
    }

    if stop_line["restore_closeout_plan_parity_truth_ready"]:
        conclusion = (
            "Restore closeout plan parity proof-gate is explicit and executable: "
            "Rust restore_closeout_plan previews completed/failed AsyncJob closeout "
            "plus restoring-to-active user status reset with user_id/job_id echo, "
            "the internal candidate_write closeout-plan route exposes that shape without "
            "mutating rows, the Rust restore runtime completion path now uses the same "
            "closeout planner before updating AsyncJob/user status, and Python validates "
            "the exact identity/status/result/error "
            "shape before using it or falls back to Python closeout. This is plan/parity "
            "evidence only; live restore/import status closeout handoff, restore runtime "
            "handoff, storage/artifact handoff, and Python retirement remain false."
        )
    else:
        failing = [
            name
            for name, ok in stop_line.items()
            if name != "restore_closeout_plan_parity_truth_ready" and not ok
        ]
        conclusion = (
            "Restore closeout plan parity proof-gate still drifts across required "
            "repo artifacts: " + ", ".join(failing) + "."
        )

    return {
        "files": {
            "rust_restore_closeout_plan": display_path(RUST_RESTORE_CLOSEOUT_PLAN),
            "api_shell_app_rs": display_path(API_SHELL_APP_RS),
            "candidate_write_rs": display_path(CANDIDATE_WRITE_RS),
            "python_backup_service": display_path(PYTHON_BACKUP_SERVICE),
            "python_rust_candidate_write_tests": display_path(
                PYTHON_RUST_CANDIDATE_WRITE_TESTS
            ),
            "python_backup_service_tests": display_path(PYTHON_BACKUP_SERVICE_TESTS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "restore_handoff_current_summary": display_path(
                RESTORE_HANDOFF_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "rust_closeout_plan": rust_plan,
            "rust_closeout_plan_route": rust_route,
            "rust_restore_runtime_closeout_path": rust_runtime,
            "python_closeout_plan_guard": python_guard,
            "tests": tests,
            "docs": docs,
            "restore_closeout_current": restore_closeout_current,
        },
        "restore_closeout_current": restore_closeout_current,
        "stop_line": stop_line,
        "restore_closeout_plan_gates": gates,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit non-mutating restore closeout plan parity without claiming live "
            "restore/import status closeout or runtime/storage ownership handoff."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        rust_restore_closeout_plan=_read(RUST_RESTORE_CLOSEOUT_PLAN),
        api_shell_app_rs=_read(API_SHELL_APP_RS),
        candidate_write_rs=_read(CANDIDATE_WRITE_RS),
        python_backup_service=_read(PYTHON_BACKUP_SERVICE),
        python_rust_candidate_write_tests=_read(PYTHON_RUST_CANDIDATE_WRITE_TESTS),
        python_backup_service_tests=_read(PYTHON_BACKUP_SERVICE_TESTS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        restore_handoff_summary=_read_json_if_exists(RESTORE_HANDOFF_CURRENT_SUMMARY),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")

    print(f"[restore-closeout-plan-parity-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(json.dumps(summary["restore_closeout_plan_gates"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["restore_closeout_plan_parity_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
