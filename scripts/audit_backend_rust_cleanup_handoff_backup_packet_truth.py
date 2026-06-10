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
EXPORT_STOP_WRITING_ACCEPTANCE_AUDIT = (
    REPO_ROOT / ".omx/artifacts/phase-e-export-stop-writing-acceptance-audit/summary.json"
)
EXPORT_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT = (
    REPO_ROOT
    / ".omx/artifacts/phase-e-export-same-artifact-python-rollback-v0213-20260430/summary.json"
)
EXPORT_CLEANUP_DISABLED_WINDOW_LIVE_PRECHECK = (
    REPO_ROOT
    / ".omx/artifacts/phase-e-export-cleanup-disabled-window-live-precheck-20260601/summary.json"
)
EXPORT_CLEANUP_DISABLED_WINDOW_FRESH_CANDIDATE = (
    REPO_ROOT
    / ".omx/artifacts/phase-e-export-cleanup-disabled-window-fresh-cleanup-owner-20260601/summary.json"
)
EXPORT_CLEANUP_DISABLED_WINDOW_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/phase-e-export-cleanup-disabled-window-current/summary.json"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
CLEANUP_HANDOFF_BACKUP_EXPORT_PACKET_CURRENT_SUMMARY = (
    REPO_ROOT
    / ".omx/artifacts/cleanup-handoff-backup-export-packet-current/summary.json"
)

REQUIRED_ARTIFACT_CLASSES = [
    "backup_artifact",
    "export_artifact",
    "restore_artifact",
    "upload_media_generated_image",
]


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
        / f"backend-rust-cleanup-handoff-backup-packet-truth-{now_utc_compact()}"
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


def _positive_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _accepted_backup_scope(
    backup_stop_writing_summary: dict[str, Any],
) -> dict[str, Any]:
    accepted = backup_stop_writing_summary.get("accepted_scope")
    return accepted if isinstance(accepted, dict) else {}


def _accepted_backup_artifact(summary: dict[str, Any]) -> dict[str, Any]:
    accepted = summary.get("accepted_backup_artifact")
    return accepted if isinstance(accepted, dict) else {}


def _accepted_export_scope(
    export_stop_writing_summary: dict[str, Any],
) -> dict[str, Any]:
    accepted = export_stop_writing_summary.get("accepted_scope")
    return accepted if isinstance(accepted, dict) else {}


def _accepted_export_artifact(summary: dict[str, Any]) -> dict[str, Any]:
    accepted = summary.get("accepted_export_artifact")
    return accepted if isinstance(accepted, dict) else {}


def audit_backup_evidence_alignment(
    *,
    acceptance_gap_summary: dict[str, Any],
    backup_stop_writing_summary: dict[str, Any],
    backup_same_artifact_python_rollback_summary: dict[str, Any],
    backup_cleanup_disabled_window_summary: dict[str, Any],
) -> dict[str, bool]:
    accepted_scope = _accepted_backup_scope(backup_stop_writing_summary)
    acceptance_layers = acceptance_gap_summary.get("evidence_layers", {})
    rust_only_writer = (
        acceptance_layers.get("rust_only_writer_attribution", {})
        if isinstance(acceptance_layers, dict)
        else {}
    )
    acceptance_gaps = (
        acceptance_layers.get("acceptance_gaps", {})
        if isinstance(acceptance_layers, dict)
        else {}
    )
    rollback_artifact = _accepted_backup_artifact(
        backup_same_artifact_python_rollback_summary
    )
    cleanup_artifact = _accepted_backup_artifact(
        backup_cleanup_disabled_window_summary
    )
    rollback_stop_line = backup_same_artifact_python_rollback_summary.get(
        "stop_line", {}
    )
    cleanup_stop_line = backup_cleanup_disabled_window_summary.get("stop_line", {})

    job_id = accepted_scope.get("job_id")
    filename = accepted_scope.get("filename")
    size_bytes = accepted_scope.get("size_bytes")

    return {
        "backup_stop_writing_acceptance_ready": backup_stop_writing_summary.get(
            "stop_line", {}
        ).get("phase_e_backup_stop_writing_acceptance_ready")
        is True
        and accepted_scope.get("artifact_class") == "backups"
        and accepted_scope.get("accepted_boundary")
        == "published rust-only exact-match backup stop-writing acceptance"
        and _positive_int(size_bytes)
        and "blackbox-api" in accepted_scope.get("absent_python_services", [])
        and "blackbox-worker" in accepted_scope.get("absent_python_services", [])
        and "blackbox-rust-backup-worker"
        in accepted_scope.get("runtime_services", []),
        "acceptance_gap_rust_only_writer_matches_backup_scope": acceptance_gap_summary.get(
            "phase_e_complete"
        )
        is False
        and rust_only_writer.get("backup_job_id") == job_id
        and rust_only_writer.get("backup_filename") == filename
        and rust_only_writer.get("backup_size_bytes") == size_bytes
        and acceptance_gaps.get("cleanup_handoff_proof") == "missing",
        "same_artifact_python_rollback_matches_backup_scope": rollback_stop_line.get(
            "same_accepted_backup_artifact_python_rollback_discoverable"
        )
        is True
        and rollback_stop_line.get("old_cleanup_disabled_after_backup_owner_transfer")
        is False
        and rollback_stop_line.get("external_storage_signoff_for_backup_transfer")
        is False
        and rollback_stop_line.get("phase_e_complete") is False
        and rollback_artifact.get("job_id") == job_id
        and rollback_artifact.get("filename") == filename
        and rollback_artifact.get("expected_size_bytes") == size_bytes,
        "backup_cleanup_disabled_window_matches_backup_scope": cleanup_stop_line.get(
            "old_cleanup_disabled_after_backup_owner_transfer"
        )
        is True
        and cleanup_stop_line.get(
            "no_duplicate_deletion_or_orphaned_metadata_after_cleanup_window"
        )
        is True
        and cleanup_stop_line.get("external_storage_signoff_for_backup_transfer")
        is False
        and cleanup_stop_line.get("phase_e_complete") is False
        and cleanup_artifact.get("job_id") == job_id
        and cleanup_artifact.get("filename") == filename
        and cleanup_artifact.get("expected_size_bytes") == size_bytes,
    }


