#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKUP_SERVICE = REPO_ROOT / "backend/app/services/backup.py"
BACKUP_CATALOG = REPO_ROOT / "backend/app/services/backup_catalog.py"
BACKUP_RESTORE = REPO_ROOT / "backend/app/services/backup_restore.py"
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
EXPORT_RESTORE_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/export-restore-current/summary.json"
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
        / f"backend-rust-export-restore-owner-truth-{now_utc_compact()}"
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


def audit_export_restore_sources(
    backup_service: str,
    backup_catalog: str,
    backup_restore: str,
) -> dict[str, bool]:
    normalized_service = _normalize(backup_service)
    normalized_catalog = _normalize(backup_catalog)
    normalized_restore = _normalize(backup_restore)
    return {
        "export_runtime_stays_python_owned": _has_all(
            normalized_service,
            "async def export_user_task(",
            "job.status = \"running\"",
            "archive_path = export_file_path(uid, jid)",
            "size = await _write_archive(archive_path, payload, _uploads_dir(uid))",
            "cleaned = cleanup_old_exports_if_enabled(uid)",
            "job.status = \"completed\"",
            "job.status = \"failed\"",
        ),
        "restore_runtime_and_closeout_stay_python_owned": _has_all(
            normalized_service,
            "async def restore_user_task(",
            "job.status = \"running\"",
            "job.attempts += 1",
            "result = await restore_from_backup(db, uid, filename)",
            "job.status = \"completed\"",
            "job.result = result",
            "job.error_message = None",
            "job.status = \"failed\"",
            "job.error_message = _restore_error_message(result)",
        )
        and _has_all(
            normalized_restore,
            "async def restore_from_backup(",
            "with tarfile.open(str(backup_path), \"r:gz\") as tar:",
            "await _wipe_and_import(db, user_id, backup_data, tar_opener)",
            "_extract_upload_files(tar, _uploads_dir(user_id))",
            "rebuild_result = await enqueue_vector_rebuilds(db, user_id, _character_ids_from_backup(backup_data))",
            "user.status = \"restoring\"",
            "user.status = \"active\"",
        ),
        "archive_paths_visibility_and_cleanup_stay_python_owned": _has_all(
            normalized_catalog,
            "def export_file_path(",
            "async def _write_archive(",
            "def cleanup_old_exports(",
            "file_exists = export_file_path(job.user_id, job.id).exists()",
            "def public_job_result(",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    matrix_rows = _table_rows(content, "## Current blocker matrix")
    storage_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Storage / artifact ownership still remains Python"
    )
    normalized = _normalize(content)
    current_ownership_truth = storage_row["Current ownership truth"]
    phase5_blocked_reason = storage_row["Why Phase 5 is still blocked"]
    return {
        "phase5_keeps_export_restore_storage_python_owned": _has_all(
            current_ownership_truth,
            "Generated images, backups, exports, restore side effects, cleanup authority, and broad storage/artifact ownership are still Python-owned/pending",
            "route-scoped user media upload/delete file effects now land on Rust for the public media gateway exceptions",
            "generated-image runtime, media auto-tag/Vision side effects, rollback discoverability, archive layout, restore safety, and cleanup authority remain Python-owned/pending",
        )
        and _has_all(
            phase5_blocked_reason,
            "Python still owns discoverability, archive layout, restore safety, cleanup, generated-image runtime/storage side effects, and broad storage/artifact authority for storage-backed artifacts",
            "exact import trigger routing plus Rust public media list/upload/file-serving/delete routing are route-scoped Rust exceptions only",
            "helper materializers",
            "do not equal owner transfer",
        )
        and _has_all(
            normalized,
            "backend/app/services/backup_restore.py",
            "No truthful repo-side statement can currently claim:",
            "- storage/artifact ownership handoff",
            "public `/api/v1/data` backup/export/restore/import/read ingress routes are Rust-owned exact exceptions with no mounted Python `/api/v1/data` public ingress rollback target",
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_export_restore_route_storage_boundary_python_owned": _has_all(
            normalized,
            "| `/api/v1/data` export trigger + download (`POST /export`, "
            "`GET /export/{job_id}/download`) | Rust-owned route-family (exact POST /export and download GET -> Rust; no mounted Python export public ingress rollback target) | "
            "production | Rust AsyncJob/export closeout for narrow runtime lane; Python export route is compatibility/reference only and not mounted; Python storage/archive residuals remain below ingress",
            "Status: POST export trigger and download GET are Rust-owned public ingress; archive discoverability and storage owner chain remain Python-owned until later handoff.",
            "| `/api/v1/data` restore trigger (`POST /restore`) | Rust-owned route-family (exact restore trigger exception -> Rust; no mounted Python restore public ingress rollback target) | "
            "production | Rust for restore-start AsyncJob creation at public ingress; Python owns restore runtime/import closeout below ingress",
            "Status: Rust-owned exact restore trigger ingress; restore executor and import closeout remain Python-owned below ingress.",
            "| `/api/v1/data` restore/import runtime closeout residuals | Python for restore/import runtime closeout residuals below public ingress; public /api/v1/data ingress routes are Rust-owned exact exceptions |",
            "Residual restore/import runtime closeout, archive/import follow-up, and storage/artifact cleanup remain Python-owned below exact Rust public ingress exceptions",
            "| backup/export/restore | storage/artifact ownership remains Python until storage ADR approval |",
        )
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_export_restore_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_export_restore_owner_truth.py`",
            "`backend/app/services/backup.py`",
            "`backend/app/services/backup_catalog.py`",
            "`backend/app/services/backup_restore.py`",
            "`phase5-decommission-blockers-20260329.md`",
            "restore_user_task closeout regressions now pin completed/failed AsyncJob closeout as Python-owned",
        ),
        "keeps_export_restore_truth_nonclaims_explicit": _has_all(
            normalized,
            "The export/restore owner-boundary truth audit is **not** backup/export/restore runtime ownership handoff",
            "**not** archive/storage ownership handoff",
            "**not** restore/import status closeout handoff",
            "**not** broad public `/api/v1/data` cutover",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Export/restore owner-boundary truth audit")
    normalized = _normalize(section)
    return {
        "indexes_export_restore_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_export_restore_owner_truth.py --artifacts-dir .omx/artifacts/export-restore-owner-truth-audit",
            "backend/app/services/backup.py",
            "backend/app/services/backup_catalog.py",
            "backend/app/services/backup_restore.py",
            "phase5-decommission-blockers-20260329.md",
            "restore_user_task closeout regressions now pin completed/failed AsyncJob closeout as Python-owned",
        ),
        "keeps_export_restore_truth_stop_line": _has_all(
            section,
            "does **not** prove backup/export/restore runtime ownership handoff",
            "does **not** prove archive/storage ownership handoff",
            "does **not** prove restore/import status closeout handoff",
            "does **not** prove broad public `/api/v1/data` cutover",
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


def export_restore_current_summary_gates(
    export_restore_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not export_restore_summary:
        return {
            "export_restore_current_ready": False,
            "export_runtime_python_boundary_ready": False,
            "restore_closeout_python_boundary_ready": False,
            "archive_storage_boundary_ready": False,
            "export_restore_dependency_chain_ready": False,
            "export_restore_nonclaims_preserved": False,
        }

    export_runtime_ready = _evidence_ref_ready(
        export_restore_summary.get("export_runtime_python_boundary")
    )
    restore_closeout_ready = _evidence_ref_ready(
        export_restore_summary.get("restore_closeout_python_boundary")
    )
    archive_storage_ready = _evidence_ref_ready(
        export_restore_summary.get("archive_storage_boundary")
    )

    stop_line = export_restore_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("export_restore_owner_truth_ready") is True
        and stop_line.get("public_route_family_matrix_truth_ready") is True
        and stop_line.get("route_owner_manifest_schema_truth_ready") is True
        and stop_line.get("storage_artifact_blocker_truth_ready") is True
        and stop_line.get("route_owner_job_storage_shadow_review_pending") is True
    )

    non_claims = " ".join(export_restore_summary.get("non_claims", []))
    nonclaims_preserved = (
        "not backup/export/restore runtime ownership handoff" in non_claims
        and "not archive/storage ownership handoff" in non_claims
        and "not restore/import status closeout handoff" in non_claims
        and "not public `/api/v1/data` cutover" in non_claims
        and "not Python retirement" in non_claims
    )
    current_ready = (
        export_runtime_ready
        and restore_closeout_ready
        and archive_storage_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "export_restore_current_ready": current_ready,
        "export_runtime_python_boundary_ready": export_runtime_ready,
        "restore_closeout_python_boundary_ready": restore_closeout_ready,
        "archive_storage_boundary_ready": archive_storage_ready,
        "export_restore_dependency_chain_ready": dependency_ready,
        "export_restore_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    backup_service: str,
    backup_catalog: str,
    backup_restore: str,
    phase5_blockers: str,
    route_owner_manifest: str,
    backend_rust_readme: str,
    verification_evidence: str,
    export_restore_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    sources = audit_export_restore_sources(backup_service, backup_catalog, backup_restore)
    phase5 = audit_phase5_blockers(phase5_blockers)
    manifest = audit_route_owner_manifest(route_owner_manifest)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    export_restore_current = export_restore_current_summary_gates(
        export_restore_summary
    )
    stop_line = {
        "export_restore_sources_ready": all(sources.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "route_owner_manifest_ready": all(manifest.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["export_restore_owner_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "export_restore_owner_truth_ready" and not ok
    ]
    if stop_line["export_restore_owner_truth_ready"]:
        conclusion = (
            "Export/restore owner-boundary truth is now explicit and executable "
            "across the Python runtime tasks, archive/storage helpers, focused "
            "restore_user_task completed/failed closeout regressions, restore closeout "
            "path, Phase 5 blocker matrix, route-owner manifest, README index, and verification map. The repo "
            "keeps backup/export/restore runtime, archive/storage visibility, and restore/import "
            "status closeout on Python while broader handoff remains out of scope."
        )
    else:
        conclusion = (
            "Export/restore owner-boundary truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "backup_service": display_path(BACKUP_SERVICE),
            "backup_catalog": display_path(BACKUP_CATALOG),
            "backup_restore": display_path(BACKUP_RESTORE),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "export_restore_current_summary": display_path(
                EXPORT_RESTORE_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "export_restore_sources": sources,
            "phase5_blockers": phase5,
            "route_owner_manifest": manifest,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "export_restore_current": export_restore_current,
        },
        "export_restore_current": export_restore_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether export/restore owner-boundary truth stays explicit and "
            "non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        backup_service=_read(BACKUP_SERVICE),
        backup_catalog=_read(BACKUP_CATALOG),
        backup_restore=_read(BACKUP_RESTORE),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        export_restore_summary=_read_json_if_exists(EXPORT_RESTORE_CURRENT_SUMMARY),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[export-restore-owner-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["export_restore_owner_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
