#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CALENDAR_ROUTER = REPO_ROOT / "backend/app/routers/calendar.py"
CALENDAR_FIXTURE = REPO_ROOT / "backend/tests/fixtures/rust_parity/calendar_contracts.json"
PUBLIC_ROUTE_FAMILY_FIXTURE = (
    REPO_ROOT / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
)
CALENDAR_CONTRACTS_RS = REPO_ROOT / "rust/crates/api-shell/src/calendar_contracts.rs"
CALENDAR_PUBLIC_API_RS = REPO_ROOT / "rust/crates/api-shell/src/public_api/calendar.rs"
PUBLIC_API_MOD_RS = REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
NGINX_CONF = REPO_ROOT / "nginx.conf"
APP_RS = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
LIB_RS = REPO_ROOT / "rust/crates/api-shell/src/lib.rs"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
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
        / f"backend-rust-calendar-contract-prep-truth-{now_utc_compact()}"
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
        if row["route_family"] == "/api/v1/calendar + /api/v1/stickers"
    )


def audit_python_calendar_router(calendar_router: str) -> dict[str, bool]:
    return {
        "python_calendar_remains_public_owner": _has_all(
            calendar_router,
            'router = APIRouter(prefix="/api/v1/calendar", tags=["calendar"])',
            "async def get_calendar_month(",
            "async def create_anniversary(",
            "async def update_anniversary(",
            "async def delete_anniversary(",
            "get_festivals_for_month(year, month)",
            "MemoryEvent(",
        ),
        "python_leap_day_rule_remains_source_truth": _has_all(
            calendar_router,
            "if source_date.month == 2 and source_date.day == 29:",
            "return date(target_year, 2, 28)",
        ),
    }


def audit_rust_calendar_contracts(
    *,
    calendar_contracts_rs: str,
    calendar_public_api_rs: str,
    public_api_mod_rs: str,
    nginx_conf: str,
    calendar_fixture: dict[str, Any],
    app_rs: str,
    lib_rs: str,
) -> dict[str, bool]:
    stop_line = calendar_fixture.get("stop_line", "")
    return {
        "fixture_locks_month_anniversary_and_leap_day_shape": calendar_fixture.get(
            "month_response", {}
        ).get("items", [{}])[1]
        == {
            "type": "anniversary",
            "code": "anniversary:00000000-0000-0000-0000-000000000301",
            "title": "相识纪念",
            "date": "2026-02-14",
            "note": "一起看电影",
            "is_lunar": None,
        }
        and calendar_fixture.get("leap_day_occurrence")
        == {
            "source_date": "2024-02-29",
            "target_year": 2025,
            "occurrence_date": "2025-02-28",
        },
        "rust_calendar_contracts_match_fixture_and_stop_line": _has_all(
            calendar_contracts_rs,
            "pub struct CalendarContracts",
            "pub fn calendar_contracts() -> CalendarContracts",
            "calendar_contracts_match_shared_truth_source",
            "calendar_contracts_keep_leap_day_python_semantics",
            "Calendar contracts are F-A parity prep only",
        )
        and _has_all(
            stop_line,
            "F-A parity prep only",
            "does not migrate production /api/v1/calendar gateway traffic",
            "anniversary MemoryEvent production writes",
            "festival calculation ownership",
            "stickers production route ownership",
            "broad /api cutover",
            "Python retirement",
        ),
        "rust_internal_endpoint_exposes_contract_only": _has_all(
            app_rs,
            "pub calendar_contracts: CalendarContracts",
            "calendar_contracts: calendar_contracts()",
            '"/_internal/calendar/contracts"',
            "Json(calendar_contracts())",
        )
        and _has_all(
            lib_rs,
            "pub mod calendar_contracts;",
            "CalendarContracts",
            "calendar_contracts",
        ),
        "rust_calendar_public_sidecar_routes_are_registered_and_guarded": _has_all(
            calendar_public_api_rs,
            "pub async fn get_calendar_month(",
            "pub async fn create_anniversary(",
            "pub async fn update_anniversary(",
            "pub async fn delete_anniversary(",
            "resolve_anniversary_occurrence_date",
            "festival calculation remains Python-owned for /api/v1/calendar",
            "StatusCode::NOT_IMPLEMENTED",
            "content, version",
            "VALUES ($1, $2, $3, $4, $5, $6, $7, 1)",
            "NullablePatchField",
            "calendar_public_handler_prep_keeps_python_leap_day_rule",
            "calendar_public_handler_prep_builds_sorted_anniversary_items_only",
            "calendar_public_handler_prep_distinguishes_omitted_note_from_null",
            "create_anniversary_valid_request_reaches_db_pool_boundary",
            "update_anniversary_valid_request_reaches_db_pool_boundary",
            "delete_anniversary_valid_request_reaches_db_pool_boundary",
        )
        and "pub mod calendar;" in public_api_mod_rs
        and _has_all(
            public_api_mod_rs,
            '"/api/v1/calendar/{character_id}"',
            "get(calendar::get_calendar_month)",
            '"/api/v1/calendar/{character_id}/anniversaries"',
            "post(calendar::create_anniversary)",
            '"/api/v1/calendar/{character_id}/anniversaries/{event_id}"',
            "patch(calendar::update_anniversary).delete(calendar::delete_anniversary)",
        )
        and "/api/v1/calendar" not in nginx_conf,
    }


