#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKER_HANDOFF_EVIDENCE_RS = REPO_ROOT / "rust/crates/api-shell/src/worker_handoff_evidence.rs"
WORKER_OWNER_FLIP_GUARD_RS = REPO_ROOT / "rust/crates/api-shell/src/worker_owner_flip_guard.rs"
RESTORE_HANDOFF_EVIDENCE_RS = REPO_ROOT / "rust/crates/api-shell/src/restore_handoff_evidence.rs"
API_SHELL_MAIN_RS = REPO_ROOT / "rust/crates/api-shell/src/main.rs"
API_SHELL_APP_RS = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
API_SHELL_LIB_RS = REPO_ROOT / "rust/crates/api-shell/src/lib.rs"
CANDIDATE_WRITE_RS = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
RUNTIME_JOB_QUEUE_CONTRACTS_RS = REPO_ROOT / "rust/crates/api-shell/src/runtime_job_queue_contracts.rs"
STORAGE_ARTIFACT_HANDOFF_CONTRACTS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/storage_artifact_handoff_contracts.rs"
)
STORAGE_ARTIFACT_HANDOFF_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
)
RESTORE_NO_DUAL_CONSUMER_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_no_dual_consumer_truth.py"
)
RESTORE_STAGE_SWAP_PARITY_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_stage_swap_parity_truth.py"
)
RESTORE_RUNTIME_LIVE_PROBE = (
    REPO_ROOT / ".omx/artifacts/restore-runtime-live-probe-current/summary.json"
)
RESTORE_HANDOFF_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/restore-handoff-current/summary.json"
)
DOCKERFILE = REPO_ROOT / "Dockerfile"
DOCKER_COMPOSE = REPO_ROOT / "docker-compose.yml"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"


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
        / f"backend-rust-restore-handoff-evidence-truth-{now_utc_compact()}"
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
    return json.loads(path.read_text())


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _snippet(src: str, start: str, end: str) -> str:
    s = src.find(start)
    if s == -1:
        return ""
    e = src.find(end, s + len(start))
    return src[s : e if e != -1 else None]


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


def _restore_contract(fixture_json: str) -> dict[str, Any]:
    return next(
        row
        for row in json.loads(fixture_json)["contracts"]
        if row["domain"] == "restore_artifact"
    )


def audit_worker_handoff_packet_source(
    worker_handoff_evidence_rs: str,
    worker_owner_flip_guard_rs: str,
) -> dict[str, bool]:
    handoff = _normalize(worker_handoff_evidence_rs)
    owner_flip = _normalize(worker_owner_flip_guard_rs)
    return {
        "generic_packet_requires_restore_handoff_evidence": _has_all(
            handoff,
            "pub struct WorkerHandoffEvidenceInput",
            "rust_worker_runtime_evidence",
            "reliable_queue_or_visibility_timeout_evidence",
            "retry_dead_letter_policy_evidence",
            "python_old_consumer_shutdown_evidence",
            "queue_drain_observation",
            "no_dual_consumer_observation",
            "status_closeout_parity_evidence",
            "in_flight_rollback_policy_evidence",
            "rollback_target_evidence",
            "pub fn evaluate_worker_handoff_evidence(",
            "worker_handoff_evidence_ready",
        ),
        "packet_rejects_missing_live_shutdown_drain_and_dual_consumer_evidence": _has_all(
            handoff,
            "Python old-consumer shutdown proof is missing",
            "queue drain observation is missing",
            "no-dual-consumer evidence is missing",
            "python_consumer_stopped",
            "rust_consumer_single_owner",
            "old_owner_domain_depth == 0",
        ),
        "packet_stop_line_is_decision_evidence_only": _has_all(
            worker_handoff_evidence_rs,
            "Worker handoff evidence is Phase 2 decision evidence only",
            "does not stop Python workers",
            "drain queues by itself",
            "switch dequeue roles",
            "execute jobs",
            "transfer storage/artifact ownership",
            "retire Python",
        ),
        "owner_flip_guard_supports_restore_executor_but_requires_all_live_evidence": _has_all(
            owner_flip,
            '"restore_executor"',
            "rust_worker_runtime_ready",
            "reliable_queue_or_visibility_timeout_ready",
            "retry_dead_letter_policy_ready",
            "python_old_consumer_shutdown_proven",
            "queue_drain_observed",
            "no_dual_consumer_observed",
            "status_closeout_parity_proven",
            "in_flight_rollback_policy_recorded",
            "rollback_target_verified",
            "Rust worker runtime readiness is not proven",
            "Python old-consumer shutdown proof is missing",
            "queue drain observation is missing",
            "no-dual-consumer evidence is missing",
        ),
    }


