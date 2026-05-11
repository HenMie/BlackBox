from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_public_route_family_matrix_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_public_route_family_matrix_truth",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _summary(module, **overrides):
    payload = {
        "public_route_family_contracts_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/public_route_family_contracts.rs"
        ).read_text(),
        "public_route_family_fixture": (
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
        ).read_text(),
        "app_rs": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "lib_rs": (REPO_ROOT / "rust/crates/api-shell/src/lib.rs").read_text(),
        "rust_public_api_mod": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
        ).read_text(),
        "rust_public_auth": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/auth.rs"
        ).read_text(),
        "rust_public_backup": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/backup.rs"
        ).read_text(),
        "rust_public_error_reports": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/error_reports.rs"
        ).read_text(),
        "rust_public_token_usage": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/token_usage.rs"
        ).read_text(),
        "rust_public_user_profiles": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/user_profiles.rs"
        ).read_text(),
        "rust_public_media": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/media.rs"
        ).read_text(),
        "rust_public_admin": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/admin.rs"
        ).read_text(),
        "python_main": (REPO_ROOT / "backend/app/main.py").read_text(),
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
        "entrypoint": (REPO_ROOT / "docker-entrypoint.sh").read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "broad_public_api_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_broad_public_api_blocker_truth.py"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_public_route_family_matrix_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "public_route_family_contract_catalog_ready": True,
        "rust_parity_surface_ready": True,
        "rust_public_routes_ready": True,
        "python_gateway_truth_ready": True,
        "manifest_and_broad_api_truth_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "public_route_family_matrix_truth_ready": True,
    }
    assert "phase 4 prep only" in summary["conclusion"].lower()


