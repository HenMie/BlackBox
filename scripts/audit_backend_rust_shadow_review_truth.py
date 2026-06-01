#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SHADOW_POLICY = REPO_ROOT / "docs/backend-rust/shadow-mirror-policy.md"
SHADOW_PACKET = (
    REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
)
ROUTE_OWNER_APPROVAL_PACKET = (
    REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
)
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
SHADOW_REVIEW_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/shadow-review-current/summary.json"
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
        / f"backend-rust-shadow-review-truth-{now_utc_compact()}"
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


def audit_shadow_policy(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_shadow_policy_read_only_and_pending": _has_all(
            normalized,
            "Status: approval-ready draft",
            "This policy only permits **read-only parity capture** or **shadow replay**.",
            "It does **not** permit:",
            "Rust becoming a production write owner",
            "- [x] first live shadow sample-set review packet exists",
            "- [ ] first live shadow sample set reviewed by approver",
        ),
        "keeps_shadow_policy_review_scope_narrow": _has_all(
            normalized,
            "current repo state: the policy and packet are review-ready, while live shadow traffic remains disabled",
            "current review-safe scope: only the packet's read-only or replay-only sample sets; no job-runtime, storage/artifact, or public write-owner transfer is under review here",
            "before any live shadow lane is enabled",
        ),
    }


