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
SHADOW_PACKET = (
    REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
)
JOB_SEMANTICS_ADR = REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
STORAGE_MIGRATION_ADR = (
    REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
PHASE_A_SIGNOFF_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/phase-a-signoff-current/summary.json"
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
        / f"backend-rust-phase-a-signoff-scaffolds-{now_utc_compact()}"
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


def _safe_section(markdown: str, heading: str) -> str:
    try:
        return _section(markdown, heading)
    except ValueError:
        return ""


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


def audit_shadow_packet(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    review_rows = _table_rows(content, "## Approver review metadata scaffold")
    review_row = next(
        (
            row
            for row in review_rows
            if row["Review item"] == "First live shadow sample-set review"
        ),
        None,
    )
    if review_row is None:
        return {
            "shadow_review_metadata_present": False,
            "shadow_review_stays_pending": False,
        }
    return {
        "shadow_review_metadata_present": _has_all(
            review_row["Review owner"],
            "External approver",
            "name not yet recorded in repo",
        )
        and _has_all(
            review_row["Current status"],
            "Review-ready",
            "external review pending",
        )
        and _has_all(
            review_row["Review record to capture"],
            "approver name",
            "review date",
            "verdict",
            "accepted sample sets",
            "blocked sample sets",
        ),
        "shadow_review_stays_pending": _has_all(
            normalized,
            "review-ready packet (approver review pending)",
            "must be described as **review-ready**, not reviewed or approved",
            "remaining blocker is now **approver review**, not missing reviewer-packet preparation",
            "that a live shadow lane has already been approved",
        ),
    }


def audit_job_semantics_adr(content: str) -> dict[str, bool]:
    scaffold = _normalize(_safe_section(content, "## Phase A approval metadata scaffold"))
    scope = _normalize(_safe_section(content, "### Current review scope and explicit exclusions"))
    checklist = _normalize(_safe_section(content, "## Approval checklist"))
    return {
        "job_signoff_metadata_present": _has_all(
            scaffold,
            "approval owner: external approver (name not yet recorded in repo)",
            "approval-ready draft with repo-linked narrow candidate evidence; no external verdict has been recorded",
            "sign-off record to capture: approver name, verdict, date, approved job domains, remaining exclusions, and any required rollback/producer-shutdown follow-ups",
            "requests an explicit approve/block decision on this ADR",
        ),
        "job_signoff_scope_stays_narrow": _has_all(
            scope,
            "current reviewed job-domain scope: the narrow `memory_writeback` candidate lane only",
            "keep broader `memory_rebuild_runtime` scope excluded",
            "keep `backup` / `export` / `restore` worker domains excluded",
            "keep cron-heavy domains",
        )
        and "- [ ] approver names and sign-off recorded" in checklist,
    }


def audit_storage_adr(content: str) -> dict[str, bool]:
    scaffold = _normalize(_safe_section(content, "## Phase A approval metadata scaffold"))
    scope = _normalize(_safe_section(content, "### Current review scope and explicit exclusions"))
    checklist = _normalize(_safe_section(content, "## Approval checklist"))
    return {
        "storage_signoff_metadata_present": _has_all(
            scaffold,
            "approval owner: external approver (name not yet recorded in repo)",
            "approval-ready draft for ownership mapping and compatibility rules",
            "cleaner-handoff / approver sign-off evidence still remain pending",
            "sign-off record to capture: approver name, verdict, date, approved artifact classes, remaining cleanup-handoff preconditions, cleanup-authority stop-line confirmation, same-stack degraded-service stop-line confirmation, same-stack repaired boot/repair context confirmation, same-stack shared-storage visibility confirmation, and any extra artifact compatibility requirements",
            "`scripts/audit_backend_rust_cleanup_authority_truth.py`, `scripts/audit_backend_rust_cleanup_authority_live_evidence.py`, and `docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md` as the current present-state Python-owned cleanup stop line",
            "`blackbox-rust-drill-postgres-1` kept restarting",
            "`blackbox-rust-drill-blackbox-api-1` kept restarting",
            ".omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/",
            "`Running database migrations...` and `/health` 200.",
            "adds the fresh healthy-at-probe refresh plus the current shared-storage visibility evidence",
            "the current Python storage-visible services `blackbox-rust-drill-blackbox-api-1`, `blackbox-rust-drill-blackbox-worker-1`, and `blackbox-rust-drill-blackbox-scheduler-1` plus the current Rust services `blackbox-rust-drill-blackbox-rust-api-1`, `blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1`, and `blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1`",
            "all share the same `/app/backend/storage` bind mount source in `docker inspect`",
        ),
        "storage_signoff_scope_stays_narrow": _has_all(
            scope,
            "current reviewed scope: storage ownership mapping, compatibility rules, and mixed old/new compatibility evidence only",
            "keep backup/export/restore artifact classes excluded",
            "keep uploads/media excluded",
            "keep cleanup authority excluded",
        )
        and "- [ ] approver names and sign-off recorded" in checklist,
    }


def audit_route_owner_packet(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    signoff_rows = _table_rows(content, "## Sign-off tracking scaffold")
    shadow_row = next(
        row
        for row in signoff_rows
        if row["Decision item"] == "First live shadow sample-set review"
    )
    job_row = next(
        row
        for row in signoff_rows
        if row["Decision item"] == "Job semantics ADR"
    )
    storage_row = next(
        row
        for row in signoff_rows
        if row["Decision item"] == "Storage migration ADR"
    )
    return {
        "packet_tracks_pending_signoff_rows": _has_all(
            shadow_row["Current status"],
            "Review-ready packet",
            "approver review pending",
        )
        and _has_all(
            job_row["Current status"],
            "Approval-ready",
            "external verdict pending",
        )
        and _has_all(
            storage_row["Current status"],
            "Approval-ready draft",
            "final external verdict still pending",
        ),
        "packet_tracks_storage_cleanup_evidence_bundle": _has_all(
            storage_row["Repo-side evidence bundle"],
            "`cleanup-authority-live-field-evidence-20260407.md`",
            "`scripts/audit_backend_rust_cleanup_authority_truth.py`",
            "`scripts/audit_backend_rust_cleanup_authority_live_evidence.py`",
            "`rollback-drill-plan.md`",
        )
        and _has_all(
            storage_row["Current status"],
            "cleanup-authority truth stays executable and Python-owned",
            "live field evidence records current worker-backed cleanup execution from the current `blackbox-rust-drill` tmp compose stack",
            "degraded postgres/api siblings",
            "later same-stack repair attempt now records healthy postgres/api recovery for that tmp stack as operational context only",
            "cleaner-handoff proof and final external verdict still pending",
            "fresh refresh now records postgres/api both healthy at probe time",
            "the current Python storage-visible services and the Rust services",
            "all bind-mounting `/app/backend/storage` from `/tmp/blackbox-rust-drill/storage` in `docker inspect`",
        )
        and _has_all(
            storage_row["Sign-off record to capture"],
            "remaining cleanup-handoff preconditions",
            "cleanup-authority stop-line confirmation",
            "same-stack degraded-service stop-line confirmation",
            "same-stack repaired boot/repair context confirmation",
            "same-stack shared-storage visibility confirmation",
        )
        and _has_all(
            storage_row["Exact next action"],
            "both cleanup-authority audits and the live field evidence",
            "keeps that live evidence scoped to the current `blackbox-rust-drill` tmp compose stack plus its degraded-at-probe truth and later same-stack repaired live boot/repair context",
            "adds the fresh healthy-at-probe refresh plus the current shared-storage visibility evidence",
            "keeps the ADR pending until cleaner-handoff proof exists",
        ),
        "packet_keeps_phase_a_stop_line_truthful": _has_all(
            normalized,
            "job semantics ADR approved",
            "storage migration ADR approved",
            "first live shadow sample set reviewed by approver",
            "packet is only **approval-ready**. It must not be described as approved.",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    documents = _normalize(_safe_section(content, "## Documents"))
    execution_addendum = _normalize(_safe_section(content, "## Current execution addendum"))
    return {
        "indexes_phase_a_signoff_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_phase_a_signoff_scaffolds.py`",
            "`first-live-shadow-sample-set-packet-20260328.md`",
            "`job-semantics-adr-template.md`",
            "`storage-migration-adr-template.md`",
            "packet, and job/storage ADRs — including the storage row’s cleanup-authority live field evidence, both cleanup-authority audits, the same-stack degraded-at-probe truth plus the later repaired live boot/repair context, the fresh healthy-at-probe refresh, the current shared-storage visibility evidence, and the still-pending cleaner-handoff gating — so summary layers cannot silently drift into approved-state narration.",
        ),
        "keeps_phase_a_signoff_index_truthful": _has_all(
            documents,
            "first-live-shadow-sample-set-packet-20260328.md",
            "approver review still pending",
            "route-owner-approval-packet-20260328.md",
            "remaining sign-off blockers",
            "job-semantics-adr-template.md",
            "approval-ready draft ADR",
            "storage-migration-adr-template.md",
        )
        and _has_all(
            normalized,
            "packet, and job/storage ADRs — including the storage row’s",
            "cleanup-authority live field evidence, both cleanup-authority audits, the",
            "the same-stack degraded-at-probe truth plus the later repaired live boot/repair context, the fresh healthy-at-probe refresh, the current shared-storage visibility evidence, and the still-pending cleaner-handoff gating — so summary layers cannot silently drift into approved-state narration.",
            "its current `blackbox-rust-drill` tmp compose-stack scope",
            "`storage-migration-adr-template.md` back to executable repo truth, including the storage sign-off row’s live cleanup evidence bundle, its current `blackbox-rust-drill` tmp compose-stack scope, same-stack degraded-at-probe truth plus the later repaired live boot/repair context, the fresh healthy-at-probe refresh, the current Python-vs-Rust storage visibility split, and cleaner-handoff pending action.",
        )
        and _has_all(
            normalized,
            "The Phase A sign-off scaffold audit is **not** external approver sign-off",
            "not** live shadow enablement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    phase_a = _safe_section(content, "## Phase A sign-off scaffold verification")
    normalized = _normalize(phase_a)
    return {
        "tracks_phase_a_signoff_audit_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_phase_a_signoff_scaffolds.py --artifacts-dir .omx/artifacts/phase-a-signoff-scaffolds",
            "including the storage sign-off row’s cleanup-authority live field evidence",
            "its current `blackbox-rust-drill` tmp compose-stack scope",
            "the same-stack degraded-at-probe truth plus the later repaired live boot/repair context",
            "the fresh healthy-at- probe refresh, the current shared-storage visibility evidence, both cleanup-authority audits, and the still-pending cleaner-handoff gating",
        ),
        "keeps_phase_a_signoff_stop_line_truthful": _has_all(
            phase_a,
            "does **not** prove external approver sign-off",
            "does **not** prove live shadow enablement",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove Python retirement",
        ),
    }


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


def phase_a_signoff_current_summary_gates(
    phase_a_signoff_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not phase_a_signoff_summary:
        return {
            "phase_a_signoff_current_ready": False,
            "route_owner_signoff_ready": False,
            "job_semantics_signoff_ready": False,
            "storage_migration_signoff_ready": False,
            "shadow_review_signoff_ready": False,
            "phase_a_signoff_dependency_chain_ready": False,
            "phase_a_signoff_nonclaims_preserved": False,
        }

    route_owner_ready = _approval_ref_ready(
        phase_a_signoff_summary.get("route_owner_signoff")
    )
    job_ready = _approval_ref_ready(
        phase_a_signoff_summary.get("job_semantics_signoff")
    )
    storage_ready = _approval_ref_ready(
        phase_a_signoff_summary.get("storage_migration_signoff")
    )
    shadow_ready = _approval_ref_ready(
        phase_a_signoff_summary.get("shadow_review_signoff")
    )

    stop_line = phase_a_signoff_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("phase_a_scaffolds_ready") is True
        and stop_line.get("route_owner_packet_ready") is True
        and stop_line.get("shadow_packet_ready") is True
        and stop_line.get("job_semantics_adr_ready") is True
        and stop_line.get("storage_migration_adr_ready") is True
    )

    non_claims = " ".join(phase_a_signoff_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove live shadow enablement." in non_claims
        and "It does not prove broad public /api cutover." in non_claims
        and "It does not prove storage/artifact ownership handoff." in non_claims
        and "It does not prove Phase 5 decommission." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        route_owner_ready
        and job_ready
        and storage_ready
        and shadow_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "phase_a_signoff_current_ready": current_ready,
        "route_owner_signoff_ready": route_owner_ready,
        "job_semantics_signoff_ready": job_ready,
        "storage_migration_signoff_ready": storage_ready,
        "shadow_review_signoff_ready": shadow_ready,
        "phase_a_signoff_dependency_chain_ready": dependency_ready,
        "phase_a_signoff_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    route_owner_approval_packet: str,
    shadow_packet: str,
    job_semantics_adr: str,
    storage_migration_adr: str,
    backend_rust_readme: str,
    verification_evidence: str,
    phase_a_signoff_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    route_owner = audit_route_owner_packet(route_owner_approval_packet)
    shadow = audit_shadow_packet(shadow_packet)
    job = audit_job_semantics_adr(job_semantics_adr)
    storage = audit_storage_adr(storage_migration_adr)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    phase_a_signoff_current = phase_a_signoff_current_summary_gates(
        phase_a_signoff_summary
    )

    stop_line = {
        "route_owner_packet_ready": all(route_owner.values()),
        "shadow_packet_ready": all(shadow.values()),
        "job_semantics_adr_ready": all(job.values()),
        "storage_migration_adr_ready": all(storage.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["phase_a_signoff_scaffolds_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "phase_a_signoff_scaffolds_ready" and not ok
    ]
    if stop_line["phase_a_signoff_scaffolds_ready"]:
        conclusion = (
            "Phase A sign-off scaffolds are now explicit and executable across "
            "the route-owner packet, shadow review packet, job/storage ADRs, "
            "README index, and verification map. The repo truthfully keeps "
            "external approver sign-off, live shadow enablement, broad public "
            "`/api` cutover, and Python retirement outside the current scope."
        )
    else:
        conclusion = (
            "Phase A sign-off scaffolds still drift across repo-facing "
            "artifacts: " + ", ".join(failing_checks) + "."
        )

    return {
        "files": {
            "route_owner_approval_packet": display_path(ROUTE_OWNER_APPROVAL_PACKET),
            "shadow_packet": display_path(SHADOW_PACKET),
            "job_semantics_adr": display_path(JOB_SEMANTICS_ADR),
            "storage_migration_adr": display_path(STORAGE_MIGRATION_ADR),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "phase_a_signoff_current_summary": display_path(
                PHASE_A_SIGNOFF_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "route_owner_approval_packet": route_owner,
            "shadow_packet": shadow,
            "job_semantics_adr": job,
            "storage_migration_adr": storage,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "phase_a_signoff_current": phase_a_signoff_current,
        },
        "phase_a_signoff_current": phase_a_signoff_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether Phase A sign-off scaffolds remain explicit and "
            "truthful across approval/review artifacts."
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
        route_owner_approval_packet=_read(ROUTE_OWNER_APPROVAL_PACKET),
        shadow_packet=_read(SHADOW_PACKET),
        job_semantics_adr=_read(JOB_SEMANTICS_ADR),
        storage_migration_adr=_read(STORAGE_MIGRATION_ADR),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        phase_a_signoff_summary=_read_json_if_exists(PHASE_A_SIGNOFF_CURRENT_SUMMARY),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[phase-a-signoff-scaffolds] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["phase_a_signoff_scaffolds_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
