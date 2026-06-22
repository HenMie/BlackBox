#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
MAIN_APP = REPO_ROOT / "backend/app/main.py"
NGINX_CONF = REPO_ROOT / "nginx.conf"
BACKEND_CONFIG = REPO_ROOT / "backend/app/config.py"
ADMIN_ROUTER = REPO_ROOT / "backend/app/routers/admin.py"
ADMIN_MODEL_PRESETS_ROUTER = REPO_ROOT / "backend/app/routers/admin_model_presets.py"
ADMIN_MODEL_TASK_DEFAULTS_ROUTER = (
    REPO_ROOT / "backend/app/routers/admin_model_task_defaults.py"
)
ADMIN_SYSTEM_SETTINGS_ROUTER = (
    REPO_ROOT / "backend/app/routers/admin_system_settings.py"
)
ADMIN_SERVICE = REPO_ROOT / "backend/app/services/admin.py"
ADMIN_MODEL_TASK_DEFAULT_SERVICE = (
    REPO_ROOT / "backend/app/services/admin_model_task_default.py"
)
ERROR_LOG_SERVICE = REPO_ROOT / "backend/app/services/error_log.py"
SYSTEM_SETTINGS_SERVICE = REPO_ROOT / "backend/app/services/system_settings.py"
ADMIN_MODEL_PRESETS_TEST = (
    REPO_ROOT / "backend/tests/api/test_admin_model_presets_router.py"
)
ADMIN_MODEL_TASK_DEFAULTS_TEST = (
    REPO_ROOT / "backend/tests/api/test_admin_model_task_defaults_router.py"
)
ADMIN_SYSTEM_SETTINGS_TEST = (
    REPO_ROOT / "backend/tests/api/test_admin_system_settings_router.py"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE3_EXECUTION_PLAN = REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
RUST_PUBLIC_API_MOD = REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
RUST_PUBLIC_ADMIN = REPO_ROOT / "rust/crates/api-shell/src/public_api/admin.rs"
ADMIN_CURRENT_SUMMARY = REPO_ROOT / ".omx/artifacts/admin-current/summary.json"


def now_utc_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ensure_artifact_dir(path: Path | None) -> Path:
    if path is not None:
        artifact_dir = path if path.is_absolute() else (REPO_ROOT / path)
        artifact_dir = artifact_dir.resolve()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        return artifact_dir
    artifact_dir = (
        REPO_ROOT / ".omx" / "artifacts" / f"backend-rust-admin-owner-truth-{now_utc_compact()}"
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
    start = lines.index(heading) + 1
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def _location_block(nginx_conf: str, location_line: str) -> str:
    lines = nginx_conf.splitlines()
    for idx, line in enumerate(lines):
        if line.strip() != location_line:
            continue
        block_lines = [line]
        depth = line.count("{") - line.count("}")
        for block_line in lines[idx + 1 :]:
            block_lines.append(block_line)
            depth += block_line.count("{") - block_line.count("}")
            if depth == 0:
                break
        return "\n".join(block_lines)
    return ""


ADMIN_READ_ONLY_LOCATION_LINES: tuple[str, ...] = (
    "location = /api/v1/admin/system-settings {",
    "location = /api/v1/admin/stats {",
    "location = /api/v1/admin/model-task-defaults {",
    "location ~ \"^/api/v1/admin/model-task-defaults/(main_chat|embedding|memory_query|memory_rerank|image_generation|vision|table_fill)$\" {",
    "location = /api/v1/admin/audit-logs {",
    "location = /api/v1/admin/error-logs/stats {",
    "location = /api/v1/admin/error-logs {",
    "location ~ \"^/api/v1/admin/error-logs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
)
ADMIN_USER_LIST_LOCATION = "location = /api/v1/admin/users {"
ADMIN_USER_DETAIL_LOCATION = "location ~ \"^/api/v1/admin/users/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {"
ADMIN_MODEL_PRESET_LIST_LOCATION = "location = /api/v1/admin/model-presets {"
ADMIN_MODEL_PRESET_DETAIL_LOCATION = "location ~ \"^/api/v1/admin/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {"
ADMIN_MODEL_PRESET_VALIDATE_LOCATION = "location ~ \"^/api/v1/admin/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/validate$\" {"
ADMIN_MODEL_PRESET_DECRYPT_LOCATION = "location ~ \"^/api/v1/admin/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/decrypt$\" {"


def audit_rust_admin_sidecars(*, public_mod: str, admin_rs: str) -> dict[str, bool]:
    normalized_mod = _normalize(public_mod)
    admin_source = f"{public_mod}\n{admin_rs}"
    return {
        "rust_registers_admin_sidecars_with_user_and_model_preset_writes_without_cleanup_runtime": _has_all(
            normalized_mod,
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
        )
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
        and '"/api/v1/admin/error-logs/cleanup"' in public_mod,
        "rust_admin_handlers_keep_db_secret_audit_and_scope_guards": _has_all(
            admin_source,
            "pub async fn read_system_settings(",
            "pub async fn update_system_settings(",
            "AdminSystemSettingsUpdateRequest",
            "system_settings_insert_default_query",
            "system_settings_update_registration_query",
            "system_settings_audit_insert_query",
            "admin_system_settings_public_handler_prep_has_default_and_update_queries",
            "read_system_settings_valid_request_reaches_db_pool_boundary",
            "update_system_settings_valid_request_reaches_db_pool_boundary",
            "pub async fn read_admin_stats(",
            "admin_stats_public_handler_prep_is_read_only_query_shape",
            "read_admin_stats_valid_request_reaches_db_pool_boundary",
            "pub async fn read_admin_users(",
            "admin_user_list_public_handler_prep_is_read_only_query_shape",
            "read_admin_users_valid_request_reaches_db_pool_boundary",
            "pub async fn read_admin_user(",
            "admin_user_detail_public_handler_prep_is_read_only_query_shape",
            "read_admin_user_valid_request_reaches_db_pool_boundary",
            "pub async fn read_admin_model_presets(",
            "pub async fn read_admin_model_preset(",
            "pub async fn create_admin_model_preset(",
            "pub async fn update_admin_model_preset(",
            "pub async fn delete_admin_model_preset(",
            "pub async fn validate_admin_model_preset(",
            "pub async fn decrypt_admin_model_preset_key(",
            "AdminModelPresetCreateRequest",
            "AdminModelPresetUpdateRequest",
            "AdminModelPresetValidateResponse",
            "AdminModelPresetDecryptResponse",
            "admin_model_preset_create_query",
            "admin_model_preset_update_query",
            "admin_model_preset_delete_query",
            "admin_model_preset_validation_query",
            "admin_model_preset_validation_update_query",
            "admin_model_preset_audit_insert_query",
            "encrypt_api_key",
            "decrypt_api_key",
            "key_hint",
            "validate_provider_api_key",
            "ensure_admin_model_preset_update_compatible",
            "token_usage_ledger_for_preset_query",
            "reprice_model_preset_usage_in_tx",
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
            "admin_model_task_default_public_handler_prep_is_read_only_query_shape",
            "read_admin_model_task_defaults_valid_request_reaches_db_pool_boundary",
            "read_admin_model_task_default_valid_request_reaches_db_pool_boundary",
            "pub async fn update_admin_model_task_default(",
            "AdminModelTaskDefaultUpdateRequest",
            "global_model_preset_for_task_default_query",
            "admin_model_task_default_update_query",
            "admin_model_task_default_insert_query",
            "admin_model_task_default_audit_insert_query",
            "validate_admin_model_task_default_preset",
            "admin_model_task_default_write_sidecar_validates_preset_type",
            "admin_model_task_default_write_sidecar_queries_are_bounded",
            "update_admin_model_task_default_valid_request_reaches_db_pool_boundary",
            "update_admin_model_task_default_rejects_invalid_task_type_before_db_pool",
            "pub async fn read_admin_audit_logs(",
            "admin_audit_log_public_handler_prep_is_read_only_query_shape",
            "read_admin_audit_logs_valid_request_reaches_db_pool_boundary",
            "pub async fn read_error_log_stats(",
            "error_log_stats_public_handler_prep_is_read_only_query_shape",
            "read_error_log_stats_valid_request_reaches_db_pool_boundary",
            "pub async fn read_error_logs(",
            "pub async fn delete_error_logs(",
            "ErrorLogDeleteRequest",
            "ErrorLogDeleteResponse",
            "error_log_delete_before_date_query",
            "error_log_list_public_handler_prep_is_read_only_query_shape",
            "error_log_delete_public_handler_prep_is_bounded_delete_shape",
            "read_error_logs_valid_request_reaches_db_pool_boundary",
            "delete_error_logs_valid_request_reaches_db_pool_boundary",
            "pub async fn cleanup_error_logs(",
            "ErrorLogCleanupRequest",
            "ErrorLogCleanupResponse",
            "ERROR_LOG_CLEANUP_EXECUTE_TASK_NAME",
            "error_log_cleanup_task_payload",
            "error_log_cleanup_public_handler_prep_matches_taskiq_payload_shape",
            "cleanup_error_logs_valid_request_reaches_redis_boundary",
            "cleanup_error_logs_rejects_invalid_retention_before_redis",
            "pub async fn read_error_log(",
            "error_log_detail_public_handler_prep_is_read_only_query_shape",
            "read_error_log_valid_request_reaches_db_pool_boundary",
        ),
    }

def audit_main_app(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    retired_markers = (
        "app.include_router(admin.router)",
        "app.include_router(admin_model_presets.router)",
        "app.include_router(admin_model_task_defaults.router)",
        "app.include_router(admin_system_settings.router)",
        "from app.routers import admin_system_settings",
    )
    return {
        "main_app_unmounts_admin_python_rollback_routers": not any(
            marker in normalized for marker in retired_markers
        )
        and "admin," not in normalized
        and "admin_model_presets," not in normalized
        and "admin_model_task_defaults," not in normalized,
    }


def audit_nginx_gateway(nginx_conf: str) -> dict[str, bool]:
    system_settings_detail = "location = /api/v1/admin/system-settings {"
    error_logs_list = "location = /api/v1/admin/error-logs {"
    error_logs_cleanup = "location = /api/v1/admin/error-logs/cleanup {"
    task_default_detail = (
        "location ~ \"^/api/v1/admin/model-task-defaults/(main_chat|embedding|memory_query|memory_rerank|image_generation|vision|table_fill)$\" {"
    )
    return {
        "nginx_routes_admin_user_model_settings_and_read_methods_to_rust_with_python_fallback": all(
            _has_all(
                _location_block(nginx_conf, location_line),
                "error_page 418 = @default_api_upstream;",
                "if ($request_method !~ ^(GET|OPTIONS)$) {",
                "return 418;",
                "proxy_pass http://${RUST_API_UPSTREAM};",
            )
            for location_line in ADMIN_READ_ONLY_LOCATION_LINES
            if location_line not in (system_settings_detail, error_logs_list, task_default_detail)
        )
        and _has_all(
            _location_block(nginx_conf, system_settings_detail),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|PATCH|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, ADMIN_USER_LIST_LOCATION),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, ADMIN_USER_DETAIL_LOCATION),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, ADMIN_MODEL_PRESET_LIST_LOCATION),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, ADMIN_MODEL_PRESET_DETAIL_LOCATION),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, ADMIN_MODEL_PRESET_VALIDATE_LOCATION),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, ADMIN_MODEL_PRESET_DECRYPT_LOCATION),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, error_logs_list),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|DELETE|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, error_logs_cleanup),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(POST|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            _location_block(nginx_conf, task_default_detail),
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|PATCH|OPTIONS)$) {",
            "return 418;",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and _has_all(
            nginx_conf,
            "location /api/ {",
            "proxy_pass http://${DEFAULT_API_UPSTREAM};",
            "location @default_api_upstream {",
        ),
    }


