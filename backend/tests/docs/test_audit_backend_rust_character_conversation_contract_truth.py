from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_character_conversation_contract_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_character_conversation_contract_truth",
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
            REPO_ROOT / "rust/crates/api-shell/src/character_conversation_contracts.rs"
        ).read_text(),
        "character_delete_preflight_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/character_delete_preflight.rs"
        ).read_text(),
        "conversation_create_preflight_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/conversation_create_preflight.rs"
        ).read_text(),
        "conversation_delete_preflight_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/conversation_delete_preflight.rs"
        ).read_text(),
        "conversation_update_preflight_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/conversation_update_preflight.rs"
        ).read_text(),
        "conversation_branch_switch_preflight_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/conversation_branch_switch_preflight.rs"
        ).read_text(),
        "conversation_message_delete_preflight_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/conversation_message_delete_preflight.rs"
        ).read_text(),
        "conversation_message_batch_delete_preflight_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/conversation_message_batch_delete_preflight.rs"
        ).read_text(),
        "conversation_message_edit_preflight_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/conversation_message_edit_preflight.rs"
        ).read_text(),
        "conversation_message_send_preflight_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/conversation_message_send_preflight.rs"
        ).read_text(),
        "conversation_chat_import_preflight_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/conversation_chat_import_preflight.rs"
        ).read_text(),
        "conversation_message_regenerate_preflight_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/conversation_message_regenerate_preflight.rs"
        ).read_text(),
        "app_rs": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "lib_rs": (REPO_ROOT / "rust/crates/api-shell/src/lib.rs").read_text(),
        "rust_public_api_mod": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
        ).read_text(),
        "characters_public_api_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/characters.rs"
        ).read_text(),
        "conversations_public_api_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/conversations.rs"
        ).read_text(),
        "python_main": (REPO_ROOT / "backend/app/main.py").read_text(),
        "characters_router": (REPO_ROOT / "backend/app/routers/characters.py").read_text(),
        "conversations_router": (REPO_ROOT / "backend/app/routers/conversations.py").read_text(),
        "chat_import_router": (REPO_ROOT / "backend/app/routers/chat_import.py").read_text(),
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
        "entrypoint": (REPO_ROOT / "docker-entrypoint.sh").read_text(),
        "rust_candidate_write": (
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        "public_route_family_fixture": module._read_json(module.PUBLIC_ROUTE_FAMILY_FIXTURE),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "phase_c_record": (
            REPO_ROOT / "docs/backend-rust/phase-c-read-internalization-20260411.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "app_models": {
            str(path.relative_to(REPO_ROOT)): path.read_text()
            for path in sorted((REPO_ROOT / "backend/app/models").glob("*.py"))
        },
        "alembic_versions": {
            str(path.relative_to(REPO_ROOT)): path.read_text()
            for path in sorted((REPO_ROOT / "backend/alembic/versions").glob("*.py"))
        },
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_character_conversation_contract_truth_audit_is_ready_and_nonclaim():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "contract_fixture_ready": True,
        "rust_contract_surface_ready": True,
        "python_gateway_boundary_ready": True,
        "character_public_handler_prep_ready": True,
        "character_delete_boundary_ready": True,
        "conversation_create_boundary_ready": True,
        "conversation_delete_boundary_ready": True,
        "conversation_update_boundary_ready": True,
        "conversation_branch_switch_boundary_ready": True,
        "conversation_message_delete_boundary_ready": True,
        "conversation_message_batch_delete_boundary_ready": True,
        "conversation_message_edit_boundary_ready": True,
        "conversation_message_send_boundary_ready": True,
        "conversation_message_regenerate_boundary_ready": True,
        "helper_truth_ready": True,
        "route_matrix_manifest_ready": True,
        "docs_index_ready": True,
        "character_conversation_contract_truth_ready": True,
    }
    assert "not broad public /api cutover" in summary["non_claims"]
    assert "G033 route-family retirement evidence" in summary["conclusion"]
    assert "SSE" in summary["conclusion"]
    assert summary["checks"]["character_public_handler_prep"][
        "rust_character_public_handler_is_crud_toggle_and_guarded"
    ] is True
    assert summary["checks"]["character_public_handler_prep"][
        "rust_conversation_public_handler_sidecar_is_create_update_read_and_guarded"
    ] is True
    assert summary["checks"]["character_delete_boundary"][
        "python_delete_keeps_owned_permission_gate_before_delete"
    ] is True
    assert summary["checks"]["character_delete_boundary"][
        "db_cascade_inventory_keeps_character_dependents_explicit"
    ] is True
    assert summary["checks"]["character_delete_boundary"][
        "rust_delete_preflight_helper_is_internal_non_mutating_owned_gate"
    ] is True
    assert summary["checks"]["character_delete_boundary"][
        "python_candidate_write_delete_invokes_rust_preflight_before_python_delete"
    ] is True
    assert summary["checks"]["conversation_delete_boundary"][
        "python_conversation_delete_keeps_owned_permission_gate_before_delete"
    ] is True
    assert summary["checks"]["conversation_create_boundary"][
        "python_conversation_create_keeps_profile_resolution_before_insert"
    ] is True
    assert summary["checks"]["conversation_create_boundary"][
        "rust_conversation_create_preflight_helper_is_internal_non_mutating_field_gate"
    ] is True
    assert summary["checks"]["conversation_create_boundary"][
        "python_candidate_write_conversation_create_invokes_rust_preflight_before_python_insert"
    ] is True
    assert summary["checks"]["conversation_delete_boundary"][
        "rust_conversation_delete_preflight_helper_is_internal_non_mutating_owned_gate"
    ] is True
    assert summary["checks"]["conversation_delete_boundary"][
        "python_candidate_write_conversation_delete_invokes_rust_preflight_before_python_delete"
    ] is True
    assert summary["checks"]["conversation_update_boundary"][
        "python_conversation_update_keeps_owned_permission_gate_before_update"
    ] is True
    assert summary["checks"]["conversation_update_boundary"][
        "rust_conversation_update_preflight_helper_is_internal_non_mutating_owned_gate"
    ] is True
    assert summary["checks"]["conversation_update_boundary"][
        "python_candidate_write_conversation_update_invokes_rust_preflight_before_python_commit"
    ] is True
    assert summary["checks"]["conversation_branch_switch_boundary"][
        "python_conversation_branch_switch_keeps_owned_message_gate_before_mutation"
    ] is True
    assert summary["checks"]["conversation_branch_switch_boundary"][
        "rust_conversation_branch_switch_preflight_helper_is_internal_non_mutating_owned_message_gate"
    ] is True
    assert summary["checks"]["conversation_branch_switch_boundary"][
        "python_candidate_write_conversation_branch_switch_invokes_rust_preflight_before_python_mutation"
    ] is True
    assert summary["checks"]["conversation_branch_switch_boundary"][
        "python_rollback_conversation_branch_switch_preserves_mutation_and_response_shape"
    ] is True
    assert summary["checks"]["conversation_branch_switch_boundary"][
        "rust_conversation_branch_switch_handler_owns_mutation_and_response"
    ] is True
    assert summary["checks"]["conversation_branch_switch_boundary"][
        "gateway_conversation_branch_switch_post_is_method_gated_to_rust"
    ] is True
    assert summary["checks"]["conversation_message_delete_boundary"][
        "python_conversation_message_delete_keeps_owned_message_gate_before_mutation"
    ] is True
    assert summary["checks"]["conversation_message_delete_boundary"][
        "rust_conversation_message_delete_preflight_helper_is_internal_non_mutating_owned_message_gate"
    ] is True
    assert summary["checks"]["conversation_message_delete_boundary"][
        "python_candidate_write_conversation_message_delete_invokes_rust_preflight_before_python_mutation"
    ] is True
    assert summary["checks"]["conversation_message_delete_boundary"][
        "python_still_owns_conversation_message_delete_mutation_and_cleanup"
    ] is True
    assert summary["checks"]["conversation_message_delete_boundary"][
        "gateway_conversation_message_delete_is_method_gated_to_rust"
    ] is True
    assert summary["checks"]["conversation_message_batch_delete_boundary"][
        "python_conversation_message_batch_delete_keeps_owned_anchor_gate_before_mutation"
    ] is True
    assert summary["checks"]["conversation_message_batch_delete_boundary"][
        "rust_conversation_message_batch_delete_preflight_helper_is_internal_non_mutating_owned_anchor_gate"
    ] is True
    assert summary["checks"]["conversation_message_batch_delete_boundary"][
        "python_candidate_write_conversation_message_batch_delete_invokes_rust_preflight_before_python_mutation"
    ] is True
    assert summary["checks"]["conversation_message_batch_delete_boundary"][
        "python_still_owns_conversation_message_batch_delete_mutation_cleanup_and_response"
    ] is True
    assert summary["checks"]["conversation_message_batch_delete_boundary"][
        "gateway_conversation_message_batch_delete_is_method_gated_to_rust"
    ] is True
    assert summary["checks"]["conversation_message_edit_boundary"][
        "python_conversation_message_edit_keeps_owned_message_gate_before_mutation"
    ] is True
    assert summary["checks"]["conversation_message_edit_boundary"][
        "rust_conversation_message_edit_preflight_helper_is_internal_non_mutating_owned_message_gate"
    ] is True
    assert summary["checks"]["conversation_message_edit_boundary"][
        "python_candidate_write_conversation_message_edit_invokes_rust_preflight_before_python_mutation"
    ] is True
    assert summary["checks"]["conversation_message_edit_boundary"][
        "python_still_owns_conversation_message_edit_mutation_and_response"
    ] is True
    assert summary["checks"]["conversation_message_edit_boundary"][
        "gateway_conversation_message_patch_is_method_gated_to_rust"
    ] is True
    assert summary["character_conversation_current"] == {
        "character_conversation_current_ready": False,
        "character_gateway_boundary_ready": False,
        "conversation_read_boundary_ready": False,
        "conversation_write_sse_boundary_ready": False,
        "character_conversation_dependency_chain_ready": False,
        "character_conversation_nonclaims_preserved": False,
    }


