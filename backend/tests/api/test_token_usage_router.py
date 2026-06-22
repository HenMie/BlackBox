"""Mount-state tests for the retired Python token usage router."""

from app.main import app
from app.routers import token_usage


def test_token_usage_public_routes_are_not_mounted_on_python_app():
    """Public token usage routes are Rust-owned, not Python FastAPI mounted."""
    mounted_paths = {getattr(route, "path", None) for route in app.routes}

    assert "/api/v1/usage/tokens/history" not in mounted_paths
    assert "/api/v1/usage/tokens/summary" not in mounted_paths
    assert "/api/v1/usage/tokens/aggregate" not in mounted_paths


def test_token_usage_router_remains_importable_reference_only():
    """Compatibility/reference module stays importable but is not app-mounted."""
    reference_paths = {route.path for route in token_usage.router.routes}

    assert reference_paths == {
        "/api/v1/usage/tokens/history",
        "/api/v1/usage/tokens/summary",
        "/api/v1/usage/tokens/aggregate",
    }
    assert token_usage.router.prefix == "/api/v1/usage/tokens"
