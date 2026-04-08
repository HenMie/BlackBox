#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
LIVE_FIELD_EVIDENCE = (
    REPO_ROOT / "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md"
)
STORAGE_MIGRATION_ADR = (
    REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
)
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
        / f"backend-rust-cleanup-authority-live-evidence-audit-{now_utc_compact()}"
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


def audit_live_doc(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "live_doc_records_python_owned_cleanup_only": _has_all(
            normalized,
            "Status: recorded live field evidence for Python-owned cleanup authority only",
            "current Python worker-backed cleanup execution against mounted storage",
            "The recorded probe is specific to the current `blackbox-rust-drill` tmp compose stack rather than a generic claim about every compose shape.",
            "`cleanup_old_backups`",
            "`cleanup_old_exports`",
            "`app.services.backup_catalog`",
            "worker container: `blackbox-rust-drill-blackbox-worker-1`",
            "compose project: `blackbox-rust-drill`",
            "compose override file (from container metadata): `/tmp/blackbox-rust-drill.override.yml`",
            "compose env file (from container metadata): `/tmp/blackbox-rust-drill.env`",
            "runtime role: `worker`",
            "host storage mount source: `/tmp/blackbox-rust-drill/storage`",
            "storage path inside the container: `/app/backend/storage`",
            "deleted 3 old backup archives and 2 old export archives",
            "`blackbox-rust-drill-postgres-1` was still restarting",
            "`initdb: error: directory \"/var/lib/postgresql/data\" exists but is not empty`",
            "`blackbox-rust-drill-blackbox-api-1` was still restarting",
            "`socket.gaierror: [Errno -2] Name or service not known`",
            "Later same-stack repair follow-up:",
            ".omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/",
            "Fresh same-stack refresh:",
            ".omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/",
            "A later same-stack repair attempt is now also recorded under",
            "`postgres_bootstrap_recovery`, `same_stack_api_recovery`",
            "The same repair log then recorded:",
            "restarting before the repair attempt",
            "`Running database migrations...` during the later `blackbox-api` boot",
            "`/health` returning `200 OK`",
            "both healthy",
            "same-stack repaired live boot/repair evidence",
            "A fresh same-stack refresh is now also recorded under",
            "`blackbox-rust-drill-postgres-1` was `running` with docker inspect health `healthy`",
            "its bind mount source `/tmp/blackbox-rust-drill/postgres` now included `PG_VERSION`",
            "current postgres log tail still retained the historical",
            "`blackbox-rust-drill-blackbox-api-1` was `running` with docker inspect health `healthy`",
            "current API log tail no longer included",
            "the current Python storage-visible services `blackbox-rust-drill-blackbox-api-1`, `blackbox-rust-drill-blackbox-worker-1`, and `blackbox-rust-drill-blackbox-scheduler-1` still bind-mounted",
            "the current Rust services `blackbox-rust-drill-blackbox-rust-api-1`, `blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1`, and `blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1` had no",
            "`/app/backend/storage` bind mount in `docker inspect`",
            ".omx/artifacts/cleanup-live-field-evidence-20260408-mainline/summary.json",
            "`rollback_support_assessment.truthful_same_stack_cleanup_rollback_supported = false`",
            "It does **not** prove cleanup rollback support for this same stack because:",
            "Python services keep the `/app/backend/storage` bind mount",
            "Rust services in the same stack still lack that mount",
            "this runner still proves present-state cleanup execution only, not cleanup-handoff and not a rollback-capable control plane",
            "Ready-now next steps stay narrow:",
            "use this runner only to refresh present-state Python cleanup authority evidence for the current `blackbox-rust-drill` stack",
            "do not present the current `blackbox-rust-drill` stack as cleanup rollback-capable until a Rust cleanup runtime in the same stack has a verified `/app/backend/storage` path plus an explicit cleanup-owner switch",
            "record a dedicated cleanup-handoff rollback drill artifact instead of reusing this present-state cleanup probe as rollback proof",
            "`same_stack_broad_health_proof`, `cleanup_handoff_proof_completion`,",
            "This recorded field evidence does **not** prove:",
            "cleanup-handoff / old-cleaner-disablement proof completion",
            "storage/artifact ownership handoff",
            "external approver sign-off",
            "broad public `/api` cutover",
            "Phase 5 decommission",
            "Python retirement",
        ),
    }