def audit_export_evidence_alignment(
    *,
    acceptance_gap_summary: dict[str, Any],
    export_stop_writing_summary: dict[str, Any],
    export_same_artifact_python_rollback_summary: dict[str, Any],
) -> dict[str, bool]:
    accepted_scope = _accepted_export_scope(export_stop_writing_summary)
    acceptance_layers = acceptance_gap_summary.get("evidence_layers", {})
    rust_only_writer = (
        acceptance_layers.get("rust_only_writer_attribution", {})
        if isinstance(acceptance_layers, dict)
        else {}
    )
    acceptance_gaps = (
        acceptance_layers.get("acceptance_gaps", {})
        if isinstance(acceptance_layers, dict)
        else {}
    )
    rollback_artifact = _accepted_export_artifact(
        export_same_artifact_python_rollback_summary
    )
    rollback_stop_line = export_same_artifact_python_rollback_summary.get(
        "stop_line", {}
    )

    job_id = accepted_scope.get("job_id")
    filename = accepted_scope.get("filename")
    size_bytes = accepted_scope.get("size_bytes")

    return {
        "export_stop_writing_acceptance_ready": export_stop_writing_summary.get(
            "stop_line", {}
        ).get("phase_e_export_stop_writing_acceptance_ready")
        is True
        and export_stop_writing_summary.get("phase_e_complete") is False
        and accepted_scope.get("artifact_class") == "exports"
        and accepted_scope.get("accepted_boundary")
        == "published rust-only exact-match export stop-writing acceptance"
        and _positive_int(size_bytes)
        and "blackbox-api" in accepted_scope.get("absent_python_services", [])
        and "blackbox-gateway" in accepted_scope.get("runtime_services", []),
        "acceptance_gap_rust_only_writer_matches_export_scope": acceptance_gap_summary.get(
            "phase_e_complete"
        )
        is False
        and rust_only_writer.get("export_job_id") == job_id
        and rust_only_writer.get("export_filename") == filename
        and rust_only_writer.get("export_download_bytes") == size_bytes
        and acceptance_gaps.get("cleanup_handoff_proof") == "missing"
        and acceptance_gaps.get("external_storage_sign_off") == "missing"
        and acceptance_gaps.get("phase_e_completion") == "missing",
        "same_artifact_python_rollback_matches_export_scope": rollback_stop_line.get(
            "same_accepted_export_artifact_python_rollback_discoverable"
        )
        is True
        and rollback_stop_line.get("external_storage_signoff_for_export_transfer")
        is False
        and rollback_stop_line.get("route_owner_manifest_export_storage_flip") is False
        and rollback_stop_line.get("phase_e_complete") is False
        and rollback_artifact.get("job_id") == job_id
        and rollback_artifact.get("filename") == filename
        and rollback_artifact.get("expected_size_bytes") == size_bytes,
    }


