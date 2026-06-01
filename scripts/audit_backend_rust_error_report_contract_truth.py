#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
ERROR_REPORTS_ROUTER = REPO_ROOT / "backend/app/routers/error_reports.py"
ERROR_LOG_SCHEMA = REPO_ROOT / "backend/app/schemas/error_log.py"
ERROR_LOG_SERVICE = REPO_ROOT / "backend/app/services/error_log.py"
ERROR_LOG_MODEL = REPO_ROOT / "backend/app/models/error_log.py"
ERROR_REPORT_FIXTURE = REPO_ROOT / "backend/tests/fixtures/rust_parity/error_report_contracts.json"
ERROR_REPORT_CONTRACTS_RS = REPO_ROOT / "rust/crates/api-shell/src/error_report_contracts.rs"
RUST_PUBLIC_ERROR_REPORTS = REPO_ROOT / "rust/crates/api-shell/src/public_api/error_reports.rs"
APP_RS = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
LIB_RS = REPO_ROOT / "rust/crates/api-shell/src/lib.rs"
PUBLIC_ROUTE_FAMILY_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
ERROR_REPORT_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/error-report-current/summary.json"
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
        / f"backend-rust-error-report-contract-truth-{now_utc_compact()}"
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


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text())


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
    try:
        start = lines.index(heading) + 1
    except ValueError:
        return ""
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def _route_row(public_route_family_fixture: dict[str, Any]) -> dict[str, Any]:
    return next(
        row
        for row in public_route_family_fixture["contracts"]
        if row["route_family"] == "/api/v1/error-reports"
    )


def audit_python_error_report_truth(
    *, router: str, schema: str, service: str, model: str
) -> dict[str, bool]:
    normalized_router = _normalize(router)
    normalized_schema = _normalize(schema)
    normalized_service = _normalize(service)
    normalized_model = _normalize(model)
    return {
        "python_router_matches_frontend_create_reference": _has_all(
            normalized_router,
            'router = APIRouter(prefix="/api/v1/error-reports", tags=["error-reports"])',
            '@router.post("", status_code=201)',
            "body: ErrorReportCreate",
            "source=ErrorSource.FRONTEND",
            'request_id=request_id_var.get("")',
            'return {"status": "reported"}',
        ),
        "python_schema_matches_frontend_create_reference": _has_all(
            normalized_schema,
            "level: ErrorLevel = Field(default=ErrorLevel.ERROR)",
            "message: str = Field(..., max_length=2000)",
            "stack_trace: str | None = Field(None, max_length=10000)",
            "path: str | None = Field(None, max_length=500)",
            "context: dict | None = None",
        ),
        "python_service_and_model_expose_reference_limits_and_separate_cleanup_marker": _has_all(
            normalized_service,
            "async def report_error(",
            "message=message[:2000]",
            "stack_trace=stack_trace[:10000] if stack_trace else None",
            "path=path[:500] if path else None",
            "user_agent=user_agent[:500] if user_agent else None",
            "async def cleanup_error_logs_task(retention_days: int = 30)",
        )
        and _has_all(
            normalized_model,
            "level: Mapped[str] = mapped_column(String(20), nullable=False, index=True)",
            "source: Mapped[str] = mapped_column( String(20), nullable=False, default=\"backend\", index=True )",
            "request_id: Mapped[str | None] = mapped_column(String(36), index=True)",
            "ip_address: Mapped[str | None] = mapped_column(String(45))",
            "user_agent: Mapped[str | None] = mapped_column(String(500))",
        ),
    }


