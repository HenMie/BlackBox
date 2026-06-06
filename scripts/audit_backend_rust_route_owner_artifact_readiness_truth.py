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
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
CONTROL_PLANE_RUNBOOK = REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
ROLLBACK_DRILL_PLAN = REPO_ROOT / "docs/backend-rust/rollback-drill-plan.md"
ROUTE_OWNER_SWITCH_LIVE_EXERCISE = (
    REPO_ROOT / "docs/backend-rust/route-owner-switch-live-exercise-20260328.md"
)
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
ROUTE_OWNER_APPROVAL_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/route-owner-approval-current/summary.json"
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
        / f"backend-rust-route-owner-artifact-readiness-truth-{now_utc_compact()}"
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


def audit_route_owner_packet(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    readiness_rows = _table_rows(content, "## Current repo-side readiness summary")
    route_owner_ready_row = next(
        row
        for row in readiness_rows
        if row["Decision area"] == "Route-owner / rollback-owner artifact set"
    )
    signoff_rows = _table_rows(content, "## Sign-off tracking scaffold")
    route_owner_signoff_row = next(
        row
        for row in signoff_rows
        if row["Decision item"] == "Route-owner / rollback-owner artifact set"
    )
    storage_signoff_row = next(
        row
        for row in signoff_rows
        if row["Decision item"] == "Storage migration ADR"
    )
    return {
        "tracks_route_owner_artifact_set_as_pending_only": _has_all(
            normalized,
            "Status: approval-ready packet (external sign-off pending)",
            "This packet is **not** the approval itself.",
            "- [ ] route-owner / rollback-owner artifact approved",
            "Until the sign-off fields above are filled with a real approver name, verdict, and date, this packet is only **approval-ready**. It must not be described as approved.",
        )
        and _has_all(
            route_owner_ready_row["Remaining repo-side blocker"],
            "external approver identity and verdict are still missing",
            "auth gateway hybrid now also needs to be explicitly frozen into the reviewed scope",
        )
        and _has_all(
            route_owner_ready_row["Why this still matters in Phase A"],
            "must not mark anything broadly approved yet",
        ),
        "tracks_route_owner_evidence_bundle_and_next_action": _has_all(
            route_owner_signoff_row["Repo-side evidence bundle"],
            "`route-owner-manifest-v0.md`",
            "`control-plane-rollback-runbook.md`",
            "`rollback-drill-plan.md`",
            "`route-owner-switch-live-exercise-20260328.md`",
        )
        and _has_all(
            route_owner_signoff_row["Current status"],
            "Approval-ready",
            "external verdict pending",
        )
        and _has_all(
            route_owner_signoff_row["Exact next action"],
            "explicit approve/block decision",
            "current narrow candidate-write artifact set",
        ),
        "tracks_storage_signoff_row_repaired_context_as_pending_only": _has_all(
            storage_signoff_row["Current status"],
            "Approval-ready draft",
            "the same stack had degraded postgres/api siblings during that cleanup probe",
            "a later same-stack repair attempt now records healthy postgres/api recovery for that tmp stack as operational context only",
            "cleaner-handoff proof and final external verdict still pending",
        )
        and _has_all(
            storage_signoff_row["Exact next action"],
            "degraded-at-probe truth and later same-stack repaired live boot/repair context",
            "keeps the ADR pending until cleaner-handoff proof exists",
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_manifest_as_draft_pending_and_narrow": _has_all(
            normalized,
            "Status: draft v0",
            "Until a domain is explicitly approved for migration:",
            "- traffic owner = Python",
            "- storage/artifact owner = Python",
            "| `/api/v1/auth` auth/session | hybrid (gateway default → Rust) | "
            "production | hybrid (Rust public handlers; Python router still mounted) | "
            "Python | n/a | Python | Python | Gateway:",
            "| `/api/v1/data` backup public-read GET family (`/backups`, `/exports`, "
            "`/jobs/{job_id}`) | hybrid (gateway default → Rust) | production | "
            "hybrid (Rust public-read query handlers; Python router still mounted "
            "for rollback) | Python | Python | Python | Python | Gateway:",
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
            "| `/api/v1/media` media/image pipeline | hybrid (gateway exact-match GET/OPTIONS → Rust) | production metadata-list exception with candidate_write internal helpers | hybrid (Rust metadata-list read plus direct upload/delete sidecars and candidate_write MediaAsset upload/delete helpers and list/lookup truth; Python production public writes/file-serving/generated-image runtime) | Python | n/a | Python (Rust direct upload/delete sidecars and candidate_write file write/delete/visibility prep only; no storage handoff) | Python | Gateway:",
            "| backup/export/restore | storage/artifact ownership remains Python until storage ADR approval |",
            "If storage/artifact owner changes, the storage migration ADR must be linked",
        )
    }


def audit_control_plane_runbook(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_runbook_as_approval_ready_only": _has_all(
            normalized,
            "Status: approval-ready draft grounded in current Python topology",
            "This runbook is an approval-ready draft for the current narrow candidate-write domains only.",
            "It does **not** by itself approve broad public `/api/` cutover, storage/artifact ownership transfer, or Phase 5 Python retirement.",
            "the remaining gap is approved route-owner / rollback-owner artifact status and broader domain/public-route rollback coverage",
        ),
    }


