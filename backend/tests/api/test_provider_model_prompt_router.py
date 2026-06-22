"""Mount-state tests for retired Python provider/model/prompt/settings routers."""

from app.main import app
from app.routers import model_config, model_presets, prompt_schemes, prompts, providers

RETIRED_PROVIDER_MODEL_PROMPT_PATHS = {
    "/api/v1/providers/credentials",
    "/api/v1/providers/credentials/{credential_id}",
    "/api/v1/providers/credentials/{credential_id}/validate",
    "/api/v1/prompts/variables",
    "/api/v1/prompts/render-preview",
    "/api/v1/prompts/templates",
    "/api/v1/prompts/templates/{template_id}",
    "/api/v1/prompts/templates/{template_id}/duplicate",
    "/api/v1/prompts/templates/{template_id}/bound-characters",
    "/api/v1/prompts/templates/{template_id}/blocks",
    "/api/v1/prompts/templates/{template_id}/blocks/reorder",
    "/api/v1/prompts/blocks/{block_id}",
    "/api/v1/prompt-schemes",
    "/api/v1/prompt-schemes/{scheme_id}",
    "/api/v1/prompt-schemes/{scheme_id}/bound-characters",
    "/api/v1/model-presets",
    "/api/v1/model-presets/{preset_id}",
    "/api/v1/model-presets/{preset_id}/validate",
    "/api/v1/settings/models",
    "/api/v1/settings/models/{task_type}",
}


def test_provider_model_prompt_public_routes_are_not_mounted_on_python_app():
    """G028 provider/model/prompt/settings paths are Rust-owned, not FastAPI-mounted."""
    mounted_paths = {getattr(route, "path", None) for route in app.routes}

    assert RETIRED_PROVIDER_MODEL_PROMPT_PATHS.isdisjoint(mounted_paths)


def test_provider_model_prompt_routers_remain_importable_reference_only():
    """Compatibility/reference router modules stay importable after app unmount."""
    reference_paths = {
        route.path
        for router in (
            providers.router,
            prompts.router,
            prompt_schemes.router,
            model_presets.router,
            model_config.router,
        )
        for route in router.routes
    }

    assert RETIRED_PROVIDER_MODEL_PROMPT_PATHS <= reference_paths
    assert providers.router.prefix == "/api/v1/providers/credentials"
    assert prompts.router.prefix == "/api/v1/prompts"
    assert prompt_schemes.router.prefix == "/api/v1/prompt-schemes"
    assert model_presets.router.prefix == "/api/v1/model-presets"
    assert model_config.router.prefix == "/api/v1/settings/models"
