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
    "/api/v1/data restore/import writes except trigger",
    "/api/v1/conversations + chat import",
    "/api/v1/characters memory-toggle writes",
    "/api/v1/characters list/detail + exact DELETE",
    "/api/v1/characters create/update residual except memory toggles",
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
    hybrid_families = {
        "/api/v1/auth",
        "/api/v1/error-reports",
        "/api/v1/data backup public-read GET family",
        "/api/v1/data export trigger + download",
        "/api/v1/data backup trigger",
        "/api/v1/data restore trigger",
        "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models",
        "/api/v1/usage/tokens",
        "/api/v1/user-profiles",
        "/api/v1/media",
        "/api/v1/moments + /api/v1/diary",
        "/api/v1/characters memory-toggle writes",
        "/api/v1/characters list/detail + exact DELETE",
        "/api/v1/calendar anniversary writes",
        "/api/v1/calendar month/festival reads",
        "/api/v1/stickers",
        "/api/v1/conversations + chat import",
        "/api/v1/memory",
        "/api/v1/admin*",
    }
    hybrid_rows = [
        by_family[family]
        for family in EXPECTED_ROUTE_FAMILIES
        if family in hybrid_families
    ]
    remaining_rows = [
        by_family[family]
        for family in EXPECTED_ROUTE_FAMILIES
        if family not in hybrid_families
    ]
    restore_trigger = by_family["/api/v1/data restore trigger"]
    restore_import = by_family["/api/v1/data restore/import writes except trigger"]
    character_memory_toggle = by_family["/api/v1/characters memory-toggle writes"]
    character_read = by_family["/api/v1/characters list/detail + exact DELETE"]
    character_remaining = by_family["/api/v1/characters create/update residual except memory toggles"]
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
            row["traffic_owner"].startswith("hybrid")
            and row["rollback_target"].startswith("Python")
            and row["storage_artifact_owner"] in {"Python", "n/a"}
            and row["cutover_ready"] is False
            and "broad /api" in row["stop_line"]
            for row in hybrid_rows
        ),
        "remaining_public_families_stay_python_owned": all(
            row["traffic_owner"] == "Python"
            and row["rollback_target"] == "Python"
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
            "Restore/import writes are not migrated just because the exact restore trigger can land on Rust.",
        ),
        "blocked_dependency_rows_are_explicit": _has_all(
            json.dumps(
                [
                    character_memory_toggle,
                    character_read,
                    character_remaining,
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
            "memory-toggle write exception only",
            "gateway-routed Rust GET/OPTIONS list/detail exceptions",
            "exact DELETE is gateway-routed",
            "character create/update writes",
            "only exact character DELETE is Rust-owned among character writes",
            "table_fill/all",
            "gateway-routed Rust GET/OPTIONS vector list/page/detail, existing table-scheme list, existing table-fill scheme list handlers, and exact Rust DELETE",
            "memory GET/OPTIONS gateway exceptions",
            "memory CRUD/table-scheme/table-fill/rebuild/status/runtime routes remain Python",
            "public HTTPS-only custom base_url validation",
            "prompt variables catalog, prompt template/scheme GET/OPTIONS reads with default scaffolding auto-create/self-heal side effects, provider credential list/detail/create/delete/official-validation, model-preset validation POST, and model-preset/settings-model GET/OPTIONS plus settings assignment PATCH hybrid exceptions",
            "GET/POST/OPTIONS /api/v1/providers/credentials, GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}, POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate, GET/OPTIONS /api/v1/prompts/variables",
            "model-preset CRUD write gateway ownership",
            "GET/OPTIONS /api/v1/prompts/variables",
            "render-preview POST sidecar",
            "provider credential list/detail/create/delete/official-validation",
            "prompt template/block/scheme write sidecars",
            "settings assignment PATCH gateway exception",
            "production preview/token owner",
            "prompt-scheme write ownership remain Python",
            "model-preset CRUD write gateway ownership",
            "not broad /api cutover",
            "metadata-list hybrid exception",
            "GET/OPTIONS /api/v1/media -> RUST_API_UPSTREAM exact-match",
            "Rust sidecar upload and file-serving registrations are live with residual delete guard",
            "upload/delete remain Python-owned at the gateway boundary",
            "gateway-routed Rust GET/OPTIONS /api/v1/diary, /api/v1/diary/list, /api/v1/diary/dates, /api/v1/moments/feed, and /api/v1/moments/{moment_id}/interactions read handlers",
            "diary generation, moments like/comment/generate, cron/scheduler remain Python",
            "Rust scheduler/cron duplicate-suppression proof",
            "gateway-routed Rust GET/PATCH/OPTIONS system-settings plus GET/DELETE/OPTIONS error-log list plus POST/OPTIONS cleanup trigger, GET/OPTIONS admin read exceptions, and task-default assignment PATCH",
            "broad admin audit-write transfer",
            "error-log cleanup worker/runtime",
            "gateway-routed Rust GET/OPTIONS conversation list/detail/messages/branches read exceptions",
            "internal non-mutating conversation CREATE/DELETE/UPDATE/BRANCH-SWITCH/MESSAGE-DELETE/MESSAGE-BATCH-DELETE/MESSAGE-EDIT/MESSAGE-SEND/CHAT-IMPORT-PREFLIGHT/MESSAGE-REGENERATE preflights",
            "chat import, SSE, message send/write/regeneration, branch-switch mutation, cleanup, and conversation writes remain Python",
            "admin writes",
            "cleanup worker/runtime remain Python-owned",
            "anniversary write exception only",
            "calendar month/festival GET/OPTIONS -> Rust",
            "festival parity and anniversary merge read helper",
            "sticker CRUD/search/match exact/regex exceptions -> Rust",
            "/api/v1/stickers/auto-tag remains Python-owned",
            "MediaAsset storage/artifact ownership transfer",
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
            '.route("/api/v1/characters", get(characters::list_characters))',
            '"/api/v1/characters/{character_id}"',
            "get(characters::get_character)",
            '"/api/v1/characters/{character_id}/memory-toggles"',
            "patch(characters::update_memory_toggles)",
            '"/api/v1/conversations"',
            "get(conversations::list_conversations)",
            '"/api/v1/conversations/{conversation_id}"',
            "get(conversations::get_conversation)",
            '"/api/v1/conversations/{conversation_id}/messages"',
            "get(conversations::list_messages)",
            '"/api/v1/conversations/{conversation_id}/branches"',
            "get(conversations::list_branches)",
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
            "get(memory::list_table_schemes)",
            '"/api/v1/memory/table-fill/schemes"',
            "get(memory::list_table_fill_schemes)",
            '.route("/api/v1/media", get(media::list_media_assets))',
            '.route("/api/v1/media/upload", post(media::upload_file))',
            '.route( "/api/v1/media/{media_id}", get(media::serve_media_file).delete(media::delete_ownership_guard), )',
            '"/api/v1/media/{media_id}"',
            '.route("/api/v1/diary", get(diary::get_diary_by_date))',
            '.route("/api/v1/diary/list", get(diary::list_diary_entries))',
            '.route("/api/v1/diary/dates", get(diary::list_diary_dates))',
            '.route("/api/v1/moments/feed", get(moments::get_moments_feed))',
            '"/api/v1/moments/{moment_id}/interactions"',
            "get(moments::list_interactions)",
            '"/api/v1/admin/system-settings"',
            "get(admin::read_system_settings).patch(admin::update_system_settings)",
            '"/api/v1/admin/stats"',
            "get(admin::read_admin_stats)",
            '"/api/v1/admin/users"',
            "get(admin::read_admin_users)",
            '"/api/v1/admin/users/{user_id}"',
            "get(admin::read_admin_user)",
            '"/api/v1/admin/model-presets"',
            "get(admin::read_admin_model_presets)",
            '"/api/v1/admin/model-presets/{preset_id}"',
            "get(admin::read_admin_model_preset)",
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
        and "post(memory::" not in public_mod
        and "patch(memory::" not in public_mod
        and public_mod.count("delete(memory::") == 1
        and "delete(memory::clear_vectors)" in public_mod
        and "patch(media::" not in public_mod
        and normalized.count('"/api/v1/media"') == 1
        and normalized.count('"/api/v1/media/upload"') == 1
        and normalized.count('"/api/v1/media/{media_id}"') == 1
        and '.route("/api/v1/media", get(media::list_media_assets))' in normalized
        and '.route("/api/v1/media/upload", post(media::upload_file))' in normalized
        and '.route( "/api/v1/media/{media_id}", get(media::serve_media_file).delete(media::delete_ownership_guard), )' in normalized
        and "post(diary::" not in public_mod
        and "patch(diary::" not in public_mod
        and "delete(diary::" not in public_mod
        and "post(moments::" not in public_mod
        and "patch(moments::" not in public_mod
        and "delete(moments::" not in public_mod
        and '"/api/v1/diary/generate"' not in public_mod
        and '"/api/v1/moments/generate"' not in public_mod
        and '"/api/v1/moments/{moment_id}/like"' not in public_mod
        and '"/api/v1/moments/{moment_id}/comments"' not in public_mod
        and public_mod.count("post(admin::") == 1
        and "post(admin::cleanup_error_logs)" in public_mod
        and public_mod.count("patch(admin::") == 2
        and "patch(admin::update_system_settings)" in public_mod
        and "patch(admin::update_admin_model_task_default)" in public_mod
        and public_mod.count("delete(admin::") == 1
        and "delete(admin::delete_error_logs)" in public_mod
        and '"/api/v1/admin/error-logs/cleanup"' in public_mod
        and "post(conversations::" not in public_mod
        and "patch(conversations::" not in public_mod
        and "delete(conversations::" not in public_mod
        and '"/api/v1/conversations/{conversation_id}/import"' not in public_mod,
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
            "admin_model_preset_list_query",
            "admin_model_preset_public_handler_prep_is_read_only_query_shape",
            "read_admin_model_presets_valid_request_reaches_db_pool_boundary",
            "read_admin_model_preset_valid_request_reaches_db_pool_boundary",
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
            "pub async fn list_branches(",
            "conversation_public_handler_prep_names_read_only_query_shape",
            "message_branches_public_handler_prep_matches_python_parent_filter",
            "list_conversations_valid_request_reaches_db_pool_boundary",
            "get_conversation_valid_request_reaches_db_pool_boundary",
            "list_messages_valid_request_reaches_db_pool_boundary",
            "list_branches_valid_request_reaches_db_pool_boundary",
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
        "python_main_keeps_remaining_public_routers_mounted": _has_all(
            normalized_main,
            "app.include_router(auth.router)",
            "app.include_router(backup.router)",
            "app.include_router(calendar.router)",
            "app.include_router(characters.router)",
            "app.include_router(chat_import.router)",
            "app.include_router(conversations.router)",
            "app.include_router(diary.router)",
            "app.include_router(media.router)",
            "app.include_router(memory.router)",
            "app.include_router(moments.router)",
            "app.include_router(providers.router)",
            "app.include_router(stickers.router)",
            "app.include_router(model_config.router)",
            "app.include_router(model_presets.router)",
            "app.include_router(prompt_schemes.router)",
            "app.include_router(prompts.router)",
            "app.include_router(token_usage.router)",
            "app.include_router(user_profiles.router)",
            "app.include_router(error_reports.router)",
        ),
        "gateway_keeps_default_public_api_python_and_only_known_exceptions": _has_all(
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
            "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/branches$\" {",
            "location = /api/v1/diary {",
            "location = /api/v1/diary/list {",
            "location = /api/v1/diary/dates {",
            "location = /api/v1/moments/feed {",
            "location ~ \"^/api/v1/moments/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/interactions$\" {",
            "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries$\" {",
            "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        ),
        "entrypoint_keeps_default_public_api_on_python": _has_all(
            normalized_entrypoint,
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
            "backup public-read GET family",
            "export trigger + download",
            "backup trigger (`POST /backup`)",
            "restore trigger (`POST /restore`)",
            "restore/import writes except trigger",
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
            "/api/v1/admin*` admin read surfaces + system-settings PATCH + error-log delete + cleanup trigger + task-default assignment exceptions + write/cleanup residual",
            "POST/OPTIONS /api/v1/admin/error-logs/cleanup",
            "/api/v1/calendar` month/festival reads",
            "/api/v1/stickers` CRUD/search/match except auto-tag",
            "/api/v1/characters` create/update residual except memory toggles, `/api/v1/prompts` residual except variables catalog, `/api/v1/prompt-schemes`, and model-preset CRUD writes outside the validation/settings assignment exceptions",
        )
        and any(
            "/api/v1/conversations" in row["Route prefix / domain"]
            and row["Traffic owner"] == "hybrid (gateway exact/regex GET/OPTIONS → Rust)"
            and row["DB write owner"].startswith("Python for conversation/message writes")
            and row["Rollback target"] == "Python"
            for row in rows
        )
        and any(
            "/api/v1/memory" in row["Route prefix / domain"]
            and row["Traffic owner"]
            == "hybrid (gateway exact/regex GET/DELETE/OPTIONS vector-clear pilot + GET/OPTIONS reads → Rust)"
            and row["DB write owner"].startswith(
                "Rust owns exact `DELETE /api/v1/memory/vectors/{character_id}`"
            )
            and row["Rollback target"] == "Python"
            for row in rows
        )
        and any(
            "/api/v1/media" in row["Route prefix / domain"]
            and row["Storage / artifact owner"].startswith("Python")
            for row in rows
        )
        and any(
            "/api/v1/admin*" in row["Route prefix / domain"]
            and row["Traffic owner"] == "hybrid (gateway exact/regex GET/OPTIONS plus system-settings/task-default PATCH, error-log DELETE, and cleanup POST trigger → Rust)"
            and row["DB write owner"].startswith("Rust for admin reads, system-settings PATCH, error-log delete, and task-default assignment PATCH")
            and row["Job emitter owner"]
            == "Rust for error-log cleanup trigger enqueue; Python where admin maintenance worker/runtime tasks execute"
            and row["Rollback target"] == "Python"
            for row in rows
        ),
        "broad_public_api_audit_exports_matrix_prep_truth": _has_all(
            normalized_broad_audit,
            "HYBRID_PUBLIC_ROUTE_EXCEPTIONS",
            "REMAINING_PUBLIC_PYTHON_ROUTE_FAMILIES",
            "phase_f_broad_cutover_ready",
            "leader_only_f3_cutover_allowed_now",
            "remaining public route-family matrix and parity/rollback prep",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_public_route_family_matrix_truth": _has_all(
            execution_addendum,
            "`public_route_family_contracts.rs`",
            "`public_route_family_migration_contracts.json`",
            "`audit_backend_rust_public_route_family_matrix_truth.py`",
            "remaining public route-family migration matrix executable",
            "auth, exact error-report create, token usage read/manual aggregate, user profile CRUD/default, media metadata-list GET/OPTIONS, provider credential list/detail/create/delete/official-validation, prompt variables/templates/schemes GET/OPTIONS, model-preset/settings-model GET/OPTIONS reads plus model-preset validation POST and settings assignment PATCH, character memory-toggle writes, character list/detail GET/OPTIONS plus exact DELETE, calendar anniversary writes, calendar month/festival GET/OPTIONS reads, admin GET/OPTIONS reads plus system-settings PATCH, error-log DELETE, cleanup trigger POST, and task-default assignment PATCH, backup public-read GETs, exact export trigger/download, exact backup trigger, and exact restore trigger as hybrid exceptions",
            "character create/update, provider/model/prompt/settings residual write routes, sticker auto-tag, MediaAsset storage ownership, memory CRUD/table-scheme/table-fill/rebuild/status/runtime outside exact vector-clear DELETE, and residual admin write/cleanup worker/runtime routes remain Python-owned outside their current hybrid exceptions or prep-only sidecars",
            "moments/diary GET/OPTIONS reads are now rollback-scoped read-only hybrid exceptions",
            "exact character DELETE is gateway-routed to Rust",
            "conversation read routes are now rollback-scoped GET/OPTIONS Rust gateway exceptions while chat import, SSE, message send/write/regeneration, branch-switch mutation, cleanup, and conversation writes remain Python-owned",
            "memory CRUD/table-scheme/table-fill/rebuild/status/runtime outside exact vector-clear DELETE, media upload/delete/file-serving and storage/artifact ownership, moments/diary scheduler/runtime ownership, remaining simple CRUD, and residual admin write/cleanup worker/runtime route families remain Python-owned",
            "memory GET/OPTIONS reads plus exact vector-clear DELETE are now gateway-routed to Rust for vector list/page/detail, table-scheme list, table-fill scheme list, and vector clear",
            "media now has a gateway-routed Rust GET/OPTIONS /api/v1/media metadata-list exception plus direct Rust sidecar file-serving route registration with residual delete guard in",
            "media now also has a direct Rust sidecar POST /api/v1/media/upload multipart upload registration below gateway owner transfer",
            "rust/crates/api-shell/src/public_api/media.rs",
            "rust/crates/api-shell/src/public_api/mod.rs",
            "moments/diary now have direct Rust sidecar read route registration in",
            "rust/crates/api-shell/src/public_api/diary.rs",
            "rust/crates/api-shell/src/public_api/moments.rs",
            "admin GET/PATCH/OPTIONS system-settings, DELETE `/api/v1/admin/error-logs`, plus GET/OPTIONS reads and PATCH `/api/v1/admin/model-task-defaults/{task_type}` are now rollback-scoped Rust gateway exceptions for",
            "system-settings, stats, users list/detail, model-preset list/detail, model-task-default list/detail/assignment, audit-log list, and error-log stats/list/delete/cleanup-trigger/detail",
            "rust/crates/api-shell/src/public_api/admin.rs",
            "rust/crates/api-shell/src/public_api/mod.rs",
        ),
        "keeps_public_route_family_matrix_nonclaims_explicit": _has_all(
            normalized,
            "public route-family matrix truth audit is **not** broad public `/api` cutover",
            "**not** route-family owner transfer",
            "**not** storage/artifact ownership handoff",
            "**not** runtime/scheduler handoff",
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
            "remaining public route-family matrix",
            "character memory-toggle write hybrid exception, character list/detail GET/OPTIONS plus exact DELETE hybrid exception, calendar anniversary write hybrid exception, calendar month/festival GET/OPTIONS hybrid exception, sticker CRUD/search/match hybrid exception with Python-owned auto-tag fallback, provider/model/prompt/settings residual direct Rust read/write-prep sidecar route registration plus the provider credential list/detail/create/delete/official-validation, prompt variables/templates/schemes with default template/scheme scaffolding side effects, and model-preset/settings-model GET/OPTIONS plus model-preset validation POST and settings assignment PATCH gateway exceptions, memory GET/OPTIONS gateway exceptions plus exact vector-clear DELETE, media metadata-list GET/OPTIONS hybrid exception plus file-serving route registration with residual delete guard, moments/diary GET/OPTIONS read-only hybrid exceptions, and admin GET/OPTIONS read plus system-settings PATCH, error-log DELETE, cleanup trigger POST, and task-default assignment PATCH gateway exceptions",
            "conversation list/detail/messages/branches GET/OPTIONS read exceptions are gateway-routed to Rust",
            "production gateway traffic remains Python-owned outside the listed exceptions",
            "chat import, SSE, message send/write/regeneration, branch-switch mutation, cleanup, and conversation writes remain Python-owned",
            "media metadata-list GET/OPTIONS hybrid exception plus direct Rust sidecar file-serving route registration with residual delete guard",
            "rust/crates/api-shell/src/public_api/media.rs",
            "rust/crates/api-shell/src/public_api/mod.rs",
            "moments/diary GET/OPTIONS read-only hybrid exceptions",
            "rust/crates/api-shell/src/public_api/diary.rs",
            "rust/crates/api-shell/src/public_api/moments.rs",
            "admin GET/PATCH/OPTIONS system-settings, DELETE `/api/v1/admin/error-logs`, plus GET/OPTIONS reads and PATCH `/api/v1/admin/model-task-defaults/{task_type}` are now rollback-scoped Rust gateway exceptions for",
            "system-settings, stats, users list/detail, model-preset list/detail, model-task-default list/detail/assignment, audit-log list, and error-log stats/list/delete/cleanup-trigger/detail",
            "rust/crates/api-shell/src/public_api/admin.rs",
            "rust/crates/api-shell/src/public_api/mod.rs",
        ),
        "keeps_public_route_family_matrix_verification_nonclaims_explicit": _has_all(
            section,
            "does **not** prove broad public `/api` cutover",
            "does **not** prove route-family owner transfer",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove runtime/scheduler handoff",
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
            "executable for Phase 4 prep only: current Rust public traffic stays "
            "limited to auth, exact error-report create, token usage read/manual aggregate, "
            "user profile CRUD/default, media metadata-list GET/OPTIONS, provider credential list/detail/create/delete/official-validation, prompt variables/templates/schemes GET/OPTIONS, model-preset/settings-model GET/OPTIONS reads plus model-preset validation POST and settings assignment PATCH, character memory-toggle writes, character list/detail GET/OPTIONS plus exact DELETE, calendar anniversary writes, calendar month/festival GET/OPTIONS reads, admin GET/OPTIONS reads plus system-settings PATCH, error-log DELETE, cleanup trigger POST, task-default assignment PATCH, memory GET/OPTIONS reads plus exact vector-clear DELETE, sticker CRUD/search/match except auto-tag, conversation list/detail/messages/branches GET/OPTIONS reads, and narrow /api/v1/data exceptions; direct sidecar registrations do not change Python production traffic ownership for remaining validation/write public route families, and "
            "this does not authorize broad "
            "/api cutover, storage/artifact handoff, runtime/scheduler handoff, "
            "or Python retirement."
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Audit backend-rust Phase 4 public route-family migration matrix truth "
            "without claiming broad /api cutover."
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
        rust_public_conversations=_read(RUST_PUBLIC_CONVERSATIONS),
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
