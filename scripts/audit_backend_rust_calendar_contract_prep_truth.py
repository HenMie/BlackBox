#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
CALENDAR_ROUTER = REPO_ROOT / "backend/app/routers/calendar.py"
BACKEND_MAIN = REPO_ROOT / "backend/app/main.py"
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
CALENDAR_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/calendar-current/summary.json"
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


def audit_python_calendar_router(calendar_router: str, backend_main: str) -> dict[str, bool]:
    return {
        "python_calendar_reference_source_remains_available": _has_all(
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
        "python_calendar_router_not_mounted": (
            "calendar," not in backend_main
            and "app.include_router(calendar.router)" not in backend_main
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
            "Calendar contracts now support the Rust-owned calendar route-family",
        )
        and _has_all(
            stop_line,
            "Rust-owned calendar route-family",
            "calendar month/festival GET/OPTIONS reads",
            "anniversary MemoryEvent create/update/delete writes to Rust",
            "no mounted Python calendar rollback target",
            "Vision auto-tag runtime ownership",
            "MediaAsset storage/artifact ownership transfer",
            "broad /api cutover",
            "runtime/scheduler handoff",
            "approval/review closure",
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
            "get_festivals_for_month",
            "calendar_public_handler_prep_resolves_solar_and_lunar_festivals_like_python_borax",
            "calendar_public_handler_prep_keeps_lunar_year_boundary_and_qingming_parity",
            "calendar_public_handler_prep_builds_festival_items_for_enabled_characters",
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
        and "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {" in nginx_conf
        and "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries$\" {" in nginx_conf
        and "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {" in nginx_conf
        and "location ^~ /api/v1/calendar" not in nginx_conf,
    }


def audit_route_family_matrix(
    *,
    public_route_family_fixture: dict[str, Any],
    route_owner_manifest: str,
) -> dict[str, bool]:
    rows = public_route_family_fixture["contracts"]
    calendar_anniversary_row = next(
        (row for row in rows if row["route_family"] == "/api/v1/calendar anniversary writes"),
        None,
    )
    calendar_month_row = next(
        (row for row in rows if row["route_family"] == "/api/v1/calendar month/festival reads"),
        None,
    )
    stickers_row = next(
        (row for row in rows if row["route_family"] == "/api/v1/stickers"),
        None,
    )
    manifest = _normalize(route_owner_manifest)
    return {
        "matrix_tracks_calendar_anniversary_writes_as_retired_python_rollback": (
            calendar_anniversary_row is not None
            and calendar_anniversary_row["traffic_owner"].startswith("Rust-owned route-family")
            and "not mounted" in calendar_anniversary_row["python_router"]
            and calendar_anniversary_row["rollback_target"].startswith("No Python calendar rollback target")
            and calendar_anniversary_row["storage_artifact_owner"] == "n/a"
            and calendar_anniversary_row["cutover_ready"] is False
            and calendar_anniversary_row["readiness_mode"] == "route_family_retired_python_rollback"
            and calendar_anniversary_row["route_owner_approval"]
            == "pending_external_approval_no_owner_movement"
            and calendar_anniversary_row["job_semantics_approval"]
            == "not_applicable_no_job_owner_change"
            and calendar_anniversary_row["storage_migration_approval"]
            == "not_applicable_no_storage_surface"
            and calendar_anniversary_row["shadow_review_approval"]
            == "pending_external_approval_no_owner_movement"
            and "RUST_API_UPSTREAM" in calendar_anniversary_row["gateway_surface"]
            and "GET/OPTIONS /api/v1/calendar/{character_id}" in calendar_anniversary_row["gateway_surface"]
            and "Python app has no mounted calendar rollback target"
            in calendar_anniversary_row["gateway_surface"]
            and "Python rollback dependency is retired" in calendar_anniversary_row["stop_line"]
            and "broad /api cutover" in calendar_anniversary_row["stop_line"]
            and "Python retirement" in calendar_anniversary_row["stop_line"]
        ),
        "matrix_tracks_calendar_month_reads_as_retired_python_rollback": (
            calendar_month_row is not None
            and calendar_month_row["traffic_owner"].startswith("Rust-owned route-family")
            and "not mounted" in calendar_month_row["python_router"]
            and calendar_month_row["rollback_target"].startswith("No Python calendar rollback target")
            and "GET/OPTIONS /api/v1/calendar/{character_id}" in calendar_month_row["gateway_surface"]
            and calendar_month_row["cutover_ready"] is False
            and calendar_month_row["readiness_mode"] == "route_family_retired_python_rollback"
            and "G030 calendar route-family Python rollback retirement gate"
            in calendar_month_row["phase_gate"]
            and calendar_month_row["route_owner_approval"]
            == "pending_external_approval_no_owner_movement"
            and calendar_month_row["job_semantics_approval"]
            == "not_applicable_no_job_owner_change"
            and calendar_month_row["storage_migration_approval"]
            == "not_applicable_no_storage_surface"
            and calendar_month_row["shadow_review_approval"]
            == "pending_external_approval_no_owner_movement"
            and "festival parity" in calendar_month_row["parity_status"]
            and "no mounted Python calendar rollback target" in calendar_month_row["parity_status"]
            and "broad /api cutover" in calendar_month_row["stop_line"]
            and "Python retirement" in calendar_month_row["stop_line"]
        ),
        "matrix_keeps_sticker_retired_python_rollback_and_storage_nonclaim": (
            stickers_row is not None
            and stickers_row["traffic_owner"].startswith("Rust-owned route-family")
            and "not mounted" in stickers_row["python_router"]
            and stickers_row["rollback_target"].startswith("No mounted Python sticker rollback target")
            and "POST/OPTIONS /api/v1/stickers/auto-tag -> RUST_API_UPSTREAM"
            in stickers_row["gateway_surface"]
            and "broad location /api/ remain DEFAULT_API_UPSTREAM" in stickers_row["gateway_surface"]
            and "Python app has no mounted sticker rollback target" in stickers_row["gateway_surface"]
            and stickers_row["cutover_ready"] is False
            and stickers_row["readiness_mode"] == "route_family_retired_python_rollback"
            and "Python/pending for broad media/generated-image storage artifacts"
            in stickers_row["storage_artifact_owner"]
            and "Rust owns only route-scoped sticker auto-tag image read"
            in stickers_row["storage_artifact_owner"]
            and "auto-tag Vision generation" in stickers_row["parity_status"]
            and "no mounted Python sticker rollback target" in stickers_row["parity_status"]
            and "broad media/generated-image storage and Python retirement remain pending"
            in stickers_row["parity_status"]
            and "Sticker route-family Python rollback dependency is retired" in stickers_row["stop_line"]
            and "not generated-image media runtime ownership" in stickers_row["stop_line"]
            and "broad MediaAsset storage/artifact ownership transfer" in stickers_row["stop_line"]
            and "not broad /api cutover" in stickers_row["stop_line"]
            and "not Python retirement" in stickers_row["stop_line"]
        ),
        "route_owner_manifest_tracks_calendar_split_boundary": _has_all(
            manifest,
            "`/api/v1/calendar` anniversary write routes | Rust-owned route-family (gateway regex → Rust; no mounted Python rollback)",
            "`/api/v1/calendar` month/festival reads | Rust-owned route-family (gateway regex GET/OPTIONS → Rust; no mounted Python rollback)",
            "without widening into Vision auto-tag runtime ownership, MediaAsset storage/artifact ownership transfer, broad `/api` cutover, runtime/scheduler handoff, approval/review closure, or Python retirement",
            "`/api/v1/characters` list/detail + exact DELETE + create/update writes except memory toggles",
            "Rust-owned route-family (gateway exact/regex GET/POST/PATCH/DELETE/OPTIONS → Rust; no mounted Python characters rollback target)",
            "Python compatibility/reference only: `backend/app/routers/characters.py`; `backend/app/main.py` no longer imports or mounts `characters.router`, so there is no mounted Python characters rollback target.",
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
            "calendar route-family Python rollback dependency is retired",
            "direct Rust calendar route registration",
            "`/api/v1/calendar month/festival reads` and `/api/v1/calendar anniversary writes` public route-family rows stay `cutover_ready=false`",
            "no mounted Python calendar rollback target",
            "Calendar month/festival GET/OPTIONS reads and calendar anniversary write routes now land on Rust without a mounted Python calendar rollback target while Vision auto-tag runtime ownership, MediaAsset storage/artifact ownership, broad public `/api`, runtime/scheduler handoff, approval/review closure, and Python retirement remain blocked",
        ),
        "verification_evidence_indexes_calendar_contract_prep_nonclaim": _has_all(
            verification_section,
            command,
            "calendar_contracts.json",
            "rust/crates/api-shell/src/calendar_contracts.rs",
            "rust/crates/api-shell/src/public_api/calendar.rs",
            "direct Rust calendar route registration",
            "`/api/v1/calendar month/festival reads` and `/api/v1/calendar anniversary writes` rows remain `cutover_ready=false`",
            "no mounted Python calendar rollback target",
            "Calendar month/festival GET/OPTIONS reads and anniversary write routes now land on Rust without a mounted Python calendar rollback target",
            "does **not** prove Vision auto-tag runtime transfer",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove runtime/scheduler handoff",
            "does **not** prove approval/review closure",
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


def calendar_current_summary_gates(
    calendar_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not calendar_summary:
        return {
            "calendar_current_ready": False,
            "calendar_month_read_boundary_ready": False,
            "anniversary_write_boundary_ready": False,
            "approval_boundary_ready": False,
            "calendar_dependency_chain_ready": False,
            "calendar_nonclaims_preserved": False,
        }

    month_read_ready = _evidence_ref_ready(
        calendar_summary.get("calendar_month_read_boundary")
    )
    anniversary_write_ready = _evidence_ref_ready(
        calendar_summary.get("anniversary_write_boundary")
    )
    approval_boundary_ready = _evidence_ref_ready(
        calendar_summary.get("approval_boundary")
    )

    stop_line = calendar_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("calendar_contract_prep_truth_ready") is True
        and stop_line.get("public_route_family_matrix_truth_ready") is True
        and stop_line.get("route_owner_manifest_schema_truth_ready") is True
        and stop_line.get("broad_api_default_unchanged") is True
        and stop_line.get("route_owner_shadow_review_pending") is True
    )

    non_claims = " ".join(calendar_summary.get("non_claims", []))
    nonclaims_preserved = (
        "not Vision auto-tag runtime transfer" in non_claims
        and "not MediaAsset storage/artifact ownership transfer" in non_claims
        and "not broad public /api cutover" in non_claims
        and "not runtime/scheduler handoff" in non_claims
        and "not approval/review closure" in non_claims
        and "not Python retirement" in non_claims
    )
    current_ready = (
        month_read_ready
        and anniversary_write_ready
        and approval_boundary_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "calendar_current_ready": current_ready,
        "calendar_month_read_boundary_ready": month_read_ready,
        "anniversary_write_boundary_ready": anniversary_write_ready,
        "approval_boundary_ready": approval_boundary_ready,
        "calendar_dependency_chain_ready": dependency_ready,
        "calendar_nonclaims_preserved": nonclaims_preserved,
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
    backend_main: str,
    calendar_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    python_checks = audit_python_calendar_router(calendar_router, backend_main)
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
    calendar_current = calendar_current_summary_gates(calendar_summary)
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
            "backend_main": display_path(BACKEND_MAIN),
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
            "calendar_current_summary": display_path(CALENDAR_CURRENT_SUMMARY),
        },
        "checks": {
            "python_calendar_router": python_checks,
            "rust_calendar_contracts": rust_checks,
            "route_family_matrix": matrix_checks,
            "docs_index": docs_checks,
            "calendar_current": calendar_current,
        },
        "calendar_current": calendar_current,
        "stop_line": stop_line,
        "non_claims": [
            "not Vision auto-tag runtime transfer",
            "not MediaAsset storage/artifact ownership transfer",
            "not broad public /api cutover",
            "not runtime/scheduler handoff",
            "not approval/review closure",
            "not Python retirement",
        ],
        "conclusion": (
            "Calendar route-family truth is explicit and executable: calendar "
            "month/festival GET/OPTIONS reads plus anniversary-write routes are "
            "Rust-owned and the Python calendar rollback mount is retired. "
            "Vision auto-tag runtime ownership, MediaAsset storage/artifact "
            "ownership, broad /api, runtime/scheduler handoff, approval/review "
            "closure, and Python retirement remain blocked."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit Rust calendar route-family no-mounted-Python-rollback truth without claiming broad cutover."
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
        backend_main=_read(BACKEND_MAIN),
        calendar_summary=_read_json_if_exists(CALENDAR_CURRENT_SUMMARY),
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
