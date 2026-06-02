#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
PHASE3_EXECUTION_PLAN = REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
PHASE3_EXECUTION_PLAN_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/phase3-execution-plan-current/summary.json"
)
FULL_REPLACEMENT_CURRENT_PLAN_PARTIAL_PROGRESS_SUMMARY = (
    REPO_ROOT
    / ".omx/artifacts"
    / "full-replacement-after-broad-readiness-current-partial-progress"
    / "summary.json"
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
        / f"backend-rust-phase3-execution-plan-truth-{now_utc_compact()}"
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


def _numbered_item_containing(markdown: str, item_id: str, needle: str) -> str:
    lines = markdown.splitlines()
    marker = f"{item_id}."
    starts = [idx for idx, line in enumerate(lines) if line.startswith(marker)]
    for start in starts:
        end = len(lines)
        for idx in range(start + 1, len(lines)):
            line = lines[idx]
            if line and line[0].isdigit() and "." in line.split(maxsplit=1)[0]:
                end = idx
                break
        item = "\n".join(lines[start:end])
        if needle in item:
            return item
    return ""


def audit_phase3_execution_plan(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_sequence = _normalize(_section(content, "## Execution sequence"))
    ready_gate = _normalize(_section(content, "## Definition of ready for Phase 3"))
    return {
        "keeps_addendum_as_prerequisite_ordering_only": _has_all(
            normalized,
            "This document is an execution-order and blocker-framing artifact only.",
            "It is **not** an approved Phase 3 cutover design review.",
            "It does **not** transfer broad public `/api` ownership, approved route-owner / rollback-owner sign-off, storage/artifact ownership, Phase 5 decommission status, or Python retirement.",
            "It still sits beneath the repo's pending route-owner / storage sign-off row and the executable storage/artifact blocker decomposition reflected in the reviewer-facing summary layers.",
            "every lane listed here remains prerequisite sequencing rather than cutover proof.",
        ),
        "keeps_hard_stop_rules_explicit": _has_all(
            normalized,
            "Do not allow any Rust production-write ownership if any statement below is true:",
            "route owner, write owner, or rollback owner is ambiguous",
            "Python and Rust can both enqueue the same production job domain",
            "storage/artifact cleanup authority is ambiguous",
            "job semantics ADR or storage migration ADR is still less than approval-ready",
        ),
        "keeps_design_review_after_prerequisites_only": _has_all(
            execution_sequence,
            "Finish A1 deploy unit inventory",
            "Finish A2 route-owner manifest v0",
            "Finish B1 job semantics ADR draft",
            "Finish C1 storage migration ADR draft",
            "Finish A3 shadow / mirror policy",
            "Finish A4 rollback drill plan",
            "Re-evaluate whether a live rollback drill can be run safely",
            "Only then prepare a Phase 3 cutover design review",
        )
        and _has_all(
            ready_gate,
            "Phase 3 can start only if all items below are true:",
            "deploy split artifacts exist and are reviewed",
            "route-owner manifest v0 exists and names a single owner chain per migrated domain",
            "job semantics ADR is approval-ready",
            "storage migration ADR is approval-ready",
            "auth compatibility gate remains accepted",
            "rollback drill plan exists",
            "truth-source corpus parity evidence remains green",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    direct_index_entry = _normalize(
        _numbered_item_containing(
            content,
            "36",
            "`audit_backend_rust_phase3_execution_plan_truth.py`",
        )
    )
    return {
        "indexes_phase3_execution_plan_truth_audit": _has_all(
            normalized,
            "`phase3-prereq-execution-plan.md` — ordered execution addendum for deploy split, ADRs, rollback, and Phase 3 readiness",
        )
        and _has_all(
            direct_index_entry,
            "`phase3-prereq-execution-plan.md` defines the ordered deliverables required before any Rust production-write ownership.",
            "`audit_backend_rust_phase3_execution_plan_truth.py`",
            "`audit_backend_rust_full_replacement_current_plan_truth.py`",
            "`full_replacement_current_plan_partial_progress`",
            "`full_replacement_current_plan_partial_progress_ready=true`",
            "`broad_api_readiness_current_partial_progress_ready=true`",
            "`phase_f_broad_cutover_still_blocked=true`",
            "`leader_only_f3_cutover_still_blocked=true`",
            "bounded runtime/storage/route-family prep context only",
            "main execution addendum stays grounded as prerequisite ordering and blocker framing only",
            "beneath the executable storage/artifact blocker decomposition",
            "still-pending route-owner / storage sign-off row",
            "approved Phase 3 cutover",
            "Python-retirement claims",
        ),
        "keeps_phase3_execution_plan_nonclaims_explicit": _has_all(
            normalized,
            "The Phase 3 execution-plan truth audit is **not** an approved Phase 3 cutover design review",
            "**not** route-owner / storage sign-off row closure",
            "**not** broad public `/api` cutover",
            "**not** approved route-owner / rollback-owner sign-off",
            "**not** storage/artifact ownership handoff",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Phase 3 execution-plan truth audit")
    normalized = _normalize(section)
    return {
        "indexes_phase3_execution_plan_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_phase3_execution_plan_truth.py --artifacts-dir .omx/artifacts/phase3-execution-plan-truth-audit",
            "phase3-prereq-execution-plan.md",
            "audit_backend_rust_full_replacement_current_plan_truth.py",
            "full_replacement_current_plan_partial_progress",
            "full_replacement_current_plan_partial_progress_ready=true",
            "broad_api_readiness_current_partial_progress_ready=true",
            "phase_f_broad_cutover_still_blocked=true",
            "leader_only_f3_cutover_still_blocked=true",
            "README execution addendum",
            "prerequisite ordering",
            "blocker framing only",
            "executable storage/artifact blocker decomposition",
            "route-owner / storage sign-off row remains pending-state repo truth",
        ),
        "keeps_phase3_execution_plan_stop_line_truthful": _has_all(
            section,
            "does **not** prove an approved Phase 3 cutover design review",
            "does **not** prove route-owner / storage sign-off row closure",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove approved route-owner / rollback-owner sign-off",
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


def phase3_execution_plan_current_gates(
    phase3_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not phase3_summary:
        return {
            "phase3_execution_plan_current_ready": False,
            "prerequisite_ordering_evidence_ready": False,
            "blocker_decomposition_evidence_ready": False,
            "pending_signoff_row_evidence_ready": False,
            "phase3_dependency_chain_ready": False,
            "phase3_nonclaims_preserved": False,
        }

    ordering_ready = _evidence_ref_ready(
        phase3_summary.get("prerequisite_ordering_evidence")
    )
    blocker_ready = _evidence_ref_ready(
        phase3_summary.get("blocker_decomposition_evidence")
    )
    signoff_ready = _evidence_ref_ready(
        phase3_summary.get("pending_signoff_row_evidence")
    )

    stop_line = phase3_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("phase3_execution_plan_truth_ready") is True
        and stop_line.get("storage_artifact_blocker_truth_ready") is True
        and stop_line.get("route_owner_manifest_schema_truth_ready") is True
        and stop_line.get("phase5_completion_truth_ready") is True
        and stop_line.get("phase3_cutover_approved") is False
        and stop_line.get("storage_artifact_handoff_ready") is False
    )

    non_claims = " ".join(phase3_summary.get("non_claims", []))
    nonclaims_preserved = (
        "not approved Phase 3 cutover design review" in non_claims
        and "not route-owner / storage sign-off row closure" in non_claims
        and "not broad public `/api` cutover" in non_claims
        and "not approved route-owner / rollback-owner sign-off" in non_claims
        and "not storage/artifact ownership handoff" in non_claims
        and "not Phase 5 decommission" in non_claims
        and "not Python retirement" in non_claims
    )
    current_ready = (
        ordering_ready
        and blocker_ready
        and signoff_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "phase3_execution_plan_current_ready": current_ready,
        "prerequisite_ordering_evidence_ready": ordering_ready,
        "blocker_decomposition_evidence_ready": blocker_ready,
        "pending_signoff_row_evidence_ready": signoff_ready,
        "phase3_dependency_chain_ready": dependency_ready,
        "phase3_nonclaims_preserved": nonclaims_preserved,
    }


def full_replacement_current_plan_partial_progress_from_summary(
    full_replacement_current_plan_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(full_replacement_current_plan_summary, dict):
        return {
            "full_replacement_current_plan_partial_progress_ready": False,
            "full_replacement_current_plan_truth_ready": False,
            "broad_api_readiness_current_partial_progress_ready": False,
            "broad_api_readiness_gate_truth_ready": False,
            "phase5_completion_truth_ready": False,
            "phase_e_g_current_partial_progress_ready": False,
            "phase_e_g_gap_truth_ready": False,
            "remaining_flow_plan_current_partial_progress_ready": False,
            "remaining_flow_plan_truth_ready": False,
            "storage_artifact_partial_progress_ready": False,
            "storage_artifact_handoff_still_blocked": False,
            "broad_public_api_cutover_still_blocked": False,
            "python_retirement_still_blocked": False,
            "safe_current_lane_still_bounded_prep": False,
            "remaining_flow_plan_still_approval_first_only": False,
            "phase_e_g_gap_closure_still_blocked": False,
            "phase_f_broad_cutover_still_blocked": False,
            "leader_only_f3_cutover_still_blocked": False,
        }

    stop_line = full_replacement_current_plan_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    progress = full_replacement_current_plan_summary.get(
        "full_replacement_current_plan_partial_progress"
    )
    if not isinstance(progress, dict):
        progress = full_replacement_current_plan_summary.get(
            "storage_artifact_partial_progress"
        )
    if not isinstance(progress, dict):
        progress = {}
    conclusion = full_replacement_current_plan_summary.get("conclusion", "")
    if not isinstance(conclusion, str):
        conclusion = ""

    current_plan_truth_ready = (
        progress.get("full_replacement_current_plan_truth_ready") is True
        or stop_line.get("full_replacement_current_plan_truth_ready") is True
    )
    broad_api_readiness_current_partial_progress_ready = (
        progress.get("broad_api_readiness_current_partial_progress_ready") is True
    )
    broad_api_readiness_gate_truth_ready = (
        progress.get("broad_api_readiness_gate_truth_ready") is True
    )
    phase5_completion_truth_ready = (
        progress.get("phase5_completion_truth_ready") is True
    )
    phase_e_g_current_partial_progress_ready = (
        progress.get("phase_e_g_current_partial_progress_ready") is True
    )
    phase_e_g_gap_truth_ready = progress.get("phase_e_g_gap_truth_ready") is True
    remaining_flow_plan_current_partial_progress_ready = (
        progress.get("remaining_flow_plan_current_partial_progress_ready") is True
    )
    remaining_flow_plan_truth_ready = (
        progress.get("remaining_flow_plan_truth_ready") is True
    )
    storage_partial_ready = (
        progress.get("storage_artifact_partial_progress_ready") is True
    )
    storage_still_blocked = (
        progress.get("storage_artifact_handoff_still_blocked") is True
    )
    broad_api_still_blocked = (
        progress.get("broad_public_api_cutover_still_blocked") is True
    )
    python_retirement_still_blocked = (
        progress.get("python_retirement_still_blocked") is True
    )
    safe_current_lane = (
        progress.get("safe_current_lane_still_bounded_prep") is True
        or (
            "Phase 0 truth freeze plus bounded runtime/storage/route-family prep"
            in conclusion
            and "not broad /api cutover" in conclusion
        )
    )
    remaining_flow_plan_still_approval_first_only = (
        progress.get("remaining_flow_plan_still_approval_first_only") is True
    )
    phase_e_g_gap_closure_still_blocked = (
        progress.get("phase_e_g_gap_closure_still_blocked") is True
    )
    phase_f_broad_cutover_still_blocked = (
        progress.get("phase_f_broad_cutover_still_blocked") is True
    )
    leader_only_f3_cutover_still_blocked = (
        progress.get("leader_only_f3_cutover_still_blocked") is True
    )

    partial_progress_ready = (
        current_plan_truth_ready
        and broad_api_readiness_current_partial_progress_ready
        and broad_api_readiness_gate_truth_ready
        and phase5_completion_truth_ready
        and phase_e_g_current_partial_progress_ready
        and phase_e_g_gap_truth_ready
        and remaining_flow_plan_current_partial_progress_ready
        and remaining_flow_plan_truth_ready
        and storage_partial_ready
        and storage_still_blocked
        and broad_api_still_blocked
        and python_retirement_still_blocked
        and safe_current_lane
        and remaining_flow_plan_still_approval_first_only
        and phase_e_g_gap_closure_still_blocked
        and phase_f_broad_cutover_still_blocked
        and leader_only_f3_cutover_still_blocked
    )
    return {
        "full_replacement_current_plan_partial_progress_ready": (
            partial_progress_ready
        ),
        "full_replacement_current_plan_truth_ready": current_plan_truth_ready,
        "broad_api_readiness_current_partial_progress_ready": (
            broad_api_readiness_current_partial_progress_ready
        ),
        "broad_api_readiness_gate_truth_ready": (
            broad_api_readiness_gate_truth_ready
        ),
        "phase5_completion_truth_ready": phase5_completion_truth_ready,
        "phase_e_g_current_partial_progress_ready": (
            phase_e_g_current_partial_progress_ready
        ),
        "phase_e_g_gap_truth_ready": phase_e_g_gap_truth_ready,
        "remaining_flow_plan_current_partial_progress_ready": (
            remaining_flow_plan_current_partial_progress_ready
        ),
        "remaining_flow_plan_truth_ready": remaining_flow_plan_truth_ready,
        "storage_artifact_partial_progress_ready": storage_partial_ready,
        "storage_artifact_handoff_still_blocked": storage_still_blocked,
        "broad_public_api_cutover_still_blocked": broad_api_still_blocked,
        "python_retirement_still_blocked": python_retirement_still_blocked,
        "safe_current_lane_still_bounded_prep": safe_current_lane,
        "remaining_flow_plan_still_approval_first_only": (
            remaining_flow_plan_still_approval_first_only
        ),
        "phase_e_g_gap_closure_still_blocked": (
            phase_e_g_gap_closure_still_blocked
        ),
        "phase_f_broad_cutover_still_blocked": (
            phase_f_broad_cutover_still_blocked
        ),
        "leader_only_f3_cutover_still_blocked": (
            leader_only_f3_cutover_still_blocked
        ),
    }


def build_summary(
    *,
    phase3_execution_plan: str,
    backend_rust_readme: str,
    verification_evidence: str,
    phase3_summary: dict[str, Any] | None = None,
    full_replacement_current_plan_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    execution_plan = audit_phase3_execution_plan(phase3_execution_plan)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    phase3_current = phase3_execution_plan_current_gates(phase3_summary)
    full_replacement_current_plan_partial_progress = (
        full_replacement_current_plan_partial_progress_from_summary(
            full_replacement_current_plan_summary
        )
    )

    stop_line = {
        "phase3_execution_plan_ready": all(execution_plan.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["phase3_execution_plan_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "phase3_execution_plan_truth_ready" and not ok
    ]
    if stop_line["phase3_execution_plan_truth_ready"]:
        conclusion = (
            "Phase 3 execution-plan truth is now explicit and executable across the main addendum, "
            "README index, and verification map. The repo keeps this lane grounded as prerequisite "
            "ordering and blocker framing only beneath the executable storage/artifact blocker "
            "decomposition while the route-owner / storage sign-off row stays pending-state repo truth; "
            "approved Phase 3 cutover, route-owner / storage sign-off closure, broad public route "
            "transfer, approved route-owner sign-off, storage/artifact handoff, Phase 5 decommission, "
            "and Python retirement remain outside the current scope."
        )
    else:
        conclusion = (
            "Phase 3 execution-plan truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "phase3_execution_plan": display_path(PHASE3_EXECUTION_PLAN),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "phase3_execution_plan_current_summary": display_path(
                PHASE3_EXECUTION_PLAN_CURRENT_SUMMARY
            ),
            "full_replacement_current_plan_partial_progress_summary": display_path(
                FULL_REPLACEMENT_CURRENT_PLAN_PARTIAL_PROGRESS_SUMMARY
            ),
        },
        "checks": {
            "phase3_execution_plan": execution_plan,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "phase3_execution_plan_current": phase3_current,
            "full_replacement_current_plan_partial_progress": (
                full_replacement_current_plan_partial_progress
            ),
        },
        "phase3_execution_plan_current": phase3_current,
        "full_replacement_current_plan_partial_progress": (
            full_replacement_current_plan_partial_progress
        ),
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether the Phase 3 prerequisite execution addendum stays explicit and "
            "non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        phase3_execution_plan=_read(PHASE3_EXECUTION_PLAN),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        phase3_summary=_read_json_if_exists(PHASE3_EXECUTION_PLAN_CURRENT_SUMMARY),
        full_replacement_current_plan_summary=_read_json_if_exists(
            FULL_REPLACEMENT_CURRENT_PLAN_PARTIAL_PROGRESS_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[phase3-execution-plan-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["phase3_execution_plan_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
