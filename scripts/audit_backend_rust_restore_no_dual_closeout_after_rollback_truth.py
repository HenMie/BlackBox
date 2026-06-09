#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKER_OWNER_FLIP_GUARD_RS = REPO_ROOT / "rust/crates/api-shell/src/worker_owner_flip_guard.rs"
WORKER_HANDOFF_EVIDENCE_RS = REPO_ROOT / "rust/crates/api-shell/src/worker_handoff_evidence.rs"
RESTORE_HANDOFF_EVIDENCE_RS = REPO_ROOT / "rust/crates/api-shell/src/restore_handoff_evidence.rs"
CANDIDATE_WRITE_RS = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
RESTORE_CLOSEOUT_PLAN_RS = REPO_ROOT / "rust/crates/api-shell/src/restore_closeout_plan.rs"
RESTORE_NO_DUAL_CONSUMER_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_no_dual_consumer_truth.py"
)
RESTORE_ROLLBACK_POLICY_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_rollback_policy_truth.py"
)
RESTORE_CLOSEOUT_PLAN_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_closeout_plan_parity_truth.py"
)
RESTORE_SAME_EFFECTS_VISIBILITY_AUDIT = (
    REPO_ROOT
    / "scripts/audit_backend_rust_restore_same_effects_python_rollback_visibility_truth.py"
)
RESTORE_AFTER_EFFECTS_ACCEPTANCE_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_after_effects_rollback_acceptance.py"
)
RESTORE_NO_DUAL_CLOSEOUT_OBSERVATION = (
    REPO_ROOT
    / ".omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json"
)
RESTORE_NO_DUAL_CLOSEOUT_READINESS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/restore_no_dual_closeout_readiness.rs"
)
RESTORE_NO_DUAL_CLOSEOUT_READINESS_PROBE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/bin/restore_no_dual_closeout_readiness_probe.rs"
)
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
        / f"backend-rust-restore-no-dual-closeout-after-rollback-{now_utc_compact()}"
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


