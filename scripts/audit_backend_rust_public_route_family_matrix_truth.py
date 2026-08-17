#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_ROUTE_FAMILY_CONTRACTS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/public_route_family_contracts.rs"
)
PUBLIC_ROUTE_FAMILY_FIXTURE = (
    REPO_ROOT
    / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
)
APP_RS = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
LIB_RS = REPO_ROOT / "rust/crates/api-shell/src/lib.rs"
RUST_PUBLIC_API_MOD = REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
RUST_PUBLIC_AUTH = REPO_ROOT / "rust/crates/api-shell/src/public_api/auth.rs"
RUST_PUBLIC_BACKUP = REPO_ROOT / "rust/crates/api-shell/src/public_api/backup.rs"
RUST_PUBLIC_ERROR_REPORTS = (
    REPO_ROOT / "rust/crates/api-shell/src/public_api/error_reports.rs"
)
RUST_PUBLIC_TOKEN_USAGE = (
    REPO_ROOT / "rust/crates/api-shell/src/public_api/token_usage.rs"
)
RUST_PUBLIC_USER_PROFILES = (
    REPO_ROOT / "rust/crates/api-shell/src/public_api/user_profiles.rs"
)
RUST_PUBLIC_MEDIA = REPO_ROOT / "rust/crates/api-shell/src/public_api/media.rs"
RUST_PUBLIC_DIARY = REPO_ROOT / "rust/crates/api-shell/src/public_api/diary.rs"
RUST_PUBLIC_MOMENTS = REPO_ROOT / "rust/crates/api-shell/src/public_api/moments.rs"
RUST_PUBLIC_ADMIN = REPO_ROOT / "rust/crates/api-shell/src/public_api/admin.rs"
RUST_PUBLIC_CONVERSATIONS = (
    REPO_ROOT / "rust/crates/api-shell/src/public_api/conversations.rs"
)
RUST_PUBLIC_STRUCTURED_MESSAGES = (
    REPO_ROOT / "rust/crates/api-shell/src/public_api/structured_messages.rs"
)
RUST_PUBLIC_CALENDAR = REPO_ROOT / "rust/crates/api-shell/src/public_api/calendar.rs"
PYTHON_MAIN = REPO_ROOT / "backend/app/main.py"
NGINX_CONF = REPO_ROOT / "nginx.conf"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
BROAD_PUBLIC_API_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_broad_public_api_blocker_truth.py"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
ROUTE_FAMILY_OWNER_TRANSFER_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/route-family-owner-transfer-current/summary.json"
)

EXPECTED_ROUTE_FAMILIES = [
    "/api/v1/auth",
    "/api/v1/error-reports",
    "/api/v1/data backup public-read GET family",
    "/api/v1/data export trigger + download",
    "/api/v1/data backup trigger",
    "/api/v1/data restore trigger",
    "/api/v1/data import trigger",
    "/api/v1/data restore/import runtime closeout residuals",
    "/api/v1/conversations + chat import",
    "/api/v1/characters memory-toggle writes",
    "/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles",
    "/api/v1/memory",
    "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models",
    "/api/v1/usage/tokens",
    "/api/v1/user-profiles",
    "/api/v1/media",
    "/api/v1/moments + /api/v1/diary",
    "/api/v1/calendar anniversary writes",
    "/api/v1/calendar month/festival reads",
    "/api/v1/stickers",
    "/api/v1/admin*",
]

