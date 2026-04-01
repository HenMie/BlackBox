"""Opt-in smoke against the Rust public auth HTTP surface.

Requires a running Rust API with DB + Redis (same env as production compose).

Set ``RUST_PUBLIC_API_TEST_URL`` (e.g. ``http://127.0.0.1:8080``). When unset,
tests are skipped so default CI and local pytest stay green without a Rust
stack.
"""

from __future__ import annotations

import os

import httpx
import pytest

_RUST_PUBLIC_API_TEST_URL = os.environ.get("RUST_PUBLIC_API_TEST_URL", "").strip()


@pytest.mark.skipif(
    not _RUST_PUBLIC_API_TEST_URL,
    reason=(
        "Set RUST_PUBLIC_API_TEST_URL (e.g. http://127.0.0.1:8080) to run Rust "
        "public auth contract smoke."
    ),
)
def test_login_unknown_email_returns_401_with_detail() -> None:
    base = _RUST_PUBLIC_API_TEST_URL.rstrip("/")
    r = httpx.post(
        f"{base}/api/v1/auth/login",
        json={
            "email": "nonexistent-contract-test@example.com",
            "password": "wrongpass_12345",
        },
        timeout=15.0,
    )
    assert r.status_code == 401
    body = r.json()
    assert "detail" in body
