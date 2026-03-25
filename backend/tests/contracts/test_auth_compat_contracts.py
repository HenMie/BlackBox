import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.auth import (
    blacklist_refresh_token,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    mark_refresh_token_used_once,
    verify_password,
)
from app.services.crypto import decrypt_api_key, encrypt_api_key, make_key_hint

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
AUTH_FIXTURE = json.loads((FIXTURES_DIR / "auth_compat_contracts.json").read_text())


def test_auth_token_contracts_match_fixture():
    access = create_access_token("user-1")
    refresh = create_refresh_token("user-1", role="admin")

    access_payload = decode_token(access)
    refresh_payload = decode_token(refresh)

    assert access_payload is not None
    assert refresh_payload is not None

    for claim in AUTH_FIXTURE["jwt_required_claims"]:
        assert claim in access_payload
        assert claim in refresh_payload

    assert access_payload["type"] == AUTH_FIXTURE["access_type"]
    assert refresh_payload["type"] == AUTH_FIXTURE["refresh_type"]
    assert refresh_payload["role"] == "admin"
    assert (
        refresh_payload["exp"] - access_payload["exp"]
        > AUTH_FIXTURE["refresh_longer_than_access_by_seconds"]
    )


def test_password_hash_contracts_match_fixture():
    hashed = hash_password("secret123")
    assert any(hashed.startswith(prefix) for prefix in AUTH_FIXTURE["bcrypt_prefixes"])
    assert verify_password("secret123", hashed) is True
    assert verify_password("wrong-password", hashed) is False


@pytest.mark.parametrize("case", AUTH_FIXTURE["key_hints"], ids=lambda case: case["api_key"])
def test_key_hint_contracts_match_fixture(case):
    assert make_key_hint(case["api_key"]) == case["expected_hint"]


def test_encrypted_provider_credential_contract_matches_fixture():
    plaintext = AUTH_FIXTURE["aes_roundtrip_plaintext"]
    encrypted = encrypt_api_key(plaintext)
    assert decrypt_api_key(encrypted) == plaintext


@pytest.mark.asyncio
async def test_refresh_replay_key_contracts_match_fixture():
    prefix = AUTH_FIXTURE["refresh_replay_key_prefix"]

    mock_redis = AsyncMock()
    mock_redis.set = AsyncMock(return_value=True)

    with patch("app.auth.redis_client", mock_redis):
        assert await mark_refresh_token_used_once("fresh-jti") is True
        await blacklist_refresh_token("used-jti")

    assert mock_redis.set.await_args_list[0].args[0] == f"{prefix}fresh-jti"
    assert mock_redis.set.await_args_list[1].args[0] == f"{prefix}used-jti"
