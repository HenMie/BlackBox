#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
STORAGE_HANDOFF_CONTRACTS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/storage_artifact_handoff_contracts.rs"
)
STORAGE_HANDOFF_FIXTURE = (
    REPO_ROOT
    / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE5_BLOCKERS = REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
STORAGE_ARTIFACT_SPLIT_GATE_CURRENT_SUMMARY = (
    REPO_ROOT
    / ".omx/artifacts/storage-artifact-split-gate-current/storage-artifact-split-gate-truth-summary.json"
)
STORAGE_ARTIFACT_HANDOFF_MATRIX_CURRENT_RESTORE_PREREQS = (
    REPO_ROOT
    / ".omx/artifacts/storage-artifact-handoff-matrix-current-restore-prereqs/storage-artifact-handoff-matrix-truth-summary.json"
)

STORAGE_HANDOFF_MATRIX_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_storage_artifact_handoff_matrix_truth.py"
)
EXPORT_STOP_WRITING_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_phase_e_export_stop_writing_acceptance.py"
)
EXPORT_ROLLBACK_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_phase_e_export_rollback_handoff_acceptance.py"
)
BACKUP_STOP_WRITING_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_phase_e_backup_stop_writing_acceptance.py"
)
BACKUP_CLEANUP_AUDIT = (
    REPO_ROOT
    / "scripts/audit_backend_rust_phase_e_backup_cleanup_coupled_handoff_acceptance.py"
)
RESTORE_NO_DUAL_CONSUMER_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_no_dual_consumer_truth.py"
)
RESTORE_HANDOFF_EVIDENCE_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_restore_handoff_evidence_truth.py"
)
MEDIA_OWNER_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_media_owner_truth.py"
CLEANUP_AUTHORITY_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_cleanup_authority_truth.py"
)
CLEANUP_LIVE_EVIDENCE_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_cleanup_authority_live_evidence.py"
)
STORAGE_APPROVAL_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_storage_approval_readiness_truth.py"
)