def audit_restore_runtime_and_storage_contracts(
    *,
    runtime_job_queue_contracts_rs: str,
    storage_artifact_handoff_contracts_rs: str,
    storage_artifact_handoff_fixture: str,
) -> dict[str, bool]:
    runtime = _normalize(runtime_job_queue_contracts_rs)
    storage = _normalize(storage_artifact_handoff_contracts_rs)
    restore_contract = _restore_contract(storage_artifact_handoff_fixture)
    missing_gates = restore_contract["required_missing_gates"]

    return {
        "runtime_contract_keeps_python_default_and_rust_candidate_separate": _has_all(
            runtime,
            'domain: "restore_trigger_to_python_taskiq".to_string()',
            "Python restore_user_task opt-in rollback compatibility; default-disabled through PYTHON_RESTORE_WORKER_ENABLED=false",
            "Python restore runtime/import closeout for rollback compatibility only",
            "default Rust restore executor uses job_id + filename",
            "forbidden: Rust restore-worker and Python restore_user_task must not run in parallel for the same restore AsyncJob/job_id/filename",
            'domain: "restore_artifact_execute".to_string()',
            "queue: DEFAULT_RESTORE_QUEUE_NAME.to_string()",
            'task_name: "rust.restore.execute".to_string()',
            "expired processing-deadline entries move one processing payload back to rust-restore-artifact per worker-loop iteration before the next blocking claim",
            "Rust restore-worker owns the default restore artifact execute runtime",
            "does not prove restore storage/artifact ownership transfer",
        ),
        "storage_contract_records_restore_handoff_packet_below_owner_transfer": _has_all(
            storage,
            "Rust exact-match restore trigger plus Rust restore-worker default runtime",
            "Python restore_user_task default-disabled no-dual/old-consumer shutdown guard",
            "Python restore_user_task, restore_from_backup, and import_user_data remain rollback/reference paths only",
            "restore handoff evidence proof-gate",
            "uploads extraction and storage/artifact rollback remain below storage handoff until live drain/no-dual-consumer/rollback evidence, external sign-off, and manifest flip close the handoff gate",
        ),
        "restore_fixture_keeps_live_handoff_gates_missing": (
            restore_contract["narrow_acceptance_closed"] is False
            and restore_contract["handoff_ready"] is False
            and "restore handoff evidence proof-gate" in restore_contract["rust_landed_scope"]
            and all(
                gate in missing_gates
                for gate in [
                    "restore_executor_live_handoff_evidence",
                    "python_old_restore_consumer_shutdown_proof",
                    "queue_drain_no_dual_consumer_observation",
                    "stage_and_swap_parity",
                    "import_restore_closeout_handoff",
                    "uploads_extraction_owner_transfer",
                    "rollback_after_rust_restore_effects",
                    "external_storage_signoff_verdict",
                    "route_owner_manifest_storage_flip",
                ]
            )
        ),
    }


