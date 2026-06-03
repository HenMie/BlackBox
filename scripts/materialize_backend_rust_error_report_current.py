#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/error-report-current/summary.json"
ERROR_REPORT_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_error_report_contract_truth.py"

ERROR_REPORT_FIXTURE = REPO_ROOT / "backend/tests/fixtures/rust_parity/error_report_contracts.json"
PUBLIC_ROUTE_FAMILY_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
)
ERROR_REPORTS_ROUTER = REPO_ROOT / "backend/app/routers/error_reports.py"
ERROR_LOG_SERVICE = REPO_ROOT / "backend/app/services/error_log.py"
RUST_PUBLIC_ERROR_REPORTS = REPO_ROOT / "rust/crates/api-shell/src/public_api/error_reports.rs"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"

REQUIRED_NON_CLAIMS = [
    "It does not prove long-tail CRUD cutover.",
    "It does not prove admin/error-log cleanup worker ownership transfer.",
    "It does not prove broad public /api cutover.",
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
        "audit_backend_rust_error_report_contract_truth", ERROR_REPORT_AUDIT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {ERROR_REPORT_AUDIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_truth_summary() -> dict[str, Any]:
    audit = _load_audit_module()
    return audit.build_summary(
        router=ERROR_REPORTS_ROUTER.read_text(),
        schema=(REPO_ROOT / "backend/app/schemas/error_log.py").read_text(),
        service=ERROR_LOG_SERVICE.read_text(),
        model=(REPO_ROOT / "backend/app/models/error_log.py").read_text(),
        fixture=json.loads(ERROR_REPORT_FIXTURE.read_text()),
        contracts_rs=(
            REPO_ROOT / "rust/crates/api-shell/src/error_report_contracts.rs"
        ).read_text(),
        public_error_reports_rs=RUST_PUBLIC_ERROR_REPORTS.read_text(),
        app_rs=(REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        lib_rs=(REPO_ROOT / "rust/crates/api-shell/src/lib.rs").read_text(),
        public_route_family_fixture=json.loads(PUBLIC_ROUTE_FAMILY_FIXTURE.read_text()),
        route_owner_manifest=ROUTE_OWNER_MANIFEST.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        error_report_summary=None,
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

    contract_truth_ready = stop_line.get("error_report_contract_truth_ready") is True
    python_reference_ready = stop_line.get("python_frontend_create_reference_ready") is True
    rust_contract_ready = stop_line.get("rust_error_report_contract_ready") is True
    route_boundary_ready = stop_line.get("route_family_boundary_ready") is True
    docs_ready = stop_line.get("docs_index_ready") is True

    exact_create_ready = python_reference_ready and rust_contract_ready and route_boundary_ready
    cleanup_boundary_ready = python_reference_ready and route_boundary_ready and docs_ready
    broad_api_default_unchanged = route_boundary_ready
    python_cleanup_boundary_preserved = cleanup_boundary_ready
    dependency_ready = (
        contract_truth_ready
        and broad_api_default_unchanged
        and python_cleanup_boundary_preserved
    )
    nonclaims_ready = contract_truth_ready
    current_ready = (
        exact_create_ready
        and route_boundary_ready
        and cleanup_boundary_ready
        and dependency_ready
        and nonclaims_ready
    )

    return {
        "summary_kind": "error_report_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "error_report_contract_audit": _display(ERROR_REPORT_AUDIT),
            "error_report_fixture": _display(ERROR_REPORT_FIXTURE),
            "public_route_family_fixture": _display(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "error_reports_router": _display(ERROR_REPORTS_ROUTER),
            "error_log_service": _display(ERROR_LOG_SERVICE),
            "rust_public_error_reports": _display(RUST_PUBLIC_ERROR_REPORTS),
            "route_owner_manifest": _display(ROUTE_OWNER_MANIFEST),
            "backend_rust_readme": _display(BACKEND_RUST_README),
            "verification_evidence": _display(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "error_report_contract_truth_ready": contract_truth_ready,
            "python_frontend_create_reference_ready": python_reference_ready,
            "rust_error_report_contract_ready": rust_contract_ready,
            "route_family_boundary_ready": route_boundary_ready,
            "docs_index_ready": docs_ready,
            "exact_create_exception_current_ready": exact_create_ready,
            "route_family_boundary_current_ready": route_boundary_ready,
            "cleanup_boundary_current_ready": cleanup_boundary_ready,
            "broad_api_default_unchanged": broad_api_default_unchanged,
            "python_cleanup_boundary_preserved": python_cleanup_boundary_preserved,
            "error_report_dependency_chain_ready": dependency_ready,
            "error_report_nonclaims_preserved": nonclaims_ready,
        },
        "exact_create_exception": _ready_ref(
            exact_create_ready,
            _display(ERROR_REPORT_FIXTURE),
            (
                "Existing exact-match frontend create exception only; Python remains "
                "the reference/rollback route and cleanup remains outside readiness."
            ),
        ),
        "route_family_boundary": _ready_ref(
            route_boundary_ready,
            _display(PUBLIC_ROUTE_FAMILY_FIXTURE),
            (
                "/api/v1/error-reports stays readiness_mode=candidate_write and "
                "cutover_ready=false; broad /api remains DEFAULT_API_UPSTREAM."
            ),
        ),
        "cleanup_boundary": _ready_ref(
            cleanup_boundary_ready,
            _display(ERROR_LOG_SERVICE),
            (
                "Python cleanup_error_logs_task remains a boundary marker; this "
                "artifact does not transfer cleanup worker ownership."
            ),
        ),
        "stop_line": {
            "error_report_contract_truth_ready": contract_truth_ready,
            "broad_api_default_unchanged": broad_api_default_unchanged,
            "python_cleanup_boundary_preserved": python_cleanup_boundary_preserved,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_ready,
        "truth_summary_checks": checks,
        "conclusion": (
            "Error-report current evidence is source-bound to the existing exact-match "
            "/api/v1/error-reports frontend create exception. The route family remains "
            "candidate_write with cutover_ready=false, and Python error-log cleanup "
            "remains a boundary marker rather than a transferred owner. This does not "
            "prove long-tail CRUD cutover, admin/error-log cleanup worker ownership "
            "transfer, broad /api cutover, or Python retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize error-report current create-exception evidence without "
            "claiming broader route or cleanup ownership."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/error-report-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(truth_summary=_build_truth_summary())
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[error-report-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
