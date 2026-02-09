"""Unit tests for app.services.crypto -- AES-256-GCM encryption/decryption."""

import base64
import os
from unittest.mock import patch

import pytest

from app.services.crypto import encrypt_api_key, decrypt_api_key


# A valid 32-byte key, base64-encoded, for testing.
_TEST_KEY_BYTES = os.urandom(32)
_TEST_KEY_B64 = base64.b64encode(_TEST_KEY_BYTES).decode()


def _mock_settings(**overrides):
    """Create a mock Settings object with ENCRYPTION_KEY."""
    from unittest.mock import MagicMock
    s = MagicMock()
    s.ENCRYPTION_KEY = overrides.get("ENCRYPTION_KEY", _TEST_KEY_B64)
    return s


@pytest.fixture(autouse=True)
def _patch_settings():
    """Patch get_settings for all tests in this module."""
    with patch("app.services.crypto.get_settings", return_value=_mock_settings()):
        yield


# ---------------------------------------------------------------------------
# Roundtrip: encrypt then decrypt
# ---------------------------------------------------------------------------

class TestRoundtrip:
    def test_encrypt_decrypt_basic(self):
        plaintext = "sk-abcdef123456"
        encrypted = encrypt_api_key(plaintext)
        decrypted = decrypt_api_key(encrypted)
        assert decrypted == plaintext

    def test_encrypt_decrypt_empty_string(self):
        encrypted = encrypt_api_key("")
        decrypted = decrypt_api_key(encrypted)
        assert decrypted == ""

    def test_encrypt_decrypt_unicode(self):
        plaintext = "api-key-with-unicode-\u4f60\u597d"
        encrypted = encrypt_api_key(plaintext)
        decrypted = decrypt_api_key(encrypted)
        assert decrypted == plaintext

    def test_encrypt_decrypt_long_key(self):
        plaintext = "x" * 10000
        encrypted = encrypt_api_key(plaintext)
        decrypted = decrypt_api_key(encrypted)
        assert decrypted == plaintext


# ---------------------------------------------------------------------------
# Nonce randomness
# ---------------------------------------------------------------------------

class TestNonceRandomness:
    def test_different_ciphertexts_for_same_plaintext(self):
        """Each encryption should use a random nonce, producing different ciphertext."""
        plaintext = "sk-same-key"
        c1 = encrypt_api_key(plaintext)
        c2 = encrypt_api_key(plaintext)
        assert c1 != c2

    def test_both_decrypt_to_same_plaintext(self):
        plaintext = "sk-same-key"
        c1 = encrypt_api_key(plaintext)
        c2 = encrypt_api_key(plaintext)
        assert decrypt_api_key(c1) == plaintext
        assert decrypt_api_key(c2) == plaintext


# ---------------------------------------------------------------------------
# Invalid data
# ---------------------------------------------------------------------------

class TestInvalidData:
    def test_decrypt_garbage_raises(self):
        """Decrypting random garbage should raise an error."""
        garbage = base64.b64encode(os.urandom(50)).decode()
        with pytest.raises(Exception):
            decrypt_api_key(garbage)

    def test_decrypt_empty_raises(self):
        """Decrypting empty string should raise."""
        with pytest.raises(Exception):
            decrypt_api_key("")

    def test_decrypt_short_data_raises(self):
        """Data shorter than nonce (12 bytes) should fail."""
        short = base64.b64encode(b"\x00" * 5).decode()
        with pytest.raises(Exception):
            decrypt_api_key(short)

    def test_decrypt_tampered_ciphertext_raises(self):
        """Modifying ciphertext should fail authentication."""
        encrypted = encrypt_api_key("real-key")
        raw = base64.b64decode(encrypted)
        # Flip a byte in the ciphertext portion
        tampered = bytearray(raw)
        tampered[-1] ^= 0xFF
        tampered_b64 = base64.b64encode(bytes(tampered)).decode()
        with pytest.raises(Exception):
            decrypt_api_key(tampered_b64)


# ---------------------------------------------------------------------------
# Invalid key
# ---------------------------------------------------------------------------

class TestInvalidKey:
    def test_short_key_raises(self):
        short_key = base64.b64encode(b"\x00" * 16).decode()  # 16 bytes, not 32
        with patch("app.services.crypto.get_settings", return_value=_mock_settings(ENCRYPTION_KEY=short_key)):
            with pytest.raises(ValueError, match="32 bytes"):
                encrypt_api_key("something")

    def test_empty_key_raises(self):
        with patch("app.services.crypto.get_settings", return_value=_mock_settings(ENCRYPTION_KEY="")):
            with pytest.raises(Exception):
                encrypt_api_key("something")
