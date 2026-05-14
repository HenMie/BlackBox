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
        assert surface["rollback_target"].startswith("Python")
        assert surface["cutover_ready"] is False
        assert surface["rust_internal_helpers"]

    assert CONTRACTS["surfaces"][0]["phase_f_batch"] == (
        "F-B provider credential CRUD/official-validation exception with provider/model/prompt/settings residual prep"
    )
    assert CONTRACTS["surfaces"][0]["db_write_owner"] == (
        "hybrid (Rust public provider credential create/delete/is_valid status writes; Python rollback router remains mounted)"
    )
    assert CONTRACTS["surfaces"][1]["phase_f_batch"] == "F-B provider/model/prompt/settings prep"
    assert CONTRACTS["surfaces"][1]["db_write_owner"] == (
        "hybrid (Rust for default prompt template/scheme scaffolding auto-create/self-heal on GET read paths; Python for residual prompt writes/preview)"
    )
    assert CONTRACTS["surfaces"][2]["phase_f_batch"] == "F-B provider/model/prompt/settings prep"
    assert CONTRACTS["surfaces"][2]["db_write_owner"] == (
        "hybrid (Rust public model-preset validation without DB writeback plus settings assignment PATCH profile writes; Python for model-preset CRUD writes and rollback router remains mounted)"
    )

    assert CONTRACTS["surfaces"][0]["gateway_surface"] == (
        "GET/POST/OPTIONS /api/v1/providers/credentials, GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}, and POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate -> RUST_API_UPSTREAM exact/regex exceptions with non-matching methods falling back to DEFAULT_API_UPSTREAM; provider credential validation uses stored credentials with base_url=None; public model-preset validation has its own Rust gateway exception with public HTTPS-only custom base_url guards, while prompt templates/render-preview, prompt-schemes, model-preset CRUD writes, and broad location /api/ remain DEFAULT_API_UPSTREAM; settings assignment PATCH has its own Rust gateway exception"
    )
    assert CONTRACTS["surfaces"][0]["traffic_owner"] == (
        "hybrid (provider credential list/detail/create/delete/official-validation -> Rust; public model-preset validation and settings assignment PATCH are tracked on the model/settings surface; prompt/model residual writes stay Python)"
    )
    assert CONTRACTS["surfaces"][1]["gateway_surface"] == (
        "GET/OPTIONS /api/v1/prompts/variables plus GET/OPTIONS /api/v1/prompts/templates, /api/v1/prompts/templates/{template_id}, /api/v1/prompts/templates/{template_id}/blocks, /api/v1/prompts/templates/{template_id}/bound-characters, /api/v1/prompt-schemes, /api/v1/prompt-schemes/{scheme_id}, and /api/v1/prompt-schemes/{scheme_id}/bound-characters -> RUST_API_UPSTREAM exact/regex exceptions with non-GET/OPTIONS fallback to DEFAULT_API_UPSTREAM; render-preview, prompt template/block/scheme writes, model-preset CRUD writes, and broad location /api/ remain DEFAULT_API_UPSTREAM; public model-preset validation and settings assignment PATCH have their own Rust gateway exceptions"
    )
    assert CONTRACTS["surfaces"][1]["traffic_owner"] == (
        "hybrid (prompt variable/template/scheme GET/OPTIONS reads -> Rust with default scaffolding auto-create/self-heal side effects; render-preview and prompt template/block/scheme writes stay Python)"
    )
    assert CONTRACTS["surfaces"][2]["gateway_surface"] == (
        "GET/OPTIONS /api/v1/model-presets, GET/OPTIONS /api/v1/model-presets/{preset_id}, POST/OPTIONS /api/v1/model-presets/{preset_id}/validate, GET/OPTIONS /api/v1/settings/models, and GET/PATCH/OPTIONS /api/v1/settings/models/{task_type} -> RUST_API_UPSTREAM exact/regex exceptions with non-matching methods falling back to DEFAULT_API_UPSTREAM; model-preset CRUD writes, prompt templates/render-preview, prompt-schemes, and broad location /api/ remain DEFAULT_API_UPSTREAM"
    )
    assert CONTRACTS["surfaces"][2]["traffic_owner"] == (
        "hybrid (model-preset/settings-model GET/OPTIONS reads, model-preset validation POST, and settings assignment PATCH -> Rust; model-preset CRUD writes and prompt residual traffic stay Python)"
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
        "provider credential non-matching methods fall back to Python through DEFAULT_API_UPSTREAM",
    ]
    assert "GET/POST/OPTIONS /api/v1/providers/credentials" in provider_surface["rust_public_router"]
    assert "GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}" in provider_surface["rust_public_router"]
    assert "POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate" in provider_surface["rust_public_router"]
    assert "Provider credential list/detail/create/delete/official-validation now lands on Rust" in provider_surface["stop_line"]
    assert "does not migrate model-preset CRUD writes" in provider_surface["stop_line"]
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
        "prompt template/block/scheme/bound-character GET/OPTIONS route registration is gateway-routed to Rust, including default scaffolding auto-create/self-heal on the Rust read path; render-preview POST sidecar and prompt template/block/scheme write sidecar registration exist but token metrics and residual writes remain Python production truth"
        in prompt_surface["safety_guards"]
    )
    assert "template/block/scheme" in prompt_surface["stop_line"]
    assert "bound-character" in prompt_surface["stop_line"]
    assert "narrow gateway-routed Rust exception" in prompt_surface["stop_line"]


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
    assert "settings assignment PATCH now land on Rust" in model_surface["stop_line"]
    assert "public preset CRUD writes" in model_surface["stop_line"]
    assert "settings assignment full settings ownership" in model_surface["stop_line"]


def test_provider_model_prompt_contracts_remain_prep_not_public_cutover():
    assert CONTRACTS["non_claims"] == [
        "not provider/model/prompt/settings full cutover beyond provider credential CRUD/official-validation, public model-preset validation POST, settings assignment PATCH, and GET/OPTIONS read exceptions",
        "not public /api/v1/prompts route-family cutover beyond variables/template GET/OPTIONS reads plus default scaffolding side effects",
        "not public /api/v1/prompt-schemes write cutover beyond GET/OPTIONS reads plus default scheme scaffolding side effects",
        "not public /api/v1/model-presets or /api/v1/settings/models full cutover beyond model/settings GET/OPTIONS reads, model-preset validation POST, and settings assignment PATCH exception",
        "not admin/settings route ownership transfer",
        "not broad public /api cutover",
        "not storage/artifact ownership handoff",
        "not Python retirement",
    ]