def audit_route_family_matrix(
    *,
    public_route_family_fixture: dict[str, Any],
    route_owner_manifest: str,
) -> dict[str, bool]:
    row = _route_row(public_route_family_fixture)
    manifest = _normalize(route_owner_manifest)
    return {
        "matrix_keeps_calendar_stickers_python_owned_with_contract_prep_only": row
        == {
            "route_family": "/api/v1/calendar + /api/v1/stickers",
            "phase_f_batch": "F-A simple/low-risk CRUD after per-route parity inventory",
            "python_router": "backend/app/routers/calendar.py; backend/app/routers/stickers.py",
            "rust_public_surface": "calendar month/anniversary contract prep plus direct Rust sidecar calendar month/anniversary route registration in rust/crates/api-shell/src/public_api/calendar.rs and rust/crates/api-shell/src/public_api/mod.rs; sticker pack/search/match contract prep plus direct Rust sidecar sticker pack/sticker/search/match route registration in rust/crates/api-shell/src/public_api/stickers.rs and rust/crates/api-shell/src/public_api/mod.rs; no nginx exception",
            "gateway_surface": "broad location /api/ -> DEFAULT_API_UPSTREAM",
            "traffic_owner": "Python",
            "db_write_owner": "Python",
            "job_emitter_owner": "Python where product side effects exist",
            "scheduler_owner": "n/a",
            "storage_artifact_owner": "Python",
            "rollback_target": "Python",
            "parity_status": "calendar month/anniversary contract prep plus direct Rust sidecar calendar route registration exists; sticker contract prep plus direct Rust sidecar stickers route registration exists; production calendar and stickers route ownership remain Python",
            "cutover_ready": False,
            "stop_line": "Calendar/sticker direct Rust sidecar route registration is not production /api/v1/calendar gateway traffic ownership or production /api/v1/stickers gateway traffic ownership, anniversary MemoryEvent production write transfer, festival calculation owner transfer, MediaAsset ownership, Vision auto-tag runtime ownership, broad /api cutover, or Python retirement.",
        },
        "route_owner_manifest_keeps_calendar_stickers_in_python_row": _has_all(
            manifest,
            "`/api/v1/characters`, `/api/v1/calendar`, `/api/v1/stickers`, `/api/v1/prompts`, `/api/v1/prompt-schemes`, `/api/v1/model-presets`, `/api/v1/settings/models`",
            "| `/api/v1/characters`, `/api/v1/calendar`, `/api/v1/stickers`, `/api/v1/prompts`, `/api/v1/prompt-schemes`, `/api/v1/model-presets`, `/api/v1/settings/models` | Python | production | Python | Python | Python where background tasks are referenced indirectly; otherwise n/a | Python | Python |",
        ),
    }


def audit_docs_index(*, backend_rust_readme: str, verification_evidence: str) -> dict[str, bool]:
    readme_addendum = _normalize(_section(backend_rust_readme, "## Current execution addendum"))
    verification_section = _normalize(
        _section(verification_evidence, "## Calendar route-family contract prep truth audit")
    )
    command = "audit_backend_rust_calendar_contract_prep_truth.py"
    return {
        "readme_indexes_calendar_contract_prep_nonclaim": _has_all(
            readme_addendum,
            command,
            "calendar month/anniversary Rust contract prep",
            "direct Rust sidecar calendar route registration",
            "production `/api/v1/calendar` gateway traffic, anniversary MemoryEvent production writes, festival calculation ownership, stickers production route ownership, broad public `/api`, and Python retirement remain Python-owned or blocked",
        ),
        "verification_evidence_indexes_calendar_contract_prep_nonclaim": _has_all(
            verification_section,
            command,
            "calendar_contracts.json",
            "rust/crates/api-shell/src/calendar_contracts.rs",
            "rust/crates/api-shell/src/public_api/calendar.rs",
            "direct Rust sidecar calendar route registration",
            "Calendar sidecar route registration is not production `/api/v1/calendar` gateway traffic ownership",
            "does **not** prove production `/api/v1/calendar` gateway route ownership",
            "does **not** prove stickers production route ownership",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove Python retirement",
        ),
    }