def audit_storage_adr(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "storage_adr_points_at_live_cleanup_field_evidence": _has_all(
            normalized,
            "`docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md` now records a live worker-container probe proving that `cleanup_old_backups` and `cleanup_old_exports` still execute from Python `app.services.backup_catalog` against mounted storage.",
            "That evidence proves present Python ownership only; it does **not** prove old-cleaner disablement, cleaner-handoff completion, artifact ownership transfer, or approver sign-off.",
            ".omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/",
            "postgres/api both healthy at probe time",
            "postgres logs still retained the historical initdb line",
            "current API tail no longer showed `socket.gaierror: [Errno -2] Name or service not known`",
        ),
    }


def audit_packet(content: str) -> dict[str, bool]:
    included_rows = _table_rows(content, "## Included artifacts")
    live_row = next(
        (
            row
            for row in included_rows
            if row["Artifact"] == "`cleanup-authority-live-field-evidence-20260407.md`"
        ),
        None,
    )
    signoff_rows = _table_rows(content, "## Sign-off tracking scaffold")
    storage_row = next(
        (row for row in signoff_rows if row["Decision item"] == "Storage migration ADR"),
        None,
    )
    return {
        "packet_indexes_live_cleanup_field_evidence": (
            live_row is not None
            and storage_row is not None
            and live_row["Artifact"]
            == "`cleanup-authority-live-field-evidence-20260407.md`"
            and storage_row["Decision item"] == "Storage migration ADR"
        )
        and (
            live_row["Current status"] == "recorded live field evidence"
            and "current Python worker-backed cleanup execution" in live_row["Purpose"]
            and _has_all(
                storage_row["Repo-side evidence bundle"],
                "`cleanup-authority-live-field-evidence-20260407.md`",
                "`scripts/audit_backend_rust_cleanup_authority_live_evidence.py`",
            )
            and _has_all(
                storage_row["Current status"],
                "live field evidence records current worker-backed cleanup execution",
                "fresh refresh now records postgres/api both healthy at probe time",
                "cleaner-handoff proof and final external verdict still pending",
            )
            and _has_all(
                storage_row["Exact next action"],
                "includes the new compatibility drill plus both cleanup-authority audits and the live field evidence in the packet",
                "fresh healthy-at-probe refresh",
                "keeps the ADR pending until cleaner-handoff proof exists",
            )
        ),
    }


