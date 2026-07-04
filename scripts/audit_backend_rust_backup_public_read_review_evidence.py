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
        / f"backend-rust-backup-public-read-review-evidence-{now_utc_compact()}"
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


def audit_route_owner_approval_packet(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    artifact_rows = _table_rows(content, "## Included artifacts")
    signoff_rows = _table_rows(content, "## Sign-off tracking scaffold")
    reviewer_ask = _normalize(_section(content, "## Current reviewer ask"))
    hard_stop = _normalize(_section(content, "## Hard stop line"))
    backup_artifact_row = next(
        (
            row
            for row in artifact_rows
            if row["Artifact"]
            == "`audit_backend_rust_backup_public_read_hybrid_truth.py`"
        ),
        None,
    )
    backup_signoff_row = next(
        (
            row
            for row in signoff_rows
            if row["Decision item"] == "Backup public-read GET-family hybrid closeout"
        ),
        None,
    )
    if backup_artifact_row is None or backup_signoff_row is None:
        return {
            "includes_backup_truth_audit_artifact": False,
            "includes_backup_truth_audit_in_evidence_bundle": False,
            "keeps_backup_review_narrow": False,
        }
    return {
        "includes_backup_truth_audit_artifact": (
            backup_artifact_row["Current status"] == "repo-backed truth audit"
            and "narrow gateway boundary" in backup_artifact_row["Purpose"]
            and "`BACKUP_READ_API_UPSTREAM` / `DEFAULT_API_UPSTREAM` split"
            in backup_artifact_row["Purpose"]
            and "no mounted Python /api/v1/data public ingress rollback target"
            in backup_artifact_row["Purpose"]
        ),
        "includes_backup_truth_audit_in_evidence_bundle": _has_all(
            backup_signoff_row["Repo-side evidence bundle"],
            "`route-owner-manifest-v0.md`",
            "`public-backup-read-gateway-verification.md`",
            "`control-plane-rollback-runbook.md`",
            "`audit_backend_rust_backup_public_read_hybrid_truth.py`",
        ),
        "keeps_backup_review_narrow": _has_all(
            backup_signoff_row["Current status"],
            "review scope, no-mounted-public-ingress rollback expectation, and the explicit no-write/no-runtime/no-storage boundary are still pending sign-off",
        )
        and _has_all(
            backup_signoff_row["Sign-off record to capture"],
            "approved backup public-read GET scope",
            "no-mounted-public-ingress rollback expectation",
            "remaining write/runtime/storage stop-lines",
        )
        and "without widening it into backup/export/restore write handoff outside exact public ingress rows, restore/import runtime closeout, storage/artifact transfer, or broad public `/api` cutover"
        in backup_signoff_row["Exact next action"]
        and _has_all(
            reviewer_ask,
            "backup public-read GET-family hybrid boundary",
            "has no mounted Python `/api/v1/data` public ingress rollback target",
            "does not imply backup/export/restore write handoff",
            "restore/import runtime closeout",
            "storage/artifact transfer",
            "broad public `/api` cutover",
        )
        and _has_all(
            hard_stop,
            "backup/export/restore write ownership handoff",
            "restore/import runtime closeout",
            "storage/artifact ownership handoff",
            "Python retirement / Phase 5 decommission",
        )
        and "backup public-read GET-family hybrid route-family" not in normalized,
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    truthful_statement = _normalize(_section(content, "## Truthful current statement"))
    return {
        "includes_backup_review_truth_artifact": _has_all(
            normalized,
            "docs/backend-rust/public-backup-read-gateway-verification.md",
            "scripts/audit_backend_rust_backup_public_read_hybrid_truth.py",
        ),
        "keeps_phase5_stop_line_narrow": _has_all(
            truthful_statement,
            "explicit operator checklist and opt-in smoke coverage",
            "route-family-specific confidence only",
            "not write/download/storage handoff or Phase 5 proof",
        )
        and _has_all(
            normalized,
            "completed Phase 5 Python decommission",
        ),
    }


def audit_backend_rust_readme(content: str) -> dict[str, bool]:
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    backup_status = _normalize(
        _section(content, "## Current backup public-read route-family status")
    )
    return {
        "indexes_backup_review_evidence": _has_all(
            execution_addendum,
            "`route-owner-approval-packet-20260328.md`",
            "`audit_backend_rust_backup_public_read_hybrid_truth.py`",
            "separate reviewer-facing closeout item",
            "`BACKUP_READ_API_UPSTREAM` / rollback scope",
        ),
        "keeps_backup_review_index_narrow": _has_all(
            backup_status,
            "route-family-specific confidence only",
            "The backup public-read/download/status GET truth audit is **not** broad public `/api`",
            "**not** POST backup/export/restore/import ownership outside exact trigger exceptions",
            "**not** restore/import runtime closeout",
            "**not** scheduler/runtime handoff",
            "**not** storage/artifact ownership handoff",
            "**not** Phase 5 decommission",
            "**not** Python retirement.",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Backup public-read reviewer-facing evidence audit")
    normalized = _normalize(section)
    return {
        "tracks_backup_review_evidence_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_backup_public_read_review_evidence.py --artifacts-dir .omx/artifacts/backup-public-read-review-evidence-audit",
            "route-owner-approval-packet-20260328.md",
            "phase5-decommission-blockers-20260329.md",
            "README.md",
            "backup public-read hybrid truth",
        ),
        "keeps_verification_stop_line_narrow": _has_all(
            section,
            "it does **not** prove backup/export/restore write ownership handoff",
            "it does **not** prove restore/import runtime closeout",
            "it does **not** prove storage/artifact ownership handoff",
            "it does **not** prove broad public `/api` cutover",
            "it does **not** prove Phase 5 decommission",
            "it does **not** prove Python retirement",
        ),
    }


def build_summary(
    *,
    route_owner_approval_packet: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, Any]:
    packet = audit_route_owner_approval_packet(route_owner_approval_packet)
    blockers = audit_phase5_blockers(phase5_blockers)
    readme = audit_backend_rust_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    stop_line = {
        "route_owner_approval_packet_ready": all(packet.values()),
        "phase5_blocker_matrix_ready": all(blockers.values()),
        "readme_index_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["backup_public_read_review_evidence_audit_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "backup_public_read_review_evidence_audit_ready" and not ok
    ]
    if stop_line["backup_public_read_review_evidence_audit_ready"]:
        conclusion = (
            "Reviewer-facing backup public-read evidence is now explicit and executable across the packet, blocker, README index, "
            "and verification map: the backup public-read hybrid truth stays narrow, names the no-mounted-public-ingress rollback boundary, and remains distinct from "
            "backup/export/restore write handoff outside exact public ingress rows, restore/import runtime closeout, storage/artifact transfer, broad public `/api` cutover, "
            "Phase 5 decommission, or Python retirement."
        )
    else:
        conclusion = (
            "Reviewer-facing backup public-read evidence still drifts across approval/blocker artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "route_owner_approval_packet": display_path(ROUTE_OWNER_APPROVAL_PACKET),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "route_owner_approval_packet": packet,
            "phase5_blockers": blockers,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
        },
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether reviewer-facing backup public-read approval/blocker artifacts explicitly carry the repo-backed hybrid truth."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        route_owner_approval_packet=_read(ROUTE_OWNER_APPROVAL_PACKET),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[backup-public-read-review-evidence-audit] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["backup_public_read_review_evidence_audit_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