def audit_export_cleanup_disabled_window_gap(
    *,
    export_cleanup_disabled_window_live_precheck_summary: dict[str, Any],
) -> dict[str, bool]:
    stop_line = export_cleanup_disabled_window_live_precheck_summary.get(
        "stop_line", {}
    )
    non_claims = export_cleanup_disabled_window_live_precheck_summary.get(
        "non_claims", []
    )
    return {
        "accepted_export_absent_from_checked_live_stacks": stop_line.get(
            "accepted_export_file_present_in_checked_live_stacks"
        )
        is False
        and stop_line.get("accepted_export_job_present_in_published_drill_db") is False,
        "synthetic_cleanup_owner_switch_probe_recorded": stop_line.get(
            "cleanup_owner_switch_synthetic_probe_recorded"
        )
        is True,
        "export_cleanup_disabled_window_for_accepted_artifact_stays_missing": stop_line.get(
            "export_cleanup_disabled_window_for_accepted_artifact_ready"
        )
        is False
        and stop_line.get("phase_e_complete") is False
        and stop_line.get("python_retirement") is False
        and "not export cleanup-disabled-window proof for the accepted rust-only artifact"
        in non_claims,
    }


def audit_export_cleanup_disabled_window_candidate(
    *,
    export_cleanup_disabled_window_fresh_candidate_summary: dict[str, Any],
) -> dict[str, bool]:
    stop_line = export_cleanup_disabled_window_fresh_candidate_summary.get(
        "stop_line", {}
    )
    checks = export_cleanup_disabled_window_fresh_candidate_summary.get("checks", {})
    non_claims = export_cleanup_disabled_window_fresh_candidate_summary.get(
        "non_claims", []
    )
    accepted_artifact = export_cleanup_disabled_window_fresh_candidate_summary.get(
        "accepted_export_artifact", {}
    )
    return {
        "fresh_cleanup_owner_export_cleanup_disabled_candidate_ready": stop_line.get(
            "fresh_local_export_cleanup_disabled_window_candidate_ready"
        )
        is True
        and all(checks.values())
        and accepted_artifact.get("artifact_class", "exports") == "exports"
        and _positive_int(accepted_artifact.get("expected_size_bytes")),
        "candidate_keeps_published_acceptance_boundary_unready": stop_line.get(
            "published_export_stop_writing_acceptance_ready"
        )
        is False
        and stop_line.get("same_accepted_export_cleanup_disabled_window_ready") is False
        and stop_line.get("export_artifact_cleanup_path_packet_ready") is False,
        "candidate_nonclaims_preserve_export_packet_boundary": "not the published accepted export artifact cleanup-disabled-window proof"
        in non_claims
        and "not Python old-owner stop-writing proof" in non_claims
        and "not global cleanup-handoff readiness" in non_claims,
    }


