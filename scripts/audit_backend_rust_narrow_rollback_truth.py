#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
ROUTE_OWNER_SWITCH_LIVE_EXERCISE = (
    REPO_ROOT / "docs/backend-rust/route-owner-switch-live-exercise-20260328.md"
)
CHAT_MESSAGE_STREAM_DRILL = (
    REPO_ROOT / "docs/backend-rust/chat-message-stream-rollback-drill-20260328.md"
)
TOKEN_USAGE_DRILL = (
    REPO_ROOT / "docs/backend-rust/token-usage-rollback-drill-20260328.md"
)
MEMORY_WRITEBACK_DRILL = (
    REPO_ROOT / "docs/backend-rust/memory-writeback-rollback-drill-20260328.md"
)
ROLLBACK_DRILL_PLAN = REPO_ROOT / "docs/backend-rust/rollback-drill-plan.md"
CONTROL_PLANE_RUNBOOK = REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
ROUTE_OWNER_APPROVAL_PACKET = (
    REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
)
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
NARROW_ROLLBACK_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/narrow-rollback-current/summary.json"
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
        / f"backend-rust-narrow-rollback-truth-{now_utc_compact()}"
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


def audit_switch_live_exercise(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    domain_rows = _table_rows(content, "## Exercised switch surface")
    domains = {row["Candidate domain"]: row for row in domain_rows}
    return {
        "tracks_all_three_narrow_domains": all(
            domain in domains for domain in ["`chat_message_stream`", "`token_usage_ledger`", "`memory_writeback`"]
        )
        and _has_all(
            normalized,
            "only `blackbox-gateway` changed container id during the recorded rollback/restore operations",
            "the Python rollback targets and Rust restore/baseline targets all served their intended narrow candidate-write surfaces with real DB-side effects",
        ),
        "keeps_switch_scaffold_unapproved_and_narrow": _has_all(
            normalized,
            "This document is **not** an approved cutover artifact.",
            "The remaining gap is the **approval status** of the route-owner / rollback-owner artifact",
            "broad public `/api` route-owner cutover",
            "storage/artifact ownership handoff",
            "Phase 5 Python retirement",
            "The scaffold remains a **draft narrow candidate-write scaffold** even though it has now been exercised live.",
        ),
    }


def audit_chat_drill(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_chat_drill_gateway_only_and_real": _has_all(
            normalized,
            "Status: recorded live rollback drill for the narrow `chat_message_stream` candidate-write lane only",
            "up -d --no-deps blackbox-gateway",
            "Only `blackbox-gateway` changed container id across the recorded rollback and restore",
            "rollback to Python and restore to Rust both work without rebuilding `blackbox-api` or `blackbox-rust-api`",
        ),
        "keeps_chat_drill_nonclaims_explicit": _has_all(
            normalized,
            "It does **not** approve:",
            "broad public `/api` cutover",
            "storage/artifact ownership transfer",
            "approved route-owner / rollback-owner sign-off",
            "Phase 5 Python retirement",
            "public `/api/v1/conversations` route-owner cutover",
            "full SSE event-ordering or stream-envelope parity proof",
        ),
    }


def audit_token_drill(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_token_drill_gateway_only_and_real": _has_all(
            normalized,
            "Status: recorded live rollback drill for the narrow `token_usage_ledger` candidate-write lane only",
            "up -d --no-deps blackbox-gateway",
            "Only `blackbox-gateway` changed container id across the recorded rollback and restore",
            "both sides now perform real `token_usage_ledger` writes for the narrow candidate lane",
            "rollback to Python and restore to Rust both work without rebuilding `blackbox-api` or `blackbox-rust-api`",
        ),
        "keeps_token_drill_nonclaims_explicit": _has_all(
            normalized,
            "It does **not** approve:",
            "broad public `/api` cutover",
            "storage/artifact ownership transfer",
            "approved route-owner / rollback-owner sign-off",
            "Phase 5 Python retirement",
            "full chat stream ownership transfer",
        ),
    }


def audit_writeback_drill(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_writeback_drill_gateway_only_and_real": _has_all(
            normalized,
            "Status: recorded live rollback drill for the narrow `memory_writeback` candidate-write lane only",
            "up -d --no-deps blackbox-gateway",
            "Only `blackbox-gateway` changed container id across the recorded no-deps flip and rollback",
            "the execute emitter really changes between Python `taskiq` and Rust `rust-memory-writeback`",
            "rollback restores the lane to Python without rebuilding `blackbox-api` or `blackbox-rust-api`",
        ),
        "keeps_writeback_drill_nonclaims_and_hybrid_boundary": _has_all(
            normalized,
            "It does **not** approve:",
            "broad public `/api` cutover",
            "storage/artifact ownership transfer",
            "approved route-owner / rollback-owner sign-off",
            "Phase 5 Python retirement",
            "expected hybrid boundary, not unexpected dual-writer evidence",
            "full Rust-only `memory_writeback` runtime ownership",
        ),
    }


