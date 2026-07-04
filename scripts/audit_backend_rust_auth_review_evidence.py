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
        / f"backend-rust-auth-review-evidence-audit-{now_utc_compact()}"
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
    auth_artifact_row = next(
        row
        for row in artifact_rows
        if row["Artifact"] == "`audit_backend_rust_auth_hybrid_truth.py`"
    )
    auth_signoff_row = next(
        row
        for row in signoff_rows
        if row["Decision item"] == "Auth route-family Rust-owned closeout"
    )
    return {
        "includes_auth_truth_audit_artifact": (
            auth_artifact_row["Current status"] == "repo-backed truth audit"
            and "current auth route-family is Rust-owned" in auth_artifact_row["Purpose"]
            and "`AUTH_API_UPSTREAM` / `DEFAULT_API_UPSTREAM` split"
            in auth_artifact_row["Purpose"]
            and "no mounted Python auth rollback target" in auth_artifact_row["Purpose"]
        ),
        "includes_auth_truth_audit_in_evidence_bundle": _has_all(
            auth_signoff_row["Repo-side evidence bundle"],
            "`route-owner-manifest-v0.md`",
            "`auth-compat-gate-notes.md`",
            "`public-auth-gateway-verification.md`",
            "`control-plane-rollback-runbook.md`",
            "`audit_backend_rust_auth_hybrid_truth.py`",
        ),
        "keeps_auth_hybrid_review_narrow": _has_all(
            auth_signoff_row["Current status"],
            "no mounted Python auth rollback target",
        )
        and _has_all(
            auth_signoff_row["Sign-off record to capture"],
            "no-Python-auth-rollback acknowledgement",
            "remaining non-auth Python stop-lines",
            "approved Rust-owned auth scope",
        )
        and "without widening it into broad public `/api` cutover, non-auth Python router retirement, or Python retirement"
        in auth_signoff_row["Exact next action"]
        and _has_all(
            reviewer_ask,
            "Rust-owned auth boundary",
            "no mounted Python auth rollback target",
            "does not imply broad public `/api` cutover",
            "non-auth Python router retirement",
        )
        and _has_all(
            hard_stop,
            "no mounted Python auth rollback target",
            "non-auth Python router retirement",
            "Python retirement / Phase 5 decommission",
            "its reviewed approval scope is still pending",
        )
        and "Python retirement / Phase 5 decommission" in normalized,
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    matrix_rows = _table_rows(content, "## Current blocker matrix")
    truthful_statement = _normalize(_section(content, "## Truthful current statement"))
    broad_public_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Broad public `/api` route ownership now defaults to Rust"
    )
    auth_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Auth route-family Python rollback dependency is retired"
    )
    return {
        "includes_auth_truth_audit_artifact": "scripts/audit_backend_rust_auth_hybrid_truth.py"
        in auth_row["Exact repo evidence"],
        "uses_auth_truth_audit_as_blocker_evidence": _has_all(
            auth_row["Exact repo evidence"],
            "docs/backend-rust/public-auth-gateway-verification.md",
            "docs/backend-rust/control-plane-rollback-runbook.md",
            "scripts/audit_backend_rust_auth_hybrid_truth.py",
        ),
        "keeps_phase5_stop_line_narrow": _has_all(
            broad_public_row["Why Phase 5 is still blocked"],
            "Broad public `/api` ingress no longer blocks Phase 5",
            "does not prove Python retirement",
        )
        and _has_all(
            auth_row["Why Phase 5 is still blocked"],
            "Auth no longer blocks Phase 5 via a Python auth rollback target",
            "Python retirement proof",
        )
        and _has_all(
            truthful_statement,
            "Rust-owned auth route-family",
            "not as approval for broader route-owner expansion, broad public `/api` cutover, non-auth Python router retirement, or Phase 5 decommission",
            "Python retirement is still blocked",
        )
        and _has_all(
            normalized,
            "completed Phase 5 Python decommission",
        ),
    }


def audit_backend_rust_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    auth_status = _normalize(_section(content, "## Current auth route-family status"))
    return {
        "indexes_auth_review_evidence_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_auth_review_evidence.py`",
            "`route-owner-approval-packet-20260328.md`",
            "`phase5-decommission-blockers-20260329.md`",
        ),
        "keeps_auth_review_index_narrow": (
            "The reviewer-facing auth packet/blocker audit is **not** broad public `/api` cutover, **not** non-auth Python router retirement, **not** storage/artifact handoff, **not** runtime/scheduler handoff, **not** approval/review closure, and **not** Python retirement."
            in auth_status
        )
        and _has_all(
            normalized,
            "Rust-owned auth with no Python auth rollback target",
            "not broad public `/api` cutover",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    reviewer_audit_section = _section(content, "## Reviewer-facing auth evidence audit")
    reviewer_audit = _normalize(reviewer_audit_section)
    return {
        "tracks_auth_review_audit_command": _has_all(
            reviewer_audit,
            "python3 scripts/audit_backend_rust_auth_review_evidence.py --artifacts-dir .omx/artifacts/auth-review-evidence-audit",
            "route-owner-approval-packet-20260328.md",
            "phase5-decommission-blockers-20260329.md",
            "audit_backend_rust_auth_hybrid_truth.py",
        ),
        "keeps_verification_stop_line_narrow": _has_all(
            reviewer_audit,
            "reviewer-facing auth evidence only",
        )
        and _has_all(
            reviewer_audit_section,
            "it does **not** prove broad public `/api` cutover",
            "it does **not** prove non-auth Python router retirement",
            "it does **not** prove storage/artifact handoff",
            "it does **not** prove runtime/scheduler handoff",
            "it does **not** prove approval/review closure",
            "it does **not** prove live approver sign-off",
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
    stop_line["auth_review_evidence_audit_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "auth_review_evidence_audit_ready" and not ok
    ]
    if stop_line["auth_review_evidence_audit_ready"]:
        conclusion = (
            "Reviewer-facing auth evidence is now explicit and executable "
            "across the packet, blocker, README index, and verification map: "
            "the compatibility-named auth truth audit stays narrow, Rust-owned, "
            "and distinct from broad public `/api` cutover, non-auth Python "
            "router retirement, storage/artifact handoff, runtime/scheduler "
            "handoff, approval/review closure, or Python retirement."
        )
    else:
        conclusion = (
            "Reviewer-facing auth evidence still drifts across approval/blocker "
            "artifacts: " + ", ".join(failing_checks) + "."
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
            "Audit whether reviewer-facing auth approval/blocker artifacts "
            "explicitly carry the repo-backed auth hybrid truth audit."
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
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[auth-review-evidence-audit] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["auth_review_evidence_audit_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
