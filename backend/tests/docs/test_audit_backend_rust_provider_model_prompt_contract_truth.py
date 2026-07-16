from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_provider_model_prompt_contract_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_provider_model_prompt_contract_truth",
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
        "fixture": module._read_json(module.CONTRACT_FIXTURE),
        "contracts_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/provider_model_prompt_contracts.rs"
        ).read_text(),
        "app_rs": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "lib_rs": (REPO_ROOT / "rust/crates/api-shell/src/lib.rs").read_text(),
        "rust_public_api_mod": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
        ).read_text(),
        "prompts_public_api_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/prompts.rs"
        ).read_text(),
        "providers_public_api_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/providers.rs"
        ).read_text(),
        "python_main": (REPO_ROOT / "backend/app/main.py").read_text(),
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
        "entrypoint": (REPO_ROOT / "docker-entrypoint.sh").read_text(),
        "rust_candidate_write": (
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        "provider_validation_service": (
            REPO_ROOT / "backend/app/services/provider_validation.py"
        ).read_text(),
        "rust_provider_validation": (
            REPO_ROOT / "rust/crates/provider-gateway/src/validation.rs"
        ).read_text(),
        "public_route_family_fixture": module._read_json(module.PUBLIC_ROUTE_FAMILY_FIXTURE),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_provider_model_prompt_contract_truth_audit_is_ready_and_nonclaim():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "contract_fixture_ready": True,
        "rust_contract_surface_ready": True,
        "python_gateway_boundary_ready": True,
        "provider_credentials_public_gateway_slice_ready": True,
        "prompt_model_public_sidecars_ready": True,
        "helper_security_truth_ready": True,
        "route_matrix_manifest_ready": True,
        "docs_index_ready": True,
        "provider_model_prompt_contract_truth_ready": True,
    }
    assert "not broad public /api cutover" in summary["non_claims"]
    assert "F-B provider credential CRUD/official-validation exception plus residual model/prompt/settings prep only" in summary[
        "conclusion"
    ]
    assert "public HTTPS-only" in summary["conclusion"]
    assert summary["checks"]["provider_credentials_public_handler_prep"][
        "rust_provider_credentials_public_gateway_slice_is_registered_and_guarded"
    ] is True
    assert summary["checks"]["prompt_variables_public_handler_prep"][
        "rust_prompt_model_public_sidecars_are_registered_and_guarded"
    ] is True
    assert summary["provider_model_prompt_current"] == {
        "provider_model_prompt_current_ready": False,
        "provider_credential_gateway_current_ready": False,
        "prompt_model_gateway_current_ready": False,
        "security_boundary_current_ready": False,
        "provider_model_prompt_dependency_chain_ready": False,
        "provider_model_prompt_nonclaims_preserved": False,
    }


def _provider_model_prompt_summary(
    *,
    provider_credential_gateway_slice: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "provider_credential_gateway_slice": provider_credential_gateway_slice
        or {
            "ready": True,
            "evidence_ref": "provider-model-prompt/provider-gateway-slice.json",
        },
        "prompt_model_gateway_sidecars": {
            "ready": True,
            "evidence_ref": "provider-model-prompt/prompt-model-sidecars.json",
        },
        "security_boundary": {
            "ready": True,
            "evidence_ref": "provider-model-prompt/security-boundary.json",
        },
        "stop_line": stop_line
        or {
            "provider_model_prompt_contract_truth_ready": True,
            "broad_api_default_unchanged": True,
            "storage_artifact_handoff_blocked": True,
            "residual_prompt_model_writes_python_owned": True,
        },
        "non_claims": non_claims
        or [
            "not broad public /api cutover",
            "not full Python retirement",
            "not Phase 5 decommission",
            "not admin model-preset/admin task-default widening",
            "not conversations/chat ownership",
            "not memory runtime ownership",
            "not media/storage ownership",
            "not scheduler/runtime handoff",
            "not approval/review closure",
        ],
    }


