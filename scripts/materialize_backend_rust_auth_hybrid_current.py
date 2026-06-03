#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/auth-hybrid-current/summary.json"
AUTH_HYBRID_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_auth_hybrid_truth.py"

NGINX_CONF = REPO_ROOT / "nginx.conf"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PUBLIC_AUTH_GATEWAY_VERIFICATION = (
    REPO_ROOT / "docs/backend-rust/public-auth-gateway-verification.md"
)
ROLLBACK_RUNBOOK = REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
AUTH_COMPAT_GATE = REPO_ROOT / "docs/backend-rust/auth-compat-gate-notes.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
AUTH_OWNER_BOUNDARY_PRD = Path(
    ".omx/plans/prd-backend-rust-auth-session-compatibility-owner-boundary-re-evaluation.md"
)
AUTH_OWNER_BOUNDARY_TEST_SPEC = Path(
    ".omx/plans/test-spec-backend-rust-auth-session-compatibility-owner-boundary-re-evaluation.md"
)
AUTH_GUARDRAILS_PRD = Path(
    ".omx/plans/prd-backend-rust-auth-session-contract-only-parity-guardrails.md"
)
AUTH_GUARDRAILS_TEST_SPEC = Path(
    ".omx/plans/test-spec-backend-rust-auth-session-contract-only-parity-guardrails.md"
)