def audit_restore_specific_evaluator_source(
    *,
    restore_handoff_evidence_rs: str,
    api_shell_app_rs: str,
    api_shell_lib_rs: str,
) -> dict[str, bool]:
    evaluator = _normalize(restore_handoff_evidence_rs)
    route_sources = _normalize("\n".join([api_shell_app_rs, api_shell_lib_rs]))
    return {
        "restore_specific_evaluator_combines_worker_and_restore_gates": _has_all(
            evaluator,
            "RESTORE_HANDOFF_EVIDENCE_STOP_LINE",
            "RestoreSpecificHandoffEvidence",
            "RestoreHandoffEvidenceInput",
            "RestoreHandoffEvidenceDecision",
            "worker_handoff_evidence",
            "evaluate_worker_handoff_evidence",
            "fn has_identity_material(value: &str) -> bool",
            "!value.trim().is_empty() && has_identity_material(value)",
            "restore_handoff_evidence_ready",
            "worker_handoff_evidence_ready",
            "stage_and_swap_parity_evidence",
            "import_restore_closeout_handoff_evidence",
            "uploads_extraction_owner_transfer_evidence",
            "rollback_after_rust_restore_effects_evidence",
            "external_storage_signoff_evidence",
            "route_owner_manifest_storage_flip_evidence",
            "domain must be restore_artifact",
            "worker handoff evidence domain must be restore_executor",
            "restore_executor worker handoff evidence is missing",
            "stage-and-swap parity evidence is missing",
            "import/restore closeout handoff evidence is missing",
            "uploads extraction owner transfer evidence is missing",
            "rollback after Rust restore effects evidence is missing",
            "external storage sign-off verdict is missing",
            "route-owner manifest storage flip evidence is missing",
            "restore_handoff_evidence_rejects_separator_only_restore_specific_refs",
        ),
        "restore_specific_evaluator_stop_line_keeps_nonclaims": _has_all(
            restore_handoff_evidence_rs,
            "Restore handoff evidence is Phase 3 decision evidence only",
            "does not stop Python workers",
            "drain queues",
            "run restore/import",
            "mutate uploads",
            "flip route-owner manifest fields",
            "complete storage/artifact handoff",
            "broaden /api",
            "retire Python",
        ),
        "candidate_write_route_exposes_restore_specific_evaluator_only_in_candidate_write": _has_all(
            route_sources,
            "pub mod restore_handoff_evidence",
            "RestoreHandoffEvidenceDecision",
            "RestoreHandoffEvidenceInput",
            "evaluate_restore_handoff_evidence",
            '"/_internal/candidate-write/restore/handoff/evaluate"',
            "candidate_write_restore_handoff_evaluate",
            "restore handoff evaluation is only exposed in candidate_write mode",
            "router_evaluates_candidate_write_restore_handoff_evidence_with_stop_line",
        ),
    }


def audit_restore_runtime_unit_scaffold(
    *,
    api_shell_main_rs: str,
    candidate_write_rs: str,
    dockerfile: str,
    docker_compose: str,
    docker_entrypoint: str,
) -> dict[str, bool]:
    main = _normalize(api_shell_main_rs)
    candidate = _normalize(candidate_write_rs)
    restore_service = _normalize(
        _snippet(
            docker_compose,
            "  blackbox-rust-restore-worker:",
            "  blackbox-rust-maintenance-worker:",
        )
    )
    entrypoint = _normalize(docker_entrypoint)
    dockerfile_norm = _normalize(dockerfile)
    return {
        "rust_binary_routes_restore_role_to_restore_worker": _has_all(
            main,
            "run_restore_worker",
            'Some("restore-worker")',
            "run_restore_worker(&candidate_config)",
            "restore worker should start",
        ),
        "restore_worker_loop_dequeues_rust_restore_queue_and_executes_restore_runtime": _has_all(
            candidate,
            "pub async fn run_restore_worker(config: &CandidateWriteConfig)",
            "RedisRestoreWorkerQueue::new(&config.redis_url, config.restore_queue_name.clone())",
            "requeue_one_expired_restore_processing_payload()",
            "queue.dequeue_restore().await",
            "execute_restore_runtime_live(&lease.envelope.kwargs, &config.storage_path)",
            "queue.handle_restore_failure(lease, &err).await",
            "RESTORE_EXECUTE_TASK_NAME",
            "rust.restore.execute",
            "ARTIFACT_WORKER_DEAD_LETTER_SUFFIX",
        ),
        "dockerfile_exposes_restore_worker_runtime_target": _has_all(
            dockerfile_norm,
            "FROM rust-runtime-base AS rust-restore-worker-runtime",
            'LABEL io.blackbox.runtime-unit="rust-restore-worker"',
            "ENV BLACKBOX_RUNTIME_ROLE=rust-restore-worker",
        ),
        "entrypoint_maps_restore_runtime_role_to_restore_worker_binary_role": _has_all(
            entrypoint,
            "run_rust_restore_worker()",
            'export BLACKBOX_RUST_ROLE="restore-worker"',
            'export RUST_RUNTIME_MODE="${RUST_RUNTIME_MODE:-candidate_write}"',
            "rust-restore-worker)",
            "run_rust_restore_worker",
        ),
        "compose_exposes_dedicated_restore_worker_service_with_candidate_mode": _has_all(
            restore_service,
            "blackbox-rust-restore-worker:",
            "target: ${BLACKBOX_RUST_RESTORE_WORKER_BUILD_TARGET:-rust-restore-worker-runtime}",
            "BLACKBOX_RUNTIME_ROLE: rust-restore-worker",
            "STORAGE_PATH: /app/backend/storage",
            "RUST_RUNTIME_MODE: ${RUST_RUNTIME_MODE:-candidate_write}",
            "blackbox-rust-api:",
            "condition: service_started",
            "/app/backend/storage",
            "BLACKBOX_RUST_ROLE=restore-worker",
        ),
    }