def audit_shadow_packet(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    review_rows = _table_rows(content, "## Approver review metadata scaffold")
    review_row = next(
        row
        for row in review_rows
        if row["Review item"] == "First live shadow sample-set review"
    )
    return {
        "keeps_shadow_packet_review_ready_only": _has_all(
            normalized,
            "Status: review-ready packet (approver review pending)",
            "It is a reviewer-facing preparation artifact only.",
            "It does **not** by itself approve or prove:",
            "live shadow enablement",
            "broad public `/api` cutover",
            "storage/artifact ownership handoff",
            "Phase 5 Python retirement",
            "must be described as **review-ready**, not reviewed or approved.",
        ),
        "keeps_shadow_packet_approver_pending_and_scope_narrow": _has_all(
            review_row["Current status"],
            "Review-ready; external review pending",
        )
        and _has_all(
            review_row["Review record to capture"],
            "approver name",
            "review date",
            "verdict",
            "accepted sample sets",
            "blocked sample sets",
        )
        and _has_all(
            normalized,
            "remaining blocker is now **approver review**, not missing reviewer-packet preparation",
            "that a live shadow lane has already been approved",
            "that a live shadow lane has already been executed",
        ),
    }


def audit_route_owner_packet(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    readiness_rows = _table_rows(content, "## Current repo-side readiness summary")
    shadow_row = next(
        row for row in readiness_rows if row["Decision area"] == "First live shadow sample-set review"
    )
    signoff_rows = _table_rows(content, "## Sign-off tracking scaffold")
    tracking_row = next(
        row for row in signoff_rows if row["Decision item"] == "First live shadow sample-set review"
    )
    return {
        "tracks_shadow_review_as_review_ready_only": _has_all(
            shadow_row["Remaining repo-side blocker"],
            "approver review is still missing while live shadow remains disabled",
        )
        and _has_all(
            shadow_row["Why this still matters in Phase A"],
            "ready for review, but not for live shadow enablement",
        ),
        "keeps_shadow_tracking_pending": _has_all(
            tracking_row["Current status"],
            "Review-ready packet; approver review pending",
        )
        and _has_all(
            tracking_row["Exact next action"],
            "requests an explicit review verdict on the proposed sample-set table and shadow policy linkage",
        )
        and _has_all(
            normalized,
            "first live shadow sample set reviewed by approver",
            "without enabling any live shadow lane",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_shadow_review_gate_open": _has_all(
            normalized,
            "Approval and shadow-review gates remain open",
            "shadow sample review sign-offs are still unchecked",
            "Even the current narrow candidate-write evidence is not yet fully approved for broader handoff decisions",
            "first live shadow sample-set review.",
        ),
        "keeps_phase5_nonclaim_explicit": _has_all(
            normalized,
            "Python retirement is also still blocked by open approval/review gates",
            "completed Phase 5 Python decommission",
        ),
        "keeps_shadow_review_below_storage_artifact_blocker_truth": _has_all(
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
        "indexes_shadow_review_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_shadow_review_truth.py`",
            "`shadow-mirror-policy.md`",
            "`first-live-shadow-sample-set-packet-20260328.md`",
            "`route-owner-approval-packet-20260328.md`",
            "`phase5-decommission-blockers-20260329.md`",
            "grounded as review-ready + approver-pending only beneath the executable storage/artifact blocker decomposition rather than drifting into live shadow enablement, storage/artifact ownership handoff, or broader cutover claims.",
        ),
        "keeps_shadow_review_nonclaims_explicit": _has_all(
            normalized,
            "The shadow review truth audit is **not** live shadow enablement, **not** external approver review completion, **not** broad public `/api` cutover, **not** storage/artifact ownership handoff, **not** Phase 5 decommission, and **not** Python retirement.",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Shadow review truth audit")
    normalized = _normalize(section)
    return {
        "indexes_shadow_review_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_shadow_review_truth.py --artifacts-dir .omx/artifacts/shadow-review-truth-audit",
            "shadow-mirror-policy.md",
            "first-live-shadow-sample-set-packet-20260328.md",
            "route-owner-approval-packet-20260328.md",
            "phase5-decommission-blockers-20260329.md",
            "still keep the shadow review lane grounded as review-ready and approver-pending only beneath the executable storage/artifact blocker decomposition.",
        ),
        "keeps_shadow_review_truth_stop_line": _has_all(
            normalized,
            "does **not** prove live shadow enablement",
            "does **not** prove external approver review completion",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
            "does **not** prove broad public `/api` cutover - it does **not** prove storage/artifact ownership handoff - it does **not** prove Phase 5 decommission",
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


def shadow_review_current_summary_gates(
    shadow_review_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not shadow_review_summary:
        return {
            "shadow_review_current_ready": False,
            "approved_shadow_review_signoff_ready": False,
            "accepted_sample_sets_ready": False,
            "shadow_review_dependency_chain_ready": False,
            "shadow_review_nonclaims_preserved": False,
        }

    signoff_ready = _approval_ref_ready(
        shadow_review_summary.get("shadow_review_signoff")
    )

    accepted_sample_sets = shadow_review_summary.get("accepted_sample_sets")
    sample_sets_ready = (
        isinstance(accepted_sample_sets, list)
        and bool(accepted_sample_sets)
        and all(
            isinstance(sample_set, str) and bool(sample_set)
            for sample_set in accepted_sample_sets
        )
    )

    stop_line = shadow_review_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("shadow_policy_read_only_ready") is True
        and stop_line.get("shadow_packet_review_ready") is True
        and stop_line.get("route_owner_approval_packet_ready") is True
        and stop_line.get("phase5_blocker_nonclaims_ready") is True
    )

    non_claims = " ".join(shadow_review_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove live shadow enablement." in non_claims
        and "It does not prove broad public /api cutover." in non_claims
        and "It does not prove storage/artifact handoff." in non_claims
        and "It does not prove Phase 5 decommission." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        signoff_ready
        and sample_sets_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "shadow_review_current_ready": current_ready,
        "approved_shadow_review_signoff_ready": signoff_ready,
        "accepted_sample_sets_ready": sample_sets_ready,
        "shadow_review_dependency_chain_ready": dependency_ready,
        "shadow_review_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    shadow_policy: str,
    shadow_packet: str,
    route_owner_approval_packet: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
    shadow_review_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    policy = audit_shadow_policy(shadow_policy)
    packet = audit_shadow_packet(shadow_packet)
    route_owner_packet = audit_route_owner_packet(route_owner_approval_packet)
    phase5 = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    shadow_review_current = shadow_review_current_summary_gates(shadow_review_summary)
    stop_line = {
        "shadow_policy_ready": all(policy.values()),
        "shadow_packet_ready": all(packet.values()),
        "route_owner_approval_packet_ready": all(route_owner_packet.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["shadow_review_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name for name, ok in stop_line.items() if name != "shadow_review_truth_ready" and not ok
    ]
    if stop_line["shadow_review_truth_ready"]:
        conclusion = (
            "Shadow review readiness truth is now explicit and executable across the shadow policy, first live shadow packet, "
            "route-owner approval packet, Phase 5 blocker matrix, README index, and verification map. The repo keeps these artifacts "
            "as review-ready and pending approver review only while the Phase 5 blocker matrix still points back to executable "
            "storage/artifact blocker decomposition rather than implied handoff readiness. Live shadow enablement, broad public cutover, "
            "storage/artifact ownership handoff, Phase 5 decommission, and Python retirement remain outside the current scope."
        )
    else:
        conclusion = (
            "Shadow review readiness truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "shadow_policy": display_path(SHADOW_POLICY),
            "shadow_packet": display_path(SHADOW_PACKET),
            "route_owner_approval_packet": display_path(ROUTE_OWNER_APPROVAL_PACKET),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "shadow_review_current_summary": display_path(SHADOW_REVIEW_CURRENT_SUMMARY),
        },
        "checks": {
            "shadow_policy": policy,
            "shadow_packet": packet,
            "route_owner_approval_packet": route_owner_packet,
            "phase5_blockers": phase5,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "shadow_review_current": shadow_review_current,
        },
        "shadow_review_current": shadow_review_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether shadow review readiness stays explicit and non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        shadow_policy=_read(SHADOW_POLICY),
        shadow_packet=_read(SHADOW_PACKET),
        route_owner_approval_packet=_read(ROUTE_OWNER_APPROVAL_PACKET),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        shadow_review_summary=_read_json_if_exists(SHADOW_REVIEW_CURRENT_SUMMARY),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[shadow-review-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["shadow_review_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
