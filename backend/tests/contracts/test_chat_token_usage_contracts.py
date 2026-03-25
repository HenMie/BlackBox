from pathlib import Path
import json

import pytest

from tests.contracts.chat_contract_test_support import (
    assert_subset,
    collect_token_usage_estimated_fallback_events,
    collect_token_usage_exact_provider_events,
    event_payloads,
)

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
TOKEN_USAGE_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_token_usage_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_chat_token_usage_exact_provider_contract(monkeypatch, mock_db):
    events = await collect_token_usage_exact_provider_events(monkeypatch, mock_db)
    token_usage = event_payloads(events, "token_usage")[0]
    assert_subset(
        token_usage,
        TOKEN_USAGE_FIXTURE["token_usage_exact_provider"]["subset"],
        path="token_usage[exact]",
    )


@pytest.mark.asyncio
async def test_chat_token_usage_estimated_fallback_contract(monkeypatch, mock_db):
    events = await collect_token_usage_estimated_fallback_events(
        monkeypatch, mock_db
    )
    token_usage = event_payloads(events, "token_usage")[0]
    assert_subset(
        token_usage,
        TOKEN_USAGE_FIXTURE["token_usage_estimated_fallback"]["subset"],
        path="token_usage[estimated]",
    )
