from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_character_write_contract_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_character_write_contract_truth",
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
        "contracts_rs": (REPO_ROOT / "rust/crates/api-shell/src/character_write_contracts.rs").read_text(),
        "character_create_preflight_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/character_create_preflight.rs"
        ).read_text(),
        "character_update_preflight_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/character_update_preflight.rs"
        ).read_text(),
        "app_rs": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "lib_rs": (REPO_ROOT / "rust/crates/api-shell/src/lib.rs").read_text(),
        "rust_public_api_mod": (REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs").read_text(),
        "characters_public_api_rs": (REPO_ROOT / "rust/crates/api-shell/src/public_api/characters.rs").read_text(),
        "python_schema": (REPO_ROOT / "backend/app/schemas/character.py").read_text(),
        "python_router": (REPO_ROOT / "backend/app/routers/characters.py").read_text(),
        "rust_candidate_write": (REPO_ROOT / "backend/app/services/rust_candidate_write.py").read_text(),
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
        "entrypoint": (REPO_ROOT / "docker-entrypoint.sh").read_text(),
        "public_route_family_fixture": module._read_json(module.PUBLIC_ROUTE_FAMILY_FIXTURE),
        "route_owner_manifest": (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_character_write_contract_truth_audit_is_ready_and_nonclaim():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "contract_fixture_ready": True,
        "rust_contract_surface_ready": True,
        "python_router_schema_ready": True,
        "gateway_public_route_boundary_ready": True,
        "route_matrix_docs_ready": True,
        "character_write_contract_truth_ready": True,
    }
    assert "not memory-write side-effect ownership beyond character row/default auto-fill config setup" in summary["non_claims"]
    assert "POST /api/v1/characters plus PATCH /api/v1/characters/{character_id} now route to Rust public handlers" in summary["conclusion"]
    assert summary["checks"]["contract_fixture"][
        "fixture_records_create_side_effects_and_nonclaims"
    ] is True
    assert summary["checks"]["contract_fixture"][
        "fixture_records_update_sparse_null_semantics_and_nonclaims"
    ] is True
    assert summary["checks"]["rust_contract_surface"][
        "rust_create_preflight_helper_is_internal_non_mutating_create_field_gate"
    ] is True
    assert summary["checks"]["rust_contract_surface"][
        "rust_update_preflight_helper_is_internal_non_mutating_owned_sparse_gate"
    ] is True
    assert "Rust-owned create/update routing" in summary["conclusion"]
    assert summary["character_write_current"] == {
        "character_write_current_ready": False,
        "create_preflight_boundary_ready": False,
        "update_preflight_boundary_ready": False,
        "python_side_effect_boundary_ready": False,
        "character_write_dependency_chain_ready": False,
        "character_write_nonclaims_preserved": False,
    }


def _character_write_summary(
    *,
    create_preflight_boundary: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "create_preflight_boundary": create_preflight_boundary
        or {
            "ready": True,
            "evidence_ref": "character-write/create-preflight-boundary.json",
        },
        "update_preflight_boundary": {
            "ready": True,
            "evidence_ref": "character-write/update-preflight-boundary.json",
        },
        "python_side_effect_boundary": {
            "ready": True,
            "evidence_ref": "character-write/python-side-effect-boundary.json",
        },
        "stop_line": stop_line
        or {
            "character_write_contract_truth_ready": True,
            "character_conversation_contract_truth_ready": True,
            "public_route_family_matrix_truth_ready": True,
            "route_owner_manifest_schema_truth_ready": True,
            "broad_api_default_unchanged": True,
        },
        "non_claims": non_claims
        or [
            "not Python characters rollback target remains; no mounted Python characters rollback target",
            "not memory-write side-effect ownership beyond character row/default auto-fill config setup",
            "not conversations/chat/SSE ownership",
            "not model-preset CRUD ownership",
            "not generated-image/media Vision side-effect ownership",
            "not schedulers/workers ownership",
            "not storage/artifact handoff",
            "not broad public /api cutover",
            "not Python retirement",
        ],
    }


def test_character_write_summary_can_satisfy_current_gate_only():
    module = _load_module()
    summary = _summary(module, character_write_summary=_character_write_summary())

    assert summary["character_write_current"] == {
        "character_write_current_ready": True,
        "create_preflight_boundary_ready": True,
        "update_preflight_boundary_ready": True,
        "python_side_effect_boundary_ready": True,
        "character_write_dependency_chain_ready": True,
        "character_write_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["character_write_contract_truth_ready"] is True


def test_character_write_summary_rejects_missing_create_evidence():
    module = _load_module()
    summary = _summary(
        module,
        character_write_summary=_character_write_summary(
            create_preflight_boundary={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["character_write_current"][
        "create_preflight_boundary_ready"
    ] is False
    assert summary["character_write_current"]["character_write_current_ready"] is False
    assert summary["stop_line"]["character_write_contract_truth_ready"] is True


def test_character_write_summary_rejects_missing_character_conversation_dependency():
    module = _load_module()
    summary = _summary(
        module,
        character_write_summary=_character_write_summary(
            stop_line={
                "character_write_contract_truth_ready": True,
                "character_conversation_contract_truth_ready": False,
                "public_route_family_matrix_truth_ready": True,
                "route_owner_manifest_schema_truth_ready": True,
                "broad_api_default_unchanged": True,
            },
        ),
    )

    assert summary["character_write_current"][
        "character_write_dependency_chain_ready"
    ] is False
    assert summary["character_write_current"]["character_write_current_ready"] is False
    assert summary["stop_line"]["character_write_contract_truth_ready"] is True


def test_character_write_summary_rejects_public_route_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        character_write_summary=_character_write_summary(
            non_claims=[
                "Character write evidence proves gateway-routed character POST/PATCH ownership."
            ],
        ),
    )

    assert summary["character_write_current"][
        "character_write_nonclaims_preserved"
    ] is False
    assert summary["character_write_current"]["character_write_current_ready"] is False
    assert summary["stop_line"]["character_write_contract_truth_ready"] is True


def test_character_write_contract_truth_rejects_unscoped_rust_owner_claim():
    module = _load_module()
    fixture = module._read_json(module.CONTRACT_FIXTURE)
    fixture["operations"][0]["traffic_owner"] = "Rust"
    fixture["operations"][0]["rust_public_router"] = "POST /api/v1/characters"

    summary = _summary(module, fixture=fixture)

    assert summary["checks"]["contract_fixture"][
        "fixture_records_operations_gateway_routed_to_rust_and_not_full_cutover"
    ] is False
    assert summary["stop_line"]["contract_fixture_ready"] is False


def test_character_write_contract_truth_rejects_missing_create_side_effect():
    module = _load_module()
    fixture = module._read_json(module.CONTRACT_FIXTURE)
    fixture["operations"][0]["python_side_effects"] = [
        effect
        for effect in fixture["operations"][0]["python_side_effects"]
        if "ensure_default_prompt_templates" not in effect
    ]

    summary = _summary(module, fixture=fixture)

    assert summary["checks"]["contract_fixture"][
        "fixture_records_create_side_effects_and_nonclaims"
    ] is False
    assert summary["stop_line"]["contract_fixture_ready"] is False


def test_character_write_contract_truth_rejects_missing_create_autofill_side_effect():
    module = _load_module()
    fixture = module._read_json(module.CONTRACT_FIXTURE)
    fixture["operations"][0]["python_side_effects"] = [
        effect
        for effect in fixture["operations"][0]["python_side_effects"]
        if "ensure_default_fill_scheme" not in effect
    ]

    summary = _summary(module, fixture=fixture)

    assert summary["checks"]["contract_fixture"][
        "fixture_records_create_side_effects_and_nonclaims"
    ] is False
    assert summary["stop_line"]["contract_fixture_ready"] is False


def test_character_write_contract_truth_rejects_missing_python_create_autofill_setup():
    module = _load_module()
    router = (REPO_ROOT / "backend/app/routers/characters.py").read_text()
    summary = _summary(
        module,
        python_router=router.replace(
            "fill_scheme = await ensure_default_fill_scheme(db, user.id)",
            "fill_scheme = None",
            1,
        ),
    )

    assert summary["checks"]["python_router_schema"][
        "python_create_router_keeps_default_scaffolding_and_autofill_side_effects"
    ] is False
    assert summary["stop_line"]["python_router_schema_ready"] is False


def test_character_write_contract_truth_rejects_missing_create_preflight_side_effect_catalog():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/character_create_preflight.rs"
    ).read_text()
    summary = _summary(
        module,
        character_create_preflight_rs=source.replace(
            '"ensure_default_prompt_templates(db, user.id)",',
            '"removed_default_prompt_templates",',
        ).replace(
            '&"ensure_default_prompt_templates(db, user.id)"',
            '&"removed_default_prompt_templates"',
        ),
    )

    assert summary["checks"]["rust_contract_surface"][
        "rust_create_preflight_helper_is_internal_non_mutating_create_field_gate"
    ] is False
    assert summary["stop_line"]["rust_contract_surface_ready"] is False

def test_character_write_contract_truth_rejects_missing_create_preflight_helper():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/character_create_preflight.rs"
    ).read_text()
    summary = _summary(
        module,
        character_create_preflight_rs=source.replace(
            "pub fn preflight_character_create(",
            "pub fn preflight_character_create_removed(",
            1,
        ),
    )

    assert summary["checks"]["rust_contract_surface"][
        "rust_create_preflight_helper_is_internal_non_mutating_create_field_gate"
    ] is False
    assert summary["stop_line"]["rust_contract_surface_ready"] is False


def test_character_write_contract_truth_rejects_mutating_create_preflight_sql():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/character_create_preflight.rs"
    ).read_text()
    summary = _summary(
        module,
        character_create_preflight_rs=source
        + '\nconst BAD_CHARACTER_CREATE_INSERT: &str = "INSERT INTO ai_characters";\n',
    )

    assert summary["checks"]["rust_contract_surface"][
        "rust_create_preflight_helper_is_internal_non_mutating_create_field_gate"
    ] is False
    assert summary["stop_line"]["rust_contract_surface_ready"] is False


def test_character_write_contract_truth_rejects_missing_python_create_preflight_call():
    module = _load_module()
    router = (REPO_ROOT / "backend/app/routers/characters.py").read_text()
    summary = _summary(
        module,
        python_router=router.replace(
            "await preflight_candidate_character_create",
            "await removed_preflight_candidate_character_create",
            1,
        ),
    )

    assert summary["checks"]["python_router_schema"][
        "python_create_router_keeps_default_scaffolding_and_autofill_side_effects"
    ] is False
    assert summary["stop_line"]["python_router_schema_ready"] is False


def test_character_write_contract_truth_rejects_update_sparse_semantics_drift():
    module = _load_module()
    fixture = module._read_json(module.CONTRACT_FIXTURE)
    fixture["operations"][1]["request_shape"][0] = "CharacterUpdate writes a full payload"

    summary = _summary(module, fixture=fixture)

    assert summary["checks"]["contract_fixture"][
        "fixture_records_update_sparse_null_semantics_and_nonclaims"
    ] is False
    assert summary["stop_line"]["contract_fixture_ready"] is False


def test_character_write_contract_truth_rejects_missing_update_preflight_helper():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/character_update_preflight.rs"
    ).read_text()
    summary = _summary(
        module,
        character_update_preflight_rs=source.replace(
            "pub async fn preflight_character_update(",
            "pub async fn preflight_character_update_removed(",
            1,
        ),
    )

    assert summary["checks"]["rust_contract_surface"][
        "rust_update_preflight_helper_is_internal_non_mutating_owned_sparse_gate"
    ] is False
    assert summary["stop_line"]["rust_contract_surface_ready"] is False


