#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CANDIDATE_WRITE_RS = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
RESTORE_CLOSEOUT_PLAN_RS = REPO_ROOT / "rust/crates/api-shell/src/restore_closeout_plan.rs"
RESTORE_AFTER_EFFECTS_ACCEPTANCE_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_after_effects_rollback_acceptance.py"
)
RESTORE_EXECUTION_EFFECTS_LIVE_PACKET = (
    REPO_ROOT / ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
)
RESTORE_EXECUTION_EFFECTS_PACKET_READINESS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/restore_execution_effects_packet_readiness.rs"
)
RESTORE_EXECUTION_EFFECTS_PACKET_READINESS_PROBE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/bin/restore_execution_effects_packet_readiness_probe.rs"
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
        / f"backend-rust-restore-execution-effects-packet-truth-{now_utc_compact()}"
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


def audit_restore_execution_identity_packet(candidate_write_rs: str) -> dict[str, bool]:
    source = _normalize(candidate_write_rs)
    return {
        "restore_execute_request_carries_user_job_and_archive_filename": _has_all(
            source,
            "pub struct CandidateRestoreExecuteRequest",
            "pub user_id: Uuid",
            "pub job_id: Uuid",
            "pub filename: String",
            "fn build_restore_execute_payload(request: &CandidateRestoreExecuteRequest)",
            '"user_id": request.user_id.to_string()',
            '"job_id": request.job_id.to_string()',
            '"filename": request.filename',
        ),
        "restore_execute_payload_test_pins_identity_and_filename": _has_all(
            source,
            "fn restore_execute_payload_targets_rust_restore_task()",
            "assert_eq!(payload[\"kwargs\"][\"user_id\"], request.user_id.to_string())",
            "assert_eq!(payload[\"kwargs\"][\"job_id\"], request.job_id.to_string())",
            "assert_eq!(payload[\"kwargs\"][\"filename\"], request.filename)",
        ),
    }


def audit_restore_execution_effect_result_packet(candidate_write_rs: str) -> dict[str, bool]:
    source = _normalize(candidate_write_rs)
    return {
        "restore_execute_response_carries_runtime_effect_fields": _has_all(
            source,
            "pub struct CandidateRestoreExecuteResponse",
            "pub user_id: String",
            "pub job_id: String",
            "pub filename: String",
            "pub status: String",
            "pub message: Option<String>",
            "pub staged_upload_files: Vec<String>",
            "pub replaced_existing_uploads: bool",
            "pub queued_rebuild_jobs: Vec<CandidateBackupRestoreVectorRebuildQueuedJob>",
            "pub warnings: Vec<String>",
            "pub error: Option<String>",
        ),
        "restore_import_outcome_preserves_upload_and_rebuild_inputs": _has_all(
            source,
            "pub struct CandidateRestoreRuntimeImportOutcome",
            "pub job_id: Uuid",
            "pub status: String",
            "pub staged_upload_files: Vec<String>",
            "pub replaced_existing_uploads: bool",
            "pub rebuild_character_ids: Vec<Uuid>",
            "pub warnings: Vec<String>",
            "pub error: Option<String>",
        ),
        "restore_runtime_execute_threads_stage_and_rebuild_effects_into_response": _has_all(
            source,
            "let upload_stage = stage_restore_upload_files",
            "Ok::<_, CandidateWriteError>((import_plan.rebuild_character_ids, upload_stage))",
            "staged_upload_files: upload_stage.staged_files",
            "replaced_existing_uploads: upload_stage.replaced_existing_uploads",
            "let mut queued_rebuild_jobs = Vec::new();",
            "queued_rebuild_jobs = rebuild_response.queued_jobs;",
            "user_id: request.user_id.to_string()",
            "staged_upload_files: outcome.staged_upload_files",
            "filename: request.filename.clone()",
            "replaced_existing_uploads: outcome.replaced_existing_uploads",
            "queued_rebuild_jobs",
        ),
        "restore_runtime_execute_test_asserts_effect_packet_fields": _has_all(
            source,
            "execute_restore_runtime_enqueues_vector_rebuilds_and_marks_completion",
            "assert_eq!(response.user_id, request.user_id.to_string())",
            "assert_eq!(response.job_id, request.job_id.to_string())",
            "assert_eq!(response.filename, request.filename)",
            "assert_eq!(response.status, \"ok\")",
            "response.staged_upload_files",
            "assert!(response.replaced_existing_uploads)",
            "assert_eq!(response.queued_rebuild_jobs.len(), 2)",
            "assert!(response.error.is_none())",
            "restore_completed:{}:{}:{}",
        ),
    }