def audit_rollback_drill_plan(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    current_execution = _normalize(_section(content, "## Current recorded execution"))
    return {
        "keeps_rollback_plan_as_readiness_plus_recorded_narrow_drills": _has_all(
            normalized,
            "Status: approval-ready draft",
            "This generated file is a preparation artifact only.",
        )
        and _has_all(
            current_execution,
            "Those recorded executions prove rollback without image rebuild for these internal candidate lanes only;",
            "they do **not** prove broad public `/api` cutover, storage/artifact ownership transfer, approved route-owner artifact status, or Phase 5 Python retirement.",
        ),
    }


def audit_switch_live_exercise(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_live_exercise_operator_exercisable_but_not_approved": _has_all(
            normalized,
            "This document is **not** an approved cutover artifact.",
            "The remaining gap is the **approval status** of the route-owner / rollback-owner artifact",
            "approved route-owner / rollback-owner sign-off",
            "The scaffold remains a **draft narrow candidate-write scaffold** even though it has now been exercised live.",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_route_owner_readiness_below_phase5_blockers": _has_all(
            normalized,
            "Approval and shadow-review gates remain open",
            "Required route-owner, job/runtime, storage, and shadow sample review sign-offs are still unchecked",
            "Even the current narrow candidate-write evidence is not yet fully approved for broader handoff decisions",
        ),
        "keeps_route_owner_readiness_below_storage_artifact_blocker_truth": _has_all(
            normalized,
            "The storage/artifact blocker now points back to executable compatibility,",
            "cleanup-authority, media/image, export/restore, and approval-readiness audits",
            "instead of a single prose-only handoff summary.",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_route_owner_artifact_readiness_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_route_owner_artifact_readiness_truth.py`",
            "`route-owner-approval-packet-20260328.md`",
            "`control-plane-rollback-runbook.md`",
            "`rollback-drill-plan.md`",
            "`route-owner-switch-live-exercise-20260328.md`",
            "approval-ready with external verdict pending beneath the executable storage/artifact blocker decomposition",
            "route-owner / storage sign-off row remains pending-state repo truth",
            "fresh healthy-at-probe refresh",
            "same-stack repaired cleanup live boot/repair operational context",
            "still lives only inside that pending row",
            "fresh healthy-at-probe refresh now",
            "also stays confined to that same pending row",
        ),
        "keeps_route_owner_readiness_nonclaims_explicit": _has_all(
            normalized,
            "The route-owner artifact readiness truth audit is **not** approved route-owner / rollback-owner sign-off",
            "**not** route-owner / storage sign-off row closure",
            "**not** broad public `/api` cutover",
            "**not** storage/artifact ownership handoff",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Route-owner artifact readiness truth audit")
    normalized = _normalize(section)
    return {
        "indexes_route_owner_readiness_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py --artifacts-dir .omx/artifacts/route-owner-artifact-readiness-truth-audit",
            "route-owner-approval-packet-20260328.md",
            "control-plane-rollback-runbook.md",
            "rollback-drill-plan.md",
            "route-owner-switch-live-exercise-20260328.md",
            "approval-ready with external verdict pending beneath the executable storage/artifact blocker decomposition only",
            "route-owner / storage sign-off row remains pending-state repo truth",
            "same-stack repaired cleanup live boot/repair operational context",
        ),
        "keeps_route_owner_readiness_stop_line_truthful": _has_all(
            section,
            "does **not** prove approved route-owner / rollback-owner sign-off",
            "does **not** prove route-owner / storage sign-off row closure",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Phase 5 decommission",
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


def route_owner_approval_summary_gates(
    route_owner_approval_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not route_owner_approval_summary:
        return {
            "route_owner_approval_current_ready": False,
            "approved_route_owner_signoff_ready": False,
            "approved_rollback_owner_signoff_ready": False,
            "route_owner_approval_dependency_chain_ready": False,
            "route_owner_approval_nonclaims_preserved": False,
        }

    route_owner_ready = _approval_ref_ready(
        route_owner_approval_summary.get("route_owner_signoff")
    )
    rollback_owner_ready = _approval_ref_ready(
        route_owner_approval_summary.get("rollback_owner_signoff")
    )

    stop_line = route_owner_approval_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("route_owner_artifact_approved") is True
        and stop_line.get("rollback_owner_artifact_approved") is True
        and stop_line.get("route_owner_manifest_approval_ready") is True
        and stop_line.get("control_plane_runbook_ready") is True
        and stop_line.get("rollback_drill_plan_ready") is True
        and stop_line.get("shadow_review_approval_ready") is True
    )

    non_claims = " ".join(route_owner_approval_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove broad public /api cutover." in non_claims
        and "It does not prove storage/artifact handoff." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        route_owner_ready
        and rollback_owner_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "route_owner_approval_current_ready": current_ready,
        "approved_route_owner_signoff_ready": route_owner_ready,
        "approved_rollback_owner_signoff_ready": rollback_owner_ready,
        "route_owner_approval_dependency_chain_ready": dependency_ready,
        "route_owner_approval_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    route_owner_approval_packet: str,
    route_owner_manifest: str,
    control_plane_runbook: str,
    rollback_drill_plan: str,
    route_owner_switch_live_exercise: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
    route_owner_approval_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    packet = audit_route_owner_packet(route_owner_approval_packet)
    manifest = audit_route_owner_manifest(route_owner_manifest)
    runbook = audit_control_plane_runbook(control_plane_runbook)
    plan = audit_rollback_drill_plan(rollback_drill_plan)
    live_exercise = audit_switch_live_exercise(route_owner_switch_live_exercise)
    phase5 = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    route_owner_approval_current = route_owner_approval_summary_gates(
        route_owner_approval_summary
    )

    stop_line = {
        "route_owner_packet_ready": all(packet.values()),
        "route_owner_manifest_ready": all(manifest.values()),
        "control_plane_runbook_ready": all(runbook.values()),
        "rollback_drill_plan_ready": all(plan.values()),
        "route_owner_switch_live_exercise_ready": all(live_exercise.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["route_owner_artifact_readiness_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "route_owner_artifact_readiness_truth_ready" and not ok
    ]
    if stop_line["route_owner_artifact_readiness_truth_ready"]:
        conclusion = """Route-owner artifact readiness truth is now explicit and executable across the approval packet, route-owner manifest, runbook, rollback plan, live switch exercise, Phase 5 blocker matrix, README index, and verification map. The repo keeps this lane grounded as approval-ready with external verdict pending only while the manifest keeps broad public route ownership narrow, export/backup/restore/media storage/artifact owner rows Python-owned, the Phase 5 blocker matrix still points back to executable storage/artifact blocker decomposition, and the pending storage sign-off row stays pending-state repo truth rather than implied handoff readiness; approved sign-off, broad public cutover, storage/artifact handoff, Phase 5 decommission, and Python retirement remain outside the current scope."""
    else:
        conclusion = (
            "Route-owner artifact readiness truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "route_owner_approval_packet": display_path(ROUTE_OWNER_APPROVAL_PACKET),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "control_plane_runbook": display_path(CONTROL_PLANE_RUNBOOK),
            "rollback_drill_plan": display_path(ROLLBACK_DRILL_PLAN),
            "route_owner_switch_live_exercise": display_path(ROUTE_OWNER_SWITCH_LIVE_EXERCISE),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "route_owner_approval_current_summary": display_path(
                ROUTE_OWNER_APPROVAL_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "route_owner_approval_packet": packet,
            "route_owner_manifest": manifest,
            "control_plane_runbook": runbook,
            "rollback_drill_plan": plan,
            "route_owner_switch_live_exercise": live_exercise,
            "phase5_blockers": phase5,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "route_owner_approval_current": route_owner_approval_current,
        },
        "route_owner_approval_current": route_owner_approval_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether route-owner / rollback-owner readiness stays explicit and non-overclaiming "
            "across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        route_owner_approval_packet=_read(ROUTE_OWNER_APPROVAL_PACKET),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        control_plane_runbook=_read(CONTROL_PLANE_RUNBOOK),
        rollback_drill_plan=_read(ROLLBACK_DRILL_PLAN),
        route_owner_switch_live_exercise=_read(ROUTE_OWNER_SWITCH_LIVE_EXERCISE),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        route_owner_approval_summary=_read_json_if_exists(
            ROUTE_OWNER_APPROVAL_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[route-owner-artifact-readiness-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
