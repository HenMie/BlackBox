#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/python-retirement-current/summary.json"
PYTHON_RETIREMENT_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_python_retirement_blocker_truth.py"
PHASE5_COMPLETION_CURRENT = REPO_ROOT / ".omx/artifacts/phase5-readiness-after-runtime-standard-current/summary.json"

PHASE5_BLOCKERS = REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
BROAD_PUBLIC_API_BLOCKER_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_broad_public_api_blocker_truth.py"
AUTH_RETIREMENT_BLOCKER_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_auth_retirement_blocker_truth.py"
RUNTIME_SCHEDULER_BLOCKER_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py"
STORAGE_ARTIFACT_BLOCKER_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_storage_artifact_blocker_truth.py"
APPROVAL_REVIEW_BLOCKER_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_approval_review_blocker_truth.py"
PHASE5_COMPLETION_READINESS_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_phase5_completion_readiness_truth.py"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"

EXPECTED_RETIREMENT_DOMAINS = (
    "rust_only_production_profile_ready",
    "no_python_production_runtime_refs",
    "python_fastapi_not_production_ingress",
    "python_taskiq_not_production_runtime",
    "post_retirement_rollback_ready",
    "migration_strategy_ready",
)

REQUIRED_NON_CLAIMS = [
    "It does not authorize deleting historical Python docs or tests.",
    "It does not authorize removing offline migration history.",
    "It does not prove broad public /api cutover.",
    "It does not prove runtime/scheduler handoff.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove approval/review closure.",
    "It does not prove Phase 5 decommission.",
    "It does not prove completed Python retirement.",
]


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        return None
    return payload


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _load_audit_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_python_retirement_blocker_truth", PYTHON_RETIREMENT_AUDIT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {PYTHON_RETIREMENT_AUDIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_truth_summary(phase5_completion_summary: dict[str, Any] | None = None) -> dict[str, Any]:
    audit = _load_audit_module()
    return audit.build_summary(
        phase5_blockers=PHASE5_BLOCKERS.read_text(),
        broad_public_api_blocker_audit=BROAD_PUBLIC_API_BLOCKER_AUDIT.read_text(),
        auth_retirement_blocker_audit=AUTH_RETIREMENT_BLOCKER_AUDIT.read_text(),
        runtime_scheduler_blocker_audit=RUNTIME_SCHEDULER_BLOCKER_AUDIT.read_text(),
        storage_artifact_blocker_audit=STORAGE_ARTIFACT_BLOCKER_AUDIT.read_text(),
        approval_review_blocker_audit=APPROVAL_REVIEW_BLOCKER_AUDIT.read_text(),
        phase5_completion_readiness_audit=PHASE5_COMPLETION_READINESS_AUDIT.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        python_retirement_summary=None,
        phase5_completion_summary=phase5_completion_summary,
    )


