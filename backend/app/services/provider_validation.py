"""Shared API key validation endpoint configuration for LLM providers."""

from __future__ import annotations

import httpx

VALIDATION_ENDPOINTS: dict[str, dict] = {
    "openai": {"url": "https://api.openai.com/v1/models", "header": "Authorization", "prefix": "Bearer "},
    "claude": {"url": "https://api.anthropic.com/v1/models", "header": "x-api-key", "prefix": "", "extra_headers": {"anthropic-version": "2023-06-01"}},
    "gemini": {"url": "https://generativelanguage.googleapis.com/v1beta/models?key={key}", "header": None, "prefix": ""},
    "novelai": {"url": "https://api.novelai.net/user/information", "header": "Authorization", "prefix": "Bearer "},
}


def _custom_validation_candidates(provider: str, base_url: str) -> list[dict]:
    """Build candidate probe endpoints for a custom base_url."""
    base = base_url.strip().rstrip("/")
    if not base:
        return []

    # Most custom gateways are OpenAI-compatible.
    candidates: list[dict] = [
        {"url": f"{base}/models", "header": "Authorization", "prefix": "Bearer "},
    ]

    if provider == "claude":
        candidates.insert(0, {
            "url": f"{base}/models",
            "header": "x-api-key",
            "prefix": "",
            "extra_headers": {"anthropic-version": "2023-06-01"},
        })
    elif provider == "novelai":
        candidates.insert(0, {
            "url": f"{base}/user/information",
            "header": "Authorization",
            "prefix": "Bearer ",
        })
    elif provider == "gemini":
        candidates.append({
            "url": f"{base}/models?key={{key}}",
            "header": None,
            "prefix": "",
        })

    return candidates


async def _probe(client: httpx.AsyncClient, config: dict, api_key: str) -> tuple[bool, str]:
    url = config["url"].format(key=api_key)
    headers = {}
    if config.get("header"):
        headers[config["header"]] = f"{config['prefix']}{api_key}"
    if extra := config.get("extra_headers"):
        headers.update(extra)
    method = config.get("method", "GET")
    resp = await client.request(method, url, headers=headers)

    if resp.status_code < 400:
        return True, "API key is valid"
    return False, f"Validation failed: HTTP {resp.status_code}"


async def validate_api_key(provider: str, api_key: str, base_url: str | None = None) -> tuple[bool, str]:
    """Validate an API key against provider endpoint.

    Returns (is_valid, message).
    """
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            # If user provided custom base_url, validate against that endpoint first.
            if base_url:
                first_error: tuple[bool, str] | None = None
                for config in _custom_validation_candidates(provider, base_url):
                    result = await _probe(client, config, api_key)
                    if result[0]:
                        return result
                    if first_error is None:
                        first_error = result
                if first_error is not None:
                    return first_error

            config = VALIDATION_ENDPOINTS.get(provider)
            if not config:
                return True, "Validation not supported for this provider"

            return await _probe(client, config, api_key)
    except httpx.HTTPError as e:
        return False, f"Connection error: {e}"
