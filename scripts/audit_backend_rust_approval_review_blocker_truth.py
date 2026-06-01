#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
PHASE_A_SIGNOFF_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_phase_a_signoff_scaffolds.py"
ROUTE_OWNER_READINESS_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py"
)
SHADOW_REVIEW_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_shadow_review_truth.py"
STORAGE_APPROVAL_READINESS_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_storage_approval_readiness_truth.py"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
APPROVAL_REVIEW_CLOSURE_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/approval-review-closure-current/summary.json"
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
        / f"backend-rust-approval-review-blocker-truth-{now_utc_compact()}"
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


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    truthful_statement = _normalize(_section(content, "## Truthful current statement"))
    matrix_rows = _table_rows(content, "## Current blocker matrix")
    approval_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Approval and shadow-review gates remain open"
    )
    return {
        "indexes_approval_review_blocker_subaudits": _has_all(
            approval_row["Exact repo evidence"],
            "docs/backend-rust/route-owner-approval-packet-20260328.md",
            "docs/backend-rust/shadow-mirror-policy.md",
            "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md",
            "scripts/audit_backend_rust_phase_a_signoff_scaffolds.py",
            "scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py",
            "scripts/audit_backend_rust_shadow_review_truth.py",
            "scripts/audit_backend_rust_storage_approval_readiness_truth.py",
            "scripts/audit_backend_rust_approval_review_blocker_truth.py",
        ),
        "keeps_approval_review_blocker_pending_only": _has_all(
            approval_row["Current ownership truth"],
            "Required route-owner, job/runtime, storage, and shadow sample review sign-offs are still unchecked",
        )
        and _has_all(
            approval_row["Why Phase 5 is still blocked"],
            "not yet fully approved for broader handoff decisions",
        )
        and _has_all(
            truthful_statement,
            "The approval/review blocker now also points back to executable `scripts/audit_backend_rust_approval_review_blocker_truth.py` blocker truth only: the Phase A scaffold, route-owner readiness, storage approval-readiness, and shadow review lanes all remain pending-state repo truth rather than implied sign-off closure, live shadow enablement, or handoff readiness.",
            "The route-owner / rollback-owner artifact set now also points back to executable `scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py` readiness truth only: approval-ready with external verdict pending only",
            "The storage migration ADR still remains approval-ready plus approver-pending only",
            "The shadow review lane now also points back to executable `scripts/audit_backend_rust_shadow_review_truth.py` review truth only: review-ready + approver-pending only beneath that same approval/review blocker chain, not live shadow enablement or approval closure.",
            "Python retirement is also still blocked by open approval/review gates",
        )
        and _has_all(
            normalized,
            "This artifact does **not** approve Phase 5 decommission.",
            "completed Phase 5 Python decommission",
        ),
    }


def audit_phase_a_signoff_audit(content: str) -> dict[str, bool]:
    return {
        "keeps_phase_a_scaffold_lane_pending_only": _has_all(
            content,
            '"Phase A sign-off scaffolds are now explicit and executable across "',
            '"external approver sign-off, live shadow enablement, broad public "',
            '"`/api` cutover, and Python retirement outside the current scope."',
        )
    }


def audit_route_owner_readiness_audit(content: str) -> dict[str, bool]:
    return {
        "keeps_route_owner_lane_pending_only": _has_all(
            content,
            "Route-owner artifact readiness truth is now explicit and executable across the approval packet",
            "approval-ready with external verdict pending only",
            "pending storage sign-off row stays pending-state repo truth",
            "approved sign-off, broad public cutover, storage/artifact handoff, Phase 5 decommission, and Python retirement remain outside the current scope.",
        )
    }


def audit_shadow_review_audit(content: str) -> dict[str, bool]:
    return {
        "keeps_shadow_review_lane_pending_only": _has_all(
            content,
            '"Shadow review readiness truth is now explicit and executable across the shadow policy, first live shadow packet, "',
            '"as review-ready and pending approver review only while the Phase 5 blocker matrix still points back to executable "',
            '"storage/artifact blocker decomposition rather than implied handoff readiness. Live shadow enablement, broad public cutover, "',
            '"storage/artifact ownership handoff, Phase 5 decommission, and Python retirement remain outside the current scope."',
        )
    }