def test_character_write_contract_truth_rejects_mutating_update_preflight_sql():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/character_update_preflight.rs"
    ).read_text()
    summary = _summary(
        module,
        character_update_preflight_rs=source
        + '\nconst BAD_CHARACTER_UPDATE_SQL: &str = "UPDATE ai_characters";\n',
    )

    assert summary["checks"]["rust_contract_surface"][
        "rust_update_preflight_helper_is_internal_non_mutating_owned_sparse_gate"
    ] is False
    assert summary["stop_line"]["rust_contract_surface_ready"] is False


def test_character_write_contract_truth_rejects_missing_python_update_preflight_call():
    module = _load_module()
    router = (REPO_ROOT / "backend/app/routers/characters.py").read_text()
    summary = _summary(
        module,
        python_router=router.replace(
            "await preflight_candidate_character_update",
            "await removed_preflight_candidate_character_update",
            1,
        ),
    )

    assert summary["checks"]["python_router_schema"][
        "python_update_router_keeps_sparse_null_and_validation_shape"
    ] is False
    assert summary["stop_line"]["python_router_schema_ready"] is False


def test_character_write_contract_truth_rejects_missing_public_post_route():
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

    assert summary["checks"]["gateway_public_route_boundary"][
        "rust_public_api_has_character_create_update_route_owner"
    ] is False
    assert summary["stop_line"]["gateway_public_route_boundary_ready"] is False


