import json
from pathlib import Path


FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
CONTRACTS = json.loads((FIXTURES_DIR / "provider_model_prompt_contracts.json").read_text())


def test_provider_model_prompt_contracts_keep_f_b_surfaces_bounded():
    assert [surface["route_family"] for surface in CONTRACTS["surfaces"]] == [
        "/api/v1/providers/credentials",
        "/api/v1/prompts + /api/v1/prompt-schemes",
        "/api/v1/model-presets + /api/v1/settings/models",
    ]

    for surface in CONTRACTS["surfaces"]:
        assert surface["rust_public_router"] is not None
        assert (
            "GET /api/v1" in surface["rust_public_router"]
            or "GET/OPTIONS /api/v1" in surface["rust_public_router"]
            or "GET/POST/OPTIONS /api/v1/providers/credentials" in surface["rust_public_router"]
        )
        assert surface["traffic_owner"] == (
            "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; "
            "no mounted Python provider/model/prompt/settings rollback target)"
        )
        assert surface["rollback_target"] == (
            "No Python provider/model/prompt/settings rollback target; "
            "restore reviewed Python route targets or approved service before rollback"
        )
        assert all(
            "compatibility/reference only; not mounted" in router
            for router in surface["python_routers"]
        )
        assert surface["cutover_ready"] is False
        assert surface["rust_internal_helpers"]

    assert CONTRACTS["surfaces"][0]["phase_f_batch"] == (
        "F-B provider credential route-family Rust-owned; Python rollback target retired"
    )
    assert CONTRACTS["surfaces"][0]["db_write_owner"] == (
        "Rust public provider credential create/delete/is_valid status writes; Python providers router not mounted"
    )
    assert CONTRACTS["surfaces"][1]["phase_f_batch"] == (
        "F-B prompt and prompt-scheme route-family Rust-owned; Python rollback targets retired"
    )
    assert CONTRACTS["surfaces"][1]["db_write_owner"] == (
        "Rust public prompt template/block/scheme handlers plus default scaffolding and read-only render-preview/token-estimate responses; Python prompts and prompt_schemes routers not mounted"
    )
    assert CONTRACTS["surfaces"][2]["phase_f_batch"] == (
        "F-B model-preset/settings-model route-family Rust-owned; Python rollback targets retired"
    )
    assert CONTRACTS["surfaces"][2]["db_write_owner"] == (
        "Rust public model-preset create/update/delete, model-preset validation, and settings assignment handlers; Python model_presets and model_config routers not mounted; admin model-preset/task-default ownership remains separate"
    )

    assert CONTRACTS["surfaces"][0]["gateway_surface"] == (
        "GET/POST/OPTIONS /api/v1/providers/credentials, GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}, and POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate -> RUST_API_UPSTREAM exact/regex exceptions; non-matching methods fall back to DEFAULT_API_UPSTREAM where Python app has no mounted provider/model/prompt/settings rollback target; provider credential validation uses stored credentials with base_url=None; public model-preset CRUD/validation has its own Rust gateway exception with public HTTPS-only custom base_url guards; broad location /api/ remains DEFAULT_API_UPSTREAM; admin model-preset CRUD/validate/decrypt is tracked on the admin surface"
    )
    assert CONTRACTS["surfaces"][0]["traffic_owner"] == (
        "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; no mounted Python provider/model/prompt/settings rollback target)"
    )
    assert CONTRACTS["surfaces"][1]["gateway_surface"] == (
        "GET/OPTIONS /api/v1/prompts/variables, POST/OPTIONS /api/v1/prompts/render-preview, GET/POST/OPTIONS /api/v1/prompts/templates, GET/PATCH/DELETE/OPTIONS /api/v1/prompts/templates/{template_id}, POST/OPTIONS /api/v1/prompts/templates/{template_id}/duplicate, GET/POST/OPTIONS /api/v1/prompts/templates/{template_id}/blocks, PATCH/DELETE/OPTIONS /api/v1/prompts/blocks/{block_id}, POST/OPTIONS /api/v1/prompts/templates/{template_id}/blocks/reorder, GET/OPTIONS /api/v1/prompts/templates/{template_id}/bound-characters, GET/POST/OPTIONS /api/v1/prompt-schemes, GET/PATCH/DELETE/OPTIONS /api/v1/prompt-schemes/{scheme_id}, and GET/OPTIONS /api/v1/prompt-schemes/{scheme_id}/bound-characters -> RUST_API_UPSTREAM exact/regex exceptions; non-matching methods fall back to DEFAULT_API_UPSTREAM where Python app has no mounted provider/model/prompt/settings rollback target; broad location /api/ remains DEFAULT_API_UPSTREAM; public model-preset CRUD/validation and settings assignment PATCH have their own Rust gateway exceptions"
    )
    assert CONTRACTS["surfaces"][1]["traffic_owner"] == (
        "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; no mounted Python provider/model/prompt/settings rollback target)"
    )
    assert CONTRACTS["surfaces"][2]["gateway_surface"] == (
        "GET/POST/OPTIONS /api/v1/model-presets, GET/PATCH/DELETE/OPTIONS /api/v1/model-presets/{preset_id}, POST/OPTIONS /api/v1/model-presets/{preset_id}/validate, GET/OPTIONS /api/v1/settings/models, and GET/PATCH/OPTIONS /api/v1/settings/models/{task_type} -> RUST_API_UPSTREAM exact/regex exceptions; non-matching methods fall back to DEFAULT_API_UPSTREAM where Python app has no mounted provider/model/prompt/settings rollback target; public model-preset CRUD writes now land on Rust; broad location /api/ remains DEFAULT_API_UPSTREAM; prompt template/block writes and prompt-scheme writes have their own Rust gateway exceptions; admin model-preset CRUD/validate/decrypt and admin task-default ownership are tracked on the admin surface"
    )
    assert CONTRACTS["surfaces"][2]["traffic_owner"] == (
        "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; no mounted Python provider/model/prompt/settings rollback target)"
    )


