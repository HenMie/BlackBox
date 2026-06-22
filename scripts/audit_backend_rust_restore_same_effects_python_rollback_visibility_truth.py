#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
PYTHON_BACKUP_RESTORE_SERVICE = REPO_ROOT / "backend/app/services/backup_restore.py"
CONTROL_PLANE_ROLLBACK_RUNBOOK = REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
STORAGE_ARTIFACT_HANDOFF_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
)
RESTORE_EXECUTION_EFFECTS_PACKET_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_execution_effects_packet_truth.py"
)
RESTORE_AFTER_EFFECTS_ACCEPTANCE_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_after_effects_rollback_acceptance.py"
)
RESTORE_SAME_EFFECTS_VISIBILITY_PACKET = (
    REPO_ROOT
    / ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
)
RESTORE_SAME_EFFECTS_VISIBILITY_READINESS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/restore_same_effects_visibility_readiness.rs"
)
RESTORE_SAME_EFFECTS_VISIBILITY_READINESS_PROBE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/bin/restore_same_effects_visibility_readiness_probe.rs"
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
        / f"backend-rust-restore-same-effects-python-rollback-visibility-{now_utc_compact()}"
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


def _storage_contract_by_domain(fixture_json: str, domain: str) -> dict[str, Any]:
    for row in json.loads(fixture_json)["contracts"]:
        if row["domain"] == domain:
            return row
    raise AssertionError(f"missing storage handoff domain: {domain}")


def audit_python_visibility_helpers(python_backup_restore_service: str) -> dict[str, bool]:
    source = _normalize(python_backup_restore_service)
    return {
        "python_visibility_helper_reuses_same_user_upload_root_and_rejects_escapes": _has_all(
            source,
            "def _candidate_upload_stage_files_are_visible(",
            "uploads_dir = _uploads_dir(user_id)",
            "uploads_root = uploads_dir.resolve(strict=False)",
            "normalized = entry.replace(\"\\\\\", \"/\")",
            "if not normalized.startswith(\"uploads/\")",
            "candidate_path = (uploads_root / rel_path).resolve(strict=False)",
            "if not candidate_path.is_relative_to(uploads_root)",
            "if candidate_path.is_file()",
            "visible_files.append(normalized)",
            "== upload_file_entries",
        ),
        "python_restore_stage_guard_requires_same_identity_and_same_file_set": _has_all(
            source,
            "def _candidate_restore_upload_stage_matches_python_plan(",
            '"user_id": str(user_id)',
            '"filename": filename',
            '"staged_files": upload_file_entries',
            '"replaced_existing_uploads": bool(upload_file_entries) and uploads_dir_existed_before_stage',
            "if payload == expected:",
            "Rust restore upload-stage response drifted from Python restore upload plan",
        ),
        "python_restore_stage_fallback_refuses_invisible_rust_effects": _has_all(
            source,
            "async def _candidate_restore_upload_stage_or_false(",
            "payload = await stage_candidate_restore_upload_files(",
            "stage_result = _validate_restore_upload_stage_payload(",
            "if not _candidate_restore_upload_stage_matches_python_plan(",
            "if not _candidate_upload_stage_files_are_visible(",
            "Rust restore upload-stage response matched Python restore upload plan but staged files were not visible under the Python uploads directory",
            "falling back to Python upload extraction",
        ),
        "python_import_stage_uses_same_visibility_guard_for_import_rollback_scope": _has_all(
            source,
            "async def _candidate_import_upload_stage_or_false(",
            "payload = await stage_candidate_import_upload_files(",
            "if not _candidate_import_upload_stage_matches_python_plan(",
            "if not _candidate_upload_stage_files_are_visible(",
            "Rust import upload-stage response matched Python import upload plan but staged files were not visible under the Python uploads directory",
        ),
        "python_same_effects_visibility_packet_consumes_execute_identity_and_effects": _has_all(
            source,
            "def _candidate_upload_stage_visible_files(",
            "visible_files.append(normalized)",
            "def _candidate_restore_same_effects_python_rollback_visibility_packet(",
            '"python_visible_upload_paths": _candidate_upload_stage_visible_files(',
            "fallback_reextraction_observed: bool = False",
            "orphan_upload_paths_observed: bool = False",
            "def _candidate_restore_same_effects_python_rollback_visibility_matches_packet(",
            '"user_id"',
            '"job_id"',
            '"filename"',
            '"staged_upload_files"',
            '"replaced_existing_uploads"',
            '"queued_rebuild_jobs"',
            '"python_rollback_route_target"',
            '"python_visible_upload_paths"',
            '"fallback_reextraction_observed"',
            '"orphan_upload_paths_observed"',
            '"python_visible_upload_paths": staged_upload_files',
            '"fallback_reextraction_observed": False',
            '"orphan_upload_paths_observed": False',
            "if not _candidate_upload_stage_files_are_visible(",
            "not treating Python rollback visibility as proven",
        ),
    }