def build_cleanup_handoff_evidence_input(
    *,
    backup_stop_writing_summary: dict[str, Any],
    export_stop_writing_summary: dict[str, Any],
) -> dict[str, Any]:
    backup_scope = _accepted_backup_scope(backup_stop_writing_summary)
    backup_job_id = backup_scope.get("job_id")
    backup_filename = backup_scope.get("filename")
    backup_size_bytes = backup_scope.get("size_bytes")
    backup_rust_writer_ref = (
        f"{display_path(BACKUP_STOP_WRITING_ACCEPTANCE_AUDIT)}#job={backup_job_id}"
        f"#filename={backup_filename}#size={backup_size_bytes}"
    )
    backup_rollback_ref = (
        f"{display_path(BACKUP_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT)}"
        f"#job={backup_job_id}#filename={backup_filename}"
    )
    backup_cleanup_ref = (
        f"{display_path(BACKUP_CLEANUP_DISABLED_WINDOW_AUDIT)}"
        f"#job={backup_job_id}#filename={backup_filename}"
    )

    export_scope = _accepted_export_scope(export_stop_writing_summary)
    export_job_id = export_scope.get("job_id")
    export_filename = export_scope.get("filename")
    export_size_bytes = export_scope.get("size_bytes")
    export_rust_writer_ref = (
        f"{display_path(EXPORT_STOP_WRITING_ACCEPTANCE_AUDIT)}#job={export_job_id}"
        f"#filename={export_filename}#size={export_size_bytes}"
    )
    export_rollback_ref = (
        f"{display_path(EXPORT_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT)}"
        f"#job={export_job_id}#filename={export_filename}"
    )
    return {
        "domain": "cleanup_authority",
        "artifact_write_observations": [
            {
                "artifact_class": "backup_artifact",
                "rust_write_evidence_ref": backup_rust_writer_ref,
                "rust_discover_or_serve_evidence_ref": backup_rollback_ref,
                "old_owner_stop_writing_evidence_ref": backup_rust_writer_ref,
            },
            {
                "artifact_class": "export_artifact",
                "rust_write_evidence_ref": export_rust_writer_ref,
                "rust_discover_or_serve_evidence_ref": export_rollback_ref,
                "old_owner_stop_writing_evidence_ref": export_rust_writer_ref,
            },
        ],
        "old_cleanup_path_disabled_observations": [
            {
                "artifact_class": "backup_artifact",
                "old_cleanup_disabled_evidence_ref": backup_cleanup_ref,
                "no_duplicate_deletion_or_orphan_evidence_ref": backup_cleanup_ref,
            }
        ],
        "old_cleanup_path_disabled_evidence_ref": "",
        "rollback_discoverability_after_real_handoff": {
            "python_rollback_list_evidence_ref": "",
            "python_rollback_read_or_serve_evidence_ref": "",
            "no_duplicate_deletion_or_orphan_evidence_ref": "",
            "same_artifacts_checked": False,
        },
        "external_storage_signoff_verdict": {
            "approved": False,
            "approver_ref": "",
            "evidence_ref": "",
        },
    }