REQUIRED_NON_CLAIMS = [
    "It does not prove broad public /api cutover.",
    "It does not prove auth retirement.",
    "It does not prove live approver sign-off.",
    "It does not prove Phase 5 decommission.",
    "It does not prove Python retirement.",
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
        "audit_backend_rust_auth_hybrid_truth", AUTH_HYBRID_AUDIT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {AUTH_HYBRID_AUDIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _resolve_repo_overlay(path: Path) -> Path:
    candidate = REPO_ROOT / path
    if candidate.exists():
        return candidate
    for parent in REPO_ROOT.parents:
        fallback = parent / path
        if fallback.exists():
            return fallback
    return candidate


def _build_truth_summary() -> dict[str, Any]:
    audit = _load_audit_module()
    return audit.build_summary(
        nginx_conf=NGINX_CONF.read_text(),
        entrypoint=DOCKER_ENTRYPOINT.read_text(),
        manifest=ROUTE_OWNER_MANIFEST.read_text(),
        public_auth_verification=PUBLIC_AUTH_GATEWAY_VERIFICATION.read_text(),
        rollback_runbook=ROLLBACK_RUNBOOK.read_text(),
        auth_compat_gate=AUTH_COMPAT_GATE.read_text(),
        auth_owner_boundary_prd=_resolve_repo_overlay(AUTH_OWNER_BOUNDARY_PRD).read_text(),
        auth_owner_boundary_test_spec=_resolve_repo_overlay(
            AUTH_OWNER_BOUNDARY_TEST_SPEC
        ).read_text(),
        auth_guardrails_prd=_resolve_repo_overlay(AUTH_GUARDRAILS_PRD).read_text(),
        auth_guardrails_test_spec=_resolve_repo_overlay(
            AUTH_GUARDRAILS_TEST_SPEC
        ).read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        auth_hybrid_summary=None,
    )


def _ready_ref(ready: bool, evidence_ref: str, scope: str) -> dict[str, Any]:
    return {
        "ready": bool(ready),
        "evidence_ref": evidence_ref if ready else "",
        "evidence_scope": scope if ready else "",
    }


def build_summary(*, truth_summary: dict[str, Any]) -> dict[str, Any]:
    stop_line = truth_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    checks = truth_summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}

    truth_ready = stop_line.get("auth_hybrid_truth_audit_ready") is True
    gateway_ready = stop_line.get("gateway_auth_boundary_present") is True
    entrypoint_ready = stop_line.get("entrypoint_auth_defaults_present") is True
    manifest_ready = stop_line.get("manifest_auth_boundary_present") is True
    verification_doc_ready = stop_line.get("verification_doc_boundary_present") is True
    rollback_ready = stop_line.get("runbook_auth_rollback_present") is True
    compat_ready = stop_line.get("auth_compat_boundary_present") is True
    plan_ready = stop_line.get("auth_plan_reconciliation_present") is True
    readme_ready = stop_line.get("readme_ready") is True
    verification_ready = stop_line.get("verification_evidence_ready") is True

    auth_gateway_boundary_ready = gateway_ready and entrypoint_ready and manifest_ready
    auth_python_rollback_ready = rollback_ready and manifest_ready and compat_ready
    auth_review_packet_ready = (
        verification_doc_ready and plan_ready and readme_ready and verification_ready
    )
    broad_api_default_unchanged = gateway_ready and entrypoint_ready and manifest_ready
    auth_python_rollback_target_ready = auth_python_rollback_ready
    dependency_ready = (
        truth_ready
        and broad_api_default_unchanged
        and auth_python_rollback_target_ready
    )
    nonclaims_ready = truth_ready
    current_ready = (
        auth_gateway_boundary_ready
        and auth_python_rollback_ready
        and auth_review_packet_ready
        and dependency_ready
        and nonclaims_ready
    )

    return {
        "summary_kind": "auth_hybrid_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "auth_hybrid_audit": _display(AUTH_HYBRID_AUDIT),
            "nginx_conf": _display(NGINX_CONF),
            "docker_entrypoint": _display(DOCKER_ENTRYPOINT),
            "route_owner_manifest": _display(ROUTE_OWNER_MANIFEST),
            "public_auth_gateway_verification": _display(PUBLIC_AUTH_GATEWAY_VERIFICATION),
            "rollback_runbook": _display(ROLLBACK_RUNBOOK),
            "auth_compat_gate": _display(AUTH_COMPAT_GATE),
            "backend_rust_readme": _display(BACKEND_RUST_README),
            "verification_evidence": _display(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "auth_hybrid_truth_ready": truth_ready,
            "gateway_auth_boundary_present": gateway_ready,
            "entrypoint_auth_defaults_present": entrypoint_ready,
            "manifest_auth_boundary_present": manifest_ready,
            "verification_doc_boundary_present": verification_doc_ready,
            "runbook_auth_rollback_present": rollback_ready,
            "auth_compat_boundary_present": compat_ready,
            "auth_plan_reconciliation_present": plan_ready,
            "readme_ready": readme_ready,
            "verification_evidence_ready": verification_ready,
            "auth_gateway_boundary_current_ready": auth_gateway_boundary_ready,
            "auth_python_rollback_current_ready": auth_python_rollback_ready,
            "auth_review_packet_current_ready": auth_review_packet_ready,
            "broad_api_default_unchanged": broad_api_default_unchanged,
            "auth_python_rollback_target_ready": auth_python_rollback_target_ready,
            "auth_hybrid_dependency_chain_ready": dependency_ready,
            "auth_hybrid_nonclaims_preserved": nonclaims_ready,
        },
        "auth_gateway_boundary": _ready_ref(
            auth_gateway_boundary_ready,
            _display(NGINX_CONF),
            (
                "Narrow auth route-family hybrid only: /api/v1/auth/* uses "
                "AUTH_API_UPSTREAM while broader /api remains DEFAULT_API_UPSTREAM."
            ),
        ),
        "auth_python_rollback_target": _ready_ref(
            auth_python_rollback_ready,
            _display(ROLLBACK_RUNBOOK),
            (
                "Rollback target remains Python by repointing AUTH_API_UPSTREAM; "
                "this is not Python retirement or no-Python rollback."
            ),
        ),
        "auth_review_packet": _ready_ref(
            auth_review_packet_ready,
            _display(PUBLIC_AUTH_GATEWAY_VERIFICATION),
            (
                "Review/checklist sources are present, but live approver sign-off "
                "is explicitly not claimed by this artifact."
            ),
        ),
        "stop_line": {
            "auth_hybrid_truth_ready": truth_ready,
            "broad_api_default_unchanged": broad_api_default_unchanged,
            "auth_python_rollback_target_ready": auth_python_rollback_target_ready,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_ready,
        "truth_summary_checks": checks,
        "conclusion": (
            "Auth hybrid current evidence is source-bound to the narrow "
            "/api/v1/auth route-family gateway boundary: AUTH_API_UPSTREAM is "
            "separate from DEFAULT_API_UPSTREAM, Python remains the rollback "
            "target, and review/checklist evidence is present without claiming "
            "live approver sign-off. This does not prove broad /api cutover, auth "
            "retirement, Phase 5 decommission, or Python retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize auth hybrid current evidence without claiming broad public "
            "API cutover, auth retirement, or live approver sign-off."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/auth-hybrid-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(truth_summary=_build_truth_summary())
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[auth-hybrid-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