def audit_restore_route_rollback_runbook(control_plane_rollback_runbook: str) -> dict[str, bool]:
    section = _normalize(
        _section(control_plane_rollback_runbook, "## Restore trigger gateway rollback")
    )
    return {
        "restore_trigger_rollback_is_route_specific_and_keeps_python_runtime_owner": _has_all(
            section,
            "operators can roll just that trigger back to the Python API",
            "Keep `POST /import`, restore worker/runtime closeout, archive/import execution, upload extraction, and storage/artifact ownership framed as Python-owned",
            "Set the exact restore-trigger upstream to the Python API target",
            "confirm `DEFAULT_API_UPSTREAM` stayed unchanged",
            "route-specific",
            "not restore execution handoff",
            "not storage/artifact ownership handoff",
        ),
        "restore_rollback_checklist_preserves_jobs_observability_without_broad_cutover": _has_all(
            section,
            "`POST /api/v1/data/restore`",
            "`POST /api/v1/data/import` remains on Python",
            "`GET /api/v1/data/jobs/{job_id}` remains observable",
            "not prove rollback-after-Rust-effects evidence",
        ),
    }


def audit_owner_contract_keeps_same_effects_visibility_below_handoff(
    *, storage_artifact_handoff_fixture: str, route_owner_manifest: str
) -> dict[str, bool]:
    restore = _storage_contract_by_domain(storage_artifact_handoff_fixture, "restore_artifact")
    restore_json = json.dumps(restore, sort_keys=True)
    manifest = _normalize(route_owner_manifest)
    return {
        "restore_storage_contract_keeps_same_effects_visibility_below_handoff": (
            restore.get("handoff_ready") is False
            and restore.get("narrow_acceptance_closed") is False
            and "restore_executor_live_handoff_evidence"
            in restore.get("required_missing_gates", [])
            and "queue_drain_no_dual_consumer_observation"
            in restore.get("required_missing_gates", [])
            and "rollback_after_rust_restore_effects" in restore.get("required_missing_gates", [])
            and "uploads_extraction_owner_transfer" in restore.get("required_missing_gates", [])
            and "route_owner_manifest_storage_flip" in restore.get("required_missing_gates", [])
            and _has_all(
                restore_json,
                "Rust restore-worker default runtime",
                "Python restore_user_task",
                "restore_from_backup",
                "import_user_data",
                "uploads extraction",
                "storage/artifact rollback remain below storage handoff",
                "storage/artifact owner transfer remains below handoff",
            )
        ),
        "route_owner_manifest_keeps_restore_storage_below_handoff_after_same_effects": _has_all(
            manifest,
            "`/api/v1/data` restore trigger (`POST /restore`)",
            "Rust-owned route-family (exact restore trigger exception -> Rust; no mounted Python restore public ingress rollback target)",
            "Rust for restore-start AsyncJob creation at public ingress; Python owns restore runtime/import closeout below ingress",
            "Rust emits Python restore_user_task",
            "No mounted Python POST /api/v1/data/restore rollback target",
            "restore_user_task remains residual runtime service",
            "this is not restore runtime, import closeout, uploads extraction, storage/artifact rollback",
            "restore/import runtime closeout residuals",
        ),
    }