def audit_storage_approval_audit(content: str) -> dict[str, bool]:
    return {
        "keeps_storage_approval_lane_pending_only": _has_all(
            content,
            '"Storage approval-readiness truth is now explicit and executable across the "',
            '"storage ADR, route-owner approval packet, route-owner manifest, Phase 5 "',
            '"blocker matrix, README index, and verification map. The repo keeps storage "',
            '"migration at approval-ready plus approver-pending state rather than drifting "',
            '"into owner handoff or decommission claims."',
            '"does **not** prove storage/artifact ownership handoff"',
            '"does **not** prove external approver sign-off"',
            '"does **not** prove cleanup-handoff / old-cleaner-disablement proof completion"',
            '"does **not** prove Phase 5 decommission"',
            '"does **not** prove Python retirement"',
        )
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_approval_review_blocker_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_approval_review_blocker_truth.py`",
            "`phase5-decommission-blockers-20260329.md`",
            "`audit_backend_rust_phase_a_signoff_scaffolds.py`",
            "`audit_backend_rust_route_owner_artifact_readiness_truth.py`",
            "`audit_backend_rust_shadow_review_truth.py`",
            "`audit_backend_rust_storage_approval_readiness_truth.py`",
            "approval/review closure blocker stays grounded as Phase A scaffold, route-owner readiness, storage approval-readiness, and shadow review pending-state truth only",
            "external approver sign-off",
            "route-owner / storage sign-off row closure",
            "external shadow review completion",
            "live shadow enablement",
        ),
        "keeps_approval_review_blocker_nonclaims_explicit": _has_all(
            normalized,
            "The approval/review blocker truth audit is **not** external approver sign-off",
            "**not** route-owner / storage sign-off row closure",
            "**not** external shadow review completion",
            "**not** live shadow enablement",
            "**not** broad public `/api` cutover",
            "**not** storage/artifact ownership handoff",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Approval/review blocker truth audit")
    normalized = _normalize(section)
    return {
        "indexes_approval_review_blocker_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_approval_review_blocker_truth.py --artifacts-dir .omx/artifacts/approval-review-blocker-truth-audit",
            "phase5-decommission-blockers-20260329.md",
            "audit_backend_rust_phase_a_signoff_scaffolds.py",
            "audit_backend_rust_route_owner_artifact_readiness_truth.py",
            "audit_backend_rust_shadow_review_truth.py",
            "audit_backend_rust_storage_approval_readiness_truth.py",
            "approval/review closure grounded as Phase A scaffold, route-owner readiness, storage approval-readiness, and shadow review pending-state truth only",
        ),
        "keeps_approval_review_blocker_verification_nonclaims_explicit": _has_all(
            section,
            "does **not** prove external approver sign-off",
            "does **not** prove route-owner / storage sign-off row closure",
            "does **not** prove external shadow review completion",
            "does **not** prove live shadow enablement",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
            "does **not** prove Phase 5 blocker closure",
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


def approval_review_closure_current_summary_gates(
    closure_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not closure_summary:
        return {
            "approval_review_closure_current_ready": False,
            "approved_closure_signoff_ready": False,
            "approval_review_dependency_chain_ready": False,
            "approval_review_nonclaims_preserved": False,
        }

    signoff_ready = _approval_ref_ready(
        closure_summary.get("approval_review_closure_signoff")
    )

    stop_line = closure_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("phase_a_signoff_current_ready") is True
        and stop_line.get("route_owner_approval_current_ready") is True
        and stop_line.get("storage_approval_current_ready") is True
        and stop_line.get("shadow_review_current_ready") is True
    )

    non_claims = " ".join(closure_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove live shadow enablement." in non_claims
        and "It does not prove broad public /api cutover." in non_claims
        and "It does not prove storage/artifact ownership handoff." in non_claims
        and "It does not prove Phase 5 decommission." in non_claims
        and "It does not prove Python retirement." in non_claims
        and "It does not prove all Phase 5 blockers are closed." in non_claims
    )
    current_ready = signoff_ready and dependency_ready and nonclaims_preserved

    return {
        "approval_review_closure_current_ready": current_ready,
        "approved_closure_signoff_ready": signoff_ready,
        "approval_review_dependency_chain_ready": dependency_ready,
        "approval_review_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    phase5_blockers: str,
    phase_a_signoff_audit: str,
    route_owner_readiness_audit: str,
    shadow_review_audit: str,
    storage_approval_readiness_audit: str,
    backend_rust_readme: str,
    verification_evidence: str,
    approval_review_closure_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    blockers = audit_phase5_blockers(phase5_blockers)
    phase_a = audit_phase_a_signoff_audit(phase_a_signoff_audit)
    route_owner = audit_route_owner_readiness_audit(route_owner_readiness_audit)
    shadow_review = audit_shadow_review_audit(shadow_review_audit)
    storage_approval = audit_storage_approval_audit(storage_approval_readiness_audit)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    approval_review_closure_current = approval_review_closure_current_summary_gates(
        approval_review_closure_summary
    )

    stop_line = {
        "phase5_blockers_ready": all(blockers.values()),
        "phase_a_signoff_audit_ready": all(phase_a.values()),
        "route_owner_readiness_audit_ready": all(route_owner.values()),
        "shadow_review_audit_ready": all(shadow_review.values()),
        "storage_approval_readiness_audit_ready": all(storage_approval.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["approval_review_blocker_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "approval_review_blocker_truth_ready" and not ok
    ]
    if stop_line["approval_review_blocker_truth_ready"]:
        conclusion = (
            "Approval/review blocker truth is now explicit and executable across the Phase 5 blocker matrix, the Phase A scaffold audit, route-owner readiness truth, shadow review truth, storage approval-readiness truth, README index, and verification map. The repo keeps approval/review closure grounded as pending-state truth only rather than drifting into sign-off closure, live shadow enablement, or broader handoff claims."
        )
    else:
        conclusion = (
            "Approval/review blocker truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "phase_a_signoff_audit": display_path(PHASE_A_SIGNOFF_AUDIT),
            "route_owner_readiness_audit": display_path(ROUTE_OWNER_READINESS_AUDIT),
            "shadow_review_audit": display_path(SHADOW_REVIEW_AUDIT),
            "storage_approval_readiness_audit": display_path(STORAGE_APPROVAL_READINESS_AUDIT),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "approval_review_closure_current_summary": display_path(
                APPROVAL_REVIEW_CLOSURE_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "phase5_blockers": blockers,
            "phase_a_signoff_audit": phase_a,
            "route_owner_readiness_audit": route_owner,
            "shadow_review_audit": shadow_review,
            "storage_approval_readiness_audit": storage_approval,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "approval_review_closure_current": approval_review_closure_current,
        },
        "approval_review_closure_current": approval_review_closure_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether the Phase 5 approval/review closure blocker stays explicit and non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=None,
        help="Optional directory for the generated summary.json artifact.",
    )
    args = parser.parse_args()

    summary = build_summary(
        phase5_blockers=_read(PHASE5_BLOCKERS),
        phase_a_signoff_audit=_read(PHASE_A_SIGNOFF_AUDIT),
        route_owner_readiness_audit=_read(ROUTE_OWNER_READINESS_AUDIT),
        shadow_review_audit=_read(SHADOW_REVIEW_AUDIT),
        storage_approval_readiness_audit=_read(STORAGE_APPROVAL_READINESS_AUDIT),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        approval_review_closure_summary=_read_json_if_exists(
            APPROVAL_REVIEW_CLOSURE_CURRENT_SUMMARY
        ),
    )

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")

    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nWrote {display_path(summary_path)}")
    return 0 if summary["stop_line"]["approval_review_blocker_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
