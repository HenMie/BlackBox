from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.provider_validation import validate_api_key


@pytest.mark.asyncio
async def test_validate_api_key_blocks_private_network_custom_base_url():
    ok, message = await validate_api_key(
        "openai",
        "sk-test",
        base_url="https://127.0.0.1:4000/v1",
    )

    assert ok is False
    assert "private network" in message


@pytest.mark.asyncio
async def test_validate_api_key_blocks_non_https_custom_base_url():
    ok, message = await validate_api_key(
        "openai",
        "sk-test",
        base_url="http://public.example/v1",
    )

    assert ok is False
    assert "HTTPS" in message


@pytest.mark.asyncio
async def test_validate_api_key_marks_provider_auth_failure_as_invalid_key():
    mock_response = MagicMock(status_code=401)
    mock_client = AsyncMock()
    mock_client.request = AsyncMock(return_value=mock_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("app.services.provider_validation.httpx.AsyncClient", return_value=mock_client):
        ok, message = await validate_api_key("openai", "sk-test")

    assert ok is False
    assert message == "API key is invalid: HTTP 401"


@pytest.mark.asyncio
async def test_validate_api_key_rejects_missing_provider_endpoint_support():
    ok, message = await validate_api_key("custom", "sk-test")

    assert ok is True
    assert message == "Validation not supported for this provider"