def audit_rust_error_report_contracts(
    *,
    fixture: dict[str, Any],
    contracts_rs: str,
    public_error_reports_rs: str,
    app_rs: str,
    lib_rs: str,
) -> dict[str, bool]:
    stop_line = fixture.get("stop_line", "")
    return {
        "fixture_locks_create_success_constraints_and_cleanup_boundary": fixture.get("success")
        == {"status_code": 201, "response": {"status": "reported"}, "request_id_header": "x-request-id"}
        and fixture.get("constraints")
        == {
            "default_level": "error",
            "allowed_levels": ["debug", "info", "warning", "error", "critical"],
            "message_max_length": 2000,
            "stack_trace_max_length": 10000,
            "path_max_length": 500,
            "user_agent_max_length": 500,
            "request_id_max_length": 36,
            "ip_address_max_length": 45,
            "context_must_be_object": True,
        }
        and fixture.get("persistence")
        == {
            "source": "frontend",
            "method": None,
            "status_code": None,
            "user_id_source": "authenticated user",
            "cleanup_owner": "Python cleanup_error_logs_task worker remains separate",
        },
        "rust_contracts_match_fixture_and_stop_line": _has_all(
            contracts_rs,
            "pub struct ErrorReportContracts",
            "pub fn error_report_contracts() -> ErrorReportContracts",
            "error_report_contracts_match_shared_truth_source",
            "error_report_contracts_lock_frontend_create_constraints",
            "existing exact-match frontend create exception only",
        )
        and _has_all(
            stop_line,
            "existing exact-match frontend create exception only",
            "do not migrate long-tail CRUD",
            "broad /api cutover",
            "Python retirement",
            "cleanup task remains a boundary marker",
        ),
        "rust_public_handler_still_owns_only_frontend_create": _has_all(
            public_error_reports_rs,
            "pub struct ErrorReportCreate",
            "pub struct ErrorReportResponse",
            "pub async fn create_error_report(",
            "const FRONTEND_SOURCE: &str = \"frontend\";",
            "message must be at most 2000 characters",
            "stack_trace must be at most 10000 characters",
            "path must be at most 500 characters",
            "context must be an object",
            "Failed to persist error report",
            "ErrorReportResponse { status: \"reported\" }",
        ),
        "rust_internal_endpoint_exposes_contract_only": _has_all(
            app_rs,
            "pub error_report_contracts: ErrorReportContracts",
            "error_report_contracts: error_report_contracts()",
            '"/_internal/error-reports/contracts"',
            "Json(error_report_contracts())",
        )
        and _has_all(
            lib_rs,
            "pub mod error_report_contracts;",
            "ErrorReportContracts",
            "error_report_contracts",
        ),
    }


def audit_route_family_boundary(
    *,
    public_route_family_fixture: dict[str, Any],
    route_owner_manifest: str,
) -> dict[str, bool]:
    row = _route_row(public_route_family_fixture)
    manifest = _normalize(route_owner_manifest)
    return {
        "matrix_keeps_error_reports_as_exact_match_create_exception": (
            row is not None
            and row["phase_f_batch"]
            == "F-A exact-match exception; admin cleanup task still Python-owned"
            and "Phase 6 observability/security gate before cutover_ready may become true"
            in row["phase_gate"]
            and "Phase 2 runtime/scheduler gate required before any job or scheduler owner change"
            in row["phase_gate"]
            and "Phase 6 observability/error-log gate before any broader owner transfer"
            in row["phase_gate"]
            and row["python_router"] == "backend/app/routers/error_reports.py"
            and row["rust_public_surface"]
            == "rust/crates/api-shell/src/public_api/error_reports.rs"
            and "POST /api/v1/error-reports -> ERROR_REPORTS_API_UPSTREAM"
            in row["gateway_surface"]
            and "broad location /api/ remains DEFAULT_API_UPSTREAM" in row["gateway_surface"]
            and row["nginx_env_knob"]
            == "ERROR_REPORTS_API_UPSTREAM; DEFAULT_API_UPSTREAM fallback"
            and row["traffic_owner"]
            == "hybrid (exact frontend error-report create exception -> Rust; Python router still mounted)"
            and row["db_write_owner"]
            == "hybrid (Rust public create handler; Python rollback router remains mounted)"
            and row["job_emitter_owner"] == "Python error-log cleanup worker remains separate"
            and row["scheduler_owner"] == "Python for maintenance cleanup"
            and row["storage_artifact_owner"] == "n/a"
            and row["rollback_target"] == "Python via ERROR_REPORTS_API_UPSTREAM rollback"
            and row["audit_command"]
            == "python3 scripts/audit_backend_rust_error_report_contract_truth.py --artifacts-dir .omx/artifacts/error-report-contract-truth-audit"
            and row["readiness_mode"] == "candidate_write"
            and row["route_owner_approval"]
            == "pending_external_approval_no_owner_movement"
            and row["job_semantics_approval"]
            == "pending_external_approval_no_owner_movement"
            and row["storage_migration_approval"] == "not_applicable_no_storage_surface"
            and row["shadow_review_approval"]
            == "pending_external_approval_no_owner_movement"
            and row["cutover_ready"] is False
            and "single-route frontend error-report create exception only" in row["parity_status"]
            and "admin/error-log cleanup worker/runtime and broader long-tail CRUD remain Python"
            in row["parity_status"]
            and "admin/error-log cleanup worker transfer" in row["stop_line"]
            and "broad /api cutover" in row["stop_line"]
            and "Python retirement" in row["stop_line"]
        ),
        "manifest_keeps_error_report_exception_below_broad_cutover": _has_all(
            manifest,
            "`/api/v1/error-reports` frontend error report create | hybrid (gateway exact-match → Rust)",
            "Python cleanup task remains separate",
            "Python for error-log cleanup task",
            "without widening into long-tail CRUD cutover, admin/error-log cleanup worker ownership, broad `/api` cutover, or Python retirement",
        ),
    }


