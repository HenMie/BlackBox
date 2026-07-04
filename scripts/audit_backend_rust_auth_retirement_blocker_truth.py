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
AUTH_HYBRID_TRUTH_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_auth_hybrid_truth.py"
AUTH_REVIEW_EVIDENCE_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_auth_review_evidence.py"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
AUTH_RETIREMENT_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/auth-retirement-current/summary.json"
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
        / f"backend-rust-auth-retirement-blocker-truth-{now_utc_compact()}"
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
    rows = _table_rows(content, "## Current blocker matrix")
    auth_row = next(
        row for row in rows if row["Blocker"] == "Auth route-family Python rollback dependency is retired"
    )
    return {
        "indexes_auth_retirement_blocker_subaudits": _has_all(
            auth_row["Exact repo evidence"],
            "docs/backend-rust/public-auth-gateway-verification.md",
            "docs/backend-rust/control-plane-rollback-runbook.md",
            "scripts/audit_backend_rust_auth_hybrid_truth.py",
            "scripts/audit_backend_rust_auth_review_evidence.py",
            "scripts/audit_backend_rust_auth_retirement_blocker_truth.py",
        ),
        "keeps_auth_retirement_blocker_pending_only": _has_all(
            auth_row["Current ownership truth"],
            "routes to Rust by default at the gateway",
            "no longer mounts `auth.router`",
            "not a mounted production or rollback route target",
        )
        and _has_all(
            auth_row["Why Phase 5 is still blocked"],
            "Auth no longer blocks Phase 5 via a Python auth rollback target",
            "Python retirement proof",
        )
        and _has_all(
            truthful_statement,
            "The auth route-family is now Rust-owned with no mounted Python auth rollback target; treat the executable auth truth audit as route-family-specific confidence only, not as approval for broader route-owner expansion, broad public `/api` cutover, non-auth Python router retirement, or Phase 5 decommission.",
            "The auth retirement audit now also points back to executable `scripts/audit_backend_rust_auth_retirement_blocker_truth.py` truth only: it keeps the Rust-owned auth route-family, retired Python auth rollback target, reviewer-facing auth packet/blocker evidence, README index, and verification map synchronized while broad public `/api`, non-auth Python routers, storage/artifact ownership, approval/review closure, Rust-only production verification, and Python retirement remain blocked by current repo truth, while runtime/scheduler ownership is source-bound ready.",
        )
        and _has_all(
            normalized,
            "This artifact does **not** approve Phase 5 decommission.",
            "completed Phase 5 Python decommission",
            "- auth-specific Python rollback target (retired; keep nonclaims explicit)",
        ),
    }


def audit_auth_hybrid_truth(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_auth_hybrid_truth_route_family_only": _has_all(
            normalized,
            "no mounted Python auth rollback target",
            "route-family-specific confidence only",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove non-auth Python router retirement",
            "does **not** prove Python retirement",
        )
    }


def audit_auth_review_evidence(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_auth_review_evidence_review_only": _has_all(
            normalized,
            "Rust-owned auth route-family",
            "no mounted Python auth rollback target",
            "it does **not** prove approval/review closure",
            "it does **not** prove live approver sign-off",
            "it does **not** prove Python retirement",
        )
    }


def audit_readme(content: str) -> dict[str, bool]:
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    auth_status = _normalize(_section(content, "## Current auth route-family status"))
    return {
        "indexes_auth_retirement_blocker_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_auth_retirement_blocker_truth.py`",
            "`audit_backend_rust_auth_hybrid_truth.py`",
            "`audit_backend_rust_auth_review_evidence.py`",
            "top-level auth-retirement stop-line stays executable",
        ),
        "keeps_auth_retirement_nonclaims_explicit": _has_all(
            auth_status,
            "`audit_backend_rust_auth_retirement_blocker_truth.py` remains the compatibility-named auth-retirement audit",
            "old auth-specific Python rollback blocker has been retired",
            "broad public `/api`",
            "Python retirement",
            "This is the first Rust-owned public route-family in the repo with its Python rollback target retired",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Auth-retirement blocker truth audit")
    normalized = _normalize(section)
    return {
        "indexes_auth_retirement_blocker_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_auth_retirement_blocker_truth.py --artifacts-dir .omx/artifacts/auth-retirement-blocker-truth-audit",
            "phase5-decommission-blockers-20260329.md",
            "audit_backend_rust_auth_hybrid_truth.py",
            "audit_backend_rust_auth_review_evidence.py",
            "old auth-specific Python rollback blocker is retired",
            "broader Phase 5 blockers remain open",
            "reviewer-facing auth evidence",
            "no Python auth rollback target",
        ),
        "keeps_auth_retirement_verification_nonclaims_explicit": _has_all(
            section,
            "does **not** prove broad public `/api` cutover",
            "does **not** prove non-auth Python router retirement",
            "does **not** prove storage/artifact handoff",
            "does **not** prove runtime/scheduler handoff",
            "does **not** prove approval/review closure",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
            "does **not** prove Phase 5 blocker closure",
        ),
    }



