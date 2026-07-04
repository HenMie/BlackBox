#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
DEPLOY_SPLIT_REVIEW = REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
DEPLOY_UNIT_INVENTORY = REPO_ROOT / "docs/backend-rust/deploy-unit-inventory.md"
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
BACKUP_SHADOW_OWNER_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/backup-shadow-owner-current/summary.json"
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
        / f"backend-rust-backup-shadow-owner-truth-{now_utc_compact()}"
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


def _find_row(rows: list[dict[str, str]], column: str, needle: str) -> dict[str, str]:
    for row in rows:
        if needle in row.get(column, ""):
            return row
    return {}


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    domain_rows = _table_rows(content, "## Domain manifest v0")
    excluded_rows = _table_rows(content, "## Explicitly excluded from Phase 3")
    backup_public_row = _find_row(
        domain_rows,
        "Route prefix / domain",
        "backup public-read/download/status GET family",
    )
    export_trigger_download_row = _find_row(
        domain_rows,
        "Route prefix / domain",
        "export trigger + download",
    )
    backup_restore_import_residuals_row = _find_row(
        domain_rows,
        "Route prefix / domain",
        "restore/import runtime closeout residuals",
    )
    excluded_reasons = {row["Domain"]: row["Reason"] for row in excluded_rows}
    return {
        "backup_public_ingress_split_stays_truthful": (
            backup_public_row.get("Traffic owner")
            == "Rust-owned route-family (backup public-read/download/status GETs → Rust; no mounted Python /api/v1/data public ingress rollback target)"
            and backup_public_row.get("DB write owner")
            == "n/a for read/download/status GETs; POST backup/export/restore/import writes remain outside this row"
            and backup_public_row.get("Job emitter owner")
            == "Rust for exact public /api/v1/data backup/export/restore/import ingress rows; Python residual runtime/services remain below the public ingress boundary"
            and backup_public_row.get("Scheduler owner")
            == "Python for scheduler/runtime ownership outside this read/download/status row"
            and backup_public_row.get("Storage / artifact owner") == "Python"
            and backup_public_row.get("Rollback target") == "n/a"
            and export_trigger_download_row.get("Traffic owner")
            == "Rust-owned route-family (exact POST /export and download GET -> Rust; no mounted Python export public ingress rollback target)"
            and export_trigger_download_row.get("DB write owner")
            == "Rust AsyncJob/export closeout for narrow runtime lane; Python export route is compatibility/reference only and not mounted; Python storage/archive residuals remain below ingress"
            and export_trigger_download_row.get("Job emitter owner")
            == "Rust for export job emission"
            and export_trigger_download_row.get("Scheduler owner")
            == "Rust worker lane only; no broad scheduler handoff"
            and export_trigger_download_row.get("Storage / artifact owner") == "Python"
            and export_trigger_download_row.get("Rollback target")
            == "No mounted Python POST /api/v1/data/export or export download rollback target; restore reviewed Python route mount or approved export service before rollback"
            and backup_restore_import_residuals_row.get("Traffic owner")
            == "Python for restore/import runtime closeout residuals below public ingress; public /api/v1/data ingress routes are Rust-owned exact exceptions"
            and backup_restore_import_residuals_row.get("DB write owner")
            == "Python for restore runtime/status closeout residuals outside exact Rust public import replacement path"
            and backup_restore_import_residuals_row.get("Job emitter owner")
            == "Python for restore worker/runtime residuals below exact Rust backup/export/restore/import public ingress exceptions"
            and backup_restore_import_residuals_row.get("Scheduler owner") == "Python"
            and backup_restore_import_residuals_row.get("Storage / artifact owner")
            == "Python"
            and backup_restore_import_residuals_row.get("Rollback target")
            == "No mounted Python public /api/v1/data ingress rollback target; Python residual services remain below ingress"
        ),
        "backup_shadow_boundary_stays_below_runtime_storage_claims": _has_all(
            normalized,
            "| `/api/v1/data` backup public-read/download/status GET family (`/backups`, `/exports`, `/export/{job_id}/download`, `/jobs/{job_id}`) | Rust-owned route-family (backup public-read/download/status GETs → Rust; no mounted Python /api/v1/data public ingress rollback target) | production route-family retirement for GET/read/download/status only | n/a for read/download/status GETs; POST backup/export/restore/import writes remain outside this row | Rust for exact public /api/v1/data backup/export/restore/import ingress rows; Python residual runtime/services remain below the public ingress boundary | Python for scheduler/runtime ownership outside this read/download/status row | Python | n/a |",
            "| `/api/v1/data` export trigger + download (`POST /export`, `GET /export/{job_id}/download`) | Rust-owned route-family (exact POST /export and download GET -> Rust; no mounted Python export public ingress rollback target) | production | Rust AsyncJob/export closeout for narrow runtime lane; Python export route is compatibility/reference only and not mounted; Python storage/archive residuals remain below ingress | Rust for export job emission | Rust worker lane only; no broad scheduler handoff | Python | No mounted Python POST /api/v1/data/export or export download rollback target; restore reviewed Python route mount or approved export service before rollback |",
            "| `/api/v1/data` restore trigger (`POST /restore`) | Rust-owned route-family (exact restore trigger exception -> Rust; no mounted Python restore public ingress rollback target) | production | Rust for restore-start AsyncJob creation at public ingress; Python owns restore runtime/import closeout below ingress | Rust emits Python restore_user_task | Python | Python | No mounted Python POST /api/v1/data/restore rollback target; restore reviewed Python route mount or approved restore ingress service before rollback; restore_user_task remains residual runtime service |",
            "| `/api/v1/data` import trigger (`POST /import`) | Rust-owned route-family (exact import trigger exception -> Rust; no mounted Python import public ingress rollback target) | production exact import trigger exception | Rust for exact import trigger replace import and AsyncJob closeout; restore runtime closeout beyond this route remains separate | Rust for import AsyncJob creation/closeout on the exact trigger only | Python outside route-scoped vector rebuild enqueue; no broad scheduler/runtime handoff | Python for broad backup/export/restore artifacts and cleanup authority; Rust owns only the exact import upload temp archive consumption/staging side effects for this route | No mounted Python POST /api/v1/data/import rollback target; restore reviewed Python route mount or approved import ingress service before rollback; no broad /api fallback or storage/runtime handoff implied |",
            "| `/api/v1/data` restore/import runtime closeout residuals | Python for restore/import runtime closeout residuals below public ingress; public /api/v1/data ingress routes are Rust-owned exact exceptions | production residual runtime/storage closeout | Python for restore runtime/status closeout residuals outside exact Rust public import replacement path | Python for restore worker/runtime residuals below exact Rust backup/export/restore/import public ingress exceptions | Python | Python | No mounted Python public /api/v1/data ingress rollback target; Python residual services remain below ingress |",
            "| backup/export/restore | storage/artifact ownership remains Python until storage ADR approval |",
        ),
        "backup_storage_handoff_stays_excluded": (
            excluded_reasons.get("backup/export/restore")
            == "storage/artifact ownership remains Python until storage ADR approval"
        ),
    }