def test_provider_model_prompt_summary_can_satisfy_current_gate_only():
    module = _load_module()
    summary = _summary(
        module,
        provider_model_prompt_summary=_provider_model_prompt_summary(),
    )

    assert summary["provider_model_prompt_current"] == {
        "provider_model_prompt_current_ready": True,
        "provider_credential_gateway_current_ready": True,
        "prompt_model_gateway_current_ready": True,
        "security_boundary_current_ready": True,
        "provider_model_prompt_dependency_chain_ready": True,
        "provider_model_prompt_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["provider_model_prompt_contract_truth_ready"] is True
    assert "public HTTPS-only" in summary["conclusion"]


def test_provider_model_prompt_summary_rejects_missing_provider_gateway_evidence():
    module = _load_module()
    summary = _summary(
        module,
        provider_model_prompt_summary=_provider_model_prompt_summary(
            provider_credential_gateway_slice={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["provider_model_prompt_current"][
        "provider_credential_gateway_current_ready"
    ] is False
    assert summary["provider_model_prompt_current"][
        "provider_model_prompt_current_ready"
    ] is False
    assert summary["stop_line"]["provider_model_prompt_contract_truth_ready"] is True


def test_provider_model_prompt_summary_rejects_missing_residual_write_dependency():
    module = _load_module()
    summary = _summary(
        module,
        provider_model_prompt_summary=_provider_model_prompt_summary(
            stop_line={
                "provider_model_prompt_contract_truth_ready": True,
                "broad_api_default_unchanged": True,
                "storage_artifact_handoff_blocked": True,
                "residual_prompt_model_writes_python_owned": False,
            },
        ),
    )

    assert summary["provider_model_prompt_current"][
        "provider_model_prompt_dependency_chain_ready"
    ] is False
    assert summary["provider_model_prompt_current"][
        "provider_model_prompt_current_ready"
    ] is False
    assert summary["stop_line"]["provider_model_prompt_contract_truth_ready"] is True


def test_provider_model_prompt_summary_rejects_broad_api_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        provider_model_prompt_summary=_provider_model_prompt_summary(
            non_claims=[
                "Provider/model/prompt sidecars prove broad public /api cutover."
            ],
        ),
    )

    assert summary["provider_model_prompt_current"][
        "provider_model_prompt_nonclaims_preserved"
    ] is False
    assert summary["provider_model_prompt_current"][
        "provider_model_prompt_current_ready"
    ] is False
    assert summary["stop_line"]["provider_model_prompt_contract_truth_ready"] is True


def test_provider_model_prompt_contract_truth_rejects_full_cutover_claim():
    module = _load_module()
    fixture = module._read_json(module.CONTRACT_FIXTURE)
    fixture["surfaces"][0]["traffic_owner"] = "Rust"
    fixture["surfaces"][0]["db_write_owner"] = "Rust"
    summary = _summary(module, fixture=fixture)

    assert summary["checks"]["contract_fixture"][
        "fixture_records_retired_python_rollback_surfaces_not_cutover"
    ] is False
    assert summary["stop_line"]["contract_fixture_ready"] is False


def test_provider_model_prompt_contract_truth_rejects_widened_base_url_security():
    module = _load_module()
    fixture = module._read_json(module.CONTRACT_FIXTURE)
    fixture["surfaces"][0]["safety_guards"][0] = (
        "provider credential validation accepts caller-supplied custom base_url"
    )
    summary = _summary(module, fixture=fixture)

    assert summary["checks"]["contract_fixture"][
        "fixture_preserves_provider_validation_security_guards"
    ] is False
    assert summary["stop_line"]["contract_fixture_ready"] is False


def test_provider_model_prompt_contract_truth_rejects_gateway_exception():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    injected = nginx_conf.replace(
        "        location /api/ {",
        "        location ^~ /api/v1/prompts { proxy_pass http://${RUST_API_UPSTREAM}; }\n"
        "        location /api/ {",
        1,
    )
    summary = _summary(module, nginx_conf=injected)

    assert summary["checks"]["python_gateway_boundary"][
        "gateway_keeps_f_b_traffic_on_default_python_lane"
    ] is False
    assert summary["stop_line"]["python_gateway_boundary_ready"] is False


def test_provider_model_prompt_contract_truth_requires_prompt_variables_exact_exception():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    summary = _summary(
        module,
        nginx_conf=nginx_conf.replace(
            "        location = /api/v1/prompts/variables {",
            "        location = /api/v1/prompts/variables-missing {",
            1,
        ),
    )

    assert summary["checks"]["python_gateway_boundary"][
        "gateway_keeps_f_b_traffic_on_default_python_lane"
    ] is False
    assert summary["stop_line"]["python_gateway_boundary_ready"] is False


def test_provider_model_prompt_contract_truth_requires_model_preset_validate_regex():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    summary = _summary(
        module,
        nginx_conf=nginx_conf.replace(
            "location ~ \"^/api/v1/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/validate$\" {",
            "location ~ \"^/api/v1/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/validate$\" {",
            1,
        ),
    )

    assert summary["checks"]["python_gateway_boundary"][
        "gateway_keeps_f_b_traffic_on_default_python_lane"
    ] is False
    assert summary["stop_line"]["python_gateway_boundary_ready"] is False


def test_provider_model_prompt_contract_truth_rejects_wrong_rust_public_read_handler():
    module = _load_module()
    public_mod = (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text()
    injected = public_mod.replace(
        "get(providers::list_credentials)",
        "get(backup::get_backup_list)",
        1,
    )
    summary = _summary(module, rust_public_api_mod=injected)

    assert summary["checks"]["python_gateway_boundary"][
        "rust_public_api_registers_f_b_residual_sidecars"
    ] is False
    assert summary["stop_line"]["python_gateway_boundary_ready"] is False




def test_provider_model_prompt_contract_truth_rejects_provider_validate_route_wrong_handler():
    module = _load_module()
    public_mod = (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text()
    summary = _summary(
        module,
        rust_public_api_mod=public_mod.replace(
            "post(providers::validate_credential)",
            "post(prompts::validate_model_preset)",
            1,
        ),
    )

    assert summary["checks"]["provider_credentials_public_handler_prep"][
        "rust_provider_credentials_public_gateway_slice_is_registered_and_guarded"
    ] is False
    assert summary["stop_line"]["provider_credentials_public_gateway_slice_ready"] is False


def test_provider_model_prompt_contract_truth_rejects_missing_provider_db_boundary_guard():
    module = _load_module()
    providers_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/providers.rs"
    ).read_text()
    for sentinel in (
        "provider_credential_detail_valid_request_reaches_db_pool_boundary",
        "provider_credentials_valid_request_reaches_db_pool_boundary",
        "provider_credential_write_sidecar_valid_requests_reach_db_pool_boundary",
    ):
        summary = _summary(
            module,
            providers_public_api_rs=providers_rs.replace(
                sentinel,
                "provider_credentials_db_boundary_guard_removed",
                1,
            ),
        )

        assert summary["checks"]["provider_credentials_public_handler_prep"][
            "rust_provider_credentials_public_gateway_slice_is_registered_and_guarded"
        ] is False
        assert summary["stop_line"]["provider_credentials_public_gateway_slice_ready"] is False


def test_provider_model_prompt_contract_truth_rejects_missing_provider_read_only_guard():
    module = _load_module()
    providers_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/providers.rs"
    ).read_text()
    summary = _summary(
        module,
        providers_public_api_rs=providers_rs.replace(
            "provider_credentials_public_handler_prep_is_read_only_query_shape",
            "provider_credentials_public_handler_prep_read_only_guard_removed",
            1,
        ),
    )

    assert summary["checks"]["provider_credentials_public_handler_prep"][
        "rust_provider_credentials_public_gateway_slice_is_registered_and_guarded"
    ] is False
    assert summary["stop_line"]["provider_credentials_public_gateway_slice_ready"] is False


def test_provider_model_prompt_contract_truth_rejects_missing_provider_contract_shape_guard():
    module = _load_module()
    providers_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/providers.rs"
    ).read_text()
    for sentinel in (
        "provider_credentials_public_handler_prep_matches_read_contract_shape",
        "provider_credential_write_sidecar_validators_match_python_schema_bounds",
        "provider_credential_write_sidecar_preserves_secret_write_shape",
    ):
        summary = _summary(
            module,
            providers_public_api_rs=providers_rs.replace(
                sentinel,
                "provider_credentials_contract_shape_guard_removed",
                1,
            ),
        )

        assert summary["checks"]["provider_credentials_public_handler_prep"][
            "rust_provider_credentials_public_gateway_slice_is_registered_and_guarded"
        ] is False
        assert summary["stop_line"]["provider_credentials_public_gateway_slice_ready"] is False


def test_provider_model_prompt_contract_truth_allows_prompt_template_block_scheme_write_sidecars():
    module = _load_module()
    summary = _summary(module)

    assert summary["checks"]["prompt_variables_public_handler_prep"][
        "rust_prompt_model_public_sidecars_are_registered_and_guarded"
    ] is True
    assert summary["stop_line"]["prompt_model_public_sidecars_ready"] is True


@pytest.mark.parametrize(
    ("route_path", "method_expr", "handler_expr"),
    [
        ("/api/v1/model-presets", "post", "prompts::create_model_preset"),
        ("/api/v1/model-presets/{preset_id}", "patch", "prompts::update_model_preset"),
    ],
)
def test_provider_model_prompt_contract_truth_allows_public_model_preset_write_route_mount(
    route_path: str,
    method_expr: str,
    handler_expr: str,
):
    module = _load_module()
    public_mod = (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text()
    summary = _summary(
        module,
        rust_public_api_mod=public_mod + f'\n.route("{route_path}", {method_expr}({handler_expr}))\n',
    )

    assert summary["checks"]["prompt_variables_public_handler_prep"][
        "rust_prompt_model_public_sidecars_are_registered_and_guarded"
    ] is True
    assert summary["stop_line"]["prompt_model_public_sidecars_ready"] is True


def test_provider_model_prompt_contract_truth_rejects_missing_prompt_db_boundary_guard():
    module = _load_module()
    prompts_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/prompts.rs").read_text()
    for sentinel in (
        "prompt_template_blocks_valid_request_reaches_db_pool_boundary",
        "prompt_template_bound_characters_valid_request_reaches_db_pool_boundary",
        "prompt_templates_valid_request_reaches_db_pool_boundary",
        "prompt_scheme_bound_characters_valid_request_reaches_db_pool_boundary",
        "prompt_schemes_valid_request_reaches_db_pool_boundary",
        "prompt_scheme_write_sidecar_valid_requests_reach_db_pool_boundary",
        "model_presets_valid_request_reaches_db_pool_boundary",
        "model_preset_validate_gateway_valid_request_reaches_db_pool_boundary",
        "settings_models_valid_request_reaches_db_pool_boundary",
        "settings_model_write_sidecar_valid_request_reaches_db_pool_boundary",
        "prompt_render_preview_valid_request_reaches_db_pool_boundary",
    ):
        summary = _summary(
            module,
            prompts_public_api_rs=prompts_rs.replace(
                sentinel,
                "prompt_model_db_boundary_guard_removed",
                1,
            ),
        )

        assert summary["checks"]["prompt_variables_public_handler_prep"][
            "rust_prompt_model_public_sidecars_are_registered_and_guarded"
        ] is False
        assert summary["stop_line"]["prompt_model_public_sidecars_ready"] is False


def test_provider_model_prompt_contract_truth_rejects_missing_prompt_model_contract_shape_guard():
    module = _load_module()
    prompts_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/prompts.rs").read_text()
    for sentinel in (
        "prompt_template_public_handler_prep_matches_read_contract_shape",
        "prompt_bound_character_public_handler_prep_matches_character_response_shape",
        "prompt_scheme_public_handler_prep_matches_read_contract_shape",
        "prompt_scheme_write_sidecar_validators_match_python_schema_bounds",
        "model_preset_public_handler_prep_matches_read_contract_shape",
        "model_preset_validate_gateway_preserves_security_plan_semantics",
        "settings_model_public_handler_prep_matches_follow_admin_shape",
        "settings_model_public_handler_prep_matches_custom_preset_shape",
        "settings_model_write_sidecar_validators_match_python_schema_bounds",
    ):
        summary = _summary(
            module,
            prompts_public_api_rs=prompts_rs.replace(
                sentinel,
                "prompt_model_contract_shape_guard_removed",
                1,
            ),
        )

        assert summary["checks"]["prompt_variables_public_handler_prep"][
            "rust_prompt_model_public_sidecars_are_registered_and_guarded"
        ] is False
        assert summary["stop_line"]["prompt_model_public_sidecars_ready"] is False


def test_provider_model_prompt_contract_truth_rejects_missing_prompt_model_semantic_guard():
    module = _load_module()
    prompts_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/prompts.rs").read_text()
    for sentinel in (
        "prompt_variables_public_handler_prep_returns_shared_catalog",
        "prompt_variables_public_handler_prep_ignores_legacy_scope_like_python",
        "prompt_template_public_handler_prep_counts_scheme_first_then_legacy_bindings",
        "prompt_template_public_handler_prep_does_not_fallback_when_scheme_mapping_missing",
        "prompt_scheme_public_handler_prep_counts_scheme_bindings_by_scope_columns",
        "prompt_bound_character_public_handler_prep_uses_scope_specific_scheme_columns",
        "model_preset_public_handler_prep_marks_user_owned_rows_non_global",
        "settings_model_write_sidecar_validates_task_preset_compatibility",
        "prompt_render_preview_public_handler_prep_supports_parameterized_variables",
        "prompt_render_preview_public_handler_prep_keeps_non_python_regex_placeholders_as_text",
    ):
        summary = _summary(
            module,
            prompts_public_api_rs=prompts_rs.replace(
                sentinel,
                "prompt_model_semantic_guard_removed",
                1,
            ),
        )

        assert summary["checks"]["prompt_variables_public_handler_prep"][
            "rust_prompt_model_public_sidecars_are_registered_and_guarded"
        ] is False
        assert summary["stop_line"]["prompt_model_public_sidecars_ready"] is False


@pytest.mark.parametrize(
    ("function_name", "guard"),
    [
        (
            "create_template",
            "ensure_accessible_model_preset_reference(pool, user.id, body.model_preset_id).await?;",
        ),
        (
            "update_template",
            "ensure_accessible_model_preset_reference(pool, user.id, next_model_preset_id).await?;",
        ),
        (
            "duplicate_template",
            "ensure_accessible_model_preset_reference(pool, user.id, src.model_preset_id).await?;",
        ),
        (
            "create_scheme",
            "ensure_accessible_model_preset_reference(pool, user.id, body.model_preset_id).await?;",
        ),
        (
            "update_scheme",
            "ensure_accessible_model_preset_reference(pool, user.id, next_model_preset_id).await?;",
        ),
        (
            "render_preview",
            "load_preview_token_context(pool, user.id, template.model_preset_id).await?;",
        ),
    ],
)
def test_provider_model_prompt_contract_truth_rejects_missing_preset_access_guard(
    function_name: str,
    guard: str,
):
    module = _load_module()
    prompts_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/prompts.rs").read_text()
    function_block = module._rust_function_block(prompts_rs, function_name)
    assert guard in function_block
    mutated_block = function_block.replace(
        guard,
        "prompt_model_preset_access_guard_removed();",
        1,
    )
    summary = _summary(
        module,
        prompts_public_api_rs=prompts_rs.replace(function_block, mutated_block, 1),
    )

    assert summary["checks"]["prompt_variables_public_handler_prep"][
        "rust_prompt_model_preset_references_are_access_scoped_before_side_effects"
    ] is False
    assert summary["stop_line"]["prompt_model_public_sidecars_ready"] is False


def test_provider_model_prompt_contract_truth_rejects_preset_guard_after_insert():
    module = _load_module()
    prompts_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/prompts.rs").read_text()
    create_block = module._rust_function_block(prompts_rs, "create_template")
    guard = (
        "    ensure_accessible_model_preset_reference(pool, user.id, body.model_preset_id)"
        ".await?;\n"
    )
    moved_block = create_block.replace(guard, "", 1).replace(
        "    Ok((\n",
        guard + "    Ok((\n",
        1,
    )
    summary = _summary(
        module,
        prompts_public_api_rs=prompts_rs.replace(create_block, moved_block, 1),
    )

    assert summary["checks"]["prompt_variables_public_handler_prep"][
        "rust_prompt_model_preset_references_are_access_scoped_before_side_effects"
    ] is False


def test_provider_model_prompt_contract_truth_rejects_write_before_preset_guard():
    module = _load_module()
    prompts_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/prompts.rs").read_text()
    create_block = module._rust_function_block(prompts_rs, "create_template")
    mutated_block = create_block.replace(
        "    let pool = db_pool(&state)?;\n",
        "    let pool = db_pool(&state)?;\n"
        '    sqlx::query("DELETE FROM prompt_templates WHERE user_id = $1")\n'
        "        .bind(user.id)\n"
        "        .execute(pool)\n"
        "        .await?;\n",
        1,
    )
    assert mutated_block != create_block
    summary = _summary(
        module,
        prompts_public_api_rs=prompts_rs.replace(create_block, mutated_block, 1),
    )

    assert summary["checks"]["prompt_variables_public_handler_prep"][
        "rust_prompt_model_preset_references_are_access_scoped_before_side_effects"
    ] is False


def test_provider_model_prompt_contract_truth_rejects_swapped_preset_query_bindings():
    module = _load_module()
    prompts_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/prompts.rs").read_text()
    loader = module._rust_function_block(prompts_rs, "load_accessible_model_preset")
    swapped_loader = loader.replace(
        ".bind(preset_id)\n        .bind(user_id)",
        ".bind(user_id)\n        .bind(preset_id)",
        1,
    )
    assert swapped_loader != loader
    summary = _summary(
        module,
        prompts_public_api_rs=prompts_rs.replace(loader, swapped_loader, 1),
    )

    assert summary["checks"]["prompt_variables_public_handler_prep"][
        "rust_prompt_model_preset_references_are_access_scoped_before_side_effects"
    ] is False


def test_provider_model_prompt_contract_truth_scopes_owner_predicate_to_preset_query_const():
    module = _load_module()
    prompts_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/prompts.rs").read_text()
    declaration = module._rust_const_declaration(
        prompts_rs, "ACCESSIBLE_MODEL_PRESET_SQL"
    )
    weakened = declaration.replace(
        "WHERE id = $1 AND (user_id IS NULL OR user_id = $2) LIMIT 1",
        "WHERE id = $1 LIMIT 1",
        1,
    )
    assert weakened != declaration
    summary = _summary(
        module,
        prompts_public_api_rs=prompts_rs.replace(declaration, weakened, 1),
    )

    assert summary["checks"]["prompt_variables_public_handler_prep"][
        "rust_prompt_model_preset_references_are_access_scoped_before_side_effects"
    ] is False


def test_provider_model_prompt_contract_truth_rejects_commented_owner_predicate_decoy():
    module = _load_module()
    prompts_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/prompts.rs").read_text()
    declaration = module._rust_const_declaration(
        prompts_rs, "ACCESSIBLE_MODEL_PRESET_SQL"
    )
    predicate = "WHERE id = $1 AND (user_id IS NULL OR user_id = $2) LIMIT 1"
    weakened = declaration.replace(predicate, "WHERE id = $1 LIMIT 1", 1).replace(
        ";",
        f"\n// {predicate}\n;",
        1,
    )
    assert weakened != declaration
    summary = _summary(
        module,
        prompts_public_api_rs=prompts_rs.replace(declaration, weakened, 1),
    )

    assert summary["checks"]["prompt_variables_public_handler_prep"][
        "rust_prompt_model_preset_references_are_access_scoped_before_side_effects"
    ] is False


@pytest.mark.parametrize(
    "replacement",
    [
        "ensure_accessible_model_preset_reference(pool, user.id, body.model_preset_id);",
        "// ensure_accessible_model_preset_reference(pool, user.id, body.model_preset_id).await?;",
        "/* ensure_accessible_model_preset_reference(pool, user.id, body.model_preset_id).await?; */",
    ],
)
def test_provider_model_prompt_contract_truth_rejects_inactive_preset_guard(
    replacement: str,
):
    module = _load_module()
    prompts_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/prompts.rs").read_text()
    create_block = module._rust_function_block(prompts_rs, "create_template")
    active_guard = (
        "ensure_accessible_model_preset_reference(pool, user.id, body.model_preset_id).await?;"
    )
    assert active_guard in create_block
    mutated_block = create_block.replace(active_guard, replacement, 1)
    summary = _summary(
        module,
        prompts_public_api_rs=prompts_rs.replace(create_block, mutated_block, 1),
    )

    assert summary["checks"]["prompt_variables_public_handler_prep"][
        "rust_prompt_model_preset_references_are_access_scoped_before_side_effects"
    ] is False


def test_provider_model_prompt_contract_truth_rejects_string_preset_guard_decoy():
    module = _load_module()
    prompts_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/prompts.rs").read_text()
    create_block = module._rust_function_block(prompts_rs, "create_template")
    active_guard = (
        "ensure_accessible_model_preset_reference(pool, user.id, body.model_preset_id).await?;"
    )
    assert active_guard in create_block
    mutated_block = create_block.replace(
        active_guard,
        f'let _inactive_guard = "{active_guard}";',
        1,
    )
    summary = _summary(
        module,
        prompts_public_api_rs=prompts_rs.replace(create_block, mutated_block, 1),
    )

    assert summary["checks"]["prompt_variables_public_handler_prep"][
        "rust_prompt_model_preset_references_are_access_scoped_before_side_effects"
    ] is False


def test_rust_function_block_ignores_comments_chars_raw_strings_and_lifetimes():
    module = _load_module()
    source = r'''
// fn guarded<'fake>() { fake_line_comment(); }
/* fn guarded<'fake>() { fake_block_comment(); } */
fn guarded<'a>(value: &'a str) {
    let closing_brace = '}';
    let raw = r###"} // not a comment /* still raw"###;
    let _ = (value, closing_brace, raw);
    real_body();
}
'''

    block = module._rust_function_block(source, "guarded")

    assert block.startswith("fn guarded<'a>")
    assert "real_body();" in block
    assert "fake_line_comment" not in block
    assert "fake_block_comment" not in block


def test_provider_model_prompt_contract_truth_rejects_preview_missing_preset_fallback():
    module = _load_module()
    prompts_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/prompts.rs").read_text()
    preview_loader = module._rust_function_block(prompts_rs, "load_preview_token_context")
    degraded_loader = preview_loader.replace(
        "    let preset =",
        "    let _silent_fallback = None.unwrap_or((None, None, None));\n"
        "    let preset =",
        1,
    )
    summary = _summary(
        module,
        prompts_public_api_rs=prompts_rs.replace(preview_loader, degraded_loader, 1),
    )

    assert summary["checks"]["prompt_variables_public_handler_prep"][
        "rust_prompt_model_preset_references_are_access_scoped_before_side_effects"
    ] is False


def test_provider_model_prompt_contract_truth_rejects_contract_surface_prep_cutover_drift():
    module = _load_module()
    contracts_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/provider_model_prompt_contracts.rs"
    ).read_text()
    summary = _summary(
        module,
        contracts_rs=contracts_rs.replace(
            "provider_model_prompt_contracts_record_retired_python_rollback_targets",
            "provider_model_prompt_contracts_claim_mounted_python_rollback_targets",
            1,
        ),
    )

    assert summary["checks"]["rust_contract_surface"][
        "rust_contract_module_matches_fixture_and_stop_lines"
    ] is False
    assert summary["stop_line"]["rust_contract_surface_ready"] is False


def test_provider_model_prompt_contract_truth_rejects_missing_render_preview_prep_guard():
    module = _load_module()
    prompts_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/prompts.rs").read_text()
    summary = _summary(
        module,
        prompts_public_api_rs=prompts_rs.replace(
            "prompt_render_preview_public_handler_prep_matches_segment_shape",
            "prompt_render_preview_public_handler_removed_segment_shape",
            1,
        ),
    )

    assert summary["checks"]["prompt_variables_public_handler_prep"][
        "rust_prompt_model_public_sidecars_are_registered_and_guarded"
    ] is False
    assert summary["stop_line"]["prompt_model_public_sidecars_ready"] is False


def test_provider_model_prompt_contract_truth_rejects_missing_render_preview_prep_response():
    module = _load_module()
    prompts_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/prompts.rs").read_text()
    summary = _summary(
        module,
        prompts_public_api_rs=prompts_rs.replace(
            "pub struct RenderPreviewPrepResponse",
            "pub struct RemovedPreviewPrepResponse",
            1,
        ),
    )

    assert summary["checks"]["prompt_variables_public_handler_prep"][
        "rust_prompt_model_public_sidecars_are_registered_and_guarded"
    ] is False
    assert summary["stop_line"]["prompt_model_public_sidecars_ready"] is False


def test_provider_model_prompt_contract_truth_rejects_docs_missing_nonclaim():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove public `/api/v1/model-presets` or `/api/v1/settings/models` full cutover",
            "proves public `/api/v1/model-presets` or `/api/v1/settings/models` full cutover",
            1,
        ),
    )

    assert summary["checks"]["docs_index"][
        "verification_evidence_indexes_f_b_contract_truth_nonclaim"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False
