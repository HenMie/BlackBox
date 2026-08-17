from __future__ import annotations

import json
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
        "rust_public_diary": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/diary.rs"
        ).read_text(),
        "rust_public_moments": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/moments.rs"
        ).read_text(),
        "rust_public_admin": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/admin.rs"
        ).read_text(),
        "rust_public_conversations": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/conversations.rs"
        ).read_text()
        + "\n"
        + (
            REPO_ROOT
            / "rust/crates/api-shell/src/public_api/structured_messages.rs"
        ).read_text(),
        "rust_public_calendar": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/calendar.rs"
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
    assert "after broad /api rust-default cutover" in summary["conclusion"].lower()
    assert summary["route_family_owner_transfer_current"] == {
        "route_family_owner_transfer_current_ready": False,
        "all_route_families_transfer_ready": False,
        "route_family_dependency_chain_ready": False,
        "route_family_rollback_ready": False,
        "route_family_nonclaims_preserved": False,
    }


def _route_family_owner_transfer_summary(
    module,
    *,
    family_overrides: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    family_status = {"ready": True, "evidence_ref": "route-family/family.json"}
    route_families = {
        route_family: dict(family_status)
        for route_family in module.EXPECTED_ROUTE_FAMILIES
    }
    if family_overrides:
        for route_family, overrides in family_overrides.items():
            route_families[route_family].update(overrides)
    return {
        "route_families": route_families,
        "stop_line": stop_line
        or {
            "route_family_owner_transfer_ready": True,
            "public_route_family_matrix_ready": True,
            "route_owner_manifest_approval_ready": True,
            "runtime_scheduler_handoff_ready": True,
            "storage_artifact_handoff_ready": True,
            "shadow_review_approval_ready": True,
            "route_family_rollback_drill_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
    }


def test_route_family_owner_transfer_summary_can_satisfy_future_transfer_only():
    module = _load_module()
    summary = _summary(
        module,
        route_family_owner_transfer_summary=_route_family_owner_transfer_summary(
            module
        ),
    )

    assert summary["route_family_owner_transfer_current"] == {
        "route_family_owner_transfer_current_ready": True,
        "all_route_families_transfer_ready": True,
        "route_family_dependency_chain_ready": True,
        "route_family_rollback_ready": True,
        "route_family_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is True
    assert "after broad /api rust-default cutover" in summary["conclusion"].lower()


def test_route_family_owner_transfer_summary_rejects_missing_family_evidence():
    module = _load_module()
    summary = _summary(
        module,
        route_family_owner_transfer_summary=_route_family_owner_transfer_summary(
            module,
            family_overrides={
                "/api/v1/memory": {"ready": True, "evidence_ref": ""}
            },
        ),
    )

    assert summary["route_family_owner_transfer_current"][
        "all_route_families_transfer_ready"
    ] is False
    assert summary["route_family_owner_transfer_current"][
        "route_family_owner_transfer_current_ready"
    ] is False
    assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is True


def test_route_family_owner_transfer_summary_rejects_missing_storage_dependency():
    module = _load_module()
    summary = _summary(
        module,
        route_family_owner_transfer_summary=_route_family_owner_transfer_summary(
            module,
            stop_line={
                "route_family_owner_transfer_ready": True,
                "public_route_family_matrix_ready": True,
                "route_owner_manifest_approval_ready": True,
                "runtime_scheduler_handoff_ready": True,
                "storage_artifact_handoff_ready": False,
                "shadow_review_approval_ready": True,
                "route_family_rollback_drill_ready": True,
            },
        ),
    )

    assert summary["route_family_owner_transfer_current"][
        "route_family_dependency_chain_ready"
    ] is False
    assert summary["route_family_owner_transfer_current"][
        "route_family_owner_transfer_current_ready"
    ] is False
    assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is True


def test_route_family_owner_transfer_summary_rejects_python_retirement_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        route_family_owner_transfer_summary=_route_family_owner_transfer_summary(
            module,
            non_claims=["Route-family owner transfer proves Python retirement."],
        ),
    )

    assert summary["route_family_owner_transfer_current"][
        "route_family_nonclaims_preserved"
    ] is False
    assert summary["route_family_owner_transfer_current"][
        "route_family_owner_transfer_current_ready"
    ] is False
    assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is True


def test_fixture_claiming_memory_public_cutover_fails_audit():
    module = _load_module()
    fixture = json.loads(
        (
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
        ).read_text()
    )
    memory = next(
        row for row in fixture["contracts"] if row["route_family"] == "/api/v1/memory"
    )
    memory["traffic_owner"] = "Rust"
    summary = _summary(module, public_route_family_fixture=json.dumps(fixture))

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
            "Restore/import runtime closeout residuals are not migrated just because public /api/v1/data ingress is no longer mounted in Python FastAPI and exact backup/export/restore/import triggers can land on Rust.",
            "Exact restore trigger details are tracked elsewhere",
            1,
        ),
    )

    assert summary["stop_line"]["public_route_family_contract_catalog_ready"] is False
    assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_fixture_claiming_provider_model_prompt_public_cutover_fails_audit():
    module = _load_module()
    fixture = json.loads(
        (
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
        ).read_text()
    )
    provider = next(
        row
        for row in fixture["contracts"]
        if row["route_family"]
        == "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models"
    )
    provider["traffic_owner"] = "Rust"
    summary = _summary(module, public_route_family_fixture=json.dumps(fixture))

    assert summary["stop_line"]["public_route_family_contract_catalog_ready"] is False
    assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_fixture_claiming_provider_model_prompt_gateway_exception_fails_audit():
    module = _load_module()
    fixture = json.loads(
        (
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
        ).read_text()
    )
    provider = next(
        row
        for row in fixture["contracts"]
        if row["route_family"]
        == "/api/v1/providers/credentials + /api/v1/prompts + /api/v1/prompt-schemes + /api/v1/model-presets + /api/v1/settings/models"
    )
    provider["gateway_surface"] = "location ^~ /api/v1/prompts -> RUST_API_UPSTREAM"
    summary = _summary(module, public_route_family_fixture=json.dumps(fixture))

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


