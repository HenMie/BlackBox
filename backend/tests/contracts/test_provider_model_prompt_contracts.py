import json
from pathlib import Path


FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
CONTRACTS = json.loads((FIXTURES_DIR / "provider_model_prompt_contracts.json").read_text())


def test_provider_model_prompt_contracts_keep_f_b_surfaces_python_owned():
    assert [surface["route_family"] for surface in CONTRACTS["surfaces"]] == [
        "/api/v1/providers/credentials",
        "/api/v1/prompts + /api/v1/prompt-schemes",
        "/api/v1/model-presets + /api/v1/settings/models",
    ]

    for surface in CONTRACTS["surfaces"]:
        assert surface["phase_f_batch"] == "F-B provider/model/prompt/settings prep"
        assert surface["rust_public_router"] is not None
        assert "GET /api/v1" in surface["rust_public_router"] or "GET/OPTIONS /api/v1" in surface["rust_public_router"]
        assert surface["db_write_owner"] == "Python"
        assert surface["rollback_target"].startswith("Python")
        assert surface["cutover_ready"] is False
        assert surface["rust_internal_helpers"]

    assert CONTRACTS["surfaces"][0]["gateway_surface"] == (
        "broad location /api/ -> DEFAULT_API_UPSTREAM; direct Rust sidecar has no nginx exception"
    )
    assert CONTRACTS["surfaces"][0]["traffic_owner"] == "Python"
    assert CONTRACTS["surfaces"][1]["gateway_surface"] == (
        "GET/OPTIONS /api/v1/prompts/variables -> RUST_API_UPSTREAM exact-match with non-GET/OPTIONS fallback to DEFAULT_API_UPSTREAM; prompt templates/render-preview, prompt-schemes, and broad location /api/ remain DEFAULT_API_UPSTREAM"
    )
    assert CONTRACTS["surfaces"][1]["traffic_owner"].startswith("hybrid")
    assert CONTRACTS["surfaces"][2]["gateway_surface"] == (
        "broad location /api/ -> DEFAULT_API_UPSTREAM; direct Rust sidecar has no nginx exception"
    )
    assert CONTRACTS["surfaces"][2]["traffic_owner"] == "Python"


def test_provider_model_prompt_contracts_preserve_provider_validation_security_stop_line():
    provider_surface = CONTRACTS["surfaces"][0]

    assert provider_surface["route_family"] == "/api/v1/providers/credentials"
    assert provider_surface["safety_guards"] == [
        "custom base_url validation requires HTTPS",
        "custom base_url validation blocks localhost/private-network targets",
        "custom base_url validation rejects embedded credentials",
        "validation success remains limited to explicit trusted HTTP success codes",
    ]
    assert "GET /api/v1/providers/credentials" in provider_surface["rust_public_router"]
    assert "POST /api/v1/providers/credentials" in provider_surface["rust_public_router"]
    assert "GET /api/v1/providers/credentials/{credential_id}" in provider_surface["rust_public_router"]
    assert "DELETE /api/v1/providers/credentials/{credential_id}" in provider_surface["rust_public_router"]
    assert "create/delete/validate write-prep sidecars" in provider_surface["stop_line"]
    assert "provider credential validation gateway ownership" in provider_surface["stop_line"]
    assert "gateway ownership" in provider_surface["stop_line"]
    assert "public HTTPS targets" in provider_surface["stop_line"]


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
        "prompt variables catalog is a read-only Rust gateway exception that ignores legacy scope like Python"
        in prompt_surface["safety_guards"]
    )
    assert (
        "prompt template/block/scheme/bound-character/model-preset/settings-model read sidecar route registration plus render-preview POST sidecar and prompt template/block/scheme write sidecar registration exists; token metrics remain Python production truth"
        in prompt_surface["safety_guards"]
    )
    assert "template/block/scheme" in prompt_surface["stop_line"]
    assert "bound-character" in prompt_surface["stop_line"]
    assert "narrow gateway-routed Rust exception" in prompt_surface["stop_line"]


def test_provider_model_prompt_contracts_record_settings_assignment_write_prep():
    model_surface = CONTRACTS["surfaces"][2]

    assert model_surface["route_family"] == "/api/v1/model-presets + /api/v1/settings/models"
    assert "POST /api/v1/model-presets/{preset_id}/validate" in model_surface["rust_public_router"]
    assert "GET/PATCH /api/v1/settings/models/{task_type}" in model_surface["rust_public_router"]
    safety = " ".join(model_surface["safety_guards"])
    assert "model preset validate POST sidecar" in safety
    assert "public HTTPS-only custom base_url guards" in safety
    assert "settings assignment PATCH sidecar route registration" in safety
    assert "model preset validation POST sidecar registration" in model_surface["stop_line"]
    assert "provider validation gateway ownership" in model_surface["stop_line"]
    assert "production settings assignment route ownership" in model_surface["stop_line"]


def test_provider_model_prompt_contracts_remain_prep_not_public_cutover():
    assert CONTRACTS["non_claims"] == [
        "not public /api/v1/providers/credentials cutover",
        "not public /api/v1/prompts route-family cutover beyond variables catalog GET/OPTIONS",
        "not public /api/v1/prompt-schemes cutover",
        "not public /api/v1/model-presets or /api/v1/settings/models cutover",
        "not admin/settings route ownership transfer",
        "not broad public /api cutover",
        "not storage/artifact ownership handoff",
        "not Python retirement",
    ]