def audit_deploy_split_review(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "tracks_backup_shadow_switch_separately": _has_all(
            normalized,
            "BACKUP_READ_API_UPSTREAM",
            "backup public-read shadow compare lookups can now be steered separately",
            "route-owner switch surface for the approved narrow candidate lanes is therefore executable end-to-end",
        ),
        "keeps_backup_shadow_nonclaim_explicit": _has_all(
            normalized,
            "the default public `/api/` upstream now defaults to Rust through `DEFAULT_API_UPSTREAM`; this is public ingress only and does not prove restore/import runtime closeout, storage/artifact handoff, runtime/scheduler handoff, approval/review closure, Phase 5 decommission, or Python retirement",
            "storage is still shared across Python-owned runtime services, so deploy split does not by itself imply storage/artifact owner transfer",
            "stop line: this is deploy-unit versioning infrastructure only, not evidence of broad route-owner transfer, storage/artifact handoff, or Python retirement",
        ),
    }


def audit_deploy_unit_inventory(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "tracks_backup_shadow_control_plane_lane": _has_all(
            normalized,
            "backup public-read shadow lookup traffic is a separate internal control-plane lane",
            "`BACKUP_READ_API_UPSTREAM`",
            "GET /api/v1/data/backups",
            "restore/import runtime closeout, scheduler/runtime, broad storage/artifact authority, or the Python runtime/storage owner chain",
        ),
        "keeps_backup_shadow_owner_boundary_narrow": _has_all(
            normalized,
            "`BACKUP_READ_API_UPSTREAM` now carries backup shadow-read control-plane traffic plus the narrow backup public-read GET family",
            "not a public backup/export/restore route-owner handoff",
            "restore/import runtime closeout, scheduler/runtime, and storage/artifact ownership are still intentionally Python-owned below the exact Rust public ingress rows",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "tracks_backup_shadow_as_internal_only": _has_all(
            normalized,
            "backup public-read shadow lookup",
            "`BACKUP_READ_API_UPSTREAM`",
            "backup/export/restore writes outside exact public ingress rows, restore/import runtime closeout, storage ownership, and broad rollback authority remain separate Python-owned residuals",
        ),
        "keeps_backup_storage_runtime_python_owned": _has_all(
            normalized,
            "Storage / artifact ownership still remains Python",
            "Python still owns discoverability, archive layout, restore safety, cleanup, generated-image runtime/storage side effects, and broad storage/artifact authority for storage-backed artifacts",
        ),
        "keeps_backup_shadow_below_storage_artifact_blocker_truth": _has_all(
            normalized,
            "The storage/artifact blocker now points back to executable compatibility,",
            "cleanup-authority, media/image, export/restore, and approval-readiness audits",
            "instead of a single prose-only handoff summary.",
            "Rust now serves the public `/api/v1/data` backup/export/restore/import/read ingress routes (`/backups`, `/exports`, `/export/{job_id}/download`, `/jobs/{job_id}`, `/backup`, `/export`, `/restore`, and `/import`) through exact gateway-scoped Rust routing with no mounted Python `/api/v1/data` public ingress rollback target.",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_backup_shadow_owner_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_backup_shadow_owner_truth.py`",
            "`route-owner-manifest-v0.md`",
            "`deploy-split-review.md`",
            "`deploy-unit-inventory.md`",
            "`phase5-decommission-blockers-20260329.md`",
            "so the backup public-read shadow lane stays grounded as Rust internal control-plane beneath the exact Rust public `/api/v1/data` ingress rows and executable storage/artifact blocker decomposition, without drifting into restore/import runtime closeout, storage/artifact handoff, broad `/api` completion, or Phase 5 decommission claims.",
        ),
        "keeps_readme_backup_shadow_boundary_truthful": _has_all(
            normalized,
            "backup public-read shadow compare remains a Rust **internal control-plane only** surface",
            "shipped gateway now also routes the narrow public `/api/v1/data` backup public-read/download/status GET family (`/backups`, `/exports`, `/export/{job_id}/download`, `/jobs/{job_id}`) to Rust",
            "- The backup shadow owner-boundary truth audit is **not** storage/artifact ownership handoff, **not** backup/export/restore runtime ownership handoff, **not** Phase 5 decommission, and **not** Python retirement.",
            "**not** storage/artifact ownership handoff",
            "**not** backup/export/restore runtime ownership handoff",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Backup shadow owner-boundary truth audit")
    normalized = _normalize(section)
    return {
        "tracks_backup_shadow_owner_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_backup_shadow_owner_truth.py --artifacts-dir .omx/artifacts/backup-shadow-owner-truth-audit",
            "route-owner-manifest-v0.md",
            "deploy-split-review.md",
            "deploy-unit-inventory.md",
            "phase5-decommission-blockers-20260329.md",
            "still keep the backup public-read shadow lane grounded as Rust internal control-plane beneath the exact Rust public `/api/v1/data` ingress rows and executable storage/artifact blocker decomposition.",
        ),
        "keeps_backup_shadow_owner_truth_stop_line": _has_all(
            section,
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove backup/export/restore runtime ownership handoff",
            "does **not** prove broad public `/api` completion",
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


def backup_shadow_owner_current_summary_gates(
    shadow_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not shadow_summary:
        return {
            "backup_shadow_owner_current_ready": False,
            "public_read_shadow_boundary_ready": False,
            "deploy_owner_boundary_ready": False,
            "storage_blocker_decomposition_ready": False,
            "backup_shadow_dependency_chain_ready": False,
            "backup_shadow_nonclaims_preserved": False,
        }

    public_read_shadow_ready = _evidence_ref_ready(
        shadow_summary.get("public_read_shadow_boundary")
    )
    deploy_owner_ready = _evidence_ref_ready(
        shadow_summary.get("deploy_owner_boundary")
    )
    storage_decomposition_ready = _evidence_ref_ready(
        shadow_summary.get("storage_blocker_decomposition")
    )

    stop_line = shadow_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("backup_shadow_owner_truth_ready") is True
        and stop_line.get("public_route_family_matrix_truth_ready") is True
        and stop_line.get("route_owner_manifest_schema_truth_ready") is True
        and stop_line.get("storage_artifact_blocker_truth_ready") is True
        and stop_line.get("route_owner_job_storage_shadow_review_pending") is True
    )

    non_claims = " ".join(shadow_summary.get("non_claims", []))
    nonclaims_preserved = (
        "not restore/import runtime closeout" in non_claims
        and "not storage/artifact ownership handoff" in non_claims
        and "not broad public `/api` completion" in non_claims
        and "not Phase 5 decommission" in non_claims
        and "not Python retirement" in non_claims
    )
    current_ready = (
        public_read_shadow_ready
        and deploy_owner_ready
        and storage_decomposition_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "backup_shadow_owner_current_ready": current_ready,
        "public_read_shadow_boundary_ready": public_read_shadow_ready,
        "deploy_owner_boundary_ready": deploy_owner_ready,
        "storage_blocker_decomposition_ready": storage_decomposition_ready,
        "backup_shadow_dependency_chain_ready": dependency_ready,
        "backup_shadow_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    route_owner_manifest: str,
    deploy_split_review: str,
    deploy_unit_inventory: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
    shadow_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    manifest = audit_route_owner_manifest(route_owner_manifest)
    deploy_review = audit_deploy_split_review(deploy_split_review)
    inventory = audit_deploy_unit_inventory(deploy_unit_inventory)
    phase5 = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    shadow_current = backup_shadow_owner_current_summary_gates(shadow_summary)
    stop_line = {
        "route_owner_manifest_ready": all(manifest.values()),
        "deploy_split_review_ready": all(deploy_review.values()),
        "deploy_unit_inventory_ready": all(inventory.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["backup_shadow_owner_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "backup_shadow_owner_truth_ready" and not ok
    ]
    if stop_line["backup_shadow_owner_truth_ready"]:
        conclusion = (
            "Backup shadow owner-boundary truth is now explicit and executable "
            "across the route-owner manifest, deploy review, deploy inventory, "
            "Phase 5 blocker matrix, README index, and verification map. The "
            "repo keeps backup public-read shadow traffic as Rust internal "
            "control-plane beneath exact Rust public `/api/v1/data` ingress "
            "rows while the Phase 5 blocker matrix still points back to "
            "executable storage/artifact blocker decomposition rather than "
            "implied handoff readiness. Restore/import runtime closeout, "
            "storage ownership, broad `/api` completion, Phase 5 decommission, "
            "and Python retirement remain outside the current scope."
        )
    else:
        conclusion = (
            "Backup shadow owner-boundary truth still drifts across repo-facing "
            "artifacts: " + ", ".join(failing_checks) + "."
        )

    return {
        "files": {
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "deploy_split_review": display_path(DEPLOY_SPLIT_REVIEW),
            "deploy_unit_inventory": display_path(DEPLOY_UNIT_INVENTORY),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "backup_shadow_owner_current_summary": display_path(
                BACKUP_SHADOW_OWNER_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "route_owner_manifest": manifest,
            "deploy_split_review": deploy_review,
            "deploy_unit_inventory": inventory,
            "phase5_blockers": phase5,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "backup_shadow_owner_current": shadow_current,
        },
        "backup_shadow_owner_current": shadow_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether backup public-read shadow owner-boundary truth "
            "stays explicit and non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        deploy_split_review=_read(DEPLOY_SPLIT_REVIEW),
        deploy_unit_inventory=_read(DEPLOY_UNIT_INVENTORY),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        shadow_summary=_read_json_if_exists(BACKUP_SHADOW_OWNER_CURRENT_SUMMARY),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[backup-shadow-owner-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["backup_shadow_owner_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
