"""AES-256-GCM encryption/decryption for API key storage."""

from __future__ import annotations

import base64
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import get_settings

_NONCE_SIZE = 12  # 96 bits recommended for AES-GCM


def _get_key() -> bytes:
    raw = get_settings().ENCRYPTION_KEY
    key = base64.b64decode(raw)
    if len(key) != 32:
        raise ValueError("ENCRYPTION_KEY must decode to exactly 32 bytes (AES-256)")
    return key


def encrypt_api_key(plaintext: str) -> str:
    """Encrypt an API key with AES-256-GCM. Returns base64(nonce + ciphertext + tag)."""
    key = _get_key()
    nonce = os.urandom(_NONCE_SIZE)
    aesgcm = AESGCM(key)
    ciphertext = aesgcm.encrypt(nonce, plaintext.encode(), None)
    return base64.b64encode(nonce + ciphertext).decode()


def decrypt_api_key(encrypted: str) -> str:
    """Decrypt an AES-256-GCM encrypted API key."""
    key = _get_key()
    raw = base64.b64decode(encrypted)
    nonce = raw[:_NONCE_SIZE]
    ciphertext = raw[_NONCE_SIZE:]
    aesgcm = AESGCM(key)
    return aesgcm.decrypt(nonce, ciphertext, None).decode()


def make_key_hint(api_key: str) -> str:
    """Generate a masked hint for display (e.g. 'sk-a...b1c2')."""
    if len(api_key) <= 8:
        return "****"
    return f"{api_key[:4]}...{api_key[-4:]}"