def audit_execution_packet_dependency(restore_execution_effects_packet_audit: str) -> dict[str, bool]:
    source = _normalize(restore_execution_effects_packet_audit)
    return {
        "execution_effects_packet_names_same_live_packet_fields": _has_all(
            source,
            '"user_id"',
            '"job_id"',
            '"filename"',
            '"staged_upload_files"',
            '"replaced_existing_uploads"',
            '"queued_rebuild_jobs"',
            '"closeout_result"',
            '"closeout_error_message"',
        ),
        "execution_effects_packet_keeps_live_packet_false_until_same_run_exists": _has_all(
            source,
            '"rust_restore_execution_effects_packet_shape_ready"',
            '"rust_restore_execution_effects_packet_ready": False',
            '"rollback_after_rust_restore_effects_ready": False',
            "It does not prove live Rust restore execution.",
        ),
    }


def audit_acceptance_shape_links_same_effects(acceptance_audit: str) -> dict[str, bool]:
    source = _normalize(acceptance_audit)
    return {
        "after_effects_acceptance_requires_same_effects_python_rollback_visibility": _has_all(
            source,
            '"id": "same_effects_python_rollback_visibility"',
            "same Rust-affected restore artifacts/uploads must remain visible",
            "without fallback re-extraction or orphaned upload paths",
            "Python rollback visibility for those same effects",
        ),
        "after_effects_acceptance_keeps_same_effects_live_gates_false": _has_all(
            source,
            '"rollback_after_rust_restore_effects_ready": False',
            '"uploads_extraction_owner_transfer_ready": False',
            '"storage_artifact_handoff_ready": False',
            '"python_retirement_ready": False',
        ),
    }