def _character_conversation_summary(
    *,
    character_gateway_boundary: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "character_gateway_boundary": character_gateway_boundary
        or {
            "ready": True,
            "evidence_ref": "character-conversation/character-gateway.json",
        },
        "conversation_read_boundary": {
            "ready": True,
            "evidence_ref": "character-conversation/conversation-read.json",
        },
        "conversation_write_sse_boundary": {
            "ready": True,
            "evidence_ref": "character-conversation/write-sse-boundary.json",
        },
        "stop_line": stop_line
        or {
            "character_conversation_contract_truth_ready": True,
            "public_route_family_matrix_truth_ready": True,
            "route_owner_manifest_schema_truth_ready": True,
            "broad_api_default_unchanged": True,
        },
        "non_claims": non_claims
        or [
            "not memory-write side-effect ownership beyond character row/default auto-fill config setup",
            "not conversations/chat/SSE ownership",
            "not model-preset CRUD ownership",
            "not generated-image/media Vision side-effect ownership",
            "not schedulers/workers ownership",
            "not full public /api/v1/conversations cutover",
            "not table_fill/all runtime ownership",
            "not table_fill/all runtime ownership",
            "not broad public /api cutover",
            "not storage/artifact handoff",
            "not Python retirement",
        ],
    }


def test_character_conversation_summary_can_satisfy_current_gate_only():
    module = _load_module()
    summary = _summary(
        module,
        character_conversation_summary=_character_conversation_summary(),
    )

    assert summary["character_conversation_current"] == {
        "character_conversation_current_ready": True,
        "character_gateway_boundary_ready": True,
        "conversation_read_boundary_ready": True,
        "conversation_write_sse_boundary_ready": True,
        "character_conversation_dependency_chain_ready": True,
        "character_conversation_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["character_conversation_contract_truth_ready"] is True


def test_character_conversation_summary_rejects_missing_character_evidence():
    module = _load_module()
    summary = _summary(
        module,
        character_conversation_summary=_character_conversation_summary(
            character_gateway_boundary={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["character_conversation_current"][
        "character_gateway_boundary_ready"
    ] is False
    assert summary["character_conversation_current"][
        "character_conversation_current_ready"
    ] is False
    assert summary["stop_line"]["character_conversation_contract_truth_ready"] is True


def test_character_conversation_summary_rejects_missing_route_matrix_dependency():
    module = _load_module()
    summary = _summary(
        module,
        character_conversation_summary=_character_conversation_summary(
            stop_line={
                "character_conversation_contract_truth_ready": True,
                "public_route_family_matrix_truth_ready": False,
                "route_owner_manifest_schema_truth_ready": True,
                "broad_api_default_unchanged": True,
            },
        ),
    )

    assert summary["character_conversation_current"][
        "character_conversation_dependency_chain_ready"
    ] is False
    assert summary["character_conversation_current"][
        "character_conversation_current_ready"
    ] is False
    assert summary["stop_line"]["character_conversation_contract_truth_ready"] is True


def test_character_conversation_summary_rejects_sse_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        character_conversation_summary=_character_conversation_summary(
            non_claims=[
                "Character/conversation evidence proves conversation/streaming message send/regeneration or SSE ownership transfer."
            ],
        ),
    )

    assert summary["character_conversation_current"][
        "character_conversation_nonclaims_preserved"
    ] is False
    assert summary["character_conversation_current"][
        "character_conversation_current_ready"
    ] is False
    assert summary["stop_line"]["character_conversation_contract_truth_ready"] is True


def test_character_conversation_contract_truth_rejects_conversation_public_router_claim():
    module = _load_module()
    fixture = module._read_json(module.CONTRACT_FIXTURE)
    fixture["surfaces"][2]["rust_public_router"] = (
        "rust/crates/api-shell/src/public_api/conversations.rs"
    )
    fixture["surfaces"][2]["traffic_owner"] = "Rust"
    summary = _summary(module, fixture=fixture)

    assert summary["checks"]["contract_fixture"][
        "fixture_keeps_surfaces_owner_scoped_and_not_ready"
    ] is False
    assert summary["stop_line"]["contract_fixture_ready"] is False


def test_character_conversation_contract_truth_rejects_character_gateway_claim():
    module = _load_module()
    fixture = module._read_json(module.CONTRACT_FIXTURE)
    fixture["surfaces"][1]["traffic_owner"] = "Rust"
    fixture["surfaces"][1]["gateway_surface"] = "location ^~ /api/v1/characters -> RUST_API_UPSTREAM"
    summary = _summary(module, fixture=fixture)

    assert summary["checks"]["contract_fixture"][
        "fixture_keeps_surfaces_owner_scoped_and_not_ready"
    ] is False
    assert summary["stop_line"]["contract_fixture_ready"] is False


def test_character_conversation_contract_truth_rejects_sse_stop_line_drift():
    module = _load_module()
    fixture = module._read_json(module.CONTRACT_FIXTURE)
    fixture["surfaces"][2]["parity_status"] = fixture["surfaces"][2]["parity_status"].replace(
        "message send/regenerate",
        "message send/regenerate SSE handlers are not Rust-owned",
        1,
    )
    summary = _summary(module, fixture=fixture)

    assert summary["checks"]["contract_fixture"][
        "fixture_preserves_conversation_sse_stop_line"
    ] is False
    assert summary["stop_line"]["contract_fixture_ready"] is False


def test_character_conversation_contract_truth_rejects_gateway_exception():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    injected = nginx_conf.replace(
        "        location /api/ {",
        "        location ^~ /api/v1/conversations { proxy_pass http://${RUST_API_UPSTREAM}; }\n"
        "        location /api/ {",
        1,
    )
    summary = _summary(module, nginx_conf=injected)

    assert summary["checks"]["python_gateway_boundary"][
        "gateway_keeps_f_c_traffic_on_default_python_lane_except_character_crud"
    ] is False
    assert summary["stop_line"]["python_gateway_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_full_character_gateway_exception():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    injected = nginx_conf.replace(
        "        location /api/ {",
        "        location ^~ /api/v1/characters { proxy_pass http://${RUST_API_UPSTREAM}; }\n"
        "        location /api/ {",
        1,
    )
    summary = _summary(module, nginx_conf=injected)

    assert summary["checks"]["python_gateway_boundary"][
        "gateway_keeps_f_c_traffic_on_default_python_lane_except_character_crud"
    ] is False
    assert summary["checks"]["character_public_handler_prep"][
        "rust_character_public_handler_is_crud_toggle_and_guarded"
    ] is False
    assert summary["stop_line"]["python_gateway_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_conversation_write_route():
    module = _load_module()
    public_mod = (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text()
    summary = _summary(
        module,
        rust_public_api_mod=public_mod
        + '\n.route("/api/v1/conversations/{conversation_id}/messages", post(conversations::list_messages))\n',
    )

    assert summary["checks"]["python_gateway_boundary"][
        "rust_public_api_limits_f_c_sidecars_to_character_crud_toggle_and_conversation_create_update_reads"
    ] is False
    assert summary["stop_line"]["python_gateway_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_conversation_import_route_mount():
    module = _load_module()
    public_mod = (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text()
    summary = _summary(
        module,
        rust_public_api_mod=public_mod
        + '\n.route("/api/v1/conversations/{conversation_id}/import", post(conversations::list_conversations))\n',
    )

    assert summary["checks"]["character_public_handler_prep"][
        "rust_conversation_public_handler_sidecar_is_create_update_read_and_guarded"
    ] is False
    assert summary["stop_line"]["character_public_handler_prep_ready"] is False


def test_character_conversation_contract_truth_rejects_character_crud_route_removal():
    module = _load_module()
    public_mod = (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text()
    summary = _summary(
        module,
        rust_public_api_mod=public_mod.replace(
            ".post(characters::create_character)",
            "",
            1,
        ),
    )

    assert summary["checks"]["python_gateway_boundary"][
        "rust_public_api_limits_f_c_sidecars_to_character_crud_toggle_and_conversation_create_update_reads"
    ] is False
    assert summary["checks"]["character_public_handler_prep"][
        "rust_character_public_handler_is_crud_toggle_and_guarded"
    ] is False
    assert summary["stop_line"]["python_gateway_boundary_ready"] is False
    assert summary["stop_line"]["character_public_handler_prep_ready"] is False


def test_character_conversation_contract_truth_rejects_docs_missing_nonclaim():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "proves gateway-routed message send/regenerate SSE ownership",
            "does not prove gateway-routed message send/regenerate SSE ownership",
            1,
        ),
    )

    assert summary["checks"]["docs_index"][
        "verification_evidence_indexes_f_c_contract_truth_nonclaim"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False


def test_character_conversation_contract_truth_rejects_delete_permission_gate_drift():
    module = _load_module()
    characters_router = (REPO_ROOT / "backend/app/routers/characters.py").read_text()
    summary = _summary(
        module,
        characters_router=characters_router.replace(
            "AICharacter.id == character_id, AICharacter.user_id == user_id",
            "AICharacter.id == character_id",
            1,
        ),
    )

    assert summary["checks"]["character_delete_boundary"][
        "python_delete_keeps_owned_permission_gate_before_delete"
    ] is False
    assert summary["stop_line"]["character_delete_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_delete_cascade_inventory_drift():
    module = _load_module()
    app_models = {
        str(path.relative_to(REPO_ROOT)): path.read_text()
        for path in sorted((REPO_ROOT / "backend/app/models").glob("*.py"))
    }
    alembic_versions = {
        str(path.relative_to(REPO_ROOT)): path.read_text()
        for path in sorted((REPO_ROOT / "backend/alembic/versions").glob("*.py"))
    }
    app_models["backend/app/models/memory.py"] = app_models[
        "backend/app/models/memory.py"
    ].replace("memory_generic", "generic_memory_without_character_fk")
    alembic_versions["backend/alembic/versions/0008_memory_generic.py"] = alembic_versions[
        "backend/alembic/versions/0008_memory_generic.py"
    ].replace("memory_generic", "generic_memory_without_character_fk")
    alembic_versions["backend/alembic/versions/0009_add_source_message_ids.py"] = (
        alembic_versions["backend/alembic/versions/0009_add_source_message_ids.py"].replace(
            "memory_generic", "generic_memory_without_character_fk"
        )
    )
    summary = _summary(module, app_models=app_models, alembic_versions=alembic_versions)

    assert summary["checks"]["character_delete_boundary"][
        "db_cascade_inventory_keeps_character_dependents_explicit"
    ] is False
    assert summary["stop_line"]["character_delete_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_delete_preflight_helper_drift():
    module = _load_module()
    app_rs = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        app_rs=app_rs.replace(
            "post(character_delete_boundary_preflight)",
            "post(character_delete_boundary_preflight_removed)",
            1,
        ),
    )

    assert summary["checks"]["character_delete_boundary"][
        "rust_delete_preflight_helper_is_internal_non_mutating_owned_gate"
    ] is False
    assert summary["stop_line"]["character_delete_boundary_ready"] is False



def test_character_conversation_contract_truth_rejects_delete_candidate_preflight_drift():
    module = _load_module()
    characters_router = (REPO_ROOT / "backend/app/routers/characters.py").read_text()
    summary = _summary(
        module,
        characters_router=characters_router.replace(
            "await preflight_candidate_character_delete",
            "await removed_preflight_candidate_character_delete",
            1,
        ),
    )

    assert summary["checks"]["character_delete_boundary"][
        "python_candidate_write_delete_invokes_rust_preflight_before_python_delete"
    ] is False
    assert summary["stop_line"]["character_delete_boundary_ready"] is False

def test_character_conversation_contract_truth_rejects_delete_gateway_drift():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    detail_block = module._location_block(nginx_conf, module.CHARACTER_DETAIL_NGINX_LOCATION)
    summary = _summary(
        module,
        nginx_conf=nginx_conf.replace(
            detail_block,
            detail_block.replace(
                "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
                "if ($request_method !~ ^(GET|OPTIONS)$) {",
                1,
            ),
            1,
        ),
    )

    assert summary["checks"]["character_delete_boundary"][
        "gateway_character_delete_routes_to_rust_with_default_fallback_for_other_methods"
    ] is False
    assert summary["stop_line"]["character_delete_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_conversation_delete_preflight_drift():
    module = _load_module()
    app_rs = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        app_rs=app_rs.replace(
            "post(conversation_delete_boundary_preflight)",
            "post(conversation_delete_boundary_preflight_removed)",
            1,
        ),
    )

    assert summary["checks"]["conversation_delete_boundary"][
        "rust_conversation_delete_preflight_helper_is_internal_non_mutating_owned_gate"
    ] is False
    assert summary["stop_line"]["conversation_delete_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_conversation_create_preflight_drift():
    module = _load_module()
    app_rs = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        app_rs=app_rs.replace(
            "post(conversation_create_boundary_preflight)",
            "post(conversation_create_boundary_preflight_removed)",
            1,
        ),
    )

    assert summary["checks"]["conversation_create_boundary"][
        "rust_conversation_create_preflight_helper_is_internal_non_mutating_field_gate"
    ] is False
    assert summary["stop_line"]["conversation_create_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_conversation_create_candidate_drift():
    module = _load_module()
    conversations_router = (REPO_ROOT / "backend/app/routers/conversations.py").read_text()
    summary = _summary(
        module,
        conversations_router=conversations_router.replace(
            "await preflight_candidate_conversation_create",
            "await removed_preflight_candidate_conversation_create",
            1,
        ),
    )

    assert summary["checks"]["conversation_create_boundary"][
        "python_candidate_write_conversation_create_invokes_rust_preflight_before_python_insert"
    ] is False
    assert summary["stop_line"]["conversation_create_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_conversation_delete_candidate_drift():
    module = _load_module()
    conversations_router = (REPO_ROOT / "backend/app/routers/conversations.py").read_text()
    summary = _summary(
        module,
        conversations_router=conversations_router.replace(
            "await preflight_candidate_conversation_delete",
            "await removed_preflight_candidate_conversation_delete",
            1,
        ),
    )

    assert summary["checks"]["conversation_delete_boundary"][
        "python_candidate_write_conversation_delete_invokes_rust_preflight_before_python_delete"
    ] is False
    assert summary["stop_line"]["conversation_delete_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_conversation_delete_gateway_drift():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    detail_block = module._location_block(
        nginx_conf,
        module.CONVERSATION_READ_NGINX_LOCATIONS[1],
    )
    summary = _summary(
        module,
        nginx_conf=nginx_conf.replace(
            detail_block,
            detail_block.replace(
                "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
                "if ($request_method !~ ^(GET|PATCH|OPTIONS)$) {",
                1,
            ),
            1,
        ),
    )

    assert summary["checks"]["conversation_delete_boundary"][
        "gateway_conversation_delete_is_method_gated_to_rust"
    ] is False
    assert summary["stop_line"]["conversation_delete_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_conversation_message_delete_preflight_drift():
    module = _load_module()
    app_rs = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        app_rs=app_rs.replace(
            "post(conversation_message_delete_boundary_preflight)",
            "post(conversation_message_delete_boundary_preflight_removed)",
            1,
        ),
    )

    assert summary["checks"]["conversation_message_delete_boundary"][
        "rust_conversation_message_delete_preflight_helper_is_internal_non_mutating_owned_message_gate"
    ] is False
    assert summary["stop_line"]["conversation_message_delete_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_conversation_message_delete_candidate_drift():
    module = _load_module()
    conversations_router = (REPO_ROOT / "backend/app/routers/conversations.py").read_text()
    summary = _summary(
        module,
        conversations_router=conversations_router.replace(
            "await preflight_candidate_conversation_message_delete",
            "await removed_preflight_candidate_conversation_message_delete",
            1,
        ),
    )

    assert summary["checks"]["conversation_message_delete_boundary"][
        "python_candidate_write_conversation_message_delete_invokes_rust_preflight_before_python_mutation"
    ] is False
    assert summary["stop_line"]["conversation_message_delete_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_conversation_message_delete_gateway_drift():
    module = _load_module()
    public_mod = (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text()
    summary = _summary(
        module,
        rust_public_api_mod=public_mod.replace(
            ".delete(conversations::delete_message)",
            ".delete(conversations::list_messages)",
            1,
        ),
    )

    assert summary["checks"]["conversation_message_delete_boundary"][
        "gateway_conversation_message_delete_is_method_gated_to_rust"
    ] is False
    assert summary["stop_line"]["conversation_message_delete_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_conversation_message_batch_delete_preflight_drift():
    module = _load_module()
    app_rs = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        app_rs=app_rs.replace(
            "post(conversation_message_batch_delete_boundary_preflight)",
            "post(conversation_message_batch_delete_boundary_preflight_removed)",
            1,
        ),
    )

    assert summary["checks"]["conversation_message_batch_delete_boundary"][
        "rust_conversation_message_batch_delete_preflight_helper_is_internal_non_mutating_owned_anchor_gate"
    ] is False
    assert summary["stop_line"]["conversation_message_batch_delete_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_conversation_message_batch_delete_candidate_drift():
    module = _load_module()
    conversations_router = (REPO_ROOT / "backend/app/routers/conversations.py").read_text()
    summary = _summary(
        module,
        conversations_router=conversations_router.replace(
            "await preflight_candidate_conversation_message_batch_delete",
            "await removed_preflight_candidate_conversation_message_batch_delete",
            1,
        ),
    )

    assert summary["checks"]["conversation_message_batch_delete_boundary"][
        "python_candidate_write_conversation_message_batch_delete_invokes_rust_preflight_before_python_mutation"
    ] is False
    assert summary["stop_line"]["conversation_message_batch_delete_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_conversation_message_batch_delete_gateway_drift():
    module = _load_module()
    public_mod = (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text()
    summary = _summary(
        module,
        rust_public_api_mod=public_mod.replace(
            "post(conversations::delete_messages_from)",
            "post(conversations::list_messages)",
            1,
        ),
    )

    assert summary["checks"]["conversation_message_batch_delete_boundary"][
        "gateway_conversation_message_batch_delete_is_method_gated_to_rust"
    ] is False
    assert summary["stop_line"]["conversation_message_batch_delete_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_conversation_message_edit_preflight_drift():
    module = _load_module()
    app_rs = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        app_rs=app_rs.replace(
            "post(conversation_message_edit_boundary_preflight)",
            "post(conversation_message_edit_boundary_preflight_removed)",
            1,
        ),
    )

    assert summary["checks"]["conversation_message_edit_boundary"][
        "rust_conversation_message_edit_preflight_helper_is_internal_non_mutating_owned_message_gate"
    ] is False
    assert summary["stop_line"]["conversation_message_edit_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_conversation_message_edit_candidate_drift():
    module = _load_module()
    conversations_router = (REPO_ROOT / "backend/app/routers/conversations.py").read_text()
    summary = _summary(
        module,
        conversations_router=conversations_router.replace(
            "await preflight_candidate_conversation_message_edit",
            "await removed_preflight_candidate_conversation_message_edit",
            1,
        ),
    )

    assert summary["checks"]["conversation_message_edit_boundary"][
        "python_candidate_write_conversation_message_edit_invokes_rust_preflight_before_python_mutation"
    ] is False
    assert summary["stop_line"]["conversation_message_edit_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_conversation_message_edit_gateway_drift():
    module = _load_module()
    public_mod = (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text()
    summary = _summary(
        module,
        rust_public_api_mod=public_mod.replace(
            "patch(conversations::edit_message)",
            "patch(conversations::list_messages)",
            1,
        ),
    )

    assert summary["checks"]["conversation_message_edit_boundary"][
        "gateway_conversation_message_patch_is_method_gated_to_rust"
    ] is False
    assert summary["stop_line"]["conversation_message_edit_boundary_ready"] is False


def test_character_conversation_contract_truth_rejects_missing_character_db_boundary_guard():
    module = _load_module()
    characters_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/characters.rs"
    ).read_text()
    for sentinel in (
        "list_characters_valid_request_reaches_db_pool_boundary",
        "get_character_valid_request_reaches_db_pool_boundary",
        "delete_character_valid_request_reaches_db_pool_boundary",
        "memory_toggles_valid_request_reaches_db_pool_boundary",
    ):
        summary = _summary(
            module,
            characters_public_api_rs=characters_rs.replace(
                sentinel,
                "character_db_boundary_guard_removed",
                1,
            ),
        )

        assert summary["checks"]["character_public_handler_prep"][
            "rust_character_public_handler_is_crud_toggle_and_guarded"
        ] is False
        assert summary["stop_line"]["character_public_handler_prep_ready"] is False


def test_character_conversation_contract_truth_rejects_missing_conversation_db_boundary_guard():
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
            conversations_public_api_rs=conversations_rs.replace(
                sentinel,
                "conversation_db_boundary_guard_removed",
                1,
            ),
        )

        assert summary["checks"]["character_public_handler_prep"][
            "rust_conversation_public_handler_sidecar_is_create_update_read_and_guarded"
        ] is False
        assert summary["stop_line"]["character_public_handler_prep_ready"] is False


def test_character_conversation_contract_truth_rejects_missing_conversation_prep_guard():
    module = _load_module()
    conversations_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/conversations.rs"
    ).read_text()
    for sentinel in (
        "conversation_public_handler_prep_matches_read_contract_shape",
        "conversation_public_handler_prep_names_read_only_query_shape",
    ):
        summary = _summary(
            module,
            conversations_public_api_rs=conversations_rs.replace(
                sentinel,
                "conversation_prep_guard_removed",
                1,
            ),
        )

        assert summary["checks"]["character_public_handler_prep"][
            "rust_conversation_public_handler_sidecar_is_create_update_read_and_guarded"
        ] is False
        assert summary["stop_line"]["character_public_handler_prep_ready"] is False


def test_character_conversation_contract_truth_rejects_contract_surface_cutover_drift():
    module = _load_module()
    contracts_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/character_conversation_contracts.rs"
    ).read_text()
    summary = _summary(
        module,
        contracts_rs=contracts_rs.replace(
            "character_conversation_contracts_keep_f_c_prep_below_public_cutover",
            "character_conversation_contracts_claim_f_c_public_cutover",
            1,
        ),
    )

    assert summary["checks"]["rust_contract_surface"][
        "rust_contract_module_matches_fixture_and_stop_lines"
    ] is False
    assert summary["stop_line"]["rust_contract_surface_ready"] is False