def build_summary(*, truth_summary: dict[str, Any]) -> dict[str, Any]:
    stop_line = truth_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    readiness_context = truth_summary.get("phase5_current_partial_progress")
    if not isinstance(readiness_context, dict):
        readiness_context = {}
    storage_context = truth_summary.get("storage_artifact_partial_progress")
    if not isinstance(storage_context, dict):
        storage_context = {}

    truth_ready = stop_line.get("python_retirement_blocker_truth_ready") is True
    phase5_partial_ready = readiness_context.get("phase5_current_partial_progress_ready") is True
    python_retirement_still_blocked = readiness_context.get("python_retirement_still_blocked") is True
    storage_still_blocked = storage_context.get("storage_artifact_handoff_still_blocked") is True
    source_chain_ready = truth_ready and phase5_partial_ready and python_retirement_still_blocked

    domains: dict[str, dict[str, Any]] = {}
    blocker_refs = {
        "rust_only_production_profile_ready": "Rust-only production profile is not proven; Python backend/worker/scheduler remain active production surfaces.",
        "no_python_production_runtime_refs": "Production-path grep is not clean; Python runtime references remain expected until Phase 6.",
        "python_fastapi_not_production_ingress": "Python FastAPI remains broad API upstream/rollback target before broad cutover.",
        "python_taskiq_not_production_runtime": "Python TaskIQ broker/scheduler surfaces remain active before runtime/scheduler handoff.",
        "post_retirement_rollback_ready": "Post-retirement rollback ADR/drill is not approved; Python remains rollback target through Phases 0-5.",
        "migration_strategy_ready": "Rust-only migration ownership strategy is not approved; Alembic/Python migration history remains active/offline truth.",
    }
    for domain in EXPECTED_RETIREMENT_DOMAINS:
        domains[domain] = {
            "ready": False,
            "evidence_ref": "",
            "blocker_ref": blocker_refs[domain],
        }

    return {
        "summary_kind": "python_retirement_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "python_retirement_blocker_audit": _display(PYTHON_RETIREMENT_AUDIT),
            "phase5_completion_context": _display(PHASE5_COMPLETION_CURRENT),
            "phase5_blockers": _display(PHASE5_BLOCKERS),
            "broad_public_api_blocker_audit": _display(BROAD_PUBLIC_API_BLOCKER_AUDIT),
            "auth_retirement_blocker_audit": _display(AUTH_RETIREMENT_BLOCKER_AUDIT),
            "runtime_scheduler_blocker_audit": _display(RUNTIME_SCHEDULER_BLOCKER_AUDIT),
            "storage_artifact_blocker_audit": _display(STORAGE_ARTIFACT_BLOCKER_AUDIT),
            "approval_review_blocker_audit": _display(APPROVAL_REVIEW_BLOCKER_AUDIT),
            "phase5_completion_readiness_audit": _display(PHASE5_COMPLETION_READINESS_AUDIT),
            "backend_rust_readme": _display(BACKEND_RUST_README),
            "verification_evidence": _display(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "python_retirement_blocker_truth_ready": truth_ready,
            "phase5_current_partial_progress_ready": phase5_partial_ready,
            "python_retirement_still_blocked": python_retirement_still_blocked,
            "storage_artifact_handoff_still_blocked": storage_still_blocked,
            "source_chain_ready": source_chain_ready,
            "all_retirement_domains_still_blocked": True,
            "production_path_grep_still_blocked": True,
            "retirement_dependency_chain_still_blocked": True,
            "python_retirement_nonclaims_preserved": truth_ready,
        },
        "retirement_domains": domains,
        "domains": domains,
        "production_path_grep": {
            "ready": False,
            "evidence_ref": "",
            "blocker_ref": "Production-path grep is intentionally not clean until Phase 6 retirement removes production Python runtime references.",
        },
        "stop_line": {
            "phase5_completion_ready": False,
            "broad_public_api_cutover_ready": False,
            "runtime_scheduler_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "approval_review_closure_ready": False,
            "python_retirement_ready": False,
            "post_retirement_rollback_ready": False,
            "rust_only_production_verification_ready": False,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": source_chain_ready,
        "phase5_current_partial_progress": readiness_context,
        "storage_artifact_partial_progress": storage_context,
        "conclusion": (
            "Python retirement current evidence is source-bound as blocked current "
            "truth: broad /api, runtime/scheduler, storage/artifact, approval/review, "
            "post-retirement rollback, Rust-only production verification, and production "
            "path grep gates remain incomplete. This artifact does not authorize Phase 5 "
            "decommission, completed Python retirement, or deletion of historical Python "
            "docs/tests/offline migration history."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize Python retirement current evidence as blocked truth without "
            "claiming Phase 5 decommission or completed retirement."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/python-retirement-current/summary.json.",
    )
    parser.add_argument(
        "--phase5-summary",
        type=Path,
        default=PHASE5_COMPLETION_CURRENT,
        help="Optional Phase 5 completion summary to bind partial progress context.",
    )
    args = parser.parse_args()

    phase5_path = args.phase5_summary if args.phase5_summary.is_absolute() else REPO_ROOT / args.phase5_summary
    truth_summary = _build_truth_summary(_read_json_if_exists(phase5_path))
    summary = build_summary(truth_summary=truth_summary)
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[python-retirement-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
