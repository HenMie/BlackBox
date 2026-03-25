import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.provider_validation import validate_api_key

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
PROVIDER_FIXTURE = json.loads((FIXTURES_DIR / "provider_validation_contracts.json").read_text())


@pytest.mark.asyncio
@pytest.mark.parametrize("case", PROVIDER_FIXTURE["cases"], ids=lambda case: case["name"])
async def test_provider_validation_contracts(case):
    async def _run_case():
        return await validate_api_key(
            case["provider"],
            case["api_key"],
            base_url=case.get("base_url"),
        )

    if "mock_status" in case:
        mock_response = MagicMock(status_code=case["mock_status"])
        mock_client = AsyncMock()
        mock_client.request = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        with patch("app.services.provider_validation.httpx.AsyncClient", return_value=mock_client):
            ok, message = await _run_case()
    else:
        ok, message = await _run_case()

    assert ok is case["ok"]
    if "message_equals" in case:
        assert message == case["message_equals"]
    if "message_contains" in case:
        assert case["message_contains"] in message