def audit_routers(
    *,
    backend_config: str,
    admin_router: str,
    admin_model_presets_router: str,
    admin_model_task_defaults_router: str,
    admin_system_settings_router: str,
) -> dict[str, bool]:
    return {
        "admin_router_keeps_python_authz_audit_and_cleanup_schedule": _has_all(
            _normalize(admin_router),
            'router = APIRouter( prefix="/api/v1/admin",',
            "dependencies=[Depends(get_admin_user)]",
            "PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED",
            "Python error-log cleanup emitter disabled",
            "users, total = await admin_service.list_users(",
            "return AdminUserListResponse(",
            "return await admin_service.get_system_stats(db)",
            "return await error_log_service.get_error_stats(db)",
            "await error_log_service.cleanup_error_logs_task.kiq(",
        ),
        "backend_config_exposes_default_off_cleanup_emitter_gate": _has_all(
            backend_config,
            "PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED: bool = False",
        ),
        "admin_model_presets_router_keeps_python_secret_and_validation_side_effects": _has_all(
            _normalize(admin_model_presets_router),
            'prefix="/api/v1/admin/model-presets"',
            "return await admin_service.create_model_preset(",
            "return await admin_service.update_model_preset(",
            "await admin_service.delete_model_preset(",
            "api_key = decrypt_api_key(preset.encrypted_key)",
            "validate_api_key(",
        ),
        "admin_model_task_defaults_router_keeps_python_task_default_mutation": _has_all(
            _normalize(admin_model_task_defaults_router),
            'prefix="/api/v1/admin/model-task-defaults"',
            "return await list_admin_model_task_defaults(db)",
            "return await get_admin_model_task_default(db, task_type=task_type)",
            "return await set_admin_model_task_default(",
            "materialize_candidate_model_preset_not_found_detail",
        ),
        "admin_system_settings_router_keeps_python_settings_write_path": _has_all(
            _normalize(admin_system_settings_router),
            'prefix="/api/v1/admin/system-settings"',
            "return await get_system_settings(db)",
            "return await update_system_settings(",
        ),
    }


