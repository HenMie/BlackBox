"""Unit tests for app.auth -- password hashing, JWT tokens, and Redis blacklisting."""

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest

from app.auth import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    decode_token,
    blacklist_refresh_token,
    is_refresh_token_used,
    mark_refresh_token_used_once,
)


# ---------------------------------------------------------------------------
# hash_password / verify_password
# ---------------------------------------------------------------------------

class TestPasswordHashing:
    def test_hash_returns_bcrypt_string(self):
        hashed = hash_password("secret123")
        assert hashed.startswith("$2b$") or hashed.startswith("$2a$")

    def test_hash_is_not_plaintext(self):
        hashed = hash_password("secret123")
        assert hashed != "secret123"

    def test_verify_correct_password(self):
        hashed = hash_password("correct-horse-battery-staple")
        assert verify_password("correct-horse-battery-staple", hashed) is True

    def test_verify_wrong_password(self):
        hashed = hash_password("correct")
        assert verify_password("wrong", hashed) is False

    def test_different_hashes_for_same_password(self):
        h1 = hash_password("same")
        h2 = hash_password("same")
        # bcrypt uses a random salt, so hashes differ
        assert h1 != h2
        # But both verify correctly
        assert verify_password("same", h1) is True
        assert verify_password("same", h2) is True

    def test_empty_password(self):
        hashed = hash_password("")
        assert verify_password("", hashed) is True
        assert verify_password("notempty", hashed) is False


# ---------------------------------------------------------------------------
# create_access_token / create_refresh_token
# ---------------------------------------------------------------------------

class TestTokenCreation:
    def test_access_token_decodes_correctly(self):
        user_id = str(uuid.uuid4())
        token = create_access_token(user_id)
        payload = decode_token(token)
        assert payload is not None
        assert payload["sub"] == user_id
        assert payload["type"] == "access"
        assert "jti" in payload
        assert "exp" in payload

    def test_refresh_token_decodes_correctly(self):
        user_id = str(uuid.uuid4())
        token = create_refresh_token(user_id)
        payload = decode_token(token)
        assert payload is not None
        assert payload["sub"] == user_id
        assert payload["type"] == "refresh"
        assert "jti" in payload

    def test_access_token_has_unique_jti(self):
        user_id = str(uuid.uuid4())
        t1 = create_access_token(user_id)
        t2 = create_access_token(user_id)
        p1 = decode_token(t1)
        p2 = decode_token(t2)
        assert p1["jti"] != p2["jti"]

    def test_refresh_token_has_unique_jti(self):
        user_id = str(uuid.uuid4())
        t1 = create_refresh_token(user_id)
        t2 = create_refresh_token(user_id)
        p1 = decode_token(t1)
        p2 = decode_token(t2)
        assert p1["jti"] != p2["jti"]

    def test_access_token_expiry_is_in_future(self):
        token = create_access_token("user1")
        payload = decode_token(token)
        exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
        now = datetime.now(timezone.utc)
        assert exp > now

    def test_refresh_token_expiry_is_in_future(self):
        token = create_refresh_token("user1")
        payload = decode_token(token)
        exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
        now = datetime.now(timezone.utc)
        assert exp > now
        # Refresh should expire much later than access (days vs minutes)
        assert exp > now + timedelta(hours=1)


# ---------------------------------------------------------------------------
# decode_token
# ---------------------------------------------------------------------------

class TestDecodeToken:
    def test_decode_valid_token(self):
        token = create_access_token("user-abc")
        result = decode_token(token)
        assert result is not None
        assert result["sub"] == "user-abc"

    def test_decode_invalid_token_returns_none(self):
        result = decode_token("not.a.valid.token")
        assert result is None

    def test_decode_tampered_token_returns_none(self):
        token = create_access_token("user-abc")
        # Tamper with the token by flipping a character
        tampered = token[:-5] + "XXXXX"
        result = decode_token(tampered)
        assert result is None

    def test_decode_empty_string_returns_none(self):
        result = decode_token("")
        assert result is None


# ---------------------------------------------------------------------------
# blacklist_refresh_token / is_refresh_token_used
# ---------------------------------------------------------------------------

class TestBlacklisting:
    @pytest.mark.asyncio
    async def test_blacklist_calls_redis_set(self):
        mock_redis = AsyncMock()
        mock_redis.set = AsyncMock()
        jti = "test-jti-123"

        with patch("app.auth.redis_client", mock_redis):
            await blacklist_refresh_token(jti)

        mock_redis.set.assert_awaited_once()
        call_args = mock_redis.set.call_args
        # First positional arg should be the key
        assert call_args[0][0] == f"used_rt:{jti}"
        assert call_args[0][1] == "1"
        # Should have 'ex' kwarg for TTL
        assert "ex" in call_args[1] or len(call_args[0]) > 2

    @pytest.mark.asyncio
    async def test_is_refresh_token_used_returns_false_when_not_blacklisted(self):
        mock_redis = AsyncMock()
        mock_redis.exists = AsyncMock(return_value=0)

        with patch("app.auth.redis_client", mock_redis):
            result = await is_refresh_token_used("unused-jti")

        assert result is False
        mock_redis.exists.assert_awaited_once_with("used_rt:unused-jti")

    @pytest.mark.asyncio
    async def test_is_refresh_token_used_returns_true_when_blacklisted(self):
        mock_redis = AsyncMock()
        mock_redis.exists = AsyncMock(return_value=1)

        with patch("app.auth.redis_client", mock_redis):
            result = await is_refresh_token_used("used-jti")

        assert result is True

    @pytest.mark.asyncio
    async def test_mark_refresh_token_used_once_returns_true_for_first_use(self):
        mock_redis = AsyncMock()
        mock_redis.set = AsyncMock(return_value=True)

        with patch("app.auth.redis_client", mock_redis):
            result = await mark_refresh_token_used_once("fresh-jti")

        assert result is True
        mock_redis.set.assert_awaited_once()
        call_args = mock_redis.set.call_args
        assert call_args[0][0] == "used_rt:fresh-jti"
        assert call_args[1]["nx"] is True
        assert "ex" in call_args[1]

    @pytest.mark.asyncio
    async def test_mark_refresh_token_used_once_returns_false_when_reused(self):
        mock_redis = AsyncMock()
        mock_redis.set = AsyncMock(return_value=None)

        with patch("app.auth.redis_client", mock_redis):
            result = await mark_refresh_token_used_once("used-jti")

        assert result is False
