#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
STORAGE_MIGRATION_ADR = (
    REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
)
STORAGE_MIXED_DRILL = (
    REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
)
LIVE_FIELD_EVIDENCE = (
    REPO_ROOT / "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md"
)
ROUTE_OWNER_APPROVAL_PACKET = (
    REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
TMP_DRILL_HELPER = REPO_ROOT / "scripts/prepare_backend_rust_tmp_drill_stack.py"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"

CLEANUP_HANDOFF_EVIDENCE_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/cleanup_handoff_evidence.rs"
)
CLEANUP_MISSING_PRIMITIVES_READINESS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/cleanup_missing_primitives_readiness.rs"
)
CLEANUP_MISSING_PRIMITIVES_READINESS_PROBE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/bin/cleanup_missing_primitives_readiness_probe.rs"
)
CLEANUP_PARTIAL_ARTIFACT_MATRIX_READINESS_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/cleanup_partial_artifact_matrix_readiness.rs"
)
CLEANUP_PARTIAL_ARTIFACT_MATRIX_READINESS_PROBE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/bin/cleanup_partial_artifact_matrix_readiness_probe.rs"
)
CLEANUP_QUARANTINE_ROLLBACK_DRILL_EVIDENCE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/bin/cleanup_quarantine_rollback_drill_evidence.rs"
)
API_SHELL_APP_RS = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
API_SHELL_LIB_RS = REPO_ROOT / "rust/crates/api-shell/src/lib.rs"
API_SHELL_CANDIDATE_WRITE_RS = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
API_SHELL_MEDIA_UPLOAD_RS = REPO_ROOT / "rust/crates/api-shell/src/media_upload.rs"
RUST_CANDIDATE_WRITE_PY = REPO_ROOT / "backend/app/services/rust_candidate_write.py"
BACKUP_CLEANUP_DISABLED_WINDOW_AUDIT = (
    REPO_ROOT
    / ".omx/artifacts/phase-e-backup-cleanup-disabled-window-v0213-20260430/summary.json"
)
BACKUP_STOP_WRITING_ACCEPTANCE_AUDIT = (
    REPO_ROOT / ".omx/artifacts/phase-e-backup-stop-writing-acceptance-audit/summary.json"
)
BACKUP_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT = (
    REPO_ROOT
    / ".omx/artifacts/phase-e-backup-same-artifact-python-rollback-v0213-20260430/summary.json"
)
EXPORT_STOP_WRITING_ACCEPTANCE_AUDIT = (
    REPO_ROOT / ".omx/artifacts/phase-e-export-stop-writing-acceptance-audit/summary.json"
)
EXPORT_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT = (
    REPO_ROOT
    / ".omx/artifacts/phase-e-export-same-artifact-python-rollback-v0213-20260430/summary.json"
)
EXPORT_CLEANUP_DISABLED_WINDOW_FRESH_CANDIDATE = (
    REPO_ROOT
    / ".omx/artifacts/phase-e-export-cleanup-disabled-window-fresh-cleanup-owner-20260601/summary.json"
)
EXPORT_CLEANUP_DISABLED_WINDOW_CURRENT_SUMMARY = (
    REPO_ROOT
    / ".omx/artifacts/phase-e-export-cleanup-disabled-window-current/summary.json"
)
RESTORE_NO_DUAL_CONSUMER_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_no_dual_consumer_truth.py"
)
RESTORE_HANDOFF_EVIDENCE_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_handoff_evidence_truth.py"
)
RESTORE_HANDOFF_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/restore-handoff-current/summary.json"
)
MEDIA_CURRENT_SUMMARY = REPO_ROOT / ".omx/artifacts/media-current/summary.json"
CLEANUP_AUTHORITY_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/cleanup-authority-current/summary.json"
)
CLEANUP_HANDOFF_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/cleanup-handoff-current/summary.json"
)

ARTIFACT_DOMAIN_ORDER = [
    "backup_artifact",
    "export_artifact",
    "restore_artifact",
    "upload_media_generated_image",
]