def build_expected_artifact_class_evidence(
    *, export_cleanup_path_ready: bool = False
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for artifact_class in REQUIRED_ARTIFACT_CLASSES:
        backup_ready = artifact_class == "backup_artifact"
        export_write_ready = artifact_class == "export_artifact"
        export_ready = export_write_ready and export_cleanup_path_ready
        rows.append(
            {
                "artifact_class": artifact_class,
                "rust_write_ready": backup_ready or export_write_ready,
                "rust_discover_or_serve_ready": backup_ready or export_write_ready,
                "old_owner_stop_writing_ready": backup_ready or export_write_ready,
                "old_cleanup_path_disabled_ready": backup_ready or export_ready,
                "no_duplicate_deletion_or_orphan_ready": backup_ready or export_ready,
                "artifact_class_cleanup_handoff_ready": backup_ready or export_ready,
            }
        )
    return rows


def _artifact_row_by_class(rows: Any, artifact_class: str) -> dict[str, Any]:
    if not isinstance(rows, list):
        return {}
    for row in rows:
        if isinstance(row, dict) and row.get("artifact_class") == artifact_class:
            return row
    return {}


def backup_export_packet_current_summary_gates(
    packet_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not packet_summary:
        return {
            "backup_export_packet_current_summary_ready": False,
            "current_stop_line_ready": False,
            "partial_packet_boundary_preserved": False,
            "artifact_matrix_boundary_preserved": False,
            "packet_nonclaims_preserved": False,
        }

    stop_line = packet_summary.get("stop_line", {})
    matrix = packet_summary.get("expected_artifact_class_evidence", [])
    non_claims = " ".join(packet_summary.get("non_claims", []))
    conclusion = packet_summary.get("conclusion", "")

    backup_row = _artifact_row_by_class(matrix, "backup_artifact")
    export_row = _artifact_row_by_class(matrix, "export_artifact")
    restore_row = _artifact_row_by_class(matrix, "restore_artifact")
    upload_row = _artifact_row_by_class(matrix, "upload_media_generated_image")

    current_stop_line_ready = (
        isinstance(stop_line, dict)
        and stop_line.get("cleanup_handoff_backup_export_packet_truth_ready") is True
    )
    partial_packet_boundary_preserved = (
        isinstance(stop_line, dict)
        and stop_line.get("backup_artifact_packet_ready") is True
        and stop_line.get("export_artifact_write_rollback_packet_ready") is True
        and stop_line.get("export_artifact_cleanup_path_packet_ready") is False
        and stop_line.get("cleanup_handoff_evaluator_packet_ready") is False
        and stop_line.get("phase_e_complete") is False
        and stop_line.get("python_retirement") is False
    )
    artifact_matrix_boundary_preserved = (
        backup_row.get("artifact_class_cleanup_handoff_ready") is True
        and backup_row.get("old_cleanup_path_disabled_ready") is True
        and backup_row.get("no_duplicate_deletion_or_orphan_ready") is True
        and export_row.get("rust_write_ready") is True
        and export_row.get("rust_discover_or_serve_ready") is True
        and export_row.get("old_owner_stop_writing_ready") is True
        and export_row.get("old_cleanup_path_disabled_ready") is False
        and export_row.get("no_duplicate_deletion_or_orphan_ready") is False
        and export_row.get("artifact_class_cleanup_handoff_ready") is False
        and restore_row.get("artifact_class_cleanup_handoff_ready") is False
        and upload_row.get("artifact_class_cleanup_handoff_ready") is False
    )
    packet_nonclaims_preserved = (
        "not global cleanup-handoff readiness" in non_claims
        and "not storage/artifact ownership handoff" in non_claims
        and "not Phase E completion" in non_claims
        and "not Python retirement" in non_claims
        and isinstance(conclusion, str)
        and "partial packet only" in conclusion
        and "global cleanup handoff still requires" in conclusion
    )
    current_ready = (
        current_stop_line_ready
        and partial_packet_boundary_preserved
        and artifact_matrix_boundary_preserved
        and packet_nonclaims_preserved
    )
    return {
        "backup_export_packet_current_summary_ready": current_ready,
        "current_stop_line_ready": current_stop_line_ready,
        "partial_packet_boundary_preserved": partial_packet_boundary_preserved,
        "artifact_matrix_boundary_preserved": artifact_matrix_boundary_preserved,
        "packet_nonclaims_preserved": packet_nonclaims_preserved,
    }


def _summary_artifact_matches_export_scope(
    *,
    evidence_boundary: dict[str, Any],
    export_stop_writing_summary: dict[str, Any],
) -> bool:
    accepted_scope = _accepted_export_scope(export_stop_writing_summary)
    return (
        accepted_scope.get("artifact_class") == "exports"
        and evidence_boundary.get("published_acceptance_ready") is True
        and evidence_boundary.get("published_accepted_job_id") == accepted_scope.get("job_id")
        and evidence_boundary.get("published_accepted_filename")
        == accepted_scope.get("filename")
        and evidence_boundary.get("published_accepted_size_bytes")
        == accepted_scope.get("size_bytes")
    )


def export_cleanup_disabled_window_current_summary_gates(
    export_cleanup_disabled_window_summary: dict[str, Any] | None,
    *,
    export_stop_writing_summary: dict[str, Any],
) -> dict[str, bool]:
    if not export_cleanup_disabled_window_summary:
        return {
            "export_cleanup_disabled_window_current_summary_ready": False,
            "fresh_candidate_ready": False,
            "published_vs_fresh_boundary_ready": False,
            "same_published_artifact_ready": False,
            "packet_boundary_preserved": False,
            "export_cleanup_path_packet_ready": False,
        }

    stop_line = export_cleanup_disabled_window_summary.get("stop_line", {})
    checks = export_cleanup_disabled_window_summary.get("checks", {})
    evidence_boundary = export_cleanup_disabled_window_summary.get(
        "evidence_boundary", {}
    )
    non_claims = " ".join(export_cleanup_disabled_window_summary.get("non_claims", []))

    evidence_checks_ready = (
        isinstance(stop_line, dict)
        and isinstance(checks, dict)
        and bool(checks)
        and all(checks.values())
    )
    published_scope_matches = isinstance(
        evidence_boundary, dict
    ) and _summary_artifact_matches_export_scope(
        evidence_boundary=evidence_boundary,
        export_stop_writing_summary=export_stop_writing_summary,
    )
    fresh_candidate_ready = (
        evidence_checks_ready
        and stop_line.get("fresh_local_export_cleanup_disabled_window_candidate_ready")
        is True
    )
    published_vs_fresh_boundary_ready = (
        isinstance(evidence_boundary, dict)
        and published_scope_matches
        and evidence_boundary.get("fresh_candidate_matches_published_acceptance")
        is False
        and evidence_boundary.get("fresh_candidate_is_distinct_from_published_acceptance")
        is True
        and isinstance(evidence_boundary.get("fresh_candidate_job_id"), str)
        and evidence_boundary.get("fresh_candidate_job_id")
        != evidence_boundary.get("published_accepted_job_id")
        and "cannot populate the published accepted export artifact cleanup-path row"
        in str(evidence_boundary.get("packet_boundary", ""))
    )
    same_published_artifact_ready = (
        evidence_checks_ready
        and published_scope_matches
        and stop_line.get("published_export_stop_writing_acceptance_ready") is True
        and stop_line.get("same_accepted_export_cleanup_disabled_window_ready") is True
        and stop_line.get("export_artifact_cleanup_path_packet_ready") is True
        and evidence_boundary.get("fresh_candidate_matches_published_acceptance") is True
        and evidence_boundary.get("fresh_candidate_is_distinct_from_published_acceptance")
        is False
        and evidence_boundary.get("fresh_candidate_job_id")
        == evidence_boundary.get("published_accepted_job_id")
        and evidence_boundary.get("fresh_candidate_filename")
        == evidence_boundary.get("published_accepted_filename")
        and evidence_boundary.get("fresh_candidate_size_bytes")
        == evidence_boundary.get("published_accepted_size_bytes")
        and "same published accepted export artifact cleanup-disabled-window proof"
        in str(evidence_boundary.get("packet_boundary", ""))
    )
    nonclaim_boundary_preserved = (
        isinstance(stop_line, dict)
        and stop_line.get("cleanup_handoff_evaluator_packet_ready") is False
        and stop_line.get("phase_e_complete") is False
        and stop_line.get("python_retirement") is False
        and "not global cleanup-handoff readiness" in non_claims
        and "not storage/artifact ownership handoff" in non_claims
        and "not Python retirement" in non_claims
    )
    fresh_distinct_stop_line = (
        stop_line.get("published_export_stop_writing_acceptance_ready") is False
        and stop_line.get("same_accepted_export_cleanup_disabled_window_ready") is False
        and stop_line.get("export_artifact_cleanup_path_packet_ready") is False
        and "not the published accepted export artifact cleanup-disabled-window proof"
        in non_claims
    )
    same_published_stop_line = (
        stop_line.get("published_export_stop_writing_acceptance_ready") is True
        and stop_line.get("same_accepted_export_cleanup_disabled_window_ready") is True
        and stop_line.get("export_artifact_cleanup_path_packet_ready") is True
    )
    packet_boundary_preserved = nonclaim_boundary_preserved and (
        fresh_distinct_stop_line or (same_published_stop_line and same_published_artifact_ready)
    )
    export_cleanup_path_packet_ready = same_published_artifact_ready and packet_boundary_preserved
    current_ready = (
        fresh_candidate_ready
        and (published_vs_fresh_boundary_ready or same_published_artifact_ready)
        and packet_boundary_preserved
    )
    return {
        "export_cleanup_disabled_window_current_summary_ready": current_ready,
        "fresh_candidate_ready": fresh_candidate_ready,
        "published_vs_fresh_boundary_ready": published_vs_fresh_boundary_ready,
        "same_published_artifact_ready": same_published_artifact_ready,
        "packet_boundary_preserved": packet_boundary_preserved,
        "export_cleanup_path_packet_ready": export_cleanup_path_packet_ready,
    }


def audit_docs_index(*, backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme = _normalize(backend_rust_readme)
    verification = _normalize(verification_evidence)
    command = "audit_backend_rust_cleanup_handoff_backup_packet_truth.py"
    return {
        "readme_indexes_backup_export_packet_as_partial_nonclaim": _has_all(
            readme,
            command,
            "backup/export cleanup handoff evidence packet",
            "`artifact_class_evidence` row for `backup_artifact`",
            "`export_artifact` write/rollback/stop-writing evidence",
            "export cleanup-disabled live precheck",
            "fresh cleanup-owner export cleanup-disabled candidate",
            "not global cleanup-handoff readiness",
        ),
        "verification_indexes_backup_export_packet_as_partial_nonclaim": _has_all(
            verification,
            command,
            "backup/export cleanup handoff evidence packet",
            "`artifact_class_evidence` row for `backup_artifact`",
            "`export_artifact` write/rollback/stop-writing evidence",
            "export cleanup-disabled live precheck",
            "fresh cleanup-owner export cleanup-disabled candidate",
            "does **not** prove cleanup-handoff completion",
            "does **not** prove export cleanup-path disablement",
        ),
    }


def build_summary(
    *,
    acceptance_gap_summary: dict[str, Any],
    backup_stop_writing_summary: dict[str, Any],
    backup_same_artifact_python_rollback_summary: dict[str, Any],
    backup_cleanup_disabled_window_summary: dict[str, Any],
    export_stop_writing_summary: dict[str, Any],
    export_same_artifact_python_rollback_summary: dict[str, Any],
    export_cleanup_disabled_window_live_precheck_summary: dict[str, Any],
    export_cleanup_disabled_window_fresh_candidate_summary: dict[str, Any],
    backend_rust_readme: str,
    verification_evidence: str,
    backup_export_packet_summary: dict[str, Any] | None = None,
    export_cleanup_disabled_window_current_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    evidence_alignment = audit_backup_evidence_alignment(
        acceptance_gap_summary=acceptance_gap_summary,
        backup_stop_writing_summary=backup_stop_writing_summary,
        backup_same_artifact_python_rollback_summary=backup_same_artifact_python_rollback_summary,
        backup_cleanup_disabled_window_summary=backup_cleanup_disabled_window_summary,
    )
    export_evidence_alignment = audit_export_evidence_alignment(
        acceptance_gap_summary=acceptance_gap_summary,
        export_stop_writing_summary=export_stop_writing_summary,
        export_same_artifact_python_rollback_summary=export_same_artifact_python_rollback_summary,
    )
    export_cleanup_disabled_window_gap = audit_export_cleanup_disabled_window_gap(
        export_cleanup_disabled_window_live_precheck_summary=export_cleanup_disabled_window_live_precheck_summary,
    )
    export_cleanup_disabled_window_candidate = (
        audit_export_cleanup_disabled_window_candidate(
            export_cleanup_disabled_window_fresh_candidate_summary=export_cleanup_disabled_window_fresh_candidate_summary,
        )
    )
    docs_index = audit_docs_index(
        backend_rust_readme=backend_rust_readme,
        verification_evidence=verification_evidence,
    )
    packet = build_cleanup_handoff_evidence_input(
        backup_stop_writing_summary=backup_stop_writing_summary,
        export_stop_writing_summary=export_stop_writing_summary,
    )
    backup_export_packet_current = backup_export_packet_current_summary_gates(
        backup_export_packet_summary
    )
    export_cleanup_disabled_window_current = (
        export_cleanup_disabled_window_current_summary_gates(
            export_cleanup_disabled_window_current_summary,
            export_stop_writing_summary=export_stop_writing_summary,
        )
    )
    export_cleanup_path_packet_ready = export_cleanup_disabled_window_current[
        "export_cleanup_path_packet_ready"
    ]
    expected_matrix = build_expected_artifact_class_evidence(
        export_cleanup_path_ready=export_cleanup_path_packet_ready
    )
    stop_line = {
        "backup_evidence_alignment_ready": all(evidence_alignment.values()),
        "export_evidence_alignment_ready": all(export_evidence_alignment.values()),
        "export_cleanup_disabled_window_gap_ready": all(
            export_cleanup_disabled_window_gap.values()
        ),
        "fresh_export_cleanup_disabled_candidate_ready": all(
            export_cleanup_disabled_window_candidate.values()
        ),
        "docs_index_ready": all(docs_index.values()),
        "backup_artifact_packet_ready": True,
        "export_artifact_write_rollback_packet_ready": True,
        "export_artifact_cleanup_path_packet_ready": export_cleanup_path_packet_ready,
        "cleanup_handoff_evaluator_packet_ready": False,
        "phase_e_complete": False,
        "python_retirement": False,
    }
    stop_line["cleanup_handoff_backup_export_packet_truth_ready"] = (
        stop_line["backup_evidence_alignment_ready"]
        and stop_line["export_evidence_alignment_ready"]
        and stop_line["export_cleanup_disabled_window_gap_ready"]
        and stop_line["fresh_export_cleanup_disabled_candidate_ready"]
        and stop_line["docs_index_ready"]
        and stop_line["backup_artifact_packet_ready"]
        and stop_line["export_artifact_write_rollback_packet_ready"]
        and not stop_line["cleanup_handoff_evaluator_packet_ready"]
        and not stop_line["phase_e_complete"]
        and not stop_line["python_retirement"]
    )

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
            "export_stop_writing_acceptance_audit": display_path(
                EXPORT_STOP_WRITING_ACCEPTANCE_AUDIT
            ),
            "export_same_artifact_python_rollback_audit": display_path(
                EXPORT_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT
            ),
            "export_cleanup_disabled_window_live_precheck": display_path(
                EXPORT_CLEANUP_DISABLED_WINDOW_LIVE_PRECHECK
            ),
            "export_cleanup_disabled_window_fresh_candidate": display_path(
                EXPORT_CLEANUP_DISABLED_WINDOW_FRESH_CANDIDATE
            ),
            "export_cleanup_disabled_window_current_summary": display_path(
                EXPORT_CLEANUP_DISABLED_WINDOW_CURRENT_SUMMARY
            ),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "cleanup_handoff_backup_export_packet_current_summary": display_path(
                CLEANUP_HANDOFF_BACKUP_EXPORT_PACKET_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "backup_evidence_alignment": evidence_alignment,
            "export_evidence_alignment": export_evidence_alignment,
            "export_cleanup_disabled_window_gap": export_cleanup_disabled_window_gap,
            "export_cleanup_disabled_window_candidate": export_cleanup_disabled_window_candidate,
            "docs_index": docs_index,
            "backup_export_packet_current": backup_export_packet_current,
            "export_cleanup_disabled_window_current": (
                export_cleanup_disabled_window_current
            ),
        },
        "backup_export_packet_current": backup_export_packet_current,
        "export_cleanup_disabled_window_current": (
            export_cleanup_disabled_window_current
        ),
        "cleanup_handoff_evidence_input": packet,
        "expected_artifact_class_evidence": expected_matrix,
        "still_missing_for_global_cleanup_handoff": [
            "export_artifact cleanup-path disablement and no-duplicate-deletion/orphan evidence",
            "restore_artifact evidence packet",
            "upload_media_generated_image evidence packet",
            "rollback_discoverability_after_real_handoff for every Rust-produced artifact class",
            "external_storage_signoff_verdict",
            "route-owner manifest storage/artifact owner flip",
            "Phase E completion",
            "Python retirement",
        ],
        "non_claims": [
            "not global cleanup-handoff readiness",
            "not storage/artifact ownership handoff",
            "not external storage sign-off",
            "not route-owner manifest storage flip",
            "not Phase E completion",
            "not Python retirement",
        ],
        "stop_line": stop_line,
        "conclusion": (
            "Backup/export cleanup handoff evidence packet truth is executable: existing "
            "backup writer/stop-writing, same-artifact Python rollback, and disabled "
            "cleanup-window artifacts can populate the complete `backup_artifact` row, "
            "while existing export stop-writing and same-artifact Python rollback evidence "
            "can populate only the write/discover/old-owner-stop fields for "
            "`export_artifact`. The export cleanup-disabled live precheck records that the "
            "cleanup-owner switch skips synthetic backup/export cleanup, but the accepted "
            "rust-only export artifact is absent from checked live stacks, so export "
            "cleanup-path disablement and no-duplicate-deletion/orphan evidence for that "
            "accepted artifact remain missing. A fresh cleanup-owner export cleanup-disabled "
            "candidate now proves a newly generated Rust export artifact can survive the "
            "same-artifact cleanup-owner skip path and remain listable/downloadable, but it "
            "is not the published stop-writing acceptance artifact and therefore cannot "
            "populate the packet's `export_artifact` cleanup-path row. This remains a "
            "partial packet only; global cleanup handoff still "
            "requires export cleanup disablement, restore/upload rows, real post-handoff "
            "rollback discoverability, external sign-off, route-owner manifest storage "
            "flip, and Phase E completion."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Build and audit the backup/export cleanup handoff evaluator evidence packet "
            "from existing Phase E backup and export artifacts without claiming global handoff."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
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
        export_stop_writing_summary=_read_json(EXPORT_STOP_WRITING_ACCEPTANCE_AUDIT),
        export_same_artifact_python_rollback_summary=_read_json(
            EXPORT_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT
        ),
        export_cleanup_disabled_window_live_precheck_summary=_read_json(
            EXPORT_CLEANUP_DISABLED_WINDOW_LIVE_PRECHECK
        ),
        export_cleanup_disabled_window_fresh_candidate_summary=_read_json(
            EXPORT_CLEANUP_DISABLED_WINDOW_FRESH_CANDIDATE
        ),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        backup_export_packet_summary=_read_json_if_exists(
            CLEANUP_HANDOFF_BACKUP_EXPORT_PACKET_CURRENT_SUMMARY
        ),
        export_cleanup_disabled_window_current_summary=_read_json_if_exists(
            EXPORT_CLEANUP_DISABLED_WINDOW_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(f"[cleanup-handoff-backup-export-packet-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["cleanup_handoff_backup_export_packet_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
