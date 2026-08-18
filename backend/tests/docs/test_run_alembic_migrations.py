from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "run_alembic_migrations.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("run_alembic_migrations", SCRIPT_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_resolve_database_url_maps_compose_postgres_to_host_port():
    module = _load_module()

    resolved = module.resolve_database_url(
        {
            "DATABASE_URL": "postgresql+asyncpg://blackbox:secret@postgres:5432/blackbox",
            "POSTGRES_PORT": "55432",
        }
    )

    assert resolved == (
        "postgresql+asyncpg://blackbox:secret@127.0.0.1:55432/blackbox"
    )


def test_resolve_database_url_preserves_reachable_database_host():
    module = _load_module()
    database_url = "postgresql+asyncpg://blackbox:secret@db.example.com:5432/blackbox"

    assert module.resolve_database_url({"DATABASE_URL": database_url}) == database_url


def test_resolve_database_url_requires_database_url():
    module = _load_module()

    with pytest.raises(ValueError, match="DATABASE_URL is required"):
        module.resolve_database_url({})


def test_resolve_database_url_rejects_invalid_host_port():
    module = _load_module()

    with pytest.raises(ValueError, match="POSTGRES_PORT must be an integer"):
        module.resolve_database_url(
            {
                "DATABASE_URL": "postgresql+asyncpg://blackbox:secret@postgres:5432/blackbox",
                "POSTGRES_PORT": "not-a-port",
            }
        )