def test_character_write_contract_truth_rejects_missing_public_update_handler():
    module = _load_module()
    characters_rs = (REPO_ROOT / "rust/crates/api-shell/src/public_api/characters.rs").read_text()
    summary = _summary(
        module,
        characters_public_api_rs=characters_rs.replace(
            "pub async fn update_character(",
            "pub async fn removed_update_character(",
            1,
        ),
    )

    assert summary["checks"]["gateway_public_route_boundary"][
        "rust_character_public_handler_has_create_update_handlers"
    ] is False
    assert summary["stop_line"]["gateway_public_route_boundary_ready"] is False


def test_character_write_contract_truth_rejects_broad_character_gateway_exception():
    module = _load_module()
    nginx_conf = (REPO_ROOT / "nginx.conf").read_text()
    injected = nginx_conf.replace(
        "        location /api/ {",
        "        location ^~ /api/v1/characters { proxy_pass http://${RUST_API_UPSTREAM}; }\n"
        "        location /api/ {",
        1,
    )

    summary = _summary(module, nginx_conf=injected)

    assert summary["checks"]["gateway_public_route_boundary"][
        "nginx_routes_character_post_patch_to_rust_with_default_fallback"
    ] is False
    assert summary["stop_line"]["gateway_public_route_boundary_ready"] is False
