from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_production_profile_current.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_production_profile_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_production_profile_current_binds_blocking_python_refs():
    module = _load_module()
    matches = [
        {
            "path": "Dockerfile",
            "line": 1,
            "category": "python_runtime_base_or_command",
            "scope": "production_config",
            "blocking": True,
            "description": "Python runtime image remains present.",
            "text": "FROM python:3.12-slim AS runtime-base",
        },
        {
            "path": "docker-entrypoint.sh",
            "line": 2,
            "category": "python_fastapi_runtime",
            "scope": "production_config",
            "blocking": True,
            "description": "Python FastAPI runtime remains present.",
            "text": "exec uvicorn app.main:app --host 0.0.0.0 --port 8000",
        },
        {
            "path": "docker-compose.yml",
            "line": 3,
            "category": "rust_runtime_unit_marker",
            "scope": "production_config",
            "blocking": False,
            "description": "Rust runtime marker.",
            "text": "blackbox-rust-api:",
        },
    ]

    summary = module.build_summary(
        matches=matches,
        source_refs={"scan_scope": ["Dockerfile", "docker-entrypoint.sh"]},
        output_ref=".omx/artifacts/rust-only-production-profile-current/summary.json",
    )

    assert summary["summary_kind"] == "rust_only_production_profile_current"
    assert summary["current_binding_ready"] is True
    assert summary["checks"]["rust_runtime_units_present"] is True
    assert summary["checks"]["python_fastapi_runtime_refs_absent"] is False
    assert summary["checks"]["python_runtime_base_or_command_refs_absent"] is False
    assert summary["checks"]["no_blocking_python_production_refs"] is False
    assert summary["retirement_domains"]["rust_only_production_profile_ready"] == {
        "ready": False,
        "evidence_ref": ".omx/artifacts/rust-only-production-profile-current/summary.json",
        "blocker_ref": "Production profile is not Rust-only while production deployment/config entrypoints still contain Python FastAPI/TaskIQ/scheduler/migration/backend runtime references.",
    }
    assert summary["retirement_domains"]["no_python_production_runtime_refs"]["ready"] is False
    assert summary["production_path_grep"]["ready"] is False
    assert len(summary["blocking_matches"]) == 2
    assert "It does not prove completed Python retirement." in summary["non_claims"]


def test_scan_paths_classifies_dev_venv_and_rollback_markers_as_nonblocking(tmp_path, monkeypatch):
    module = _load_module()
    monkeypatch.setattr(module, "REPO_ROOT", tmp_path)
    makefile = tmp_path / "Makefile"
    compose = tmp_path / "docker-compose.yml"
    dockerfile = tmp_path / "Dockerfile"
    makefile.write_text("python -m venv backend/.venv\n")
    compose.write_text('profiles: ["python-rollback"]\nblackbox-rust-api:\n')
    dockerfile.write_text("FROM python:3.12-slim AS runtime-base\n")

    matches = module.scan_paths([makefile, compose, dockerfile])
    by_category = {match["category"]: match for match in matches}

    assert by_category["python_venv_or_local_dependency"]["blocking"] is False
    assert by_category["python_rollback_profile_marker"]["blocking"] is False
    assert by_category["python_runtime_base_or_command"]["blocking"] is True


def test_scan_paths_classifies_python_rollback_profile_service_block_as_nonblocking(
    tmp_path, monkeypatch
):
    module = _load_module()
    monkeypatch.setattr(module, "REPO_ROOT", tmp_path)
    compose = tmp_path / "docker-compose.yml"
    compose.write_text(
        "services:\n"
        "  blackbox-api:\n"
        "    profiles: [\"python-rollback\"]\n"
        "    healthcheck:\n"
        "      test: [\"CMD-SHELL\", \"python -c 'print(1)'\"]\n"
        "  blackbox-gateway:\n"
        "    depends_on:\n"
        "      blackbox-rust-api:\n"
        "        condition: service_started\n"
    )

    matches = module.scan_paths([compose])
    python_matches = [
        match for match in matches if match["category"] == "python_runtime_base_or_command"
    ]

    assert python_matches
    assert all(match["rollback_context"] is True for match in python_matches)
    assert all(match["blocking"] is False for match in python_matches)