def _auth_retirement_evidence_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def auth_retirement_summary_gates(
    auth_retirement_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not auth_retirement_summary:
        return {
            "auth_retirement_current_ready": False,
            "auth_route_owner_transfer_ready": False,
            "python_rollback_removed_ready": False,
            "auth_review_signoff_ready": False,
            "auth_retirement_nonclaims_preserved": False,
        }

    auth_route = auth_retirement_summary.get("auth_route_family")
    if not isinstance(auth_route, dict):
        auth_route = auth_retirement_summary.get("route_family")
    route_owner_transfer_ready = _auth_retirement_evidence_ready(auth_route)
    python_rollback_removed_ready = _auth_retirement_evidence_ready(
        auth_retirement_summary.get("python_rollback_removed")
    )
    auth_review_signoff_ready = _auth_retirement_evidence_ready(
        auth_retirement_summary.get("auth_review_signoff")
    )

    stop_line = auth_retirement_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("auth_retirement_ready") is True
        and stop_line.get("auth_route_family_owner_transfer_ready") is True
        and stop_line.get("auth_python_rollback_removed_ready") is True
        and stop_line.get("auth_review_signoff_ready") is True
    )

    non_claims = " ".join(auth_retirement_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove broad public /api cutover." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        route_owner_transfer_ready
        and python_rollback_removed_ready
        and auth_review_signoff_ready
        and dependency_ready
        and nonclaims_preserved
    )
    return {
        "auth_retirement_current_ready": current_ready,
        "auth_route_owner_transfer_ready": route_owner_transfer_ready,
        "python_rollback_removed_ready": python_rollback_removed_ready,
        "auth_review_signoff_ready": auth_review_signoff_ready,
        "auth_retirement_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    phase5_blockers: str,
    auth_hybrid_truth_audit: str,
    auth_review_evidence_audit: str,
    backend_rust_readme: str,
    verification_evidence: str,
    auth_retirement_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    blockers = audit_phase5_blockers(phase5_blockers)
    auth_hybrid = audit_auth_hybrid_truth(auth_hybrid_truth_audit)
    auth_review = audit_auth_review_evidence(auth_review_evidence_audit)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    auth_retirement_current = auth_retirement_summary_gates(
        auth_retirement_summary
    )

    stop_line = {
        "phase5_blockers_ready": all(blockers.values()),
        "auth_hybrid_truth_audit_ready": all(auth_hybrid.values()),
        "auth_review_evidence_audit_ready": all(auth_review.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["auth_retirement_blocker_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "auth_retirement_blocker_truth_ready" and not ok
    ]
    if stop_line["auth_retirement_blocker_truth_ready"]:
        conclusion = (
            "Auth-retirement blocker truth is now explicit and executable across "
            "the Phase 5 blocker matrix, repo-backed auth hybrid truth, "
            "reviewer-facing auth evidence, README index, and verification map. "
            "This records that the old auth-specific Python rollback blocker is "
            "retired without drifting into broad public `/api` cutover, "
            "non-auth Python router retirement, storage/artifact handoff, "
            "runtime/scheduler handoff, approval/review closure, Phase 5 "
            "decommission, or Python retirement."
        )
    else:
        conclusion = (
            "Auth-retirement blocker truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "auth_hybrid_truth_audit": display_path(AUTH_HYBRID_TRUTH_AUDIT),
            "auth_review_evidence_audit": display_path(AUTH_REVIEW_EVIDENCE_AUDIT),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "auth_retirement_current_summary": display_path(
                AUTH_RETIREMENT_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "phase5_blockers": blockers,
            "auth_hybrid_truth_audit": auth_hybrid,
            "auth_review_evidence_audit": auth_review,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "auth_retirement_current": auth_retirement_current,
        },
        "auth_retirement_current": auth_retirement_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether the top-level Phase 5 auth-retirement blocker stays "
            "explicit and non-overclaiming across repo-facing artifacts."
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
        phase5_blockers=_read(PHASE5_BLOCKERS),
        auth_hybrid_truth_audit=_read(AUTH_HYBRID_TRUTH_AUDIT),
        auth_review_evidence_audit=_read(AUTH_REVIEW_EVIDENCE_AUDIT),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        auth_retirement_summary=_read_json_if_exists(
            AUTH_RETIREMENT_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[auth-retirement-blocker-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["auth_retirement_blocker_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
