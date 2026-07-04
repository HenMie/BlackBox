#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKUP_RESTORE = REPO_ROOT / "backend/app/services/backup_restore.py"
RUST_CANDIDATE_WRITE = REPO_ROOT / "backend/app/services/rust_candidate_write.py"
RUNTIME_DOMAIN_OWNERSHIP = (
    REPO_ROOT / "rust/crates/api-shell/src/runtime_domain_ownership.rs"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE3_PLAN = REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
BACKUP_RESTORE_FOLLOWUP_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/backup-restore-followup-current/summary.json"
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
        / f"backend-rust-backup-restore-followup-truth-{now_utc_compact()}"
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


def _find_domain_row(content: str, fragment: str) -> dict[str, str] | None:
    return next(
        (
            row
            for row in _table_rows(content, "## Domain manifest v0")
            if fragment in row["Route prefix / domain"]
        ),
        None,
    )


def audit_sources(
    backup_restore: str,
    rust_candidate_write: str,
    runtime_domain_ownership: str,
) -> dict[str, bool]:
    normalized_backup_restore = _normalize(backup_restore)
    normalized_rust_candidate_write = _normalize(rust_candidate_write)
    normalized_runtime_domain_ownership = _normalize(runtime_domain_ownership)
    return {
        "python_restore_import_closeout_stays_primary": _has_all(
            normalized_backup_restore,
            "async def enqueue_vector_rebuilds(",
            "if settings.RUST_RUNTIME_MODE == \"candidate_write\":",
            "payload = await enqueue_candidate_backup_restore_vector_rebuilds(",
            "_validate_backup_restore_rebuild_queue_result(",
            "expected_character_ids: list[uuid.UUID] | None = None",
            "expected_character_id_sequence = expected_character_ids or []",
            "set(expected_character_id_sequence) if expected_character_ids is not None else None",
            "if character_uuid not in expected_character_id_set:",
            "if character_uuid.int == 0 or job_uuid.int == 0:",
            "queued_character_id_sequence: list[uuid.UUID] = []",
            "queued_positions = [expected_order[character_id] for character_id in queued_character_id_sequence]",
            "if queued_positions != sorted(queued_positions):",
            "missing_character_ids = [ character_id for character_id in expected_character_id_sequence if character_id not in queued_character_ids ]",
            "if len(warnings) != len(missing_character_ids):",
            "for warning, character_id in zip(warnings, missing_character_ids, strict=True):",
            "if str(character_id) not in warning:",
            "character_id for character_id in dict.fromkeys(character_ids) if character_id.int != 0",
            "expected_character_ids=unique_character_ids",
            "Rust backup-restore vector rebuild enqueue response validation failed",
            "with tarfile.open(str(backup_path), \"r:gz\") as tar:",
            "_extract_upload_files(tar, _uploads_dir(user_id))",
            "rebuild_result = await enqueue_vector_rebuilds(db, user_id, _character_ids_from_backup(backup_data))",
            "async def import_user_data(",
            "with tarfile.open(archive_path, \"r:gz\") as tar:",
            "if mode != \"replace\":",
            "user.status = \"restoring\"",
            "await _wipe_and_import(db, user_id, import_data, tar_opener)",
            "rebuild_result = await enqueue_vector_rebuilds( db, user_id, _character_ids_from_backup(import_data), )",
            "\"message\": \"Import (replace) completed\"",
            "user.status = \"active\"",
        ),
        "rust_followup_helper_stays_internal_only": _has_all(
            normalized_rust_candidate_write,
            "async def enqueue_candidate_backup_restore_vector_rebuilds(",
            "\"/_internal/candidate-write/backup-restore/vector-rebuilds/enqueue\"",
            "\"Rust backup restore vector rebuild enqueue endpoint returned non-object JSON\"",
        ),
        "runtime_ownership_stays_narrow_and_reversible": _has_all(
            normalized_runtime_domain_ownership,
            "domain: \"backup_restore_vector_rebuild_followup\".to_string()",
            "surface: \"internal_control_plane\".to_string()",
            "owner: \"rust\".to_string()",
            "Rust batches vectors-mode memory rebuild enqueue plus warning aggregation after Python-owned restore/import execution completes; Python still owns restore/import worker closeout, import traffic, archive read/write, uploads extraction, import/restore status closeout, and storage/artifact rollback",
            "exact POST /api/v1/data/restore trigger ingress can land on Rust only for restore-start job emission",
            "owner: \"python\".to_string()",
            "candidate_write disabled; Python keeps restore/import post-processing and vectors-mode rebuild follow-up local after archive/import execution",
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    excluded_rows = _table_rows(content, "## Explicitly excluded from Phase 3")
    export_trigger_download_row = _find_domain_row(
        content, "export trigger + download"
    )
    restore_trigger_row = _find_domain_row(content, "restore trigger (`POST /restore`)")
    import_trigger_row = _find_domain_row(content, "import trigger (`POST /import`)")
    restore_import_residual_row = _find_domain_row(
        content, "restore/import runtime closeout residuals"
    )
    excluded_reasons = {row["Domain"]: row["Reason"] for row in excluded_rows}
    if (
        export_trigger_download_row is None
        or restore_trigger_row is None
        or import_trigger_row is None
        or restore_import_residual_row is None
    ):
        return {
            "public_data_route_stays_python_owned": False,
            "backup_domain_stays_excluded_from_phase3": (
                excluded_reasons.get("backup/export/restore")
                == "storage/artifact ownership remains Python until storage ADR approval"
            ),
            "manifest_keeps_followup_out_of_public_handoff": False,
        }

    return {
        "public_data_ingress_keeps_runtime_residuals_python_owned": (
            export_trigger_download_row["Traffic owner"]
            == "Rust-owned route-family (exact POST /export and download GET -> Rust; no mounted Python export public ingress rollback target)"
            and export_trigger_download_row["DB write owner"]
            == "Rust AsyncJob/export closeout for narrow runtime lane; Python export route is compatibility/reference only and not mounted; Python storage/archive residuals remain below ingress"
            and export_trigger_download_row["Job emitter owner"]
            == "Rust for export job emission"
            and export_trigger_download_row["Scheduler owner"]
            == "Rust worker lane only; no broad scheduler handoff"
            and export_trigger_download_row["Storage / artifact owner"] == "Python"
            and "No mounted Python POST /api/v1/data/export or export download rollback target"
            in export_trigger_download_row["Rollback target"]
            and restore_trigger_row["Traffic owner"]
            == "Rust-owned route-family (exact restore trigger exception -> Rust; no mounted Python restore public ingress rollback target)"
            and restore_trigger_row["DB write owner"]
            == "Rust for restore-start AsyncJob creation at public ingress; Python owns restore runtime/import closeout below ingress"
            and restore_trigger_row["Job emitter owner"] == "Rust emits Python restore_user_task"
            and restore_trigger_row["Scheduler owner"] == "Python"
            and restore_trigger_row["Storage / artifact owner"] == "Python"
            and "No mounted Python POST /api/v1/data/restore rollback target"
            in restore_trigger_row["Rollback target"]
            and import_trigger_row["Traffic owner"]
            == "Rust-owned route-family (exact import trigger exception -> Rust; no mounted Python import public ingress rollback target)"
            and import_trigger_row["DB write owner"]
            == "Rust for exact import trigger replace import and AsyncJob closeout; restore runtime closeout beyond this route remains separate"
            and import_trigger_row["Job emitter owner"]
            == "Rust for import AsyncJob creation/closeout on the exact trigger only"
            and import_trigger_row["Scheduler owner"]
            == "Python outside route-scoped vector rebuild enqueue; no broad scheduler/runtime handoff"
            and import_trigger_row["Storage / artifact owner"]
            == "Python for broad backup/export/restore artifacts and cleanup authority; Rust owns only the exact import upload temp archive consumption/staging side effects for this route"
            and "No mounted Python POST /api/v1/data/import rollback target"
            in import_trigger_row["Rollback target"]
            and restore_import_residual_row["Traffic owner"]
            == "Python for restore/import runtime closeout residuals below public ingress; public /api/v1/data ingress routes are Rust-owned exact exceptions"
            and restore_import_residual_row["DB write owner"]
            == "Python for restore runtime/status closeout residuals outside exact Rust public import replacement path"
            and restore_import_residual_row["Job emitter owner"]
            == "Python for restore worker/runtime residuals below exact Rust backup/export/restore/import public ingress exceptions"
            and restore_import_residual_row["Scheduler owner"] == "Python"
            and restore_import_residual_row["Storage / artifact owner"] == "Python"
            and "No mounted Python public /api/v1/data ingress rollback target"
            in restore_import_residual_row["Rollback target"]
        ),
        "backup_domain_stays_excluded_from_phase3": (
            excluded_reasons["backup/export/restore"]
            == "storage/artifact ownership remains Python until storage ADR approval"
        ),
        "manifest_keeps_followup_out_of_public_handoff": _has_all(
            normalized,
            "| `/api/v1/data` restore trigger (`POST /restore`) | Rust-owned route-family (exact restore trigger exception -> Rust; no mounted Python restore public ingress rollback target) | production | Rust for restore-start AsyncJob creation at public ingress; Python owns restore runtime/import closeout below ingress | Rust emits Python restore_user_task | Python | Python |",
            "| `/api/v1/data` import trigger (`POST /import`) | Rust-owned route-family (exact import trigger exception -> Rust; no mounted Python import public ingress rollback target) | production exact import trigger exception | Rust for exact import trigger replace import and AsyncJob closeout; restore runtime closeout beyond this route remains separate | Rust for import AsyncJob creation/closeout on the exact trigger only | Python outside route-scoped vector rebuild enqueue; no broad scheduler/runtime handoff | Python for broad backup/export/restore artifacts and cleanup authority; Rust owns only the exact import upload temp archive consumption/staging side effects for this route |",
            "| `/api/v1/data` restore/import runtime closeout residuals | Python for restore/import runtime closeout residuals below public ingress; public /api/v1/data ingress routes are Rust-owned exact exceptions | production residual runtime/storage closeout | Python for restore runtime/status closeout residuals outside exact Rust public import replacement path | Python for restore worker/runtime residuals below exact Rust backup/export/restore/import public ingress exceptions | Python | Python |",
            "Restore/import runtime closeout residuals are not migrated just because public /api/v1/data ingress is no longer mounted in Python FastAPI",
            "| backup/export/restore | storage/artifact ownership remains Python until storage ADR approval |",
        ),
    }


def audit_phase3_plan(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "phase3_plan_records_followup_as_landed_narrow_slice": _has_all(
            normalized,
            "**backup/restore post-import vectors-only rebuild follow-up owner reduction**",
            "move only the post-import / post-restore vectors-only rebuild enqueue loop and warning aggregation behind `enqueue_vector_rebuilds(...)` to a Rust internal helper",
            "archive/storage ownership, public `/api/v1/data`, restore/import status closeout, and broader backup/export/restore runtime ownership explicitly Python-owned",
            "`backup_restore_vector_rebuild_followup`",
            "storage/artifact rollback all remain Python-owned",
        ),
        "phase3_plan_keeps_followup_nonclaims_explicit": _has_all(
            normalized,
            "no backup/export/restore runtime handoff",
            "no storage/artifact ownership handoff",
            "no public `/api/v1/data` cutover",
            "no Python retirement",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    truthful_statement = _normalize(_section(content, "## Truthful current statement"))
    return {
        "phase5_indexes_followup_truth_audit": _has_all(
            normalized,
            "scripts/audit_backend_rust_backup_restore_followup_truth.py",
            "only the narrow post-import vectors-only rebuild follow-up is now delegated to Rust",
        ),
        "phase5_keeps_followup_beneath_storage_stop_lines": _has_all(
            truthful_statement,
            "The landed `backup_restore_vector_rebuild_followup` anchor plus candidate_write restore-start job-emitter prep helper",
            "route-level non-basename archive filename guard before service lookup",
            "still stay beneath those Python-owned export/restore worker-closeout and storage/artifact stop lines",
            "internal prep reductions only",
            "not restore execution handoff",
            "public `/api/v1/data` cutover",
            "storage/artifact rollback handoff",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    current_status = _normalize(_section(content, "## Current backup public-read route-family status"))
    return {
        "indexes_followup_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_backup_restore_followup_truth.py`",
            "`backend/app/services/backup_restore.py`",
            "`backend/app/services/rust_candidate_write.py`",
            "`rust/crates/api-shell/src/runtime_domain_ownership.rs`",
            "`route-owner-manifest-v0.md`",
            "`phase3-prereq-execution-plan.md`",
            "`phase5-decommission-blockers-20260329.md`",
        ),
        "keeps_followup_nonclaims_explicit": _has_all(
            current_status,
            "The backup/restore vector-rebuild follow-up truth audit is **not**",
            "backup/export/restore runtime ownership handoff",
            "archive/storage ownership handoff",
            "restore/import status closeout handoff",
            "public `/api/v1/data` cutover",
            "storage/artifact rollback handoff",
            "Phase 5 decommission",
            "Python retirement",
        )
        and _has_all(
            normalized,
            "`backup_restore_vector_rebuild_followup` anchor stays grounded as Rust internal follow-up only",
            "archive/storage ownership, restore/import status closeout, public `/api/v1/data`, and storage/artifact rollback remain Python-owned",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Backup/restore vector-rebuild follow-up truth audit")
    normalized = _normalize(section)
    return {
        "indexes_followup_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_backup_restore_followup_truth.py --artifacts-dir .omx/artifacts/backup-restore-followup-truth-audit",
            "backend/app/services/backup_restore.py",
            "backend/app/services/rust_candidate_write.py",
            "rust/crates/api-shell/src/runtime_domain_ownership.rs",
            "route-owner-manifest-v0.md",
            "phase3-prereq-execution-plan.md",
            "phase5-decommission-blockers-20260329.md",
        ),
        "keeps_followup_stop_line_truthful": _has_all(
            section,
            "does **not** prove backup/export/restore runtime ownership handoff",
            "does **not** prove archive/storage ownership handoff",
            "does **not** prove restore/import status closeout handoff",
            "does **not** prove public `/api/v1/data` cutover",
            "does **not** prove storage/artifact rollback handoff",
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


def backup_restore_followup_current_summary_gates(
    followup_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not followup_summary:
        return {
            "backup_restore_followup_current_ready": False,
            "vector_rebuild_followup_evidence_ready": False,
            "restore_import_python_boundary_ready": False,
            "archive_storage_boundary_ready": False,
            "followup_dependency_chain_ready": False,
            "followup_nonclaims_preserved": False,
        }

    vector_rebuild_ready = _evidence_ref_ready(
        followup_summary.get("vector_rebuild_followup")
    )
    restore_import_ready = _evidence_ref_ready(
        followup_summary.get("restore_import_python_boundary")
    )
    archive_storage_ready = _evidence_ref_ready(
        followup_summary.get("archive_storage_boundary")
    )

    stop_line = followup_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("backup_restore_followup_truth_ready") is True
        and stop_line.get("public_route_family_matrix_truth_ready") is True
        and stop_line.get("route_owner_manifest_schema_truth_ready") is True
        and stop_line.get("storage_artifact_blocker_truth_ready") is True
        and stop_line.get("route_owner_job_storage_shadow_review_pending") is True
    )

    non_claims = " ".join(followup_summary.get("non_claims", []))
    nonclaims_preserved = (
        "not backup/export/restore runtime ownership handoff" in non_claims
        and "not archive/storage ownership handoff" in non_claims
        and "not restore/import status closeout handoff" in non_claims
        and "not public `/api/v1/data` cutover" in non_claims
        and "not storage/artifact rollback handoff" in non_claims
        and "not Python retirement" in non_claims
    )
    current_ready = (
        vector_rebuild_ready
        and restore_import_ready
        and archive_storage_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "backup_restore_followup_current_ready": current_ready,
        "vector_rebuild_followup_evidence_ready": vector_rebuild_ready,
        "restore_import_python_boundary_ready": restore_import_ready,
        "archive_storage_boundary_ready": archive_storage_ready,
        "followup_dependency_chain_ready": dependency_ready,
        "followup_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    backup_restore: str,
    rust_candidate_write: str,
    runtime_domain_ownership: str,
    route_owner_manifest: str,
    phase3_plan: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
    followup_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    sources = audit_sources(
        backup_restore,
        rust_candidate_write,
        runtime_domain_ownership,
    )
    manifest = audit_route_owner_manifest(route_owner_manifest)
    phase3_plan_audit = audit_phase3_plan(phase3_plan)
    phase5 = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    followup_current = backup_restore_followup_current_summary_gates(
        followup_summary
    )
    stop_line = {
        "sources_ready": all(sources.values()),
        "route_owner_manifest_ready": all(manifest.values()),
        "phase3_plan_ready": all(phase3_plan_audit.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["backup_restore_followup_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "backup_restore_followup_truth_ready" and not ok
    ]
    if stop_line["backup_restore_followup_truth_ready"]:
        conclusion = (
            "Backup/restore follow-up truth is now explicit and executable across "
            "the Python restore/import chain, Rust internal helper, route-owner "
            "manifest, Phase 3 closeout record, Phase 5 blocker matrix, README "
            "index, and verification map. The Python response validator now pins "
            "Rust queued_jobs to requested-character order and requires warning "
            "alignment with missing requested characters. The repo keeps "
            "`backup_restore_vector_rebuild_followup` grounded as a Rust internal "
            "follow-up only while public `/api/v1/data`, archive/storage "
            "ownership, restore/import status closeout, storage/artifact rollback, "
            "and Python retirement remain outside the current scope."
        )
    else:
        conclusion = (
            "Backup/restore follow-up truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "backup_restore": display_path(BACKUP_RESTORE),
            "rust_candidate_write": display_path(RUST_CANDIDATE_WRITE),
            "runtime_domain_ownership": display_path(RUNTIME_DOMAIN_OWNERSHIP),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase3_plan": display_path(PHASE3_PLAN),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "backup_restore_followup_current_summary": display_path(
                BACKUP_RESTORE_FOLLOWUP_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "sources": sources,
            "route_owner_manifest": manifest,
            "phase3_plan": phase3_plan_audit,
            "phase5_blockers": phase5,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "backup_restore_followup_current": followup_current,
        },
        "backup_restore_followup_current": followup_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether the landed backup/restore vector-rebuild follow-up "
            "anchor stays explicit, narrow, and non-overclaiming across "
            "repo-facing artifacts."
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
        backup_restore=_read(BACKUP_RESTORE),
        rust_candidate_write=_read(RUST_CANDIDATE_WRITE),
        runtime_domain_ownership=_read(RUNTIME_DOMAIN_OWNERSHIP),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase3_plan=_read(PHASE3_PLAN),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        followup_summary=_read_json_if_exists(
            BACKUP_RESTORE_FOLLOWUP_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[backup-restore-followup-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["backup_restore_followup_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