def test_media_public_sidecar_missing_query_guard_fails_audit():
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


def test_media_public_sidecar_missing_db_boundary_guard_fails_audit():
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
        "admin_system_settings_public_handler_prep_has_default_and_update_queries",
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


def test_conversation_public_handler_prep_missing_db_boundary_guard_fails_audit():
    module = _load_module()
    conversations_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/conversations.rs"
    ).read_text()
    for sentinel in (
        "list_conversations_valid_request_reaches_db_pool_boundary",
        "get_conversation_valid_request_reaches_db_pool_boundary",
        "list_messages_valid_request_reaches_db_pool_boundary",
        "list_branches_valid_request_reaches_db_pool_boundary",
    ):
        summary = _summary(
            module,
            rust_public_conversations=conversations_rs.replace(
                sentinel,
                "conversation_db_boundary_guard_removed",
                1,
            ),
        )

        assert summary["details"]["rust_public_routes"][
            "rust_public_route_sources_keep_restore_and_storage_nonclaims"
        ] is False
        assert summary["stop_line"]["rust_public_routes_ready"] is False
        assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_calendar_anniversary_public_handler_missing_db_boundary_guard_fails_audit():
    module = _load_module()
    calendar_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/calendar.rs"
    ).read_text()
    for sentinel in (
        "create_anniversary_valid_request_reaches_db_pool_boundary",
        "update_anniversary_valid_request_reaches_db_pool_boundary",
        "delete_anniversary_valid_request_reaches_db_pool_boundary",
    ):
        summary = _summary(
            module,
            rust_public_calendar=calendar_rs.replace(
                sentinel,
                "calendar_anniversary_db_boundary_guard_removed",
                1,
            ),
        )

        assert summary["details"]["rust_public_routes"][
            "rust_public_route_sources_keep_restore_and_storage_nonclaims"
        ] is False
        assert summary["stop_line"]["rust_public_routes_ready"] is False
        assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_adding_rust_public_conversation_write_route_fails_audit():
    module = _load_module()
    public_mod = (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text()
    summary = _summary(
        module,
        rust_public_api_mod=public_mod
        + '\n.route("/api/v1/conversations/{conversation_id}/messages", post(conversations::list_messages))\n',
    )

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


def test_adding_rust_public_memory_write_route_fails_audit():
    module = _load_module()
    public_mod = (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text()
    summary = _summary(
        module,
        rust_public_api_mod=public_mod
        + '\n.route("/api/v1/memory/vectors/{character_id}", post(memory::list_vectors))\n',
    )

    assert summary["stop_line"]["rust_public_routes_ready"] is False
    assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_adding_rust_public_media_write_route_fails_audit():
    module = _load_module()
    public_mod = (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text()
    summary = _summary(
        module,
        rust_public_api_mod=public_mod
        + '\n.route("/api/v1/media/upload", post(media::list_media_assets))\n',
    )

    assert summary["stop_line"]["rust_public_routes_ready"] is False
    assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_adding_unsupported_rust_public_diary_or_moments_route_fails_audit():
    module = _load_module()
    public_mod = (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text()
    for route in (
        '\n.route("/api/v1/diary/generate", post(diary::get_diary_by_date))\n',
        '\n.route("/api/v1/moments/generate", post(moments::get_moments_feed))\n',
    ):
        summary = _summary(module, rust_public_api_mod=public_mod + route)

        assert summary["stop_line"]["rust_public_routes_ready"] is False
        assert summary["stop_line"]["public_route_family_matrix_truth_ready"] is False


def test_python_main_readding_conversations_mount_fails_audit():
    module = _load_module()
    python_main = (REPO_ROOT / "backend/app/main.py").read_text()
    assert "app.include_router(conversations.router)" not in python_main
    summary = _summary(
        module,
        python_main=python_main + "\napp.include_router(conversations.router)\n",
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