def audit_rollback_plan(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    current_execution = _normalize(_section(content, "## Current recorded execution"))
    return {
        "tracks_recorded_narrow_drills_only": _has_all(
            current_execution,
            "chat-message-stream-rollback-drill-20260328.md",
            "memory-writeback-rollback-drill-20260328.md",
            "token-usage-rollback-drill-20260328.md",
            "Those recorded executions prove rollback without image rebuild for these internal candidate lanes only;",
            "they do **not** prove broad public `/api` cutover, storage/artifact ownership transfer, approved route-owner artifact status, or Phase 5 Python retirement.",
        ),
        "keeps_pass_criteria_about_single_owner_and_python_rollback": _has_all(
            normalized,
            "rollback completes without image rebuild",
            "only one active write owner exists before and after rollback",
            "the rollback target (Python) serves the candidate domain again",
        ),
    }


def audit_runbook(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_runbook_narrow_and_route_family_specific": _has_all(
            normalized,
            "This runbook is an approval-ready draft for the current narrow candidate-write domains only.",
            "It does **not** by itself approve broad public `/api/` cutover, storage/artifact ownership transfer, or Phase 5 Python retirement.",
            "the remaining gap is approved route-owner / rollback-owner artifact status and broader domain/public-route rollback coverage, not the absence of any recorded drill evidence",
        ),
        "keeps_auth_rollback_nonclaim_explicit": _has_all(
            normalized,
            "Do **not** treat the broader `DEFAULT_API_UPSTREAM` as an auth fallback.",
            "broader `/api/` default remains on `DEFAULT_API_UPSTREAM`",
            "non-auth Python router retirement",
            "approval/review closure",
            "Phase 5 proof",
            "Python retirement",
            "rollback requires image rebuild or multi-service manual surgery",
        ),
    }