def test_scan_paths_requires_default_compose_split_before_dockerfile_rollback_classification(
    tmp_path, monkeypatch
):
    module = _load_module()
    monkeypatch.setattr(module, "REPO_ROOT", tmp_path)
    dockerfile = tmp_path / "Dockerfile"
    dockerfile.write_text(
        "FROM python:3.12-slim AS runtime-base\n"
        'LABEL io.blackbox.runtime-profile="python-rollback"\n'
        "COPY backend/ .\n"
    )

    matches = module.scan_paths(
        [dockerfile],
        default_compose_python_api_split_ready=False,
    )

    blocking = [match for match in matches if match["blocking"] is True]
    assert blocking
    assert all(match["rollback_context"] is False for match in blocking)


def test_scan_paths_classifies_labeled_dockerfile_rollback_stages_as_nonblocking(
    tmp_path, monkeypatch
):
    module = _load_module()
    monkeypatch.setattr(module, "REPO_ROOT", tmp_path)
    dockerfile = tmp_path / "Dockerfile"
    dockerfile.write_text(
        "FROM python:3.12-slim AS backend-builder\n"
        'LABEL io.blackbox.runtime-profile="python-rollback"\n'
        "COPY backend/requirements.txt .\n"
        "RUN pip install --no-cache-dir --prefix=/install -r requirements.txt\n"
        "FROM python:3.12-slim AS runtime-base\n"
        'LABEL io.blackbox.runtime-profile="python-rollback"\n'
        "WORKDIR /app/backend\n"
        "COPY backend/ .\n"
        "ENV PYTHONPATH=/app/backend\n"
        "FROM node:20-bookworm-slim AS web-runtime-base\n"
        "COPY docker-entrypoint-web.sh .\n"
    )

    matches = module.scan_paths(
        [dockerfile],
        default_compose_python_api_split_ready=True,
    )
    python_matches = [
        match
        for match in matches
        if match["category"]
        in {
            "python_runtime_base_or_command",
            "python_dependency_install",
            "backend_app_runtime_reference",
        }
    ]

    assert python_matches
    assert all(match["rollback_context"] is True for match in python_matches)
    assert all(match["blocking"] is False for match in python_matches)


def test_scan_paths_classifies_marked_legacy_entrypoint_as_rollback_only(
    tmp_path, monkeypatch
):
    module = _load_module()
    monkeypatch.setattr(module, "REPO_ROOT", tmp_path)
    entrypoint = tmp_path / "docker-entrypoint.sh"
    entrypoint.write_text(
        'PYTHON_ROLLBACK_ENTRYPOINT="${PYTHON_ROLLBACK_ENTRYPOINT:-1}"\n'
        "cd /app/backend\n"
        "alembic upgrade head\n"
        "exec uvicorn app.main:app --host 0.0.0.0 --port 8000\n"
        "exec taskiq worker app.taskiq_broker:broker\n"
        "exec taskiq scheduler app.taskiq_scheduler:scheduler\n"
    )

    matches = module.scan_paths(
        [entrypoint],
        default_compose_python_api_split_ready=True,
    )
    blocking = [match for match in matches if match["blocking"] is True]

    assert blocking == []
    assert all(match["rollback_context"] is True for match in matches)


def test_scan_paths_classifies_storage_mount_and_rust_compile_resources_as_nonblocking(
    tmp_path, monkeypatch
):
    module = _load_module()
    monkeypatch.setattr(module, "REPO_ROOT", tmp_path)
    compose = tmp_path / "docker-compose.yml"
    dockerfile = tmp_path / "Dockerfile"
    compose.write_text(
        "STORAGE_PATH: /app/backend/storage\n"
        "- ./storage:/app/backend/storage\n"
    )
    dockerfile.write_text(
        "RUN mkdir -p /app/backend/app/services\n"
        "COPY backend/app/services/table_scheme_default.json "
        "/app/backend/app/services/table_scheme_default.json\n"
        "COPY backend/ .\n"
    )

    matches = module.scan_paths([compose, dockerfile])
    blocking = [match for match in matches if match["blocking"] is True]

    assert all("/app/backend/storage" not in match["text"] for match in blocking)
    assert all("backend/app/services/" not in match["text"] for match in blocking)
    assert blocking == [
        {
            "path": "Dockerfile",
            "line": 3,
            "category": "backend_app_runtime_reference",
            "scope": "production_config",
            "blocking": True,
            "rollback_context": False,
            "description": "backend/app runtime or copied Python backend tree remains present.",
            "text": "COPY backend/ .",
        }
    ]