def audit_restore_execution_closeout_packet(
    *, candidate_write_rs: str, restore_closeout_plan_rs: str
) -> dict[str, bool]:
    candidate = _normalize(candidate_write_rs)
    closeout = _normalize(restore_closeout_plan_rs)
    return {
        "restore_completion_serializes_full_execution_result_for_closeout": _has_all(
            candidate,
            "async fn mark_restore_runtime_completed(",
            "result: &CandidateRestoreExecuteResponse",
            "let result_json = serde_json::to_value(result)?;",
            "plan_restore_runtime_closeout_for_task(",
            "job_closeout.job_result",
            "job_closeout.error_message",
        ),
        "restore_closeout_plan_tests_preserve_queued_rebuild_jobs_payload": _has_all(
            closeout,
            "fn plan_restore_job_closeout_preserves_success_result()",
            '"queued_rebuild_jobs": [{"character_id": "c", "job_id": "j"}]',
            "job_result: Some(result)",
            "plan_restore_runtime_closeout_for_task_echoes_restore_task_identity",
        ),
    }


def audit_restore_worker_consumes_same_execution_envelope(candidate_write_rs: str) -> dict[str, bool]:
    source = _normalize(candidate_write_rs)
    return {
        "restore_worker_dequeues_restore_envelope_and_executes_same_kwargs": _has_all(
            source,
            "pub async fn run_restore_worker(config: &CandidateWriteConfig)",
            "RedisRestoreWorkerQueue::new(&config.redis_url, config.restore_queue_name.clone())",
            "let lease = match queue.dequeue_restore().await?",
            ".execute_restore_runtime_live(&lease.envelope.kwargs, &config.storage_path)",
            "queue.handle_restore_failure(lease, &err).await?;",
        ),
        "restore_runtime_live_entrypoint_calls_same_execute_path": _has_all(
            source,
            "pub async fn execute_restore_runtime_live(",
            "request: &CandidateRestoreExecuteRequest",
            "storage_path: &str",
            "self.execute_restore_runtime(request, storage_path).await",
        ),
    }


def audit_acceptance_shape_links_execution_packet(acceptance_audit: str) -> dict[str, bool]:
    source = _normalize(acceptance_audit)
    return {
        "after_effects_acceptance_requires_restore_execution_effects_packet": _has_all(
            source,
            '"id": "rust_restore_execution_effects_packet"',
            "same live Rust restore execution must record user_id, job_id, archive filename",
            "staged_upload_files",
            "replaced_existing_uploads",
            "queued rebuild jobs",
            "closeout result/error payload",
        ),
        "after_effects_acceptance_keeps_live_restore_effect_gates_false": _has_all(
            source,
            '"rollback_after_rust_restore_effects_ready": False',
            '"uploads_extraction_owner_transfer_ready": False',
            '"restore_runtime_handoff_ready": False',
            '"storage_artifact_handoff_ready": False',
            '"python_retirement_ready": False',
        ),
    }


