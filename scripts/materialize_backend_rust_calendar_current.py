#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/calendar-current/summary.json"

CALENDAR_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_calendar_contract_prep_truth.py"
PUBLIC_ROUTE_FAMILY_MATRIX_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_public_route_family_matrix_truth.py"
)
ROUTE_OWNER_MANIFEST_SCHEMA_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_route_owner_manifest_schema_truth.py"
)

CALENDAR_FIXTURE = REPO_ROOT / "backend/tests/fixtures/rust_parity/calendar_contracts.json"
PUBLIC_ROUTE_FAMILY_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
)
CALENDAR_ROUTER = REPO_ROOT / "backend/app/routers/calendar.py"
BACKEND_MAIN = REPO_ROOT / "backend/app/main.py"
CALENDAR_PUBLIC_API_RS = REPO_ROOT / "rust/crates/api-shell/src/public_api/calendar.rs"
NGINX_CONF = REPO_ROOT / "nginx.conf"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"

REQUIRED_NON_CLAIMS = [
    "not full production /api/v1/calendar route-family ownership",
    "not Vision auto-tag runtime transfer",
    "not MediaAsset storage/artifact ownership transfer",
    "not broad public /api cutover",
    "not Python retirement",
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


def _load_module(path: Path, module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_calendar_truth_summary() -> dict[str, Any]:
    audit = _load_module(
        CALENDAR_AUDIT, "audit_backend_rust_calendar_contract_prep_truth"
    )
    return audit.build_summary(
        calendar_router=CALENDAR_ROUTER.read_text(),
        calendar_fixture=json.loads(CALENDAR_FIXTURE.read_text()),
        public_route_family_fixture=json.loads(PUBLIC_ROUTE_FAMILY_FIXTURE.read_text()),
        calendar_contracts_rs=(
            REPO_ROOT / "rust/crates/api-shell/src/calendar_contracts.rs"
        ).read_text(),
        calendar_public_api_rs=CALENDAR_PUBLIC_API_RS.read_text(),
        public_api_mod_rs=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
        ).read_text(),
        nginx_conf=NGINX_CONF.read_text(),
        app_rs=(REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        lib_rs=(REPO_ROOT / "rust/crates/api-shell/src/lib.rs").read_text(),
        route_owner_manifest=ROUTE_OWNER_MANIFEST.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        backend_main=BACKEND_MAIN.read_text(),
        calendar_summary=None,
    )


def _build_public_route_family_matrix_summary() -> dict[str, Any]:
    audit = _load_module(
        PUBLIC_ROUTE_FAMILY_MATRIX_AUDIT,
        "audit_backend_rust_public_route_family_matrix_truth",
    )
    return audit.build_summary(
        public_route_family_contracts_rs=(
            REPO_ROOT / "rust/crates/api-shell/src/public_route_family_contracts.rs"
        ).read_text(),
        public_route_family_fixture=PUBLIC_ROUTE_FAMILY_FIXTURE.read_text(),
        app_rs=(REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        lib_rs=(REPO_ROOT / "rust/crates/api-shell/src/lib.rs").read_text(),
        rust_public_api_mod=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
        ).read_text(),
        rust_public_auth=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/auth.rs"
        ).read_text(),
        rust_public_backup=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/backup.rs"
        ).read_text(),
        rust_public_error_reports=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/error_reports.rs"
        ).read_text(),
        rust_public_token_usage=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/token_usage.rs"
        ).read_text(),
        rust_public_user_profiles=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/user_profiles.rs"
        ).read_text(),
        rust_public_media=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/media.rs"
        ).read_text(),
        rust_public_diary=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/diary.rs"
        ).read_text(),
        rust_public_moments=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/moments.rs"
        ).read_text(),
        rust_public_admin=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/admin.rs"
        ).read_text(),
        rust_public_conversations=(
            REPO_ROOT / "rust/crates/api-shell/src/public_api/conversations.rs"
        ).read_text(),
        rust_public_calendar=CALENDAR_PUBLIC_API_RS.read_text(),
        python_main=(REPO_ROOT / "backend/app/main.py").read_text(),
        nginx_conf=NGINX_CONF.read_text(),
        entrypoint=(REPO_ROOT / "docker-entrypoint.sh").read_text(),
        route_owner_manifest=ROUTE_OWNER_MANIFEST.read_text(),
        broad_public_api_audit=(
            REPO_ROOT / "scripts/audit_backend_rust_broad_public_api_blocker_truth.py"
        ).read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        route_family_owner_transfer_summary=None,
    )