def audit_route_owner_packet(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    artifact_rows = _table_rows(content, "## Included artifacts")
    switch_row = next(
        row for row in artifact_rows if row["Artifact"] == "`route-owner-switch-live-exercise-20260328.md`"
    )
    return {
        "indexes_recorded_switch_and_drills": _has_all(
            switch_row["Current status"],
            "recorded live exercise",
        )
        and _has_all(
            normalized,
            "`chat-message-stream-rollback-drill-20260328.md` | recorded live drill",
            "`token-usage-rollback-drill-20260328.md` | recorded live drill",
            "`memory-writeback-rollback-drill-20260328.md` | recorded live drill",
            "the narrow rollback and switch scaffold evidence is recorded",
        ),
        "keeps_packet_nonclaims_explicit": _has_all(
            normalized,
            "This packet does **not** prove or approve:",
            "broad public `/api` route-owner cutover",
            "public `/api/v1/conversations` SSE ownership transfer",
            "broad token/chat/conversation ownership transfer",
            "storage/artifact ownership handoff",
            "Python retirement / Phase 5 decommission",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    matrix_rows = _table_rows(content, "## Current blocker matrix")
    broader_row = next(
        row for row in matrix_rows
        if row["Blocker"] == "Broader expansion beyond the reviewed narrow lanes is still unapproved"
    )
    return {
        "keeps_narrow_switch_drills_as_not_broad_cutover": _has_all(
            broader_row["Current ownership truth"],
            "Recorded drills now cover both service-scoped runtime-unit restarts and the narrow `chat_message_stream`, `token_usage_ledger`, and `memory_writeback` candidate lanes",
            "broad public `/api` ingress is Rust-default current truth",
        )
        and _has_all(
            broader_row["Why Phase 5 is still blocked"],
            "still not route-owner approval, storage/artifact handoff, or Python shutdown proof",
        ),
        "keeps_truthful_statement_route_specific": _has_all(
            normalized,
            "The recorded narrow switch/drill evidence is still not approval for broader route-owner expansion beyond the reviewed candidate-write lanes.",
            "Broad public `/api` ingress now defaults to Rust",
            "completed Phase 5 Python decommission",
        ),
        "keeps_narrow_rollback_below_storage_artifact_blocker_truth": _has_all(
            normalized,
            "The storage/artifact blocker now points back to executable compatibility,",
            "cleanup-authority, media/image, export/restore, and approval-readiness audits",
            "instead of a single prose-only handoff summary.",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    rollback_section = _normalize(_section(content, "## Recorded rollback drill evidence"))
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "tracks_recorded_narrow_drills_in_readme": _has_all(
            rollback_section,
            "memory-writeback-rollback-drill-20260328.md",
            "chat-message-stream-rollback-drill-20260328.md",
            "token-usage-rollback-drill-20260328.md",
            "It does **not** prove broad public `/api` cutover, storage/artifact owner handoff, approved route-owner artifact status, public SSE route ownership, or Phase 5 Python retirement.",
        ),
        "indexes_narrow_rollback_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_narrow_rollback_truth.py`",
            "`route-owner-switch-live-exercise-20260328.md`",
            "`chat-message-stream-rollback-drill-20260328.md`",
            "`token-usage-rollback-drill-20260328.md`",
            "`memory-writeback-rollback-drill-20260328.md`",
            "`rollback-drill-plan.md`",
            "`control-plane-rollback-runbook.md`",
            "`route-owner-approval-packet-20260328.md`",
            "`phase5-decommission-blockers-20260329.md`",
            "narrow operator-exercisable confidence beneath the executable storage/artifact blocker decomposition",
        ),
        "keeps_readme_nonclaims_explicit": _has_all(
            normalized,
            "The narrow rollback/switch truth audit is **not** broad public `/api` cutover",
            "**not** approved route-owner sign-off",
            "**not** storage/artifact ownership handoff",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Narrow rollback/switch truth audit")
    normalized = _normalize(section)
    return {
        "indexes_narrow_rollback_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_narrow_rollback_truth.py --artifacts-dir .omx/artifacts/narrow-rollback-truth-audit",
            "route-owner-switch-live-exercise-20260328.md",
            "chat-message-stream-rollback-drill-20260328.md",
            "token-usage-rollback-drill-20260328.md",
            "memory-writeback-rollback-drill-20260328.md",
            "rollback-drill-plan.md",
            "control-plane-rollback-runbook.md",
            "route-owner-approval-packet-20260328.md",
            "phase5-decommission-blockers-20260329.md",
            "narrow operator-exercisable confidence beneath the executable storage/artifact blocker decomposition only.",
        ),
        "keeps_narrow_rollback_truth_stop_line": _has_all(
            section,
            "does **not** prove broad public `/api` cutover",
            "does **not** prove approved route-owner / rollback-owner sign-off",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove public SSE route ownership transfer",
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


def narrow_rollback_current_gates(
    rollback_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not rollback_summary:
        return {
            "narrow_rollback_current_ready": False,
            "switch_live_evidence_ready": False,
            "chat_rollback_evidence_ready": False,
            "token_rollback_evidence_ready": False,
            "memory_writeback_rollback_evidence_ready": False,
            "narrow_rollback_dependency_chain_ready": False,
            "narrow_rollback_nonclaims_preserved": False,
        }

    switch_live_ready = _evidence_ref_ready(
        rollback_summary.get("switch_live_evidence")
    )
    chat_ready = _evidence_ref_ready(
        rollback_summary.get("chat_rollback_evidence")
    )
    token_ready = _evidence_ref_ready(
        rollback_summary.get("token_rollback_evidence")
    )
    writeback_ready = _evidence_ref_ready(
        rollback_summary.get("memory_writeback_rollback_evidence")
    )

    stop_line = rollback_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("narrow_rollback_truth_ready") is True
        and stop_line.get("storage_artifact_blocker_truth_ready") is True
        and stop_line.get("route_owner_manifest_schema_truth_ready") is True
        and stop_line.get("phase5_completion_truth_ready") is True
        and stop_line.get("broad_public_api_cutover_ready") is True
        and stop_line.get("route_owner_rollback_signoff_approved") is False
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("python_retirement_ready") is False
    )

    non_claims = " ".join(rollback_summary.get("non_claims", []))
    nonclaims_preserved = (
        "not approved route-owner / rollback-owner sign-off" in non_claims
        and "not storage/artifact ownership handoff" in non_claims
        and "not public SSE route ownership transfer" in non_claims
        and "not Phase 5 decommission" in non_claims
        and "not Python retirement" in non_claims
    )
    current_ready = (
        switch_live_ready
        and chat_ready
        and token_ready
        and writeback_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "narrow_rollback_current_ready": current_ready,
        "switch_live_evidence_ready": switch_live_ready,
        "chat_rollback_evidence_ready": chat_ready,
        "token_rollback_evidence_ready": token_ready,
        "memory_writeback_rollback_evidence_ready": writeback_ready,
        "narrow_rollback_dependency_chain_ready": dependency_ready,
        "narrow_rollback_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    route_owner_switch_live_exercise: str,
    chat_message_stream_drill: str,
    token_usage_drill: str,
    memory_writeback_drill: str,
    rollback_drill_plan: str,
    control_plane_runbook: str,
    route_owner_approval_packet: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
    rollback_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    switch_live_exercise = audit_switch_live_exercise(route_owner_switch_live_exercise)
    chat_drill = audit_chat_drill(chat_message_stream_drill)
    token_drill = audit_token_drill(token_usage_drill)
    writeback_drill = audit_writeback_drill(memory_writeback_drill)
    rollback_plan = audit_rollback_plan(rollback_drill_plan)
    runbook = audit_runbook(control_plane_runbook)
    approval_packet = audit_route_owner_packet(route_owner_approval_packet)
    phase5 = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    rollback_current = narrow_rollback_current_gates(rollback_summary)
    stop_line = {
        "route_owner_switch_live_exercise_ready": all(switch_live_exercise.values()),
        "chat_message_stream_drill_ready": all(chat_drill.values()),
        "token_usage_drill_ready": all(token_drill.values()),
        "memory_writeback_drill_ready": all(writeback_drill.values()),
        "rollback_drill_plan_ready": all(rollback_plan.values()),
        "control_plane_runbook_ready": all(runbook.values()),
        "route_owner_approval_packet_ready": all(approval_packet.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["narrow_rollback_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name for name, ok in stop_line.items() if name != "narrow_rollback_truth_ready" and not ok
    ]
    if stop_line["narrow_rollback_truth_ready"]:
        conclusion = (
            "Narrow rollback/switch evidence is now explicit and executable across the switch-live summary, "
            "three recorded rollback drills, rollback plan, rollback runbook, route-owner approval packet, "
            "Phase 5 blocker matrix, README index, and verification map. The repo keeps these artifacts as "
            "operator-exercisable narrow rollback/switch confidence only while the Phase 5 blocker matrix still points "
            "back to executable storage/artifact blocker decomposition rather than implied handoff readiness. Broad public "
            "ingress is now Rust-default current truth, but route-owner rollback approval, public SSE route ownership "
            "transfer, storage/artifact handoff, Phase 5 decommission, and Python retirement remain outside the current scope."
        )
    else:
        conclusion = (
            "Narrow rollback/switch evidence still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "route_owner_switch_live_exercise": display_path(ROUTE_OWNER_SWITCH_LIVE_EXERCISE),
            "chat_message_stream_drill": display_path(CHAT_MESSAGE_STREAM_DRILL),
            "token_usage_drill": display_path(TOKEN_USAGE_DRILL),
            "memory_writeback_drill": display_path(MEMORY_WRITEBACK_DRILL),
            "rollback_drill_plan": display_path(ROLLBACK_DRILL_PLAN),
            "control_plane_runbook": display_path(CONTROL_PLANE_RUNBOOK),
            "route_owner_approval_packet": display_path(ROUTE_OWNER_APPROVAL_PACKET),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "narrow_rollback_current_summary": display_path(
                NARROW_ROLLBACK_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "route_owner_switch_live_exercise": switch_live_exercise,
            "chat_message_stream_drill": chat_drill,
            "token_usage_drill": token_drill,
            "memory_writeback_drill": writeback_drill,
            "rollback_drill_plan": rollback_plan,
            "control_plane_runbook": runbook,
            "route_owner_approval_packet": approval_packet,
            "phase5_blockers": phase5,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "narrow_rollback_current": rollback_current,
        },
        "narrow_rollback_current": rollback_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether narrow rollback/switch evidence stays explicit and non-overclaiming "
            "across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        route_owner_switch_live_exercise=_read(ROUTE_OWNER_SWITCH_LIVE_EXERCISE),
        chat_message_stream_drill=_read(CHAT_MESSAGE_STREAM_DRILL),
        token_usage_drill=_read(TOKEN_USAGE_DRILL),
        memory_writeback_drill=_read(MEMORY_WRITEBACK_DRILL),
        rollback_drill_plan=_read(ROLLBACK_DRILL_PLAN),
        control_plane_runbook=_read(CONTROL_PLANE_RUNBOOK),
        route_owner_approval_packet=_read(ROUTE_OWNER_APPROVAL_PACKET),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        rollback_summary=_read_json_if_exists(NARROW_ROLLBACK_CURRENT_SUMMARY),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[narrow-rollback-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["narrow_rollback_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
