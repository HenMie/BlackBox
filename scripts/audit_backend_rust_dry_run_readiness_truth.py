#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
ROUTE_OWNER_SWITCH_DRY_RUN = (
    REPO_ROOT / "docs/backend-rust/route-owner-switch-dry-run-template.md"
)
ROLLBACK_DRILL_DRY_RUN = (
    REPO_ROOT / "docs/backend-rust/rollback-drill-dry-run-template.md"
)
CONTROL_PLANE_RUNBOOK = REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
ROLLBACK_DRILL_PLAN = REPO_ROOT / "docs/backend-rust/rollback-drill-plan.md"
ROUTE_OWNER_APPROVAL_PACKET = (
    REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
)
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
DRY_RUN_READINESS_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/dry-run-readiness-current/summary.json"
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
        / f"backend-rust-dry-run-readiness-truth-{now_utc_compact()}"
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


def audit_switch_dry_run_template(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_switch_template_preparation_only": _has_all(
            normalized,
            "Status: dry-run switch template only (not an approved cutover)",
            "stop line: this template does **not** approve broad `/api` cutover, storage/artifact ownership transfer, or Phase 5 Python retirement",
            "This artifact is preparation only. It does **not** satisfy the approved route-owner / rollback-owner artifact gate by itself.",
        ),
        "keeps_switch_template_python_public_boundary": _has_all(
            normalized,
            "public route still owned by Python: `/api/v1/conversations`",
            "current owner note: Public conversations SSE traffic still lands on Python; only the narrow write-producing internals are switchable.",
            "route-owner manifest still names Python as traffic owner and Python as rollback target for this domain",
        ),
    }


def audit_rollback_dry_run_template(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_rollback_template_preparation_only": _has_all(
            normalized,
            "Status: dry-run template only (not an executed drill)",
            "stop line: this template does **not** approve broad `/api` cutover, storage/artifact ownership transfer, or Phase 5 Python retirement",
            "This artifact is preparation only. It does **not** satisfy the “recorded rollback drill with real operator names and timestamps” gate by itself.",
        ),
        "keeps_rollback_template_as_python_public_route": _has_all(
            normalized,
            "production public route owner must remain Python unless a separately approved cutover artifact exists",
            "fresh request or replay served by Python-owned lane again",
            "storage/artifact ownership still singular",
        ),
    }


def audit_runbook(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "indexes_dry_run_artifacts_as_readiness_only": _has_all(
            normalized,
            "`docs/backend-rust/route-owner-switch-dry-run-template.md` now exists as a generated operator-facing switch scaffold for the approved narrow candidate domains; it is a readiness artifact, not an approved broader cutover",
            "`docs/backend-rust/rollback-drill-dry-run-template.md` now exists as a generated evidence-bundle scaffold for the approved narrow candidate domains; it is a readiness artifact, not an executed drill record",
        ),
        "keeps_runbook_nonclaim_explicit": _has_all(
            normalized,
            "This runbook is an approval-ready draft for the current narrow candidate-write domains only.",
            "It does **not** by itself approve broad public `/api/` cutover, storage/artifact ownership transfer, or Phase 5 Python retirement.",
        ),
    }


def audit_rollback_plan(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_generated_bundle_as_not_recorded": _has_all(
            normalized,
            "This generated file is a preparation artifact only.",
            "It does **not** count as a recorded drill until real operator names, timestamps, commands, and post- rollback proof are filled in from an executed dry-run.",
        ),
        "keeps_recorded_vs_template_boundary_explicit": _has_all(
            normalized,
            "chat-message-stream-rollback-drill-20260328.md",
            "memory-writeback-rollback-drill-20260328.md",
            "token-usage-rollback-drill-20260328.md",
            "Those recorded executions prove rollback without image rebuild for these internal candidate lanes only; they do **not** prove broad public `/api` cutover, storage/artifact ownership transfer, approved route-owner artifact status, or Phase 5 Python retirement.",
        ),
    }