def test_provider_model_prompt_contracts_preserve_provider_validation_security_stop_line():
    provider_surface = CONTRACTS["surfaces"][0]

    assert provider_surface["route_family"] == "/api/v1/providers/credentials"
    assert provider_surface["safety_guards"] == [
        "provider credential validation gateway exception uses stored credentials with base_url=None",
        "custom base_url validation is scoped to public model-preset validation and keeps HTTPS-only guards",
        "custom base_url validation blocks localhost/private-network targets",
        "custom base_url validation rejects embedded credentials",
        "validation success remains limited to explicit trusted HTTP success codes",
        "Python provider rollback target is not mounted; restore reviewed Python route target or approved service before rollback",
    ]
    assert "GET/POST/OPTIONS /api/v1/providers/credentials" in provider_surface["rust_public_router"]
    assert "GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}" in provider_surface["rust_public_router"]
    assert "POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate" in provider_surface["rust_public_router"]
    assert "Provider credential route-family Python rollback dependency is retired" in provider_surface["stop_line"]
    assert "not admin model-preset/admin task-default widening" in provider_surface["stop_line"]
    assert "broad /api cutover" in provider_surface["stop_line"]


def test_provider_model_prompt_contracts_record_prompt_bound_character_read_prep():
    prompt_surface = CONTRACTS["surfaces"][1]

    assert prompt_surface["route_family"] == "/api/v1/prompts + /api/v1/prompt-schemes"
    assert "/_internal/prompts/template-blocks/read-prep" in prompt_surface[
        "rust_internal_helpers"
    ]
    assert "/_internal/prompts/bound-characters/read-prep" in prompt_surface[
        "rust_internal_helpers"
    ]
    assert (
        "prompt variables catalog and prompt template/scheme GET/OPTIONS reads are Rust gateway exceptions with default scaffolding auto-create/self-heal side effects"
        in prompt_surface["safety_guards"]
    )
    assert (
        "prompt template/block CRUD/reorder, prompt-scheme CRUD, and prompt template/scheme bound-character route registration are gateway-routed to Rust; Python prompt rollback targets are not mounted"
        in prompt_surface["safety_guards"]
    )
    assert "Prompt and prompt-scheme route-family Python rollback dependencies are retired" in prompt_surface["stop_line"]
    assert "not conversations/chat ownership" in prompt_surface["stop_line"]
    assert "not Python retirement" in prompt_surface["stop_line"]


def test_provider_model_prompt_contracts_record_settings_assignment_write_prep():
    model_surface = CONTRACTS["surfaces"][2]

    assert model_surface["route_family"] == "/api/v1/model-presets + /api/v1/settings/models"
    assert "POST/OPTIONS /api/v1/model-presets/{preset_id}/validate" in model_surface["rust_public_router"]
    assert "GET/PATCH/OPTIONS /api/v1/settings/models/{task_type}" in model_surface["rust_public_router"]
    assert "PATCH /api/v1/settings/models/{task_type}" in model_surface["rust_public_router"]
    safety = " ".join(model_surface["safety_guards"])
    assert "model preset validation gateway exception" in safety
    assert "public HTTPS-only custom base_url guards" in safety
    assert "settings model task/preset compatibility" in safety
    assert "Model-preset/settings-model route-family Python rollback dependencies are retired" in model_surface["stop_line"]
    assert "not admin model-preset/admin task-default widening" in model_surface["stop_line"]
    assert "not Phase 5 decommission" in model_surface["stop_line"]


def test_provider_model_prompt_contracts_remain_prep_not_public_cutover():
    assert CONTRACTS["non_claims"] == [
        "not broad public /api cutover",
        "not full Python retirement",
        "not Phase 5 decommission",
        "not admin model-preset/admin task-default widening",
        "not conversations/chat ownership",
        "not memory runtime ownership",
        "not media/storage ownership",
        "not scheduler/runtime handoff",
        "not approval/review closure",
    ]