def audit_restore_no_dual_chain(restore_no_dual_consumer_audit: str) -> dict[str, bool]:
    normalized = _normalize(restore_no_dual_consumer_audit)
    return {
        "restore_no_dual_audit_feeds_handoff_packet_without_claiming_it": _has_all(
            normalized,
            "restore_no_dual_consumer_truth_ready",
            "python_old_restore_consumer_shutdown_guard_ready",
            "python_old_restore_consumer_shutdown_proof_ready",
            "queue_drain_no_dual_consumer_observation_ready",
            "restore_executor_live_handoff_ready",
            "restore_runtime_handoff_ready",
            "unit-level guard evidence only",
            "not storage/artifact handoff or live queue-drain proof",
        ),
    }


def audit_restore_stage_swap_parity_chain(
    restore_stage_swap_parity_audit: str,
) -> dict[str, bool]:
    normalized = _normalize(restore_stage_swap_parity_audit)
    return {
        "restore_stage_swap_audit_feeds_handoff_packet_without_claiming_live_handoff": _has_all(
            normalized,
            "restore_stage_swap_parity_truth_ready",
            "stage_and_swap_parity_plan_ready",
            "stage_and_swap_parity_ready",
            '"stage_and_swap_parity_ready": False',
            "uploads_extraction_owner_transfer_ready",
            '"uploads_extraction_owner_transfer_ready": False',
            "restore_runtime_handoff_ready",
            '"restore_runtime_handoff_ready": False',
            "storage_artifact_handoff_ready",
            '"storage_artifact_handoff_ready": False',
            "python_retirement_ready",
            '"python_retirement_ready": False',
            "live uploads extraction owner transfer",
            "storage/artifact handoff",
            "remain false",
        ),
    }