def audit_route_owner_packet(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    artifact_rows = _table_rows(content, "## Included artifacts")
    switch_dry_run_row = next(
        row
        for row in artifact_rows
        if row["Artifact"] == "`route-owner-switch-dry-run-template.md`"
    )
    return {
        "indexes_switch_dry_run_as_template_only": _has_all(
            switch_dry_run_row["Current status"],
            "dry-run template only",
        ) and _has_all(
            switch_dry_run_row["Purpose"],
            "operator scaffold for the narrow switch surface",
        ),
        "keeps_packet_nonclaims_explicit": _has_all(
            normalized,
            "This packet does **not** prove or approve:",
            "broad public `/api` route-owner cutover",
            "storage/artifact ownership handoff",
            "Python retirement / Phase 5 decommission",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_dry_run_readiness_below_phase5_blockers": _has_all(
            normalized,
            "Broader expansion beyond the reviewed narrow lanes is still unapproved",
            "The repo now has split-runtime restart confidence plus narrow internal-lane rollback confidence",
            "still not route-owner approval, storage/artifact handoff, or Python shutdown proof",
            "broader expansion remains unapproved because storage/artifact ownership, shipped-path write/stop-writing/real-handoff rollback proof, and approval/review gates remain open",
        ),
        "keeps_dry_run_readiness_below_storage_artifact_blocker_truth": _has_all(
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
        "indexes_dry_run_readiness_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_dry_run_readiness_truth.py`",
            "`route-owner-switch-dry-run-template.md`",
            "`rollback-drill-dry-run-template.md`",
            "`control-plane-rollback-runbook.md`",
            "`rollback-drill-plan.md`",
            "`route-owner-approval-packet-20260328.md`",
            "generated preparation/readiness artifacts stay grounded beneath the executable storage/artifact blocker decomposition while the route-owner / storage sign-off row remains pending-state repo truth, as not-approved / not-executed templates",
        ),
        "keeps_dry_run_nonclaims_explicit": _has_all(
            normalized,
            "The dry-run readiness truth audit is **not** an approved route-owner cutover artifact",
            "**not** route-owner / storage sign-off row closure",
            "**not** a recorded rollback drill",
            "**not** storage/artifact ownership handoff",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Dry-run readiness truth audit")
    normalized = _normalize(section)
    return {
        "indexes_dry_run_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_dry_run_readiness_truth.py --artifacts-dir .omx/artifacts/dry-run-readiness-truth-audit",
            "route-owner-switch-dry-run-template.md",
            "rollback-drill-dry-run-template.md",
            "control-plane-rollback-runbook.md",
            "rollback-drill-plan.md",
            "route-owner-approval-packet-20260328.md",
            "generated preparation/readiness artifacts",
            "preparation/readiness artifacts stay grounded beneath the executable storage/artifact blocker decomposition only while the route-owner / storage sign-off row remains pending-state repo truth.",
        ),
        "keeps_dry_run_truth_stop_line": _has_all(
            section,
            "does **not** prove an approved route-owner / rollback-owner artifact",
            "does **not** prove route-owner / storage sign-off row closure",
            "does **not** prove a recorded rollback drill with real operator names and timestamps",
            "does **not** prove storage/artifact ownership handoff",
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


def dry_run_readiness_current_gates(
    dry_run_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not dry_run_summary:
        return {
            "dry_run_readiness_current_ready": False,
            "switch_template_evidence_ready": False,
            "rollback_bundle_template_evidence_ready": False,
            "runbook_plan_evidence_ready": False,
            "dry_run_dependency_chain_ready": False,
            "dry_run_nonclaims_preserved": False,
        }

    switch_template_ready = _evidence_ref_ready(
        dry_run_summary.get("switch_template_evidence")
    )
    rollback_template_ready = _evidence_ref_ready(
        dry_run_summary.get("rollback_bundle_template_evidence")
    )
    runbook_plan_ready = _evidence_ref_ready(
        dry_run_summary.get("runbook_plan_evidence")
    )

    stop_line = dry_run_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("dry_run_readiness_truth_ready") is True
        and stop_line.get("storage_artifact_blocker_truth_ready") is True
        and stop_line.get("route_owner_manifest_schema_truth_ready") is True
        and stop_line.get("phase5_completion_truth_ready") is True
        and stop_line.get("route_owner_storage_signoff_closed") is False
        and stop_line.get("recorded_rollback_drill_ready") is False
        and stop_line.get("storage_artifact_handoff_ready") is False
    )

    non_claims = " ".join(dry_run_summary.get("non_claims", []))
    nonclaims_preserved = (
        "not approved route-owner / rollback-owner artifact" in non_claims
        and "not route-owner / storage sign-off row closure" in non_claims
        and "not recorded rollback drill" in non_claims
        and "not storage/artifact ownership handoff" in non_claims
        and "not Phase 5 decommission" in non_claims
        and "not Python retirement" in non_claims
    )
    current_ready = (
        switch_template_ready
        and rollback_template_ready
        and runbook_plan_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "dry_run_readiness_current_ready": current_ready,
        "switch_template_evidence_ready": switch_template_ready,
        "rollback_bundle_template_evidence_ready": rollback_template_ready,
        "runbook_plan_evidence_ready": runbook_plan_ready,
        "dry_run_dependency_chain_ready": dependency_ready,
        "dry_run_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    route_owner_switch_dry_run: str,
    rollback_drill_dry_run: str,
    control_plane_runbook: str,
    rollback_drill_plan: str,
    route_owner_approval_packet: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
    dry_run_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    switch_dry_run = audit_switch_dry_run_template(route_owner_switch_dry_run)
    rollback_dry_run = audit_rollback_dry_run_template(rollback_drill_dry_run)
    runbook = audit_runbook(control_plane_runbook)
    rollback_plan = audit_rollback_plan(rollback_drill_plan)
    approval_packet = audit_route_owner_packet(route_owner_approval_packet)
    phase5 = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    dry_run_current = dry_run_readiness_current_gates(dry_run_summary)
    stop_line = {
        "route_owner_switch_dry_run_ready": all(switch_dry_run.values()),
        "rollback_drill_dry_run_ready": all(rollback_dry_run.values()),
        "control_plane_runbook_ready": all(runbook.values()),
        "rollback_drill_plan_ready": all(rollback_plan.values()),
        "route_owner_approval_packet_ready": all(approval_packet.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["dry_run_readiness_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name for name, ok in stop_line.items() if name != "dry_run_readiness_truth_ready" and not ok
    ]
    if stop_line["dry_run_readiness_truth_ready"]:
        conclusion = (
            "Dry-run readiness artifacts are now explicit and executable across the switch template, rollback bundle template, "
            "rollback runbook/plan, route-owner approval packet, Phase 5 blocker matrix, README index, and verification map. "
            "The repo keeps these artifacts as preparation/readiness only while the Phase 5 blocker matrix still points back to "
            "executable storage/artifact blocker decomposition while the route-owner / storage sign-off row stays pending-state repo truth "
            "rather than implied handoff readiness; approved route-owner cutover, route-owner / storage sign-off row closure, "
            "recorded rollback execution, storage/artifact handoff, Phase 5 decommission, and Python retirement remain outside the current scope."
        )
    else:
        conclusion = (
            "Dry-run readiness truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "route_owner_switch_dry_run": display_path(ROUTE_OWNER_SWITCH_DRY_RUN),
            "rollback_drill_dry_run": display_path(ROLLBACK_DRILL_DRY_RUN),
            "control_plane_runbook": display_path(CONTROL_PLANE_RUNBOOK),
            "rollback_drill_plan": display_path(ROLLBACK_DRILL_PLAN),
            "route_owner_approval_packet": display_path(ROUTE_OWNER_APPROVAL_PACKET),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "dry_run_readiness_current_summary": display_path(
                DRY_RUN_READINESS_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "route_owner_switch_dry_run": switch_dry_run,
            "rollback_drill_dry_run": rollback_dry_run,
            "control_plane_runbook": runbook,
            "rollback_drill_plan": rollback_plan,
            "route_owner_approval_packet": approval_packet,
            "phase5_blockers": phase5,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "dry_run_readiness_current": dry_run_current,
        },
        "dry_run_readiness_current": dry_run_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether dry-run readiness artifacts stay explicit and non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        route_owner_switch_dry_run=_read(ROUTE_OWNER_SWITCH_DRY_RUN),
        rollback_drill_dry_run=_read(ROLLBACK_DRILL_DRY_RUN),
        control_plane_runbook=_read(CONTROL_PLANE_RUNBOOK),
        rollback_drill_plan=_read(ROLLBACK_DRILL_PLAN),
        route_owner_approval_packet=_read(ROUTE_OWNER_APPROVAL_PACKET),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        dry_run_summary=_read_json_if_exists(DRY_RUN_READINESS_CURRENT_SUMMARY),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[dry-run-readiness-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["dry_run_readiness_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