def _has_material_evidence(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and any(
        character.isalnum() for character in value
    )


def _all_material_evidence(values: Any) -> bool:
    return isinstance(values, list) and all(
        _has_material_evidence(value) for value in values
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


def audit_queue_no_dual_sources(
    *,
    worker_owner_flip_guard_rs: str,
    worker_handoff_evidence_rs: str,
    restore_handoff_evidence_rs: str,
    restore_no_dual_consumer_audit: str,
    restore_rollback_policy_audit: str,
) -> dict[str, bool]:
    owner_guard = _normalize(worker_owner_flip_guard_rs)
    worker_handoff = _normalize(worker_handoff_evidence_rs)
    restore_handoff = _normalize(restore_handoff_evidence_rs)
    no_dual_audit = _normalize(restore_no_dual_consumer_audit)
    rollback_audit = _normalize(restore_rollback_policy_audit)
    return {
        "owner_flip_guard_requires_queue_drain_no_dual_status_and_python_rollback": _has_all(
            owner_guard,
            "queue_drain_observed",
            "no_dual_consumer_observed",
            "status_closeout_parity_proven",
            "in_flight_rollback_policy_recorded",
            "rollback_target_verified",
            "queue drain observation is missing",
            "no-dual-consumer evidence is missing",
            "status closeout parity is not proven",
            "forbid dual consumers for the same job identity",
            "preserve status closeout ownership",
            "verify Python rollback target",
        ),
        "worker_handoff_observation_shape_requires_zero_queues_and_single_owner": _has_all(
            worker_handoff,
            "WorkerQueueDrainObservation",
            "old_owner_domain_depth",
            "old_owner_domain_filter_evidence",
            "rust_ready_queue_depth == 0",
            "rust_processing_queue_depth == 0",
            "old_owner_domain_depth == 0",
            "WorkerNoDualConsumerObservation",
            "python_consumer_stopped",
            "rust_consumer_single_owner",
            "no_dual_consumer_observed",
            "queue-drain observation",
            "no-dual-consumer observation",
        ),
        "restore_handoff_requires_restore_executor_worker_evidence_and_duplicate_closeout_policy": _has_all(
            restore_handoff,
            "worker handoff evidence domain must be restore_executor",
            "restore_executor worker handoff evidence is missing",
            "rollback after Rust restore effects evidence is missing",
            "without dual consumers, duplicate closeout, or orphaned uploads",
            "Python restore_user_task, restore/import closeout, uploads extraction, and storage/artifact rollback",
            "drain queues",
            "run restore/import",
        ),
        "restore_no_dual_consumer_audit_keeps_live_observation_gates_false": _has_all(
            no_dual_audit,
            "restore_no_dual_consumer_guard_ready",
            "python_old_restore_consumer_shutdown_proof_ready",
            "queue_drain_no_dual_consumer_observation_ready",
            "restore_executor_live_handoff_ready",
            "restore_runtime_handoff_ready",
            '"queue_drain_no_dual_consumer_observation_ready": False',
            '"restore_executor_live_handoff_ready": False',
        ),
        "restore_rollback_policy_audit_keeps_queue_drain_and_executor_handoff_false": _has_all(
            rollback_audit,
            "queue_drain_no_dual_consumer_observation_ready",
            "restore_executor_live_handoff_ready",
            '"queue_drain_no_dual_consumer_observation_ready": False',
            '"restore_executor_live_handoff_ready": False',
            "active Rust restore job_id finishes through Rust closeout or fails/dead-letters",
            "already-enqueued Python restore_user_task jobs remain on Python",
        ),
    }


def audit_duplicate_closeout_sources(
    *,
    candidate_write_rs: str,
    restore_closeout_plan_rs: str,
    restore_closeout_plan_audit: str,
) -> dict[str, bool]:
    candidate = _normalize(candidate_write_rs)
    closeout_plan = _normalize(restore_closeout_plan_rs)
    closeout_audit = _normalize(restore_closeout_plan_audit)
    return {
        "restore_execute_response_preserves_identity_effects_and_closeout_payload": _has_all(
            candidate,
            "pub struct CandidateRestoreExecuteResponse",
            "pub job_id: String",
            "pub status: String",
            "pub staged_upload_files: Vec<String>",
            "pub replaced_existing_uploads: bool",
            "pub queued_rebuild_jobs: Vec<CandidateBackupRestoreVectorRebuildQueuedJob>",
            "pub error: Option<String>",
            "mark_restore_runtime_completed(request.job_id, &response)",
        ),
        "rust_restore_closeout_uses_single_shared_plan_for_same_job_identity": _has_all(
            candidate,
            "async fn mark_restore_runtime_completed(",
            "job_type = 'restore'",
            "let result_json = serde_json::to_value(result)?",
            "plan_restore_runtime_closeout_for_task(",
            "user_id.to_string()",
            "job_id.to_string()",
            "let job_closeout = closeout_plan.job_closeout",
            "WHERE id = $1",
            "SET status = 'completed'",
            "SET status = 'failed'",
        ),
        "closeout_plan_echoes_restore_task_identity_and_preserves_success_result": _has_all(
            closeout_plan,
            "pub fn plan_restore_runtime_closeout_for_task",
            "user_id: Some(user_id.into())",
            "job_id: Some(job_id.into())",
            "plan_restore_runtime_closeout(result)",
            "plan_restore_job_closeout_preserves_success_result",
            "plan_restore_runtime_closeout_for_task_echoes_restore_task_identity",
        ),
        "closeout_parity_audit_keeps_closeout_handoff_false_until_live_handoff": _has_all(
            closeout_audit,
            "restore_status_closeout_parity_plan_ready=true",
            "restore_status_closeout_parity_ready=false",
            "not live restore/import status closeout handoff",
            "restore_runtime_handoff_ready=false",
            "storage_artifact_handoff_ready=false",
            "python_retirement_ready=false",
        ),
    }


def audit_acceptance_shape(acceptance_audit: str) -> dict[str, bool]:
    source = _normalize(acceptance_audit)
    return {
        "after_effects_acceptance_requires_no_dual_duplicate_closeout_item": _has_all(
            source,
            '"id": "no_dual_consumer_or_duplicate_closeout_after_rollback"',
            "queue drain/no-dual-consumer observation must stay true through rollback",
            "AsyncJob closeout must not be duplicated by Python and Rust",
            "dual-consumer/duplicate-closeout observation",
        ),
        "after_effects_acceptance_keeps_restore_runtime_storage_and_retirement_false": _has_all(
            source,
            '"rollback_after_rust_restore_effects_ready": False',
            '"uploads_extraction_owner_transfer_ready": False',
            '"restore_runtime_handoff_ready": False',
            '"storage_artifact_handoff_ready": False',
            '"python_retirement_ready": False',
        ),
    }


def audit_same_effects_visibility_dependency(same_effects_visibility_audit: str) -> dict[str, bool]:
    source = _normalize(same_effects_visibility_audit)
    return {
        "same_effects_visibility_packet_is_available_before_no_dual_claims": _has_all(
            source,
            "def _candidate_restore_same_effects_python_rollback_visibility_packet(",
            "def _candidate_restore_same_effects_python_rollback_visibility_matches_packet(",
            '"job_id"',
            '"staged_upload_files"',
            '"queued_rebuild_jobs"',
            '"python_visible_upload_paths"',
            '"fallback_reextraction_observed"',
            '"orphan_upload_paths_observed"',
            '"same_effects_python_rollback_visibility_ready": False',
            '"rollback_after_rust_restore_effects_ready": False',
            "It does not prove same-effects Python rollback visibility.",
        ),
    }


def audit_docs(backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_section = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    evidence_section = _normalize(
        _section(
            verification_evidence,
            "## Restore no-dual / duplicate-closeout after rollback proof shape",
        )
    )
    command = (
        "python3 scripts/audit_backend_rust_restore_no_dual_closeout_after_rollback_truth.py "
        "--artifacts-dir .omx/artifacts/restore-no-dual-closeout-after-rollback-truth-audit"
    )
    return {
        "readme_indexes_no_dual_closeout_after_rollback_nonclaim": _has_all(
            readme_section,
            "audit_backend_rust_restore_no_dual_closeout_after_rollback_truth.py",
            "no-dual / duplicate-closeout after rollback proof shape",
            "no_dual_consumer_or_duplicate_closeout_after_rollback_shape_ready=true",
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready=false",
            "queue_drain_no_dual_consumer_observation_ready=false",
            "restore_executor_live_handoff_ready=false",
            "same-effects Python rollback visibility packet",
            "not live rollback-after-effects evidence",
            "not restore runtime handoff",
            "not storage/artifact handoff",
            "not broad `/api` restore routing",
        ),
        "verification_indexes_no_dual_closeout_command_and_false_live_gates": _has_all(
            evidence_section,
            command,
            "restore_no_dual_closeout_after_rollback_truth_ready=true",
            "no_dual_consumer_or_duplicate_closeout_after_rollback_shape_ready=true",
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready=false",
            "queue_drain_no_dual_consumer_observation_ready=false",
            "restore_executor_live_handoff_ready=false",
            "same_effects_visibility_packet_ref",
            "rollback_after_rust_restore_effects_ready=false",
            "restore_runtime_handoff_ready=false",
            "storage_artifact_handoff_ready=false",
            "broad_public_api_cutover_ready=false",
            "python_retirement_ready=false",
            "does **not** prove no-dual-consumer observation through rollback",
            "does **not** prove duplicate-closeout absence after rollback",
            "does **not** prove restore runtime handoff",
            "does **not** prove broad public `/api` cutover",
        ),
    }


def required_live_observation_fields() -> list[str]:
    return [
        "user_id",
        "job_id",
        "rollback_event_id",
        "rust_consumer_identity",
        "python_consumer_identity",
        "python_consumer_stopped",
        "rust_consumer_single_owner",
        "old_owner_queue_name",
        "old_owner_domain_depth",
        "rust_ready_queue_depth",
        "rust_processing_queue_depth",
        "same_effects_visibility_packet_ref",
        "python_visible_upload_paths",
        "async_job_closeout_writer",
        "async_job_closeout_count",
        "pre_rollback_async_job_status",
        "post_rollback_async_job_status",
    ]


def _observation_field_shape_ready(observation: dict[str, Any]) -> bool:
    return (
        all(field in observation for field in required_live_observation_fields())
        and _has_material_evidence(observation.get("user_id"))
        and _has_material_evidence(observation.get("job_id"))
        and _has_material_evidence(observation.get("rollback_event_id"))
        and _has_material_evidence(observation.get("rust_consumer_identity"))
        and _has_material_evidence(observation.get("python_consumer_identity"))
        and observation.get("python_consumer_stopped") is True
        and observation.get("rust_consumer_single_owner") is True
        and _has_material_evidence(observation.get("old_owner_queue_name"))
        and observation.get("old_owner_domain_depth") == 0
        and observation.get("rust_ready_queue_depth") == 0
        and observation.get("rust_processing_queue_depth") == 0
        and _has_material_evidence(
            observation.get("same_effects_visibility_packet_ref")
        )
        and _all_material_evidence(observation.get("python_visible_upload_paths"))
        and len(observation.get("python_visible_upload_paths", [])) > 0
        and observation.get("async_job_closeout_writer") == "rust"
        and observation.get("async_job_closeout_count") == 1
        and observation.get("pre_rollback_async_job_status") in {"running", "completed"}
        and observation.get("post_rollback_async_job_status")
        in {"completed", "failed"}
    )


def no_dual_closeout_live_observation_gates(
    no_dual_closeout_observation_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not no_dual_closeout_observation_summary:
        return {
            "queue_drain_no_dual_consumer_observation_ready": False,
            "restore_executor_live_handoff_ready": False,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False,
            "live_observation_field_shape_ready": False,
            "live_observation_nonclaims_preserved": False,
        }

    stop_line = no_dual_closeout_observation_summary.get("stop_line", {})
    observation = no_dual_closeout_observation_summary.get("observation")
    if not isinstance(observation, dict):
        observation = no_dual_closeout_observation_summary.get(
            "no_dual_closeout_after_rollback_observation"
        )
    if not isinstance(observation, dict):
        observation = {}
    non_claims = " ".join(no_dual_closeout_observation_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove rollback after Rust restore effects." in non_claims
        and "It does not prove restore executor live handoff." in non_claims
        and "It does not prove restore runtime handoff." in non_claims
        and "It does not prove storage/artifact ownership handoff." in non_claims
        and "It does not prove broad public /api cutover." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    queue_ready = (
        stop_line.get("queue_drain_no_dual_consumer_observation_ready") is True
        and nonclaims_preserved
    )
    executor_ready = (
        queue_ready and stop_line.get("restore_executor_live_handoff_ready") is True
    )
    observation_ready = (
        executor_ready
        and stop_line.get("same_effects_python_rollback_visibility_ready") is True
        and stop_line.get(
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready"
        )
        is True
        and _observation_field_shape_ready(observation)
    )
    return {
        "queue_drain_no_dual_consumer_observation_ready": queue_ready,
        "restore_executor_live_handoff_ready": executor_ready,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": observation_ready,
        "live_observation_field_shape_ready": _observation_field_shape_ready(
            observation
        ),
        "live_observation_nonclaims_preserved": nonclaims_preserved,
    }


def restore_no_dual_closeout_readiness_gates(
    *,
    restore_no_dual_closeout_readiness_rs: str,
    restore_no_dual_closeout_readiness_probe_rs: str,
) -> dict[str, Any]:
    readiness_source = _normalize(restore_no_dual_closeout_readiness_rs)
    probe_source = _normalize(restore_no_dual_closeout_readiness_probe_rs)

    observation_shape_ready = _has_all(
        readiness_source,
        "RestoreNoDualCloseoutObservation",
        "RestoreNoDualCloseoutReadinessMaterializeRequest",
        "RestoreNoDualCloseoutReadinessSummary",
        "RestoreNoDualCloseoutObservationChecks",
        "RestoreNoDualCloseoutStopLine",
        "restore_no_dual_closeout_required_fields",
        "restore_no_dual_closeout_non_claims",
        "observation_present",
        "observation_field_shape_ready",
        "observation_nonclaims_preserved",
        "queue_drain_no_dual_consumer_observation_ready",
        "restore_executor_live_handoff_ready",
        "same_effects_python_rollback_visibility_ready",
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready",
    )
    required_fields_ready = _has_all(
        readiness_source,
        '"user_id"',
        '"job_id"',
        '"rollback_event_id"',
        '"rust_consumer_identity"',
        '"python_consumer_identity"',
        '"python_consumer_stopped"',
        '"rust_consumer_single_owner"',
        '"old_owner_queue_name"',
        '"old_owner_domain_depth"',
        '"rust_ready_queue_depth"',
        '"rust_processing_queue_depth"',
        '"same_effects_visibility_packet_ref"',
        '"python_visible_upload_paths"',
        '"async_job_closeout_writer"',
        '"async_job_closeout_count"',
        '"pre_rollback_async_job_status"',
        '"post_rollback_async_job_status"',
    )
    observation_validation_ready = _has_all(
        readiness_source,
        "has_material_evidence(&observation.user_id)",
        "has_material_evidence(&observation.job_id)",
        "has_material_evidence(&observation.rollback_event_id)",
        "has_material_evidence(&observation.rust_consumer_identity)",
        "has_material_evidence(&observation.python_consumer_identity)",
        "observation.python_consumer_stopped",
        "observation.rust_consumer_single_owner",
        "has_material_evidence(&observation.old_owner_queue_name)",
        "observation.old_owner_domain_depth == 0",
        "observation.rust_ready_queue_depth == 0",
        "observation.rust_processing_queue_depth == 0",
        "has_material_evidence(&observation.same_effects_visibility_packet_ref)",
        "!observation.python_visible_upload_paths.is_empty()",
        "all_material_evidence(&observation.python_visible_upload_paths)",
        'observation.async_job_closeout_writer == "rust"',
        "observation.async_job_closeout_count == 1",
        "status_before_rollback_ready",
        "status_after_rollback_ready",
    )
    proof_dependency_ready = _has_all(
        readiness_source,
        "queue_drain_no_dual_consumer_observation_ref",
        "restore_executor_live_handoff_ref",
        "same_effects_visibility_packet_ref",
        "has_material_evidence(&request.queue_drain_no_dual_consumer_observation_ref)",
        "has_material_evidence(&request.restore_executor_live_handoff_ref)",
        "has_material_evidence(&request.same_effects_visibility_packet_ref)",
        "rejects_separator_only_visibility_ref_and_upload_paths",
        "separator_only_dependency_refs_do_not_ready_no_dual_closeout",
    )
    false_handoff_gates_preserved = _has_all(
        readiness_source,
        "rollback_after_rust_restore_effects_ready: false",
        "restore_runtime_handoff_ready: false",
        "storage_artifact_handoff_ready: false",
        "broad_public_api_cutover_ready: false",
        "python_retirement_ready: false",
    )
    nonclaims_preserved = _has_all(
        readiness_source,
        "Restore no-dual / duplicate-closeout after rollback readiness is Rust materialized proof-shape evidence only",
        "It does not prove rollback after Rust restore effects.",
        "It does not prove restore executor live handoff.",
        "It does not prove restore runtime handoff.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove broad public /api cutover.",
        "It does not prove Python retirement.",
        "Current no-dual / duplicate-closeout observation is a partial prerequisite only, not final restore after-effects acceptance.",
    )
    probe_ready = _has_all(
        probe_source,
        "restore_no_dual_closeout_readiness_probe",
        "--sample-observation",
        "--queue-no-dual-proof",
        "--executor-handoff-proof",
        "--same-effects-visibility-proof",
        "sample_observation_with_proofs_stays_below_handoff_and_retirement",
        "compact_probe_json_round_trips_and_preserves_false_handoff_gates",
        "restore_no_dual_closeout_readiness",
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready",
        "queue_drain_no_dual_consumer_observation_ready",
        "restore_executor_live_handoff_ready",
        "same_effects_python_rollback_visibility_ready",
        "rollback_after_rust_restore_effects_ready",
        "restore_runtime_handoff_ready",
        "storage_artifact_handoff_ready",
        "broad_public_api_cutover_ready",
        "python_retirement_ready",
    )
    readiness_ready = (
        observation_shape_ready
        and required_fields_ready
        and observation_validation_ready
        and proof_dependency_ready
        and false_handoff_gates_preserved
        and nonclaims_preserved
        and probe_ready
    )

    return {
        "restore_no_dual_closeout_readiness_ready": readiness_ready,
        "observation_shape_ready": observation_shape_ready,
        "required_fields_ready": required_fields_ready,
        "observation_validation_ready": observation_validation_ready,
        "proof_dependency_ready": proof_dependency_ready,
        "false_handoff_gates_preserved": false_handoff_gates_preserved,
        "nonclaims_preserved": nonclaims_preserved,
        "probe_ready": probe_ready,
        "readiness_ref": display_path(RESTORE_NO_DUAL_CLOSEOUT_READINESS_RS),
        "probe_ref": display_path(RESTORE_NO_DUAL_CLOSEOUT_READINESS_PROBE_RS),
        "rollback_after_rust_restore_effects_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Restore no-dual / duplicate-closeout after rollback readiness is "
            "Rust proof-shape evidence only; it does not prove rollback after "
            "Rust restore effects, restore executor live handoff, restore "
            "runtime handoff, storage/artifact handoff, broad /api, or Python "
            "retirement."
        ),
    }


def build_summary(
    *,
    worker_owner_flip_guard_rs: str,
    worker_handoff_evidence_rs: str,
    restore_handoff_evidence_rs: str,
    candidate_write_rs: str,
    restore_closeout_plan_rs: str,
    restore_no_dual_consumer_audit: str,
    restore_rollback_policy_audit: str,
    restore_closeout_plan_audit: str,
    same_effects_visibility_audit: str,
    acceptance_audit: str,
    restore_no_dual_closeout_readiness_rs: str,
    restore_no_dual_closeout_readiness_probe_rs: str,
    backend_rust_readme: str,
    verification_evidence: str,
    no_dual_closeout_observation_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    queue_no_dual = audit_queue_no_dual_sources(
        worker_owner_flip_guard_rs=worker_owner_flip_guard_rs,
        worker_handoff_evidence_rs=worker_handoff_evidence_rs,
        restore_handoff_evidence_rs=restore_handoff_evidence_rs,
        restore_no_dual_consumer_audit=restore_no_dual_consumer_audit,
        restore_rollback_policy_audit=restore_rollback_policy_audit,
    )
    duplicate_closeout = audit_duplicate_closeout_sources(
        candidate_write_rs=candidate_write_rs,
        restore_closeout_plan_rs=restore_closeout_plan_rs,
        restore_closeout_plan_audit=restore_closeout_plan_audit,
    )
    acceptance_shape = audit_acceptance_shape(acceptance_audit)
    same_effects_visibility = audit_same_effects_visibility_dependency(
        same_effects_visibility_audit
    )
    docs = audit_docs(backend_rust_readme, verification_evidence)
    live_observation = no_dual_closeout_live_observation_gates(
        no_dual_closeout_observation_summary
    )
    readiness = restore_no_dual_closeout_readiness_gates(
        restore_no_dual_closeout_readiness_rs=restore_no_dual_closeout_readiness_rs,
        restore_no_dual_closeout_readiness_probe_rs=(
            restore_no_dual_closeout_readiness_probe_rs
        ),
    )

    stop_line = {
        "queue_no_dual_sources_ready": all(queue_no_dual.values()),
        "duplicate_closeout_sources_ready": all(duplicate_closeout.values()),
        "same_effects_visibility_dependency_ready": all(
            same_effects_visibility.values()
        ),
        "after_effects_acceptance_links_no_dual_closeout_ready": all(
            acceptance_shape.values()
        ),
        "restore_no_dual_closeout_readiness_ready": readiness[
            "restore_no_dual_closeout_readiness_ready"
        ],
        "docs_index_ready": all(docs.values()),
    }
    stop_line["restore_no_dual_closeout_after_rollback_truth_ready"] = all(
        stop_line.values()
    )

    return {
        "files": {
            "worker_owner_flip_guard_rs": display_path(WORKER_OWNER_FLIP_GUARD_RS),
            "worker_handoff_evidence_rs": display_path(WORKER_HANDOFF_EVIDENCE_RS),
            "restore_handoff_evidence_rs": display_path(RESTORE_HANDOFF_EVIDENCE_RS),
            "candidate_write_rs": display_path(CANDIDATE_WRITE_RS),
            "restore_closeout_plan_rs": display_path(RESTORE_CLOSEOUT_PLAN_RS),
            "restore_no_dual_consumer_audit": display_path(RESTORE_NO_DUAL_CONSUMER_AUDIT),
            "restore_rollback_policy_audit": display_path(RESTORE_ROLLBACK_POLICY_AUDIT),
            "restore_closeout_plan_audit": display_path(RESTORE_CLOSEOUT_PLAN_AUDIT),
            "restore_same_effects_visibility_audit": display_path(
                RESTORE_SAME_EFFECTS_VISIBILITY_AUDIT
            ),
            "restore_after_effects_acceptance_audit": display_path(
                RESTORE_AFTER_EFFECTS_ACCEPTANCE_AUDIT
            ),
            "restore_no_dual_closeout_observation": display_path(
                RESTORE_NO_DUAL_CLOSEOUT_OBSERVATION
            ),
            "restore_no_dual_closeout_readiness_rs": display_path(
                RESTORE_NO_DUAL_CLOSEOUT_READINESS_RS
            ),
            "restore_no_dual_closeout_readiness_probe_rs": display_path(
                RESTORE_NO_DUAL_CLOSEOUT_READINESS_PROBE_RS
            ),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "queue_no_dual_sources": queue_no_dual,
            "duplicate_closeout_sources": duplicate_closeout,
            "same_effects_visibility_dependency": same_effects_visibility,
            "acceptance_shape": acceptance_shape,
            "no_dual_closeout_live_observation": live_observation,
            "restore_no_dual_closeout_readiness": readiness,
            "docs": docs,
        },
        "restore_no_dual_closeout_readiness": readiness,
        "stop_line": stop_line,
        "no_dual_closeout_after_rollback_gates": {
            "restore_no_dual_closeout_after_rollback_truth_ready": stop_line[
                "restore_no_dual_closeout_after_rollback_truth_ready"
            ],
            "restore_no_dual_closeout_readiness_ready": readiness[
                "restore_no_dual_closeout_readiness_ready"
            ],
            "no_dual_consumer_or_duplicate_closeout_after_rollback_shape_ready": stop_line[
                "restore_no_dual_closeout_after_rollback_truth_ready"
            ],
            # Default is
            # `"no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False`;
            # a live observation can flip this observation gate only, not the
            # broader rollback-after-effects/storage handoff gates.
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": live_observation[
                "no_dual_consumer_or_duplicate_closeout_after_rollback_ready"
            ],
            "queue_drain_no_dual_consumer_observation_ready": live_observation[
                "queue_drain_no_dual_consumer_observation_ready"
            ],
            "restore_executor_live_handoff_ready": live_observation[
                "restore_executor_live_handoff_ready"
            ],
            "rollback_after_rust_restore_effects_ready": False,
            "restore_runtime_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "broad_public_api_cutover_ready": False,
            "python_retirement_ready": False,
        },
        "required_live_observation_fields": required_live_observation_fields(),
        "non_claims": [
            "This audit defines the no-dual / duplicate-closeout after rollback proof shape only.",
            "It does not prove no-dual-consumer observation through rollback.",
            "It does not prove duplicate-closeout absence after rollback.",
            "It does not prove live rollback after Rust restore effects.",
            "It does not prove restore executor live handoff.",
            "It does not prove restore runtime handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
        "conclusion": (
            "No-dual / duplicate-closeout after rollback proof shape is explicit: "
            "future live rollback-after-effects evidence must carry the same "
            "restore identity plus same-effects visibility packet through "
            "queue-drain/no-dual-consumer observation and "
            "show exactly one AsyncJob closeout writer/count for the same job_id. "
            "Current repo truth defines and indexes that shape and can bind a valid "
            "live observation summary, but rollback-after-Rust-effects, restore "
            "runtime handoff, storage/artifact handoff, and Python retirement remain false."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit the restore no-dual / duplicate-closeout after rollback proof shape "
            "without claiming live rollback-after-effects evidence."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path)
    args = parser.parse_args()
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        worker_owner_flip_guard_rs=_read(WORKER_OWNER_FLIP_GUARD_RS),
        worker_handoff_evidence_rs=_read(WORKER_HANDOFF_EVIDENCE_RS),
        restore_handoff_evidence_rs=_read(RESTORE_HANDOFF_EVIDENCE_RS),
        candidate_write_rs=_read(CANDIDATE_WRITE_RS),
        restore_closeout_plan_rs=_read(RESTORE_CLOSEOUT_PLAN_RS),
        restore_no_dual_consumer_audit=_read(RESTORE_NO_DUAL_CONSUMER_AUDIT),
        restore_rollback_policy_audit=_read(RESTORE_ROLLBACK_POLICY_AUDIT),
        restore_closeout_plan_audit=_read(RESTORE_CLOSEOUT_PLAN_AUDIT),
        same_effects_visibility_audit=_read(RESTORE_SAME_EFFECTS_VISIBILITY_AUDIT),
        acceptance_audit=_read(RESTORE_AFTER_EFFECTS_ACCEPTANCE_AUDIT),
        restore_no_dual_closeout_readiness_rs=_read(
            RESTORE_NO_DUAL_CLOSEOUT_READINESS_RS
        ),
        restore_no_dual_closeout_readiness_probe_rs=_read(
            RESTORE_NO_DUAL_CLOSEOUT_READINESS_PROBE_RS
        ),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        no_dual_closeout_observation_summary=_read_json_if_exists(
            RESTORE_NO_DUAL_CLOSEOUT_OBSERVATION
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(
        f"[restore-no-dual-closeout-after-rollback-truth] wrote {display_path(summary_path)}"
    )
    print(
        json.dumps(
            summary["no_dual_closeout_after_rollback_gates"],
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if summary["stop_line"]["restore_no_dual_closeout_after_rollback_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