def audit_docs(backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_section = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    evidence_section = _normalize(
        _section(
            verification_evidence,
            "## Restore same-effects Python rollback visibility proof shape",
        )
    )
    command = (
        "python3 scripts/audit_backend_rust_restore_same_effects_python_rollback_visibility_truth.py "
        "--artifacts-dir .omx/artifacts/restore-same-effects-python-rollback-visibility-truth-audit"
    )
    return {
        "readme_indexes_same_effects_visibility_nonclaim": _has_all(
            readme_section,
            "audit_backend_rust_restore_same_effects_python_rollback_visibility_truth.py",
            "same-effects Python rollback visibility proof shape",
            "same_effects_python_rollback_visibility_shape_ready=true",
            "same_effects_python_rollback_visibility_ready=false",
            "same user upload root",
            "same staged file set",
            "visibility packet",
            "queued_rebuild_jobs",
            "not rollback-after-effects evidence",
            "not storage/artifact handoff",
            "not broad `/api` restore routing",
        ),
        "verification_indexes_same_effects_visibility_command_and_current_packet": _has_all(
            evidence_section,
            command,
            "restore_same_effects_python_rollback_visibility_truth_ready=true",
            "same_effects_python_rollback_visibility_shape_ready=true",
            "same_effects_python_rollback_visibility_ready=false",
            "Current same-effects visibility packet materializer",
            "current packet sets",
            "same_effects_python_rollback_visibility_ready=true",
            "official_restore_worker_image_proof_ready=true",
            "rust_restore_execution_effects_packet_ready=true",
            "visible paths are computed from the same Python upload root",
            "queued_rebuild_jobs",
            "rust_restore_execution_effects_packet_ready=false",
            "rollback_after_rust_restore_effects_ready=false",
            "uploads_extraction_owner_transfer_ready=false",
            "storage_artifact_handoff_ready=false",
            "broad_public_api_cutover_ready=false",
            "python_retirement_ready=false",
            "does **not** prove rollback after Rust restore effects",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove broad public `/api` cutover",
        ),
    }


def required_live_visibility_packet_fields() -> list[str]:
    return [
        "user_id",
        "job_id",
        "filename",
        "staged_upload_files",
        "replaced_existing_uploads",
        "queued_rebuild_jobs",
        "python_rollback_route_target",
        "python_visible_upload_paths",
        "fallback_reextraction_observed",
        "orphan_upload_paths_observed",
    ]


def _visibility_packet_field_shape_ready(packet: dict[str, Any]) -> bool:
    return (
        all(field in packet for field in required_live_visibility_packet_fields())
        and _has_material_evidence(packet.get("user_id"))
        and _has_material_evidence(packet.get("job_id"))
        and _has_material_evidence(packet.get("filename"))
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
        and _has_material_evidence(packet.get("python_rollback_route_target"))
        and "python" in packet.get("python_rollback_route_target", "").lower()
        and _all_material_evidence(packet.get("python_visible_upload_paths"))
        and packet.get("python_visible_upload_paths")
        == packet.get("staged_upload_files")
        and packet.get("fallback_reextraction_observed") is False
        and packet.get("orphan_upload_paths_observed") is False
    )


def same_effects_visibility_live_packet_gates(
    same_effects_visibility_packet_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not same_effects_visibility_packet_summary:
        return {
            "official_restore_worker_image_proof_ready": False,
            "rust_restore_execution_effects_packet_ready": False,
            "same_effects_python_rollback_visibility_ready": False,
            "live_visibility_packet_field_shape_ready": False,
            "live_visibility_packet_nonclaims_preserved": False,
        }

    stop_line = same_effects_visibility_packet_summary.get("stop_line", {})
    packet = same_effects_visibility_packet_summary.get("visibility_packet")
    if not isinstance(packet, dict):
        packet = same_effects_visibility_packet_summary.get(
            "same_effects_python_rollback_visibility_packet"
        )
    if not isinstance(packet, dict):
        packet = {}
    non_claims = " ".join(same_effects_visibility_packet_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove rollback after Rust restore effects." in non_claims
        and "It does not prove uploads extraction owner transfer." in non_claims
        and "It does not prove restore runtime handoff." in non_claims
        and "It does not prove storage/artifact ownership handoff." in non_claims
        and "It does not prove broad public /api cutover." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    official_image_ready = (
        stop_line.get("official_restore_worker_image_proof_ready") is True
        and nonclaims_preserved
    )
    execution_packet_ready = (
        official_image_ready
        and stop_line.get("rust_restore_execution_effects_packet_ready") is True
    )
    visibility_ready = (
        execution_packet_ready
        and stop_line.get("same_effects_python_rollback_visibility_ready") is True
        and _visibility_packet_field_shape_ready(packet)
    )
    return {
        "official_restore_worker_image_proof_ready": official_image_ready,
        "rust_restore_execution_effects_packet_ready": execution_packet_ready,
        "same_effects_python_rollback_visibility_ready": visibility_ready,
        "live_visibility_packet_field_shape_ready": _visibility_packet_field_shape_ready(
            packet
        ),
        "live_visibility_packet_nonclaims_preserved": nonclaims_preserved,
    }


def restore_same_effects_visibility_readiness_gates(
    *,
    restore_same_effects_visibility_readiness_rs: str,
    restore_same_effects_visibility_readiness_probe_rs: str,
) -> dict[str, Any]:
    readiness_source = _normalize(restore_same_effects_visibility_readiness_rs)
    probe_source = _normalize(restore_same_effects_visibility_readiness_probe_rs)

    visibility_packet_shape_ready = _has_all(
        readiness_source,
        "RestoreSameEffectsQueuedRebuildJob",
        "RestoreSameEffectsVisibilityPacket",
        "RestoreSameEffectsVisibilityReadinessMaterializeRequest",
        "RestoreSameEffectsVisibilityReadinessSummary",
        "RestoreSameEffectsVisibilityPacketChecks",
        "RestoreSameEffectsVisibilityStopLine",
        "restore_same_effects_visibility_required_fields",
        "restore_same_effects_visibility_non_claims",
        "visibility_packet_present",
        "visibility_packet_field_shape_ready",
        "visibility_packet_nonclaims_preserved",
        "official_restore_worker_image_proof_ready",
        "rust_restore_execution_effects_packet_ready",
        "same_effects_python_rollback_visibility_ready",
    )
    required_fields_ready = _has_all(
        readiness_source,
        '"user_id"',
        '"job_id"',
        '"filename"',
        '"staged_upload_files"',
        '"replaced_existing_uploads"',
        '"queued_rebuild_jobs"',
        '"python_rollback_route_target"',
        '"python_visible_upload_paths"',
        '"fallback_reextraction_observed"',
        '"orphan_upload_paths_observed"',
    )
    visibility_validation_ready = _has_all(
        readiness_source,
        "has_material_evidence(&packet.user_id)",
        "has_material_evidence(&packet.job_id)",
        "has_material_evidence(&packet.filename)",
        "!packet.staged_upload_files.is_empty()",
        "all_restore_upload_effect_paths_ready(&packet.staged_upload_files)",
        "has_material_evidence(&job.character_id)",
        "has_material_evidence(&job.job_id)",
        "has_material_evidence(&packet.python_rollback_route_target)",
        "python_rollback_route_target",
        '.contains("python")',
        "packet.python_visible_upload_paths == packet.staged_upload_files",
        "all_restore_upload_effect_paths_ready(&packet.python_visible_upload_paths)",
        "!packet.fallback_reextraction_observed",
        "!packet.orphan_upload_paths_observed",
    )
    proof_dependency_ready = _has_all(
        readiness_source,
        "official_restore_worker_image_proof_ref",
        "rust_restore_execution_effects_packet_ref",
        "has_material_evidence(&request.official_restore_worker_image_proof_ref)",
        "has_material_evidence(&request.rust_restore_execution_effects_packet_ref)",
        "restore_artifact_summary_ref_shape_ready( &request.official_restore_worker_image_proof_ref, )",
        "restore_artifact_summary_ref_shape_ready( &request.rust_restore_execution_effects_packet_ref, )",
        "rejects_visibility_packet_with_separator_only_identity_paths_and_rebuild_jobs",
        "separator_only_proof_refs_do_not_ready_same_effects_visibility",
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
        "Restore same-effects Python rollback visibility readiness is Rust materialized proof-shape evidence only",
        "It does not prove rollback after Rust restore effects.",
        "It does not prove uploads extraction owner transfer.",
        "It does not prove restore runtime handoff.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove broad public /api cutover.",
        "It does not prove Python retirement.",
        "Current same-effects visibility is a partial prerequisite only, not final restore after-effects acceptance.",
    )
    probe_ready = _has_all(
        probe_source,
        "restore_same_effects_visibility_readiness_probe",
        "--sample-visibility-packet",
        "--official-image-proof",
        "--execution-effects-packet-proof",
        "sample_visibility_packet_with_proofs_stays_below_handoff_and_retirement",
        "compact_probe_json_round_trips_and_preserves_false_handoff_gates",
        "restore_same_effects_visibility_readiness",
        "same_effects_python_rollback_visibility_ready",
        "rust_restore_execution_effects_packet_ready",
        "official_restore_worker_image_proof_ready",
        "rollback_after_rust_restore_effects_ready",
        "uploads_extraction_owner_transfer_ready",
        "storage_artifact_handoff_ready",
        "broad_public_api_cutover_ready",
        "python_retirement_ready",
    )
    readiness_ready = (
        visibility_packet_shape_ready
        and required_fields_ready
        and visibility_validation_ready
        and proof_dependency_ready
        and false_handoff_gates_preserved
        and nonclaims_preserved
        and probe_ready
    )

    return {
        "restore_same_effects_visibility_readiness_ready": readiness_ready,
        "visibility_packet_shape_ready": visibility_packet_shape_ready,
        "required_fields_ready": required_fields_ready,
        "visibility_validation_ready": visibility_validation_ready,
        "proof_dependency_ready": proof_dependency_ready,
        "false_handoff_gates_preserved": false_handoff_gates_preserved,
        "nonclaims_preserved": nonclaims_preserved,
        "probe_ready": probe_ready,
        "readiness_ref": display_path(RESTORE_SAME_EFFECTS_VISIBILITY_READINESS_RS),
        "probe_ref": display_path(RESTORE_SAME_EFFECTS_VISIBILITY_READINESS_PROBE_RS),
        "rollback_after_rust_restore_effects_ready": False,
        "uploads_extraction_owner_transfer_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Restore same-effects Python rollback visibility readiness is Rust "
            "proof-shape evidence only; it does not prove rollback after Rust "
            "restore effects, uploads extraction owner transfer, restore runtime "
            "handoff, storage/artifact handoff, broad /api, or Python retirement."
        ),
    }


def build_summary(
    *,
    python_backup_restore_service: str,
    control_plane_rollback_runbook: str,
    route_owner_manifest: str,
    storage_artifact_handoff_fixture: str,
    restore_execution_effects_packet_audit: str,
    acceptance_audit: str,
    restore_same_effects_visibility_readiness_rs: str,
    restore_same_effects_visibility_readiness_probe_rs: str,
    backend_rust_readme: str,
    verification_evidence: str,
    same_effects_visibility_packet_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    python_visibility = audit_python_visibility_helpers(python_backup_restore_service)
    rollback_runbook = audit_restore_route_rollback_runbook(control_plane_rollback_runbook)
    owner_contract = audit_owner_contract_keeps_same_effects_visibility_below_handoff(
        storage_artifact_handoff_fixture=storage_artifact_handoff_fixture,
        route_owner_manifest=route_owner_manifest,
    )
    execution_packet = audit_execution_packet_dependency(
        restore_execution_effects_packet_audit
    )
    acceptance = audit_acceptance_shape_links_same_effects(acceptance_audit)
    docs = audit_docs(backend_rust_readme, verification_evidence)
    live_visibility = same_effects_visibility_live_packet_gates(
        same_effects_visibility_packet_summary
    )
    readiness = restore_same_effects_visibility_readiness_gates(
        restore_same_effects_visibility_readiness_rs=(
            restore_same_effects_visibility_readiness_rs
        ),
        restore_same_effects_visibility_readiness_probe_rs=(
            restore_same_effects_visibility_readiness_probe_rs
        ),
    )

    stop_line = {
        "python_same_upload_visibility_helper_shape_ready": all(
            python_visibility.values()
        ),
        "restore_route_specific_rollback_shape_ready": all(rollback_runbook.values()),
        "owner_contract_keeps_same_effects_visibility_below_handoff": all(
            owner_contract.values()
        ),
        "restore_execution_effects_packet_dependency_ready": all(
            execution_packet.values()
        ),
        "after_effects_acceptance_links_same_effects_visibility_ready": all(
            acceptance.values()
        ),
        "restore_same_effects_visibility_readiness_ready": readiness[
            "restore_same_effects_visibility_readiness_ready"
        ],
        "docs_index_ready": all(docs.values()),
    }
    stop_line["restore_same_effects_python_rollback_visibility_truth_ready"] = all(
        stop_line.values()
    )

    same_effects_ready = live_visibility[
        "same_effects_python_rollback_visibility_ready"
    ]
    non_claims = [
        "This audit defines the same-effects Python rollback visibility proof shape and can bind the current same-effects packet.",
        "It does not prove rollback after Rust restore effects.",
        "It does not prove uploads extraction owner transfer.",
        "It does not prove restore runtime handoff.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove broad public /api cutover.",
        "It does not prove Python retirement.",
    ]
    if not same_effects_ready:
        non_claims.insert(
            1,
            "It does not prove same-effects Python rollback visibility.",
        )

    return {
        "files": {
            "python_backup_restore_service": display_path(PYTHON_BACKUP_RESTORE_SERVICE),
            "control_plane_rollback_runbook": display_path(CONTROL_PLANE_ROLLBACK_RUNBOOK),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "storage_artifact_handoff_fixture": display_path(
                STORAGE_ARTIFACT_HANDOFF_FIXTURE
            ),
            "restore_execution_effects_packet_audit": display_path(
                RESTORE_EXECUTION_EFFECTS_PACKET_AUDIT
            ),
            "restore_after_effects_acceptance_audit": display_path(
                RESTORE_AFTER_EFFECTS_ACCEPTANCE_AUDIT
            ),
            "restore_same_effects_visibility_packet": display_path(
                RESTORE_SAME_EFFECTS_VISIBILITY_PACKET
            ),
            "restore_same_effects_visibility_readiness_rs": display_path(
                RESTORE_SAME_EFFECTS_VISIBILITY_READINESS_RS
            ),
            "restore_same_effects_visibility_readiness_probe_rs": display_path(
                RESTORE_SAME_EFFECTS_VISIBILITY_READINESS_PROBE_RS
            ),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "python_visibility": python_visibility,
            "rollback_runbook": rollback_runbook,
            "owner_contract": owner_contract,
            "execution_packet": execution_packet,
            "acceptance_shape": acceptance,
            "same_effects_visibility_live_packet": live_visibility,
            "restore_same_effects_visibility_readiness": readiness,
            "docs": docs,
        },
        "restore_same_effects_visibility_readiness": readiness,
        "stop_line": stop_line,
        "same_effects_python_rollback_visibility_gates": {
            "restore_same_effects_python_rollback_visibility_truth_ready": stop_line[
                "restore_same_effects_python_rollback_visibility_truth_ready"
            ],
            "restore_same_effects_visibility_readiness_ready": readiness[
                "restore_same_effects_visibility_readiness_ready"
            ],
            "same_effects_python_rollback_visibility_shape_ready": stop_line[
                "restore_same_effects_python_rollback_visibility_truth_ready"
            ],
            # Default is `"same_effects_python_rollback_visibility_ready": False`;
            # a current same-effects packet can flip only the rollback-visibility
            # gate, not rollback-after-effects or storage handoff.
            "same_effects_python_rollback_visibility_ready": same_effects_ready,
            "rust_restore_execution_effects_packet_ready": live_visibility[
                "rust_restore_execution_effects_packet_ready"
            ],
            "official_restore_worker_image_proof_ready": live_visibility[
                "official_restore_worker_image_proof_ready"
            ],
            "rollback_after_rust_restore_effects_ready": False,
            "uploads_extraction_owner_transfer_ready": False,
            "restore_runtime_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "broad_public_api_cutover_ready": False,
            "python_retirement_ready": False,
        },
        "required_live_visibility_packet_fields": required_live_visibility_packet_fields(),
        "non_claims": non_claims,
        "conclusion": (
            "Same-effects Python rollback visibility proof shape is explicit: after a "
            "live Rust restore execution packet exists, rollback evidence must use the "
            "same user_id/job_id/filename and the same staged_upload_files to prove the "
            "Python rollback target can see those paths under the same user upload root "
            "without fallback re-extraction or orphaned upload paths. Current repo truth "
            "defines the shape and can bind a valid same-effects packet summary, but "
            "rollback-after-Rust-effects, uploads extraction owner transfer, restore "
            "runtime handoff, and storage/artifact handoff remain false."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit the same-effects Python rollback visibility proof shape without "
            "claiming live rollback-after-effects evidence."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path)
    args = parser.parse_args()
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        python_backup_restore_service=_read(PYTHON_BACKUP_RESTORE_SERVICE),
        control_plane_rollback_runbook=_read(CONTROL_PLANE_ROLLBACK_RUNBOOK),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        storage_artifact_handoff_fixture=_read(STORAGE_ARTIFACT_HANDOFF_FIXTURE),
        restore_execution_effects_packet_audit=_read(
            RESTORE_EXECUTION_EFFECTS_PACKET_AUDIT
        ),
        acceptance_audit=_read(RESTORE_AFTER_EFFECTS_ACCEPTANCE_AUDIT),
        restore_same_effects_visibility_readiness_rs=_read(
            RESTORE_SAME_EFFECTS_VISIBILITY_READINESS_RS
        ),
        restore_same_effects_visibility_readiness_probe_rs=_read(
            RESTORE_SAME_EFFECTS_VISIBILITY_READINESS_PROBE_RS
        ),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        same_effects_visibility_packet_summary=_read_json_if_exists(
            RESTORE_SAME_EFFECTS_VISIBILITY_PACKET
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(
        f"[restore-same-effects-python-rollback-visibility-truth] wrote {display_path(summary_path)}"
    )
    print(
        json.dumps(
            summary["same_effects_python_rollback_visibility_gates"],
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if summary["stop_line"]["restore_same_effects_python_rollback_visibility_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
