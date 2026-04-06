"""Opt-in smoke against the gateway-backed backup public-read HTTP surface.

Requires a running gateway plus an existing user account.

Set:

- ``BACKUP_PUBLIC_READ_GATEWAY_TEST_URL`` (e.g. ``http://127.0.0.1:8080``)
- ``BACKUP_PUBLIC_READ_TEST_EMAIL``
- ``BACKUP_PUBLIC_READ_TEST_PASSWORD``

When unset, tests are skipped so default local/CI pytest stays green without a
running stack.
"""

from __future__ import annotations

import os
import uuid

import httpx
import pytest

_BASE_URL = os.environ.get("BACKUP_PUBLIC_READ_GATEWAY_TEST_URL", "").strip()
_EMAIL = os.environ.get("BACKUP_PUBLIC_READ_TEST_EMAIL", "").strip()
_PASSWORD = os.environ.get("BACKUP_PUBLIC_READ_TEST_PASSWORD", "").strip()


def _configured() -> bool:
    return bool(_BASE_URL and _EMAIL and _PASSWORD)


def _base_url() -> str:
    return _BASE_URL.rstrip("/")


def _login(client: httpx.Client) -> str:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": _EMAIL, "password": _PASSWORD},
    )
    assert response.status_code == 200
    body = response.json()
    token = body.get("access_token")
    assert isinstance(token, str)
    assert len(token) > 10
    return token


def _auth_headers(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


@pytest.mark.skipif(
    not _configured(),
    reason=(
        "Set BACKUP_PUBLIC_READ_GATEWAY_TEST_URL, BACKUP_PUBLIC_READ_TEST_EMAIL, "
        "and BACKUP_PUBLIC_READ_TEST_PASSWORD to run backup public-read gateway smoke."
    ),
)
def test_backup_list_and_export_history_return_public_shapes() -> None:
    with httpx.Client(base_url=_base_url(), timeout=15.0) as client:
        token = _login(client)

        backups = client.get(
            "/api/v1/data/backups",
            headers=_auth_headers(token),
        )
        assert backups.status_code == 200
        backups_body = backups.json()
        assert isinstance(backups_body.get("backups"), list)
        if backups_body["backups"]:
            first_backup = backups_body["backups"][0]
            assert "filename" in first_backup
            assert "size" in first_backup
            assert "date" in first_backup

        exports = client.get(
            "/api/v1/data/exports",
            headers=_auth_headers(token),
        )
        assert exports.status_code == 200
        exports_body = exports.json()
        assert isinstance(exports_body.get("exports"), list)
        if exports_body["exports"]:
            first_export = exports_body["exports"][0]
            assert "job_id" in first_export
            assert "status" in first_export
            assert "created_at" in first_export


@pytest.mark.skipif(
    not _configured(),
    reason=(
        "Set BACKUP_PUBLIC_READ_GATEWAY_TEST_URL, BACKUP_PUBLIC_READ_TEST_EMAIL, "
        "and BACKUP_PUBLIC_READ_TEST_PASSWORD to run backup public-read gateway smoke."
    ),
)
def test_unknown_backup_job_status_returns_404_public_detail() -> None:
    with httpx.Client(base_url=_base_url(), timeout=15.0) as client:
        token = _login(client)
        missing_job_id = str(uuid.uuid4())
        response = client.get(
            f"/api/v1/data/jobs/{missing_job_id}",
            headers=_auth_headers(token),
        )

    assert response.status_code == 404
    body = response.json()
    assert body["detail"] == "Async Job not found"
