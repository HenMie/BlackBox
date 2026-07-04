#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SETTINGS = REPO_ROOT / "backend/app/config.py"
BACKUP_SERVICE = REPO_ROOT / "backend/app/services/backup.py"
BACKUP_CATALOG = REPO_ROOT / "backend/app/services/backup_catalog.py"
BACKUP_SERVICE_TESTS = REPO_ROOT / "backend/tests/unit/services/test_backup_service.py"
STORAGE_MIGRATION_ADR = (
    REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
)
STORAGE_MIXED_DRILL = (
    REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
)
ROUTE_OWNER_APPROVAL_PACKET = (
    REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
)
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
ROLLBACK_RUNBOOK = REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
ROLLBACK_DRY_RUN_TEMPLATE = (
    REPO_ROOT / "docs/backend-rust/rollback-drill-dry-run-template.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
API_SHELL_CLEANUP_PLAN_RS = REPO_ROOT / "rust/crates/api-shell/src/cleanup_plan.rs"
API_SHELL_CANDIDATE_WRITE_RS = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
CLEANUP_AUTHORITY_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/cleanup-authority-current/summary.json"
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
        / f"backend-rust-cleanup-authority-truth-{now_utc_compact()}"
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


def _normalize_cleanup_authority_summary(
    cleanup_authority_summary: dict[str, Any] | None,
) -> dict[str, Any] | None:
    if not isinstance(cleanup_authority_summary, dict):
        return None
    nested = cleanup_authority_summary.get("cleanup_authority_current_summary")
    if isinstance(nested, dict):
        return nested
    return cleanup_authority_summary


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


def audit_python_cleanup_sources(
    backup_service: str,
    backup_catalog: str,
    backup_service_tests: str,
    rust_candidate_write: str,
    rust_cleanup_plan: str,
) -> dict[str, bool]:
    normalized_service = _normalize(backup_service)
    normalized_catalog = _normalize(backup_catalog)
    normalized_tests = _normalize(backup_service_tests)
    normalized_settings = _normalize(SETTINGS.read_text())
    normalized_repo_rust = _normalize(
        "\n".join(
            [
                line
                for line in (
                    (REPO_ROOT / "rust/crates/api-shell/src/backup_list_lookup.rs").read_text().splitlines()
                    + (REPO_ROOT / "rust/crates/api-shell/src/async_job_export_history_lookup.rs").read_text().splitlines()
                    + (REPO_ROOT / "rust/crates/api-shell/src/async_job_backup_job_status_lookup.rs").read_text().splitlines()
                )
            ]
        )
    )
    normalized_candidate_write = _normalize(rust_candidate_write)
    normalized_cleanup_plan = _normalize(rust_cleanup_plan)
    return {
        "python_runtime_routes_cleanup_through_default_enabled_scaffold": _has_all(
            normalized_settings,
            "PYTHON_STORAGE_CLEANUP_ENABLED: bool = True",
            "RUST_STORAGE_CLEANUP_OWNER_ENABLED: bool = False",
        )
        and _has_all(
            normalized_service,
            "cleanup_old_backups = _backup_catalog.cleanup_old_backups",
            "cleanup_old_exports = _backup_catalog.cleanup_old_exports",
            "def python_storage_cleanup_enabled() -> bool:",
            "return get_settings().PYTHON_STORAGE_CLEANUP_ENABLED",
            "def rust_storage_cleanup_owner_enabled() -> bool:",
            "settings.RUST_STORAGE_CLEANUP_OWNER_ENABLED",
            "settings.RUST_RUNTIME_MODE == \"candidate_write\"",
            "Skipping Python backup cleanup for user %s because Rust storage cleanup owner is enabled",
            "Skipping Python export cleanup for user %s because Rust storage cleanup owner is enabled",
            "def cleanup_old_backups_if_enabled(",
            "return cleanup_old_backups(user_id, keep=keep)",
            "def cleanup_old_exports_if_enabled(",
            "return cleanup_old_exports(user_id, keep=keep)",
            "cleaned = cleanup_old_backups_if_enabled(uid)",
            "cleaned = cleanup_old_backups_if_enabled(user.id)",
            "cleaned = cleanup_old_exports_if_enabled(uid)",
        )
        and _has_all(
            normalized_tests,
            "test_backup_user_task_storage_cleanup_disabled_preserves_success_without_cleaner",
            "test_legacy_cron_path_storage_cleanup_disabled_skips_old_cleaner",
            "test_export_user_task_storage_cleanup_disabled_preserves_success_without_cleaner",
            "test_rust_storage_cleanup_owner_enabled_in_candidate_write_mode",
            "test_cleanup_old_backups_if_enabled_calls_python_cleanup_when_candidate_write_owner_switch_is_off",
            "test_cleanup_old_backups_if_enabled_skips_when_rust_storage_cleanup_owner_is_enabled",
            "test_cleanup_old_exports_if_enabled_calls_python_cleanup_when_candidate_write_owner_switch_is_off",
            "test_cleanup_old_exports_if_enabled_skips_when_rust_storage_cleanup_owner_is_enabled",
            "mock_cleanup.assert_not_called()",
        ),
        "python_cleanup_helpers_are_live_delete_paths": _has_all(
            normalized_catalog,
            "def cleanup_old_backups(",
            "file_path.unlink()",
            "def cleanup_old_exports(",
            "file_path.unlink(missing_ok=True)",
        ),
        "rust_public_read_side_has_no_cleanup_writer_path": _has_all(
            normalized_repo_rust,
            'join("backups")',
            'join("exports")',
        )
        and not _has_all(
            normalized_repo_rust,
            "cleanup_old_backups",
        )
        and not _has_all(
            normalized_repo_rust,
            "cleanup_old_exports",
        )
        and not _has_all(
            normalized_repo_rust,
            "unlink(",
        ),
        "rust_cleanup_execute_is_candidate_write_gated_prep_only": _has_all(
            normalized_candidate_write,
            "CANDIDATE_CLEANUP_RETENTION_EXECUTE_ROUTE",
            '"/_internal/candidate-write/cleanup/retention-execute"',
            "CANDIDATE_CLEANUP_RETENTION_EXECUTE_STOP_LINE",
            "pub fn execute_cleanup_retention",
            'forbid_production_write("cleanup retention execute primitive")',
            "execute_cleanup_candidate_plan(plan)?",
            "cleanup_retention_execute_response_from_report",
            "retained_candidates: report.retained_candidates",
            "removed_candidates: report.removed_candidates",
            "skipped_candidates: report.skipped_candidates",
            "skipped_candidate_reasons: report.skipped_candidate_reasons",
            "removed_candidates_confined_to_scope",
            "owner_scope_enforced",
            "outside_scope_skip_count",
            "same-user scope evidence",
            "CleanupArtifactClass::RestoreArtifact => 1",
            "CleanupArtifactClass::UploadMediaGeneratedImage => 100",
            "does not disable Python cleanup",
            "complete cleanup handoff",
            "retire Python",
        )
        and _has_all(
            normalized_cleanup_plan,
            "pub fn execute_cleanup_candidate_plan",
            "CleanupSkipReason::MissingOwnerScope",
            "cleanup_removed_candidate_confined_to_scope",
            "cleanup_owner_scope_enforced",
            "filesystem_side_safety_ready",
            "same-user scope evidence",
            "disable Python cleanup",
            "old-cleaner disablement",
            "complete cleanup handoff",
            "retire Python",
        ),
    }


def audit_storage_migration_adr(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "cleanup_handoff_rule_stays_single_owner": _has_all(
            normalized,
            "**Cleanup handoff requires positive disablement of the old cleaner.** No dual cleanup window is allowed.",
            "**Decision:** cleanup owner must move last, never first.",
            "the old cleanup path is disabled",
            "keep cleanup authority excluded from any current sign-off until old-cleaner disablement and rollback discoverability proof are both recorded",
        ),
    }


def audit_storage_mixed_drill(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "drill_keeps_cleanup_python_only_and_proof_missing": _has_all(
            normalized,
            "The drill does **not** enable any Rust cleanup path.",
            "Cleanup ownership remains Python-only",
            "This closes only the mixed old/new compatibility proof, not the cleanup disablement proof.",
            "cleanup owner is still Python",
            "any future cleanup-handoff / old-cleaner-disablement proof",
        ),
    }


def audit_route_owner_packet(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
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
        "packet_keeps_cleanup_proof_pending": _has_all(
            storage_readiness["Remaining repo-side blocker"],
            "cleaner-handoff proof and external verdict are still missing",
        )
        and _has_all(
            storage_tracking["Current status"],
            "cleaner-handoff proof and final external verdict still pending",
        )
        and _has_all(
            storage_tracking["Exact next action"],
            "keeps the ADR pending until cleaner-handoff proof exists",
        )
        and _has_all(
            normalized,
            "confirm that the storage migration ADR remains pending until cleaner-handoff proof exists",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    matrix_rows = _table_rows(content, "## Current blocker matrix")
    storage_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Storage / artifact ownership still remains Python"
    )
    return {
        "phase5_keeps_cleanup_authority_python_owned": _has_all(
            storage_row["Current ownership truth"],
            "cleanup authority, and broad storage/artifact ownership are still Python-owned/pending",
        )
        and _has_all(
            storage_row["Why Phase 5 is still blocked"],
            "Python still owns discoverability, archive layout, restore safety, cleanup, generated-image runtime/storage side effects, and broad storage/artifact authority for storage-backed artifacts",
            "exact import trigger routing plus Rust public media list/upload/file-serving/delete routing are route-scoped Rust exceptions only",
            "live rollback drill do not equal owner transfer",
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "manifest_keeps_cleanup_under_python_storage_artifact_owner": _has_all(
            normalized,
            "- storage/artifact owner = Python",
            "| `/api/v1/data` backup public-read/download/status GET family (`/backups`, `/exports`, `/export/{job_id}/download`, `/jobs/{job_id}`) | Rust-owned route-family (backup public-read/download/status GETs → Rust; no mounted Python /api/v1/data public ingress rollback target) |",
            "Python app has no mounted /api/v1/data public ingress rollback target",
            "| `/api/v1/data` export trigger + download (`POST /export`, `GET /export/{job_id}/download`) | Rust-owned route-family (exact POST /export and download GET -> Rust; no mounted Python export public ingress rollback target) |",
            "Python storage/archive residuals remain below ingress",
            "archive discoverability and storage owner chain remain Python-owned until later handoff",
            "| `/api/v1/data` backup trigger (`POST /backup`) | Rust-owned route-family (exact backup trigger exception -> Rust; no mounted Python backup public ingress rollback target) |",
            "retention/cleanup/storage owner chain remains pending below the ingress boundary",
            "| `/api/v1/data` restore trigger (`POST /restore`) | Rust-owned route-family (exact restore trigger exception -> Rust; no mounted Python restore public ingress rollback target) |",
            "restore executor and import closeout remain Python-owned below ingress",
            "| `/api/v1/data` import trigger (`POST /import`) | Rust-owned route-family (exact import trigger exception -> Rust; no mounted Python import public ingress rollback target) |",
            "Python for broad backup/export/restore artifacts and cleanup authority",
            "Rust owns only the exact import upload temp archive consumption/staging side effects for this route",
            "| `/api/v1/data` restore/import runtime closeout residuals | Python for restore/import runtime closeout residuals below public ingress; public /api/v1/data ingress routes are Rust-owned exact exceptions |",
            "storage/artifact cleanup remain unmigrated below exact Rust public ingress exceptions",
            "Residual restore/import runtime closeout, archive/import follow-up, and storage/artifact cleanup remain Python-owned below exact Rust public ingress exceptions",
            "| backup/export/restore | storage/artifact ownership remains Python until storage ADR approval |",
        )
    }


def audit_rollback_artifacts(runbook: str, template: str) -> dict[str, bool]:
    normalized_runbook = _normalize(runbook)
    normalized_template = _normalize(template)
    return {
        "rollback_artifacts_keep_cleanup_singularity_check": _has_all(
            normalized_runbook,
            "verify storage/artifact cleanup authority is singular",
        )
        and _has_all(
            normalized_template,
            "storage or cleanup authority ambiguity",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_cleanup_authority_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_cleanup_authority_truth.py`",
            "`backend/app/config.py`",
            "`backend/app/services/backup.py`",
            "`backend/app/services/backup_catalog.py`",
            "`storage-migration-adr-template.md`",
            "`storage-mixed-old-new-artifact-drill-20260331.md`",
            "`route-owner-approval-packet-20260328.md`",
            "`phase5-decommission-blockers-20260329.md`",
            "`PYTHON_STORAGE_CLEANUP_ENABLED` scaffold still",
            "`RUST_STORAGE_CLEANUP_OWNER_ENABLED` now",
            "standalone cleanup owner switch",
            "removed-path confinement",
            "same-user scope enforcement",
            "outside-scope skip-count evidence",
        ),
        "keeps_cleanup_truth_nonclaims_explicit": _has_all(
            normalized,
            "The cleanup-authority truth audit is **not** storage/artifact ownership handoff",
            "**not** cleanup-handoff / old-cleaner-disablement proof completion",
            "**not** broad public `/api` cutover",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Cleanup-authority truth audit")
    normalized = _normalize(section)
    return {
        "indexes_cleanup_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_cleanup_authority_truth.py --artifacts-dir .omx/artifacts/cleanup-authority-truth-audit",
            "backend/app/config.py",
            "backend/app/services/backup.py",
            "backend/app/services/backup_catalog.py",
            "storage-migration-adr-template.md",
            "storage-mixed-old-new-artifact-drill-20260331.md",
            "route-owner-approval-packet-20260328.md",
            "phase5-decommission-blockers-20260329.md",
            "`PYTHON_STORAGE_CLEANUP_ENABLED` scaffold with default `True`",
            "`RUST_STORAGE_CLEANUP_OWNER_ENABLED` cleanup owner switch with default `False`",
            "removed-path scope confinement",
            "same-user scope enforcement",
            "outside-scope skip counts",
        ),
        "keeps_cleanup_truth_stop_line": _has_all(
            section,
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove cleanup-handoff / old-cleaner-disablement proof completion",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove Phase 5 decommission",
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


def _cleanup_confinement_ready(status: Any) -> bool:
    if not _evidence_ref_ready(status):
        return False
    if not isinstance(status, dict):
        return False
    return (
        status.get("unscoped_candidate_preserved") is True
        and status.get("unscoped_missing_owner_scope_skip") is True
    )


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
    backup_service: str,
    backup_catalog: str,
    backup_service_tests: str,
    storage_migration_adr: str,
    storage_mixed_drill: str,
    route_owner_approval_packet: str,
    phase5_blockers: str,
    route_owner_manifest: str,
    rollback_runbook: str,
    rollback_dry_run_template: str,
    backend_rust_readme: str,
    verification_evidence: str,
    rust_candidate_write: str,
    rust_cleanup_plan: str,
    cleanup_authority_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    python_sources = audit_python_cleanup_sources(
        backup_service,
        backup_catalog,
        backup_service_tests,
        rust_candidate_write,
        rust_cleanup_plan,
    )
    storage_adr = audit_storage_migration_adr(storage_migration_adr)
    mixed_drill = audit_storage_mixed_drill(storage_mixed_drill)
    packet = audit_route_owner_packet(route_owner_approval_packet)
    phase5 = audit_phase5_blockers(phase5_blockers)
    manifest = audit_route_owner_manifest(route_owner_manifest)
    rollback = audit_rollback_artifacts(rollback_runbook, rollback_dry_run_template)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    cleanup_authority_current = cleanup_authority_current_summary_gates(
        _normalize_cleanup_authority_summary(cleanup_authority_summary)
    )
    stop_line = {
        "python_cleanup_sources_ready": all(python_sources.values()),
        "storage_migration_adr_ready": all(storage_adr.values()),
        "storage_mixed_drill_ready": all(mixed_drill.values()),
        "route_owner_approval_packet_ready": all(packet.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "route_owner_manifest_ready": all(manifest.values()),
        "rollback_artifacts_ready": all(rollback.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["cleanup_authority_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "cleanup_authority_truth_ready" and not ok
    ]
    if stop_line["cleanup_authority_truth_ready"]:
        conclusion = (
            "Cleanup-authority truth is now explicit and executable across the "
            "live Python cleanup call sites, storage ADR, mixed old/new storage drill, "
            "route-owner approval packet, Phase 5 blocker matrix, route-owner manifest, rollback artifacts, "
            "README index, and verification map. The repo keeps cleanup authority "
            "Python-only and still treats old-cleaner disablement as a missing future "
            "proof rather than a completed handoff."
        )
    else:
        conclusion = (
            "Cleanup-authority truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "settings": display_path(SETTINGS),
            "backup_service": display_path(BACKUP_SERVICE),
            "backup_catalog": display_path(BACKUP_CATALOG),
            "backup_service_tests": display_path(BACKUP_SERVICE_TESTS),
            "storage_migration_adr": display_path(STORAGE_MIGRATION_ADR),
            "storage_mixed_drill": display_path(STORAGE_MIXED_DRILL),
            "route_owner_approval_packet": display_path(ROUTE_OWNER_APPROVAL_PACKET),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "rollback_runbook": display_path(ROLLBACK_RUNBOOK),
            "rollback_dry_run_template": display_path(ROLLBACK_DRY_RUN_TEMPLATE),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "rust_candidate_write": display_path(REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"),
            "rust_cleanup_plan": display_path(API_SHELL_CLEANUP_PLAN_RS),
            "cleanup_authority_current_summary": display_path(
                CLEANUP_AUTHORITY_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "python_cleanup_sources": python_sources,
            "storage_migration_adr": storage_adr,
            "storage_mixed_drill": mixed_drill,
            "route_owner_approval_packet": packet,
            "phase5_blockers": phase5,
            "route_owner_manifest": manifest,
            "rollback_artifacts": rollback,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "cleanup_authority_current": cleanup_authority_current,
        },
        "cleanup_authority_current": cleanup_authority_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether cleanup-authority truth stays explicit and non-overclaiming "
            "across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        backup_service=_read(BACKUP_SERVICE),
        backup_catalog=_read(BACKUP_CATALOG),
        backup_service_tests=_read(BACKUP_SERVICE_TESTS),
        storage_migration_adr=_read(STORAGE_MIGRATION_ADR),
        storage_mixed_drill=_read(STORAGE_MIXED_DRILL),
        route_owner_approval_packet=_read(ROUTE_OWNER_APPROVAL_PACKET),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        rollback_runbook=_read(ROLLBACK_RUNBOOK),
        rollback_dry_run_template=_read(ROLLBACK_DRY_RUN_TEMPLATE),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        rust_candidate_write=_read(API_SHELL_CANDIDATE_WRITE_RS),
        rust_cleanup_plan=_read(API_SHELL_CLEANUP_PLAN_RS),
        cleanup_authority_summary=_normalize_cleanup_authority_summary(
            _read_json_if_exists(CLEANUP_AUTHORITY_CURRENT_SUMMARY)
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[cleanup-authority-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["cleanup_authority_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