def build_summary(
    *,
    calendar_router: str,
    calendar_fixture: dict[str, Any],
    public_route_family_fixture: dict[str, Any],
    calendar_contracts_rs: str,
    calendar_public_api_rs: str,
    public_api_mod_rs: str,
    nginx_conf: str,
    app_rs: str,
    lib_rs: str,
    route_owner_manifest: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, Any]:
    python_checks = audit_python_calendar_router(calendar_router)
    rust_checks = audit_rust_calendar_contracts(
        calendar_contracts_rs=calendar_contracts_rs,
        calendar_public_api_rs=calendar_public_api_rs,
        public_api_mod_rs=public_api_mod_rs,
        nginx_conf=nginx_conf,
        calendar_fixture=calendar_fixture,
        app_rs=app_rs,
        lib_rs=lib_rs,
    )
    matrix_checks = audit_route_family_matrix(
        public_route_family_fixture=public_route_family_fixture,
        route_owner_manifest=route_owner_manifest,
    )
    docs_checks = audit_docs_index(
        backend_rust_readme=backend_rust_readme,
        verification_evidence=verification_evidence,
    )
    stop_line = {
        "python_calendar_owner_truth_ready": all(python_checks.values()),
        "rust_calendar_contract_prep_ready": all(rust_checks.values()),
        "route_family_matrix_boundary_ready": all(matrix_checks.values()),
        "docs_index_ready": all(docs_checks.values()),
    }
    stop_line["calendar_contract_prep_truth_ready"] = all(stop_line.values())
    return {
        "files": {
            "calendar_router": display_path(CALENDAR_ROUTER),
            "calendar_fixture": display_path(CALENDAR_FIXTURE),
            "public_route_family_fixture": display_path(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "calendar_contracts_rs": display_path(CALENDAR_CONTRACTS_RS),
            "calendar_public_api_rs": display_path(CALENDAR_PUBLIC_API_RS),
            "public_api_mod_rs": display_path(PUBLIC_API_MOD_RS),
            "nginx_conf": display_path(NGINX_CONF),
            "app_rs": display_path(APP_RS),
            "lib_rs": display_path(LIB_RS),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "python_calendar_router": python_checks,
            "rust_calendar_contracts": rust_checks,
            "route_family_matrix": matrix_checks,
            "docs_index": docs_checks,
        },
        "stop_line": stop_line,
        "non_claims": [
            "not production /api/v1/calendar gateway route ownership",
            "not nginx-mounted Rust calendar routing",
            "not anniversary MemoryEvent production write transfer",
            "not festival calculation owner transfer",
            "not stickers production route ownership",
            "not broad public /api cutover",
            "not Python retirement",
        ],
        "conclusion": (
            "Calendar route-family contract prep is explicit and executable for "
            "Phase 4 F-A parity prep only. Rust has direct sidecar route "
            "registration, but Python still owns production calendar gateway "
            "traffic, anniversary MemoryEvent production writes, festival "
            "calculation, and stickers production route ownership; no broad "
            "/api cutover or Python retirement "
            "is authorized."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit Rust calendar contract prep without claiming public route ownership."
    )
    parser.add_argument("--artifacts-dir", type=Path, default=None)
    args = parser.parse_args()
    summary = build_summary(
        calendar_router=_read(CALENDAR_ROUTER),
        calendar_fixture=_read_json(CALENDAR_FIXTURE),
        public_route_family_fixture=_read_json(PUBLIC_ROUTE_FAMILY_FIXTURE),
        calendar_contracts_rs=_read(CALENDAR_CONTRACTS_RS),
        calendar_public_api_rs=_read(CALENDAR_PUBLIC_API_RS),
        public_api_mod_rs=_read(PUBLIC_API_MOD_RS),
        nginx_conf=_read(NGINX_CONF),
        app_rs=_read(APP_RS),
        lib_rs=_read(LIB_RS),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
    )
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    (artifact_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["calendar_contract_prep_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
