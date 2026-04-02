"""Opt-in smoke against the Rust public auth HTTP surface.

Requires a running Rust API with DB + Redis (same env as production compose).

Set ``RUST_PUBLIC_API_TEST_URL`` (e.g. ``http://127.0.0.1:8080``). When unset,
tests are skipped so default CI and local pytest stay green without a Rust
stack.
"""

from __future__ import annotations

import os
import uuid

import httpx
import pytest

_RUST_PUBLIC_API_TEST_URL = os.environ.get("RUST_PUBLIC_API_TEST_URL", "").strip()


def _base_url() -> str:
    return _RUST_PUBLIC_API_TEST_URL.rstrip("/")


def _make_identity() -> tuple[str, str, str]:
    suffix = uuid.uuid4().hex[:10]
    return (
        f"rust-auth-smoke-{suffix}@example.com",
        "RustAuthSmoke123!",
        f"rust-auth-{suffix}",
    )


def _auth_headers(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


def _register_status(client: httpx.Client) -> bool:
    response = client.get("/api/v1/auth/register-status")
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body.get("allow_public_registration"), bool)
    return bool(body["allow_public_registration"])


@pytest.mark.skipif(
    not _RUST_PUBLIC_API_TEST_URL,
    reason=(
        "Set RUST_PUBLIC_API_TEST_URL (e.g. http://127.0.0.1:8080) to run Rust "
        "public auth contract smoke."
    ),
)
def test_register_status_returns_boolean() -> None:
    with httpx.Client(base_url=_base_url(), timeout=15.0) as client:
        allow_public_registration = _register_status(client)

    assert isinstance(allow_public_registration, bool)


@pytest.mark.skipif(
    not _RUST_PUBLIC_API_TEST_URL,
    reason=(
        "Set RUST_PUBLIC_API_TEST_URL (e.g. http://127.0.0.1:8080) to run Rust "
        "public auth contract smoke."
    ),
)
def test_register_login_refresh_me_patch_and_refresh_replay_happy_path() -> None:
    with httpx.Client(base_url=_base_url(), timeout=15.0) as client:
        if not _register_status(client):
            pytest.skip("Public registration disabled in target Rust auth environment.")

        email, password, username = _make_identity()

        register = client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password, "username": username},
        )
        assert register.status_code == 201
        register_body = register.json()
        assert register_body["token_type"] == "bearer"
        assert len(register_body["access_token"]) > 10
        assert len(register_body["refresh_token"]) > 10

        login = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
        assert login.status_code == 200
        login_body = login.json()
        assert len(login_body["access_token"]) > 10
        assert len(login_body["refresh_token"]) > 10

        refresh = client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": login_body["refresh_token"]},
        )
        assert refresh.status_code == 200
        refresh_body = refresh.json()
        assert len(refresh_body["access_token"]) > 10
        assert len(refresh_body["refresh_token"]) > 10

        me = client.get(
            "/api/v1/auth/me",
            headers=_auth_headers(refresh_body["access_token"]),
        )
        assert me.status_code == 200
        me_body = me.json()
        assert me_body["email"] == email
        assert me_body["username"] == username

        patched_username = f"{username}-patched"
        patch = client.patch(
            "/api/v1/auth/me",
            headers=_auth_headers(refresh_body["access_token"]),
            json={"username": patched_username},
        )
        assert patch.status_code == 200
        patch_body = patch.json()
        assert patch_body["email"] == email
        assert patch_body["username"] == patched_username

        replay = client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": login_body["refresh_token"]},
        )
        assert replay.status_code == 401
        replay_body = replay.json()
        assert replay_body["detail"] == "Token has been revoked"

        invalid_timezone = client.patch(
            "/api/v1/auth/me",
            headers=_auth_headers(refresh_body["access_token"]),
            json={"timezone": "UTC+8"},
        )
        assert invalid_timezone.status_code == 422
        invalid_timezone_body = invalid_timezone.json()
        assert invalid_timezone_body["detail"] == "Invalid timezone"

        invalid_display_settings = client.patch(
            "/api/v1/auth/me",
            headers=_auth_headers(refresh_body["access_token"]),
            json={
                "display_settings": {
                    "font_scale": "lg",
                    "chat_timestamp_format": "relative",
                    "theme_preset": "sunset_coral",
                }
            },
        )
        assert invalid_display_settings.status_code == 422
        invalid_display_settings_body = invalid_display_settings.json()
        assert invalid_display_settings_body["detail"] == "Invalid theme preset"


@pytest.mark.skipif(
    not _RUST_PUBLIC_API_TEST_URL,
    reason=(
        "Set RUST_PUBLIC_API_TEST_URL (e.g. http://127.0.0.1:8080) to run Rust "
        "public auth contract smoke."
    ),
)
def test_login_unknown_email_returns_401_with_detail() -> None:
    with httpx.Client(base_url=_base_url(), timeout=15.0) as client:
        response = client.post(
            "/api/v1/auth/login",
            json={
                "email": "nonexistent-contract-test@example.com",
                "password": "wrongpass_12345",
            },
        )

    assert response.status_code == 401
    body = response.json()
    assert "detail" in body


@pytest.mark.skipif(
    not _RUST_PUBLIC_API_TEST_URL,
    reason=(
        "Set RUST_PUBLIC_API_TEST_URL (e.g. http://127.0.0.1:8080) to run Rust "
        "public auth contract smoke."
    ),
)
def test_register_and_login_reject_invalid_email_shape_with_422() -> None:
    with httpx.Client(base_url=_base_url(), timeout=15.0) as client:
        register = client.post(
            "/api/v1/auth/register",
            json={
                "email": "foo@example",
                "password": "RustAuthSmoke123!",
                "username": "bad-email-shape",
            },
        )
        assert register.status_code == 422
        register_body = register.json()
        assert register_body["detail"] == "invalid email address"

        login = client.post(
            "/api/v1/auth/login",
            json={
                "email": "foo@example",
                "password": "RustAuthSmoke123!",
            },
        )
        assert login.status_code == 422
        login_body = login.json()
        assert login_body["detail"] == "invalid email address"
