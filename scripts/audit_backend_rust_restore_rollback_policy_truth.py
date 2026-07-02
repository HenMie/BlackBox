#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNTIME_JOB_QUEUE_CONTRACTS_RS = REPO_ROOT / "rust/crates/api-shell/src/runtime_job_queue_contracts.rs"
RUNTIME_JOB_QUEUE_CONTRACTS_FIXTURE = REPO_ROOT / "backend/tests/fixtures/rust_parity/runtime_job_queue_contracts.json"
RUNTIME_JOB_QUEUE_CONTRACTS_TESTS = REPO_ROOT / "backend/tests/contracts/test_runtime_job_queue_contracts.py"
WORKER_OWNER_FLIP_GUARD_RS = REPO_ROOT / "rust/crates/api-shell/src/worker_owner_flip_guard.rs"
RESTORE_HANDOFF_EVIDENCE_RS = REPO_ROOT / "rust/crates/api-shell/src/restore_handoff_evidence.rs"
CANDIDATE_WRITE_RS = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
RESTORE_CLOSEOUT_PLAN_RS = REPO_ROOT / "rust/crates/api-shell/src/restore_closeout_plan.rs"
CONTROL_PLANE_ROLLBACK_RUNBOOK = REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
RESTORE_ROLLBACK_POLICY_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/restore-rollback-policy-current/summary.json"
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
        / f"backend-rust-restore-rollback-policy-truth-{now_utc_compact()}"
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