PROVIDER_MODEL_PROMPT_FAMILY = (
    "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + "
    "/api/v1/model-presets + /api/v1/settings/models"
)
PROVIDER_MODEL_PROMPT_TRAFFIC_OWNER = (
    "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; "
    "no mounted Python provider/model/prompt/settings rollback target)"
)
PROVIDER_MODEL_PROMPT_ROLLBACK_TARGET = (
    "No Python provider/model/prompt/settings rollback target; restore reviewed "
    "Python route targets or approved service before rollback"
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
        / f"backend-rust-public-route-family-matrix-truth-{now_utc_compact()}"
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


def _fixture_rows(fixture_json: str) -> list[dict[str, Any]]:
    return json.loads(fixture_json)["contracts"]


def _rows_by_family(fixture_json: str) -> dict[str, dict[str, Any]]:
    return {row["route_family"]: row for row in _fixture_rows(fixture_json)}


def audit_contract_catalog(source: str, fixture_json: str) -> dict[str, bool]:
    rows = _fixture_rows(fixture_json)
    by_family = _rows_by_family(fixture_json)
    route_families = [row["route_family"] for row in rows]
    rust_owned_families = {
        "/api/v1/auth",
        "/api/v1/error-reports",
        "/api/v1/data backup public-read GET family",
        "/api/v1/data export trigger + download",
        "/api/v1/data backup trigger",
        "/api/v1/data restore trigger",
        "/api/v1/data import trigger",
        "/api/v1/usage/tokens",
        "/api/v1/user-profiles",
        "/api/v1/characters memory-toggle writes",
        "/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles",
        "/api/v1/calendar anniversary writes",
        "/api/v1/calendar month/festival reads",
        "/api/v1/media",
        PROVIDER_MODEL_PROMPT_FAMILY,
        "/api/v1/admin*",
        "/api/v1/conversations + chat import",
        "/api/v1/stickers",
        "/api/v1/moments + /api/v1/diary",
        "/api/v1/memory",
    }
    hybrid_families: set[str] = set()
    hybrid_rows = [
        by_family[family]
        for family in EXPECTED_ROUTE_FAMILIES
        if family in hybrid_families
    ]
    remaining_rows = [
        by_family[family]
        for family in EXPECTED_ROUTE_FAMILIES
        if family not in hybrid_families and family not in rust_owned_families
    ]
    auth = by_family["/api/v1/auth"]
    error_reports = by_family["/api/v1/error-reports"]
    token_usage = by_family["/api/v1/usage/tokens"]
    user_profiles = by_family["/api/v1/user-profiles"]
    restore_trigger = by_family["/api/v1/data restore trigger"]
    import_trigger = by_family["/api/v1/data import trigger"]
    restore_import = by_family["/api/v1/data restore/import runtime closeout residuals"]
    backup_public_read = by_family["/api/v1/data backup public-read GET family"]
    export_trigger_download = by_family["/api/v1/data export trigger + download"]
    character_memory_toggle = by_family["/api/v1/characters memory-toggle writes"]
    character_crud = by_family["/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles"]
    memory = by_family["/api/v1/memory"]
    provider = by_family[
        "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models"
    ]
    media = by_family["/api/v1/media"]
    conversation = by_family["/api/v1/conversations + chat import"]
    moments_diary = by_family["/api/v1/moments + /api/v1/diary"]
    admin = by_family["/api/v1/admin*"]
    calendar_anniversary_writes = by_family["/api/v1/calendar anniversary writes"]
    calendar_month_reads = by_family["/api/v1/calendar month/festival reads"]
    stickers = by_family["/api/v1/stickers"]

    return {
        "has_expected_route_family_contracts": route_families
        == EXPECTED_ROUTE_FAMILIES,
        "source_exports_contract_payload": _has_all(
            source,
            "pub struct PublicRouteFamilyMigrationContract",
            "pub struct PublicRouteFamilyMigrationContracts",
            "pub fn public_route_family_migration_contracts() -> PublicRouteFamilyMigrationContracts",
            "traffic_owner",
            "storage_artifact_owner",
            "rollback_target",
            "cutover_ready",
            "stop_line",
        ),
        "hybrid_exception_rows_are_cutover_blocked": all(
            (row["traffic_owner"].startswith("hybrid") or row["traffic_owner"].startswith("split:"))
            and row["rollback_target"].startswith("Python")
            and (
                row["storage_artifact_owner"] in {"Python", "n/a"}
                or row["storage_artifact_owner"].startswith("Python for broad backup/export/restore artifacts")
            )
            and row["cutover_ready"] is False
            and "broad /api" in row["stop_line"]
            for row in hybrid_rows
        ),

        "data_import_trigger_is_exact_rust_exception": (
            import_trigger["traffic_owner"]
            == "Rust-owned route-family (exact import trigger exception -> Rust; no mounted Python import public ingress rollback target)"
            and "POST/OPTIONS /api/v1/data/import -> RUST_API_UPSTREAM"
            in import_trigger["gateway_surface"]
            and "Python app has no mounted import public ingress rollback target"
            in import_trigger["gateway_surface"]
            and import_trigger["rollback_target"].startswith(
                "No mounted Python POST /api/v1/data/import rollback target"
            )
            and import_trigger["db_write_owner"].startswith("Rust for exact import trigger")
            and import_trigger["readiness_mode"] == "route_family_retired_python_rollback"
            and "ImportResponse shape" in import_trigger["parity_status"]
            and "temp cleanup" in import_trigger["parity_status"]
            and "storage/artifact handoff" in import_trigger["stop_line"]
            and "broad /api" in import_trigger["stop_line"]
            and "Python retirement" in import_trigger["stop_line"]
            and restore_import["route_family"] == "/api/v1/data restore/import runtime closeout residuals"
            and restore_import["traffic_owner"].startswith(
                "Python for restore/import runtime closeout residuals below public ingress"
            )
            and "public /api/v1/data ingress is no longer mounted in Python FastAPI"
            in restore_import["stop_line"]
        ),
        "backup_public_read_get_family_is_rust_owned_without_python_rollback": (
            backup_public_read["traffic_owner"]
            == "Rust-owned route-family (backup public-read/download/status GETs -> Rust; no mounted Python /api/v1/data public ingress rollback target)"
            and "public-read/download/status GET handlers not mounted"
            in backup_public_read["python_router"]
            and backup_public_read["rollback_target"].startswith(
                "No mounted Python /api/v1/data public ingress rollback target"
            )
            and backup_public_read["readiness_mode"]
            == "route_family_retired_python_rollback"
            and "GET/OPTIONS /api/v1/data/export/{job_id}/download"
            in backup_public_read["gateway_surface"]
            and "Python app has no mounted /api/v1/data public ingress rollback target"
            in backup_public_read["gateway_surface"]
            and "not mounted in Python FastAPI"
            in backup_public_read["stop_line"]
            and "storage/artifact handoff" in backup_public_read["stop_line"]
            and "broad /api" in backup_public_read["stop_line"]
            and "Python retirement" in backup_public_read["stop_line"]
            and export_trigger_download["traffic_owner"].startswith("Rust-owned route-family")
            and "download GET are Rust-owned"
            in export_trigger_download["parity_status"]
            and "No mounted Python POST /api/v1/data/export"
            in export_trigger_download["rollback_target"]
        ),
        "moments_diary_public_http_route_family_is_rust_owned_without_python_rollback": (
            moments_diary["traffic_owner"].startswith(
                "Rust-owned public HTTP route-family"
            )
            and "no mounted Python diary/moments rollback target"
            in moments_diary["traffic_owner"]
            and "compatibility/reference only; not mounted"
            in moments_diary["python_router"]
            and "Python app has no mounted diary/moments rollback target"
            in moments_diary["gateway_surface"]
            and moments_diary["rollback_target"].startswith(
                "No Python diary/moments route rollback target"
            )
            and moments_diary["readiness_mode"]
            == "public_http_route_family_retired_python_rollback"
            and moments_diary["storage_artifact_owner"] == "n/a"
            and moments_diary["cutover_ready"] is False
            and "public HTTP route-family Python rollback dependency is retired"
            in moments_diary["stop_line"]
            and "not cron generation ownership" in moments_diary["stop_line"]
            and "not TaskIQ moments/diary worker execution"
            in moments_diary["stop_line"]
            and "not moments AI-reply worker ownership"
            in moments_diary["stop_line"]
            and "not broad /api cutover" in moments_diary["stop_line"]
            and "not Python retirement" in moments_diary["stop_line"]
        ),
        "auth_route_family_is_rust_owned_without_python_rollback": (
            auth["traffic_owner"].startswith("Rust-owned route-family")
            and "AUTH_API_UPSTREAM" in auth["gateway_surface"]
            and "DEFAULT_API_UPSTREAM" in auth["gateway_surface"]
            and "no mounted Python auth rollback target" in auth["traffic_owner"]
            and auth["db_write_owner"].startswith("Rust public auth handlers")
            and auth["job_owner"] == "n/a"
            and auth["rollback_target"].startswith("No Python auth rollback target")
            and auth["cutover_ready"] is False
            and "not broad /api cutover" in auth["stop_line"]
            and "not Python retirement" in auth["stop_line"]
        ),
        "error_report_route_family_is_rust_owned_without_python_rollback": (
            error_reports["traffic_owner"]
            == "Rust-owned route-family (ERROR_REPORTS_API_UPSTREAM exact exception -> Rust; no mounted Python error-report rollback target)"
            and "ERROR_REPORTS_API_UPSTREAM" in error_reports["gateway_surface"]
            and "DEFAULT_API_UPSTREAM" in error_reports["gateway_surface"]
            and "Python app has no mounted error-report rollback target"
            in error_reports["gateway_surface"]
            and error_reports["python_router"]
            == "backend/app/routers/error_reports.py (compatibility/reference only; not mounted)"
            and error_reports["db_write_owner"]
            == "Rust public error-report create handler; Python error-report router not mounted"
            and error_reports["job_owner"]
            == "Rust maintenance-worker cleanup runtime is separate from frontend create"
            and error_reports["scheduler_owner"]
            == "n/a; no scheduler transfer for maintenance cleanup"
            and error_reports["storage_artifact_owner"] == "n/a"
            and error_reports["rollback_target"].startswith(
                "No Python error-report rollback target"
            )
            and error_reports["readiness_mode"]
            == "route_family_retired_python_rollback"
            and error_reports["job_semantics_approval"]
            == "not_applicable_no_job_owner_change"
            and error_reports["cutover_ready"] is False
            and "Python rollback dependency is retired" in error_reports["stop_line"]
            and "long-tail admin error-log CRUD cutover" in error_reports["stop_line"]
            and "broad admin/runtime transfer beyond maintenance cleanup"
            in error_reports["stop_line"]
            and "broad /api cutover" in error_reports["stop_line"]
            and "runtime/scheduler handoff outside maintenance cleanup"
            in error_reports["stop_line"]
            and "approval/review closure" in error_reports["stop_line"]
            and "Python retirement" in error_reports["stop_line"]
        ),
        "token_usage_route_family_is_rust_owned_without_python_rollback": (
            token_usage["traffic_owner"].startswith("Rust-owned route-family")
            and "TOKEN_USAGE_API_UPSTREAM" in token_usage["gateway_surface"]
            and "DEFAULT_API_UPSTREAM" in token_usage["gateway_surface"]
            and "no mounted Python token-usage rollback target" in token_usage["traffic_owner"]
            and token_usage["db_write_owner"].startswith("Rust public token usage history/summary/manual aggregate handlers")
            and "chat token ledger write semantics outside this public prefix remain out of scope" in token_usage["db_write_owner"]
            and token_usage["job_owner"] == "n/a"
            and token_usage["rollback_target"].startswith("No Python token-usage rollback target")
            and token_usage["readiness_mode"] == "route_family_retired_python_rollback"
            and token_usage["cutover_ready"] is False
            and "not chat token ledger write/runtime ownership outside this public read/manual aggregate prefix" in token_usage["stop_line"]
            and "not broad /api cutover" in token_usage["stop_line"]
            and "not other Python router retirement" in token_usage["stop_line"]
            and "not Python retirement" in token_usage["stop_line"]
        ),
        "user_profile_route_family_is_rust_owned_without_python_rollback": (
            user_profiles["traffic_owner"].startswith("Rust-owned route-family")
            and "RUST_API_UPSTREAM" in user_profiles["gateway_surface"]
            and "DEFAULT_API_UPSTREAM" in user_profiles["gateway_surface"]
            and "no mounted Python user-profile rollback target" in user_profiles["traffic_owner"]
            and user_profiles["db_write_owner"].startswith("Rust public user-profile CRUD/default handlers")
            and user_profiles["job_owner"] == "n/a"
            and user_profiles["rollback_target"].startswith("No Python user-profile rollback target")
            and user_profiles["readiness_mode"] == "route_family_retired_python_rollback"
            and user_profiles["cutover_ready"] is False
            and "not broad /api cutover" in user_profiles["stop_line"]
            and "not non-user-profile Python router retirement" in user_profiles["stop_line"]
            and "not Python retirement" in user_profiles["stop_line"]
        ),
        "provider_model_prompt_route_family_is_rust_owned_without_python_rollback": (
            provider["traffic_owner"] == PROVIDER_MODEL_PROMPT_TRAFFIC_OWNER
            and "RUST_API_UPSTREAM" in provider["gateway_surface"]
            and "DEFAULT_API_UPSTREAM" in provider["gateway_surface"]
            and "Python app has no mounted provider/model/prompt/settings rollback target" in provider["gateway_surface"]
            and provider["db_write_owner"].startswith("Rust public provider credential create/delete/is_valid writes")
            and "Python provider/model/prompt/settings routers not mounted" in provider["db_write_owner"]
            and "admin model-preset/admin task-default ownership remains separate" in provider["db_write_owner"]
            and provider["job_owner"] == "n/a"
            and provider["job_emitter_owner"] == "n/a"
            and provider["scheduler_owner"] == "n/a"
            and provider["storage_owner"] == "n/a"
            and provider["storage_artifact_owner"] == "n/a"
            and provider["rollback_target"] == PROVIDER_MODEL_PROMPT_ROLLBACK_TARGET
            and provider["readiness_mode"] == "route_family_retired_python_rollback"
            and provider["cutover_ready"] is False
            and "Provider/model/prompt/settings route-family Python rollback dependency is retired" in provider["stop_line"]
            and "not broad /api cutover" in provider["stop_line"]
            and "not admin model-preset/admin task-default widening" in provider["stop_line"]
            and "not conversations/chat ownership" in provider["stop_line"]
            and "not memory runtime ownership" in provider["stop_line"]
            and "not media/storage ownership" in provider["stop_line"]
            and "not scheduler/runtime handoff" in provider["stop_line"]
            and "not approval/review closure" in provider["stop_line"]
            and "not Phase 5 decommission" in provider["stop_line"]
            and "not Python retirement" in provider["stop_line"]
        ),
        "characters_route_family_is_rust_owned_without_python_rollback": (
            character_memory_toggle["traffic_owner"].startswith("Rust-owned route-family")
            and character_crud["traffic_owner"].startswith("Rust-owned route-family")
            and "not mounted" in character_memory_toggle["python_router"]
            and "not mounted" in character_crud["python_router"]
            and character_memory_toggle["rollback_target"].startswith(
                "No Python characters rollback target"
            )
            and character_crud["rollback_target"].startswith(
                "No Python characters rollback target"
            )
            and character_memory_toggle["readiness_mode"]
            == "route_family_retired_python_rollback"
            and character_crud["readiness_mode"]
            == "route_family_retired_python_rollback"
            and character_memory_toggle["cutover_ready"] is False
            and character_crud["cutover_ready"] is False
            and "Python app has no mounted characters rollback target"
            in character_memory_toggle["gateway_surface"]
            and "Python app has no mounted characters rollback target"
            in character_crud["gateway_surface"]
            and "Characters route-family Python rollback dependency is retired"
            in character_memory_toggle["stop_line"]
            and "Characters route-family Python rollback dependency is retired"
            in character_crud["stop_line"]
            and "not broad /api cutover" in character_memory_toggle["stop_line"]
            and "not broad /api cutover" in character_crud["stop_line"]
            and "not Python retirement" in character_memory_toggle["stop_line"]
            and "not Python retirement" in character_crud["stop_line"]
        ),
        "memory_route_family_is_rust_owned_without_python_rollback": (
            memory["traffic_owner"]
            == "Rust-owned route-family (RUST_API_UPSTREAM exact/regex memory exceptions; no mounted Python memory rollback target; auto_fill_if_due, table_fill/all worker runtime execution, writeback finalize/result shaping, scheduler/worker handoff, and broad /api stay Python-owned/nonclaims)"
            and memory["python_router"]
            == "backend/app/routers/memory.py (compatibility/service code only; not mounted)"
            and memory["rollback_target"].startswith(
                "No mounted Python memory rollback target"
            )
            and memory["readiness_mode"] == "route_family_retired_python_rollback"
            and memory["storage_artifact_owner"] == "Python"
            and memory["cutover_ready"] is False
            and "no mounted Python memory rollback target" in memory["gateway_surface"]
            and "not as memory rollback" in memory["gateway_surface"]
            and "Python memory.py is compatibility/service code only and is not mounted"
            in memory["parity_status"]
            and "Memory public route-family Python rollback dependency is retired"
            in memory["stop_line"]
            and "Rollback requires a reviewed memory route remount" in memory["stop_line"]
            and "broad /api fallback is not rollback evidence" in memory["stop_line"]
            and "broad /api" in memory["stop_line"]
            and "Python retirement" in memory["stop_line"]
        ),
        "calendar_route_family_is_rust_owned_without_python_rollback": (
            calendar_anniversary_writes["traffic_owner"].startswith("Rust-owned route-family")
            and calendar_month_reads["traffic_owner"].startswith("Rust-owned route-family")
            and "not mounted" in calendar_anniversary_writes["python_router"]
            and "not mounted" in calendar_month_reads["python_router"]
            and calendar_anniversary_writes["rollback_target"].startswith(
                "No Python calendar rollback target"
            )
            and calendar_month_reads["rollback_target"].startswith(
                "No Python calendar rollback target"
            )
            and calendar_anniversary_writes["readiness_mode"]
            == "route_family_retired_python_rollback"
            and calendar_month_reads["readiness_mode"]
            == "route_family_retired_python_rollback"
            and calendar_anniversary_writes["cutover_ready"] is False
            and calendar_month_reads["cutover_ready"] is False
            and "Python app has no mounted calendar rollback target"
            in calendar_anniversary_writes["gateway_surface"]
            and "Python app has no mounted calendar rollback target"
            in calendar_month_reads["gateway_surface"]
            and "Calendar route-family Python rollback dependency is retired"
            in calendar_anniversary_writes["stop_line"]
            and "Calendar route-family Python rollback dependency is retired"
            in calendar_month_reads["stop_line"]
            and "not broad /api cutover" in calendar_anniversary_writes["stop_line"]
            and "not broad /api cutover" in calendar_month_reads["stop_line"]
            and "not Python retirement" in calendar_anniversary_writes["stop_line"]
            and "not Python retirement" in calendar_month_reads["stop_line"]
        ),
        "remaining_public_families_stay_python_owned": all(
            row["traffic_owner"].startswith("Python")
            and (
                row["rollback_target"] == "Python"
                or row["rollback_target"].startswith(
                    "No mounted Python public /api/v1/data ingress rollback target"
                )
            )
            and "DEFAULT_API_UPSTREAM" in row["gateway_surface"]
            and row["cutover_ready"] is False
            for row in remaining_rows
        ),
        "restore_runtime_and_import_stop_lines_are_explicit": _has_all(
            json.dumps([restore_trigger, restore_import], sort_keys=True),
            "not restore runtime",
            "import closeout",
            "uploads extraction",
            "storage/artifact rollback",
            "Restore/import runtime closeout residuals are not migrated just because public /api/v1/data ingress is no longer mounted in Python FastAPI",
        ),
        "blocked_dependency_rows_are_explicit": _has_all(
            json.dumps(
                [
                    character_memory_toggle,
                    character_crud,
                    memory,
                    provider,
                    media,
                    conversation,
                    moments_diary,
                    admin,
                    calendar_anniversary_writes,
                    calendar_month_reads,
                    stickers,
                ],
                sort_keys=True,
            ),
            "memory-toggle write exception is Rust-owned",
            "Python characters router is compatibility/reference only",
            "No Python characters rollback target; restore reviewed Python characters route target or approved service before rollback",
            "Characters route-family Python rollback dependency is retired",
            "gateway-routed Rust GET/POST list/create, GET/PATCH/DELETE detail exceptions",
            "character create/update/exact DELETE are Rust-owned among character writes",
            "table_fill/all",
            "gateway-routed Rust GET/OPTIONS vector list/page/detail, table-scheme list/create/update/delete/duplicate/default materialization handlers, public table-fill generate/apply handlers, public table-fill scheme list/create/update/delete/duplicate plus block create/update/delete/reorder handlers, auto-fill config GET/PUT handlers, health/audit/visibility support handlers, memory record CRUD/search/AI-update handlers, writeback status polling and writeback-progress SSE handlers, and exact Rust DELETE",
            "memory GET/OPTIONS gateway exceptions",
            "no Rust auto_fill_if_due/table_fill-all worker runtime or writeback finalize/result shaping transfer",
            "provider/model/prompt/settings route-family Rust-owned; Python rollback targets retired",
            "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; no mounted Python provider/model/prompt/settings rollback target)",
            "No Python provider/model/prompt/settings rollback target; restore reviewed Python route targets or approved service before rollback",
            "backend/app/routers/providers.py; backend/app/routers/prompts.py; backend/app/routers/prompt_schemes.py; backend/app/routers/model_presets.py; backend/app/routers/model_config.py (compatibility/reference only; not mounted)",
            "Python app has no mounted provider/model/prompt/settings rollback target",
            "provider credential list/detail/create/delete/official-validation",
            "prompt variables/render-preview/templates/blocks/bound-character routes",
            "prompt-scheme CRUD/bound-character routes",
            "public model-preset CRUD/validation routes",
            "settings-model list/detail/assignment routes",
            "admin model-preset CRUD and admin task-defaults are tracked on the admin surface",
            "not broad /api cutover",
            "gateway-routed Rust media metadata-list/upload/file-serving/delete route-family is Rust-owned with no mounted Python media rollback target",
            "GET/OPTIONS /api/v1/media, POST/OPTIONS /api/v1/media/upload, and GET/DELETE/OPTIONS /api/v1/media/{media_id} UUID routes -> RUST_API_UPSTREAM",
            "Rust route-scoped user upload/delete writes file and MediaAsset rows",
            "generated-image runtime, media auto-tag/Vision side effects, broad storage/artifact handoff",
            "gateway-routed Rust GET/OPTIONS /api/v1/diary, /api/v1/diary/list, /api/v1/diary/dates, POST/OPTIONS /api/v1/diary/generate, /api/v1/moments/feed, GET/OPTIONS /api/v1/moments/{moment_id}/interactions, POST/OPTIONS /api/v1/moments/generate, and POST/OPTIONS /api/v1/moments/{moment_id}/like/comment handlers",
            "no Rust cron generation, TaskIQ worker execution, AI-reply worker closeout, scheduler ownership",
            "Python app has no mounted diary/moments rollback target",
            "gateway-routed Rust diary/moments public HTTP route-family is Rust-owned with no mounted Python diary/moments rollback target",
            "Rust scheduler/cron duplicate-suppression production proof",
            "gateway-routed Rust GET/PATCH/OPTIONS system-settings, GET/POST/OPTIONS admin user list/create, GET/PATCH/DELETE/OPTIONS admin user detail/update/delete, GET/POST/OPTIONS admin model-preset list/create, GET/PATCH/DELETE/OPTIONS admin model-preset detail/update/delete, POST/OPTIONS admin model-preset validate/decrypt",
            "broad admin audit-write transfer",
            "maintenance-worker cleanup runtime",
            "GET/OPTIONS /api/v1/conversations/{conversation_id}/messages",
            "PUT/PATCH/DELETE/OPTIONS /api/v1/conversations/{conversation_id}/messages/{message_id}",
            "POST/OPTIONS /api/v1/conversations/{conversation_id}/branches/head",
            "POST/OPTIONS /api/v1/conversations/{conversation_id}/runs",
            "Removed: backend/app/routers/conversations.py and backend/app/routers/chat_import.py",
            "idempotent chat-message upsert",
            "Conversation/chat-import compatibility routes are retired",
            "no mounted Python conversation/chat-import rollback target",
            "not broad /api cutover",
            "not storage/artifact handoff",
            "unrelated scheduler/worker ownership",
            "not Python retirement",
            "admin user create/update/delete",
            "maintenance-worker cleanup runtime is Rust-owned; Python cleanup_error_logs_task remains compatibility/reference fallback only, not a mounted admin rollback route target",
            "Rust-owned calendar anniversary write route-family with no mounted Python calendar rollback target",
            "calendar month/festival GET/OPTIONS -> Rust",
            "festival parity and anniversary merge read helper plus gateway-routed Rust GET/OPTIONS month read exception exist; no mounted Python calendar rollback target",
            "Calendar route-family Python rollback dependency is retired",
            "Rust-owned sticker route-family with CRUD/search/match plus POST/OPTIONS auto-tag Vision generation",
            "POST/OPTIONS /api/v1/stickers/auto-tag -> RUST_API_UPSTREAM",
            "no mounted Python sticker rollback target",
            "not generated-image media runtime ownership",
            "broad MediaAsset storage/artifact ownership transfer",
        ),
    }


def audit_rust_parity_surface(app_rs: str, lib_rs: str) -> dict[str, bool]:
    return {
        "lib_exports_public_route_family_contracts": _has_all(
            lib_rs,
            "pub mod public_route_family_contracts;",
            "PublicRouteFamilyMigrationContract",
            "PublicRouteFamilyMigrationContracts",
            "public_route_family_migration_contracts",
        ),
        "parity_payload_exposes_public_route_family_contracts": _has_all(
            app_rs,
            "pub public_route_family_migration_contracts: PublicRouteFamilyMigrationContracts",
            "public_route_family_migration_contracts: public_route_family_migration_contracts()",
            "parity_contracts_payload_reports_public_route_family_boundaries",
            "public_route_family_migration_contracts",
        ),
    }


def audit_rust_public_routes(
    public_mod: str,
    auth_rs: str,
    backup_rs: str,
    error_reports_rs: str,
    token_usage_rs: str,
    user_profiles_rs: str,
    media_rs: str,
    diary_rs: str,
    moments_rs: str,
    admin_rs: str,
    conversations_rs: str,
    calendar_rs: str,
) -> dict[str, bool]:
    normalized = _normalize(public_mod)
    rust_public_api_source = (
        f"{public_mod}\n{auth_rs}\n{backup_rs}\n{error_reports_rs}\n"
        f"{token_usage_rs}\n{user_profiles_rs}\n{media_rs}\n{diary_rs}\n"
        f"{moments_rs}\n{admin_rs}\n{conversations_rs}\n{calendar_rs}"
    )
    return {
        "rust_public_api_contains_only_current_public_exceptions": _has_all(
            normalized,
            '.route("/api/v1/auth/register", post(auth::register))',
            '"/api/v1/error-reports"',
            "post(error_reports::create_error_report)",
            '"/api/v1/usage/tokens/history"',
            "get(token_usage::token_history)",
            '"/api/v1/usage/tokens/summary"',
            "get(token_usage::token_summary)",
            '"/api/v1/usage/tokens/aggregate"',
            "post(token_usage::trigger_aggregate)",
            '"/api/v1/user-profiles"',
            "get(user_profiles::list_profiles).post(user_profiles::create_profile)",
            '"/api/v1/user-profiles/{profile_id}"',
            ".patch(user_profiles::update_profile)",
            ".delete(user_profiles::delete_profile)",
            '"/api/v1/user-profiles/{profile_id}/set-default"',
            "post(user_profiles::set_default)",
            '"/api/v1/characters", get(characters::list_characters).post(characters::create_character),',
            '"/api/v1/characters/{character_id}"',
            "get(characters::get_character)",
            "patch(characters::update_character)",
            '"/api/v1/characters/{character_id}/memory-toggles"',
            "patch(characters::update_memory_toggles)",
            '"/api/v1/conversations"',
            "get(conversations::list_conversations)",
            "post(conversations::create_conversation)",
            '"/api/v1/conversations/{conversation_id}"',
            "get(conversations::get_conversation)",
            "patch(conversations::update_conversation)",
            "delete(conversations::delete_conversation)",
            '"/api/v1/conversations/{conversation_id}/messages"',
            "get(structured_messages::list_messages)",
            '"/api/v1/conversations/{conversation_id}/messages/{message_id}"',
            "put(structured_messages::upsert_message)",
            ".patch(structured_messages::edit_message)",
            ".delete(structured_messages::delete_message)",
            '"/api/v1/conversations/{conversation_id}/branches/head"',
            "post(structured_messages::update_branch_head)",
            '"/api/v1/conversations/{conversation_id}/runs"',
            "post(structured_messages::create_run)",
            '"/api/v1/conversations/{conversation_id}/messages/delete-from"',
            "post(structured_messages::delete_messages_from)",
            '"/api/v1/conversations/{conversation_id}/import"',
            "post(conversations::import_chat_history)",
            '"/api/v1/calendar/{character_id}"',
            "get(calendar::get_calendar_month)",
            '"/api/v1/calendar/{character_id}/anniversaries"',
            "post(calendar::create_anniversary)",
            '"/api/v1/calendar/{character_id}/anniversaries/{event_id}"',
            "patch(calendar::update_anniversary).delete(calendar::delete_anniversary)",
            '"/api/v1/stickers/packs"',
            "get(stickers::list_packs).post(stickers::create_pack)",
            '"/api/v1/stickers/packs/{pack_id}"',
            "get(stickers::get_pack)",
            ".patch(stickers::update_pack)",
            ".delete(stickers::delete_pack)",
            '"/api/v1/stickers/packs/{pack_id}/stickers"',
            "post(stickers::add_sticker)",
            '"/api/v1/stickers/stickers/{sticker_id}"',
            "patch(stickers::update_sticker).delete(stickers::delete_sticker)",
            '"/api/v1/stickers/auto-tag"',
            "post(stickers::auto_tag)",
            '"/api/v1/stickers/search"',
            "get(stickers::search_stickers)",
            '"/api/v1/stickers/match"',
            "get(stickers::match_sticker)",
            '"/api/v1/providers/credentials"',
            "get(providers::list_credentials).post(providers::create_credential)",
            '"/api/v1/providers/credentials/{credential_id}"',
            "get(providers::get_credential).delete(providers::delete_credential)",
            '"/api/v1/prompts/variables"',
            "get(prompts::list_variables)",
            '"/api/v1/prompts/render-preview"',
            "post(prompts::render_preview)",
            '"/api/v1/prompts/templates"',
            "get(prompts::list_templates).post(prompts::create_template)",
            '"/api/v1/prompts/templates/{template_id}"',
            "get(prompts::get_template)",
            "patch(prompts::update_template)",
            "delete(prompts::delete_template)",
            '"/api/v1/prompts/templates/{template_id}/duplicate"',
            "post(prompts::duplicate_template)",
            '"/api/v1/prompts/templates/{template_id}/blocks"',
            "get(prompts::list_template_blocks).post(prompts::create_block)",
            '"/api/v1/prompts/blocks/{block_id}"',
            "patch(prompts::update_block).delete(prompts::delete_block)",
            '"/api/v1/prompts/templates/{template_id}/blocks/reorder"',
            "post(prompts::reorder_blocks)",
            '"/api/v1/prompts/templates/{template_id}/bound-characters"',
            "get(prompts::get_template_bound_characters)",
            '"/api/v1/prompt-schemes"',
            "get(prompts::list_schemes).post(prompts::create_scheme)",
            '"/api/v1/prompt-schemes/{scheme_id}"',
            "get(prompts::get_scheme)",
            "patch(prompts::update_scheme)",
            "delete(prompts::delete_scheme)",
            '"/api/v1/prompt-schemes/{scheme_id}/bound-characters"',
            "get(prompts::get_scheme_bound_characters)",
            '"/api/v1/model-presets"',
            "get(prompts::list_model_presets)",
            '"/api/v1/model-presets/{preset_id}"',
            "get(prompts::get_model_preset)",
            '"/api/v1/model-presets/{preset_id}/validate"',
            "post(prompts::validate_model_preset)",
            '"/api/v1/settings/models"',
            "get(prompts::list_settings_models)",
            '"/api/v1/settings/models/{task_type}"',
            "get(prompts::get_settings_model).patch(prompts::update_settings_model)",
            '"/api/v1/memory/vectors/{character_id}"',
            "get(memory::list_vectors)",
            '"/api/v1/memory/vectors/{character_id}/page"',
            "get(memory::list_vectors_page)",
            '"/api/v1/memory/vectors/{character_id}/{vector_id}"',
            "get(memory::get_vector_detail)",
            '"/api/v1/memory/table-schemes"',
            "get(memory::list_table_schemes).post(memory::create_table_scheme)",
            '"/api/v1/memory/table-schemes/{scheme_id}"',
            "patch(memory::update_table_scheme).delete(memory::delete_table_scheme)",
            '"/api/v1/memory/table-schemes/{scheme_id}/duplicate"',
            "post(memory::duplicate_table_scheme)",
            '"/api/v1/memory/table-fill/generate"',
            "post(memory::generate_table_fill)",
            '"/api/v1/memory/table-fill/apply"',
            "post(memory::apply_table_fill)",
            '"/api/v1/memory/table-fill/schemes"',
            "get(memory::list_table_fill_schemes).post(memory::create_table_fill_scheme)",
            '"/api/v1/memory/table-fill/schemes/{scheme_id}"',
            "patch(memory::update_table_fill_scheme).delete(memory::delete_table_fill_scheme)",
            '"/api/v1/memory/table-fill/schemes/{scheme_id}/duplicate"',
            "post(memory::duplicate_table_fill_scheme)",
            '"/api/v1/memory/table-fill/schemes/{scheme_id}/blocks"',
            "post(memory::create_table_fill_scheme_block)",
            '"/api/v1/memory/table-fill/schemes/blocks/{block_id}"',
            "patch(memory::update_table_fill_scheme_block)",
            "delete(memory::delete_table_fill_scheme_block)",
            '"/api/v1/memory/table-fill/schemes/{scheme_id}/blocks/reorder"',
            "post(memory::reorder_table_fill_scheme_blocks)",
            '"/api/v1/memory/table-fill/auto-config/{character_id}"',
            "get(memory::get_auto_fill_config).put(memory::upsert_auto_fill_config)",
            '"/api/v1/memory/rebuild/{character_id}/estimate"',
            "get(memory::get_rebuild_estimate)",
            '"/api/v1/memory/rebuild/{character_id}"',
            "post(memory::start_rebuild)",
            '"/api/v1/memory/rebuild/{character_id}/active"',
            "get(memory::get_active_rebuild_job)",
            '"/api/v1/memory/rebuild/{character_id}/status/{job_id}"',
            "get(memory::get_rebuild_status)",
            '"/api/v1/memory/rebuild/{character_id}/cancel/{job_id}"',
            "post(memory::cancel_rebuild)",
            '"/api/v1/memory/health/{character_id}"',
            "get(memory::get_memory_health)",
            '"/api/v1/memory/audit-log/{character_id}"',
            "get(memory::get_audit_log)",
            '"/api/v1/memory/visibility/{character_id}"',
            "get(memory::get_visibility_config)",
            '"/api/v1/memory/visibility/{character_id}/{table_name}"',
            "patch(memory::update_visibility_config)",
            '"/api/v1/memory/{table_name}/{character_id}/search"',
            "get(memory::search_memory_records)",
            '"/api/v1/memory/{table_name}/{id}"',
            "get(memory::list_memory_records)",
            ".post(memory::create_memory_record)",
            ".patch(memory::update_memory_record)",
            ".delete(memory::delete_memory_record)",
            '"/api/v1/memory/{table_name}/{id}/ai-update"',
            "post(memory::ai_update_memory_record)",
            '.route("/api/v1/media", get(media::list_media_assets))',
            '.route("/api/v1/media/upload", post(media::upload_file))',
            '.route( "/api/v1/media/{media_id}", get(media::serve_media_file).delete(media::delete_media), )',
            '"/api/v1/media/{media_id}"',
            '.route("/api/v1/diary", get(diary::get_diary_by_date))',
            '.route("/api/v1/diary/list", get(diary::list_diary_entries))',
            '.route("/api/v1/diary/dates", get(diary::list_diary_dates))',
            '.route("/api/v1/moments/feed", get(moments::get_moments_feed))',
            '"/api/v1/moments/{moment_id}/like"',
            "post(moments::like_moment)",
            '"/api/v1/moments/{moment_id}/comment"',
            "post(moments::comment_on_moment)",
            '"/api/v1/moments/{moment_id}/interactions"',
            "get(moments::list_interactions)",
            '"/api/v1/admin/system-settings"',
            "get(admin::read_system_settings).patch(admin::update_system_settings)",
            '"/api/v1/admin/stats"',
            "get(admin::read_admin_stats)",
            '"/api/v1/admin/users"',
            "get(admin::read_admin_users).post(admin::create_admin_user)",
            '"/api/v1/admin/users/{user_id}"',
            "get(admin::read_admin_user)",
            "patch(admin::update_admin_user)",
            "delete(admin::delete_admin_user)",
            '"/api/v1/admin/model-presets"',
            "get(admin::read_admin_model_presets).post(admin::create_admin_model_preset)",
            '"/api/v1/admin/model-presets/{preset_id}"',
            "get(admin::read_admin_model_preset)",
            "patch(admin::update_admin_model_preset)",
            "delete(admin::delete_admin_model_preset)",
            '"/api/v1/admin/model-presets/{preset_id}/validate"',
            "post(admin::validate_admin_model_preset)",
            '"/api/v1/admin/model-presets/{preset_id}/decrypt"',
            "post(admin::decrypt_admin_model_preset_key)",
            '"/api/v1/admin/model-task-defaults"',
            "get(admin::read_admin_model_task_defaults)",
            '"/api/v1/admin/model-task-defaults/{task_type}"',
            "get(admin::read_admin_model_task_default).patch(admin::update_admin_model_task_default)",
            '"/api/v1/admin/audit-logs"',
            "get(admin::read_admin_audit_logs)",
            '"/api/v1/admin/error-logs/stats"',
            "get(admin::read_error_log_stats)",
            '"/api/v1/admin/error-logs"',
            "get(admin::read_error_logs).delete(admin::delete_error_logs)",
            '"/api/v1/admin/error-logs/cleanup"',
            "post(admin::cleanup_error_logs)",
            '"/api/v1/admin/error-logs/{error_id}"',
            "get(admin::read_error_log)",
            '.route("/api/v1/data/backup", post(backup::trigger_backup))',
            '.route("/api/v1/data/export", post(backup::trigger_export))',
            '.route("/api/v1/data/restore", post(backup::trigger_restore))',
            '.route("/api/v1/data/backups", get(backup::get_backup_list))',
            '.route("/api/v1/data/jobs/{job_id}", get(backup::get_job_status))',
        )
        and public_mod.count("post(memory::") == 12
        and "post(memory::create_table_scheme)" in public_mod
        and "post(memory::duplicate_table_scheme)" in public_mod
        and "post(memory::generate_table_fill)" in public_mod
        and "post(memory::apply_table_fill)" in public_mod
        and "post(memory::create_table_fill_scheme)" in public_mod
        and "post(memory::duplicate_table_fill_scheme)" in public_mod
        and "post(memory::create_table_fill_scheme_block)" in public_mod
        and "post(memory::reorder_table_fill_scheme_blocks)" in public_mod
        and "post(memory::start_rebuild)" in public_mod
        and "post(memory::cancel_rebuild)" in public_mod
        and "post(memory::create_memory_record)" in public_mod
        and "post(memory::ai_update_memory_record)" in public_mod
        and public_mod.count("patch(memory::") == 5
        and "patch(memory::update_table_scheme)" in public_mod
        and "patch(memory::update_table_fill_scheme)" in public_mod
        and "patch(memory::update_table_fill_scheme_block)" in public_mod
        and "patch(memory::update_visibility_config)" in public_mod
        and "patch(memory::update_memory_record)" in public_mod
        and public_mod.count("delete(memory::") == 5
        and "delete(memory::clear_vectors)" in public_mod
        and "delete(memory::delete_table_scheme)" in public_mod
        and "delete(memory::delete_table_fill_scheme)" in public_mod
        and "delete(memory::delete_table_fill_scheme_block)" in public_mod
        and "delete(memory::delete_memory_record)" in public_mod
        and public_mod.count(".put(memory::") == 1
        and "put(memory::upsert_auto_fill_config)" in public_mod
        and "patch(media::" not in public_mod
        and normalized.count('"/api/v1/media"') == 1
        and normalized.count('"/api/v1/media/upload"') == 1
        and normalized.count('"/api/v1/media/{media_id}"') == 1
        and '.route("/api/v1/media", get(media::list_media_assets))' in normalized
        and '.route("/api/v1/media/upload", post(media::upload_file))' in normalized
        and '.route( "/api/v1/media/{media_id}", get(media::serve_media_file).delete(media::delete_media), )' in normalized
        and public_mod.count("post(diary::") == 1
        and "post(diary::generate_diary)" in public_mod
        and "patch(diary::" not in public_mod
        and "delete(diary::" not in public_mod
        and public_mod.count("post(moments::") == 3
        and "post(moments::generate_moment)" in public_mod
        and "post(moments::like_moment)" in public_mod
        and "post(moments::comment_on_moment)" in public_mod
        and "patch(moments::" not in public_mod
        and "delete(moments::" not in public_mod
        and '"/api/v1/diary/generate"' in public_mod
        and '"/api/v1/moments/generate"' in public_mod
        and '"/api/v1/moments/{moment_id}/comments"' not in public_mod
        and public_mod.count("post(admin::") == 5
        and "post(admin::create_admin_user)" in public_mod
        and "post(admin::create_admin_model_preset)" in public_mod
        and "post(admin::validate_admin_model_preset)" in public_mod
        and "post(admin::decrypt_admin_model_preset_key)" in public_mod
        and "post(admin::cleanup_error_logs)" in public_mod
        and public_mod.count("patch(admin::") == 4
        and "patch(admin::update_admin_user)" in public_mod
        and "patch(admin::update_system_settings)" in public_mod
        and "patch(admin::update_admin_model_preset)" in public_mod
        and "patch(admin::update_admin_model_task_default)" in public_mod
        and public_mod.count("delete(admin::") == 3
        and "delete(admin::delete_admin_user)" in public_mod
        and "delete(admin::delete_admin_model_preset)" in public_mod
        and "delete(admin::delete_error_logs)" in public_mod
        and '"/api/v1/admin/error-logs/cleanup"' in public_mod
        and "post(conversations::create_conversation)" in public_mod
        and "patch(conversations::update_conversation)" in public_mod
        and "delete(conversations::delete_conversation)" in public_mod
        and public_mod.count("post(conversations::") == 2
        and "post(conversations::import_chat_history)" in public_mod
        and public_mod.count("post(structured_messages::") == 3
        and "post(structured_messages::update_branch_head)" in public_mod
        and "post(structured_messages::create_run)" in public_mod
        and "post(structured_messages::delete_messages_from)" in public_mod
        and "put(structured_messages::upsert_message)" in public_mod
        and public_mod.count("patch(structured_messages::") == 1
        and "patch(structured_messages::edit_message)" in public_mod
        and public_mod.count("delete(structured_messages::") == 1
        and "delete(structured_messages::delete_message)" in public_mod
        and '"/api/v1/conversations/{conversation_id}/import"' in public_mod,
        "rust_public_route_sources_keep_restore_and_storage_nonclaims": _has_all(
            rust_public_api_source,
            "trigger_restore",
            "RestoreStartResponseContract",
            "restore_start",
            "token_history_valid_request_reaches_db_pool_boundary",
            "token_summary_valid_request_reaches_db_pool_boundary",
            "pub async fn list_media_assets(",
            "pub async fn lookup_media_asset(",
            "pub async fn upload_file(",
            "parse_public_upload_multipart(request, max_bytes)",
            "read_public_upload_file(multipart, max_bytes, state.max_upload_size_mb)",
            "materialize_media_upload_public_route_prepare",
            "create_media_upload(",
            "upload_file_valid_multipart_reaches_db_pool_boundary_after_rust_prepare",
            "upload_file_rejects_multipart_mime_signature_drift_before_db_pool",
            "storage_path",
            "media_asset_public_handler_prep_keeps_storage_path_out_of_public_shape",
            "media_asset_public_handler_prep_is_read_only_query_shape",
            "media_asset_public_handler_prep_lookup_query_is_read_only_query_shape",
            "FROM media_assets WHERE id = $1 AND user_id = $2",
            "list_media_assets_valid_request_reaches_db_pool_boundary",
            "lookup_media_asset_valid_request_reaches_db_pool_boundary",
            "pub async fn read_system_settings(",
            "pub async fn update_system_settings(",
            "AdminSystemSettingsUpdateRequest",
            "system_settings_query",
            "system_settings_insert_default_query",
            "system_settings_update_registration_query",
            "system_settings_audit_insert_query",
            "admin_system_settings_public_handler_prep_has_default_and_update_queries",
            "read_system_settings_valid_request_reaches_db_pool_boundary",
            "update_system_settings_valid_request_reaches_db_pool_boundary",
            "pub async fn read_admin_stats(",
            "admin_stats_query",
            "admin_stats_public_handler_prep_is_read_only_query_shape",
            "read_admin_stats_valid_request_reaches_db_pool_boundary",
            "pub async fn read_admin_user(",
            "admin_user_detail_query",
            "admin_user_detail_public_handler_prep_is_read_only_query_shape",
            "read_admin_user_valid_request_reaches_db_pool_boundary",
            "pub async fn read_admin_audit_logs(",
            "admin_audit_log_list_query",
            "admin_audit_log_public_handler_prep_is_read_only_query_shape",
            "read_admin_audit_logs_valid_request_reaches_db_pool_boundary",
            "pub async fn read_admin_users(",
            "admin_user_list_query",
            "admin_user_list_public_handler_prep_is_read_only_query_shape",
            "read_admin_users_valid_request_reaches_db_pool_boundary",
            "pub async fn read_admin_model_presets(",
            "pub async fn read_admin_model_preset(",
            "pub async fn create_admin_model_preset(",
            "pub async fn update_admin_model_preset(",
            "pub async fn delete_admin_model_preset(",
            "pub async fn validate_admin_model_preset(",
            "pub async fn decrypt_admin_model_preset_key(",
            "admin_model_preset_list_query",
            "admin_model_preset_create_query",
            "admin_model_preset_update_query",
            "admin_model_preset_delete_query",
            "admin_model_preset_validation_query",
            "admin_model_preset_validation_update_query",
            "admin_model_preset_audit_insert_query",
            "admin_model_preset_public_handler_prep_is_read_only_query_shape",
            "admin_model_preset_write_sidecar_queries_are_bounded",
            "admin_model_preset_write_sidecar_validates_payload_like_python_schema",
            "admin_model_preset_update_plan_records_python_audit_changes",
            "admin_model_preset_audit_details_match_python_service_shape",
            "read_admin_model_presets_valid_request_reaches_db_pool_boundary",
            "read_admin_model_preset_valid_request_reaches_db_pool_boundary",
            "create_admin_model_preset_valid_request_reaches_db_pool_boundary",
            "update_admin_model_preset_valid_request_reaches_db_pool_boundary",
            "delete_admin_model_preset_valid_request_reaches_db_pool_boundary",
            "validate_admin_model_preset_valid_request_reaches_db_pool_boundary",
            "decrypt_admin_model_preset_key_valid_request_reaches_db_pool_boundary",
            "pub async fn read_admin_model_task_defaults(",
            "pub async fn read_admin_model_task_default(",
            "admin_model_task_default_list_query",
            "admin_model_task_default_public_handler_prep_is_read_only_query_shape",
            "read_admin_model_task_defaults_valid_request_reaches_db_pool_boundary",
            "read_admin_model_task_default_valid_request_reaches_db_pool_boundary",
            "pub async fn read_error_log_stats(",
            "error_log_by_level_query",
            "error_log_stats_public_handler_prep_is_read_only_query_shape",
            "read_error_log_stats_valid_request_reaches_db_pool_boundary",
            "pub async fn read_error_log(",
            "error_log_detail_query",
            "error_log_detail_public_handler_prep_is_read_only_query_shape",
            "read_error_log_valid_request_reaches_db_pool_boundary",
            "pub async fn read_error_logs(",
            "pub async fn delete_error_logs(",
            "ErrorLogDeleteRequest",
            "ErrorLogDeleteResponse",
            "error_log_list_query",
            "error_log_delete_before_date_query",
            "error_log_list_public_handler_prep_is_read_only_query_shape",
            "error_log_delete_public_handler_prep_is_bounded_delete_shape",
            "read_error_logs_valid_request_reaches_db_pool_boundary",
            "delete_error_logs_valid_request_reaches_db_pool_boundary",
            "pub async fn list_conversations(",
            "pub async fn get_conversation(",
            "pub async fn list_messages(",
            "pub async fn upsert_message(",
            "pub async fn update_branch_head(",
            "pub async fn create_run(",
            "pub async fn edit_message(",
            "pub async fn delete_message(",
            "pub async fn delete_messages_from(",
            "FROM chat_messages",
            "active_message_id",
            "assistant stream",
            "create_anniversary_valid_request_reaches_db_pool_boundary",
            "update_anniversary_valid_request_reaches_db_pool_boundary",
            "delete_anniversary_valid_request_reaches_db_pool_boundary",
        )
        and "restore_user_task" not in public_mod,
    }


def audit_python_gateway_truth(
    python_main: str,
    nginx_conf: str,
    entrypoint: str,
) -> dict[str, bool]:
    normalized_main = _normalize(python_main)
    normalized_nginx = _normalize(nginx_conf)
    normalized_entrypoint = _normalize(entrypoint)
    return {
        "python_main_keeps_remaining_public_routers_mounted_except_retired_route_families": all(
            retired_router not in normalized_main
            for retired_router in [
                "app.include_router(backup.router)",
                "app.include_router(diary.router)",
                "app.include_router(error_reports.router)",
                "app.include_router(providers.router)",
                "app.include_router(prompts.router)",
                "app.include_router(prompt_schemes.router)",
                "app.include_router(model_presets.router)",
                "app.include_router(model_config.router)",
                "app.include_router(calendar.router)",
                "app.include_router(characters.router)",
                "app.include_router(chat_import.router)",
                "app.include_router(conversations.router)",
                "app.include_router(moments.router)",
                "app.include_router(stickers.router)",
                "app.include_router(memory.router)",
            ]
        )
        and all(
            retired_router not in normalized_main
            for retired_router in [
                " diary,",
                "\n    diary,",
                "from app.routers import diary",
                " error_reports,",
                "\n    error_reports,",
                "from app.routers import error_reports",
                " calendar,",
                "\n    calendar,",
                "from app.routers import calendar",
                " characters,",
                "\n    characters,",
                "from app.routers import characters",
                " chat_import,",
                "\n    chat_import,",
                "from app.routers import chat_import",
                " conversations,",
                "\n    conversations,",
                "from app.routers import conversations",
                " moments,",
                "\n    moments,",
                "from app.routers import moments",
                " stickers,",
                "\n    stickers,",
                "from app.routers import stickers",
                " media,",
                "\n    media,",
                "from app.routers import media",
                " memory,",
                "\n    memory,",
                "from app.routers import memory",
                " backup,",
                "\n    backup,",
                "from app.routers import backup",
            ]
        ),
        "gateway_routes_broad_public_api_through_default_upstream_and_keeps_known_exceptions": _has_all(
            normalized_nginx,
            "location /api/ {",
            "proxy_pass http://${DEFAULT_API_UPSTREAM};",
            "location ^~ /api/v1/auth/ {",
            "proxy_pass http://${AUTH_API_UPSTREAM};",
            "location = /api/v1/data/backup {",
            "location = /api/v1/data/restore {",
            "location = /api/v1/data/export {",
            "location = /api/v1/data/backups {",
            "location = /api/v1/data/exports {",
            "location = /api/v1/error-reports {",
            "proxy_pass http://${ERROR_REPORTS_API_UPSTREAM};",
            "location ^~ /api/v1/usage/tokens/ {",
            "proxy_pass http://${TOKEN_USAGE_API_UPSTREAM};",
            "location ^~ /api/v1/user-profiles {",
            "location = /api/v1/media {",
            "location = /api/v1/admin/system-settings {",
            "location = /api/v1/admin/stats {",
            "location = /api/v1/admin/users {",
            "location ~ \"^/api/v1/admin/users/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location = /api/v1/admin/model-presets {",
            "location ~ \"^/api/v1/admin/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location = /api/v1/admin/model-task-defaults {",
            "location ~ \"^/api/v1/admin/model-task-defaults/(main_chat|embedding|memory_query|memory_rerank|image_generation|vision|table_fill)$\" {",
            "location = /api/v1/admin/audit-logs {",
            "location = /api/v1/admin/error-logs/stats {",
            "location = /api/v1/admin/error-logs {",
            "location ~ \"^/api/v1/admin/error-logs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location = /api/v1/prompts/variables {",
            "location = /api/v1/model-presets {",
            "location ~ \"^/api/v1/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location = /api/v1/settings/models {",
            "location ~ \"^/api/v1/settings/models/(main_chat|embedding|memory_query|memory_rerank|image_generation|vision|table_fill)$\" {",
            "if ($request_method !~ ^(GET|OPTIONS)$) {",
            "error_page 418 = @default_api_upstream;",
            "location @default_api_upstream {",
            "location ~ \"^/api/v1/characters/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/memory-toggles$\" {",
            "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location = /api/v1/conversations {",
            "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/messages$\" {",
            "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/messages/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/branches/head$\" {",
            "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/runs$\" {",
            "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/messages/delete-from$\" {",
            "location = /api/v1/diary {",
            "location = /api/v1/diary/list {",
            "location = /api/v1/diary/dates {",
            "location = /api/v1/moments/feed {",
            "location ~ \"^/api/v1/moments/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/like$\" {",
            "location ~ \"^/api/v1/moments/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/comment$\" {",
            "location ~ \"^/api/v1/moments/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/interactions$\" {",
            "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries$\" {",
            "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        ),
        "entrypoint_defaults_default_public_api_to_rust": _has_all(
            normalized_entrypoint,
            'default_api_upstream="127.0.0.1:${RUST_API_PORT:-8080}"',
            'default_api_upstream="blackbox-rust-api:${RUST_API_PORT:-8080}"',
            'export DEFAULT_API_UPSTREAM="${DEFAULT_API_UPSTREAM:-$default_api_upstream}"',
            'export RUST_API_UPSTREAM="${RUST_API_UPSTREAM:-$rust_api_upstream}"',
            'export AUTH_API_UPSTREAM="${AUTH_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export TOKEN_USAGE_API_UPSTREAM="${TOKEN_USAGE_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export BACKUP_READ_API_UPSTREAM="${BACKUP_READ_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export ERROR_REPORTS_API_UPSTREAM="${ERROR_REPORTS_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
        ),
    }


def audit_manifest_and_broad_api(
    manifest: str,
    broad_public_api_audit: str,
) -> dict[str, bool]:
    rows = _table_rows(manifest, "## Domain manifest v0")
    normalized_manifest = _normalize(manifest)
    normalized_broad_audit = _normalize(broad_public_api_audit)
    return {
        "manifest_names_current_hybrid_and_python_families": _has_all(
            normalized_manifest,
            "/api/v1/auth` auth/session",
            "backup public-read/download/status GET family",
            "export trigger + download",
            "backup trigger (`POST /backup`)",
            "restore trigger (`POST /restore`)",
            "`/api/v1/data` import trigger",
            "restore/import runtime closeout residuals",
            "/api/v1/error-reports` frontend error report create",
            "ERROR_REPORTS_API_UPSTREAM",
            "/api/v1/usage/tokens` token usage read + manual aggregate API",
            "TOKEN_USAGE_API_UPSTREAM",
            "/api/v1/user-profiles` user profile CRUD/default",
            "/api/v1/characters` memory-toggle writes",
            "/api/v1/calendar` anniversary write routes",
            "/api/v1/media` media/image pipeline",
            "/api/v1/moments` social moments API + tasks",
            "/api/v1/diary` diary API + tasks",
            "/api/v1/admin*` admin read/user-write surfaces + system-settings PATCH + admin model-preset CRUD/validation/decrypt + error-log delete + cleanup trigger + task-default assignment exceptions + maintenance cleanup runtime",
            "POST/OPTIONS /api/v1/admin/error-logs/cleanup",
            "/api/v1/calendar` month/festival reads",
            "/api/v1/stickers` route-family",
            "/api/v1/characters` list/detail + exact DELETE + create/update writes except memory toggles",
        )
        and any(
            "/api/v1/conversations" in row["Route prefix / domain"]
            and row["Traffic owner"]
            == "Rust-owned route-family (gateway exact/regex GET/POST/PATCH/DELETE/OPTIONS → Rust; no mounted Python conversation/chat-import rollback target)"
            and row["DB write owner"].startswith(
                "Rust public conversation/chat-import handlers own conversation create/update/delete row writes, conversation-delete cleanup parity, branch-switch, message edit/delete/delete-from cleanup parity, chat import parser/merge writes, streaming message send/regeneration SSE, token usage events, and writeback enqueue where applicable; Python conversations/chat_import routers not mounted"
            )
            and row["Rollback target"] == "n/a"
            and "no mounted Python conversation/chat-import rollback target" in row["Evidence"]
            for row in rows
        )
        and any(
            "/api/v1/memory" in row["Route prefix / domain"]
            and row["Traffic owner"]
            == "Rust-owned route-family (gateway exact/regex memory exceptions → Rust; no mounted Python memory rollback target)"
            and row["DB write owner"].startswith(
                "Rust public memory handlers own exact `DELETE /api/v1/memory/vectors/{character_id}`"
            )
            and row["Rollback target"] == "n/a"
            and "no mounted Python memory rollback target" in row["Evidence"]
            for row in rows
        )
        and any(
            "/api/v1/media" in row["Route prefix / domain"]
            and row["Storage / artifact owner"].startswith(
                "Rust route-scoped user media"
            )
            for row in rows
        )
        and any(
            "/api/v1/error-reports" in row["Route prefix / domain"]
            and row["Traffic owner"]
            == "Rust-owned route-family (gateway exact-match → Rust; no Python error-report rollback target)"
            and row["DB write owner"]
            == "Rust public error-report create handler; Python error-report router not mounted"
            and row["Job emitter owner"]
            == "Rust maintenance-worker cleanup runtime is separate from frontend create"
            and row["Scheduler owner"] == "n/a; no scheduler transfer for maintenance cleanup"
            and row["Rollback target"] == "n/a"
            and "intentionally does not import or include `error_reports.router`"
            in row["Evidence"]
            and "No Python error-report rollback target" in row["Evidence"]
            for row in rows
        )
        and any(
            "/api/v1/admin*" in row["Route prefix / domain"]
            and row["Traffic owner"] == "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; no mounted Python admin rollback target)"
            and row["DB write owner"].startswith("Rust for admin reads, admin user create/update/delete, system-settings PATCH, admin model-preset create/update/delete/validation/decrypt")
            and row["Job emitter owner"]
            == "Rust for error-log cleanup trigger enqueue and maintenance-worker runtime execution (BLACKBOX_RUST_ROLE=maintenance-worker); Python cleanup_error_logs_task compatibility/reference fallback only, not a mounted admin rollback route target"
            and row["Rollback target"] == "n/a"
            for row in rows
        ),
        "broad_public_api_audit_exports_rust_default_truth": _has_all(
            normalized_broad_audit,
            "HYBRID_PUBLIC_ROUTE_EXCEPTIONS",
            "REMAINING_PUBLIC_PYTHON_ROUTE_FAMILIES",
            "phase_f_broad_cutover_ready",
            "leader_only_f3_cutover_allowed_now",
            "DEFAULT_API_UPSTREAM now defaults to Rust",
            "default public `/api` gateway surface now lands on Rust via DEFAULT_API_UPSTREAM",
            "explicit DEFAULT_API_UPSTREAM override remains the rollback knob",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_public_route_family_matrix_truth": _has_all(
            execution_addendum,
            "G048 public route-family matrix truth",
            "`public_route_family_contracts.rs`",
            "`public_route_family_migration_contracts.json`",
            "`audit_backend_rust_public_route_family_matrix_truth.py`",
            "public route-family migration matrix executable after broad public `/api` default cutover",
            "broad public `/api` now lands on Rust through `DEFAULT_API_UPSTREAM`",
            "route-family exact/regex exceptions remain executable beneath the Rust default",
            "auth, exact error-report create, token usage read/manual aggregate, user profile CRUD/default, provider/model/prompt/settings, characters, calendar anniversary writes, calendar month/festival GET/OPTIONS reads, admin, media metadata-list/upload/file-serving/delete, moments/diary public HTTP, and public `/api/v1/data` read/status/download plus exact backup/export/restore/import ingress route families are Rust-owned without mounted Python rollback targets",
            "all public `/api/v1/data` ingress routes now use exact Rust gateway routes with no mounted Python `/api/v1/data` public ingress rollback target",
            "restore/import runtime closeout beyond those routes, scheduler/runtime, storage/artifact handoff, approval/review closure, and Python retirement remain nonclaims",
            "provider/model/prompt/settings residual write routes, media generated-image runtime/auto-tag/Vision and broad storage/artifact ownership, auto_fill_if_due plus table_fill-all worker runtime execution/writeback finalize/result shaping outside the memory vector/table-scheme/table-fill-generate-apply/table-fill-scheme/auto-config/rebuild-control-plane/writeback-status-polling/writeback-progress-sse/record exceptions, and admin scheduler plus non-maintenance worker/runtime transfer remain blocked while maintenance cleanup is Rust-owned via BLACKBOX_RUST_ROLE=maintenance-worker; sticker CRUD/search/match plus POST/OPTIONS auto-tag are Rust-owned with no mounted Python sticker rollback target",
            "moments/diary public HTTP route-family is Rust-owned with no mounted Python diary/moments rollback target while cron generation, TaskIQ worker execution, and moments AI-reply worker ownership remain Python-owned residuals",
            "characters route-family Python rollback dependency is retired",
            "Conversation/chat-import route-family Python rollback dependency is retired",
            "no mounted Python conversation/chat-import rollback target remains",
            "gateway-routed Rust GET/POST/OPTIONS conversation list/create, GET/PATCH/DELETE/OPTIONS detail/update/delete, GET/POST/OPTIONS messages, GET/OPTIONS branches, POST/OPTIONS branch-switch, PATCH/DELETE/OPTIONS message edit/delete, POST/OPTIONS message send/regenerate, POST/OPTIONS delete-from, and POST/OPTIONS chat-import handlers",
            "auto_fill_if_due plus table_fill-all worker runtime execution/writeback finalize/result shaping outside the memory vector/table-scheme/table-fill-generate-apply/table-fill-scheme/auto-config/rebuild-control-plane/writeback-status-polling/writeback-progress-sse/record exceptions, media generated-image runtime/auto-tag/Vision and broad storage/artifact ownership, moments/diary scheduler/runtime ownership, remaining simple CRUD, and admin scheduler plus non-maintenance worker/runtime transfer remain blocked while maintenance cleanup is Rust-owned via BLACKBOX_RUST_ROLE=maintenance-worker; sticker CRUD/search/match plus POST/OPTIONS auto-tag are Rust-owned with no mounted Python sticker rollback target",
            "memory GET/OPTIONS reads plus exact vector-clear DELETE, table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes, auto-fill config GET/PUT, memory rebuild estimate/start/active/status/cancel control-plane, writeback status polling and writeback-progress SSE routes, health/audit/visibility support routes, and memory record CRUD/search/AI-update are now gateway-routed to Rust for vector list/page/detail, table-scheme list/create/update/delete/duplicate/default materialization, table-fill scheme list/create/update/delete/duplicate plus block create/update/delete/reorder for custom schemes, memory rebuild control-plane, memory record CRUD/search/AI-update, and vector clear",
            "media now has gateway-routed Rust GET/OPTIONS /api/v1/media metadata-list, POST/OPTIONS /api/v1/media/upload multipart upload, and UUID GET/DELETE/OPTIONS /api/v1/media/{media_id} file-serving/delete exceptions",
            "Rust route-scoped user upload/delete writes file and MediaAsset rows while generated-image runtime, media auto-tag/Vision side effects, broad storage/artifact handoff, and broad /api remain outside this slice",
            "rust/crates/api-shell/src/public_api/media.rs",
            "rust/crates/api-shell/src/public_api/mod.rs",
            "moments/diary now have direct Rust public HTTP route registration in",
            "rust/crates/api-shell/src/public_api/diary.rs",
            "rust/crates/api-shell/src/public_api/moments.rs",
            "admin GET/POST/PATCH/DELETE/OPTIONS user read/write plus system-settings PATCH, admin model-preset CRUD/validate/decrypt, DELETE `/api/v1/admin/error-logs`, cleanup trigger POST, plus GET/OPTIONS reads and PATCH `/api/v1/admin/model-task-defaults/{task_type}` are now Rust-owned with no mounted Python admin rollback target for",
            "system-settings, stats, users list/detail, model-preset list/create/detail/update/delete/validate/decrypt, model-task-default list/detail/assignment, audit-log list, and error-log stats/list/delete/cleanup-trigger/detail",
            "rust/crates/api-shell/src/public_api/admin.rs",
            "rust/crates/api-shell/src/public_api/mod.rs",
        ),
        "keeps_public_route_family_matrix_nonclaims_explicit": _has_all(
            normalized,
            "public route-family matrix truth audit is **not** restore/import runtime closeout",
            "**not** route-family owner transfer",
            "**not** storage/artifact ownership handoff",
            "**not** runtime/scheduler handoff",
            "**not** approval/review closure",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Public route-family matrix truth audit")
    return {
        "indexes_public_route_family_matrix_truth_command": _has_all(
            _normalize(section),
            "python3 scripts/audit_backend_rust_public_route_family_matrix_truth.py --artifacts-dir .omx/artifacts/public-route-family-matrix-truth-audit",
            "public_route_family_contracts.rs",
            "public_route_family_migration_contracts.json",
            "backend/app/main.py",
            "nginx.conf",
            "docker-entrypoint.sh",
            "route-owner-manifest-v0.md",
            "audit_backend_rust_broad_public_api_blocker_truth.py",
            "public route-family matrix after broad public `/api` Rust default cutover",
            "broad public `/api` now lands on Rust through `DEFAULT_API_UPSTREAM`",
            "route-family exact/regex exceptions remain executable beneath the Rust default",
            "Rust-owned no-rollback route families: auth, exact error-report create, token usage public read/manual aggregate, user profile CRUD/default, provider/model/prompt/settings, admin, moments/diary public HTTP, and calendar month/festival GET/OPTIONS plus anniversary writes",
            "Rust-owned no-rollback route families also include character memory-toggle writes and character list/detail GET/POST/PATCH/DELETE plus exact DELETE/create/update",
            "memory public route-family is Rust-owned with no mounted Python memory rollback target; public `/api/v1/data` read/status/download plus exact backup/export/restore/import ingress routes are Rust-owned with no mounted Python `/api/v1/data` public ingress rollback target; media metadata-list/upload/file-serving/delete, moments/diary public HTTP reads/manual generation/like/comment writes, sticker CRUD/search/match plus POST/OPTIONS auto-tag, admin GET/POST/PATCH/DELETE/OPTIONS user read/write plus system-settings PATCH, admin model-preset CRUD/validate/decrypt, error-log DELETE, cleanup trigger POST, and task-default assignment PATCH are Rust-owned with no mounted Python media/diary/moments/sticker/admin rollback target",
            "conversation list/create GET/POST/OPTIONS, detail/update/delete GET/PATCH/DELETE/OPTIONS, messages/branches GET/OPTIONS, branch-switch POST/OPTIONS, message PATCH/DELETE/OPTIONS, delete-from POST/OPTIONS, and chat-import POST/OPTIONS exceptions are gateway-routed to Rust",
            "default public `/api` gateway traffic lands on Rust via DEFAULT_API_UPSTREAM",
            "message send/regenerate SSE is gateway-routed to Rust-owned",
            "media metadata-list/upload/file-serving/delete gateway exceptions",
            "rust/crates/api-shell/src/public_api/media.rs",
            "rust/crates/api-shell/src/public_api/mod.rs",
            "moments/diary public HTTP route-family is Rust-owned with no mounted Python diary/moments rollback target",
            "rust/crates/api-shell/src/public_api/diary.rs",
            "rust/crates/api-shell/src/public_api/moments.rs",
            "admin GET/POST/PATCH/DELETE/OPTIONS user read/write plus system-settings PATCH, admin model-preset CRUD/validate/decrypt, DELETE `/api/v1/admin/error-logs`, cleanup trigger POST, plus GET/OPTIONS reads and PATCH `/api/v1/admin/model-task-defaults/{task_type}` are now Rust-owned with no mounted Python admin rollback target for",
            "system-settings, stats, users list/detail, model-preset list/create/detail/update/delete/validate/decrypt, model-task-default list/detail/assignment, audit-log list, and error-log stats/list/delete/cleanup-trigger/detail",
            "rust/crates/api-shell/src/public_api/admin.rs",
            "rust/crates/api-shell/src/public_api/mod.rs",
        ),
        "keeps_public_route_family_matrix_verification_nonclaims_explicit": _has_all(
            section,
            "does **not** prove restore/import runtime closeout",
            "does **not** prove route-family owner transfer",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove runtime/scheduler handoff",
            "does **not** prove approval/review closure",
            "does **not** prove Python retirement",
        ),
    }


def _ready(results: dict[str, bool]) -> bool:
    return all(results.values())


def _route_family_transfer_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def route_family_owner_transfer_summary_gates(
    route_family_owner_transfer_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not route_family_owner_transfer_summary:
        return {
            "route_family_owner_transfer_current_ready": False,
            "all_route_families_transfer_ready": False,
            "route_family_dependency_chain_ready": False,
            "route_family_rollback_ready": False,
            "route_family_nonclaims_preserved": False,
        }

    route_families = route_family_owner_transfer_summary.get("route_families")
    if not isinstance(route_families, dict):
        route_families = route_family_owner_transfer_summary.get("families")
    if not isinstance(route_families, dict):
        route_families = {}
    all_families_ready = all(
        _route_family_transfer_ready(route_families.get(route_family))
        for route_family in EXPECTED_ROUTE_FAMILIES
    )

    stop_line = route_family_owner_transfer_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    rollback_ready = stop_line.get("route_family_rollback_drill_ready") is True
    dependency_ready = (
        stop_line.get("route_family_owner_transfer_ready") is True
        and stop_line.get("public_route_family_matrix_ready") is True
        and stop_line.get("route_owner_manifest_approval_ready") is True
        and stop_line.get("runtime_scheduler_handoff_ready") is True
        and stop_line.get("storage_artifact_handoff_ready") is True
        and stop_line.get("shadow_review_approval_ready") is True
        and rollback_ready
    )

    non_claims = " ".join(route_family_owner_transfer_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove broad public /api cutover." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        all_families_ready
        and dependency_ready
        and rollback_ready
        and nonclaims_preserved
    )

    return {
        "route_family_owner_transfer_current_ready": current_ready,
        "all_route_families_transfer_ready": all_families_ready,
        "route_family_dependency_chain_ready": dependency_ready,
        "route_family_rollback_ready": rollback_ready,
        "route_family_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    public_route_family_contracts_rs: str,
    public_route_family_fixture: str,
    app_rs: str,
    lib_rs: str,
    rust_public_api_mod: str,
    rust_public_auth: str,
    rust_public_backup: str,
    rust_public_error_reports: str,
    rust_public_token_usage: str,
    rust_public_user_profiles: str,
    rust_public_media: str,
    rust_public_diary: str,
    rust_public_moments: str,
    rust_public_admin: str,
    rust_public_conversations: str,
    rust_public_calendar: str,
    python_main: str,
    nginx_conf: str,
    entrypoint: str,
    route_owner_manifest: str,
    broad_public_api_audit: str,
    backend_rust_readme: str,
    verification_evidence: str,
    route_family_owner_transfer_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    contract_audit = audit_contract_catalog(
        public_route_family_contracts_rs,
        public_route_family_fixture,
    )
    rust_parity_audit = audit_rust_parity_surface(app_rs, lib_rs)
    rust_public_routes_audit = audit_rust_public_routes(
        rust_public_api_mod,
        rust_public_auth,
        rust_public_backup,
        rust_public_error_reports,
        rust_public_token_usage,
        rust_public_user_profiles,
        rust_public_media,
        rust_public_diary,
        rust_public_moments,
        rust_public_admin,
        rust_public_conversations,
        rust_public_calendar,
    )
    python_gateway_audit = audit_python_gateway_truth(
        python_main,
        nginx_conf,
        entrypoint,
    )
    manifest_broad_audit = audit_manifest_and_broad_api(
        route_owner_manifest,
        broad_public_api_audit,
    )
    readme_audit = audit_readme(backend_rust_readme)
    verification_audit = audit_verification_evidence(verification_evidence)
    route_family_owner_transfer_current = route_family_owner_transfer_summary_gates(
        route_family_owner_transfer_summary
    )

    stop_line = {
        "public_route_family_contract_catalog_ready": _ready(contract_audit),
        "rust_parity_surface_ready": _ready(rust_parity_audit),
        "rust_public_routes_ready": _ready(rust_public_routes_audit),
        "python_gateway_truth_ready": _ready(python_gateway_audit),
        "manifest_and_broad_api_truth_ready": _ready(manifest_broad_audit),
        "readme_ready": _ready(readme_audit),
        "verification_evidence_ready": _ready(verification_audit),
    }
    stop_line["public_route_family_matrix_truth_ready"] = all(stop_line.values())

    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "files": {
            "public_route_family_contracts_rs": display_path(
                PUBLIC_ROUTE_FAMILY_CONTRACTS_RS
            ),
            "public_route_family_fixture": display_path(PUBLIC_ROUTE_FAMILY_FIXTURE),
            "app_rs": display_path(APP_RS),
            "lib_rs": display_path(LIB_RS),
            "rust_public_api_mod": display_path(RUST_PUBLIC_API_MOD),
            "rust_public_auth": display_path(RUST_PUBLIC_AUTH),
            "rust_public_backup": display_path(RUST_PUBLIC_BACKUP),
            "rust_public_error_reports": display_path(RUST_PUBLIC_ERROR_REPORTS),
            "rust_public_token_usage": display_path(RUST_PUBLIC_TOKEN_USAGE),
            "rust_public_user_profiles": display_path(RUST_PUBLIC_USER_PROFILES),
            "rust_public_media": display_path(RUST_PUBLIC_MEDIA),
            "rust_public_diary": display_path(RUST_PUBLIC_DIARY),
            "rust_public_moments": display_path(RUST_PUBLIC_MOMENTS),
            "rust_public_admin": display_path(RUST_PUBLIC_ADMIN),
            "rust_public_conversations": display_path(RUST_PUBLIC_CONVERSATIONS),
            "rust_public_calendar": display_path(RUST_PUBLIC_CALENDAR),
            "python_main": display_path(PYTHON_MAIN),
            "nginx_conf": display_path(NGINX_CONF),
            "entrypoint": display_path(DOCKER_ENTRYPOINT),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "broad_public_api_audit": display_path(BROAD_PUBLIC_API_AUDIT),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "route_family_owner_transfer_current_summary": display_path(
                ROUTE_FAMILY_OWNER_TRANSFER_CURRENT_SUMMARY
            ),
        },
        "details": {
            "public_route_family_contract_catalog": contract_audit,
            "rust_parity_surface": rust_parity_audit,
            "rust_public_routes": rust_public_routes_audit,
            "python_gateway_truth": python_gateway_audit,
            "manifest_and_broad_api_truth": manifest_broad_audit,
            "readme": readme_audit,
            "verification_evidence": verification_audit,
            "route_family_owner_transfer_current": route_family_owner_transfer_current,
        },
        "route_family_owner_transfer_current": route_family_owner_transfer_current,
        "stop_line": stop_line,
        "conclusion": (
            "Public route-family migration matrix truth is explicit and "
            "executable after broad /api Rust-default cutover: broad location "
            "/api/ still uses DEFAULT_API_UPSTREAM, DEFAULT_API_UPSTREAM now "
            "defaults to Rust, and explicit DEFAULT_API_UPSTREAM override remains "
            "the rollback knob. Route-family exact/regex exceptions remain "
            "executable beneath that Rust default for auth, exact error-report create, token usage public read/manual aggregate, user profile CRUD/default, and provider/model/prompt/settings Rust-owned route families without mounted Python rollback targets, "
            "media metadata-list/upload/file-serving/delete, provider credential list/detail/create/delete/official-validation, prompt variables plus prompt template/block/scheme method-gated exceptions and render-preview POST/OPTIONS, model-preset/settings-model GET/POST/PATCH/DELETE/OPTIONS plus model-preset validation POST and settings assignment PATCH, character memory-toggle writes and character list/detail GET/POST/PATCH/DELETE plus exact DELETE/create/update as Rust-owned no-mounted-rollback route-family rows, calendar anniversary writes, calendar month/festival GET/OPTIONS reads, admin GET/OPTIONS reads plus system-settings PATCH, admin model-preset CRUD/validate/decrypt, error-log DELETE, cleanup trigger POST, task-default assignment PATCH, memory GET/OPTIONS reads plus exact vector-clear DELETE, table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes, auto-fill config GET/PUT, memory rebuild estimate/start/active/status/cancel control-plane, writeback status polling and writeback-progress SSE routes, health/audit/visibility support routes, and memory record CRUD/search/AI-update, sticker CRUD/search/match plus POST/OPTIONS auto-tag, conversation list/create GET/POST/OPTIONS, detail/update/delete GET/PATCH/DELETE/OPTIONS, messages GET/POST/OPTIONS, branches GET/OPTIONS, branch-switch POST/OPTIONS, message PATCH/DELETE/OPTIONS, message send/regenerate SSE POST/OPTIONS, delete-from POST/OPTIONS, and chat-import POST/OPTIONS exceptions, and narrow /api/v1/data exceptions; generated-image media runtime, broad storage/artifact ownership, table_fill/all runtime, and remaining validation/write public route families still do not move, and "
            "this does not authorize restore/import runtime closeout, "
            "storage/artifact handoff, runtime/scheduler handoff, "
            "approval/review closure, Phase 5 decommission, or Python retirement."
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Audit backend-rust public route-family migration matrix truth after "
            "the broad /api default cutover, without claiming runtime/storage "
            "handoff or Python retirement."
        )
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=None,
        help="Directory for JSON evidence output. Defaults under .omx/artifacts/.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    summary = build_summary(
        public_route_family_contracts_rs=_read(PUBLIC_ROUTE_FAMILY_CONTRACTS_RS),
        public_route_family_fixture=_read(PUBLIC_ROUTE_FAMILY_FIXTURE),
        app_rs=_read(APP_RS),
        lib_rs=_read(LIB_RS),
        rust_public_api_mod=_read(RUST_PUBLIC_API_MOD),
        rust_public_auth=_read(RUST_PUBLIC_AUTH),
        rust_public_backup=_read(RUST_PUBLIC_BACKUP),
        rust_public_error_reports=_read(RUST_PUBLIC_ERROR_REPORTS),
        rust_public_token_usage=_read(RUST_PUBLIC_TOKEN_USAGE),
        rust_public_user_profiles=_read(RUST_PUBLIC_USER_PROFILES),
        rust_public_media=_read(RUST_PUBLIC_MEDIA),
        rust_public_diary=_read(RUST_PUBLIC_DIARY),
        rust_public_moments=_read(RUST_PUBLIC_MOMENTS),
        rust_public_admin=_read(RUST_PUBLIC_ADMIN),
        rust_public_conversations=(
            _read(RUST_PUBLIC_CONVERSATIONS)
            + "\n"
            + _read(RUST_PUBLIC_STRUCTURED_MESSAGES)
        ),
        rust_public_calendar=_read(RUST_PUBLIC_CALENDAR),
        python_main=_read(PYTHON_MAIN),
        nginx_conf=_read(NGINX_CONF),
        entrypoint=_read(DOCKER_ENTRYPOINT),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        broad_public_api_audit=_read(BROAD_PUBLIC_API_AUDIT),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        route_family_owner_transfer_summary=_read_json_if_exists(
            ROUTE_FAMILY_OWNER_TRANSFER_CURRENT_SUMMARY
        ),
    )
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    (artifact_dir / "public-route-family-matrix-truth-summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if summary["stop_line"]["public_route_family_matrix_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