def audit_services(
    *,
    admin_service: str,
    admin_model_task_default_service: str,
    error_log_service: str,
    system_settings_service: str,
) -> dict[str, bool]:
    return {
        "admin_services_keep_compatibility_authz_audit_secret_and_settings_side_effects": all(
            [
                _has_all(
                    _normalize(admin_service),
                    "async def create_user(",
                    "password_hash=hash_password(password)",
                    'raise ForbiddenError("Cannot change your own role")',
                    "async def create_model_preset(",
                    "encrypted_key=encrypt_api_key(body.api_key)",
                    "await reprice_model_preset_usage(db, preset)",
                    'action="model_preset.update"',
                    "async def list_audit_logs(",
                ),
                _has_all(
                    _normalize(admin_model_task_default_service),
                    "async def list_admin_model_task_defaults(",
                    "select(AdminModelTaskDefault)",
                    "await get_global_model_preset(db, preset_id=model_preset_id)",
                    "await validate_preset_matches_task(task_type, preset)",
                    'action="model_task_default.update"',
                ),
                _has_all(
                    _normalize(error_log_service),
                    "async def report_error(",
                    "async def cleanup_old_error_logs(",
                    "@broker.task async def cleanup_error_logs_task(",
                    "if rust_candidate_write_enabled():",
                    '"reason": "rust_candidate_write_enabled"',
                    "if not settings.PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED:",
                    "python_error_log_cleanup_worker_disabled",
                ),
                _has_all(
                    _normalize(system_settings_service),
                    "async def get_system_settings(",
                    "async def update_system_settings(",
                    'action="system_settings.update"',
                    "allow_public_registration",
                ),
            ]
        ),
        "cleanup_task_runtime_nuance_stays_compatibility_reference_and_separate": _has_all(
            _normalize(error_log_service),
            "@broker.task async def cleanup_error_logs_task(",
            "if rust_candidate_write_enabled():",
            '"reason": "rust_candidate_write_enabled"',
            "if not settings.PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED:",
            "python_error_log_cleanup_worker_disabled",
            "async with async_session() as db:",
            "deleted_count = await cleanup_old_error_logs(",
        ),
    }