def audit_docs(backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_section = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    evidence_section = _normalize(
        _section(verification_evidence, "## Restore execution effects packet proof shape")
    )
    command = (
        "python3 scripts/audit_backend_rust_restore_execution_effects_packet_truth.py "
        "--artifacts-dir .omx/artifacts/restore-execution-effects-packet-truth-audit"
    )
    return {
        "readme_indexes_restore_execution_effects_packet_nonclaim": _has_all(
            readme_section,
            "audit_backend_rust_restore_execution_effects_packet_truth.py",
            "restore execution effects packet proof shape",
            "rust_restore_execution_effects_packet_shape_ready=true",
            "rust_restore_execution_effects_packet_ready=false",
            "user_id/job_id/filename",
            "staged_upload_files",
            "replaced_existing_uploads",
            "queued_rebuild_jobs",
            "not live Rust restore execution",
            "not rollback-after-effects evidence",
            "not storage/artifact handoff",
        ),
        "verification_indexes_restore_execution_effects_command_and_false_live_gates": _has_all(
            evidence_section,
            command,
            "restore_execution_effects_packet_truth_ready=true",
            "rust_restore_execution_effects_packet_shape_ready=true",
            "rust_restore_execution_effects_packet_ready=false",
            "official_restore_worker_image_proof_ready=false",
            "rollback_after_rust_restore_effects_ready=false",
            "restore_runtime_handoff_ready=false",
            "storage_artifact_handoff_ready=false",
            "broad_public_api_cutover_ready=false",
            "python_retirement_ready=false",
            "does **not** prove live Rust restore execution",
            "does **not** prove rollback after Rust restore effects",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove broad public `/api` cutover",
        ),
    }


def required_live_packet_fields() -> list[str]:
    return [
        "user_id",
        "job_id",
        "filename",
        "status",
        "staged_upload_files",
        "replaced_existing_uploads",
        "queued_rebuild_jobs",
        "warnings",
        "error",
        "closeout_result",
        "closeout_error_message",
    ]


def _packet_field_shape_ready(packet: dict[str, Any]) -> bool:
    closeout_result = packet.get("closeout_result")
    return (
        all(field in packet for field in required_live_packet_fields())
        and _has_material_evidence(packet.get("user_id"))
        and _has_material_evidence(packet.get("job_id"))
        and _has_material_evidence(packet.get("filename"))
        and packet.get("status") == "ok"
        and _all_material_evidence(packet.get("staged_upload_files"))
        and len(packet.get("staged_upload_files", [])) > 0
        and isinstance(packet.get("replaced_existing_uploads"), bool)
        and isinstance(packet.get("queued_rebuild_jobs"), list)
        and all(
            _has_material_evidence(job.get("character_id"))
            and _has_material_evidence(job.get("job_id"))
            for job in packet.get("queued_rebuild_jobs", [])
            if isinstance(job, dict)
        )
        and all(isinstance(job, dict) for job in packet.get("queued_rebuild_jobs", []))
        and _all_material_evidence(packet.get("warnings"))
        and "error" in packet
        and (
            packet.get("error") is None
            or _has_material_evidence(packet.get("error"))
        )
        and isinstance(closeout_result, dict)
        and closeout_result.get("status") == packet.get("status")
        and closeout_result.get("staged_upload_files")
        == packet.get("staged_upload_files")
        and closeout_result.get("queued_rebuild_jobs")
        == packet.get("queued_rebuild_jobs")
        and "closeout_error_message" in packet
        and (
            packet.get("closeout_error_message") is None
            or _has_material_evidence(packet.get("closeout_error_message"))
        )
    )


def restore_execution_effects_live_packet_gates(
    restore_execution_effects_packet_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not restore_execution_effects_packet_summary:
        return {
            "official_restore_worker_image_proof_ready": False,
            "rust_restore_execution_effects_packet_ready": False,
            "live_packet_field_shape_ready": False,
            "live_packet_nonclaims_preserved": False,
        }

    stop_line = restore_execution_effects_packet_summary.get("stop_line", {})
    packet = restore_execution_effects_packet_summary.get("execution_effects_packet")
    if not isinstance(packet, dict):
        packet = restore_execution_effects_packet_summary.get("packet")
    if not isinstance(packet, dict):
        packet = {}
    non_claims = " ".join(restore_execution_effects_packet_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove rollback after Rust restore effects." in non_claims
        and "It does not prove uploads extraction owner transfer." in non_claims
        and "It does not prove restore runtime handoff." in non_claims
        and "It does not prove storage/artifact ownership handoff." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    official_image_ready = (
        stop_line.get("official_restore_worker_image_proof_ready") is True
        and nonclaims_preserved
    )
    packet_ready = (
        official_image_ready
        and stop_line.get("rust_restore_execution_effects_packet_ready") is True
        and _packet_field_shape_ready(packet)
    )
    return {
        "official_restore_worker_image_proof_ready": official_image_ready,
        "rust_restore_execution_effects_packet_ready": packet_ready,
        "live_packet_field_shape_ready": _packet_field_shape_ready(packet),
        "live_packet_nonclaims_preserved": nonclaims_preserved,
    }


def restore_execution_effects_packet_readiness_gates(
    *,
    restore_execution_effects_packet_readiness_rs: str,
    restore_execution_effects_packet_readiness_probe_rs: str,
) -> dict[str, Any]:
    readiness_source = _normalize(restore_execution_effects_packet_readiness_rs)
    probe_source = _normalize(restore_execution_effects_packet_readiness_probe_rs)

    packet_struct_shape_ready = _has_all(
        readiness_source,
        "RestoreExecutionQueuedRebuildJob",
        "RestoreExecutionCloseoutResult",
        "RestoreExecutionEffectsPacket",
        "RestoreExecutionEffectsPacketReadinessMaterializeRequest",
        "RestoreExecutionEffectsPacketReadinessSummary",
        "RestoreExecutionEffectsPacketChecks",
        "RestoreExecutionEffectsPacketStopLine",
        "restore_execution_effects_packet_required_fields",
        "restore_execution_effects_packet_non_claims",
        "live_packet_present",
        "live_packet_field_shape_ready",
        "live_packet_nonclaims_preserved",
        "official_restore_worker_image_proof_ready",
        "rust_restore_execution_effects_packet_ready",
    )
    required_fields_ready = _has_all(
        readiness_source,
        '"user_id"',
        '"job_id"',
        '"filename"',
        '"status"',
        '"staged_upload_files"',
        '"replaced_existing_uploads"',
        '"queued_rebuild_jobs"',
        '"warnings"',
        '"error"',
        '"closeout_result"',
        '"closeout_error_message"',
    )
    packet_validation_ready = _has_all(
        readiness_source,
        "has_material_evidence(&packet.user_id)",
        "has_material_evidence(&packet.job_id)",
        "has_material_evidence(&packet.filename)",
        'packet.status == "ok"',
        "!packet.staged_upload_files.is_empty()",
        "all_restore_upload_effect_paths_ready(&packet.staged_upload_files)",
        "has_material_evidence(&job.character_id)",
        "has_material_evidence(&job.job_id)",
        "has_material_evidence(&request.official_restore_worker_image_proof_ref)",
        "restore_artifact_summary_ref_shape_ready( &request.official_restore_worker_image_proof_ref, )",
        "is_none_or(|error| has_material_evidence(error))",
        "is_none_or(|message| has_material_evidence(message))",
        "rejects_packet_with_separator_only_identity_paths_and_rebuild_jobs",
        "separator_only_official_image_proof_is_not_material_evidence",
        "packet.closeout_result.status == packet.status",
        "packet.closeout_result.staged_upload_files == packet.staged_upload_files",
        "packet.closeout_result.queued_rebuild_jobs == packet.queued_rebuild_jobs",
    )
    false_handoff_gates_preserved = _has_all(
        readiness_source,
        "rollback_after_rust_restore_effects_ready: false",
        "uploads_extraction_owner_transfer_ready: false",
        "restore_runtime_handoff_ready: false",
        "storage_artifact_handoff_ready: false",
        "broad_public_api_cutover_ready: false",
        "python_retirement_ready: false",
    )
    nonclaims_preserved = _has_all(
        readiness_source,
        "Restore execution-effects packet readiness is Rust materialized proof-shape evidence only",
        "It does not prove live Rust restore execution.",
        "It does not prove rollback after Rust restore effects.",
        "It does not prove uploads extraction owner transfer.",
        "It does not prove restore runtime handoff.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove broad public /api cutover.",
        "It does not prove Python retirement.",
    )
    probe_ready = _has_all(
        probe_source,
        "restore_execution_effects_packet_readiness_probe",
        "--sample-packet",
        "--official-image-proof",
        "sample_packet_with_image_proof_stays_below_handoff_and_retirement",
        "compact_probe_json_round_trips_and_preserves_false_handoff_gates",
        "restore_execution_effects_packet_readiness",
        "rust_restore_execution_effects_packet_ready",
        "official_restore_worker_image_proof_ready",
        "rollback_after_rust_restore_effects_ready",
        "uploads_extraction_owner_transfer_ready",
        "storage_artifact_handoff_ready",
        "broad_public_api_cutover_ready",
        "python_retirement_ready",
    )
    readiness_ready = (
        packet_struct_shape_ready
        and required_fields_ready
        and packet_validation_ready
        and false_handoff_gates_preserved
        and nonclaims_preserved
        and probe_ready
    )

    return {
        "restore_execution_effects_packet_readiness_ready": readiness_ready,
        "packet_struct_shape_ready": packet_struct_shape_ready,
        "required_fields_ready": required_fields_ready,
        "packet_validation_ready": packet_validation_ready,
        "false_handoff_gates_preserved": false_handoff_gates_preserved,
        "nonclaims_preserved": nonclaims_preserved,
        "probe_ready": probe_ready,
        "readiness_ref": display_path(RESTORE_EXECUTION_EFFECTS_PACKET_READINESS_RS),
        "probe_ref": display_path(RESTORE_EXECUTION_EFFECTS_PACKET_READINESS_PROBE_RS),
        "rollback_after_rust_restore_effects_ready": False,
        "uploads_extraction_owner_transfer_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Restore execution-effects packet readiness is Rust proof-shape "
            "evidence only; it does not prove live Rust restore execution, "
            "rollback after Rust restore effects, uploads extraction owner "
            "transfer, restore runtime handoff, storage/artifact handoff, "
            "broad /api, or Python retirement."
        ),
    }


def build_summary(
    *,
    candidate_write_rs: str,
    restore_closeout_plan_rs: str,
    acceptance_audit: str,
    restore_execution_effects_packet_readiness_rs: str,
    restore_execution_effects_packet_readiness_probe_rs: str,
    backend_rust_readme: str,
    verification_evidence: str,
    restore_execution_effects_packet_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    identity = audit_restore_execution_identity_packet(candidate_write_rs)
    effects = audit_restore_execution_effect_result_packet(candidate_write_rs)
    closeout = audit_restore_execution_closeout_packet(
        candidate_write_rs=candidate_write_rs,
        restore_closeout_plan_rs=restore_closeout_plan_rs,
    )
    worker = audit_restore_worker_consumes_same_execution_envelope(candidate_write_rs)
    acceptance = audit_acceptance_shape_links_execution_packet(acceptance_audit)
    docs = audit_docs(backend_rust_readme, verification_evidence)
    live_packet = restore_execution_effects_live_packet_gates(
        restore_execution_effects_packet_summary
    )
    readiness = restore_execution_effects_packet_readiness_gates(
        restore_execution_effects_packet_readiness_rs=(
            restore_execution_effects_packet_readiness_rs
        ),
        restore_execution_effects_packet_readiness_probe_rs=(
            restore_execution_effects_packet_readiness_probe_rs
        ),
    )

    stop_line = {
        "restore_execution_identity_packet_shape_ready": all(identity.values()),
        "restore_execution_effect_result_shape_ready": all(effects.values()),
        "restore_execution_closeout_packet_shape_ready": all(closeout.values()),
        "restore_worker_execution_envelope_shape_ready": all(worker.values()),
        "after_effects_acceptance_links_execution_packet_ready": all(
            acceptance.values()
        ),
        "restore_execution_effects_packet_readiness_ready": readiness[
            "restore_execution_effects_packet_readiness_ready"
        ],
        "docs_index_ready": all(docs.values()),
    }
    stop_line["restore_execution_effects_packet_truth_ready"] = all(stop_line.values())

    return {
        "files": {
            "candidate_write": display_path(CANDIDATE_WRITE_RS),
            "restore_closeout_plan": display_path(RESTORE_CLOSEOUT_PLAN_RS),
            "restore_after_effects_acceptance_audit": display_path(
                RESTORE_AFTER_EFFECTS_ACCEPTANCE_AUDIT
            ),
            "restore_execution_effects_live_packet": display_path(
                RESTORE_EXECUTION_EFFECTS_LIVE_PACKET
            ),
            "restore_execution_effects_packet_readiness_rs": display_path(
                RESTORE_EXECUTION_EFFECTS_PACKET_READINESS_RS
            ),
            "restore_execution_effects_packet_readiness_probe_rs": display_path(
                RESTORE_EXECUTION_EFFECTS_PACKET_READINESS_PROBE_RS
            ),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "identity_packet": identity,
            "effect_result_packet": effects,
            "closeout_packet": closeout,
            "restore_worker": worker,
            "acceptance_shape": acceptance,
            "restore_execution_effects_live_packet": live_packet,
            "restore_execution_effects_packet_readiness": readiness,
            "docs": docs,
        },
        "restore_execution_effects_packet_readiness": readiness,
        "stop_line": stop_line,
        "restore_execution_effects_packet_gates": {
            "restore_execution_effects_packet_truth_ready": stop_line[
                "restore_execution_effects_packet_truth_ready"
            ],
            "restore_execution_effects_packet_readiness_ready": readiness[
                "restore_execution_effects_packet_readiness_ready"
            ],
            "rust_restore_execution_effects_packet_shape_ready": stop_line[
                "restore_execution_effects_packet_truth_ready"
            ],
            # Default is `"rust_restore_execution_effects_packet_ready": False`;
            # a current live packet summary can flip only this packet gate, not
            # rollback-after-effects or storage handoff.
            "rust_restore_execution_effects_packet_ready": live_packet[
                "rust_restore_execution_effects_packet_ready"
            ],
            "official_restore_worker_image_proof_ready": live_packet[
                "official_restore_worker_image_proof_ready"
            ],
            "rollback_after_rust_restore_effects_ready": False,
            "uploads_extraction_owner_transfer_ready": False,
            "restore_runtime_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "broad_public_api_cutover_ready": False,
            "python_retirement_ready": False,
        },
        "required_live_packet_fields": required_live_packet_fields(),
        "non_claims": [
            "This audit defines the restore execution effects packet proof shape only.",
            "It does not prove live Rust restore execution.",
            "It does not prove rollback after Rust restore effects.",
            "It does not prove uploads extraction owner transfer.",
            "It does not prove restore runtime handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
        "conclusion": (
            "Restore execution effects packet proof shape is explicit: the live packet "
            "must combine the restore request identity (user_id, job_id, filename), "
            "the Rust execution result (status, staged_upload_files, "
            "replaced_existing_uploads, queued_rebuild_jobs, warnings, error), and "
            "the AsyncJob closeout result/error payload from the same execution. "
            "Current repo truth defines the packet shape and can bind a valid live "
            "packet summary, but rollback-after-effects, uploads extraction owner "
            "transfer, restore runtime handoff, and storage/artifact handoff remain false."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit the restore execution effects packet proof shape without "
            "claiming live restore execution or rollback-after-effects evidence."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path)
    args = parser.parse_args()
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        candidate_write_rs=_read(CANDIDATE_WRITE_RS),
        restore_closeout_plan_rs=_read(RESTORE_CLOSEOUT_PLAN_RS),
        acceptance_audit=_read(RESTORE_AFTER_EFFECTS_ACCEPTANCE_AUDIT),
        restore_execution_effects_packet_readiness_rs=_read(
            RESTORE_EXECUTION_EFFECTS_PACKET_READINESS_RS
        ),
        restore_execution_effects_packet_readiness_probe_rs=_read(
            RESTORE_EXECUTION_EFFECTS_PACKET_READINESS_PROBE_RS
        ),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        restore_execution_effects_packet_summary=_read_json_if_exists(
            RESTORE_EXECUTION_EFFECTS_LIVE_PACKET
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(f"[restore-execution-effects-packet-truth] wrote {display_path(summary_path)}")
    print(
        json.dumps(
            summary["restore_execution_effects_packet_gates"],
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if summary["stop_line"]["restore_execution_effects_packet_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
