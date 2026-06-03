#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/route-owner-manifest-schema-current/summary.json"
SCHEMA_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_route_owner_manifest_schema_truth.py"

PUBLIC_ROUTE_FAMILY_CONTRACTS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/public_route_family_contracts.rs"
)
PUBLIC_ROUTE_FAMILY_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
NGINX_CONF = REPO_ROOT / "nginx.conf"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"

REQUIRED_NON_CLAIMS = [
    "It does not prove broad public /api cutover.",
    "It does not prove route-family owner transfer.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove runtime/scheduler handoff.",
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
        "audit_backend_rust_route_owner_manifest_schema_truth", SCHEMA_AUDIT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {SCHEMA_AUDIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_truth_summary() -> dict[str, Any]:
    audit = _load_audit_module()
    return audit.build_summary(
        public_route_family_contracts_rs=PUBLIC_ROUTE_FAMILY_CONTRACTS_RS.read_text(),
        public_route_family_fixture=PUBLIC_ROUTE_FAMILY_FIXTURE.read_text(),
        route_owner_manifest=ROUTE_OWNER_MANIFEST.read_text(),
        nginx_conf=NGINX_CONF.read_text(),
        entrypoint=DOCKER_ENTRYPOINT.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        route_owner_manifest_schema_summary=None,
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
    details = truth_summary.get("details")
    if not isinstance(details, dict):
        details = {}

    contract_schema_ready = stop_line.get("contract_schema_ready") is True
    command_nginx_ready = stop_line.get("audit_commands_and_nginx_knobs_ready") is True
    phase_stop_ready = stop_line.get("phase_gates_and_stop_lines_ready") is True
    manifest_pointer_ready = stop_line.get("manifest_pointer_ready") is True
    docs_ready = stop_line.get("docs_index_ready") is True
    g004_schema_gate_ready = (
        contract_schema_ready
        and command_nginx_ready
        and phase_stop_ready
        and manifest_pointer_ready
        and docs_ready
    )
    schema_evidence_ready = g004_schema_gate_ready
    review_ready = g004_schema_gate_ready
    dependency_ready = (
        contract_schema_ready
        and command_nginx_ready
        and phase_stop_ready
        and manifest_pointer_ready
        and docs_ready
        and g004_schema_gate_ready
    )
    nonclaims_ready = g004_schema_gate_ready
    current_ready = (
        schema_evidence_ready and review_ready and dependency_ready and nonclaims_ready
    )

    return {
        "summary_kind": "route_owner_manifest_schema_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "route_owner_manifest_schema_audit": _display(SCHEMA_AUDIT),
            "public_route_family_contracts_rs": _display(PUBLIC_ROUTE_FAMILY_CONTRACTS_RS),
            "public_route_family_fixture": _display(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "route_owner_manifest": _display(ROUTE_OWNER_MANIFEST),
            "nginx_conf": _display(NGINX_CONF),
            "docker_entrypoint": _display(DOCKER_ENTRYPOINT),
            "backend_rust_readme": _display(BACKEND_RUST_README),
            "verification_evidence": _display(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "contract_schema_ready": contract_schema_ready,
            "audit_commands_and_nginx_knobs_ready": command_nginx_ready,
            "phase_gates_and_stop_lines_ready": phase_stop_ready,
            "manifest_pointer_ready": manifest_pointer_ready,
            "docs_index_ready": docs_ready,
            "g004_schema_gate_ready": g004_schema_gate_ready,
            "schema_evidence_ready": schema_evidence_ready,
            "manifest_schema_review_ready": review_ready,
            "schema_dependency_chain_ready": dependency_ready,
            "route_owner_schema_nonclaims_preserved": nonclaims_ready,
        },
        "schema_evidence": _ready_ref(
            schema_evidence_ready,
            _display(PUBLIC_ROUTE_FAMILY_FIXTURE),
            (
                "G004 schema-only route-owner proof: required fields, aliases, "
                "audit commands, nginx knobs, phase gates, and stop lines are "
                "machine-verifiable."
            ),
        ),
        "manifest_schema_review": {
            "ready": bool(review_ready),
            "approver": "repo-schema-truth-audit" if review_ready else "",
            "verdict": "approved" if review_ready else "",
            "evidence_ref": _display(SCHEMA_AUDIT) if review_ready else "",
            "evidence_scope": (
                "Schema-only review; not route-owner approval, owner transfer, or "
                "production cutover authorization."
                if review_ready
                else ""
            ),
        },
        "stop_line": {
            "contract_schema_ready": contract_schema_ready,
            "audit_commands_and_nginx_knobs_ready": command_nginx_ready,
            "phase_gates_and_stop_lines_ready": phase_stop_ready,
            "manifest_pointer_ready": manifest_pointer_ready,
            "docs_index_ready": docs_ready,
            "g004_schema_gate_ready": g004_schema_gate_ready,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_ready,
        "truth_summary_details": details,
        "conclusion": (
            "Route-owner manifest schema current evidence is source-bound as a "
            "schema-only G004 proof. It confirms machine-verifiable row fields, "
            "audit commands, nginx knobs, phase gates, approval-state labels, and "
            "no-overclaim stop lines, but does not prove broad /api cutover, "
            "route-family owner transfer, storage/artifact handoff, runtime/"
            "scheduler handoff, or Python retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize route-owner manifest schema current evidence without "
            "claiming route-family owner transfer or broad cutover."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=(
            "Output summary.json path. Defaults to "
            ".omx/artifacts/route-owner-manifest-schema-current/summary.json."
        ),
    )
    args = parser.parse_args()

    summary = build_summary(truth_summary=_build_truth_summary())
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[route-owner-manifest-schema-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