def audit_phase5(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    truthful_statement = _normalize(_section(content, "## Truthful current statement"))
    return {
        "phase5_indexes_live_cleanup_field_evidence": _has_all(
            normalized,
            "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md",
            "scripts/audit_backend_rust_cleanup_authority_live_evidence.py",
        )
        and _has_all(
            truthful_statement,
            "The cleanup-authority live field evidence now records current Python worker-backed cleanup execution against live storage mounts, but that evidence proves present Python ownership only, not cleaner-handoff / old-cleaner-disablement proof completion or storage/artifact handoff.",
            "That recorded probe is specific to the current `blackbox-rust-drill` tmp compose stack, whose worker bind-mounts `/tmp/blackbox-rust-drill/storage` into `/app/backend/storage`.",
            "`blackbox-rust-drill-postgres-1` kept restarting with `initdb: error: directory \"/var/lib/postgresql/data\" exists but is not empty`",
            "`blackbox-rust-drill-blackbox-api-1` kept restarting with `socket.gaierror: [Errno -2] Name or service not known` in the current log tail.",
            ".omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/",
            "re-materialized `/tmp/blackbox-rust-drill.env` and `/tmp/blackbox-rust-drill.override.yml`",
            "`postgres_bootstrap_recovery`, `same_stack_api_recovery`",
            "`Running database migrations...` and `/health` 200",
            "same-stack operational context only, not cleanup-handoff / storage-artifact handoff / Phase 5 proof.",
            ".omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/",
            "were both `running` with docker inspect health `healthy`",
            "postgres logs still retained the historical",
            "while the current API tail no longer showed",
            "That fresher operational context is still cleanup-authority evidence only, not cleanup-handoff / storage-artifact handoff / Phase 5 proof.",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "readme_indexes_live_cleanup_field_evidence": _has_all(
            execution_addendum,
            "`cleanup-authority-live-field-evidence-20260407.md`",
            "`audit_backend_rust_cleanup_authority_live_evidence.py`",
            "current Python worker-backed cleanup execution",
            "present-state Python ownership only",
            "That recorded probe is specific to the current `blackbox-rust-drill` tmp compose stack, whose worker bind-mounts `/tmp/blackbox-rust-drill/storage` into `/app/backend/storage`.",
            "`blackbox-rust-drill-postgres-1` kept restarting",
            "`blackbox-rust-drill-blackbox-api-1` kept restarting",
            "not broad stack-health or cleanup-handoff proof",
            "29d. A later same-stack repair attempt now also lives under `.omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/`",
            "`Running database migrations...` and `/health` 200",
            "29e. A fresh same-stack refresh now also lives under `.omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/`",
            "were both `running` with docker inspect health `healthy`",
            "current API tail no longer showed",
            "same-stack operational context is still not cleanup-handoff, not storage/artifact handoff, and not Phase 5 proof.",
        ),
        "readme_keeps_live_cleanup_nonclaims_explicit": _has_all(
            normalized,
            "The cleanup-authority live field evidence plus its same-stack repaired live boot/repair follow-up plus the fresh healthy-at-probe refresh are **not** cleanup-handoff / old-cleaner-disablement proof completion",
            "**not** storage/artifact ownership handoff",
            "**not** external approver sign-off",
            "**not** broad public `/api` cutover",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification(content: str) -> dict[str, bool]:
    section = _section(content, "## Cleanup-authority live field evidence audit")
    normalized = _normalize(section)
    return {
        "verification_indexes_live_cleanup_evidence_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_cleanup_authority_live_evidence.py --artifacts-dir .omx/artifacts/cleanup-authority-live-evidence-audit",
            "cleanup-authority-live-field-evidence-20260407.md",
            "storage-migration-adr-template.md",
            "route-owner-approval-packet-20260328.md",
            "phase5-decommission-blockers-20260329.md",
            "README.md",
            "verification-evidence.md",
            "That recorded probe is specific to the current `blackbox-rust-drill` tmp compose stack, whose worker bind-mounts `/tmp/blackbox-rust-drill/storage` into `/app/backend/storage`.",
            "`blackbox-rust-drill-postgres-1` kept restarting with `initdb: error: directory \"/var/lib/postgresql/data\" exists but is not empty`",
            "`blackbox-rust-drill-blackbox-api-1` kept restarting with `socket.gaierror: [Errno -2] Name or service not known` in the current log tail.",
            ".omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/",
            "re-materialized `/tmp/blackbox-rust-drill.env` and `/tmp/blackbox-rust-drill.override.yml`",
            "`Running database migrations...` and `/health` 200.",
            ".omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/",
            "were both `running` with docker inspect health `healthy`",
            "postgres logs still retained the historical",
            "current API tail no longer showed",
            "This verification maps cleanup-authority live field evidence only:",
        )
        and _has_all(
            section,
            "does **not** prove cleanup-handoff / old-cleaner-disablement proof completion",
            "does **not** prove any Rust cleanup path",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove external approver sign-off",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }


def build_summary(
    *,
    live_field_evidence: str,
    storage_migration_adr: str,
    route_owner_approval_packet: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, Any]:
    live_doc = audit_live_doc(live_field_evidence)
    storage_adr = audit_storage_adr(storage_migration_adr)
    packet = audit_packet(route_owner_approval_packet)
    phase5 = audit_phase5(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification(verification_evidence)

    stop_line = {
        "live_field_evidence_ready": all(live_doc.values()),
        "storage_migration_adr_ready": all(storage_adr.values()),
        "route_owner_approval_packet_ready": all(packet.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["cleanup_authority_live_evidence_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "cleanup_authority_live_evidence_ready" and not ok
    ]
    if stop_line["cleanup_authority_live_evidence_ready"]:
        conclusion = (
            "Cleanup-authority live field evidence is now explicit and executable across "
            "the recorded live probe, storage ADR, route-owner packet, Phase 5 blocker "
            "matrix, README index, and verification map. The repo keeps that evidence "
            "framed as present-state Python-owned cleanup only rather than handoff or "
            "decommission proof."
        )
    else:
        conclusion = (
            "Cleanup-authority live field evidence still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "live_field_evidence": display_path(LIVE_FIELD_EVIDENCE),
            "storage_migration_adr": display_path(STORAGE_MIGRATION_ADR),
            "route_owner_approval_packet": display_path(ROUTE_OWNER_APPROVAL_PACKET),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "live_field_evidence": live_doc,
            "storage_migration_adr": storage_adr,
            "route_owner_approval_packet": packet,
            "phase5_blockers": phase5,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
        },
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether cleanup-authority live field evidence stays explicit and "
            "non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path)
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        live_field_evidence=LIVE_FIELD_EVIDENCE.read_text(),
        storage_migration_adr=STORAGE_MIGRATION_ADR.read_text(),
        route_owner_approval_packet=ROUTE_OWNER_APPROVAL_PACKET.read_text(),
        phase5_blockers=PHASE5_BLOCKERS.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"[cleanup-authority-live-evidence-audit] wrote {display_path(summary_path)}")
    return 0 if summary["stop_line"]["cleanup_authority_live_evidence_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