def _build_route_owner_schema_summary() -> dict[str, Any]:
    audit = _load_module(
        ROUTE_OWNER_MANIFEST_SCHEMA_AUDIT,
        "audit_backend_rust_route_owner_manifest_schema_truth",
    )
    return audit.build_summary(
        public_route_family_contracts_rs=(
            REPO_ROOT / "rust/crates/api-shell/src/public_route_family_contracts.rs"
        ).read_text(),
        public_route_family_fixture=PUBLIC_ROUTE_FAMILY_FIXTURE.read_text(),
        route_owner_manifest=ROUTE_OWNER_MANIFEST.read_text(),
        nginx_conf=NGINX_CONF.read_text(),
        entrypoint=(REPO_ROOT / "docker-entrypoint.sh").read_text(),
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


def _stop_ready(summary: dict[str, Any], key: str) -> bool:
    stop_line = summary.get("stop_line")
    if not isinstance(stop_line, dict):
        return False
    return stop_line.get(key) is True


def build_summary(
    *,
    calendar_truth_summary: dict[str, Any],
    public_route_family_matrix_summary: dict[str, Any],
    route_owner_manifest_schema_summary: dict[str, Any],
) -> dict[str, Any]:
    calendar_stop = calendar_truth_summary.get("stop_line")
    if not isinstance(calendar_stop, dict):
        calendar_stop = {}
    calendar_checks = calendar_truth_summary.get("checks")
    if not isinstance(calendar_checks, dict):
        calendar_checks = {}

    calendar_truth_ready = (
        calendar_stop.get("calendar_contract_prep_truth_ready") is True
    )
    rust_calendar_ready = calendar_stop.get("rust_calendar_contract_prep_ready") is True
    route_matrix_boundary_ready = (
        calendar_stop.get("route_family_matrix_boundary_ready") is True
    )
    docs_ready = calendar_stop.get("docs_index_ready") is True
    public_matrix_ready = _stop_ready(
        public_route_family_matrix_summary, "public_route_family_matrix_truth_ready"
    )
    schema_ready = _stop_ready(
        route_owner_manifest_schema_summary,
        "route_owner_manifest_schema_truth_ready",
    )

    month_read_ready = rust_calendar_ready and route_matrix_boundary_ready
    anniversary_write_ready = rust_calendar_ready and route_matrix_boundary_ready
    approval_boundary_ready = route_matrix_boundary_ready and schema_ready and docs_ready
    broad_api_default_unchanged = route_matrix_boundary_ready and public_matrix_ready
    route_owner_shadow_review_pending = route_matrix_boundary_ready and schema_ready
    dependency_ready = (
        calendar_truth_ready
        and public_matrix_ready
        and schema_ready
        and broad_api_default_unchanged
        and route_owner_shadow_review_pending
    )
    nonclaims_ready = calendar_truth_ready
    current_ready = (
        month_read_ready
        and anniversary_write_ready
        and approval_boundary_ready
        and dependency_ready
        and nonclaims_ready
    )

    return {
        "summary_kind": "calendar_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "calendar_contract_prep_audit": _display(CALENDAR_AUDIT),
            "public_route_family_matrix_audit": _display(PUBLIC_ROUTE_FAMILY_MATRIX_AUDIT),
            "route_owner_manifest_schema_audit": _display(
                ROUTE_OWNER_MANIFEST_SCHEMA_AUDIT
            ),
            "calendar_fixture": _display(CALENDAR_FIXTURE),
            "public_route_family_fixture": _display(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "calendar_router": _display(CALENDAR_ROUTER),
            "backend_main": _display(BACKEND_MAIN),
            "calendar_public_api_rs": _display(CALENDAR_PUBLIC_API_RS),
            "nginx_conf": _display(NGINX_CONF),
            "route_owner_manifest": _display(ROUTE_OWNER_MANIFEST),
            "backend_rust_readme": _display(BACKEND_RUST_README),
            "verification_evidence": _display(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "calendar_contract_prep_truth_ready": calendar_truth_ready,
            "rust_calendar_contract_prep_ready": rust_calendar_ready,
            "route_family_matrix_boundary_ready": route_matrix_boundary_ready,
            "docs_index_ready": docs_ready,
            "public_route_family_matrix_truth_ready": public_matrix_ready,
            "route_owner_manifest_schema_truth_ready": schema_ready,
            "calendar_month_read_current_ready": month_read_ready,
            "anniversary_write_current_ready": anniversary_write_ready,
            "approval_boundary_current_ready": approval_boundary_ready,
            "broad_api_default_unchanged": broad_api_default_unchanged,
            "route_owner_shadow_review_pending": route_owner_shadow_review_pending,
            "calendar_dependency_chain_ready": dependency_ready,
            "calendar_nonclaims_preserved": nonclaims_ready,
        },
        "calendar_month_read_boundary": _ready_ref(
            month_read_ready,
            _display(PUBLIC_ROUTE_FAMILY_FIXTURE),
            (
                "Calendar month/festival GET/OPTIONS reads land on Rust as a "
                "rollback-scoped regex exception, with cutover_ready=false."
            ),
        ),
        "anniversary_write_boundary": _ready_ref(
            anniversary_write_ready,
            _display(PUBLIC_ROUTE_FAMILY_FIXTURE),
            (
                "Calendar anniversary create/update/delete routes land on Rust as "
                "a narrow hybrid exception, not full calendar ownership."
            ),
        ),
        "approval_boundary": _ready_ref(
            approval_boundary_ready,
            _display(ROUTE_OWNER_MANIFEST),
            (
                "Route-owner and shadow-review approvals remain pending; this "
                "artifact binds the pending boundary, not approval closure."
            ),
        ),
        "stop_line": {
            "calendar_contract_prep_truth_ready": calendar_truth_ready,
            "public_route_family_matrix_truth_ready": public_matrix_ready,
            "route_owner_manifest_schema_truth_ready": schema_ready,
            "broad_api_default_unchanged": broad_api_default_unchanged,
            "route_owner_shadow_review_pending": route_owner_shadow_review_pending,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_ready,
        "truth_summary_checks": calendar_checks,
        "conclusion": (
            "Calendar current evidence is source-bound to rollback-scoped regex "
            "exceptions for month/festival GET/OPTIONS reads and anniversary writes. "
            "The route-family rows remain below full production ownership, with "
            "pending approvals and broad /api unchanged. This does not prove Vision "
            "auto-tag runtime transfer, MediaAsset storage/artifact ownership "
            "transfer, broad /api cutover, or Python retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize calendar current route-family evidence without claiming "
            "full calendar ownership or broad public API cutover."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/calendar-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(
        calendar_truth_summary=_build_calendar_truth_summary(),
        public_route_family_matrix_summary=_build_public_route_family_matrix_summary(),
        route_owner_manifest_schema_summary=_build_route_owner_schema_summary(),
    )
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[calendar-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