def audit_docs_index(*, backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_addendum = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    verification_section = _normalize(
        _section(verification_evidence, "## Error report contract truth audit")
    )
    command = "audit_backend_rust_error_report_contract_truth.py"
    return {
        "readme_indexes_error_report_contract_nonclaim": _has_all(
            readme_addendum,
            command,
            "error-report frontend create Rust contract truth",
            "existing exact-match `/api/v1/error-reports` exception",
            "`/api/v1/error-reports` public route-family row stays `candidate_write` and `cutover_ready=false`",
            "pending route-owner, job-semantics, and shadow-review approvals",
            "The cleanup task is not part of readiness here, while long-tail CRUD, broad public `/api`, and Python retirement remain outside this slice",
        ),
        "verification_evidence_indexes_error_report_contract_nonclaim": _has_all(
            verification_section,
            command,
            "error_report_contracts.json",
            "rust/crates/api-shell/src/error_report_contracts.rs",
            "existing exact-match `/api/v1/error-reports` frontend create exception",
            "`/api/v1/error-reports` row remains `readiness_mode=candidate_write` and `cutover_ready=false`",
            "pending route-owner, job-semantics, and shadow-review approvals",
            "does **not** prove long-tail CRUD cutover",
            "treats Python cleanup ownership as a boundary marker only",
            "does **not** prove broad public `/api` cutover",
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


def error_report_current_summary_gates(
    error_report_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not error_report_summary:
        return {
            "error_report_current_ready": False,
            "exact_create_exception_ready": False,
            "route_family_boundary_current_ready": False,
            "cleanup_boundary_current_ready": False,
            "error_report_dependency_chain_ready": False,
            "error_report_nonclaims_preserved": False,
        }

    exact_create_ready = _evidence_ref_ready(
        error_report_summary.get("exact_create_exception")
    )
    route_boundary_ready = _evidence_ref_ready(
        error_report_summary.get("route_family_boundary")
    )
    cleanup_boundary_ready = _evidence_ref_ready(
        error_report_summary.get("cleanup_boundary")
    )

    stop_line = error_report_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("error_report_contract_truth_ready") is True
        and stop_line.get("broad_api_default_unchanged") is True
        and stop_line.get("python_cleanup_boundary_preserved") is True
    )

    non_claims = " ".join(error_report_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove long-tail CRUD cutover." in non_claims
        and "It does not prove admin/error-log cleanup worker ownership transfer."
        in non_claims
        and "It does not prove broad public /api cutover." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        exact_create_ready
        and route_boundary_ready
        and cleanup_boundary_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "error_report_current_ready": current_ready,
        "exact_create_exception_ready": exact_create_ready,
        "route_family_boundary_current_ready": route_boundary_ready,
        "cleanup_boundary_current_ready": cleanup_boundary_ready,
        "error_report_dependency_chain_ready": dependency_ready,
        "error_report_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    router: str,
    schema: str,
    service: str,
    model: str,
    fixture: dict[str, Any],
    contracts_rs: str,
    public_error_reports_rs: str,
    app_rs: str,
    lib_rs: str,
    public_route_family_fixture: dict[str, Any],
    route_owner_manifest: str,
    backend_rust_readme: str,
    verification_evidence: str,
    error_report_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    reference_checks = audit_python_error_report_truth(
        router=router, schema=schema, service=service, model=model
    )
    rust_checks = audit_rust_error_report_contracts(
        fixture=fixture,
        contracts_rs=contracts_rs,
        public_error_reports_rs=public_error_reports_rs,
        app_rs=app_rs,
        lib_rs=lib_rs,
    )
    boundary_checks = audit_route_family_boundary(
        public_route_family_fixture=public_route_family_fixture,
        route_owner_manifest=route_owner_manifest,
    )
    docs_checks = audit_docs_index(
        backend_rust_readme=backend_rust_readme,
        verification_evidence=verification_evidence,
    )
    error_report_current = error_report_current_summary_gates(error_report_summary)
    stop_line = {
        "python_frontend_create_reference_ready": all(reference_checks.values()),
        "rust_error_report_contract_ready": all(rust_checks.values()),
        "route_family_boundary_ready": all(boundary_checks.values()),
        "docs_index_ready": all(docs_checks.values()),
    }
    stop_line["error_report_contract_truth_ready"] = all(stop_line.values())
    return {
        "files": {
            "error_reports_router": display_path(ERROR_REPORTS_ROUTER),
            "error_log_schema": display_path(ERROR_LOG_SCHEMA),
            "error_log_service": display_path(ERROR_LOG_SERVICE),
            "error_log_model": display_path(ERROR_LOG_MODEL),
            "error_report_fixture": display_path(ERROR_REPORT_FIXTURE),
            "error_report_contracts_rs": display_path(ERROR_REPORT_CONTRACTS_RS),
            "rust_public_error_reports": display_path(RUST_PUBLIC_ERROR_REPORTS),
            "app_rs": display_path(APP_RS),
            "lib_rs": display_path(LIB_RS),
            "public_route_family_fixture": display_path(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "error_report_current_summary": display_path(ERROR_REPORT_CURRENT_SUMMARY),
        },
        "checks": {
            "python_frontend_create_reference": reference_checks,
            "rust_error_report_contracts": rust_checks,
            "route_family_boundary": boundary_checks,
            "docs_index": docs_checks,
            "error_report_current": error_report_current,
        },
        "error_report_current": error_report_current,
        "stop_line": stop_line,
        "non_claims": [
            "not long-tail CRUD cutover",
            "not admin/error-log cleanup worker ownership transfer",
            "not broad public /api cutover",
            "not Python retirement",
        ],
        "conclusion": (
            "Error-report contract truth is explicit and executable for the existing "
            "exact-match /api/v1/error-reports frontend create exception only. It "
            "uses Python as a reference comparison for create-shape parity only and "
            "treats cleanup ownership as a boundary marker only; it does not "
            "authorize long-tail CRUD cutover, broad /api cutover, or Python "
            "retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit error-report create contract truth without widening public route ownership."
    )
    parser.add_argument("--artifacts-dir", type=Path, default=None)
    args = parser.parse_args()
    summary = build_summary(
        router=_read(ERROR_REPORTS_ROUTER),
        schema=_read(ERROR_LOG_SCHEMA),
        service=_read(ERROR_LOG_SERVICE),
        model=_read(ERROR_LOG_MODEL),
        fixture=_read_json(ERROR_REPORT_FIXTURE),
        contracts_rs=_read(ERROR_REPORT_CONTRACTS_RS),
        public_error_reports_rs=_read(RUST_PUBLIC_ERROR_REPORTS),
        app_rs=_read(APP_RS),
        lib_rs=_read(LIB_RS),
        public_route_family_fixture=_read_json(PUBLIC_ROUTE_FAMILY_FIXTURE),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        error_report_summary=_read_json_if_exists(ERROR_REPORT_CURRENT_SUMMARY),
    )
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    (artifact_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["error_report_contract_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