def test_fixture_claiming_memory_public_cutover_fails_audit():
    module = _load_module()
    fixture = (
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        public_route_family_fixture=fixture.replace(
            '"route_family": "/api/v1/memory",\n      "phase_f_batch": "F-D memory after Phase 2 table_fill/all and scheduler closure",\n      "python_router": "backend/app/routers/memory.py",\n      "rust_public_surface": "memory retrieve/table-fill error contracts plus vectors-only runtime/internal control-plane helpers plus unmounted vector list/page/detail, existing table-scheme list, and existing table-fill scheme list read prep in rust/crates/api-shell/src/public_api/memory.rs; no Rust public memory router",\n      "gateway_surface": "broad location /api/ -> DEFAULT_API_UPSTREAM",\n      "traffic_owner": "Python"',
            '"route_family": "/api/v1/memory",\n      "phase_f_batch": "F-D memory after Phase 2 table_fill/all and scheduler closure",\n      "python_router": "backend/app/routers/memory.py",\n      "rust_public_surface": "memory retrieve/table-fill error contracts plus vectors-only runtime/internal control-plane helpers plus unmounted vector list/page/detail, existing table-scheme list, and existing table-fill scheme list read prep in rust/crates/api-shell/src/public_api/memory.rs; no Rust public memory router",\n      "gateway_surface": "broad location /api/ -> DEFAULT_API_UPSTREAM",\n      "traffic_owner": "Rust"',
            1,
        ),
    )

    assert summary["stop_line"]["public_route_family_contract_catalog_ready"] is False
    assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_fixture_missing_restore_runtime_stop_line_fails_audit():
    module = _load_module()
    fixture = (
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        public_route_family_fixture=fixture.replace(
            "Exact restore trigger ingress is not restore runtime",
            "Exact restore trigger details are tracked elsewhere",
            1,
        ),
    )

    assert summary["stop_line"]["public_route_family_contract_catalog_ready"] is False
    assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_fixture_claiming_provider_model_prompt_public_cutover_fails_audit():
    module = _load_module()
    fixture = (
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        public_route_family_fixture=fixture.replace(
            '"route_family": "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models",\n      "phase_f_batch": "F-B model/prompt/provider CRUD with provider-validation security parity",\n      "python_router": "backend/app/routers/providers.py; backend/app/routers/prompts.py; backend/app/routers/prompt_schemes.py; backend/app/routers/model_presets.py; backend/app/routers/model_config.py",\n      "rust_public_surface": "provider/model/prompt/settings contract and policy helpers plus unmounted provider credential list/detail read prep in rust/crates/api-shell/src/public_api/providers.rs and prompt variables/template/block/scheme/bound-character/model-preset/settings-model read plus render-preview segment prep in rust/crates/api-shell/src/public_api/prompts.rs; no Rust public CRUD router",\n      "gateway_surface": "broad location /api/ -> DEFAULT_API_UPSTREAM",\n      "traffic_owner": "Python"',
            '"route_family": "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models",\n      "phase_f_batch": "F-B model/prompt/provider CRUD with provider-validation security parity",\n      "python_router": "backend/app/routers/providers.py; backend/app/routers/prompts.py; backend/app/routers/prompt_schemes.py; backend/app/routers/model_presets.py; backend/app/routers/model_config.py",\n      "rust_public_surface": "provider/model/prompt/settings contract and policy helpers plus unmounted provider credential list/detail read prep in rust/crates/api-shell/src/public_api/providers.rs and prompt variables/template/block/scheme/bound-character/model-preset/settings-model read plus render-preview segment prep in rust/crates/api-shell/src/public_api/prompts.rs; no Rust public CRUD router",\n      "gateway_surface": "broad location /api/ -> DEFAULT_API_UPSTREAM",\n      "traffic_owner": "Rust"',
            1,
        ),
    )

    assert summary["stop_line"]["public_route_family_contract_catalog_ready"] is False
    assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_app_missing_route_family_parity_payload_fails_audit():
    module = _load_module()
    app_rs = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        app_rs=app_rs.replace(
            "pub public_route_family_migration_contracts: PublicRouteFamilyMigrationContracts",
            "pub public_route_family_contracts: PublicRouteFamilyMigrationContracts",
            1,
        ),
    )

    assert summary["stop_line"]["rust_parity_surface_ready"] is False
    assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_media_public_handler_prep_missing_query_guard_fails_audit():
    module = _load_module()
    media_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/media.rs").read_text()
    for sentinel in (
        "media_asset_public_handler_prep_is_read_only_query_shape",
        "media_asset_public_handler_prep_lookup_query_is_read_only_query_shape",
        "FROM media_assets WHERE id = $1 AND user_id = $2",
    ):
        summary = _summary(
            module,
            rust_public_media=media_rs.replace(
                sentinel,
                "media_asset_public_handler_prep_query_shape_removed",
            ),
        )

        assert summary["details"]["rust_public_routes"][
            "rust_public_route_sources_keep_restore_and_storage_nonclaims"
        ] is False
        assert summary["stop_line"]["rust_public_routes_ready"] is False
        assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_media_public_handler_prep_missing_db_boundary_guard_fails_audit():
    module = _load_module()
    media_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/media.rs").read_text()
    for sentinel in (
        "list_media_assets_valid_request_reaches_db_pool_boundary",
        "lookup_media_asset_valid_request_reaches_db_pool_boundary",
    ):
        summary = _summary(
            module,
            rust_public_media=media_rs.replace(
                sentinel,
                "media_db_boundary_guard_removed",
                1,
            ),
        )

        assert summary["details"]["rust_public_routes"][
            "rust_public_route_sources_keep_restore_and_storage_nonclaims"
        ] is False
        assert summary["stop_line"]["rust_public_routes_ready"] is False
        assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_admin_public_handler_prep_missing_db_boundary_guard_fails_audit():
    module = _load_module()
    admin_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/admin.rs").read_text()
    for sentinel in (
        "read_system_settings_valid_request_reaches_db_pool_boundary",
        "read_admin_audit_logs_valid_request_reaches_db_pool_boundary",
        "read_error_log_stats_valid_request_reaches_db_pool_boundary",
        "read_error_log_valid_request_reaches_db_pool_boundary",
        "read_error_logs_valid_request_reaches_db_pool_boundary",
        "read_admin_stats_valid_request_reaches_db_pool_boundary",
        "read_admin_user_valid_request_reaches_db_pool_boundary",
        "read_admin_users_valid_request_reaches_db_pool_boundary",
        "read_admin_model_presets_valid_request_reaches_db_pool_boundary",
        "read_admin_model_preset_valid_request_reaches_db_pool_boundary",
        "read_admin_model_task_defaults_valid_request_reaches_db_pool_boundary",
        "read_admin_model_task_default_valid_request_reaches_db_pool_boundary",
    ):
        summary = _summary(
            module,
            rust_public_admin=admin_rs.replace(
                sentinel,
                "admin_db_boundary_guard_removed",
                1,
            ),
        )

        assert summary["details"]["rust_public_routes"][
            "rust_public_route_sources_keep_restore_and_storage_nonclaims"
        ] is False
        assert summary["stop_line"]["rust_public_routes_ready"] is False
        assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_admin_public_handler_prep_missing_read_only_guard_fails_audit():
    module = _load_module()
    admin_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/admin.rs").read_text()
    for sentinel in (
        "admin_system_settings_public_handler_prep_is_read_only_query_shape",
        "admin_audit_log_public_handler_prep_is_read_only_query_shape",
        "error_log_stats_public_handler_prep_is_read_only_query_shape",
        "error_log_detail_public_handler_prep_is_read_only_query_shape",
        "admin_stats_public_handler_prep_is_read_only_query_shape",
        "admin_user_detail_public_handler_prep_is_read_only_query_shape",
        "admin_user_list_public_handler_prep_is_read_only_query_shape",
        "admin_model_preset_public_handler_prep_is_read_only_query_shape",
        "admin_model_task_default_public_handler_prep_is_read_only_query_shape",
    ):
        summary = _summary(
            module,
            rust_public_admin=admin_rs.replace(
                sentinel,
                "admin_read_only_guard_removed",
                1,
            ),
        )

        assert summary["details"]["rust_public_routes"][
            "rust_public_route_sources_keep_restore_and_storage_nonclaims"
        ] is False
        assert summary["stop_line"]["rust_public_routes_ready"] is False
        assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_error_log_public_handler_prep_missing_read_only_guard_fails_audit():
    module = _load_module()
    admin_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/admin.rs").read_text()
    summary = _summary(
        module,
        rust_public_admin=admin_rs.replace(
            "error_log_list_public_handler_prep_is_read_only_query_shape",
            "error_log_list_public_handler_prep_query_shape_removed",
            1,
        ),
    )

    assert summary["details"]["rust_public_routes"][
        "rust_public_route_sources_keep_restore_and_storage_nonclaims"
    ] is False
    assert summary["stop_line"]["rust_public_routes_ready"] is False
    assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_token_usage_public_handler_missing_db_boundary_guard_fails_audit():
    module = _load_module()
    token_usage_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/token_usage.rs"
    ).read_text()
    for sentinel in (
        "token_history_valid_request_reaches_db_pool_boundary",
        "token_summary_valid_request_reaches_db_pool_boundary",
    ):
        summary = _summary(
            module,
            rust_public_token_usage=token_usage_rs.replace(
                sentinel,
                "token_usage_db_boundary_guard_removed",
                1,
            ),
        )

        assert summary["details"]["rust_public_routes"][
            "rust_public_route_sources_keep_restore_and_storage_nonclaims"
        ] is False
        assert summary["stop_line"]["rust_public_routes_ready"] is False
        assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_adding_rust_public_memory_route_without_matrix_update_fails_audit():
    module = _load_module()
    public_mod = (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text()
    summary = _summary(
        module,
        rust_public_api_mod=public_mod.replace(
            '        .route("/api/v1/data/backups", get(backup::get_backup_list))',
            '        .route("/api/v1/memory", get(backup::get_backup_list))\n        .route("/api/v1/data/backups", get(backup::get_backup_list))',
            1,
        ),
    )

    assert summary["stop_line"]["rust_public_routes_ready"] is False
    assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_python_main_removing_conversations_mount_fails_audit():
    module = _load_module()
    python_main = (REPO_ROOT / "backend/app/main.py").read_text()
    summary = _summary(
        module,
        python_main=python_main.replace(
            "app.include_router(conversations.router)",
            "app.include_router(removed_conversations.router)",
            1,
        ),
    )

    assert summary["stop_line"]["python_gateway_truth_ready"] is False
    assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_readme_missing_route_family_matrix_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_public_route_family_matrix_truth.py`",
            "`removed_public_route_family_matrix_truth.py`",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_verification_missing_route_family_matrix_command_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "python3 scripts/audit_backend_rust_public_route_family_matrix_truth.py --artifacts-dir .omx/artifacts/public-route-family-matrix-truth-audit",
            "python3 scripts/removed_public_route_family_matrix_truth.py --artifacts-dir .omx/artifacts/public-route-family-matrix-truth-audit",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False