def _has_material_evidence(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and any(
        character.isalnum() for character in value
    )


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


def _contract_by_domain(fixture_json: str, domain: str) -> dict[str, Any]:
    for row in json.loads(fixture_json)["contracts"]:
        if row["domain"] == domain:
            return row
    raise AssertionError(f"missing runtime contract domain: {domain}")


def audit_runtime_restore_rollback_contracts(
    *,
    runtime_job_queue_contracts_rs: str,
    runtime_job_queue_contracts_fixture: str,
    runtime_job_queue_contracts_tests: str,
) -> dict[str, bool]:
    source = _normalize(runtime_job_queue_contracts_rs)
    tests = _normalize(runtime_job_queue_contracts_tests)
    trigger = _contract_by_domain(runtime_job_queue_contracts_fixture, "restore_trigger_to_python_taskiq")
    executor = _contract_by_domain(runtime_job_queue_contracts_fixture, "restore_artifact_execute")
    return {
        "restore_trigger_contract_keeps_python_rollback_and_drain_policy": (
            trigger["rollback_target"]
            == "Python restore_user_task opt-in rollback fallback (PYTHON_RESTORE_WORKER_ENABLED=true) plus Python POST /api/v1/data/restore router fallback outside candidate_write"
            and trigger["in_flight_rollback_policy"].startswith("drain:")
            and "already-enqueued Python restore_user_task jobs remain on Python"
            in trigger["in_flight_rollback_policy"]
            and "before explicitly enabling Python restore_user_task rollback for new restore jobs"
            in trigger["in_flight_rollback_policy"]
            and "Rust restore-worker and Python restore_user_task must not run in parallel"
            in trigger["dual_completion_window"]
        ),
        "restore_executor_contract_keeps_python_rollback_and_dead_letter_policy": (
            executor["rollback_target"]
            == "Python restore_user_task opt-in rollback fallback (PYTHON_RESTORE_WORKER_ENABLED=true); Python POST /api/v1/data/restore router fallback requires leaving candidate_write or an explicit control-plane rollback"
            and executor["in_flight_rollback_policy"].startswith("drain:")
            and "active Rust restore job_id finishes through Rust closeout or fails/dead-letters"
            in executor["in_flight_rollback_policy"]
            and "before explicitly enabling Python restore_user_task rollback for new restore jobs"
            in executor["in_flight_rollback_policy"]
            and "Python restore_user_task and Rust restore-worker must not both import/close out"
            in executor["dual_completion_window"]
            and "restore storage/artifact handoff and live rollback are still not proven"
            in executor["dead_letter"]
        ),
        "rust_source_materializes_same_restore_rollback_contracts": _has_all(
            source,
            'domain: "restore_trigger_to_python_taskiq".to_string()',
            "PYTHON_RESTORE_WORKER_ENABLED=true",
            "Python POST /api/v1/data/restore router fallback outside candidate_write",
            "already-enqueued Python restore_user_task jobs remain on Python",
            "before explicitly enabling Python restore_user_task rollback for new restore jobs",
            'domain: "restore_artifact_execute".to_string()',
            "Python POST /api/v1/data/restore router fallback requires leaving candidate_write or an explicit control-plane rollback",
            "active Rust restore job_id finishes through Rust closeout or fails/dead-letters",
            "Rust restore-worker owns the default restore artifact execute runtime",
        ),
        "contract_tests_pin_restore_rollback_policy_rows": _has_all(
            tests,
            "test_runtime_job_queue_contract_records_in_flight_rollback_policy_for_every_domain",
            '_row("restore_trigger_to_python_taskiq")',
            '"already-enqueued Python restore_user_task jobs remain on Python"',
            "Python restore_user_task opt-in rollback compatibility",
            '_row("restore_artifact_execute")',
            '"active Rust restore job_id finishes through Rust closeout or fails/dead-letters"',
            "Rust restore-worker owns the default restore artifact execute runtime",
        ),
    }


def audit_restore_owner_flip_and_handoff_guards(
    *,
    worker_owner_flip_guard_rs: str,
    restore_handoff_evidence_rs: str,
) -> dict[str, bool]:
    owner_flip = _normalize(worker_owner_flip_guard_rs)
    restore_handoff = _normalize(restore_handoff_evidence_rs)
    return {
        "worker_owner_flip_guard_requires_restore_rollback_policy_before_owner_flip": _has_all(
            owner_flip,
            '"restore_executor"',
            "in_flight_rollback_policy_recorded",
            "rollback_target_verified",
            "in-flight rollback policy is not recorded",
            "Python rollback target verification is missing",
            "drain or requeue active owner queue",
            "forbid dual consumers for the same job identity",
            "preserve status closeout ownership",
            "verify Python rollback target before widening worker ownership",
        ),
        "restore_handoff_evaluator_requires_after_effects_rollback_evidence": _has_all(
            restore_handoff,
            "rollback_after_rust_restore_effects_evidence",
            "rollback after Rust restore effects evidence is missing",
            "required_rollback_policy",
            "prove Python rollback can safely resume restore/import visibility for Rust-affected artifacts without dual consumers, duplicate closeout, or orphaned uploads",
            "before restore runtime or storage ownership is transferred",
        ),
        "restore_handoff_tests_cover_missing_rollback_after_effects": _has_all(
            restore_handoff,
            "restore_handoff_evidence_blocks_missing_worker_and_restore_specific_evidence",
            ".rollback_after_rust_restore_effects_evidence",
            ".clear()",
            "rollback after Rust restore effects evidence is missing",
        ),
    }


def audit_restore_after_effects_input_evidence(
    *,
    candidate_write_rs: str,
    restore_closeout_plan_rs: str,
) -> dict[str, bool]:
    candidate = _normalize(candidate_write_rs)
    closeout = _normalize(restore_closeout_plan_rs)
    return {
        "restore_execute_response_carries_upload_effect_inputs_for_later_rollback": _has_all(
            candidate,
            "pub struct CandidateRestoreExecuteResponse",
            "pub staged_upload_files: Vec<String>",
            "pub replaced_existing_uploads: bool",
            "staged_upload_files: outcome.staged_upload_files",
            "replaced_existing_uploads: outcome.replaced_existing_uploads",
        ),
        "restore_completion_closeout_serializes_full_result_for_after_effects_audit": _has_all(
            candidate,
            "let result_json = serde_json::to_value(result)?;",
            "plan_restore_runtime_closeout_for_task(",
            "job_closeout.job_result",
            "result_json",
        ),
        "restore_closeout_plan_preserves_success_result_payload": _has_all(
            closeout,
            "fn plan_restore_job_closeout_preserves_success_result()",
            '"queued_rebuild_jobs": [{"character_id": "c", "job_id": "j"}]',
            "job_result: Some(result)",
            "plan_restore_runtime_closeout_for_task_echoes_restore_task_identity",
        ),
    }


def audit_restore_rollback_runbook(runbook: str) -> dict[str, bool]:
    section = _normalize(_section(runbook, "## Restore trigger gateway rollback"))
    return {
        "runbook_has_restore_specific_gateway_rollback_without_broad_cutover": _has_all(
            section,
            "exact restore trigger",
            "Python API",
            "DEFAULT_API_UPSTREAM",
            "Recreate only the gateway service",
            "POST /api/v1/data/restore",
            "/api/v1/data/import` remains on Python",
            "GET /api/v1/data/jobs/{job_id}",
            "DEFAULT_API_UPSTREAM` stayed unchanged",
            "not restore execution handoff",
            "not storage/artifact ownership handoff",
            "broad public `/api` cutover",
        ),
        "runbook_keeps_restore_runtime_storage_and_closeout_python_owned": _has_all(
            section,
            "restore worker/runtime closeout",
            "archive/import execution",
            "upload extraction",
            "storage/artifact ownership",
            "Python-owned",
            "This rollback is route-specific",
        ),
    }


def audit_docs(backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_section = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    evidence_section = _normalize(
        _section(verification_evidence, "## Restore rollback policy proof-gate")
    )
    return {
        "readme_indexes_restore_rollback_policy_nonclaim": _has_all(
            readme_section,
            "audit_backend_rust_restore_rollback_policy_truth.py",
            "restore rollback policy proof-gate",
            "restore_trigger_to_python_taskiq",
            "restore_artifact_execute",
            "restore_in_flight_rollback_policy_plan_ready=true",
            "restore_after_effects_input_evidence_ready=true",
            "restore_in_flight_rollback_policy_ready=false",
            "rollback_after_rust_restore_effects_ready=false",
            "not live rollback-after-Rust-effects evidence",
            "not restore runtime ownership handoff",
            "not storage/artifact ownership handoff",
            "not Python retirement",
        ),
        "verification_indexes_restore_rollback_command_and_false_live_gates": _has_all(
            evidence_section,
            "python3 scripts/audit_backend_rust_restore_rollback_policy_truth.py --artifacts-dir .omx/artifacts/restore-rollback-policy-truth-audit",
            "restore_rollback_policy_truth_ready",
            "restore_in_flight_rollback_policy_plan_ready=true",
            "restore_after_effects_input_evidence_ready=true",
            "restore_in_flight_rollback_policy_ready=false",
            "rollback_after_rust_restore_effects_ready=false",
            "restore_runtime_handoff_ready=false",
            "storage_artifact_handoff_ready=false",
            "python_retirement_ready=false",
            "does **not** prove live rollback-after-Rust-effects evidence",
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
        and _has_material_evidence(status.get("evidence_ref"))
    )


def restore_rollback_policy_current_summary_gates(
    restore_rollback_policy_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not restore_rollback_policy_summary:
        return {
            "restore_rollback_policy_current_ready": False,
            "restore_in_flight_rollback_policy_ready": False,
            "rollback_after_rust_restore_effects_ready": False,
            "restore_executor_live_handoff_ready": False,
            "queue_drain_no_dual_consumer_observation_ready": False,
            "restore_rollback_policy_dependency_chain_ready": False,
            "restore_rollback_policy_nonclaims_preserved": False,
        }

    in_flight_policy_ready = _evidence_ref_ready(
        restore_rollback_policy_summary.get("restore_in_flight_rollback_policy")
    )
    after_effects_ready = _evidence_ref_ready(
        restore_rollback_policy_summary.get("rollback_after_rust_restore_effects")
    )
    executor_ready = _evidence_ref_ready(
        restore_rollback_policy_summary.get("restore_executor_live_handoff")
    )
    queue_no_dual_ready = _evidence_ref_ready(
        restore_rollback_policy_summary.get(
            "queue_drain_no_dual_consumer_observation"
        )
    )

    stop_line = restore_rollback_policy_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("restore_rollback_policy_truth_ready") is True
        and stop_line.get("restore_in_flight_rollback_policy_plan_ready") is True
        and stop_line.get("restore_after_effects_input_evidence_ready") is True
        and stop_line.get("restore_no_dual_consumer_current_ready") is True
        and stop_line.get(
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready"
        )
        is True
    )

    non_claims = " ".join(restore_rollback_policy_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove restore/import status closeout handoff." in non_claims
        and "It does not prove restore runtime handoff." in non_claims
        and "It does not prove storage/artifact ownership handoff." in non_claims
        and "It does not prove broad public /api cutover." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        in_flight_policy_ready
        and after_effects_ready
        and executor_ready
        and queue_no_dual_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "restore_rollback_policy_current_ready": current_ready,
        "restore_in_flight_rollback_policy_ready": in_flight_policy_ready,
        "rollback_after_rust_restore_effects_ready": after_effects_ready,
        "restore_executor_live_handoff_ready": executor_ready,
        "queue_drain_no_dual_consumer_observation_ready": queue_no_dual_ready,
        "restore_rollback_policy_dependency_chain_ready": dependency_ready,
        "restore_rollback_policy_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    runtime_job_queue_contracts_rs: str,
    runtime_job_queue_contracts_fixture: str,
    runtime_job_queue_contracts_tests: str,
    worker_owner_flip_guard_rs: str,
    restore_handoff_evidence_rs: str,
    candidate_write_rs: str,
    restore_closeout_plan_rs: str,
    control_plane_rollback_runbook: str,
    backend_rust_readme: str,
    verification_evidence: str,
    restore_rollback_policy_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    runtime_contracts = audit_runtime_restore_rollback_contracts(
        runtime_job_queue_contracts_rs=runtime_job_queue_contracts_rs,
        runtime_job_queue_contracts_fixture=runtime_job_queue_contracts_fixture,
        runtime_job_queue_contracts_tests=runtime_job_queue_contracts_tests,
    )
    owner_flip_and_handoff = audit_restore_owner_flip_and_handoff_guards(
        worker_owner_flip_guard_rs=worker_owner_flip_guard_rs,
        restore_handoff_evidence_rs=restore_handoff_evidence_rs,
    )
    after_effects_input_evidence = audit_restore_after_effects_input_evidence(
        candidate_write_rs=candidate_write_rs,
        restore_closeout_plan_rs=restore_closeout_plan_rs,
    )
    runbook = audit_restore_rollback_runbook(control_plane_rollback_runbook)
    docs = audit_docs(backend_rust_readme, verification_evidence)
    restore_rollback_policy_current = restore_rollback_policy_current_summary_gates(
        restore_rollback_policy_summary
    )

    stop_line = {
        "restore_runtime_rollback_contract_ready": all(runtime_contracts.values()),
        "restore_owner_flip_rollback_gate_ready": all(owner_flip_and_handoff.values()),
        "restore_after_effects_input_evidence_ready": all(
            after_effects_input_evidence.values()
        ),
        "restore_gateway_rollback_runbook_ready": all(runbook.values()),
        "docs_index_ready": all(docs.values()),
    }
    stop_line["restore_rollback_policy_truth_ready"] = all(stop_line.values())

    gates = {
        "restore_rollback_policy_truth_ready": stop_line["restore_rollback_policy_truth_ready"],
        "restore_in_flight_rollback_policy_plan_ready": stop_line[
            "restore_rollback_policy_truth_ready"
        ],
        "restore_after_effects_input_evidence_ready": stop_line[
            "restore_after_effects_input_evidence_ready"
        ],
        "restore_in_flight_rollback_policy_ready": restore_rollback_policy_current[
            "restore_in_flight_rollback_policy_ready"
        ],
        "rollback_after_rust_restore_effects_ready": restore_rollback_policy_current[
            "rollback_after_rust_restore_effects_ready"
        ],
        "restore_executor_live_handoff_ready": restore_rollback_policy_current[
            "restore_executor_live_handoff_ready"
        ],
        "queue_drain_no_dual_consumer_observation_ready": restore_rollback_policy_current[
            "queue_drain_no_dual_consumer_observation_ready"
        ],
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "python_retirement_ready": False,
    }

    if stop_line["restore_rollback_policy_truth_ready"]:
        if restore_rollback_policy_current["restore_rollback_policy_current_ready"]:
            evidence_sentence = (
                "A current rollback policy summary can satisfy the live "
                "in-flight rollback policy and rollback-after-Rust-effects gates "
                "together with restore executor and queue-drain/no-dual prerequisites, "
                "but it remains rollback evidence only. "
            )
        else:
            evidence_sentence = (
                "This is rollback policy plan evidence only; live rollback-after-"
                "Rust-effects evidence remains false. "
            )
        conclusion = (
            "Restore rollback policy proof-gate is explicit and executable: runtime "
            "contracts pin restore trigger and restore executor rollback targets to "
            "Python with drain policies, worker owner-flip guard requires in-flight "
            "rollback and rollback-target verification before restore_executor adoption, "
            "restore handoff evidence still requires rollback-after-Rust-effects evidence, "
            "the restore execute response and closeout path preserve upload-stage effect "
            "inputs for a future rollback-after-effects drill, "
            "and the runbook records route-specific gateway rollback without broad /api "
            "cutover. "
            f"{evidence_sentence}"
            "Restore runtime handoff, storage/artifact handoff, and Python retirement "
            "remain false."
        )
    else:
        failing = [
            name
            for name, ok in stop_line.items()
            if name != "restore_rollback_policy_truth_ready" and not ok
        ]
        conclusion = (
            "Restore rollback policy proof-gate still drifts across required repo artifacts: "
            + ", ".join(failing)
            + "."
        )

    return {
        "files": {
            "runtime_job_queue_contracts_rs": display_path(RUNTIME_JOB_QUEUE_CONTRACTS_RS),
            "runtime_job_queue_contracts_fixture": display_path(
                RUNTIME_JOB_QUEUE_CONTRACTS_FIXTURE
            ),
            "runtime_job_queue_contracts_tests": display_path(
                RUNTIME_JOB_QUEUE_CONTRACTS_TESTS
            ),
            "worker_owner_flip_guard_rs": display_path(WORKER_OWNER_FLIP_GUARD_RS),
            "restore_handoff_evidence_rs": display_path(RESTORE_HANDOFF_EVIDENCE_RS),
            "candidate_write_rs": display_path(CANDIDATE_WRITE_RS),
            "restore_closeout_plan_rs": display_path(RESTORE_CLOSEOUT_PLAN_RS),
            "control_plane_rollback_runbook": display_path(CONTROL_PLANE_ROLLBACK_RUNBOOK),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "restore_rollback_policy_current_summary": display_path(
                RESTORE_ROLLBACK_POLICY_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "runtime_contracts": runtime_contracts,
            "owner_flip_and_handoff": owner_flip_and_handoff,
            "after_effects_input_evidence": after_effects_input_evidence,
            "runbook": runbook,
            "docs": docs,
            "restore_rollback_policy_current": restore_rollback_policy_current,
        },
        "stop_line": stop_line,
        "restore_rollback_policy_current": restore_rollback_policy_current,
        "restore_rollback_policy_gates": gates,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit restore rollback policy plan evidence without claiming live "
            "rollback-after-Rust-effects, runtime, storage, or Python-retirement handoff."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        runtime_job_queue_contracts_rs=_read(RUNTIME_JOB_QUEUE_CONTRACTS_RS),
        runtime_job_queue_contracts_fixture=_read(RUNTIME_JOB_QUEUE_CONTRACTS_FIXTURE),
        runtime_job_queue_contracts_tests=_read(RUNTIME_JOB_QUEUE_CONTRACTS_TESTS),
        worker_owner_flip_guard_rs=_read(WORKER_OWNER_FLIP_GUARD_RS),
        restore_handoff_evidence_rs=_read(RESTORE_HANDOFF_EVIDENCE_RS),
        candidate_write_rs=_read(CANDIDATE_WRITE_RS),
        restore_closeout_plan_rs=_read(RESTORE_CLOSEOUT_PLAN_RS),
        control_plane_rollback_runbook=_read(CONTROL_PLANE_ROLLBACK_RUNBOOK),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        restore_rollback_policy_summary=_read_json_if_exists(
            RESTORE_ROLLBACK_POLICY_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")

    print(f"[restore-rollback-policy-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(json.dumps(summary["restore_rollback_policy_gates"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["restore_rollback_policy_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