def now_utc_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _artifact_summary_ref_ready(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    if (
        "\\" in value
        or not value.startswith(".omx/artifacts/")
        or not value.endswith("/summary.json")
    ):
        return False
    relative_ref = value.removeprefix(".omx/artifacts/")
    if not relative_ref:
        return False
    for segment in relative_ref.split("/"):
        if not segment or segment in {".", ".."}:
            return False
        if not all(
            ch.isascii() and (ch.isalnum() or ch in "-_.") for ch in segment
        ):
            return False
    return True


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
        / f"backend-rust-cleanup-handoff-missing-primitives-{now_utc_compact()}"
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


def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    start = lines.index(heading) + 1
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def _table_rows(markdown: str, heading: str) -> list[dict[str, str]]:
    lines = markdown.splitlines()
    start = lines.index(heading)
    table_start = start + 1
    while table_start < len(lines) and not lines[table_start].startswith("|"):
        table_start += 1
    headers = [cell.strip() for cell in lines[table_start].split("|")[1:-1]]
    rows: list[dict[str, str]] = []
    for line in lines[table_start + 2 :]:
        if not line.startswith("|"):
            break
        values = [cell.strip() for cell in line.split("|")[1:-1]]
        rows.append(dict(zip(headers, values, strict=True)))
    return rows


def audit_storage_migration_adr(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    cleanup_rule = _normalize(_section(content, "### 3. Cleanup handoff rule"))
    rollback_handling = _normalize(_section(content, "### 5. Rollback handling"))
    return {
        "cleanup_handoff_rule_lists_required_primitives": _has_all(
            cleanup_rule,
            "1. the new owner is writing every artifact in that class",
            "2. the old owner no longer creates new files in that class",
            "3. the old cleanup path is disabled",
            "4. a rollback drill proves Python can resume listing and serving remaining files without duplicate deletion",
        )
        and _has_all(
            rollback_handling,
            "Python can discover files immediately using the existing directory helper functions",
            "no Rust-only cleaner remains active",
        )
        and _has_all(
            normalized,
            "keep cleanup authority excluded from any current sign-off until old-cleaner disablement and rollback discoverability proof are both recorded",
        ),
    }


def audit_storage_mixed_drill(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    truthful_result = _normalize(_section(content, "## Truthful result"))
    return {
        "mixed_drill_keeps_cleanup_handoff_unmet": _has_all(
            normalized,
            "The drill does **not** enable any Rust cleanup path.",
            "Cleanup ownership remains Python-only",
            "This closes only the mixed old/new compatibility proof, not the cleanup disablement proof.",
            "storage migration ADR is **not approved**",
        )
        and _has_all(
            truthful_result,
            "1. approver sign-off for the storage migration ADR",
            "2. any future cleanup-handoff / old-cleaner-disablement proof",
            "3. all actual storage/artifact owner transfer claims",
        ),
    }


def audit_live_field_evidence(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "live_field_evidence_keeps_python_only_cleanup_truth": _has_all(
            normalized,
            "Status: recorded live field evidence for Python-owned cleanup authority only",
            "This artifact records only the current Python worker-backed cleanup execution against mounted storage.",
            "cleanup-handoff / old-cleaner-disablement proof completion",
            "any Rust cleanup path",
            "the current Python storage-visible services `blackbox-rust-drill-blackbox-api-1`, `blackbox-rust-drill-blackbox-worker-1`, and `blackbox-rust-drill-blackbox-scheduler-1` still bind-mounted `/tmp/blackbox-rust-drill/storage` into `/app/backend/storage`",
            "the current Rust services `blackbox-rust-drill-blackbox-rust-api-1`, `blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1`, and `blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1` had no `/app/backend/storage` bind mount in `docker inspect`",
        ),
    }


def audit_approval_packet(content: str) -> dict[str, bool]:
    readiness_rows = _table_rows(content, "## Current repo-side readiness summary")
    storage_readiness = next(
        row
        for row in readiness_rows
        if row["Decision area"] == "Storage migration ADR"
    )
    tracking_rows = _table_rows(content, "## Sign-off tracking scaffold")
    storage_tracking = next(
        row
        for row in tracking_rows
        if row["Decision item"] == "Storage migration ADR"
    )
    return {
        "approval_packet_keeps_cleanup_handoff_and_signoff_pending": _has_all(
            storage_readiness["Remaining repo-side blocker"],
            "cleaner-handoff proof and external verdict are still missing",
        )
        and _has_all(
            storage_tracking["Current status"],
            "cleaner-handoff proof and final external verdict still pending",
        )
        and _has_all(
            storage_tracking["Sign-off record to capture"],
            "remaining cleanup-handoff preconditions",
            "cleanup-authority stop-line confirmation",
        )
        and _has_all(
            storage_tracking["Exact next action"],
            "keeps the ADR pending until cleaner-handoff proof exists",
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "route_owner_manifest_keeps_storage_artifact_owner_python_until_cleanup_handoff": _has_all(
            normalized,
            "| `/api/v1/data` export trigger + download (`POST /export`, "
            "`GET /export/{job_id}/download`) | hybrid (gateway exact-match → Rust) | "
            "production | hybrid (Rust public trigger/download handlers; Python router "
            "still mounted for rollback) | Rust | Rust | Python | Python | Gateway:",
            "| `/api/v1/data` backup trigger (`POST /backup`) | hybrid "
            "(gateway exact-match → Rust) | production | hybrid (Rust public "
            "trigger handler; Python router still mounted for rollback) | Rust | "
            "Rust | Python | Python | Gateway:",
            "| `/api/v1/data` restore trigger (`POST /restore`) | hybrid "
            "(gateway exact-match → Rust) | production | hybrid (Rust "
            "restore-start AsyncJob creation; Python restore worker still owns "
            "running/completed/failed closeout) | Rust | Python | Python | "
            "Python | Gateway:",
            "| `/api/v1/data` restore/import writes except trigger (`POST /import`; "
            "restore worker/closeout) | Python | production | Python | Python | "
            "Python | Python | Python |",
            "| `/api/v1/media` media/image pipeline | hybrid (gateway exact-match "
            "GET/OPTIONS → Rust) | production metadata-list exception with candidate_write "
            "internal helpers | hybrid (Rust metadata-list read plus direct upload/delete "
            "sidecars and candidate_write MediaAsset upload/delete helpers and list/lookup truth; Python production public "
            "writes/file-serving/generated-image runtime) | Python | n/a | Python "
            "(Rust direct upload/delete sidecars and candidate_write file write/delete/visibility prep only; no storage "
            "handoff) | Python | Gateway:",
            "storage/artifact ownership remains Python until storage ADR approval",
        )
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    matrix_rows = _table_rows(content, "## Current blocker matrix")
    storage_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Storage / artifact ownership still remains Python"
    )
    truthful_statement = _normalize(_section(content, "## Truthful current statement"))
    return {
        "phase5_blockers_keep_storage_python_owned": _has_all(
            storage_row["Current ownership truth"],
            "Uploads and generated images (except candidate_write-only path materialization plus internal media file write/delete/visibility, MediaAsset create/delete/list/lookup, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload create/delete composite prep, generated-image rollback visibility prepare evidence as prep-only delete-request materialization, direct Rust public upload sidecar common image/pdf/video/audio byte-signature resolution before the DB boundary, candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership, the user-upload/generated-image candidate_write upload-composite payload-return prep branches, the user-upload candidate_write delete-composite prep branch, the generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool, and the Rust upload-composite dangerous-extension / allowed MIME-prefix rechecks, checksum/content SHA-256 guard, paired PNG/JPEG/GIF/WebP dimension metadata consistency guard, common image/pdf/video/audio byte-signature mismatch guard, and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool), backups, exports, restore side effects, and cleanup authority are still Python-owned even though mixed old/new compatibility evidence now exists",
        )
        and _has_all(
            storage_row["Why Phase 5 is still blocked"],
            "Python still owns discoverability, archive layout, restore safety, cleanup, and public `/api/v1/data` route authority for storage-backed artifacts",
        )
        and _has_all(
            truthful_statement,
            "cleaner-handoff proof is still missing",
            "The cleanup-authority live field evidence now records current Python worker-backed cleanup execution against live storage mounts, but that evidence proves present Python ownership only, not cleaner-handoff / old-cleaner-disablement proof completion or storage/artifact handoff.",
            "the current Python storage-visible services",
            "plus current Rust services",
            "all sharing the same `/app/backend/storage` bind mount source in `docker inspect`",
        ),
    }


def audit_tmp_drill_helper(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "tmp_drill_helper_keeps_cleanup_handoff_false": _has_all(
            normalized,
            '"cleanup_handoff_proof": False',
            '"storage_artifact_handoff": False',
            '"phase5_decommission": False',
            '"python_retirement": False',
        ),
        "tmp_drill_helper_can_express_candidate_rust_cleanup_owner_scaffold": _has_all(
            normalized,
            'RUST_CLEANUP_OWNER_CANDIDATE_SERVICES',
            'RUST_ARTIFACT_WORKER_SERVICES',
            '--include-rust-cleanup-owner-candidate-mounts',
            '--include-rust-artifact-worker-mounts',
            '--emit-resolved-compose-storage-visibility',
            '--emit-live-docker-inspect-storage-visibility',
            '"rust_cleanup_owner_candidate_scaffold"',
            '"enabled": include_rust_cleanup_owner_candidate_mounts',
            '"rust_artifact_worker_storage_scaffold"',
            '"enabled": include_rust_artifact_worker_mounts',
            '"resolved_compose_storage_visibility": resolved_compose_storage_visibility',
            '"live_docker_inspect_storage_visibility": live_docker_inspect_storage_visibility',
            'live docker inspect storage visibility only',
            'candidate Rust cleanup owner mount',
            'isolated Rust export/backup/restore artifact drills share one tmp storage',
            'Rust public artifact serving',
            'Rust artifact workers',
            'resolved storage-mount visibility',
            'scaffold-only compose shape',
            'without claiming any owner switch, disablement proof, rollback proof',
        ),
    }


def audit_cleanup_handoff_evidence_gate(
    *,
    cleanup_handoff_evidence_rs: str,
    api_shell_app_rs: str,
    api_shell_lib_rs: str,
    api_shell_candidate_write_rs: str,
    rust_candidate_write_py: str,
) -> dict[str, bool]:
    evaluator = _normalize(cleanup_handoff_evidence_rs)
    route_sources = _normalize(
        "\n".join(
            [
                api_shell_app_rs,
                api_shell_lib_rs,
                api_shell_candidate_write_rs,
                rust_candidate_write_py,
            ]
        )
    )
    return {
        "cleanup_handoff_evidence_gate_requires_all_cleanup_authority_primitives": _has_all(
            evaluator,
            "CLEANUP_HANDOFF_EVIDENCE_STOP_LINE",
            "CleanupHandoffEvidenceInput",
            "CleanupHandoffEvidenceDecision",
            "CleanupArtifactClassEvidenceStatus",
            "artifact_class_evidence",
            "CLEANUP_ARTIFACT_WRITE_STOP_WRITING_OBSERVATION_STOP_LINE",
            "rust_write_ready",
            "rust_discover_or_serve_ready",
            "old_owner_stop_writing_ready",
            "CleanupArtifactWriteStopWritingObservationRequest",
            "CleanupArtifactWriteStopWritingObservationContract",
            "materialize_cleanup_artifact_write_stop_writing_observation",
            "materializes_class_scoped_artifact_write_stop_writing_without_handoff_claims",
            "rejects_class_scoped_artifact_write_stop_writing_for_unknown_class_or_blank_refs",
            "old_cleanup_path_disabled_ready",
            "no_duplicate_deletion_or_orphan_ready",
            "artifact_class_cleanup_handoff_ready",
            "CleanupOldCleanupDisablementObservation",
            "cleanup_handoff_evidence_ready",
            "backup_artifact",
            "export_artifact",
            "restore_artifact",
            "upload_media_generated_image",
            "old_cleanup_path_disabled_observations",
            "CLEANUP_OLD_CLEANUP_DISABLEMENT_OBSERVATION_STOP_LINE",
            "old_cleanup_disabled_evidence_ref",
            "no_duplicate_deletion_or_orphan_evidence_ref",
            "CleanupOldCleanupDisablementObservationRequest",
            "CleanupOldCleanupDisablementObservationContract",
            "materialize_cleanup_old_cleanup_disablement_observation",
            "materializes_class_scoped_old_cleanup_disablement_without_handoff_claims",
            "rejects_class_scoped_old_cleanup_disablement_for_unknown_class_or_blank_refs",
            "CLEANUP_ARTIFACT_CLASS_PREREQUISITE_PACKET_STOP_LINE",
            "CleanupArtifactClassPrerequisitePacketRequest",
            "CleanupArtifactClassPrerequisitePacket",
            "materialize_cleanup_artifact_class_prerequisite_packet",
            "materializes_class_scoped_prerequisite_packet_without_handoff_claims",
            "rejects_class_scoped_prerequisite_packet_with_mismatched_artifact_classes",
            "rejects_class_scoped_prerequisite_packet_with_tampered_component_claims",
            "CLEANUP_ARTIFACT_CLASS_PREREQUISITE_MATRIX_STOP_LINE",
            "CleanupArtifactClassPrerequisiteMatrixRequest",
            "CleanupArtifactClassPrerequisiteMatrix",
            "materialize_cleanup_artifact_class_prerequisite_matrix",
            "materializes_all_class_prerequisite_matrix_without_handoff_claims",
            "rejects_all_class_prerequisite_matrix_for_missing_or_duplicate_classes",
            "rejects_all_class_prerequisite_matrix_with_tampered_packets",
            "old owner stop-writing proof for every artifact class is missing",
            "old cleanup path disablement proof is missing",
            "cleanup_handoff_evidence_rejects_aggregate_cleanup_disablement_without_matrix",
            "rollback discoverability after real handoff proof is missing",
            "external storage sign-off verdict is missing",
        ),
        "cleanup_handoff_evidence_gate_keeps_non_handoff_stop_line": _has_all(
            cleanup_handoff_evidence_rs,
            "Cleanup handoff evidence is Phase 3 decision evidence only",
            "it does not delete files, disable Python cleanup, flip route-owner manifest storage fields, complete storage/artifact handoff, broaden /api, or retire Python.",
        ),
        "cleanup_handoff_evidence_route_is_candidate_write_only_and_backup_scoped": _has_all(
            route_sources,
            "CANDIDATE_CLEANUP_HANDOFF_EVALUATE_ROUTE",
            '"/_internal/candidate-write/cleanup/handoff/evaluate"',
            "candidate_write_cleanup_handoff_evaluate",
            "cleanup handoff evaluation is only exposed in candidate_write mode",
            "RuntimeMode::CandidateWrite",
            "evaluate_cleanup_handoff_evidence",
            "evaluate_candidate_cleanup_handoff_evidence",
            "_CLEANUP_HANDOFF_EVIDENCE_VALIDATION_ERROR",
            "_validate_candidate_cleanup_handoff_evidence_response",
            "_validate_candidate_cleanup_handoff_artifact_status",
            "artifact_class_cleanup_handoff_ready",
            "Phase 3 decision evidence only",
            "complete storage/artifact handoff",
            "BACKUP_READ_API_UPSTREAM",
        ),
    }

def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "readme_indexes_resolved_compose_visibility_as_nonproof_context": _has_all(
            normalized,
            "`audit_backend_rust_cleanup_handoff_missing_primitives.py`",
            "cleanup-handoff proof runner",
            "optional Rust cleanup-owner candidate mount scaffold, optional Rust artifact-worker storage scaffold, optional resolved compose storage visibility, and optional live docker inspect storage visibility",
            "remain preparation-only context / mount evidence rather than live owner-switch, artifact-write, Python stop-writing, or rollback proof",
            "exact five missing primitives",
            "ready-now next steps",
            "non-overclaiming",
            "per-artifact `artifact_class_evidence` readiness matrix",
            "partial evidence into a global cleanup-handoff claim",
            "Python candidate_write client now validates that",
            "future proof runner cannot silently accept a missing matrix",
            "restore handoff evidence proof-gate is packet-only",
            "`cleanup_missing_primitives_readiness_probe.rs`",
            "`cleanup_missing_primitives_readiness_probe_ready=true`",
            "Rust blocker-shape evidence only",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "verification_evidence_indexes_missing_primitives_truth": _has_all(
            normalized,
            "`PYTHON_STORAGE_CLEANUP_ENABLED` remains default `True`",
            "`RUST_STORAGE_CLEANUP_OWNER_ENABLED` remains default `False`",
            "enabling the Rust cleanup-owner switch in `candidate_write` can only support future owner-switch evidence",
            "does not prove old-cleaner disablement or cleanup-handoff completion",
            "optional resolved compose storage visibility as preparation context rather than live docker inspect evidence or owner-switch proof",
            "optional live docker inspect storage visibility as mount evidence only rather than artifact-write proof, Python stop-writing proof, rollback proof, or owner-switch proof",
            "optional Rust export/backup/restore artifact worker storage scaffold",
            "does **not** prove live shipped-worker artifact proof",
            "scaffold-only compose shape",
            "does **not** prove cleanup-handoff / old-cleaner-disablement proof completion",
            "does **not** prove external approver sign-off",
            "`artifact_class_evidence` readiness matrix",
            "without implying global cleanup-handoff readiness",
            "Python candidate_write client now validates that",
            "future proof runners from trusting malformed",
            "restore handoff evidence proof-gate is packet-only",
            "`cleanup_missing_primitives_readiness_probe.rs`",
            "`cleanup_missing_primitives_readiness_probe_ready=true`",
            "Rust blocker-shape evidence only",
        ),
    }


def build_missing_primitives() -> list[dict[str, Any]]:
    return [
        {
            "id": "new_owner_writes_every_artifact_class",
            "status": "missing",
            "required_by": "docs/backend-rust/storage-migration-adr-template.md#cleanup-handoff-rule",
            "current_repo_truth": "Storage / artifact ownership still remains Python. The repo can now express Rust cleanup-owner and Rust artifact-worker storage-mount scaffolds, resolve that generated env/override pair into a scaffold-only compose shape, emit live docker inspect shared-storage mount evidence, record a fresh cleanup-owner export artifact cleanup-disabled candidate, expose generated-image upload/link candidate-write prep with rollback below ownership, and materialize generated-image rollback visibility prepare evidence for the just-created asset/file. Those candidates are not published stop-writing acceptance, owner-write evidence, post-handoff rollback visibility proof, or storage/artifact owner-switch proof; restore/upload/media every-class owner-write proof and Python stop-writing proof remain missing.",
        },
        {
            "id": "old_owner_stops_creating_new_artifacts",
            "status": "missing",
            "required_by": "docs/backend-rust/storage-migration-adr-template.md#cleanup-handoff-rule",
            "current_repo_truth": "Uploads and generated images (except candidate_write-only path materialization plus internal media file write/delete/visibility, MediaAsset create/delete/list/lookup, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload create/delete composite prep, generated-image rollback visibility prepare evidence as prep-only delete-request materialization, direct Rust public upload sidecar common image/pdf/video/audio byte-signature resolution before the DB boundary, candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership, the user-upload/generated-image candidate_write upload-composite payload-return prep branches, the user-upload candidate_write delete-composite prep branch, the generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool, and the Rust upload-composite dangerous-extension / allowed MIME-prefix rechecks, checksum/content SHA-256 guard, paired PNG/JPEG/GIF/WebP dimension metadata consistency guard, common image/pdf/video/audio byte-signature mismatch guard, and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool), backups, exports, restore side effects, and cleanup authority are still Python-owned even though mixed old/new compatibility evidence now exists.",
        },
        {
            "id": "old_cleanup_path_disabled",
            "status": "missing",
            "required_by": "docs/backend-rust/storage-migration-adr-template.md#cleanup-handoff-rule",
            "current_repo_truth": "Backup cleanup-disabled-window evidence now exists and proves the accepted backup artifact survives PYTHON_STORAGE_CLEANUP_ENABLED=false without duplicate deletion or orphaned visibility metadata, but the wider cleanup authority handoff still lacks global restore/upload/media rollback discoverability and external sign-off.",
        },
        {
            "id": "rollback_discoverability_after_real_handoff",
            "status": "missing",
            "required_by": "docs/backend-rust/storage-migration-adr-template.md#cleanup-handoff-rule",
            "current_repo_truth": "All-class Rust cleanup quarantine rollback-drill evidence exists as pre-handoff filesystem safety evidence, and the mixed old/new artifact drill is compatibility-only support; it does not prove a real cleanup handoff rollback without duplicate deletion.",
        },
        {
            "id": "external_storage_signoff_verdict",
            "status": "missing",
            "required_by": "docs/backend-rust/route-owner-approval-packet-20260328.md#sign-off-tracking-scaffold",
            "current_repo_truth": "The storage migration ADR row still says cleaner-handoff proof and final external verdict remain pending.",
        },
    ]


def build_ready_now_next_steps() -> list[str]:
    return [
        "Keep the current `blackbox-rust-drill` tmp stack framed as operational context only; do not claim or attempt a truthful cleanup-handoff rollback drill yet.",
        "Use the repo-side Rust cleanup-owner candidate mount scaffold, Rust artifact-worker storage scaffold, optional resolved compose storage visibility, optional live docker inspect storage visibility, fresh cleanup-owner export cleanup-disabled candidate, generated-image upload/link candidate prep, and all-class cleanup quarantine rollback drill only as partial preparation/evidence; do not confuse them with every-class artifact proof, Python stop-writing proof, real post-handoff rollback proof, or owner-switch proof.",
        "Record a Rust-side artifact owner that really writes every target artifact class and exposes the storage path needed for cleanup ownership, rather than the current scaffold-only candidate mount shape, one export-only cleanup-disabled candidate, generated-image candidate upload/link prep, and generated-image rollback visibility prepare evidence.",
        "Record proof that the old Python owner has stopped creating new artifacts for the target class before any cleaner handoff is claimed.",
        "Treat the backup cleanup-disabled-window proof as per-artifact evidence only; the remaining work is broader cleanup authority, rollback discoverability across restore/upload/media, and external sign-off.",
        "Record live old-cleaner disablement proof for the target class before any cleaner handoff is claimed.",
        "Record a real post-handoff rollback/discoverability drill proving Python can list, validate, and serve surviving artifacts without duplicate deletion or orphaned visibility metadata, then capture the external storage sign-off verdict.",
    ]


def cleanup_quarantine_rollback_drill_evidence_gates(
    *,
    cleanup_quarantine_rollback_drill_evidence_rs: str,
    cleanup_missing_primitives_readiness_rs: str,
    api_shell_app_rs: str,
) -> dict[str, Any]:
    evidence_source = _normalize(cleanup_quarantine_rollback_drill_evidence_rs)
    readiness_source = _normalize(cleanup_missing_primitives_readiness_rs)
    app_source = _normalize(api_shell_app_rs)

    all_artifact_classes_drilled = _has_all(
        evidence_source,
        "const ARTIFACT_CLASSES: [CleanupArtifactClass; 4] = [ CleanupArtifactClass::Backup, CleanupArtifactClass::Export, CleanupArtifactClass::RestoreArtifact, CleanupArtifactClass::UploadMediaGeneratedImage, ];",
        "cleanup_quarantine_rollback_drill_ready",
        "ready_by_artifact_class",
    )
    evidence_nonclaims_preserved = _has_all(
        evidence_source,
        "Rust cleanup quarantine rollback-drill evidence only",
        "does not disable Python cleanup",
        "does not prove old-cleaner disablement",
        "does not prove cleanup/storage/artifact handoff",
        "does not prove broad public /api cutover",
        "Python retirement",
    )
    route_tests_ready = _has_all(
        app_source,
        "router_drills_cleanup_quarantine_rollback_with_candidate_write_gate",
        "router_drills_cleanup_quarantine_rollback_for_exports",
        "router_drills_cleanup_quarantine_rollback_for_restore_artifacts",
        "router_drills_cleanup_quarantine_rollback_for_generated_images",
        "router_rejects_cleanup_quarantine_rollback_drill_outside_candidate_write_mode",
        "CANDIDATE_CLEANUP_QUARANTINE_ROLLBACK_DRILL_ROUTE",
    )
    missing_primitives_binding_ready = _has_all(
        readiness_source,
        "cleanup_quarantine_rollback_drill_evidence_ref",
        "cleanup_quarantine_rollback_drill_evidence_bound",
        "cleanup_quarantine_rollback_drill_evidence_ready",
        "rollback_drill_ref_is_prefatory_and_does_not_flip_real_handoff_gate",
        "does not prove rollback discoverability after real handoff",
        "rollback_discoverability_after_real_handoff_ready: false",
        "cleanup_authority_handoff_ready: false",
        "storage_artifact_handoff_ready: false",
        "python_retirement_ready: false",
    )
    pre_handoff_only_boundary_preserved = (
        evidence_nonclaims_preserved
        and missing_primitives_binding_ready
        and _has_all(
            readiness_source,
            "pre-handoff cleanup quarantine rollback-drill evidence",
            "blocker evidence only",
        )
    )
    evidence_ready = (
        all_artifact_classes_drilled
        and evidence_nonclaims_preserved
        and route_tests_ready
        and missing_primitives_binding_ready
        and pre_handoff_only_boundary_preserved
    )

    return {
        "cleanup_quarantine_rollback_drill_evidence_ready": evidence_ready,
        "all_artifact_classes_drilled": all_artifact_classes_drilled,
        "route_tests_ready": route_tests_ready,
        "missing_primitives_readiness_binding_ready": missing_primitives_binding_ready,
        "pre_handoff_only_boundary_preserved": pre_handoff_only_boundary_preserved,
        "evidence_ref": display_path(CLEANUP_QUARANTINE_ROLLBACK_DRILL_EVIDENCE_RS),
        "readiness_ref": display_path(CLEANUP_MISSING_PRIMITIVES_READINESS_RS),
        "route_test_ref": display_path(API_SHELL_APP_RS),
        "rollback_discoverability_after_real_handoff_ready": False,
        "cleanup_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "All-class cleanup quarantine rollback drill is pre-handoff filesystem "
            "safety evidence only; it does not prove real post-handoff rollback "
            "discoverability, cleanup handoff, storage/artifact handoff, broad /api, "
            "Phase 5, or Python retirement."
        ),
    }


def cleanup_missing_primitives_readiness_probe_gates(
    *,
    cleanup_missing_primitives_readiness_rs: str,
    cleanup_missing_primitives_readiness_probe_rs: str,
) -> dict[str, Any]:
    readiness_source = _normalize(cleanup_missing_primitives_readiness_rs)
    probe_source = _normalize(cleanup_missing_primitives_readiness_probe_rs)

    materializer_shape_ready = _has_all(
        readiness_source,
        "CLEANUP_MISSING_PRIMITIVES_READINESS_STOP_LINE",
        "CleanupMissingPrimitivesReadinessMaterializeRequest",
        "CleanupMissingPrimitivesReadinessSummary",
        "current_cleanup_missing_primitives_audit_packet",
        "current_cleanup_missing_primitive_rows",
        "materialize_cleanup_missing_primitives_readiness_summary",
        "cleanup_handoff_missing_primitives_packet_ready",
        "cleanup_quarantine_rollback_drill_evidence_ref",
        "restore_artifact_summary_ref_shape_ready(",
        "docs_path_refs_do_not_bind_missing_primitives_packet",
    )
    missing_primitives_truth_bound = _has_all(
        readiness_source,
        "REQUIRED_MISSING_PRIMITIVE_IDS",
        "new_owner_writes_every_artifact_class",
        "old_owner_stops_creating_new_artifacts",
        "old_cleanup_path_disabled",
        "rollback_discoverability_after_real_handoff",
        "external_storage_signoff_verdict",
        "missing_primitives_truth_bound",
        "required_missing_primitives_marked_missing",
        'status: "missing".to_string()',
    )
    false_handoff_gates_preserved = _has_all(
        readiness_source,
        "cleanup_handoff_evidence_summary_ready: false",
        "cleanup_authority_handoff_ready: false",
        "old_python_cleanup_disabled_ready: false",
        "storage_artifact_handoff_ready: false",
        "route_owner_manifest_storage_flip_ready: false",
        "external_storage_signoff_verdict_ready: false",
        "rollback_discoverability_after_real_handoff_ready: false",
        "broad_public_api_cutover_ready: false",
        "python_retirement_ready: false",
    )
    nonclaims_preserved = _has_all(
        readiness_source,
        "It does not prove cleanup authority handoff.",
        "It does not prove Python cleanup disablement.",
        "It does not prove rollback discoverability after real cleanup handoff.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove route-owner manifest storage flip.",
        "It does not prove external storage sign-off.",
        "It does not prove broad public /api cutover.",
        "It does not prove Python retirement.",
    )
    probe_ready = _has_all(
        probe_source,
        "cleanup_missing_primitives_readiness_probe",
        '"--compact" => options.compact = true',
        '"--bind-refs" => options.bind_refs = true',
        "probe_materializes_unbound_missing_primitives_without_handoff_claims",
        "bound_refs_make_packet_ready_but_keep_handoff_false",
        "compact_probe_json_round_trips_and_preserves_false_gates",
        "cleanup_handoff_missing_primitives_packet_ready",
        "cleanup_quarantine_rollback_drill_evidence_ready",
        "cleanup_authority_handoff_ready",
        "external_storage_signoff_verdict_ready",
        "rollback_discoverability_after_real_handoff_ready",
        "python_retirement_ready",
    )
    readiness_ready = (
        materializer_shape_ready
        and missing_primitives_truth_bound
        and false_handoff_gates_preserved
        and nonclaims_preserved
        and probe_ready
    )

    return {
        "cleanup_missing_primitives_readiness_probe_ready": readiness_ready,
        "materializer_shape_ready": materializer_shape_ready,
        "missing_primitives_truth_bound": missing_primitives_truth_bound,
        "false_handoff_gates_preserved": false_handoff_gates_preserved,
        "nonclaims_preserved": nonclaims_preserved,
        "probe_ready": probe_ready,
        "readiness_ref": display_path(CLEANUP_MISSING_PRIMITIVES_READINESS_RS),
        "probe_ref": display_path(CLEANUP_MISSING_PRIMITIVES_READINESS_PROBE_RS),
        "cleanup_handoff_evidence_summary_ready": False,
        "cleanup_authority_handoff_ready": False,
        "old_python_cleanup_disabled_ready": False,
        "storage_artifact_handoff_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "external_storage_signoff_verdict_ready": False,
        "rollback_discoverability_after_real_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Cleanup missing-primitives readiness probe is Rust blocker-shape "
            "evidence only; it does not prove cleanup authority handoff, old "
            "Python cleanup disablement, storage/artifact handoff, route-owner "
            "manifest storage flip, external storage sign-off, rollback "
            "discoverability after real handoff, broad /api cutover, or Python "
            "retirement."
        ),
    }


def cleanup_partial_artifact_matrix_readiness_gates(
    *,
    cleanup_partial_artifact_matrix_readiness_rs: str,
    cleanup_partial_artifact_matrix_readiness_probe_rs: str,
) -> dict[str, Any]:
    readiness_source = _normalize(cleanup_partial_artifact_matrix_readiness_rs)
    probe_source = _normalize(cleanup_partial_artifact_matrix_readiness_probe_rs)

    required_artifact_classes_complete = _has_all(
        readiness_source,
        "BTreeSet",
        "fn values_match_exactly",
        "value_set.len() == required.len()",
        "fn artifact_classes_match_exactly",
        "REQUIRED_ARTIFACT_CLASSES",
        "backup_artifact",
        "export_artifact",
        "restore_artifact",
        "upload_media_generated_image",
        "artifact_classes_match_exactly",
        "required_artifact_classes_complete",
        "current_cleanup_partial_artifact_evidence_matrix",
        "rejects_forged_extra_required_class_entries",
    )
    all_artifact_classes_write_discover_ready = _has_all(
        readiness_source,
        "current_backup_artifact_archive_evidence",
        "current_export_artifact_archive_evidence",
        "current_restore_artifact_cleanup_evidence",
        "current_upload_media_generated_image_cleanup_evidence",
        "materialize_cleanup_partial_artifact_evidence_matrix",
        "rust_write_matrix_ready",
        "rust_write_ready",
        "rust_discover_or_serve_ready",
    )
    artifact_status_identity_guard_ready = _has_all(
        readiness_source,
        "fn artifact_status_binds_observation_identity",
        "CleanupPartialArtifactWriteMatrixArtifactStatus",
        "CleanupPartialArtifactWriteObservationContract",
        "status.rust_write_ready == observation.rust_write_ready",
        "status.rust_discover_or_serve_ready == observation.rust_discover_or_serve_ready",
        "status.old_owner_stop_writing_ready == observation.old_owner_stop_writing_ready",
        "status.artifact_class_cleanup_handoff_ready == observation.cleanup_handoff_ready",
        "fn observation_ref_binds_artifact_class_identity",
        '"backup_artifact"',
        '"backup_archive:"',
        '"backup_list_visible:"',
        '"export_artifact"',
        '"export_archive:"',
        '"export_download_ready:"',
        '"restore_artifact"',
        '"restore_archive:"',
        '"restore_preflight:"',
        '"upload_media_generated_image"',
        '"media_upload:"',
        '"generated_image:"',
        '"media_upload_visible_bytes:"',
        '"generated_image_visible_bytes:"',
        "rejects_artifact_status_rows_without_matching_observation_identity",
    )
    required_missing_primitives_preserved = _has_all(
        readiness_source,
        "fn missing_primitives_match_exactly",
        "missing_primitives_match_exactly",
        "REQUIRED_MISSING_PRIMITIVES",
        "new_owner_writes_every_artifact_class",
        "old_owner_stops_creating_new_artifacts",
        "old_cleanup_path_disabled",
        "rollback_discoverability_after_real_handoff",
        "external_storage_signoff_verdict",
        "required_missing_primitives_preserved",
        "rejects_forged_extra_missing_primitives",
    )
    packet_ready = _has_all(
        readiness_source,
        "CleanupPartialArtifactMatrixReadinessMaterializeRequest",
        "CleanupPartialArtifactMatrixReadinessSummary",
        "cleanup_partial_artifact_matrix_packet_ready",
        "backup_export_archive_readiness_ref",
        "restore_artifact_readiness_ref",
        "media_generated_image_storage_readiness_ref",
        "cleanup_missing_primitives_ref",
        "cleanup_handoff_current_ref",
        "storage_artifact_blocker_ref",
    )
    material_matrix_refs_guard_ready = _has_all(
        readiness_source,
        "fn has_material_evidence(value: &str) -> bool",
        "has_material_evidence(&observation.observation.rust_write_evidence_ref)",
        "has_material_evidence( &observation.observation.rust_discover_or_serve_evidence_ref",
        "restore_artifact_summary_ref_shape_ready(&request.backup_export_archive_readiness_ref)",
        "restore_artifact_summary_ref_shape_ready(&request.restore_artifact_readiness_ref)",
        "restore_artifact_summary_ref_shape_ready(",
        "&request.media_generated_image_storage_readiness_ref",
        "restore_artifact_summary_ref_shape_ready(&request.cleanup_missing_primitives_ref)",
        "restore_artifact_summary_ref_shape_ready(&request.cleanup_handoff_current_ref)",
        "restore_artifact_summary_ref_shape_ready(&request.storage_artifact_blocker_ref)",
        "rejects_separator_only_matrix_refs_as_hollow_evidence",
        "rejects_docs_path_readiness_and_blocker_refs_as_matrix_evidence",
    )
    false_handoff_gates_preserved = _has_all(
        readiness_source,
        "old_owner_stop_writing_ready: false",
        "old_python_cleanup_disabled_ready: false",
        "rollback_discoverability_after_real_handoff_ready: false",
        "external_storage_signoff_verdict_ready: false",
        "cleanup_handoff_ready: false",
        "storage_artifact_handoff_ready: false",
        "route_owner_manifest_storage_flip_ready: false",
        "broad_public_api_cutover_ready: false",
        "phase5_decommission_ready: false",
        "python_retirement_ready: false",
    )
    nonclaims_preserved = _has_all(
        readiness_source,
        "Cleanup partial artifact matrix readiness is Rust materialized all-class write/discover evidence only",
        "It does not prove old-owner stop-writing.",
        "It does not prove old Python cleanup disablement.",
        "It does not prove rollback discoverability after real handoff.",
        "It does not prove external storage approval or sign-off.",
        "It does not prove cleanup handoff.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove route-owner manifest storage flip.",
        "It does not prove broad public /api cutover.",
        "It does not prove Phase 5 decommission.",
        "It does not prove Python retirement.",
    )
    probe_ready = _has_all(
        probe_source,
        "cleanup_partial_artifact_matrix_readiness_probe",
        "--bind-matrix",
        "--bind-refs",
        "bound_matrix_and_refs_make_packet_ready_but_keep_handoff_false",
        "compact_probe_json_round_trips_and_preserves_false_gates",
        "cleanup_partial_artifact_matrix_packet_ready",
        "cleanup_handoff_ready",
        "storage_artifact_handoff_ready",
        "python_retirement_ready",
    )
    readiness_ready = (
        required_artifact_classes_complete
        and all_artifact_classes_write_discover_ready
        and artifact_status_identity_guard_ready
        and required_missing_primitives_preserved
        and packet_ready
        and material_matrix_refs_guard_ready
        and false_handoff_gates_preserved
        and nonclaims_preserved
        and probe_ready
    )

    return {
        "cleanup_partial_artifact_matrix_readiness_ready": readiness_ready,
        "required_artifact_classes_complete": required_artifact_classes_complete,
        "all_artifact_classes_write_discover_ready": (
            all_artifact_classes_write_discover_ready
        ),
        "artifact_status_identity_guard_ready": (
            artifact_status_identity_guard_ready
        ),
        "required_missing_primitives_preserved": (
            required_missing_primitives_preserved
        ),
        "cleanup_partial_artifact_matrix_packet_ready": packet_ready,
        "material_matrix_refs_guard_ready": material_matrix_refs_guard_ready,
        "false_handoff_gates_preserved": false_handoff_gates_preserved,
        "nonclaims_preserved": nonclaims_preserved,
        "probe_ready": probe_ready,
        "readiness_ref": display_path(CLEANUP_PARTIAL_ARTIFACT_MATRIX_READINESS_RS),
        "probe_ref": display_path(
            CLEANUP_PARTIAL_ARTIFACT_MATRIX_READINESS_PROBE_RS
        ),
        "old_owner_stop_writing_ready": False,
        "old_python_cleanup_disabled_ready": False,
        "rollback_discoverability_after_real_handoff_ready": False,
        "external_storage_signoff_verdict_ready": False,
        "cleanup_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "broad_public_api_cutover_ready": False,
        "phase5_decommission_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Cleanup partial artifact matrix readiness is Rust all-class "
            "write/discover evidence only; it does not prove old-owner "
            "stop-writing, old cleaner disablement, rollback discoverability after "
            "real handoff, external sign-off, cleanup handoff, storage/artifact "
            "handoff, route-owner manifest storage flip, broad /api, Phase 5, or "
            "Python retirement."
        ),
    }


def generated_image_upload_link_candidate_prep_gates(
    *, media_upload_rs: str, api_shell_app_rs: str, api_shell_lib_rs: str
) -> dict[str, bool]:
    helper_ready = _has_all(
        media_upload_rs,
        "GeneratedImageUploadMessageMediaLinkRequest",
        "GeneratedImageUploadMessageMediaLinkResponseContract",
        "create_generated_image_upload_and_link_message_media",
        "validate_generated_image_upload_message_media_link_request",
        "owner_boundary: \"rust candidate-write below Python-owned generated-image runtime\"",
    )
    rollback_ready = _has_all(
        media_upload_rs,
        "rollback_on_link_failure: true",
        "delete_media_upload(",
        "MessageMediaWithRollbackFailure",
        "rolls back that asset/file if the link fails",
    )
    stop_line_ready = _has_all(
        media_upload_rs,
        "GENERATED_IMAGE_UPLOAD_MESSAGE_MEDIA_LINK_STOP_LINE",
        "Rust candidate-write prep only",
        "does not transfer generated-image runtime ownership",
        "storage/artifact handoff",
        "broad /api cutover",
        "Python retirement",
    )
    route_ready = _has_all(
        api_shell_app_rs,
        '"/_internal/media/generated-image/upload-link"',
        "post(generated_image_upload_link)",
        "create_generated_image_upload_and_link_message_media(",
    )
    export_ready = _has_all(
        api_shell_lib_rs,
        "GeneratedImageUploadMessageMediaLinkRequest",
        "GeneratedImageUploadMessageMediaLinkResponseContract",
        "create_generated_image_upload_and_link_message_media",
        "GENERATED_IMAGE_UPLOAD_MESSAGE_MEDIA_LINK_STOP_LINE",
    )
    rollback_visibility_helper_ready = _has_all(
        media_upload_rs,
        "GeneratedImageRollbackVisibilityPrepareRequest",
        "GeneratedImageRollbackVisibilityPrepareResponseContract",
        "materialize_generated_image_rollback_visibility_prepare",
        "rollback_delete_request: MediaUploadDeleteRequest",
        "rollback_visibility_candidate_ready: true",
        "rust candidate-write rollback prep below Python-owned generated-image runtime",
    )
    rollback_visibility_stop_line_ready = _has_all(
        media_upload_rs,
        "GENERATED_IMAGE_ROLLBACK_VISIBILITY_PREPARE_STOP_LINE",
        "candidate-write evidence prep only",
        "does not prove post-handoff rollback visibility",
        "generated-image runtime ownership",
        "old-owner stop-writing",
        "storage/artifact handoff",
        "broad /api cutover",
        "Python retirement",
    )
    rollback_visibility_route_ready = _has_all(
        api_shell_app_rs,
        '"/_internal/media/generated-image/rollback-visibility/prepare"',
        "post(generated_image_rollback_visibility_prepare)",
        "materialize_generated_image_rollback_visibility_prepare(&request)",
        "router_prepares_internal_generated_image_rollback_visibility_without_db_pool",
    )
    rollback_visibility_export_ready = _has_all(
        api_shell_lib_rs,
        "GeneratedImageRollbackVisibilityPrepareRequest",
        "GeneratedImageRollbackVisibilityPrepareResponseContract",
        "materialize_generated_image_rollback_visibility_prepare",
        "GENERATED_IMAGE_ROLLBACK_VISIBILITY_PREPARE_STOP_LINE",
    )
    return {
        "generated_image_upload_link_helper_ready": helper_ready,
        "generated_image_upload_link_rollback_ready": rollback_ready,
        "generated_image_upload_link_stop_line_ready": stop_line_ready,
        "generated_image_upload_link_route_ready": route_ready,
        "generated_image_upload_link_export_ready": export_ready,
        "generated_image_rollback_visibility_helper_ready": (
            rollback_visibility_helper_ready
        ),
        "generated_image_rollback_visibility_stop_line_ready": (
            rollback_visibility_stop_line_ready
        ),
        "generated_image_rollback_visibility_route_ready": (
            rollback_visibility_route_ready
        ),
        "generated_image_rollback_visibility_export_ready": (
            rollback_visibility_export_ready
        ),
        "generated_image_rollback_visibility_prepare_ready": (
            rollback_visibility_helper_ready
            and rollback_visibility_stop_line_ready
            and rollback_visibility_route_ready
            and rollback_visibility_export_ready
        ),
        "generated_image_upload_link_candidate_prep_ready": (
            helper_ready
            and rollback_ready
            and stop_line_ready
            and route_ready
            and export_ready
            and rollback_visibility_helper_ready
            and rollback_visibility_stop_line_ready
            and rollback_visibility_route_ready
            and rollback_visibility_export_ready
        ),
    }


def build_per_artifact_cleanup_evidence(
    *, media_upload_rs: str, api_shell_app_rs: str, api_shell_lib_rs: str
) -> dict[str, Any]:
    backup_evidence: dict[str, Any] = {
        "artifact_class": "backup_artifact",
        "rust_write_ready": False,
        "rust_discover_or_serve_ready": False,
        "old_owner_stop_writing_ready": False,
        "old_cleanup_path_disabled_ready": False,
        "no_duplicate_deletion_or_orphan_ready": False,
        "artifact_class_cleanup_handoff_ready": False,
        "write_evidence": None,
        "rollback_discover_or_serve_evidence": None,
        "evidence": None,
        "non_claim": (
            "backup-specific disabled-cleanup-window evidence does not prove global "
            "cleanup authority handoff, restore/upload/media cleanup handoff, external "
            "storage sign-off, route-owner manifest storage flip, or Python retirement"
        ),
    }
    if (
        BACKUP_STOP_WRITING_ACCEPTANCE_AUDIT.exists()
        and BACKUP_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT.exists()
    ):
        stop_payload = json.loads(BACKUP_STOP_WRITING_ACCEPTANCE_AUDIT.read_text())
        rollback_payload = json.loads(BACKUP_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT.read_text())
        accepted_scope = stop_payload.get("accepted_scope", {})
        rollback_artifact = rollback_payload.get("accepted_backup_artifact", {})
        same_artifact = (
            accepted_scope.get("job_id") == rollback_artifact.get("job_id")
            and accepted_scope.get("filename") == rollback_artifact.get("filename")
            and accepted_scope.get("size_bytes")
            == rollback_artifact.get("expected_size_bytes")
        )
        rust_write_ready = bool(
            accepted_scope.get("artifact_class") == "backups"
            and stop_payload.get("phase_e_complete") is False
            and stop_payload.get("stop_line", {}).get(
                "phase_e_backup_stop_writing_acceptance_ready"
            )
            is True
        )
        rollback_ready = bool(
            same_artifact
            and rollback_payload.get("stop_line", {}).get(
                "same_accepted_backup_artifact_python_rollback_discoverable"
            )
            is True
            and rollback_payload.get("stop_line", {}).get("phase_e_complete") is False
        )
        backup_evidence.update(
            {
                "rust_write_ready": rust_write_ready,
                "rust_discover_or_serve_ready": rollback_ready,
                "old_owner_stop_writing_ready": rust_write_ready,
                "write_evidence": display_path(BACKUP_STOP_WRITING_ACCEPTANCE_AUDIT),
                "rollback_discover_or_serve_evidence": display_path(
                    BACKUP_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT
                ),
                "job_id": accepted_scope.get("job_id"),
                "filename": accepted_scope.get("filename"),
                "size_bytes": accepted_scope.get("size_bytes"),
            }
        )
    if BACKUP_CLEANUP_DISABLED_WINDOW_AUDIT.exists():
        payload = json.loads(BACKUP_CLEANUP_DISABLED_WINDOW_AUDIT.read_text())
        stop_line = payload.get("stop_line", {})
        accepted = payload.get("accepted_backup_artifact", {})
        old_cleanup_path_disabled_ready = bool(
            stop_line.get("old_cleanup_disabled_after_backup_owner_transfer")
            is True
            and stop_line.get(
                "no_duplicate_deletion_or_orphaned_metadata_after_cleanup_window"
            )
            is True
            and stop_line.get("external_storage_signoff_for_backup_transfer")
            is False
            and stop_line.get("phase_e_complete") is False
        )
        backup_evidence.update(
            {
                "old_cleanup_path_disabled_ready": old_cleanup_path_disabled_ready,
                "no_duplicate_deletion_or_orphan_ready": old_cleanup_path_disabled_ready,
                "evidence": display_path(BACKUP_CLEANUP_DISABLED_WINDOW_AUDIT),
                "job_id": accepted.get("job_id"),
                "filename": accepted.get("filename"),
            }
        )
    backup_evidence["artifact_class_cleanup_handoff_ready"] = bool(
        backup_evidence["rust_write_ready"]
        and backup_evidence["rust_discover_or_serve_ready"]
        and backup_evidence["old_owner_stop_writing_ready"]
        and backup_evidence["old_cleanup_path_disabled_ready"]
        and backup_evidence["no_duplicate_deletion_or_orphan_ready"]
    )

    export_evidence: dict[str, Any] = {
        "artifact_class": "export_artifact",
        "rust_write_ready": False,
        "rust_discover_or_serve_ready": False,
        "old_owner_stop_writing_ready": False,
        "old_cleanup_path_disabled_ready": False,
        "cleanup_disabled_candidate_ready": False,
        "no_duplicate_deletion_or_orphan_ready": False,
        "artifact_class_cleanup_handoff_ready": False,
        "write_evidence": None,
        "rollback_discover_or_serve_evidence": None,
        "cleanup_candidate_evidence": None,
        "evidence": None,
        "non_claim": (
            "fresh export cleanup-disabled candidate evidence does not prove the "
            "published accepted export artifact cleanup path, Python old-owner "
            "stop-writing, global cleanup authority handoff, external storage sign-off, "
            "route-owner manifest storage flip, or Python retirement"
        ),
    }
    if (
        EXPORT_STOP_WRITING_ACCEPTANCE_AUDIT.exists()
        and EXPORT_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT.exists()
    ):
        stop_payload = json.loads(EXPORT_STOP_WRITING_ACCEPTANCE_AUDIT.read_text())
        rollback_payload = json.loads(EXPORT_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT.read_text())
        accepted_scope = stop_payload.get("accepted_scope", {})
        rollback_artifact = rollback_payload.get("accepted_export_artifact", {})
        same_artifact = (
            accepted_scope.get("job_id") == rollback_artifact.get("job_id")
            and accepted_scope.get("filename") == rollback_artifact.get("filename")
            and accepted_scope.get("size_bytes")
            == rollback_artifact.get("expected_size_bytes")
        )
        rust_write_ready = bool(
            accepted_scope.get("artifact_class") == "exports"
            and stop_payload.get("phase_e_complete") is False
            and stop_payload.get("stop_line", {}).get(
                "phase_e_export_stop_writing_acceptance_ready"
            )
            is True
        )
        rollback_ready = bool(
            same_artifact
            and rollback_payload.get("stop_line", {}).get(
                "same_accepted_export_artifact_python_rollback_discoverable"
            )
            is True
            and rollback_payload.get("stop_line", {}).get("phase_e_complete") is False
        )
        export_evidence.update(
            {
                "rust_write_ready": rust_write_ready,
                "rust_discover_or_serve_ready": rollback_ready,
                "old_owner_stop_writing_ready": rust_write_ready,
                "write_evidence": display_path(EXPORT_STOP_WRITING_ACCEPTANCE_AUDIT),
                "rollback_discover_or_serve_evidence": display_path(
                    EXPORT_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT
                ),
                "job_id": accepted_scope.get("job_id"),
                "filename": accepted_scope.get("filename"),
                "size_bytes": accepted_scope.get("size_bytes"),
            }
        )
    if EXPORT_CLEANUP_DISABLED_WINDOW_FRESH_CANDIDATE.exists():
        payload = json.loads(EXPORT_CLEANUP_DISABLED_WINDOW_FRESH_CANDIDATE.read_text())
        stop_line = payload.get("stop_line", {})
        accepted = payload.get("accepted_export_artifact", {})
        candidate_ready = bool(
            stop_line.get("fresh_local_export_cleanup_disabled_window_candidate_ready")
            is True
            and stop_line.get("published_export_stop_writing_acceptance_ready")
            is False
            and stop_line.get("same_accepted_export_cleanup_disabled_window_ready")
            is False
            and stop_line.get("export_artifact_cleanup_path_packet_ready") is False
            and stop_line.get("phase_e_complete") is False
        )
        export_evidence.update(
            {
                "old_cleanup_path_disabled_ready": False,
                "cleanup_disabled_candidate_ready": candidate_ready,
                "evidence": display_path(EXPORT_CLEANUP_DISABLED_WINDOW_FRESH_CANDIDATE),
                "cleanup_candidate_evidence": display_path(
                    EXPORT_CLEANUP_DISABLED_WINDOW_FRESH_CANDIDATE
                ),
                "cleanup_candidate_job_id": accepted.get("job_id"),
                "cleanup_candidate_filename": accepted.get("filename"),
                "candidate_only": True,
            }
        )

    restore_audit_source = (
        RESTORE_NO_DUAL_CONSUMER_AUDIT.read_text()
        if RESTORE_NO_DUAL_CONSUMER_AUDIT.exists()
        else ""
    )
    restore_handoff_source = (
        RESTORE_HANDOFF_EVIDENCE_AUDIT.read_text()
        if RESTORE_HANDOFF_EVIDENCE_AUDIT.exists()
        else ""
    )
    restore_evidence: dict[str, Any] = {
        "artifact_class": "restore_artifact",
        "rust_write_ready": False,
        "rust_discover_or_serve_ready": False,
        "old_owner_stop_writing_ready": False,
        "restore_no_dual_consumer_guard_ready": (
            "restore_no_dual_consumer_truth_ready" in restore_audit_source
        ),
        "python_old_restore_consumer_shutdown_guard_ready": (
            "python_old_restore_consumer_shutdown_guard_ready" in restore_audit_source
            and "python_old_restore_consumer_shutdown_proof_ready" in restore_audit_source
        ),
        "restore_handoff_evidence_packet_ready": (
            "restore_handoff_evidence_truth_ready" in restore_handoff_source
            and "restore_handoff_evidence_packet_ready" in restore_handoff_source
            and "restore_runtime_handoff_ready" in restore_handoff_source
        ),
        "python_old_restore_consumer_shutdown_proof_ready": False,
        "old_cleanup_path_disabled_ready": False,
        "no_duplicate_deletion_or_orphan_ready": False,
        "artifact_class_cleanup_handoff_ready": False,
        "evidence": display_path(RESTORE_NO_DUAL_CONSUMER_AUDIT)
        if RESTORE_NO_DUAL_CONSUMER_AUDIT.exists()
        else None,
        "handoff_evidence": display_path(RESTORE_HANDOFF_EVIDENCE_AUDIT)
        if RESTORE_HANDOFF_EVIDENCE_AUDIT.exists()
        else None,
        "non_claim": (
            "restore no-dual-consumer guard evidence proves only that restore owner "
            "promotion has an explicit future queue-drain/old-consumer boundary and "
            "unit-level old-consumer shutdown guard; restore handoff evidence "
            "proof-gate is packet-only and does not prove live restore Python "
            "old-consumer shutdown proof, restore Python stop-writing, "
            "restore/import closeout handoff, old cleanup path disablement, rollback "
            "discoverability after real handoff, storage/artifact ownership handoff, "
            "or Python retirement"
        ),
        "required_next_evidence": [
            "restore_executor_live_handoff_evidence",
            "python_old_restore_consumer_shutdown_proof",
            "queue_drain_no_dual_consumer_observation",
            "rollback_after_rust_restore_effects",
            "external_storage_signoff_verdict",
            "route_owner_manifest_storage_flip",
        ],
    }
    generated_image_prep = generated_image_upload_link_candidate_prep_gates(
        media_upload_rs=media_upload_rs,
        api_shell_app_rs=api_shell_app_rs,
        api_shell_lib_rs=api_shell_lib_rs,
    )
    generated_image_prep_ready = generated_image_prep[
        "generated_image_upload_link_candidate_prep_ready"
    ]
    upload_media_generated_image_evidence: dict[str, Any] = {
        "artifact_class": "upload_media_generated_image",
        "rust_write_ready": False,
        "rust_discover_or_serve_ready": False,
        "old_owner_stop_writing_ready": False,
        "old_cleanup_path_disabled_ready": False,
        "no_duplicate_deletion_or_orphan_ready": False,
        "artifact_class_cleanup_handoff_ready": False,
        "candidate_rust_upload_link_prep_ready": generated_image_prep_ready,
        "candidate_rust_upload_link_helper_ready": generated_image_prep[
            "generated_image_upload_link_helper_ready"
        ],
        "candidate_rust_upload_link_rollback_ready": generated_image_prep[
            "generated_image_upload_link_rollback_ready"
        ],
        "candidate_rust_upload_link_stop_line_ready": generated_image_prep[
            "generated_image_upload_link_stop_line_ready"
        ],
        "candidate_rust_upload_link_route_ready": generated_image_prep[
            "generated_image_upload_link_route_ready"
        ],
        "candidate_rust_upload_link_export_ready": generated_image_prep[
            "generated_image_upload_link_export_ready"
        ],
        "candidate_rust_rollback_visibility_prepare_ready": generated_image_prep[
            "generated_image_rollback_visibility_prepare_ready"
        ],
        "candidate_rust_rollback_visibility_prepare_helper_ready": generated_image_prep[
            "generated_image_rollback_visibility_helper_ready"
        ],
        "candidate_rust_rollback_visibility_prepare_stop_line_ready": generated_image_prep[
            "generated_image_rollback_visibility_stop_line_ready"
        ],
        "candidate_rust_rollback_visibility_prepare_route_ready": generated_image_prep[
            "generated_image_rollback_visibility_route_ready"
        ],
        "candidate_rust_rollback_visibility_prepare_export_ready": generated_image_prep[
            "generated_image_rollback_visibility_export_ready"
        ],
        "candidate_rust_upload_link_evidence": display_path(API_SHELL_MEDIA_UPLOAD_RS)
        if generated_image_prep_ready
        else None,
        "candidate_rust_upload_link_route_evidence": display_path(API_SHELL_APP_RS)
        if generated_image_prep["generated_image_upload_link_route_ready"]
        else None,
        "candidate_rust_upload_link_export_evidence": display_path(API_SHELL_LIB_RS)
        if generated_image_prep["generated_image_upload_link_export_ready"]
        else None,
        "candidate_rust_rollback_visibility_prepare_evidence": display_path(
            API_SHELL_MEDIA_UPLOAD_RS
        )
        if generated_image_prep["generated_image_rollback_visibility_prepare_ready"]
        else None,
        "candidate_rust_rollback_visibility_prepare_route_evidence": display_path(
            API_SHELL_APP_RS
        )
        if generated_image_prep["generated_image_rollback_visibility_route_ready"]
        else None,
        "candidate_rust_rollback_visibility_prepare_export_evidence": display_path(
            API_SHELL_LIB_RS
        )
        if generated_image_prep["generated_image_rollback_visibility_export_ready"]
        else None,
        "evidence": display_path(API_SHELL_MEDIA_UPLOAD_RS)
        if generated_image_prep_ready
        else None,
        "non_claim": (
            "generated-image upload/link candidate prep can create a Rust upload "
            "composite, link MessageMedia, and roll back the just-created asset/file "
            "below route-family ownership, and rollback visibility prepare can "
            "materialize the just-created asset/file delete request, but it does "
            "not prove Rust artifact owner-write, public file-serving handoff, "
            "Python stop-writing, old-cleaner disablement, post-handoff rollback "
            "discoverability, or Python retirement"
        ),
        "required_next_evidence": [
            "rust_upload_media_generated_image_owner_write_evidence",
            "rust_upload_media_generated_image_discover_or_serve_evidence",
            "python_media_old_owner_stop_writing_proof",
            "old_cleanup_path_disabled_evidence",
            "no_duplicate_deletion_or_orphan_evidence",
            "rollback_after_rust_media_artifacts",
        ],
    }

    return {
        "backup_artifact": backup_evidence,
        "export_artifact": export_evidence,
        "restore_artifact": restore_evidence,
        "upload_media_generated_image": upload_media_generated_image_evidence,
        "global_cleanup_authority": {
            "old_cleanup_path_disabled_ready": False,
            "reason": (
                "global cleanup authority remains blocked because the restore "
                "no-dual-consumer guard is guard-only while restore owner-write, "
                "restore old-owner shutdown, upload/media, cleanup owner switch, "
                "rollback discoverability after a real handoff, external sign-off, "
                "and route-owner manifest storage flip remain missing"
            ),
        },
    }


def required_cleanup_handoff_summary_fields() -> list[str]:
    return [
        "artifact_class_evidence",
        "old_cleanup_path_disabled_observations",
        "rollback_discoverability_after_real_handoff_ref",
        "external_storage_signoff_verdict_ref",
        "route_owner_manifest_storage_flip_ref",
        "storage_migration_adr_approval_ref",
        "non_claims",
        "stop_line",
    ]


def _artifact_cleanup_status_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("rust_write_ready") is True
        and status.get("rust_discover_or_serve_ready") is True
        and status.get("old_owner_stop_writing_ready") is True
        and status.get("old_cleanup_path_disabled_ready") is True
        and status.get("no_duplicate_deletion_or_orphan_ready") is True
        and status.get("artifact_class_cleanup_handoff_ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def cleanup_handoff_summary_gates(
    cleanup_handoff_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not cleanup_handoff_summary:
        return {
            "cleanup_handoff_evidence_summary_ready": False,
            "all_artifact_classes_cleanup_handoff_ready": False,
            "old_cleanup_path_disabled_observations_ready": False,
            "rollback_discoverability_after_real_handoff_ready": False,
            "external_storage_signoff_verdict_ready": False,
            "route_owner_manifest_storage_flip_ready": False,
            "storage_migration_adr_approval_ready": False,
            "cleanup_handoff_nonclaims_preserved": False,
        }

    artifact_class_evidence = cleanup_handoff_summary.get("artifact_class_evidence", {})
    stop_line = cleanup_handoff_summary.get("stop_line", {})
    non_claims = " ".join(cleanup_handoff_summary.get("non_claims", []))
    all_artifacts_ready = (
        isinstance(artifact_class_evidence, dict)
        and all(
            _artifact_cleanup_status_ready(artifact_class_evidence.get(domain))
            for domain in ARTIFACT_DOMAIN_ORDER
        )
    )
    old_cleanup_ready = (
        isinstance(
            cleanup_handoff_summary.get("old_cleanup_path_disabled_observations"), list
        )
        and len(cleanup_handoff_summary.get("old_cleanup_path_disabled_observations", []))
        >= len(ARTIFACT_DOMAIN_ORDER)
        and stop_line.get("old_cleanup_path_disabled_ready") is True
    )
    rollback_ready = (
        isinstance(
            cleanup_handoff_summary.get(
                "rollback_discoverability_after_real_handoff_ref"
            ),
            str,
        )
        and bool(
            cleanup_handoff_summary.get(
                "rollback_discoverability_after_real_handoff_ref"
            )
        )
        and stop_line.get("rollback_discoverability_after_real_handoff_ready") is True
    )
    signoff_ready = (
        isinstance(cleanup_handoff_summary.get("external_storage_signoff_verdict_ref"), str)
        and bool(cleanup_handoff_summary.get("external_storage_signoff_verdict_ref"))
        and stop_line.get("external_storage_signoff_verdict_ready") is True
    )
    manifest_ready = (
        isinstance(cleanup_handoff_summary.get("route_owner_manifest_storage_flip_ref"), str)
        and bool(cleanup_handoff_summary.get("route_owner_manifest_storage_flip_ref"))
        and _artifact_summary_ref_ready(
            cleanup_handoff_summary.get("route_owner_manifest_storage_flip_ref")
        )
        and stop_line.get("route_owner_manifest_storage_flip_ready") is True
    )
    adr_ready = (
        isinstance(cleanup_handoff_summary.get("storage_migration_adr_approval_ref"), str)
        and bool(cleanup_handoff_summary.get("storage_migration_adr_approval_ref"))
        and stop_line.get("storage_migration_adr_approval_ready") is True
    )
    nonclaims_preserved = (
        "It does not prove broad public /api cutover." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    summary_ready = (
        all(
            field in cleanup_handoff_summary
            for field in required_cleanup_handoff_summary_fields()
        )
        and all_artifacts_ready
        and old_cleanup_ready
        and rollback_ready
        and signoff_ready
        and manifest_ready
        and adr_ready
        and stop_line.get("cleanup_handoff_evidence_ready") is True
        and nonclaims_preserved
    )
    return {
        "cleanup_handoff_evidence_summary_ready": summary_ready,
        "all_artifact_classes_cleanup_handoff_ready": all_artifacts_ready,
        "old_cleanup_path_disabled_observations_ready": old_cleanup_ready,
        "rollback_discoverability_after_real_handoff_ready": rollback_ready,
        "external_storage_signoff_verdict_ready": signoff_ready,
        "route_owner_manifest_storage_flip_ready": manifest_ready,
        "storage_migration_adr_approval_ready": adr_ready,
        "cleanup_handoff_nonclaims_preserved": nonclaims_preserved,
    }


def export_cleanup_disabled_window_current_summary_gates(
    export_cleanup_disabled_window_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not export_cleanup_disabled_window_summary:
        return {
            "export_cleanup_disabled_window_current_summary_ready": False,
            "fresh_candidate_ready": False,
            "published_acceptance_boundary_preserved": False,
            "packet_nonclaims_preserved": False,
        }

    stop_line = export_cleanup_disabled_window_summary.get("stop_line", {})
    checks = export_cleanup_disabled_window_summary.get("checks", {})
    accepted_export_artifact = export_cleanup_disabled_window_summary.get(
        "accepted_export_artifact", {}
    )
    non_claims = " ".join(export_cleanup_disabled_window_summary.get("non_claims", []))
    conclusion = export_cleanup_disabled_window_summary.get("conclusion", "")
    fresh_candidate_ready = (
        isinstance(stop_line, dict)
        and stop_line.get("fresh_local_export_cleanup_disabled_window_candidate_ready")
        is True
        and isinstance(checks, dict)
        and bool(checks)
        and all(checks.values())
        and isinstance(accepted_export_artifact, dict)
        and isinstance(accepted_export_artifact.get("job_id"), str)
        and bool(accepted_export_artifact.get("job_id"))
        and isinstance(accepted_export_artifact.get("filename"), str)
        and bool(accepted_export_artifact.get("filename"))
        and isinstance(accepted_export_artifact.get("expected_size_bytes"), int)
        and not isinstance(accepted_export_artifact.get("expected_size_bytes"), bool)
        and accepted_export_artifact.get("expected_size_bytes") > 0
    )
    published_acceptance_boundary_preserved = (
        isinstance(stop_line, dict)
        and stop_line.get("published_export_stop_writing_acceptance_ready") is False
        and stop_line.get("same_accepted_export_cleanup_disabled_window_ready") is False
        and stop_line.get("export_artifact_cleanup_path_packet_ready") is False
        and stop_line.get("cleanup_handoff_evaluator_packet_ready") is False
        and stop_line.get("phase_e_complete") is False
        and stop_line.get("python_retirement") is False
    )
    packet_nonclaims_preserved = (
        "not the published accepted export artifact cleanup-disabled-window proof"
        in non_claims
        and "not Python old-owner stop-writing proof" in non_claims
        and "not global cleanup-handoff readiness" in non_claims
        and isinstance(conclusion, str)
        and "candidate evidence for the export cleanup-disabled path only" in conclusion
        and "must not mark" in conclusion
    )
    current_ready = (
        fresh_candidate_ready
        and published_acceptance_boundary_preserved
        and packet_nonclaims_preserved
    )
    return {
        "export_cleanup_disabled_window_current_summary_ready": current_ready,
        "fresh_candidate_ready": fresh_candidate_ready,
        "published_acceptance_boundary_preserved": (
            published_acceptance_boundary_preserved
        ),
        "packet_nonclaims_preserved": packet_nonclaims_preserved,
    }


def _evidence_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def _cleanup_confinement_ready(status: Any) -> bool:
    if not _evidence_ref_ready(status):
        return False
    if not isinstance(status, dict):
        return False
    return (
        status.get("unscoped_candidate_preserved") is True
        and status.get("unscoped_missing_owner_scope_skip") is True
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


def media_current_summary_gates(media_summary: dict[str, Any] | None) -> dict[str, bool]:
    if not media_summary:
        return {
            "media_current_ready": False,
            "metadata_list_exception_ready": False,
            "candidate_write_helper_boundary_ready": False,
            "route_family_storage_boundary_ready": False,
            "media_dependency_chain_ready": False,
            "media_nonclaims_preserved": False,
        }

    metadata_list_ready = _evidence_ref_ready(
        media_summary.get("metadata_list_exception")
    )
    helper_boundary_ready = _evidence_ref_ready(
        media_summary.get("candidate_write_helper_boundary")
    )
    storage_boundary_ready = _evidence_ref_ready(
        media_summary.get("route_family_storage_boundary")
    )
    stop_line = media_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("media_owner_truth_ready") is True
        and stop_line.get("broad_api_default_unchanged") is True
        and stop_line.get("route_family_cutover_blocked") is True
        and stop_line.get("storage_artifact_handoff_blocked") is True
    )
    non_claims = " ".join(media_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove image job runtime ownership handoff." in non_claims
        and "It does not prove generated-image MediaAsset / MessageMedia ownership handoff."
        in non_claims
        and "It does not prove media upload/delete/file-serving ownership handoff."
        in non_claims
        and "It does not prove route-family-complete public media cutover."
        in non_claims
        and "It does not prove Phase 5 decommission." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        metadata_list_ready
        and helper_boundary_ready
        and storage_boundary_ready
        and dependency_ready
        and nonclaims_preserved
    )
    return {
        "media_current_ready": current_ready,
        "metadata_list_exception_ready": metadata_list_ready,
        "candidate_write_helper_boundary_ready": helper_boundary_ready,
        "route_family_storage_boundary_ready": storage_boundary_ready,
        "media_dependency_chain_ready": dependency_ready,
        "media_nonclaims_preserved": nonclaims_preserved,
    }


def cleanup_authority_current_summary_gates(
    cleanup_authority_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not cleanup_authority_summary:
        return {
            "cleanup_authority_current_ready": False,
            "old_python_cleaner_disabled_ready": False,
            "rust_cleanup_execution_ready": False,
            "path_and_same_user_confinement_ready": False,
            "rollback_discoverability_ready": False,
            "cleanup_authority_dependency_chain_ready": False,
            "cleanup_authority_nonclaims_preserved": False,
        }

    old_cleaner_ready = _evidence_ref_ready(
        cleanup_authority_summary.get("old_python_cleaner_disabled")
    )
    rust_execution_ready = _evidence_ref_ready(
        cleanup_authority_summary.get("rust_cleanup_execution")
    )
    confinement_ready = _cleanup_confinement_ready(
        cleanup_authority_summary.get("path_and_same_user_confinement")
    )
    rollback_ready = _evidence_ref_ready(
        cleanup_authority_summary.get("rollback_discoverability")
    )
    stop_line = cleanup_authority_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("cleanup_authority_truth_ready") is True
        and stop_line.get("storage_compatibility_current_ready") is True
        and stop_line.get("storage_approval_current_ready") is True
        and stop_line.get("route_owner_manifest_storage_flip_ready") is True
    )
    non_claims = " ".join(cleanup_authority_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove broad public /api cutover." in non_claims
        and "It does not prove storage/artifact ownership handoff by itself."
        in non_claims
        and "It does not prove Phase 5 decommission." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        old_cleaner_ready
        and rust_execution_ready
        and confinement_ready
        and rollback_ready
        and dependency_ready
        and nonclaims_preserved
    )
    return {
        "cleanup_authority_current_ready": current_ready,
        "old_python_cleaner_disabled_ready": old_cleaner_ready,
        "rust_cleanup_execution_ready": rust_execution_ready,
        "path_and_same_user_confinement_ready": confinement_ready,
        "rollback_discoverability_ready": rollback_ready,
        "cleanup_authority_dependency_chain_ready": dependency_ready,
        "cleanup_authority_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    storage_migration_adr: str,
    storage_mixed_drill: str,
    live_field_evidence: str,
    route_owner_approval_packet: str,
    route_owner_manifest: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    tmp_drill_helper: str,
    verification_evidence: str,
    cleanup_handoff_evidence_rs: str,
    cleanup_missing_primitives_readiness_rs: str,
    cleanup_missing_primitives_readiness_probe_rs: str,
    cleanup_partial_artifact_matrix_readiness_rs: str,
    cleanup_partial_artifact_matrix_readiness_probe_rs: str,
    cleanup_quarantine_rollback_drill_evidence_rs: str,
    api_shell_app_rs: str,
    api_shell_lib_rs: str,
    api_shell_candidate_write_rs: str,
    api_shell_media_upload_rs: str,
    rust_candidate_write_py: str,
    cleanup_handoff_summary: dict[str, Any] | None = None,
    export_cleanup_disabled_window_summary: dict[str, Any] | None = None,
    restore_handoff_summary: dict[str, Any] | None = None,
    media_summary: dict[str, Any] | None = None,
    cleanup_authority_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    storage_adr = audit_storage_migration_adr(storage_migration_adr)
    mixed_drill = audit_storage_mixed_drill(storage_mixed_drill)
    live_evidence = audit_live_field_evidence(live_field_evidence)
    approval_packet = audit_approval_packet(route_owner_approval_packet)
    route_owner = audit_route_owner_manifest(route_owner_manifest)
    phase5 = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    tmp_drill = audit_tmp_drill_helper(tmp_drill_helper)
    verification = audit_verification_evidence(verification_evidence)
    cleanup_evidence_gate = audit_cleanup_handoff_evidence_gate(
        cleanup_handoff_evidence_rs=cleanup_handoff_evidence_rs,
        api_shell_app_rs=api_shell_app_rs,
        api_shell_lib_rs=api_shell_lib_rs,
        api_shell_candidate_write_rs=api_shell_candidate_write_rs,
        rust_candidate_write_py=rust_candidate_write_py,
    )
    cleanup_missing_primitives_readiness_probe = (
        cleanup_missing_primitives_readiness_probe_gates(
            cleanup_missing_primitives_readiness_rs=(
                cleanup_missing_primitives_readiness_rs
            ),
            cleanup_missing_primitives_readiness_probe_rs=(
                cleanup_missing_primitives_readiness_probe_rs
            ),
        )
    )
    cleanup_quarantine_rollback_drill_evidence = (
        cleanup_quarantine_rollback_drill_evidence_gates(
            cleanup_quarantine_rollback_drill_evidence_rs=(
                cleanup_quarantine_rollback_drill_evidence_rs
            ),
            cleanup_missing_primitives_readiness_rs=(
                cleanup_missing_primitives_readiness_rs
            ),
            api_shell_app_rs=api_shell_app_rs,
        )
    )
    cleanup_partial_artifact_matrix_readiness = (
        cleanup_partial_artifact_matrix_readiness_gates(
            cleanup_partial_artifact_matrix_readiness_rs=(
                cleanup_partial_artifact_matrix_readiness_rs
            ),
            cleanup_partial_artifact_matrix_readiness_probe_rs=(
                cleanup_partial_artifact_matrix_readiness_probe_rs
            ),
        )
    )

    stop_line = {
        "storage_migration_adr_ready": all(storage_adr.values()),
        "storage_mixed_drill_ready": all(mixed_drill.values()),
        "live_field_evidence_ready": all(live_evidence.values()),
        "route_owner_approval_packet_ready": all(approval_packet.values()),
        "route_owner_manifest_ready": all(route_owner.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "backend_rust_readme_ready": all(readme.values()),
        "tmp_drill_helper_ready": all(tmp_drill.values()),
        "verification_evidence_ready": all(verification.values()),
        "cleanup_handoff_evidence_gate_ready": all(cleanup_evidence_gate.values()),
        "cleanup_missing_primitives_readiness_probe_ready": (
            cleanup_missing_primitives_readiness_probe[
                "cleanup_missing_primitives_readiness_probe_ready"
            ]
        ),
        "cleanup_quarantine_rollback_drill_evidence_ready": (
            cleanup_quarantine_rollback_drill_evidence[
                "cleanup_quarantine_rollback_drill_evidence_ready"
            ]
        ),
        "cleanup_partial_artifact_matrix_readiness_ready": (
            cleanup_partial_artifact_matrix_readiness[
                "cleanup_partial_artifact_matrix_readiness_ready"
            ]
        ),
    }
    stop_line["cleanup_handoff_missing_primitives_ready"] = all(stop_line.values())

    missing_primitives = build_missing_primitives()
    per_artifact_cleanup_evidence = build_per_artifact_cleanup_evidence(
        media_upload_rs=api_shell_media_upload_rs,
        api_shell_app_rs=api_shell_app_rs,
        api_shell_lib_rs=api_shell_lib_rs,
    )
    cleanup_handoff_current_summary = cleanup_handoff_summary_gates(
        cleanup_handoff_summary
    )
    export_cleanup_disabled_window_current_summary = (
        export_cleanup_disabled_window_current_summary_gates(
            export_cleanup_disabled_window_summary
        )
    )
    restore_handoff_current_summary = restore_handoff_current_summary_gates(
        restore_handoff_summary
    )
    media_current_summary = media_current_summary_gates(media_summary)
    cleanup_authority_current_summary = cleanup_authority_current_summary_gates(
        cleanup_authority_summary
    )
    ready_now_next_steps = build_ready_now_next_steps()
    proof_runner_supported = cleanup_handoff_current_summary[
        "cleanup_handoff_evidence_summary_ready"
    ]
    if proof_runner_supported:
        missing_primitives = [
            {
                **item,
                "status": "satisfied_by_cleanup_handoff_current_summary",
                "current_repo_truth": (
                    "Satisfied by .omx/artifacts/cleanup-handoff-current/summary.json; "
                    "this closes cleanup-handoff evidence only and does not prove broad "
                    "/api cutover or Python retirement."
                ),
            }
            for item in missing_primitives
        ]

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "cleanup_handoff_missing_primitives_ready" and not ok
    ]
    if proof_runner_supported:
        conclusion = (
            "Cleanup-handoff current summary satisfies the previously missing cleanup "
            "primitives, while still preserving non-claims for broad /api cutover and "
            "Python retirement."
        )
    elif stop_line["cleanup_handoff_missing_primitives_ready"]:
        conclusion = (
            "Cleanup-handoff proof runner is not truthfully supported yet. Repo truth keeps "
            "the exact missing primitives explicit: new owner writes every artifact class, "
            "old owner stops creating new artifacts, old cleanup path disablement, real "
            "rollback discoverability after handoff, and external storage sign-off. "
            "Cleanup partial artifact matrix readiness is represented only as Rust "
            "all-class write/discover evidence below old-owner stop-writing, old "
            "cleaner disablement, cleanup handoff, storage/artifact handoff, broad "
            "/api, Phase 5, and Python retirement."
        )
    else:
        conclusion = (
            "Cleanup-handoff missing-primitives truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "storage_migration_adr": display_path(STORAGE_MIGRATION_ADR),
            "storage_mixed_drill": display_path(STORAGE_MIXED_DRILL),
            "live_field_evidence": display_path(LIVE_FIELD_EVIDENCE),
            "route_owner_approval_packet": display_path(ROUTE_OWNER_APPROVAL_PACKET),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "tmp_drill_helper": display_path(TMP_DRILL_HELPER),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "cleanup_handoff_evidence_rs": display_path(CLEANUP_HANDOFF_EVIDENCE_RS),
            "cleanup_missing_primitives_readiness_rs": display_path(
                CLEANUP_MISSING_PRIMITIVES_READINESS_RS
            ),
            "cleanup_missing_primitives_readiness_probe_rs": display_path(
                CLEANUP_MISSING_PRIMITIVES_READINESS_PROBE_RS
            ),
            "cleanup_partial_artifact_matrix_readiness_rs": display_path(
                CLEANUP_PARTIAL_ARTIFACT_MATRIX_READINESS_RS
            ),
            "cleanup_partial_artifact_matrix_readiness_probe_rs": display_path(
                CLEANUP_PARTIAL_ARTIFACT_MATRIX_READINESS_PROBE_RS
            ),
            "cleanup_quarantine_rollback_drill_evidence_rs": display_path(
                CLEANUP_QUARANTINE_ROLLBACK_DRILL_EVIDENCE_RS
            ),
            "api_shell_app_rs": display_path(API_SHELL_APP_RS),
            "api_shell_lib_rs": display_path(API_SHELL_LIB_RS),
            "api_shell_candidate_write_rs": display_path(API_SHELL_CANDIDATE_WRITE_RS),
            "api_shell_media_upload_rs": display_path(API_SHELL_MEDIA_UPLOAD_RS),
            "rust_candidate_write_py": display_path(RUST_CANDIDATE_WRITE_PY),
            "backup_cleanup_disabled_window_audit": display_path(
                BACKUP_CLEANUP_DISABLED_WINDOW_AUDIT
            ),
            "backup_stop_writing_acceptance_audit": display_path(
                BACKUP_STOP_WRITING_ACCEPTANCE_AUDIT
            ),
            "backup_same_artifact_python_rollback_audit": display_path(
                BACKUP_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT
            ),
            "export_stop_writing_acceptance_audit": display_path(
                EXPORT_STOP_WRITING_ACCEPTANCE_AUDIT
            ),
            "export_same_artifact_python_rollback_audit": display_path(
                EXPORT_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT
            ),
            "export_cleanup_disabled_window_fresh_candidate": display_path(
                EXPORT_CLEANUP_DISABLED_WINDOW_FRESH_CANDIDATE
            ),
            "export_cleanup_disabled_window_current_summary": display_path(
                EXPORT_CLEANUP_DISABLED_WINDOW_CURRENT_SUMMARY
            ),
            "restore_no_dual_consumer_audit": display_path(
                RESTORE_NO_DUAL_CONSUMER_AUDIT
            ),
            "restore_handoff_evidence_audit": display_path(
                RESTORE_HANDOFF_EVIDENCE_AUDIT
            ),
            "restore_handoff_current_summary": display_path(
                RESTORE_HANDOFF_CURRENT_SUMMARY
            ),
            "media_current_summary": display_path(MEDIA_CURRENT_SUMMARY),
            "cleanup_authority_current_summary": display_path(
                CLEANUP_AUTHORITY_CURRENT_SUMMARY
            ),
            "cleanup_handoff_current_summary": display_path(
                CLEANUP_HANDOFF_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "storage_migration_adr": storage_adr,
            "storage_mixed_drill": mixed_drill,
            "live_field_evidence": live_evidence,
            "route_owner_approval_packet": approval_packet,
            "route_owner_manifest": route_owner,
            "phase5_blockers": phase5,
            "backend_rust_readme": readme,
            "tmp_drill_helper": tmp_drill,
            "verification_evidence": verification,
            "cleanup_handoff_evidence_gate": cleanup_evidence_gate,
            "cleanup_missing_primitives_readiness_probe": (
                cleanup_missing_primitives_readiness_probe
            ),
            "cleanup_quarantine_rollback_drill_evidence": (
                cleanup_quarantine_rollback_drill_evidence
            ),
            "cleanup_partial_artifact_matrix_readiness": (
                cleanup_partial_artifact_matrix_readiness
            ),
            "cleanup_handoff_current_summary": cleanup_handoff_current_summary,
            "export_cleanup_disabled_window_current_summary": (
                export_cleanup_disabled_window_current_summary
            ),
            "restore_handoff_current_summary": restore_handoff_current_summary,
            "media_current_summary": media_current_summary,
            "cleanup_authority_current_summary": cleanup_authority_current_summary,
        },
        "stop_line": stop_line,
        "proof_runner_supported": proof_runner_supported,
        "cleanup_missing_primitives_readiness_probe": (
            cleanup_missing_primitives_readiness_probe
        ),
        "cleanup_quarantine_rollback_drill_evidence": (
            cleanup_quarantine_rollback_drill_evidence
        ),
        "cleanup_partial_artifact_matrix_readiness": (
            cleanup_partial_artifact_matrix_readiness
        ),
        "cleanup_handoff_current_summary": cleanup_handoff_current_summary,
        "export_cleanup_disabled_window_current_summary": (
            export_cleanup_disabled_window_current_summary
        ),
        "restore_handoff_current_summary": restore_handoff_current_summary,
        "media_current_summary": media_current_summary,
        "cleanup_authority_current_summary": cleanup_authority_current_summary,
        "missing_primitives": missing_primitives,
        "per_artifact_cleanup_evidence": per_artifact_cleanup_evidence,
        "ready_now_next_steps": ready_now_next_steps,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether cleanup-handoff proof remains unsupported and whether the repo "
            "still records the exact missing primitives truthfully."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        storage_migration_adr=_read(STORAGE_MIGRATION_ADR),
        storage_mixed_drill=_read(STORAGE_MIXED_DRILL),
        live_field_evidence=_read(LIVE_FIELD_EVIDENCE),
        route_owner_approval_packet=_read(ROUTE_OWNER_APPROVAL_PACKET),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        tmp_drill_helper=_read(TMP_DRILL_HELPER),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        cleanup_handoff_evidence_rs=_read(CLEANUP_HANDOFF_EVIDENCE_RS),
        cleanup_missing_primitives_readiness_rs=_read(
            CLEANUP_MISSING_PRIMITIVES_READINESS_RS
        ),
        cleanup_missing_primitives_readiness_probe_rs=_read(
            CLEANUP_MISSING_PRIMITIVES_READINESS_PROBE_RS
        ),
        cleanup_partial_artifact_matrix_readiness_rs=_read(
            CLEANUP_PARTIAL_ARTIFACT_MATRIX_READINESS_RS
        ),
        cleanup_partial_artifact_matrix_readiness_probe_rs=_read(
            CLEANUP_PARTIAL_ARTIFACT_MATRIX_READINESS_PROBE_RS
        ),
        cleanup_quarantine_rollback_drill_evidence_rs=_read(
            CLEANUP_QUARANTINE_ROLLBACK_DRILL_EVIDENCE_RS
        ),
        api_shell_app_rs=_read(API_SHELL_APP_RS),
        api_shell_lib_rs=_read(API_SHELL_LIB_RS),
        api_shell_candidate_write_rs=_read(API_SHELL_CANDIDATE_WRITE_RS),
        api_shell_media_upload_rs=_read(API_SHELL_MEDIA_UPLOAD_RS),
        rust_candidate_write_py=_read(RUST_CANDIDATE_WRITE_PY),
        cleanup_handoff_summary=_read_json_if_exists(CLEANUP_HANDOFF_CURRENT_SUMMARY),
        export_cleanup_disabled_window_summary=_read_json_if_exists(
            EXPORT_CLEANUP_DISABLED_WINDOW_CURRENT_SUMMARY
        ),
        restore_handoff_summary=_read_json_if_exists(RESTORE_HANDOFF_CURRENT_SUMMARY),
        media_summary=_read_json_if_exists(MEDIA_CURRENT_SUMMARY),
        cleanup_authority_summary=_read_json_if_exists(
            CLEANUP_AUTHORITY_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")

    print(f"[cleanup-handoff-missing-primitives] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(json.dumps(summary["missing_primitives"], indent=2, ensure_ascii=False))
    print(json.dumps(summary["ready_now_next_steps"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["cleanup_handoff_missing_primitives_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