def audit_tests(
    *,
    admin_model_presets_test: str,
    admin_model_task_defaults_test: str,
    admin_system_settings_test: str,
) -> dict[str, bool]:
    return {
        "admin_api_tests_freeze_python_side_effect_contracts": all(
            [
                _has_all(
                    _normalize(admin_model_presets_test),
                    '"/api/v1/admin/model-presets"',
                    'assert logs[0].action == "model_preset.create"',
                    'assert resp.json()["detail"] == "Model Preset not found"',
                ),
                _has_all(
                    _normalize(admin_model_task_defaults_test),
                    '"/api/v1/admin/model-task-defaults"',
                    'assert resp.json()["detail"] == "Global model preset not found"',
                    '"Rust settings-model bridge unavailable"',
                ),
                _has_all(
                    _normalize(admin_system_settings_test),
                    '"/api/v1/admin/system-settings"',
                    'assert audit_log.action == "system_settings.update"',
                    '"/api/v1/admin/users"',
                ),
            ]
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "manifest_keeps_admin_route_family_rust_owned_without_python_rollback": _has_all(
            normalized,
            "`/api/v1/admin*` admin read/user-write surfaces + system-settings PATCH + admin model-preset CRUD/validation/decrypt + error-log delete + cleanup trigger + task-default assignment exceptions + maintenance cleanup runtime",
            "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; no mounted Python admin rollback target)",
            "Rust for admin reads, admin user create/update/delete, system-settings PATCH, admin model-preset create/update/delete/validation/decrypt, token usage reprice on preset mutations, error-log delete, task-default assignment PATCH, cleanup trigger enqueue, and maintenance-worker cleanup deletes; Python admin routers are compatibility/reference only and are not mounted rollback targets",
            "Rust for error-log cleanup trigger enqueue and maintenance-worker runtime execution (BLACKBOX_RUST_ROLE=maintenance-worker); Python cleanup_error_logs_task compatibility/reference fallback only, not a mounted admin rollback route target",
            "GET/POST/OPTIONS /api/v1/admin/model-presets",
            "GET/PATCH/DELETE/OPTIONS /api/v1/admin/model-presets/{preset_id}",
            "POST/OPTIONS /api/v1/admin/model-presets/{preset_id}/validate",
            "POST/OPTIONS /api/v1/admin/model-presets/{preset_id}/decrypt",
            "POST/OPTIONS /api/v1/admin/error-logs/cleanup",
            "Python compatibility/reference only: `backend/app/routers/admin.py`, `backend/app/routers/admin_model_presets.py`, `backend/app/routers/admin_model_task_defaults.py`, and `backend/app/routers/admin_system_settings.py`; `backend/app/main.py` no longer imports or mounts those routers",
            "Rollback: no mounted Python admin rollback target; restore reviewed Python admin route targets or approved admin service before rollback",
        ),
    }


def audit_phase3_execution_plan(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "phase3_execution_plan_closes_admin_as_python_stop_line": _has_all(
            normalized,
            "**admin owner-boundary re-evaluation** is now treated as closed",
            "`/api/v1/admin*` is Rust-owned with no mounted Python admin rollback target for the audited system-settings, stats, users, model-presets, model-task-defaults, audit-logs, error-logs, and cleanup trigger surface",
            "`backend/app/main.py` no longer mounts",
            "admin model preset encryption/decryption/validation",
            "Rust now has gateway-routed `/api/v1/admin` GET/OPTIONS read exceptions",
            "non-allowed-method fallback to `DEFAULT_API_UPSTREAM`",
            "PATCH `/api/v1/admin/system-settings` plus PATCH `/api/v1/admin/model-task-defaults/{task_type}` is a narrow Rust assignment exception",
            "maintenance cleanup nuance is now narrow Rust maintenance-worker ownership below scheduler handoff",
            "Python cleanup_error_logs_task remains compatibility/reference fallback only, not a mounted admin rollback route target",
            "cleanup_error_logs_task` still exists as",
            "non-maintenance job-runtime handoff evidence was not",
            "no broad Rust admin write/runtime cutover",
            "no broad Rust admin runtime transfer beyond maintenance cleanup",
            "no admin/auth boundary merge",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "readme_indexes_admin_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_admin_owner_truth.py`",
            "`backend/app/main.py`",
            "`backend/app/config.py`",
            "`backend/app/routers/admin.py`",
            "`backend/app/routers/admin_model_presets.py`",
            "`backend/app/routers/admin_model_task_defaults.py`",
            "`backend/app/routers/admin_system_settings.py`",
            "no mounted Python admin rollback target",
            "`backend/app/services/admin.py`",
            "`backend/app/services/admin_model_task_default.py`",
            "`backend/app/services/error_log.py`",
            "`backend/app/services/system_settings.py`",
            "`route-owner-manifest-v0.md`",
            "`phase3-prereq-execution-plan.md`",
        ),
        "readme_keeps_admin_nonclaims_explicit": _has_all(
            normalized,
            "The admin owner-boundary truth audit is **not** broad Rust admin write/runtime cutover",
            "**not** broad Rust admin runtime transfer beyond maintenance cleanup",
            "Python cleanup_error_logs_task remains compatibility/reference fallback only, not a mounted admin rollback route target",
            "**not** error-log cleanup emitter shutdown proof",
            "**not** admin/auth boundary merge",
            "**not** broader remaining-domain migration claim",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Admin owner-boundary truth audit")
    normalized = _normalize(section)
    return {
        "verification_indexes_admin_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_admin_owner_truth.py --artifacts-dir .omx/artifacts/admin-owner-truth-audit",
            "backend/app/main.py",
            "backend/app/config.py",
            "backend/app/routers/admin.py",
            "backend/app/routers/admin_model_presets.py",
            "backend/app/routers/admin_model_task_defaults.py",
            "backend/app/routers/admin_system_settings.py",
            "backend/app/services/admin.py",
            "backend/app/services/admin_model_task_default.py",
            "backend/app/services/error_log.py",
            "backend/app/services/system_settings.py",
            "route-owner-manifest-v0.md",
            "phase3-prereq-execution-plan.md",
        ),
        "verification_keeps_admin_stop_line": _has_all(
            section,
            "does **not** prove broad Rust admin write/runtime cutover",
            "does **not** prove broad Rust admin runtime transfer beyond maintenance cleanup",
            "Python cleanup_error_logs_task remains compatibility/reference fallback only, not a mounted admin rollback route target",
            "does **not** prove error-log cleanup emitter shutdown",
            "does **not** prove admin/auth boundary merge",
            "does **not** prove broader remaining-domain migration claim",
            "does **not** prove Phase 5 decommission",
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


def admin_current_summary_gates(admin_summary: dict[str, Any] | None) -> dict[str, bool]:
    if not admin_summary:
        return {
            "admin_current_ready": False,
            "admin_gateway_exception_ready": False,
            "admin_sidecar_boundary_ready": False,
            "cleanup_runtime_boundary_ready": False,
            "admin_dependency_chain_ready": False,
            "admin_nonclaims_preserved": False,
        }

    gateway_ready = _evidence_ref_ready(admin_summary.get("admin_gateway_exception"))
    sidecar_boundary_ready = _evidence_ref_ready(
        admin_summary.get("admin_sidecar_boundary")
    )
    cleanup_boundary_ready = _evidence_ref_ready(
        admin_summary.get("cleanup_runtime_boundary")
    )

    stop_line = admin_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("admin_owner_truth_ready") is True
        and stop_line.get("broad_api_default_unchanged") is True
        and stop_line.get("cleanup_runtime_fallback_preserved") is True
        and stop_line.get("admin_python_rollback_unmounted") is True
    )

    non_claims = " ".join(admin_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove broad Rust admin write/runtime cutover." in non_claims
        and "It does not prove broad Rust admin runtime transfer beyond maintenance cleanup." in non_claims
        and "It does not restore a mounted Python admin rollback target." in non_claims
        and "It does not prove error-log cleanup emitter shutdown." in non_claims
        and "It does not prove admin/auth boundary merge." in non_claims
        and "It does not prove broader remaining-domain migration claim." in non_claims
        and "It does not prove Phase 5 decommission." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        gateway_ready
        and sidecar_boundary_ready
        and cleanup_boundary_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "admin_current_ready": current_ready,
        "admin_gateway_exception_ready": gateway_ready,
        "admin_sidecar_boundary_ready": sidecar_boundary_ready,
        "cleanup_runtime_boundary_ready": cleanup_boundary_ready,
        "admin_dependency_chain_ready": dependency_ready,
        "admin_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    rust_public_api_mod: str,
    rust_public_admin: str,
    main_app: str,
    nginx_conf: str,
    backend_config: str,
    admin_router: str,
    admin_model_presets_router: str,
    admin_model_task_defaults_router: str,
    admin_system_settings_router: str,
    admin_service: str,
    admin_model_task_default_service: str,
    error_log_service: str,
    system_settings_service: str,
    admin_model_presets_test: str,
    admin_model_task_defaults_test: str,
    admin_system_settings_test: str,
    route_owner_manifest: str,
    phase3_execution_plan: str,
    backend_rust_readme: str,
    verification_evidence: str,
    admin_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    rust_sidecar_checks = audit_rust_admin_sidecars(
        public_mod=rust_public_api_mod,
        admin_rs=rust_public_admin,
    )
    main_app_checks = audit_main_app(main_app)
    nginx_checks = audit_nginx_gateway(nginx_conf)
    router_checks = audit_routers(
        backend_config=backend_config,
        admin_router=admin_router,
        admin_model_presets_router=admin_model_presets_router,
        admin_model_task_defaults_router=admin_model_task_defaults_router,
        admin_system_settings_router=admin_system_settings_router,
    )
    service_checks = audit_services(
        admin_service=admin_service,
        admin_model_task_default_service=admin_model_task_default_service,
        error_log_service=error_log_service,
        system_settings_service=system_settings_service,
    )
    test_checks = audit_tests(
        admin_model_presets_test=admin_model_presets_test,
        admin_model_task_defaults_test=admin_model_task_defaults_test,
        admin_system_settings_test=admin_system_settings_test,
    )
    manifest_checks = audit_route_owner_manifest(route_owner_manifest)
    phase3_checks = audit_phase3_execution_plan(phase3_execution_plan)
    readme_checks = audit_readme(backend_rust_readme)
    verification_checks = audit_verification_evidence(verification_evidence)
    admin_current = admin_current_summary_gates(admin_summary)

    stop_line = {
        "rust_admin_sidecars_ready": all(rust_sidecar_checks.values()),
        "main_app_ready": all(main_app_checks.values()),
        "nginx_gateway_ready": all(nginx_checks.values()),
        "routers_ready": all(router_checks.values()),
        "services_ready": all(service_checks.values()),
        "tests_ready": all(test_checks.values()),
        "route_owner_manifest_ready": all(manifest_checks.values()),
        "phase3_execution_plan_ready": all(phase3_checks.values()),
        "backend_rust_readme_ready": all(readme_checks.values()),
        "verification_evidence_ready": all(verification_checks.values()),
    }
    stop_line["admin_owner_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name for name, ok in stop_line.items() if name != "admin_owner_truth_ready" and not ok
    ]
    if stop_line["admin_owner_truth_ready"]:
        conclusion = (
            "Admin route-family rollback retirement truth is explicit and executable across the "
            "unmounted Python admin compatibility routers, authz/audit/secret-management/settings services, current "
            "admin API regression tests, the route-owner manifest, the Phase 3 "
            "stop-line, the README index, and the verification map. The repo routes admin GET/POST/PATCH/DELETE/OPTIONS user read/write plus the narrow system-settings PATCH, admin model-preset CRUD/validate/decrypt, error-log DELETE, cleanup trigger POST, and task-default assignment PATCH through Rust with no mounted Python admin rollback target, "
            "while scheduler ownership, non-maintenance worker/runtime transfer, and storage/artifact handoff remain blocked; Python cleanup_error_logs_task remains compatibility/reference fallback only, and candidate_write mode skips the old Python cleanup worker delete path."
        )
    else:
        conclusion = (
            "Admin owner-boundary truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "rust_public_api_mod": display_path(RUST_PUBLIC_API_MOD),
            "rust_public_admin": display_path(RUST_PUBLIC_ADMIN),
            "main_app": display_path(MAIN_APP),
            "nginx_conf": display_path(NGINX_CONF),
            "backend_config": display_path(BACKEND_CONFIG),
            "admin_router": display_path(ADMIN_ROUTER),
            "admin_model_presets_router": display_path(ADMIN_MODEL_PRESETS_ROUTER),
            "admin_model_task_defaults_router": display_path(
                ADMIN_MODEL_TASK_DEFAULTS_ROUTER
            ),
            "admin_system_settings_router": display_path(ADMIN_SYSTEM_SETTINGS_ROUTER),
            "admin_service": display_path(ADMIN_SERVICE),
            "admin_model_task_default_service": display_path(
                ADMIN_MODEL_TASK_DEFAULT_SERVICE
            ),
            "error_log_service": display_path(ERROR_LOG_SERVICE),
            "system_settings_service": display_path(SYSTEM_SETTINGS_SERVICE),
            "admin_model_presets_test": display_path(ADMIN_MODEL_PRESETS_TEST),
            "admin_model_task_defaults_test": display_path(ADMIN_MODEL_TASK_DEFAULTS_TEST),
            "admin_system_settings_test": display_path(ADMIN_SYSTEM_SETTINGS_TEST),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase3_execution_plan": display_path(PHASE3_EXECUTION_PLAN),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "admin_current_summary": display_path(ADMIN_CURRENT_SUMMARY),
        },
        "checks": {
            "rust_admin_sidecars": rust_sidecar_checks,
            "main_app": main_app_checks,
            "nginx_gateway": nginx_checks,
            "routers": router_checks,
            "services": service_checks,
            "tests": test_checks,
            "route_owner_manifest": manifest_checks,
            "phase3_execution_plan": phase3_checks,
            "backend_rust_readme": readme_checks,
            "verification_evidence": verification_checks,
            "admin_current": admin_current,
        },
        "admin_current": admin_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether admin owner-boundary truth stays explicit and "
            "non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        rust_public_api_mod=_read(RUST_PUBLIC_API_MOD),
        rust_public_admin=_read(RUST_PUBLIC_ADMIN),
        main_app=_read(MAIN_APP),
        nginx_conf=_read(NGINX_CONF),
        backend_config=_read(BACKEND_CONFIG),
        admin_router=_read(ADMIN_ROUTER),
        admin_model_presets_router=_read(ADMIN_MODEL_PRESETS_ROUTER),
        admin_model_task_defaults_router=_read(ADMIN_MODEL_TASK_DEFAULTS_ROUTER),
        admin_system_settings_router=_read(ADMIN_SYSTEM_SETTINGS_ROUTER),
        admin_service=_read(ADMIN_SERVICE),
        admin_model_task_default_service=_read(ADMIN_MODEL_TASK_DEFAULT_SERVICE),
        error_log_service=_read(ERROR_LOG_SERVICE),
        system_settings_service=_read(SYSTEM_SETTINGS_SERVICE),
        admin_model_presets_test=_read(ADMIN_MODEL_PRESETS_TEST),
        admin_model_task_defaults_test=_read(ADMIN_MODEL_TASK_DEFAULTS_TEST),
        admin_system_settings_test=_read(ADMIN_SYSTEM_SETTINGS_TEST),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase3_execution_plan=_read(PHASE3_EXECUTION_PLAN),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        admin_summary=_read_json_if_exists(ADMIN_CURRENT_SUMMARY),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[admin-owner-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["admin_owner_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
