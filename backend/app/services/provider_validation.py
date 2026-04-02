"""Shared API key validation endpoint configuration for LLM providers."""

from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlparse

import httpx

_REQUEST_TIMEOUT_SECONDS = 15
_ALLOWED_SCHEMES = {"https"}
_VALIDATION_SUCCESS_CODES = {200}

VALIDATION_ENDPOINTS: dict[str, dict] = {
    "openai": {"url": "https://api.openai.com/v1/models", "header": "Authorization", "prefix": "Bearer "},
    "claude": {"url": "https://api.anthropic.com/v1/models", "header": "x-api-key", "prefix": "", "extra_headers": {"anthropic-version": "2023-06-01"}},
    "gemini": {"url": "https://generativelanguage.googleapis.com/v1beta/models?key={key}", "header": None, "prefix": ""},
    "novelai": {"url": "https://api.novelai.net/user/information", "header": "Authorization", "prefix": "Bearer "},
}


def _is_forbidden_host(host: str) -> bool:
    normalized_host = host.strip().lower().rstrip('.')
    if not normalized_host:
        return True
    if normalized_host == 'localhost':
        return True
    try:
        ip = ipaddress.ip_address(normalized_host)
    except ValueError:
        return False
    return not ip.is_global


def _validate_custom_base_url(base_url: str) -> tuple[bool, str | None]:
    parsed = urlparse(base_url.strip())
    if parsed.scheme not in _ALLOWED_SCHEMES:
        return False, 'Custom base_url validation requires an HTTPS URL'
    if not parsed.hostname:
        return False, 'Custom base_url validation requires a hostname'
    if _is_forbidden_host(parsed.hostname):
        return False, 'Custom base_url validation blocks localhost and private network targets'
    if parsed.username or parsed.password:
        return False, 'Custom base_url validation does not allow embedded credentials'
    return True, None


def _custom_validation_candidates(provider: str, base_url: str) -> list[dict]:
    base = base_url.strip().rstrip('/')
    if not base:
        return []
    candidates: list[dict] = [
        {"url": f"{base}/models", "header": "Authorization", "prefix": "Bearer "},
    ]
    if provider == 'claude':
        candidates.insert(0, {
            "url": f"{base}/models",
            "header": "x-api-key",
            "prefix": '',
            "extra_headers": {"anthropic-version": "2023-06-01"},
        })
    elif provider == 'novelai':
        candidates.insert(0, {
            "url": f"{base}/user/information",
            "header": "Authorization",
            "prefix": 'Bearer ',
        })
    elif provider == 'gemini':
        candidates.append({
            "url": f"{base}/models?key={{key}}",
            "header": None,
            "prefix": '',
        })
    return candidates


def extract_validation_status_code(message: str) -> int | None:
    if message == "API key is valid":
        return 200

    match = re.search(r"HTTP (?P<status>\d{3})$", message)
    if not match:
        return None
    return int(match.group("status"))


async def _probe(client: httpx.AsyncClient, config: dict, api_key: str) -> tuple[bool, str]:
    url = config['url'].format(key=api_key)
    headers = {}
    if config.get('header'):
        headers[config['header']] = f"{config['prefix']}{api_key}"
    if extra := config.get('extra_headers'):
        headers.update(extra)
    method = config.get('method', 'GET')
    resp = await client.request(method, url, headers=headers)
    if resp.status_code in _VALIDATION_SUCCESS_CODES:
        return True, 'API key is valid'
    if resp.status_code in {401, 403}:
        return False, f'API key is invalid: HTTP {resp.status_code}'
    return False, f'Validation failed: HTTP {resp.status_code}'


async def validate_api_key(provider: str, api_key: str, base_url: str | None = None) -> tuple[bool, str]:
    try:
        async with httpx.AsyncClient(timeout=_REQUEST_TIMEOUT_SECONDS, follow_redirects=False) as client:
            if base_url:
                is_allowed, error = _validate_custom_base_url(base_url)
                if not is_allowed:
                    return False, error or 'Invalid custom base_url'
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
                return True, 'Validation not supported for this provider'
            return await _probe(client, config, api_key)
    except httpx.HTTPError as exc:
        return False, f'Connection error: {exc}'