EXPECTED_DOMAIN_ORDER = [
    "export_artifact",
    "backup_artifact",
    "restore_artifact",
    "upload_media_generated_image",
    "cleanup_authority",
]
ARTIFACT_DOMAIN_ORDER = [
    "export_artifact",
    "backup_artifact",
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
        / f"backend-rust-storage-artifact-split-gate-truth-{now_utc_compact()}"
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


def _table_rows(markdown: str, heading: str) -> list[dict[str, str]]:
    lines = markdown.splitlines()
    try:
        start = lines.index(heading)
    except ValueError:
        return []
    table_start = start + 1
    while table_start < len(lines) and not lines[table_start].startswith("|"):
        table_start += 1
    if table_start >= len(lines):
        return []
    headers = [cell.strip() for cell in lines[table_start].split("|")[1:-1]]
    rows: list[dict[str, str]] = []
    for line in lines[table_start + 2 :]:
        if not line.startswith("|"):
            break
        values = [cell.strip() for cell in line.split("|")[1:-1]]
        rows.append(dict(zip(headers, values, strict=True)))
    return rows


def _fixture_rows(fixture_json: str) -> list[dict[str, Any]]:
    return json.loads(fixture_json)["contracts"]


def _rows_by_domain(fixture_json: str) -> dict[str, dict[str, Any]]:
    return {row["domain"]: row for row in _fixture_rows(fixture_json)}


def build_split_gate_matrix(fixture_json: str) -> dict[str, dict[str, Any]]:
    rows = _rows_by_domain(fixture_json)
    export = rows["export_artifact"]
    backup = rows["backup_artifact"]
    restore = rows["restore_artifact"]
    media = rows["upload_media_generated_image"]
    cleanup = rows["cleanup_authority"]

    return {
        "export_artifact": {
            "python_stop_writing_ready": export["narrow_acceptance_closed"],
            "same_artifact_rollback_discoverable": "same-artifact Python rollback" in export["rust_landed_scope"],
            "cleanup_ownership_ready": False,
            "external_signoff_ready": "external_storage_signoff_verdict" not in export["required_missing_gates"],
            "route_owner_manifest_storage_flip_ready": "route_owner_manifest_storage_flip" not in export["required_missing_gates"],
            "handoff_ready": export["handoff_ready"],
            "stop_line": export["python_owned_stop_line"],
        },
        "backup_artifact": {
            "python_stop_writing_ready": backup["narrow_acceptance_closed"],
            "same_artifact_rollback_discoverable": "same-artifact Python rollback" in backup["rust_landed_scope"],
            "cleanup_ownership_ready": (
                "cleanup-disabled window" in backup["rust_landed_scope"]
                and "external_storage_signoff_verdict" not in backup["required_missing_gates"]
            ),
            "external_signoff_ready": "external_storage_signoff_verdict" not in backup["required_missing_gates"],
            "route_owner_manifest_storage_flip_ready": "route_owner_manifest_storage_flip" not in backup["required_missing_gates"],
            "handoff_ready": backup["handoff_ready"],
            "stop_line": backup["python_owned_stop_line"],
        },
        "restore_artifact": {
            "python_stop_writing_ready": restore["narrow_acceptance_closed"],
            "restore_no_dual_consumer_guard_ready": (
                (
                    "Python no-dual-consumer skip guard"
                    in restore["rust_landed_scope"]
                    or "default-disabled no-dual/old-consumer shutdown guard"
                    in restore["rust_landed_scope"]
                )
                and "queue_drain_no_dual_consumer_observation"
                in restore["required_missing_gates"]
                and restore["narrow_acceptance_closed"] is False
            ),
            "python_old_restore_consumer_shutdown_guard_ready": (
                (
                    "Python old-consumer shutdown guard"
                    in restore["rust_landed_scope"]
                    or "default-disabled no-dual/old-consumer shutdown guard"
                    in restore["rust_landed_scope"]
                )
                and "python_old_restore_consumer_shutdown_proof"
                in restore["required_missing_gates"]
                and restore["narrow_acceptance_closed"] is False
            ),
            "restore_handoff_evidence_packet_ready": (
                "restore handoff evidence proof-gate" in restore["rust_landed_scope"]
                and "restore_executor_live_handoff_evidence"
                in restore["required_missing_gates"]
                and "python_old_restore_consumer_shutdown_proof"
                in restore["required_missing_gates"]
                and "queue_drain_no_dual_consumer_observation"
                in restore["required_missing_gates"]
                and restore["narrow_acceptance_closed"] is False
            ),
            "same_artifact_rollback_discoverable": "rollback_after_rust_restore_effects" not in restore["required_missing_gates"],
            "cleanup_ownership_ready": False,
            "external_signoff_ready": "external_storage_signoff_verdict" not in restore["required_missing_gates"],
            "route_owner_manifest_storage_flip_ready": "route_owner_manifest_storage_flip" not in restore["required_missing_gates"],
            "handoff_ready": restore["handoff_ready"],
            "stop_line": restore["python_owned_stop_line"],
        },
        "upload_media_generated_image": {
            "python_stop_writing_ready": media["narrow_acceptance_closed"],
            "rollback_visibility_prepare_evidence_ready": "generated-image rollback visibility prepare evidence" in media["rust_landed_scope"],
            "same_artifact_rollback_discoverable": "rollback_visibility_after_media_handoff" not in media["required_missing_gates"],
            "cleanup_ownership_ready": False,
            "external_signoff_ready": "external_storage_signoff_verdict" not in media["required_missing_gates"],
            "route_owner_manifest_storage_flip_ready": "route_owner_manifest_storage_flip" not in media["required_missing_gates"],
            "handoff_ready": media["handoff_ready"],
            "stop_line": media["python_owned_stop_line"],
        },
        "cleanup_authority": {
            "old_cleanup_path_disabled_ready": "old_cleanup_path_disabled" not in cleanup["required_missing_gates"],
            "rollback_discoverability_after_real_handoff_ready": "rollback_discoverability_after_real_handoff" not in cleanup["required_missing_gates"],
            "external_signoff_ready": "external_storage_signoff_verdict" not in cleanup["required_missing_gates"],
            "handoff_ready": cleanup["handoff_ready"],
            "stop_line": cleanup["python_owned_stop_line"],
        },
    }


def audit_contract_fixture_and_split_gates(
    *,
    fixture_json: str,
    contracts_rs: str,
) -> tuple[dict[str, bool], dict[str, dict[str, Any]]]:
    rows = _fixture_rows(fixture_json)
    by_domain = _rows_by_domain(fixture_json)
    split_gates = build_split_gate_matrix(fixture_json)
    export = by_domain.get("export_artifact", {})
    backup = by_domain.get("backup_artifact", {})
    restore = by_domain.get("restore_artifact", {})
    media = by_domain.get("upload_media_generated_image", {})
    cleanup = by_domain.get("cleanup_authority", {})

    return {
        "has_expected_domain_order": [row["domain"] for row in rows]
        == EXPECTED_DOMAIN_ORDER,
        "rust_contract_exports_handoff_fields": _has_all(
            contracts_rs,
            "pub struct StorageArtifactHandoffContract",
            "pub fn storage_artifact_handoff_contracts() -> StorageArtifactHandoffContracts",
            "python_owned_stop_line",
            "required_missing_gates",
            "narrow_acceptance_closed",
            "handoff_ready",
        ),
        "all_domains_remain_handoff_blocked": all(
            row.get("handoff_ready") is False for row in rows
        ),
        "export_gate_split_is_ready_only_below_handoff": (
            export.get("narrow_acceptance_closed") is True
            and split_gates["export_artifact"]["python_stop_writing_ready"] is True
            and split_gates["export_artifact"]["same_artifact_rollback_discoverable"] is True
            and split_gates["export_artifact"]["cleanup_ownership_ready"] is False
            and split_gates["export_artifact"]["external_signoff_ready"] is False
            and split_gates["export_artifact"]["route_owner_manifest_storage_flip_ready"] is False
            and split_gates["export_artifact"]["handoff_ready"] is False
        ),
        "backup_gate_split_is_ready_only_below_handoff": (
            backup.get("narrow_acceptance_closed") is True
            and split_gates["backup_artifact"]["python_stop_writing_ready"] is True
            and split_gates["backup_artifact"]["same_artifact_rollback_discoverable"] is True
            and split_gates["backup_artifact"]["cleanup_ownership_ready"] is False
            and split_gates["backup_artifact"]["external_signoff_ready"] is False
            and split_gates["backup_artifact"]["route_owner_manifest_storage_flip_ready"] is False
            and split_gates["backup_artifact"]["handoff_ready"] is False
        ),
        "restore_gate_split_keeps_python_runtime_stop_lines": (
            restore.get("narrow_acceptance_closed") is False
            and split_gates["restore_artifact"]["python_stop_writing_ready"] is False
            and split_gates["restore_artifact"]["restore_no_dual_consumer_guard_ready"] is True
            and split_gates["restore_artifact"][
                "python_old_restore_consumer_shutdown_guard_ready"
            ]
            is True
            and split_gates["restore_artifact"]["restore_handoff_evidence_packet_ready"]
            is True
            and split_gates["restore_artifact"]["same_artifact_rollback_discoverable"] is False
            and split_gates["restore_artifact"]["external_signoff_ready"] is False
            and split_gates["restore_artifact"]["handoff_ready"] is False
            and _has_all(
                json.dumps(restore, sort_keys=True),
                "Rust restore-worker default runtime",
                "Python restore_user_task is opt-in rollback compatibility",
                "default-disabled no-dual/old-consumer shutdown guard",
                "restore handoff evidence proof-gate",
                "restore_user_task",
                "restore_from_backup",
                "import_user_data",
                "uploads extraction",
                "storage/artifact rollback",
                "rollback_after_rust_restore_effects",
            )
        ),
        "media_gate_split_keeps_public_write_and_generated_image_stop_lines": (
            media.get("narrow_acceptance_closed") is False
            and split_gates["upload_media_generated_image"]["python_stop_writing_ready"] is False
            and split_gates["upload_media_generated_image"]["rollback_visibility_prepare_evidence_ready"] is True
            and split_gates["upload_media_generated_image"]["same_artifact_rollback_discoverable"] is False
            and split_gates["upload_media_generated_image"]["external_signoff_ready"] is False
            and split_gates["upload_media_generated_image"]["handoff_ready"] is False
            and _has_all(
                json.dumps(media, sort_keys=True),
                "Rust public media route ownership for list/upload/file-serving/delete",
                "generated_image_runtime_owner_transfer",
                "generated-image rollback visibility prepare evidence",
                "generated_image_storage_handoff",
                "rollback_visibility_after_media_handoff",
                "generated-image runtime/storage side effects remain rollback/reference paths only",
            )
        ),
        "cleanup_authority_split_keeps_old_cleaner_and_signoff_missing": (
            split_gates["cleanup_authority"]["old_cleanup_path_disabled_ready"] is False
            and split_gates["cleanup_authority"]["rollback_discoverability_after_real_handoff_ready"] is False
            and split_gates["cleanup_authority"]["external_signoff_ready"] is False
            and split_gates["cleanup_authority"]["handoff_ready"] is False
            and _has_all(
                json.dumps(cleanup, sort_keys=True),
                "old_cleanup_path_disabled",
                "rollback_discoverability_after_real_handoff",
                "external_storage_signoff_verdict",
                "cleanup-handoff proof runner is unsupported",
            )
        ),
    }, split_gates


def audit_existing_audit_chain(
    *,
    handoff_matrix_audit: str,
    export_stop_writing_audit: str,
    export_rollback_audit: str,
    backup_stop_writing_audit: str,
    backup_cleanup_audit: str,
    restore_no_dual_consumer_audit: str,
    restore_handoff_evidence_audit: str,
    media_owner_audit: str,
    cleanup_authority_audit: str,
    cleanup_live_evidence_audit: str,
    storage_approval_audit: str,
) -> dict[str, bool]:
    return {
        "handoff_matrix_remains_top_level_no_overclaim_guard": _has_all(
            _normalize(handoff_matrix_audit),
            "storage_artifact_handoff_matrix_truth_ready",
            "export/backup narrow acceptance progress remains",
            "below storage/artifact handoff, restore/generated-image",
            "runtime-storage/cleanup remain Python-owned beyond route-scoped Rust",
            "media evidence and prep helpers",
            "restore_artifact_partial_prerequisites_ready",
            "Partial restore prerequisites do not prove storage/artifact handoff.",
            "Python retirement",
        ),
        "export_audits_split_stop_writing_from_handoff_acceptance": _has_all(
            _normalize(export_stop_writing_audit),
            "phase_e_export_stop_writing_acceptance_ready",
            "not full Phase E storage/artifact handoff",
        )
        and _has_all(
            _normalize(export_rollback_audit),
            "same_accepted_export_artifact_rollback_after_real_handoff",
            "external_storage_signoff_for_export_transfer",
            "route_owner_manifest_export_storage_flip",
            "phase_e_export_rollback_handoff_acceptance_ready",
            "export_rollback_handoff_acceptance_ready = False",
        ),
        "backup_audits_split_stop_writing_cleanup_and_handoff_acceptance": _has_all(
            _normalize(backup_stop_writing_audit),
            "phase_e_backup_stop_writing_acceptance_ready",
            "not full Phase E storage/artifact handoff",
        )
        and _has_all(
            _normalize(backup_cleanup_audit),
            "old_cleanup_disabled_after_backup_owner_transfer",
            "real_backup_handoff_rollback_discoverability",
            "external_storage_signoff_for_backup_transfer",
            "phase_e_backup_cleanup_coupled_handoff_acceptance_ready",
            "backup_cleanup_coupled_handoff_acceptance_ready = False",
        ),
        "restore_audit_records_no_dual_guard_below_handoff": _has_all(
            _normalize(restore_no_dual_consumer_audit),
            "restore_no_dual_consumer_truth_ready",
            "python_old_restore_consumer_shutdown_guard_ready",
            "RUST_RESTORE_EXECUTOR_ENABLED now defaults on",
            "Python restore_user_task opt-in rollback compatibility",
            "Rust restore-worker default runtime",
            "unit-level guard evidence only",
            "old-consumer shutdown guard",
            "live queue-drain/no-dual observation",
            "does **not** prove live queue-drain/no-dual observation",
            "does **not** prove restore/import storage/artifact ownership handoff",
        ),
        "restore_handoff_evidence_audit_records_packet_below_live_handoff": _has_all(
            _normalize(restore_handoff_evidence_audit),
            "restore_handoff_evidence_truth_ready",
            "restore_handoff_evidence_packet_ready",
            "restore_executor_live_handoff_ready",
            "python_old_restore_consumer_shutdown_proof_ready",
            "queue_drain_no_dual_consumer_observation_ready",
            "restore_runtime_handoff_ready",
            "storage_artifact_handoff_ready",
            "python_retirement_ready",
            "packet/gate",
            "runnable ",
            "restore worker unit evidence only",
        ),
        "media_audit_keeps_candidate_write_below_owner_transfer": _has_all(
            _normalize(media_owner_audit),
            "media_owner_truth_ready",
            "gateway-routed Rust media metadata-list/upload/file-serving/delete route-family handles route-scoped user media with no mounted Python media rollback target",
            "Rust public upload/delete own route-scoped user media file effects",
            "generated-image/runtime residuals remain Python-owned",
            "generated-image rollback visibility prepare evidence",
            "does **not** prove generated-image storage ownership transfer",
            "does **not** prove route-family-complete public media cutover for generated-image/runtime paths",
        ),
        "cleanup_and_storage_approval_audits_keep_external_signoff_missing": _has_all(
            _normalize(cleanup_authority_audit),
            "PYTHON_STORAGE_CLEANUP_ENABLED: bool = True",
            "RUST_STORAGE_CLEANUP_OWNER_ENABLED: bool = False",
            "Cleanup handoff requires positive disablement of the old cleaner.",
            "keep cleanup authority excluded from any current sign-off until old-cleaner disablement and rollback discoverability proof are both recorded",
            "cleanup_authority_current_ready",
            "old_python_cleaner_disabled_ready",
            "rust_cleanup_execution_ready",
            "rollback_discoverability_ready",
            "cleanup_authority_nonclaims_preserved",
            "Python-only and still treats old-cleaner disablement as a missing future",
            "proof rather than a completed handoff.",
        )
        and _has_all(
            _normalize(cleanup_live_evidence_audit),
            "present-state Python-owned cleanup only",
            "storage/artifact ownership handoff",
            "external approver sign-off",
        )
        and _has_all(
            _normalize(storage_approval_audit),
            "no artifact-class owner handoff is currently ready for sign-off",
            "cleaner-handoff proof and external verdict are still missing",
            "storage_approval_readiness_truth_ready",
        ),
    }


def audit_route_owner_manifest(route_owner_manifest: str) -> dict[str, bool]:
    normalized = _normalize(route_owner_manifest)
    storage_rows = [
        row
        for row in _table_rows(route_owner_manifest, "## Domain manifest v0")
        if any(
            token in row.get("Route prefix / domain", "")
            for token in ["/api/v1/data", "/api/v1/media"]
        )
    ]
    return {
        "storage_rows_keep_storage_owner_python_and_rollback_python": all(
            (
                row.get("Storage / artifact owner", "").startswith("Python")
                or (
                    "broad storage/artifact ownership handoff remains Python/pending"
                    in row.get("Storage / artifact owner", "")
                )
                or (
                    "Python for broad backup/export/restore artifacts"
                    in row.get("Storage / artifact owner", "")
                )
            )
            and (
                row.get("Rollback target", "").startswith("Python")
                or row.get("Rollback target", "") == "n/a"
                or "No mounted Python" in row.get("Rollback target", "")
            )
            for row in storage_rows
        ),
        "manifest_keeps_export_backup_restore_media_split_explicit": _has_all(
            normalized,
            "export trigger + download",
            "backup trigger",
            "restore trigger",
            "POST backup/export/restore/import writes remain outside this row",
            "media/image pipeline",
            "storage/artifact ownership handoff",
            "storage/artifact rollback remain Python-owned until a later handoff",
            "Restore/import runtime closeout residuals are not migrated",
            "generated-image runtime, media auto-tag/Vision side effects, broad storage/artifact handoff, schedulers/workers, broad `/api`, and Python retirement remain pending",
            "broad storage/artifact ownership handoff remains Python/pending",
        ),
    }


def audit_phase5_blockers(phase5_blockers: str) -> dict[str, bool]:
    normalized = _normalize(phase5_blockers)
    return {
        "phase5_keeps_split_gates_blocked_by_artifact_class": _has_all(
            normalized,
            "Storage / artifact ownership still remains Python",
            "export/backup stayed green",
            "final Phase E-wide Python stop-writing claim acceptance",
            "backup cleanup coupling acceptance",
            "external storage sign-off",
            "non-Batch-A Phase E lanes",
            "storage/artifact handoff",
            "Phase 5 proof",
        ),
    }


def audit_docs_index(
    *,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, bool]:
    readme_section = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    verification_section = _section(
        verification_evidence,
        "## Storage/artifact split-gate truth audit",
    )
    verification_normalized = _normalize(verification_section)
    return {
        "readme_indexes_split_gate_truth_audit": _has_all(
            readme_section,
            "`audit_backend_rust_storage_artifact_split_gate_truth.py`",
            "G006 storage/artifact split-gate truth executable",
            "export and backup have only narrow stop-writing plus same-artifact rollback progress",
            "restore has a no-dual-consumer guard and old-consumer shutdown guard but remains blocked below Python-owned runtime/storage stop-lines",
            "`audit_backend_rust_restore_no_dual_consumer_truth.py`",
            "`audit_backend_rust_restore_handoff_evidence_truth.py`",
            "restore handoff evidence proof-gate",
            "restore_artifact_partial_prerequisites_ready=true",
            "partial restore prerequisites only",
            "generated-image rollback visibility prepare evidence",
            "cleanup authority and external storage sign-off remain missing",
            "not storage/artifact ownership handoff",
            "not broad public `/api` cutover",
            "not Python retirement",
        ),
        "verification_indexes_split_gate_truth_command": _has_all(
            verification_normalized,
            "python3 scripts/audit_backend_rust_storage_artifact_split_gate_truth.py --artifacts-dir .omx/artifacts/storage-artifact-split-gate-truth-audit",
            "export and backup have narrow stop-writing plus same-artifact rollback evidence below handoff",
            "restore records a no-dual-consumer guard but keeps restore worker/runtime/import closeout/uploads extraction Python-owned",
            "restore handoff evidence proof-gate is packet-only and keeps live restore handoff false",
            "restore_artifact_partial_prerequisites_ready=true",
            "partial restore prerequisites only",
            "media keeps public upload/list/serve/delete and generated-image storage Python-owned",
            "generated-image rollback visibility prepare evidence",
            "cleanup authority and external storage sign-off remain missing",
        ),
        "verification_keeps_split_gate_nonclaims_explicit": _has_all(
            verification_section,
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove route-owner manifest storage flip",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove Python retirement",
        ),
    }


def _ready(results: dict[str, bool]) -> bool:
    return all(results.values())


def _approval_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("approver"), str)
        and bool(status.get("approver"))
        and isinstance(status.get("verdict"), str)
        and status.get("verdict") == "approved"
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def storage_artifact_split_gate_current_summary_gates(
    split_gate_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not split_gate_summary:
        return {
            "storage_artifact_split_gate_current_ready": False,
            "all_artifact_domain_handoffs_ready": False,
            "cleanup_authority_handoff_ready": False,
            "external_storage_signoff_ready": False,
            "route_owner_manifest_storage_flip_ready": False,
            "storage_artifact_split_gate_nonclaims_preserved": False,
        }

    stop_line = split_gate_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    artifact_domains_ready = (
        stop_line.get("export_artifact_handoff_ready") is True
        and stop_line.get("backup_artifact_handoff_ready") is True
        and stop_line.get("restore_artifact_handoff_ready") is True
        and stop_line.get("upload_media_generated_image_handoff_ready") is True
    )
    cleanup_ready = stop_line.get("cleanup_authority_handoff_ready") is True
    manifest_flip_ready = (
        stop_line.get("route_owner_manifest_storage_flip_ready") is True
    )
    signoff_ready = _approval_ref_ready(
        split_gate_summary.get("external_storage_signoff")
    )

    non_claims = " ".join(split_gate_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove broad public /api cutover." in non_claims
        and "It does not prove route-family owner transfer." in non_claims
        and "It does not prove runtime/scheduler handoff." in non_claims
        and "It does not prove Phase 5 decommission." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        artifact_domains_ready
        and cleanup_ready
        and signoff_ready
        and manifest_flip_ready
        and nonclaims_preserved
    )

    return {
        "storage_artifact_split_gate_current_ready": current_ready,
        "all_artifact_domain_handoffs_ready": artifact_domains_ready,
        "cleanup_authority_handoff_ready": cleanup_ready,
        "external_storage_signoff_ready": signoff_ready,
        "route_owner_manifest_storage_flip_ready": manifest_flip_ready,
        "storage_artifact_split_gate_nonclaims_preserved": nonclaims_preserved,
    }


def restore_partial_prerequisites_from_handoff_matrix(
    handoff_matrix_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(handoff_matrix_summary, dict):
        return {
            "restore_artifact_partial_prerequisites_ready": False,
            "rust_restore_execution_effects_packet_ready": False,
            "same_effects_python_rollback_visibility_ready": False,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False,
            "storage_artifact_handoff_still_blocked": False,
            "restore_partial_prereq_nonclaims_preserved": False,
        }

    partial = handoff_matrix_summary.get("restore_artifact_partial_prerequisites")
    if not isinstance(partial, dict):
        partial = {}
    rows = partial.get("rows")
    if not isinstance(rows, dict):
        rows = {}

    def row_ready(name: str, ready_key: str) -> bool:
        row = rows.get(name)
        return (
            isinstance(row, dict)
            and row.get("ready") is True
            and row.get("status") == "ready"
            and row.get("ready_key") == ready_key
        )

    rust_execution_ready = row_ready(
        "rust_restore_execution_effects_packet",
        "rust_restore_execution_effects_packet_ready",
    )
    same_effects_ready = row_ready(
        "same_effects_python_rollback_visibility",
        "same_effects_python_rollback_visibility_ready",
    )
    no_dual_closeout_ready = row_ready(
        "no_dual_consumer_or_duplicate_closeout_after_rollback",
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready",
    )
    handoff_current = handoff_matrix_summary.get("storage_artifact_handoff_current")
    storage_handoff_blocked = (
        isinstance(handoff_current, dict)
        and handoff_current.get("storage_artifact_handoff_current_ready") is False
    )
    non_claims = " ".join(partial.get("non_claims", []))
    nonclaims_preserved = (
        "Partial restore prerequisites do not prove storage/artifact handoff."
        in non_claims
        and "Partial restore prerequisites do not prove route-owner manifest storage flip."
        in non_claims
        and "Partial restore prerequisites do not prove Python retirement."
        in non_claims
    )
    partial_ready = (
        partial.get("restore_artifact_partial_prerequisites_ready") is True
        and rust_execution_ready
        and same_effects_ready
        and no_dual_closeout_ready
        and storage_handoff_blocked
        and nonclaims_preserved
    )

    return {
        "restore_artifact_partial_prerequisites_ready": partial_ready,
        "rust_restore_execution_effects_packet_ready": rust_execution_ready,
        "same_effects_python_rollback_visibility_ready": same_effects_ready,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": no_dual_closeout_ready,
        "storage_artifact_handoff_still_blocked": storage_handoff_blocked,
        "restore_partial_prereq_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    storage_handoff_contracts_rs: str,
    storage_handoff_fixture: str,
    route_owner_manifest: str,
    phase5_blockers: str,
    handoff_matrix_audit: str,
    export_stop_writing_audit: str,
    export_rollback_audit: str,
    backup_stop_writing_audit: str,
    backup_cleanup_audit: str,
    restore_no_dual_consumer_audit: str,
    restore_handoff_evidence_audit: str,
    media_owner_audit: str,
    cleanup_authority_audit: str,
    cleanup_live_evidence_audit: str,
    storage_approval_audit: str,
    backend_rust_readme: str,
    verification_evidence: str,
    storage_artifact_split_gate_summary: dict[str, Any] | None = None,
    handoff_matrix_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    contract_audit, split_gates = audit_contract_fixture_and_split_gates(
        fixture_json=storage_handoff_fixture,
        contracts_rs=storage_handoff_contracts_rs,
    )
    existing_audit_chain = audit_existing_audit_chain(
        handoff_matrix_audit=handoff_matrix_audit,
        export_stop_writing_audit=export_stop_writing_audit,
        export_rollback_audit=export_rollback_audit,
        backup_stop_writing_audit=backup_stop_writing_audit,
        backup_cleanup_audit=backup_cleanup_audit,
        restore_no_dual_consumer_audit=restore_no_dual_consumer_audit,
        restore_handoff_evidence_audit=restore_handoff_evidence_audit,
        media_owner_audit=media_owner_audit,
        cleanup_authority_audit=cleanup_authority_audit,
        cleanup_live_evidence_audit=cleanup_live_evidence_audit,
        storage_approval_audit=storage_approval_audit,
    )
    manifest_audit = audit_route_owner_manifest(route_owner_manifest)
    phase5_audit = audit_phase5_blockers(phase5_blockers)
    docs_audit = audit_docs_index(
        backend_rust_readme=backend_rust_readme,
        verification_evidence=verification_evidence,
    )
    storage_artifact_split_gate_current = (
        storage_artifact_split_gate_current_summary_gates(
            storage_artifact_split_gate_summary
        )
    )
    restore_partial_prerequisites_current = (
        restore_partial_prerequisites_from_handoff_matrix(handoff_matrix_summary)
    )

    artifact_handoff_ready = any(
        split_gates[domain]["handoff_ready"] for domain in ARTIFACT_DOMAIN_ORDER
    )
    external_signoff_ready = any(
        split_gates[domain]["external_signoff_ready"] for domain in ARTIFACT_DOMAIN_ORDER
    ) or split_gates["cleanup_authority"]["external_signoff_ready"]
    cleanup_ownership_ready = split_gates["cleanup_authority"]["handoff_ready"]

    stop_line = {
        "split_gate_contract_ready": _ready(contract_audit),
        "existing_audit_chain_ready": _ready(existing_audit_chain),
        "route_owner_manifest_boundary_ready": _ready(manifest_audit),
        "phase5_blocker_boundary_ready": _ready(phase5_audit),
        "docs_index_ready": _ready(docs_audit),
        "storage_artifact_split_gate_truth_ready": False,
        "storage_artifact_handoff_ready": artifact_handoff_ready,
        "cleanup_ownership_ready": cleanup_ownership_ready,
        "external_storage_signoff_ready": external_signoff_ready,
    }
    stop_line["storage_artifact_split_gate_truth_ready"] = all(
        [
            stop_line["split_gate_contract_ready"],
            stop_line["existing_audit_chain_ready"],
            stop_line["route_owner_manifest_boundary_ready"],
            stop_line["phase5_blocker_boundary_ready"],
            stop_line["docs_index_ready"],
            not artifact_handoff_ready,
            not cleanup_ownership_ready,
            not external_signoff_ready,
        ]
    )

    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "files": {
            "storage_handoff_contracts_rs": display_path(STORAGE_HANDOFF_CONTRACTS_RS),
            "storage_handoff_fixture": display_path(STORAGE_HANDOFF_FIXTURE),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "storage_handoff_matrix_audit": display_path(STORAGE_HANDOFF_MATRIX_AUDIT),
            "export_stop_writing_audit": display_path(EXPORT_STOP_WRITING_AUDIT),
            "export_rollback_audit": display_path(EXPORT_ROLLBACK_AUDIT),
            "backup_stop_writing_audit": display_path(BACKUP_STOP_WRITING_AUDIT),
            "backup_cleanup_audit": display_path(BACKUP_CLEANUP_AUDIT),
            "restore_no_dual_consumer_audit": display_path(RESTORE_NO_DUAL_CONSUMER_AUDIT),
            "restore_handoff_evidence_audit": display_path(RESTORE_HANDOFF_EVIDENCE_AUDIT),
            "media_owner_audit": display_path(MEDIA_OWNER_AUDIT),
            "cleanup_authority_audit": display_path(CLEANUP_AUTHORITY_AUDIT),
            "cleanup_live_evidence_audit": display_path(CLEANUP_LIVE_EVIDENCE_AUDIT),
            "storage_approval_audit": display_path(STORAGE_APPROVAL_AUDIT),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "storage_artifact_split_gate_current_summary": display_path(
                STORAGE_ARTIFACT_SPLIT_GATE_CURRENT_SUMMARY
            ),
            "storage_artifact_handoff_matrix_current_restore_prereqs": display_path(
                STORAGE_ARTIFACT_HANDOFF_MATRIX_CURRENT_RESTORE_PREREQS
            ),
        },
        "details": {
            "split_gate_contract": contract_audit,
            "existing_audit_chain": existing_audit_chain,
            "route_owner_manifest_boundary": manifest_audit,
            "phase5_blocker_boundary": phase5_audit,
            "docs_index": docs_audit,
            "storage_artifact_split_gate_current": storage_artifact_split_gate_current,
            "restore_artifact_partial_prerequisites_current": restore_partial_prerequisites_current,
        },
        "split_gates": split_gates,
        "storage_artifact_split_gate_current": storage_artifact_split_gate_current,
        "restore_artifact_partial_prerequisites_current": restore_partial_prerequisites_current,
        "stop_line": stop_line,
        "conclusion": (
            "G006 storage/artifact split-gate truth is executable and still blocked: "
            "export and backup have narrow stop-writing plus same-artifact rollback "
            "progress below handoff, restore has no-dual-consumer and old-consumer "
            "shutdown guards plus a packet-only handoff evidence proof-gate but still "
            "remains Python-owned beyond Rust prep/helper slices, generated-image "
            "runtime/storage remains Python-owned beyond route-scoped Rust public "
            "media evidence, "
            "cleanup authority is not handed off, external storage sign-off is "
            "missing, and no broad /api cutover or Python retirement is claimed."
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Audit backend-rust G006 storage/artifact split gates without claiming "
            "storage handoff."
        )
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=None,
        help="Directory for JSON evidence output. Defaults under .omx/artifacts/.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    summary = build_summary(
        storage_handoff_contracts_rs=_read(STORAGE_HANDOFF_CONTRACTS_RS),
        storage_handoff_fixture=_read(STORAGE_HANDOFF_FIXTURE),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        handoff_matrix_audit=_read(STORAGE_HANDOFF_MATRIX_AUDIT),
        export_stop_writing_audit=_read(EXPORT_STOP_WRITING_AUDIT),
        export_rollback_audit=_read(EXPORT_ROLLBACK_AUDIT),
        backup_stop_writing_audit=_read(BACKUP_STOP_WRITING_AUDIT),
        backup_cleanup_audit=_read(BACKUP_CLEANUP_AUDIT),
        restore_no_dual_consumer_audit=_read(RESTORE_NO_DUAL_CONSUMER_AUDIT),
        restore_handoff_evidence_audit=_read(RESTORE_HANDOFF_EVIDENCE_AUDIT),
        media_owner_audit=_read(MEDIA_OWNER_AUDIT),
        cleanup_authority_audit=_read(CLEANUP_AUTHORITY_AUDIT),
        cleanup_live_evidence_audit=_read(CLEANUP_LIVE_EVIDENCE_AUDIT),
        storage_approval_audit=_read(STORAGE_APPROVAL_AUDIT),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        storage_artifact_split_gate_summary=_read_json_if_exists(
            STORAGE_ARTIFACT_SPLIT_GATE_CURRENT_SUMMARY
        ),
        handoff_matrix_summary=_read_json_if_exists(
            STORAGE_ARTIFACT_HANDOFF_MATRIX_CURRENT_RESTORE_PREREQS
        ),
    )
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary_json = json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    (artifact_dir / "storage-artifact-split-gate-truth-summary.json").write_text(
        summary_json
    )
    (artifact_dir / "summary.json").write_text(summary_json)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if summary["stop_line"]["storage_artifact_split_gate_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
