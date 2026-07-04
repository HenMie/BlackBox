#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
ROUTE_OWNER_APPROVAL_PACKET = (
    REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
)
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
PUBLIC_BACKUP_READ_VERIFICATION = (
    REPO_ROOT / "docs/backend-rust/public-backup-read-gateway-verification.md"
)
LIVE_ROLLBACK_DRILL = (
    REPO_ROOT / "docs/backend-rust/backup-public-read-live-rollback-drill-20260406.md"
)
DEDICATED_ROLLBACK_STACK = "`blackbox-backup-read-rollback-drill`"
BASELINE_ENV = "`compose-effective-baseline.env`"
ROLLBACK_ENV = "`compose-effective-rollback.env`"
GATEWAY_ORIGIN = "`http://127.0.0.1:4301`"
DISTINCT_FROM_TMP_PROBE = (
    "distinct from the current `blackbox-rust-drill` tmp cleanup probe"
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
        / f"backend-rust-backup-public-read-live-rollback-audit-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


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


def audit_live_drill(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "records_route_family_specific_live_rollback": _has_all(
            normalized,
            "Status: recorded live rollback drill for the narrow backup public-read GET-family hybrid only",
            "gateway-only `--no-deps --force-recreate blackbox-gateway` control-plane change",
            "Only `blackbox-gateway` changed container id across the recorded rollback and restore",
            "`GET /api/v1/data/backups`",
            "`GET /api/v1/data/exports`",
            "`GET /api/v1/data/jobs/{job_id}`",
            "This recorded drill proves:",
            "route-family-specific live rollback/restore confidence",
            "This recorded drill does **not** prove:",
            "backup/export/restore write ownership handoff",
            "download/file-serving handoff",
            "storage/artifact ownership handoff",
            "Phase 5 Python retirement",
            DEDICATED_ROLLBACK_STACK,
            BASELINE_ENV,
            ROLLBACK_ENV,
            GATEWAY_ORIGIN,
            DISTINCT_FROM_TMP_PROBE,
        ),
    }


def audit_packet(content: str) -> dict[str, bool]:
    included_rows = _table_rows(content, "## Included artifacts")
    signoff_rows = _table_rows(content, "## Sign-off tracking scaffold")
    live_drill_row = next(
        row
        for row in included_rows
        if row["Artifact"] == "`backup-public-read-live-rollback-drill-20260406.md`"
    )
    backup_signoff_row = next(
        row
        for row in signoff_rows
        if row["Decision item"] == "Backup public-read GET-family hybrid closeout"
    )
    return {
        "packet_indexes_live_rollback_drill": (
            live_drill_row["Current status"] == "recorded historical live drill"
            and "historical narrow backup public-read GET-family Python rollback / Rust restore drill"
            in live_drill_row["Purpose"]
            and "route-family-specific artifact-local evidence"
            in live_drill_row["Purpose"]
            and "`backup-public-read-live-rollback-drill-20260406.md`"
            in backup_signoff_row["Repo-side evidence bundle"]
        )
        and _has_all(
            backup_signoff_row["Current status"],
            "historical route-family rollback / restore evidence recorded",
            "blackbox-backup-read-rollback-drill",
            "compose-effective-baseline.env",
            "compose-effective-rollback.env",
            "http://127.0.0.1:4301",
            "distinct from the current `blackbox-rust-drill` tmp cleanup probe",
        )
        and _has_all(
            backup_signoff_row["Exact next action"],
            "historical route-family-specific rollback evidence only",
            "backup/export/restore write handoff outside exact public ingress rows",
            "restore/import runtime closeout",
            "storage/artifact transfer",
            "blackbox-backup-read-rollback-drill",
            "distinct from the current `blackbox-rust-drill` tmp cleanup probe",
        ),
    }


def audit_phase5(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    truthful_statement = _normalize(_section(content, "## Truthful current statement"))
    return {
        "phase5_indexes_live_rollback_without_broadening": _has_all(
            normalized,
            "docs/backend-rust/backup-public-read-live-rollback-drill-20260406.md",
        )
        and _has_all(
            truthful_statement,
            "backup public-read live rollback drill now records a gateway-only Rust → Python rollback and Rust restore for the narrow GET-family hybrid",
            "route-family-specific live rollback confidence only",
            "not write/download/storage handoff or Phase 5 proof",
            "blackbox-backup-read-rollback-drill",
            "compose-effective-baseline.env",
            "compose-effective-rollback.env",
            "http://127.0.0.1:4301",
            "distinct from the current `blackbox-rust-drill` tmp cleanup probe",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    backup_status = _normalize(_section(content, "## Current backup public-read route-family status"))
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "readme_indexes_live_rollback_drill": _has_all(
            execution_addendum,
            "`backup-public-read-live-rollback-drill-20260406.md`",
            "gateway-only rollback/restore evidence",
            "blackbox-backup-read-rollback-drill",
            "compose-effective-baseline.env",
            "compose-effective-rollback.env",
            "distinct from the current `blackbox-rust-drill` tmp cleanup probe",
        )
        and _has_all(
            backup_status,
            "`backup-public-read-live-rollback-drill-20260406.md` records a real gateway-only rollback to Python and restore to Rust for this same GET-family hybrid",
            "route-family-specific live rollback confidence only",
            "blackbox-backup-read-rollback-drill",
            "compose-effective-baseline.env",
            "compose-effective-rollback.env",
            "distinct from the current `blackbox-rust-drill` tmp cleanup probe",
            "**not** backup/export/restore write ownership handoff",
            "**not** full storage/artifact handoff",
            "**not** storage/artifact ownership handoff",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification(content: str) -> dict[str, bool]:
    section = _section(content, "## Backup public-read live rollback drill audit")
    normalized = _normalize(section)
    return {
        "verification_indexes_live_rollback_audit": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_backup_public_read_live_rollback.py --artifacts-dir .omx/artifacts/backup-public-read-live-rollback-audit",
            "backup-public-read-live-rollback-drill-20260406.md",
            "route-owner-approval-packet-20260328.md",
            "phase5-decommission-blockers-20260329.md",
            "README.md",
            "blackbox-backup-read-rollback-drill",
            "compose-effective-baseline.env",
            "compose-effective-rollback.env",
            "http://127.0.0.1:4301",
            "distinct from the current `blackbox-rust-drill` tmp cleanup probe",
        )
        and _has_all(
            section,
            "does **not** prove backup/export/restore write ownership handoff",
            "does **not** prove `GET /api/v1/data/export/{job_id}/download` / file-serving handoff",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }


def audit_operator_checklist(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "operator_checklist_points_to_recorded_drill": _has_all(
            normalized,
            "Recorded live field evidence now exists at",
            "backup-public-read-live-rollback-drill-20260406.md",
            "route-family-specific rollback/restore proof only",
            "blackbox-backup-read-rollback-drill",
            "compose-effective-baseline.env",
            "compose-effective-rollback.env",
            "http://127.0.0.1:4301",
            "distinct from the current `blackbox-rust-drill` tmp cleanup probe",
        ),
    }


def build_summary(
    *,
    live_rollback_drill: str,
    route_owner_approval_packet: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
    operator_checklist: str,
) -> dict[str, Any]:
    drill = audit_live_drill(live_rollback_drill)
    packet = audit_packet(route_owner_approval_packet)
    phase5 = audit_phase5(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification(verification_evidence)
    checklist = audit_operator_checklist(operator_checklist)

    stop_line = {
        "live_rollback_drill_ready": all(drill.values()),
        "route_owner_approval_packet_ready": all(packet.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
        "operator_checklist_ready": all(checklist.values()),
    }
    stop_line["backup_public_read_live_rollback_audit_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "backup_public_read_live_rollback_audit_ready" and not ok
    ]
    if stop_line["backup_public_read_live_rollback_audit_ready"]:
        conclusion = (
            "Backup public-read live rollback evidence is now explicit and executable across the recorded drill, packet, blocker matrix, README index, operator checklist, and verification map, with the rollback record pinned to the dedicated artifact-local `blackbox-backup-read-rollback-drill` stack rather than the current tmp cleanup probe, without overstating write/download/storage handoff, broad public `/api` cutover, Phase 5 decommission, or Python retirement."
        )
    else:
        conclusion = (
            "Backup public-read live rollback evidence still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "live_rollback_drill": display_path(LIVE_ROLLBACK_DRILL),
            "route_owner_approval_packet": display_path(ROUTE_OWNER_APPROVAL_PACKET),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "operator_checklist": display_path(PUBLIC_BACKUP_READ_VERIFICATION),
        },
        "checks": {
            "live_rollback_drill": drill,
            "route_owner_approval_packet": packet,
            "phase5_blockers": phase5,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "operator_checklist": checklist,
        },
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether backup public-read live rollback evidence stays explicit and non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        live_rollback_drill=LIVE_ROLLBACK_DRILL.read_text(),
        route_owner_approval_packet=ROUTE_OWNER_APPROVAL_PACKET.read_text(),
        phase5_blockers=PHASE5_BLOCKERS.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        operator_checklist=PUBLIC_BACKUP_READ_VERIFICATION.read_text(),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"[backup-public-read-live-rollback-audit] wrote {display_path(summary_path)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