def test_rust_runtime_image_split_checks_require_python_free_rust_targets():
    module = _load_module()
    dockerfile = "\n".join(
        [
            "FROM debian:bookworm-slim AS rust-runtime-base",
            "COPY docker-entrypoint-rust.sh .",
            'CMD ["./docker-entrypoint-rust.sh"]',
            *[
                f"FROM rust-runtime-base AS {target}"
                for target in module.RUST_RUNTIME_TARGETS
            ],
        ]
    )
    docker_compose = (
        "blackbox-rust-api:\n"
        "  healthcheck:\n"
        "    test: [\"CMD-SHELL\", \"curl -fsS http://127.0.0.1:8080/health\"]\n"
    )
    rust_entrypoint = "exec blackbox-rust-api\n"

    checks = module._rust_runtime_image_split_checks(
        dockerfile=dockerfile,
        docker_compose=docker_compose,
        rust_entrypoint=rust_entrypoint,
    )

    assert checks["ready"] is True
    assert checks["rust_runtime_base_uses_python_image"] is False
    assert checks["rust_runtime_targets_use_rust_runtime_base"] is True
    assert checks["rust_healthcheck_python_refs"] == []
    assert checks["rust_entrypoint_python_refs"] == []


def test_rust_runtime_image_split_checks_fail_on_python_healthcheck():
    module = _load_module()
    dockerfile = "\n".join(
        [
            "FROM debian:bookworm-slim AS rust-runtime-base",
            "COPY docker-entrypoint-rust.sh .",
            'CMD ["./docker-entrypoint-rust.sh"]',
            *[
                f"FROM rust-runtime-base AS {target}"
                for target in module.RUST_RUNTIME_TARGETS
            ],
        ]
    )

    checks = module._rust_runtime_image_split_checks(
        dockerfile=dockerfile,
        docker_compose=(
            "blackbox-rust-api:\n"
            "  healthcheck:\n"
            "    test: [\"CMD-SHELL\", \"python -c 'print(1)' # ${RUST_API_PORT}\"]\n"
        ),
        rust_entrypoint="exec blackbox-rust-api\n",
    )

    assert checks["ready"] is False
    assert checks["rust_healthcheck_python_refs"]


def test_web_runtime_image_split_checks_require_python_free_web_targets():
    module = _load_module()
    dockerfile = "\n".join(
        [
            "FROM node:20-bookworm-slim AS web-runtime-base",
            "COPY docker-entrypoint-web.sh .",
            'CMD ["./docker-entrypoint-web.sh"]',
            "FROM web-runtime-base AS frontend-runtime",
            "FROM web-runtime-base AS gateway-runtime",
        ]
    )

    checks = module._web_runtime_image_split_checks(
        dockerfile=dockerfile,
        docker_compose=(
            "blackbox-gateway:\n"
            "  healthcheck:\n"
            "    test: [\"CMD-SHELL\", \"curl -fsS http://127.0.0.1:3000/healthz\"]\n"
        ),
        web_entrypoint="exec nginx -g 'daemon off;'\nexec node server.js\n",
    )

    assert checks["ready"] is True
    assert checks["web_runtime_base_uses_python_image"] is False
    assert checks["web_runtime_targets_use_web_runtime_base"] is True
    assert checks["web_entrypoint_python_refs"] == []


def test_default_compose_python_api_split_requires_profiled_api_and_no_default_depends():
    module = _load_module()
    compose = (
        "services:\n"
        "  blackbox-api:\n"
        "    profiles: [\"python-rollback\"]\n"
        "  blackbox-gateway:\n"
        "    depends_on:\n"
        "      blackbox-rust-api:\n"
        "        condition: service_started\n"
    )

    checks = module._default_compose_python_api_split_checks(compose)

    assert checks["ready"] is True
    assert checks["python_api_profiled_as_rollback"] is True
    assert checks["default_python_api_refs"] == []


def test_default_compose_python_api_split_fails_on_default_python_api_depends():
    module = _load_module()
    compose = (
        "services:\n"
        "  blackbox-api:\n"
        "    image: blackbox-api\n"
        "  blackbox-gateway:\n"
        "    depends_on:\n"
        "      blackbox-api:\n"
        "        condition: service_healthy\n"
    )

    checks = module._default_compose_python_api_split_checks(compose)

    assert checks["ready"] is False
    assert checks["default_python_api_refs"]
