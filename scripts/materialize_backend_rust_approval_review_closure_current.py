#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/approval-review-closure-current/summary.json"
APPROVAL_REVIEW_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_approval_review_blocker_truth.py"
PHASE5_BLOCKERS = REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
PHASE_A_SIGNOFF_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_phase_a_signoff_scaffolds.py"
ROUTE_OWNER_READINESS_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py"
SHADOW_REVIEW_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_shadow_review_truth.py"
STORAGE_APPROVAL_READINESS_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_storage_approval_readiness_truth.py"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"

REQUIRED_NON_CLAIMS = [
    "It does not prove live shadow enablement.",
    "It does not prove broad public /api cutover.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove Phase 5 decommission.",
    "It does not prove Python retirement.",
    "It does not prove all Phase 5 blockers are closed.",
]


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _load_audit_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_approval_review_blocker_truth", APPROVAL_REVIEW_AUDIT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {APPROVAL_REVIEW_AUDIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_truth_summary() -> dict[str, Any]:
    audit = _load_audit_module()
    return audit.build_summary(
        phase5_blockers=PHASE5_BLOCKERS.read_text(),
        phase_a_signoff_audit=PHASE_A_SIGNOFF_AUDIT.read_text(),
        route_owner_readiness_audit=ROUTE_OWNER_READINESS_AUDIT.read_text(),
        shadow_review_audit=SHADOW_REVIEW_AUDIT.read_text(),
        storage_approval_readiness_audit=STORAGE_APPROVAL_READINESS_AUDIT.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        approval_review_closure_summary=None,
    )


def build_summary(*, truth_summary: dict[str, Any]) -> dict[str, Any]:
    stop_line = truth_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    checks = truth_summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}

    phase_a_ready = stop_line.get("phase_a_signoff_audit_ready") is True
    route_owner_ready = stop_line.get("route_owner_readiness_audit_ready") is True
    storage_ready = stop_line.get("storage_approval_readiness_audit_ready") is True
    shadow_ready = stop_line.get("shadow_review_audit_ready") is True
    truth_ready = stop_line.get("approval_review_blocker_truth_ready") is True
    dependency_ready = phase_a_ready and route_owner_ready and storage_ready and shadow_ready
    current_binding_ready = truth_ready and dependency_ready

    return {
        "summary_kind": "approval_review_closure_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "approval_review_blocker_audit": _display(APPROVAL_REVIEW_AUDIT),
            "phase5_blockers": _display(PHASE5_BLOCKERS),
            "phase_a_signoff_audit": _display(PHASE_A_SIGNOFF_AUDIT),
            "route_owner_readiness_audit": _display(ROUTE_OWNER_READINESS_AUDIT),
            "shadow_review_audit": _display(SHADOW_REVIEW_AUDIT),
            "storage_approval_readiness_audit": _display(STORAGE_APPROVAL_READINESS_AUDIT),
            "backend_rust_readme": _display(BACKEND_RUST_README),
            "verification_evidence": _display(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "approval_review_blocker_truth_ready": truth_ready,
            "phase_a_signoff_current_ready": phase_a_ready,
            "route_owner_approval_current_ready": route_owner_ready,
            "storage_approval_current_ready": storage_ready,
            "shadow_review_current_ready": shadow_ready,
            "approval_review_dependency_chain_ready": dependency_ready,
            "approval_review_nonclaims_preserved": truth_ready,
            "approved_closure_signoff_still_pending": True,
        },
        "approval_review_closure_signoff": {
            "ready": False,
            "approver": "",
            "verdict": "pending",
            "evidence_ref": "",
            "stop_line": "External approval/review closure sign-off is not present; dependencies are current-bound only.",
        },
        "stop_line": {
            "phase_a_signoff_current_ready": phase_a_ready,
            "route_owner_approval_current_ready": route_owner_ready,
            "storage_approval_current_ready": storage_ready,
            "shadow_review_current_ready": shadow_ready,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_binding_ready,
        "truth_summary_checks": checks,
        "conclusion": (
            "Approval/review closure current evidence is source-bound as pending-state "
            "truth: Phase A sign-off scaffolds, route-owner readiness, storage approval "
            "readiness, and shadow review readiness are current-bound, but external "
            "closure sign-off remains pending. This is not live shadow enablement, broad "
            "/api cutover, storage/artifact handoff, Phase 5 decommission, Python "
            "retirement, or full Phase 5 blocker closure."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize approval/review closure current evidence as pending-state "
            "truth without claiming external sign-off closure."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/approval-review-closure-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(truth_summary=_build_truth_summary())
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[approval-review-closure-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
