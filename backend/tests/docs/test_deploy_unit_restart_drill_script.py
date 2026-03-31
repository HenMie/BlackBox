from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "run_backend_rust_deploy_unit_restart_drill.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "deploy_unit_restart_drill",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_runtime_services_match_current_split_runtime_units():
    module = _load_module()

    assert module.RUNTIME_SERVICES == [
        "blackbox-api",
        "blackbox-worker",
        "blackbox-scheduler",
        "blackbox-frontend",
        "blackbox-rust-api",
        "blackbox-rust-memory-writeback-worker",
        "blackbox-rust-memory-rebuild-worker",
        "blackbox-gateway",
    ]
    assert module.DEPENDENCY_SERVICES == ["postgres", "redis"]


def test_compose_safe_env_rewrite_updates_localhost_db_and_redis_only(tmp_path):
    module = _load_module()
    env_file = tmp_path / ".env.dev"
    env_file.write_text(
        "\n".join(
            [
                "DATABASE_URL=postgresql+asyncpg://blackbox:blackbox@localhost:5432/blackbox",
                "REDIS_URL=redis://127.0.0.1:6379/0",
                "NEXT_PUBLIC_API_URL=http://localhost:8000/api",
            ]
        )
        + "\n"
    )
    artifact_dir = tmp_path / "artifacts"
    artifact_dir.mkdir()

    original_root = module.REPO_ROOT
    try:
        module.REPO_ROOT = tmp_path
        effective = module.materialize_effective_env(".env.dev", artifact_dir=artifact_dir)
    finally:
        module.REPO_ROOT = original_root

    content = effective.path.read_text()
    assert "DATABASE_URL=postgresql+asyncpg://blackbox:blackbox@postgres:5432/blackbox" in content
    assert "REDIS_URL=redis://redis:6379/0" in content
    assert "NEXT_PUBLIC_API_URL=http://localhost:8000/api" in content
    assert effective.rewrites == {
        "DATABASE_URL": "postgresql+asyncpg://blackbox:blackbox@postgres:5432/blackbox",
        "REDIS_URL": "redis://redis:6379/0",
    }


def test_compose_up_command_can_request_no_deps_force_recreate():
    module = _load_module()

    command = module.build_compose_up_command(
        ".omx/artifacts/effective.env",
        services=["blackbox-api"],
        no_deps=True,
        force_recreate=True,
    )

    assert command == [
        "docker",
        "compose",
        "--env-file",
        ".omx/artifacts/effective.env",
        "up",
        "-d",
        "--no-deps",
        "--force-recreate",
        "blackbox-api",
    ]
