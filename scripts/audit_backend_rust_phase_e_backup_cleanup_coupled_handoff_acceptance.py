#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent

ACCEPTANCE_GAP_AUDIT = (
    REPO_ROOT
    / ".omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260429-acceptance-gap/summary.json"
)
BACKUP_STOP_WRITING_ACCEPTANCE_AUDIT = (
    REPO_ROOT / ".omx/artifacts/phase-e-backup-stop-writing-acceptance-audit/summary.json"
)
BACKUP_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT = (
    REPO_ROOT
    / ".omx/artifacts/phase-e-backup-same-artifact-python-rollback-v0213-20260430/summary.json"
)
BACKUP_CLEANUP_DISABLED_WINDOW_AUDIT = (
    REPO_ROOT
    / ".omx/artifacts/phase-e-backup-cleanup-disabled-window-v0213-20260430/summary.json"
)
BACKUP_PLAN = REPO_ROOT / ".omx/plans/phase-e-backup-post-producer-transfer-plan-20260419.md"
COMPLETION_PLAN = (
    REPO_ROOT / ".omx/plans/phase-e-storage-artifact-handoff-completion-plan-20260421.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
CLEANUP_MISSING_PRIMITIVES_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_cleanup_handoff_missing_primitives.py"
STORAGE_MIGRATION_ADR = REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
ROUTE_OWNER_APPROVAL_PACKET = (
    REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"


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
        / f"phase-e-backup-cleanup-coupled-handoff-acceptance-audit-{now_utc_compact()}"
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


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text())


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _is_strict_positive_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _dict_payload(payload: dict[str, Any], *keys: str) -> tuple[dict[str, Any], bool]:
    current: Any = payload
    for key in keys:
        if not isinstance(current, dict):
            return {}, False
        current = current.get(key)
    if not isinstance(current, dict):
        return {}, False
    return current, True


def audit_existing_stop_writing_baseline(
    *,
    acceptance_gap_summary: dict[str, Any],
    backup_stop_writing_summary: dict[str, Any],
    backup_same_artifact_python_rollback_summary: dict[str, Any],
    backup_cleanup_disabled_window_summary: dict[str, Any],
) -> tuple[dict[str, bool], dict[str, Any]]:
    accepted_scope, accepted_scope_shape_valid = _dict_payload(
        backup_stop_writing_summary,
        "accepted_scope",
    )
    layers, layers_shape_valid = _dict_payload(
        acceptance_gap_summary,
        "evidence_layers",
    )
    gaps, gaps_shape_valid = _dict_payload(layers, "acceptance_gaps")
    attribution, attribution_shape_valid = _dict_payload(
        layers,
        "rust_only_writer_attribution",
    )
    rollback, rollback_shape_valid = _dict_payload(
        layers,
        "published_rollback_discoverability",
    )
    same_artifact = backup_same_artifact_python_rollback_summary.get(
        "accepted_backup_artifact", {}
    )
    same_artifact_stop_line = backup_same_artifact_python_rollback_summary.get(
        "stop_line", {}
    )
    cleanup_window = backup_cleanup_disabled_window_summary.get(
        "accepted_backup_artifact", {}
    )
    cleanup_window_stop_line = backup_cleanup_disabled_window_summary.get(
        "stop_line", {}
    )
    accepted_size = accepted_scope.get("size_bytes")

    checks = {
        "backup_stop_writing_acceptance_is_ready": backup_stop_writing_summary.get(
            "stop_line", {}
        ).get("phase_e_backup_stop_writing_acceptance_ready")
        is True,
        "backup_stop_writing_accepted_scope_is_object": accepted_scope_shape_valid,
        "acceptance_gap_evidence_layers_are_objects": layers_shape_valid
        and gaps_shape_valid
        and attribution_shape_valid
        and rollback_shape_valid,
        "accepted_backup_scope_matches_rust_only_attribution_job": accepted_scope.get(
            "job_id"
        )
        == attribution.get("backup_job_id"),
        "same_filename_rollback_layer_stays_distinct_from_writer_attribution": rollback.get(
            "backup_filename"
        )
        == attribution.get("backup_filename")
        and rollback.get("backup_job_id") != attribution.get("backup_job_id"),
        "cleanup_coupled_gap_is_still_marked_missing": gaps.get(
            "cleanup_coupled_backup_handoff_acceptance"
        )
        == "missing",
        "same_accepted_backup_artifact_python_rollback_is_green": same_artifact_stop_line.get(
            "same_accepted_backup_artifact_python_rollback_discoverable"
        )
        is True
        and _is_strict_positive_int(accepted_size)
        and same_artifact.get("job_id") == accepted_scope.get("job_id")
        and same_artifact.get("filename") == accepted_scope.get("filename")
        and same_artifact.get("expected_size_bytes") == accepted_size
        and same_artifact_stop_line.get("old_cleanup_disabled_after_backup_owner_transfer")
        is False
        and same_artifact_stop_line.get(
            "no_duplicate_deletion_or_orphaned_metadata_after_cleanup_window"
        )
        is False
        and same_artifact_stop_line.get("external_storage_signoff_for_backup_transfer")
        is False
        and same_artifact_stop_line.get("phase_e_complete") is False,
        "disabled_cleanup_window_preserves_same_backup_artifact": cleanup_window_stop_line.get(
            "old_cleanup_disabled_after_backup_owner_transfer"
        )
        is True
        and _is_strict_positive_int(accepted_size)
        and cleanup_window_stop_line.get(
            "no_duplicate_deletion_or_orphaned_metadata_after_cleanup_window"
        )
        is True
        and cleanup_window.get("job_id") == accepted_scope.get("job_id")
        and cleanup_window.get("filename") == accepted_scope.get("filename")
        and cleanup_window.get("expected_size_bytes") == accepted_size
        and cleanup_window_stop_line.get("external_storage_signoff_for_backup_transfer")
        is False
        and cleanup_window_stop_line.get("phase_e_complete") is False,
        "phase_e_completion_stays_missing": gaps.get("phase_e_completion") == "missing"
        and acceptance_gap_summary.get("phase_e_complete") is False,
    }
    baseline = {
        "accepted_boundary": accepted_scope.get("accepted_boundary"),
        "writer_attribution_job_id": attribution.get("backup_job_id"),
        "rollback_discoverability_job_id": rollback.get("backup_job_id"),
        "same_artifact_python_rollback_job_id": same_artifact.get("job_id"),
        "same_artifact_python_rollback_summary": display_path(
            BACKUP_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT
        ),
        "cleanup_disabled_window_summary": display_path(
            BACKUP_CLEANUP_DISABLED_WINDOW_AUDIT
        ),
        "filename": accepted_scope.get("filename"),
        "size_bytes": accepted_scope.get("size_bytes"),
        "release_tag": accepted_scope.get("release_tag"),
    }
    return checks, baseline


def audit_prerequisite_docs(
    *,
    storage_migration_adr: str,
    cleanup_missing_primitives_script: str,
    route_owner_approval_packet: str,
) -> dict[str, bool]:
    adr = _normalize(storage_migration_adr)
    cleanup_script = _normalize(cleanup_missing_primitives_script)
    approval_packet = _normalize(route_owner_approval_packet)

    return {
        "storage_adr_lists_cleanup_coupled_handoff_primitives": _has_all(
            adr,
            "the new owner is writing every artifact in that class",
            "the old owner no longer creates new files in that class",
            "the old cleanup path is disabled",
            "a rollback drill proves Python can resume listing and serving remaining files without duplicate deletion",
            "keep cleanup authority excluded from any current sign-off until old-cleaner disablement and rollback discoverability proof are both recorded",
        ),
        "cleanup_missing_primitives_script_keeps_disablement_and_rollback_required": _has_all(
            cleanup_script,
            "old_cleanup_path_disabled",
            "rollback_discoverability_after_real_handoff",
            "external_storage_signoff_verdict",
            "Record live old-cleaner disablement proof for the target class",
            "without duplicate deletion or orphaned visibility metadata",
        ),
        "route_owner_packet_keeps_external_storage_signoff_pending": _has_all(
            approval_packet,
            "cleaner-handoff proof and final external verdict still pending",
            "remaining cleanup-handoff preconditions",
            "cleanup-authority stop-line confirmation",
            "keeps the ADR pending until cleaner-handoff proof exists",
        ),
    }


def audit_route_owner_manifest_boundary(*, route_owner_manifest: str) -> dict[str, bool]:
    manifest = _normalize(route_owner_manifest)
    return {
        "route_owner_manifest_keeps_backup_storage_owner_python_until_signoff": _has_all(
            manifest,
            "| `/api/v1/data` backup trigger (`POST /backup`) | Rust-owned "
            "route-family (exact backup trigger exception -> Rust; no mounted "
            "Python backup public ingress rollback target) | production | Rust "
            "AsyncJob/backup closeout for the narrow runtime lane; Python route "
            "is compatibility/reference only and not mounted | Rust for manual "
            "and cron backup producer entrypoints when enabled | Python scheduler "
            "remains authoritative; Rust has no full scheduler handoff | Python | "
            "No mounted Python POST /api/v1/data/backup rollback target; restore "
            "reviewed Python route mount or approved backup ingress service before "
            "rollback; backup_user_task and backup_cron_task remain residual runtime "
            "services |",
            "Status: Rust-owned exact backup trigger public ingress; retention/cleanup/storage owner chain remains pending below the ingress boundary.",
            "Stop-line: Backup trigger public ingress is not mounted in Python FastAPI; this is not backup storage/artifact ownership, cleanup ownership, scheduler transfer, broad /api cutover, or Python retirement.",
            "Nonclaim: Do not widen Rust-owned exact backup trigger ingress into backup storage/artifact ownership, cleanup ownership, scheduler transfer, broad `/api` cutover, or Python retirement.",
        )
    }


def audit_docs_index(
    *,
    backup_plan: str,
    completion_plan: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, bool]:
    command = "audit_backend_rust_phase_e_backup_cleanup_coupled_handoff_acceptance.py"
    pending_phrase = (
        "backup cleanup-coupled handoff acceptance remains blocked by external sign-off"
    )
    proof_shape_phrase = (
        "old cleanup disabled after backup owner transfer is now proved via "
        "`.omx/artifacts/phase-e-backup-cleanup-disabled-window-v0213-20260430/summary.json`"
    )
    rollback_phrase = (
        "same accepted backup artifact is now Python-rollback discoverable via "
        "`.omx/artifacts/phase-e-backup-same-artifact-python-rollback-v0213-20260430/summary.json`"
    )
    duplicate_phrase = "no duplicate deletion or orphaned metadata across the cleanup window is now proved"
    signoff_phrase = "external storage sign-off still pending unless actually received"
    non_claim_phrase = "not backup cleanup-coupled handoff acceptance"
    verification_non_claim_phrase = (
        "does **not** prove backup cleanup-coupled handoff acceptance"
    )

    backup_plan_text = _normalize(backup_plan)
    completion_plan_text = _normalize(completion_plan)
    readme_text = _normalize(backend_rust_readme)
    verification_text = _normalize(verification_evidence)

    return {
        "backup_plan_defines_cleanup_coupled_proof_shape": _has_all(
            backup_plan_text,
            command,
            pending_phrase,
            proof_shape_phrase,
            rollback_phrase,
            duplicate_phrase,
            signoff_phrase,
        ),
        "completion_plan_names_cleanup_coupled_acceptance_audit_as_missing_gate": _has_all(
            completion_plan_text,
            command,
            pending_phrase,
            proof_shape_phrase,
            rollback_phrase,
            duplicate_phrase,
            signoff_phrase,
        ),
        "readme_indexes_cleanup_coupled_acceptance_audit_as_nonclaim": _has_all(
            readme_text,
            command,
            pending_phrase,
            non_claim_phrase,
        ),
        "verification_evidence_indexes_cleanup_coupled_acceptance_audit_as_nonclaim": _has_all(
            verification_text,
            command,
            pending_phrase,
            verification_non_claim_phrase,
        ),
    }


def build_required_proof_shape() -> list[dict[str, str]]:
    return [
        {
            "id": "old_cleanup_disabled_after_backup_owner_transfer",
            "status": "ready",
            "evidence": ".omx/artifacts/phase-e-backup-cleanup-disabled-window-v0213-20260430/summary.json proves PYTHON_STORAGE_CLEANUP_ENABLED=false skips backup cleanup with keep=0 and preserves the same accepted artifact",
        },
        {
            "id": "real_backup_handoff_rollback_discoverability",
            "status": "ready",
            "evidence": ".omx/artifacts/phase-e-backup-same-artifact-python-rollback-v0213-20260430/summary.json proves the Python API can list and restore the same accepted rust-only backup artifact",
        },
        {
            "id": "no_duplicate_deletion_or_orphaned_metadata",
            "status": "ready",
            "evidence": ".omx/artifacts/phase-e-backup-cleanup-disabled-window-v0213-20260430/summary.json preserves the accepted backup file and list entry across the disabled cleanup window",
        },
        {
            "id": "external_storage_signoff_for_backup_transfer",
            "status": "missing",
            "required_evidence": "external storage sign-off naming the backup artifact transfer boundary and any cleanup/rollback preconditions",
        },
    ]


def build_summary(
    *,
    acceptance_gap_summary: dict[str, Any],
    backup_stop_writing_summary: dict[str, Any],
    backup_same_artifact_python_rollback_summary: dict[str, Any],
    backup_cleanup_disabled_window_summary: dict[str, Any],
    backup_plan: str,
    completion_plan: str,
    backend_rust_readme: str,
    verification_evidence: str,
    cleanup_missing_primitives_script: str,
    storage_migration_adr: str,
    route_owner_approval_packet: str,
    route_owner_manifest: str,
) -> dict[str, Any]:
    baseline_checks, accepted_backup_baseline = audit_existing_stop_writing_baseline(
        acceptance_gap_summary=acceptance_gap_summary,
        backup_stop_writing_summary=backup_stop_writing_summary,
        backup_same_artifact_python_rollback_summary=backup_same_artifact_python_rollback_summary,
        backup_cleanup_disabled_window_summary=backup_cleanup_disabled_window_summary,
    )
    prerequisite_docs = audit_prerequisite_docs(
        storage_migration_adr=storage_migration_adr,
        cleanup_missing_primitives_script=cleanup_missing_primitives_script,
        route_owner_approval_packet=route_owner_approval_packet,
    )
    docs_index = audit_docs_index(
        backup_plan=backup_plan,
        completion_plan=completion_plan,
        backend_rust_readme=backend_rust_readme,
        verification_evidence=verification_evidence,
    )
    manifest_boundary = audit_route_owner_manifest_boundary(
        route_owner_manifest=route_owner_manifest,
    )

    required_proof_shape = build_required_proof_shape()
    ready_proof_ids = {
        item["id"] for item in required_proof_shape if item["status"] == "ready"
    }
    expected_ready_proof_ids = {
        "old_cleanup_disabled_after_backup_owner_transfer",
        "real_backup_handoff_rollback_discoverability",
        "no_duplicate_deletion_or_orphaned_metadata",
    }
    remaining_proof_shape_truth_ready = (
        ready_proof_ids == expected_ready_proof_ids
        and required_proof_shape[-1]["id"] == "external_storage_signoff_for_backup_transfer"
        and required_proof_shape[-1]["status"] == "missing"
    )
    backup_cleanup_coupled_handoff_acceptance_ready = False
    acceptance_shape_truth_ready = (
        all(baseline_checks.values())
        and all(prerequisite_docs.values())
        and all(docs_index.values())
        and all(manifest_boundary.values())
        and remaining_proof_shape_truth_ready
        and not backup_cleanup_coupled_handoff_acceptance_ready
    )

    stop_line = {
        "existing_backup_stop_writing_baseline_ready": all(baseline_checks.values()),
        "same_accepted_backup_artifact_rollback_ready": "real_backup_handoff_rollback_discoverability"
        in ready_proof_ids,
        "old_cleanup_disabled_after_backup_owner_transfer_ready": "old_cleanup_disabled_after_backup_owner_transfer"
        in ready_proof_ids,
        "cleanup_window_duplicate_or_orphan_safety_ready": "no_duplicate_deletion_or_orphaned_metadata"
        in ready_proof_ids,
        "cleanup_handoff_prerequisite_docs_ready": all(prerequisite_docs.values()),
        "docs_index_ready": all(docs_index.values()),
        "route_owner_manifest_boundary_ready": all(manifest_boundary.values()),
        "remaining_proof_shape_truth_ready": remaining_proof_shape_truth_ready,
        "phase_e_backup_cleanup_coupled_handoff_acceptance_ready": backup_cleanup_coupled_handoff_acceptance_ready,
        "backup_cleanup_coupled_handoff_acceptance_shape_ready": acceptance_shape_truth_ready,
    }

    return {
        "files": {
            "acceptance_gap_audit": display_path(ACCEPTANCE_GAP_AUDIT),
            "backup_stop_writing_acceptance_audit": display_path(
                BACKUP_STOP_WRITING_ACCEPTANCE_AUDIT
            ),
            "backup_same_artifact_python_rollback_audit": display_path(
                BACKUP_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT
            ),
            "backup_cleanup_disabled_window_audit": display_path(
                BACKUP_CLEANUP_DISABLED_WINDOW_AUDIT
            ),
            "backup_plan": display_path(BACKUP_PLAN),
            "completion_plan": display_path(COMPLETION_PLAN),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "cleanup_missing_primitives_audit": display_path(CLEANUP_MISSING_PRIMITIVES_AUDIT),
            "storage_migration_adr": display_path(STORAGE_MIGRATION_ADR),
            "route_owner_approval_packet": display_path(ROUTE_OWNER_APPROVAL_PACKET),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
        },
        "accepted_backup_baseline": accepted_backup_baseline,
        "checks": {
            "existing_backup_stop_writing_baseline": baseline_checks,
            "cleanup_handoff_prerequisite_docs": prerequisite_docs,
            "docs_index": docs_index,
            "route_owner_manifest_boundary": manifest_boundary,
        },
        "required_proof_shape": required_proof_shape,
        "stop_line": stop_line,
        "phase_e_complete": False,
        "still_missing": [
            item["id"] for item in required_proof_shape if item["status"] == "missing"
        ]
        + [
            "Phase E-wide stop-writing acceptance beyond narrow export/backup artifact acceptances",
            "restore/upload/media ownership handoff",
            "cleanup-handoff proof beyond backup-specific proof shape",
            "route-owner manifest storage/artifact owner flip",
            "Phase E completion",
            "Python retirement",
        ],
        "non_claims": [
            "not backup cleanup-coupled handoff acceptance",
            "not full Phase E storage/artifact handoff",
            "not completion-grade rollback/discoverability acceptance after real handoff",
            "not cleanup-handoff proof",
            "not external storage sign-off",
            "not Phase E completion",
            "not Python retirement",
        ],
        "conclusion": (
            "Phase E backup cleanup-coupled handoff acceptance is still not closed. "
            "The same accepted rust-only backup artifact is now directly discoverable "
            "and restorable through the Python API rollback target, and the disabled "
            "Python cleanup window preserves that same artifact plus list entry. The "
            "remaining gate is external storage sign-off still pending unless actually "
            "received."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Define and audit the still-missing Phase E backup cleanup-coupled "
            "handoff acceptance proof shape without claiming it complete."
        )
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        help="Optional artifact directory path.",
    )
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        acceptance_gap_summary=_read_json(ACCEPTANCE_GAP_AUDIT),
        backup_stop_writing_summary=_read_json(BACKUP_STOP_WRITING_ACCEPTANCE_AUDIT),
        backup_same_artifact_python_rollback_summary=_read_json(
            BACKUP_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT
        ),
        backup_cleanup_disabled_window_summary=_read_json(
            BACKUP_CLEANUP_DISABLED_WINDOW_AUDIT
        ),
        backup_plan=_read(BACKUP_PLAN),
        completion_plan=_read(COMPLETION_PLAN),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        cleanup_missing_primitives_script=_read(CLEANUP_MISSING_PRIMITIVES_AUDIT),
        storage_migration_adr=_read(STORAGE_MIGRATION_ADR),
        route_owner_approval_packet=_read(ROUTE_OWNER_APPROVAL_PACKET),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(
        "[phase-e-backup-cleanup-coupled-handoff-acceptance] wrote "
        f"{display_path(summary_path)}"
    )
    print(json.dumps(summary["stop_line"], indent=2))
    print(json.dumps(summary["required_proof_shape"], indent=2))
    print(summary["conclusion"])
    return (
        0
        if summary["stop_line"][
            "backup_cleanup_coupled_handoff_acceptance_shape_ready"
        ]
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