def audit_docs(backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_section = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    evidence_section = _normalize(
        _section(verification_evidence, "## Restore handoff evidence proof-gate")
        + "\n"
        + _section(verification_evidence, "## Restore runtime live probe harness")
    )
    return {
        "readme_indexes_restore_handoff_evidence_proof_gate": _has_all(
            readme_section,
            "`audit_backend_rust_restore_handoff_evidence_truth.py`",
            "restore handoff evidence proof-gate",
            "restore_stage_swap_parity_truth_ready",
            "stage_and_swap_parity_plan_ready=true",
            "stage_and_swap_parity_ready=false",
            "`run_backend_rust_restore_handoff_runtime_probe.py`",
            "live Docker/Redis observation",
            "restore_executor_live_handoff_ready=true",
            "not restore/import execution",
            "blackbox-rust-restore-worker",
            "rust-restore-worker-runtime",
            "run_restore_worker",
            "runnable restore worker unit evidence",
            "not live old-consumer shutdown proof",
            "worker_handoff_evidence.rs",
            "worker_owner_flip_guard.rs",
            "restore_handoff_evidence.rs",
            "restore_executor",
            "old-consumer shutdown proof",
            "queue drain/no-dual-consumer observation",
            "restore runtime handoff false",
            "storage/artifact handoff false",
            "Python retirement false",
        ),
        "verification_indexes_restore_handoff_command_and_nonclaims": _has_all(
            evidence_section,
            "python3 scripts/audit_backend_rust_restore_handoff_evidence_truth.py --artifacts-dir .omx/artifacts/restore-handoff-evidence-truth-audit",
            "restore_handoff_evidence_packet_ready",
            "restore_specific_handoff_evaluator_ready",
            "restore_stage_swap_parity_truth_ready",
            "stage_and_swap_parity_plan_ready=true",
            "stage_and_swap_parity_ready=false",
            "restore_worker_runtime_unit_ready",
            "python3 scripts/run_backend_rust_restore_handoff_runtime_probe.py",
            "live `blackbox-rust-drill` stack",
            "blackbox-rust-restore-worker",
            "rust-restore-worker-runtime",
            "run_restore_worker",
            "restore_executor_live_handoff_ready",
            "python_old_restore_consumer_shutdown_proof_ready",
            "queue_drain_no_dual_consumer_observation_ready",
            "restore_runtime_handoff_ready",
            "storage_artifact_handoff_ready",
            "python_retirement_ready",
            "does **not** prove live old-consumer shutdown",
            "does **not** prove restore runtime handoff",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Python retirement",
        ),
    }


def restore_runtime_live_probe_gates(
    restore_runtime_live_probe_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not restore_runtime_live_probe_summary:
        return {
            "restore_executor_live_handoff_ready": False,
            "python_old_restore_consumer_shutdown_proof_ready": False,
            "queue_drain_no_dual_consumer_observation_ready": False,
        }
    stop_line = restore_runtime_live_probe_summary.get("stop_line", {})
    non_claims = " ".join(restore_runtime_live_probe_summary.get("non_claims", []))
    probe_nonclaims_preserved = (
        "It does not execute restore/import work." in non_claims
        and "It does not prove status closeout parity" in non_claims
        and "storage/artifact handoff" in non_claims
        and "Python retirement" in non_claims
    )
    return {
        "restore_executor_live_handoff_ready": bool(
            stop_line.get("restore_runtime_live_probe_executable") is True
            and stop_line.get("restore_worker_container_ready") is True
            and stop_line.get("python_old_restore_consumer_shutdown_proof_ready")
            is True
            and stop_line.get("queue_drain_no_dual_consumer_observation_ready")
            is True
            and stop_line.get("restore_executor_live_handoff_ready") is True
            and probe_nonclaims_preserved
        ),
        "python_old_restore_consumer_shutdown_proof_ready": bool(
            stop_line.get("python_old_restore_consumer_shutdown_proof_ready") is True
            and probe_nonclaims_preserved
        ),
        "queue_drain_no_dual_consumer_observation_ready": bool(
            stop_line.get("queue_drain_no_dual_consumer_observation_ready") is True
            and probe_nonclaims_preserved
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


def restore_handoff_current_summary_gates(
    restore_handoff_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not restore_handoff_summary:
        return {
            "restore_handoff_evidence_current_ready": False,
            "restore_handoff_packet_current_ready": False,
            "restore_worker_runtime_unit_current_ready": False,
            "restore_live_probe_observation_ready": False,
            "restore_stage_swap_plan_current_ready": False,
            "restore_status_closeout_parity_evidence_ready": False,
            "restore_in_flight_rollback_policy_evidence_ready": False,
            "rollback_after_rust_restore_effects_evidence_ready": False,
            "restore_handoff_dependency_chain_ready": False,
            "restore_handoff_nonclaims_preserved": False,
        }

    packet_ready = _evidence_ref_ready(
        restore_handoff_summary.get("restore_handoff_packet")
    )
    worker_runtime_ready = _evidence_ref_ready(
        restore_handoff_summary.get("restore_worker_runtime_unit")
    )
    live_probe_ready = _evidence_ref_ready(
        restore_handoff_summary.get("restore_live_probe_observation")
    )
    stage_swap_ready = _evidence_ref_ready(
        restore_handoff_summary.get("stage_swap_parity_plan")
    )
    status_closeout_ready = _evidence_ref_ready(
        restore_handoff_summary.get("restore_status_closeout_parity_evidence")
    )
    in_flight_rollback_ready = _evidence_ref_ready(
        restore_handoff_summary.get("restore_in_flight_rollback_policy_evidence")
    )
    rollback_after_effects_ready = _evidence_ref_ready(
        restore_handoff_summary.get("rollback_after_rust_restore_effects_evidence")
    )

    stop_line = restore_handoff_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("restore_handoff_evidence_truth_ready") is True
        and stop_line.get("restore_stage_swap_parity_truth_ready") is True
        and stop_line.get("public_route_family_matrix_truth_ready") is True
        and stop_line.get("route_owner_manifest_schema_truth_ready") is True
        and stop_line.get("storage_artifact_blocker_truth_ready") is True
    )

    non_claims = " ".join(restore_handoff_summary.get("non_claims", []))
    nonclaims_preserved = (
        "not restore/import execution" in non_claims
        and "not restore/import status closeout handoff" in non_claims
        and "not restore runtime handoff" in non_claims
        and "not storage/artifact ownership handoff" in non_claims
        and "not broad /api cutover" in non_claims
        and "not Python retirement" in non_claims
    )
    current_ready = (
        packet_ready
        and worker_runtime_ready
        and live_probe_ready
        and stage_swap_ready
        and status_closeout_ready
        and in_flight_rollback_ready
        and rollback_after_effects_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "restore_handoff_evidence_current_ready": current_ready,
        "restore_handoff_packet_current_ready": packet_ready,
        "restore_worker_runtime_unit_current_ready": worker_runtime_ready,
        "restore_live_probe_observation_ready": live_probe_ready,
        "restore_stage_swap_plan_current_ready": stage_swap_ready,
        "restore_status_closeout_parity_evidence_ready": status_closeout_ready,
        "restore_in_flight_rollback_policy_evidence_ready": in_flight_rollback_ready,
        "rollback_after_rust_restore_effects_evidence_ready": rollback_after_effects_ready,
        "restore_handoff_dependency_chain_ready": dependency_ready,
        "restore_handoff_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    worker_handoff_evidence_rs: str,
    worker_owner_flip_guard_rs: str,
    restore_handoff_evidence_rs: str,
    api_shell_main_rs: str,
    api_shell_app_rs: str,
    api_shell_lib_rs: str,
    candidate_write_rs: str,
    runtime_job_queue_contracts_rs: str,
    storage_artifact_handoff_contracts_rs: str,
    storage_artifact_handoff_fixture: str,
    restore_no_dual_consumer_audit: str,
    restore_stage_swap_parity_audit: str,
    dockerfile: str,
    docker_compose: str,
    docker_entrypoint: str,
    backend_rust_readme: str,
    verification_evidence: str,
    restore_runtime_live_probe_summary: dict[str, Any] | None = None,
    restore_handoff_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    packet = audit_worker_handoff_packet_source(
        worker_handoff_evidence_rs,
        worker_owner_flip_guard_rs,
    )
    contracts = audit_restore_runtime_and_storage_contracts(
        runtime_job_queue_contracts_rs=runtime_job_queue_contracts_rs,
        storage_artifact_handoff_contracts_rs=storage_artifact_handoff_contracts_rs,
        storage_artifact_handoff_fixture=storage_artifact_handoff_fixture,
    )
    restore_specific_evaluator = audit_restore_specific_evaluator_source(
        restore_handoff_evidence_rs=restore_handoff_evidence_rs,
        api_shell_app_rs=api_shell_app_rs,
        api_shell_lib_rs=api_shell_lib_rs,
    )
    runtime_unit = audit_restore_runtime_unit_scaffold(
        api_shell_main_rs=api_shell_main_rs,
        candidate_write_rs=candidate_write_rs,
        dockerfile=dockerfile,
        docker_compose=docker_compose,
        docker_entrypoint=docker_entrypoint,
    )
    no_dual_chain = audit_restore_no_dual_chain(restore_no_dual_consumer_audit)
    stage_swap_chain = audit_restore_stage_swap_parity_chain(
        restore_stage_swap_parity_audit
    )
    docs = audit_docs(backend_rust_readme, verification_evidence)
    live_probe_gates = restore_runtime_live_probe_gates(
        restore_runtime_live_probe_summary
    )
    restore_handoff_current = restore_handoff_current_summary_gates(
        restore_handoff_summary
    )

    stop_line = {
        "worker_handoff_packet_source_ready": all(packet.values()),
        "restore_specific_handoff_evaluator_ready": all(restore_specific_evaluator.values()),
        "restore_runtime_unit_scaffold_ready": all(runtime_unit.values()),
        "restore_runtime_storage_contract_ready": all(contracts.values()),
        "restore_guard_chain_ready": all(no_dual_chain.values()),
        "restore_stage_swap_parity_chain_ready": all(stage_swap_chain.values()),
        "docs_index_ready": all(docs.values()),
    }
    stop_line["restore_handoff_evidence_truth_ready"] = all(stop_line.values())

    restore_handoff_gates = {
        "restore_handoff_evidence_packet_ready": stop_line[
            "restore_handoff_evidence_truth_ready"
        ],
        "restore_specific_handoff_evaluator_ready": stop_line[
            "restore_specific_handoff_evaluator_ready"
        ],
        "restore_stage_swap_parity_truth_ready": stop_line[
            "restore_stage_swap_parity_chain_ready"
        ],
        "stage_and_swap_parity_plan_ready": stop_line[
            "restore_stage_swap_parity_chain_ready"
        ],
        "stage_and_swap_parity_ready": False,
        "restore_worker_runtime_unit_ready": stop_line[
            "restore_runtime_unit_scaffold_ready"
        ],
        "restore_executor_live_handoff_ready": live_probe_gates[
            "restore_executor_live_handoff_ready"
        ],
        "python_old_restore_consumer_shutdown_proof_ready": live_probe_gates[
            "python_old_restore_consumer_shutdown_proof_ready"
        ],
        "queue_drain_no_dual_consumer_observation_ready": live_probe_gates[
            "queue_drain_no_dual_consumer_observation_ready"
        ],
        "restore_status_closeout_parity_ready": False,
        "restore_in_flight_rollback_policy_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "python_retirement_ready": False,
    }

    if stop_line["restore_handoff_evidence_truth_ready"]:
        if live_probe_gates["restore_executor_live_handoff_ready"]:
            live_probe_sentence = (
                "A current restore runtime live probe can satisfy the restore executor "
                "container, Python old-consumer shutdown, and queue-drain/no-dual-consumer "
                "observation gates, but that probe is live Docker/Redis observation only "
                "and does not execute restore/import or prove status closeout parity. "
            )
        else:
            live_probe_sentence = (
                "Current repo truth records the evaluator, packet/gate, and runnable "
                "restore worker unit evidence only; live restore executor handoff, "
                "live old-consumer shutdown proof, and queue-drain/no-dual-consumer "
                "observation remain false. "
            )
        conclusion = (
            "Restore handoff evidence proof-gate is explicit and executable: "
            "the restore-specific evaluator combines the generic worker handoff "
            "evidence packet for restore_executor with a now-indexed stage-and-swap "
            "parity proof-gate, "
            "import/restore closeout handoff, uploads extraction transfer, rollback "
            "after Rust restore effects, external storage sign-off, and route-owner "
            "manifest storage flip gates, and the repo exposes a dedicated "
            "blackbox-rust-restore-worker runtime unit wired to run_restore_worker. "
            f"{live_probe_sentence}"
            "Restore runtime handoff, storage/artifact handoff, and Python retirement "
            "remain false."
        )
    else:
        failing = [
            name
            for name, ok in stop_line.items()
            if name != "restore_handoff_evidence_truth_ready" and not ok
        ]
        conclusion = (
            "Restore handoff evidence proof-gate truth still drifts across required "
            "repo artifacts: " + ", ".join(failing) + "."
        )

    return {
        "files": {
            "worker_handoff_evidence_rs": display_path(WORKER_HANDOFF_EVIDENCE_RS),
            "worker_owner_flip_guard_rs": display_path(WORKER_OWNER_FLIP_GUARD_RS),
            "restore_handoff_evidence_rs": display_path(RESTORE_HANDOFF_EVIDENCE_RS),
            "restore_stage_swap_parity_audit": display_path(
                RESTORE_STAGE_SWAP_PARITY_AUDIT
            ),
            "api_shell_main_rs": display_path(API_SHELL_MAIN_RS),
            "api_shell_app_rs": display_path(API_SHELL_APP_RS),
            "api_shell_lib_rs": display_path(API_SHELL_LIB_RS),
            "candidate_write_rs": display_path(CANDIDATE_WRITE_RS),
            "runtime_job_queue_contracts_rs": display_path(RUNTIME_JOB_QUEUE_CONTRACTS_RS),
            "storage_artifact_handoff_contracts_rs": display_path(
                STORAGE_ARTIFACT_HANDOFF_CONTRACTS_RS
            ),
            "storage_artifact_handoff_fixture": display_path(
                STORAGE_ARTIFACT_HANDOFF_FIXTURE
            ),
            "restore_no_dual_consumer_audit": display_path(
                RESTORE_NO_DUAL_CONSUMER_AUDIT
            ),
            "restore_runtime_live_probe": display_path(RESTORE_RUNTIME_LIVE_PROBE),
            "restore_handoff_current_summary": display_path(
                RESTORE_HANDOFF_CURRENT_SUMMARY
            ),
            "dockerfile": display_path(DOCKERFILE),
            "docker_compose": display_path(DOCKER_COMPOSE),
            "docker_entrypoint": display_path(DOCKER_ENTRYPOINT),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "worker_handoff_packet": packet,
            "restore_specific_handoff_evaluator": restore_specific_evaluator,
            "restore_runtime_unit_scaffold": runtime_unit,
            "restore_runtime_storage_contracts": contracts,
            "restore_guard_chain": no_dual_chain,
            "restore_stage_swap_parity_chain": stage_swap_chain,
            "docs": docs,
            "restore_handoff_current": restore_handoff_current,
        },
        "stop_line": stop_line,
        "restore_handoff_gates": restore_handoff_gates,
        "restore_runtime_live_probe_gates": live_probe_gates,
        "restore_handoff_current": restore_handoff_current,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit restore handoff evidence proof-gate readiness without claiming live "
            "restore runtime or storage/artifact handoff."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        worker_handoff_evidence_rs=_read(WORKER_HANDOFF_EVIDENCE_RS),
        worker_owner_flip_guard_rs=_read(WORKER_OWNER_FLIP_GUARD_RS),
        restore_handoff_evidence_rs=_read(RESTORE_HANDOFF_EVIDENCE_RS),
        api_shell_main_rs=_read(API_SHELL_MAIN_RS),
        api_shell_app_rs=_read(API_SHELL_APP_RS),
        api_shell_lib_rs=_read(API_SHELL_LIB_RS),
        candidate_write_rs=_read(CANDIDATE_WRITE_RS),
        runtime_job_queue_contracts_rs=_read(RUNTIME_JOB_QUEUE_CONTRACTS_RS),
        storage_artifact_handoff_contracts_rs=_read(STORAGE_ARTIFACT_HANDOFF_CONTRACTS_RS),
        storage_artifact_handoff_fixture=_read(STORAGE_ARTIFACT_HANDOFF_FIXTURE),
        restore_no_dual_consumer_audit=_read(RESTORE_NO_DUAL_CONSUMER_AUDIT),
        restore_stage_swap_parity_audit=_read(RESTORE_STAGE_SWAP_PARITY_AUDIT),
        dockerfile=_read(DOCKERFILE),
        docker_compose=_read(DOCKER_COMPOSE),
        docker_entrypoint=_read(DOCKER_ENTRYPOINT),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        restore_runtime_live_probe_summary=_read_json_if_exists(
            RESTORE_RUNTIME_LIVE_PROBE
        ),
        restore_handoff_summary=_read_json_if_exists(
            RESTORE_HANDOFF_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")

    print(f"[restore-handoff-evidence-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(json.dumps(summary["restore_handoff_gates"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["restore_handoff_evidence_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
