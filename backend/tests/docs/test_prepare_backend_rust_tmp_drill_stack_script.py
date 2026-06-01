from __future__ import annotations

import json
import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "prepare_backend_rust_tmp_drill_stack.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "prepare_backend_rust_tmp_drill_stack",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _normalize_whitespace(text: str) -> str:
    return " ".join(text.split())


def test_prepare_tmp_drill_stack_materializes_compose_safe_env_and_override(tmp_path):
    module = _load_module()
    env_file = tmp_path / ".env.dev"
    env_file.write_text(
        "\n".join(
            [
                "DATABASE_URL=postgresql+asyncpg://blackbox:blackbox@localhost:5432/blackbox",
                "REDIS_URL=redis://127.0.0.1:6379/0",
                "BACKEND_PORT=8000",
                "RUST_API_PORT=8080",
            ]
    )
        + "\n"
    )
    artifact_dir = tmp_path / "artifacts"
    env_output_path = tmp_path / "out" / "blackbox-rust-drill.env"
    override_output_path = tmp_path / "out" / "blackbox-rust-drill.override.yml"
    tmp_root = tmp_path / "tmp" / "blackbox-rust-drill"

    original_root = module.REPO_ROOT
    try:
        module.REPO_ROOT = tmp_path
        summary = module.prepare_tmp_drill_stack(
            source_env_file=".env.dev",
            artifact_dir=artifact_dir,
            project_name="blackbox-rust-drill",
            frontend_port=3300,
            tmp_root=tmp_root,
            env_output_path=env_output_path,
            override_output_path=override_output_path,
            include_rust_cleanup_owner_candidate_mounts=False,
            include_rust_artifact_worker_mounts=False,
            emit_resolved_compose_storage_visibility=False,
        )
    finally:
        module.REPO_ROOT = original_root

    env_content = env_output_path.read_text()
    override_content = override_output_path.read_text()

    assert "DATABASE_URL=postgresql+asyncpg://blackbox:blackbox@postgres:5432/blackbox" in env_content
    assert "REDIS_URL=redis://redis:6379/0" in env_content
    assert f"BLACKBOX_ENV_FILE={env_output_path.as_posix()}" in env_content
    assert "COMPOSE_PROJECT_NAME=blackbox-rust-drill" in env_content
    assert "FRONTEND_PORT=3300" in env_content

    assert "services:" in override_content
    assert f"- {tmp_root.as_posix()}/postgres:/var/lib/postgresql/data" in override_content
    assert f"- {tmp_root.as_posix()}/redis:/data" in override_content
    assert f"- {tmp_root.as_posix()}/storage:/app/backend/storage" in override_content
    assert "  blackbox-api:" in override_content
    assert "  blackbox-worker:" in override_content
    assert "  blackbox-scheduler:" in override_content

    assert (tmp_root / "postgres").is_dir()
    assert (tmp_root / "redis").is_dir()
    assert (tmp_root / "storage").is_dir()

    assert summary["stop_line"]["repo_side_tmp_drill_entrypoint_materialized"] is True
    assert summary["stop_line"]["postgres_bootstrap_recovery"] is False
    assert summary["stop_line"]["same_stack_api_recovery"] is False
    assert summary["stop_line"]["cleanup_handoff_proof"] is False
    assert summary["stop_line"]["storage_artifact_handoff"] is False
    assert summary["stop_line"]["phase5_decommission"] is False
    assert summary["stop_line"]["python_retirement"] is False
    assert summary["start_command"][:7] == [
        "docker",
        "compose",
        "-p",
        "blackbox-rust-drill",
        "--env-file",
        env_output_path.as_posix(),
        "-f",
    ]


def test_prepare_tmp_drill_stack_can_enable_rust_cleanup_owner_switch(tmp_path):
    module = _load_module()
    env_file = tmp_path / ".env.dev"
    env_file.write_text(
        "\n".join(
            [
                "DATABASE_URL=postgresql+asyncpg://blackbox:blackbox@localhost:5432/blackbox",
                "REDIS_URL=redis://127.0.0.1:6379/0",
            ]
        )
        + "\n"
    )
    artifact_dir = tmp_path / "artifacts"
    env_output_path = tmp_path / "out" / "blackbox-rust-drill.env"
    override_output_path = tmp_path / "out" / "blackbox-rust-drill.override.yml"
    tmp_root = tmp_path / "tmp" / "blackbox-rust-drill"

    original_root = module.REPO_ROOT
    try:
        module.REPO_ROOT = tmp_path
        summary = module.prepare_tmp_drill_stack(
            source_env_file=".env.dev",
            artifact_dir=artifact_dir,
            project_name="blackbox-rust-drill",
            frontend_port=3300,
            tmp_root=tmp_root,
            env_output_path=env_output_path,
            override_output_path=override_output_path,
            include_rust_cleanup_owner_candidate_mounts=True,
            include_rust_artifact_worker_mounts=False,
            emit_resolved_compose_storage_visibility=False,
            enable_rust_storage_cleanup_owner=True,
        )
    finally:
        module.REPO_ROOT = original_root

    env_content = env_output_path.read_text()

    assert "RUST_STORAGE_CLEANUP_OWNER_ENABLED=true" in env_content
    assert (
        summary["effective_env_overrides"]["RUST_STORAGE_CLEANUP_OWNER_ENABLED"]
        == "true"
    )


def test_prepare_tmp_drill_stack_can_set_rust_runtime_mode(tmp_path):
    module = _load_module()
    env_file = tmp_path / ".env.dev"
    env_file.write_text(
        "\n".join(
            [
                "DATABASE_URL=postgresql+asyncpg://blackbox:blackbox@localhost:5432/blackbox",
                "REDIS_URL=redis://127.0.0.1:6379/0",
            ]
        )
        + "\n"
    )
    artifact_dir = tmp_path / "artifacts"
    env_output_path = tmp_path / "out" / "blackbox-rust-drill.env"
    override_output_path = tmp_path / "out" / "blackbox-rust-drill.override.yml"
    tmp_root = tmp_path / "tmp" / "blackbox-rust-drill"

    original_root = module.REPO_ROOT
    try:
        module.REPO_ROOT = tmp_path
        summary = module.prepare_tmp_drill_stack(
            source_env_file=".env.dev",
            artifact_dir=artifact_dir,
            project_name="blackbox-rust-drill",
            frontend_port=3300,
            tmp_root=tmp_root,
            env_output_path=env_output_path,
            override_output_path=override_output_path,
            include_rust_cleanup_owner_candidate_mounts=False,
            include_rust_artifact_worker_mounts=False,
            rust_runtime_mode="candidate_write",
            emit_resolved_compose_storage_visibility=False,
        )
    finally:
        module.REPO_ROOT = original_root

    env_content = env_output_path.read_text()

    assert "RUST_RUNTIME_MODE=candidate_write" in env_content
    assert summary["effective_env_overrides"]["RUST_RUNTIME_MODE"] == "candidate_write"


def test_prepare_tmp_drill_stack_can_set_restore_handoff_probe_toggles(tmp_path):
    module = _load_module()
    env_file = tmp_path / ".env.dev"
    env_file.write_text(
        "\n".join(
            [
                "DATABASE_URL=postgresql+asyncpg://blackbox:blackbox@localhost:5432/blackbox",
                "REDIS_URL=redis://127.0.0.1:6379/0",
            ]
        )
        + "\n"
    )
    artifact_dir = tmp_path / "artifacts"
    env_output_path = tmp_path / "out" / "blackbox-rust-drill.env"
    override_output_path = tmp_path / "out" / "blackbox-rust-drill.override.yml"
    tmp_root = tmp_path / "tmp" / "blackbox-rust-drill"

    original_root = module.REPO_ROOT
    try:
        module.REPO_ROOT = tmp_path
        summary = module.prepare_tmp_drill_stack(
            source_env_file=".env.dev",
            artifact_dir=artifact_dir,
            project_name="blackbox-restore-handoff-drill",
            frontend_port=3300,
            tmp_root=tmp_root,
            env_output_path=env_output_path,
            override_output_path=override_output_path,
            include_rust_cleanup_owner_candidate_mounts=False,
            include_rust_artifact_worker_mounts=True,
            rust_runtime_mode="candidate_write",
            emit_resolved_compose_storage_visibility=False,
            enable_rust_restore_executor=True,
            disable_python_restore_worker=True,
        )
    finally:
        module.REPO_ROOT = original_root

    env_content = env_output_path.read_text()

    assert "RUST_RUNTIME_MODE=candidate_write" in env_content
    assert "RUST_RESTORE_EXECUTOR_ENABLED=true" in env_content
    assert "PYTHON_RESTORE_WORKER_ENABLED=false" in env_content
    assert summary["effective_env_overrides"]["RUST_RESTORE_EXECUTOR_ENABLED"] == "true"
    assert summary["effective_env_overrides"]["PYTHON_RESTORE_WORKER_ENABLED"] == "false"
    assert "blackbox-rust-restore-worker" in summary["services"]["rust_artifact_worker_services"]


def test_build_summary_keeps_tmp_drill_entrypoint_scope_narrow():
    module = _load_module()

    summary = module.build_summary(
        source_env_file=".env.dev",
        tmp_root=Path("/tmp/blackbox-rust-drill"),
        env_path=Path("/tmp/blackbox-rust-drill.env"),
        override_path=Path("/tmp/blackbox-rust-drill.override.yml"),
        effective_env_rewrites={"DATABASE_URL": "postgres://postgres"},
        effective_env_overrides={
            "BLACKBOX_ENV_FILE": "/tmp/blackbox-rust-drill.env",
            "COMPOSE_PROJECT_NAME": "blackbox-rust-drill",
            "FRONTEND_PORT": "3300",
        },
        created_dirs=[
            "/tmp/blackbox-rust-drill/postgres",
            "/tmp/blackbox-rust-drill/redis",
            "/tmp/blackbox-rust-drill/storage",
        ],
        start_command=[
            "docker",
            "compose",
            "-p",
            "blackbox-rust-drill",
            "--env-file",
            "/tmp/blackbox-rust-drill.env",
            "-f",
            "docker-compose.yml",
            "-f",
            "/tmp/blackbox-rust-drill.override.yml",
            "up",
            "-d",
        ],
        artifact_dir=Path("/tmp/artifacts"),
        include_rust_cleanup_owner_candidate_mounts=False,
        include_rust_artifact_worker_mounts=False,
        resolved_compose_storage_visibility=None,
    )

    assert summary["tmp_root"] == "/tmp/blackbox-rust-drill"
    assert summary["env_output_path"] == "/tmp/blackbox-rust-drill.env"
    assert summary["override_output_path"] == "/tmp/blackbox-rust-drill.override.yml"
    assert summary["stop_line"] == {
        "repo_side_tmp_drill_entrypoint_materialized": True,
        "postgres_bootstrap_recovery": False,
        "same_stack_api_recovery": False,
        "cleanup_handoff_proof": False,
        "storage_artifact_handoff": False,
        "phase5_decommission": False,
        "python_retirement": False,
    }


def test_tmp_drill_helper_can_materialize_rust_artifact_worker_scaffold(tmp_path):
    module = _load_module()

    override_output_path = tmp_path / "out" / "blackbox-rust-drill.override.yml"
    content = module.write_tmp_drill_override(
        override_output_path,
        tmp_root=tmp_path / "tmp" / "blackbox-rust-drill",
        include_rust_artifact_worker_mounts=True,
    )

    for service in module.RUST_ARTIFACT_WORKER_SERVICES:
        assert f"  {service}:" in content
    assert "  blackbox-rust-api:" in content
    assert content.count("/app/backend/storage") == (
        len(module.STORAGE_MOUNT_SERVICES)
        + len(module.RUST_ARTIFACT_STORAGE_SERVICES)
    )


def test_prepare_tmp_drill_stack_persists_service_image_overrides(tmp_path):
    module = _load_module()
    env_file = tmp_path / ".env.dev"
    env_file.write_text(
        "\n".join(
            [
                "DATABASE_URL=postgresql+asyncpg://blackbox:blackbox@localhost:5432/blackbox",
                "REDIS_URL=redis://127.0.0.1:6379/0",
                "BACKEND_PORT=8000",
                "RUST_API_PORT=8080",
            ]
        )
        + "\n"
    )

    artifact_dir = tmp_path / "artifacts"
    env_output_path = tmp_path / "out" / "blackbox-rust-drill.env"
    override_output_path = tmp_path / "out" / "blackbox-rust-drill.override.yml"
    tmp_root = tmp_path / "tmp" / "blackbox-rust-drill"
    image_overrides = {
        "blackbox-rust-export-worker": "local/blackbox-rust-export-worker:phase-e-local",
        "blackbox-rust-backup-worker": "local/blackbox-rust-backup-worker:phase-e-local",
        "blackbox-rust-restore-worker": "local/blackbox-rust-restore-worker:phase-e-local",
        "blackbox-rust-api": "local/blackbox-rust-api:phase-e-local",
        "blackbox-gateway": "local/blackbox-gateway:phase-e-local",
    }

    original_root = module.REPO_ROOT
    try:
        module.REPO_ROOT = tmp_path
        summary = module.prepare_tmp_drill_stack(
            source_env_file=".env.dev",
            artifact_dir=artifact_dir,
            project_name="blackbox-phase-e-local-drill",
            frontend_port=3311,
            tmp_root=tmp_root,
            env_output_path=env_output_path,
            override_output_path=override_output_path,
            include_rust_cleanup_owner_candidate_mounts=False,
            include_rust_artifact_worker_mounts=True,
            emit_resolved_compose_storage_visibility=False,
            service_image_overrides=image_overrides,
        )
    finally:
        module.REPO_ROOT = original_root

    env_content = env_output_path.read_text()

    expected_env = {
        "BLACKBOX_RUST_EXPORT_WORKER_IMAGE": "local/blackbox-rust-export-worker:phase-e-local",
        "BLACKBOX_RUST_BACKUP_WORKER_IMAGE": "local/blackbox-rust-backup-worker:phase-e-local",
        "BLACKBOX_RUST_RESTORE_WORKER_IMAGE": "local/blackbox-rust-restore-worker:phase-e-local",
        "BLACKBOX_RUST_API_IMAGE": "local/blackbox-rust-api:phase-e-local",
        "BLACKBOX_GATEWAY_IMAGE": "local/blackbox-gateway:phase-e-local",
    }
    for key, value in expected_env.items():
        assert f"{key}={value}" in env_content

    expected_overrides = {
        "BLACKBOX_ENV_FILE": env_output_path.as_posix(),
        "COMPOSE_PROJECT_NAME": "blackbox-phase-e-local-drill",
        "FRONTEND_PORT": "3311",
        **expected_env,
    }
    for key, value in expected_overrides.items():
        assert summary["effective_env_overrides"][key] == value


def test_readme_and_verification_keep_tmp_drill_helper_nonclaim_boundary():
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    normalized_readme = _normalize_whitespace(readme)
    normalized_verification = _normalize_whitespace(verification)

    assert "`prepare_backend_rust_tmp_drill_stack.py` now materializes" in readme
    assert "repo-side tmp drill env/override entrypoint only" in normalized_readme
    assert "--include-rust-artifact-worker-mounts" in normalized_readme
    assert "Rust export/backup/restore artifact workers share the tmp storage root" in normalized_readme
    assert "not same-stack postgres/bootstrap recovery" in normalized_readme
    assert "not same-stack API recovery" in normalized_readme
    assert "not cleanup-handoff proof" in normalized_readme
    assert "not live shipped-worker artifact proof" in normalized_readme
    assert "not Phase 5 decommission" in normalized_readme
    assert "not Python retirement" in normalized_readme
    assert (
        "python3 scripts/prepare_backend_rust_tmp_drill_stack.py --artifacts-dir "
        ".omx/artifacts/backend-rust-tmp-drill-entrypoint --tmp-root "
        ".omx/artifacts/backend-rust-tmp-drill-entrypoint/tmp-root"
    ) in normalized_verification
    assert (
        "does **not** prove same-stack postgres/bootstrap recovery"
        in normalized_verification
    )
    assert "does **not** prove same-stack API recovery" in normalized_verification
    assert (
        "does **not** prove cleanup-handoff / old-cleaner-disablement proof completion"
        in normalized_verification
    )
    assert "--include-rust-artifact-worker-mounts" in normalized_verification
    assert "optional Rust export/backup/restore artifact worker storage scaffold" in normalized_verification
    assert "does **not** prove live shipped-worker artifact proof" in normalized_verification


def test_tmp_drill_helper_can_materialize_rust_cleanup_owner_candidate_scaffold(tmp_path):
    module = _load_module()

    override_output_path = tmp_path / "out" / "blackbox-rust-drill.override.yml"
    content = module.write_tmp_drill_override(
        override_output_path,
        tmp_root=tmp_path / "tmp" / "blackbox-rust-drill",
        include_rust_cleanup_owner_candidate_mounts=True,
    )

    for service in module.RUST_CLEANUP_OWNER_CANDIDATE_SERVICES:
        assert f"  {service}:" in content
    assert content.count("/app/backend/storage") == (
        len(module.STORAGE_MOUNT_SERVICES)
        + len(module.RUST_CLEANUP_OWNER_CANDIDATE_SERVICES)
    )


def test_build_summary_records_rust_cleanup_owner_candidate_scaffold_as_nonclaim():
    module = _load_module()

    summary = module.build_summary(
        source_env_file=".env.dev",
        tmp_root=Path("/tmp/blackbox-rust-drill"),
        env_path=Path("/tmp/blackbox-rust-drill.env"),
        override_path=Path("/tmp/blackbox-rust-drill.override.yml"),
        effective_env_rewrites={"DATABASE_URL": "postgres://postgres"},
        effective_env_overrides={
            "BLACKBOX_ENV_FILE": "/tmp/blackbox-rust-drill.env",
            "COMPOSE_PROJECT_NAME": "blackbox-rust-drill",
            "FRONTEND_PORT": "3300",
        },
        created_dirs=[
            "/tmp/blackbox-rust-drill/postgres",
            "/tmp/blackbox-rust-drill/redis",
            "/tmp/blackbox-rust-drill/storage",
        ],
        start_command=[
            "docker",
            "compose",
            "-p",
            "blackbox-rust-drill",
            "--env-file",
            "/tmp/blackbox-rust-drill.env",
            "-f",
            "docker-compose.yml",
            "-f",
            "/tmp/blackbox-rust-drill.override.yml",
            "up",
            "-d",
        ],
        artifact_dir=Path("/tmp/artifacts"),
        include_rust_cleanup_owner_candidate_mounts=True,
        include_rust_artifact_worker_mounts=False,
        resolved_compose_storage_visibility=None,
    )

    assert summary["rust_cleanup_owner_candidate_scaffold"] == {
        "enabled": True,
        "candidate_services": list(module.RUST_CLEANUP_OWNER_CANDIDATE_SERVICES),
        "storage_mount_path": "/app/backend/storage",
        "meaning": (
            "Repo-side tmp drill scaffold only: this optional override shape lets the"
            " current tmp stack express a candidate Rust cleanup owner mount for future"
            " drills without claiming any owner switch, disablement proof, rollback proof,"
            " storage/artifact handoff, Phase 5 decommission, or Python retirement."
        ),
        "resolved_compose_storage_visibility": None,
    }
    assert summary["stop_line"]["cleanup_handoff_proof"] is False


def test_build_summary_records_rust_artifact_worker_scaffold_as_nonclaim():
    module = _load_module()

    summary = module.build_summary(
        source_env_file=".env.dev",
        tmp_root=Path("/tmp/blackbox-rust-drill"),
        env_path=Path("/tmp/blackbox-rust-drill.env"),
        override_path=Path("/tmp/blackbox-rust-drill.override.yml"),
        effective_env_rewrites={"DATABASE_URL": "postgres://postgres"},
        effective_env_overrides={
            "BLACKBOX_ENV_FILE": "/tmp/blackbox-rust-drill.env",
            "COMPOSE_PROJECT_NAME": "blackbox-rust-drill",
            "FRONTEND_PORT": "3300",
        },
        created_dirs=[
            "/tmp/blackbox-rust-drill/postgres",
            "/tmp/blackbox-rust-drill/redis",
            "/tmp/blackbox-rust-drill/storage",
        ],
        start_command=["docker", "compose"],
        artifact_dir=Path("/tmp/artifacts"),
        include_rust_cleanup_owner_candidate_mounts=False,
        include_rust_artifact_worker_mounts=True,
        resolved_compose_storage_visibility=None,
    )

    assert summary["rust_artifact_worker_storage_scaffold"] == {
        "enabled": True,
        "candidate_services": list(module.RUST_ARTIFACT_STORAGE_SERVICES),
        "artifact_worker_services": list(module.RUST_ARTIFACT_WORKER_SERVICES),
        "storage_mount_path": "/app/backend/storage",
        "meaning": (
            "Repo-side tmp drill scaffold only: this optional override shape lets"
                " isolated Rust export/backup/restore artifact drills share one tmp storage"
            " root across Rust public artifact serving, Rust artifact workers, and"
            " Python rollback/discoverability services. It does not claim a live"
            " shipped-worker artifact proof, Python stop-writing proof, rollback"
            " discoverability after a real handoff, storage/artifact handoff,"
            " Phase 5 decommission, or Python retirement."
        ),
        "resolved_compose_storage_visibility": None,
    }
    assert summary["stop_line"]["storage_artifact_handoff"] is False


def test_readme_and_verification_index_rust_cleanup_owner_candidate_scaffold_nonclaim():
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    normalized_readme = _normalize_whitespace(readme)
    normalized_verification = _normalize_whitespace(verification)

    assert "optional `--include-rust-cleanup-owner-candidate-mounts` scaffold" in normalized_readme
    assert "candidate Rust cleanup owner mount shape only" in normalized_readme
    assert "not a live owner switch" in normalized_readme
    assert "not cleanup-handoff proof" in normalized_readme
    assert "--include-rust-cleanup-owner-candidate-mounts" in normalized_verification
    assert "optional Rust cleanup owner candidate mount scaffold only" in normalized_verification
    assert "does **not** prove a live Rust cleanup owner switch" in verification


def test_readme_and_verification_index_rust_artifact_worker_scaffold_nonclaim():
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    normalized_readme = _normalize_whitespace(readme)
    normalized_verification = _normalize_whitespace(verification)

    assert "--include-rust-artifact-worker-mounts" in normalized_readme
    assert "Rust export/backup/restore artifact workers share the tmp storage root" in normalized_readme
    assert "Rust public artifact serving, Rust artifact workers, and Python rollback/discoverability services share one generated tmp storage root" in normalized_readme
    assert "not live shipped-worker artifact proof" in normalized_readme
    assert "--include-rust-artifact-worker-mounts" in normalized_verification
    assert "optional Rust export/backup/restore artifact worker storage scaffold" in normalized_verification
    assert "does **not** prove live shipped-worker artifact proof" in normalized_verification


def test_build_resolved_compose_storage_visibility_reads_candidate_mount_shape(tmp_path):
    module = _load_module()

    original_run = module.subprocess.run
    try:
        payload = {
            "services": {
                "blackbox-api": {
                    "volumes": [
                        {
                            "type": "bind",
                            "source": "/tmp/storage",
                            "target": "/app/backend/storage",
                        }
                    ]
                },
                "blackbox-rust-api": {
                    "volumes": [
                        {
                            "type": "bind",
                            "source": "/tmp/storage",
                            "target": "/app/backend/storage",
                        }
                    ]
                },
                "blackbox-rust-memory-writeback-worker": {
                    "volumes": [
                        {
                            "type": "bind",
                            "source": "/tmp/storage",
                            "target": "/app/backend/storage",
                        }
                    ]
                },
                "blackbox-rust-memory-rebuild-worker": {
                    "volumes": [
                        {
                            "type": "bind",
                            "source": "/tmp/storage",
                            "target": "/app/backend/storage",
                        }
                    ]
                },
                "blackbox-rust-export-worker": {
                    "volumes": [
                        {
                            "type": "bind",
                            "source": "/tmp/storage",
                            "target": "/app/backend/storage",
                        }
                    ]
                },
                "blackbox-rust-backup-worker": {
                    "volumes": [
                        {
                            "type": "bind",
                            "source": "/tmp/storage",
                            "target": "/app/backend/storage",
                        }
                    ]
                },
                "blackbox-rust-restore-worker": {
                    "volumes": [
                        {
                            "type": "bind",
                            "source": "/tmp/storage",
                            "target": "/app/backend/storage",
                        }
                    ]
                },
            }
        }

        def fake_run(cmd, cwd, text, capture_output, check):  # type: ignore[override]
            return module.subprocess.CompletedProcess(cmd, 0, stdout=__import__('json').dumps(payload), stderr='')

        module.subprocess.run = fake_run
        result = module.build_resolved_compose_storage_visibility(
            env_path=tmp_path / 'env',
            override_path=tmp_path / 'override.yml',
        )
    finally:
        module.subprocess.run = original_run

    assert result['docker_compose_config_supported'] is True
    assert result['python_storage_mount_services'] == ['blackbox-api']
    assert result['rust_storage_mount_services'] == list(module.RUST_CLEANUP_OWNER_CANDIDATE_SERVICES)
    assert result['rust_artifact_worker_storage_mount_services'] == list(
        module.RUST_ARTIFACT_WORKER_SERVICES
    )
    assert result['rust_artifact_storage_mount_services'] == list(
        module.RUST_ARTIFACT_STORAGE_SERVICES
    )
    assert result['storage_mount_target'] == '/app/backend/storage'
    assert result['config_command'][-2:] == ['--format', 'json']


def test_build_summary_can_index_resolved_compose_storage_visibility_as_nonclaim():
    module = _load_module()

    summary = module.build_summary(
        source_env_file='.env.dev',
        tmp_root=Path('/tmp/blackbox-rust-drill'),
        env_path=Path('/tmp/blackbox-rust-drill.env'),
        override_path=Path('/tmp/blackbox-rust-drill.override.yml'),
        effective_env_rewrites={'DATABASE_URL': 'postgres://postgres'},
        effective_env_overrides={
            'BLACKBOX_ENV_FILE': '/tmp/blackbox-rust-drill.env',
            'COMPOSE_PROJECT_NAME': 'blackbox-rust-drill',
            'FRONTEND_PORT': '3300',
        },
        created_dirs=[
            '/tmp/blackbox-rust-drill/postgres',
            '/tmp/blackbox-rust-drill/redis',
            '/tmp/blackbox-rust-drill/storage',
        ],
        start_command=['docker', 'compose'],
        artifact_dir=Path('/tmp/artifacts'),
        include_rust_cleanup_owner_candidate_mounts=True,
        include_rust_artifact_worker_mounts=True,
        resolved_compose_storage_visibility={
            'docker_compose_config_supported': True,
            'python_storage_mount_services': ['blackbox-api', 'blackbox-worker'],
            'rust_storage_mount_services': list(module.RUST_CLEANUP_OWNER_CANDIDATE_SERVICES),
            'rust_artifact_worker_storage_mount_services': list(
                module.RUST_ARTIFACT_WORKER_SERVICES
            ),
            'rust_artifact_storage_mount_services': list(
                module.RUST_ARTIFACT_STORAGE_SERVICES
            ),
            'storage_mount_target': '/app/backend/storage',
            'config_command': ['docker', 'compose', 'config', '--format', 'json'],
        },
    )

    assert summary['rust_cleanup_owner_candidate_scaffold']['resolved_compose_storage_visibility'] == {
        'docker_compose_config_supported': True,
        'python_storage_mount_services': ['blackbox-api', 'blackbox-worker'],
        'rust_storage_mount_services': list(module.RUST_CLEANUP_OWNER_CANDIDATE_SERVICES),
        'rust_artifact_worker_storage_mount_services': list(
            module.RUST_ARTIFACT_WORKER_SERVICES
        ),
        'rust_artifact_storage_mount_services': list(
            module.RUST_ARTIFACT_STORAGE_SERVICES
        ),
        'storage_mount_target': '/app/backend/storage',
        'config_command': ['docker', 'compose', 'config', '--format', 'json'],
    }
    assert summary['stop_line']['cleanup_handoff_proof'] is False


def test_build_live_docker_inspect_storage_visibility_records_shared_mount_nonclaim():
    module = _load_module()

    original_run = module.subprocess.run
    try:
        def fake_run(cmd, cwd, text, capture_output, check):  # type: ignore[override]
            assert cmd[:2] == ['docker', 'inspect']
            service = cmd[-1].removeprefix('blackbox-rust-drill-').removesuffix('-1')
            assert service in module.LIVE_STORAGE_VISIBILITY_SERVICES
            payload = [
                {
                    'State': {
                        'Status': 'running',
                        'Running': True,
                        'Health': {'Status': 'healthy'},
                    },
                    'Mounts': [
                        {
                            'Type': 'bind',
                            'Source': '/tmp/blackbox-rust-drill/storage',
                            'Destination': '/app/backend/storage',
                            'RW': True,
                        }
                    ],
                }
            ]
            return module.subprocess.CompletedProcess(
                cmd,
                0,
                stdout=json.dumps(payload),
                stderr='',
            )

        module.subprocess.run = fake_run
        result = module.build_live_docker_inspect_storage_visibility(
            project_name='blackbox-rust-drill',
        )
    finally:
        module.subprocess.run = original_run

    assert result['docker_inspect_supported'] is True
    assert result['expected_storage_mount_services'] == list(
        module.LIVE_STORAGE_VISIBILITY_SERVICES
    )
    assert result['all_expected_services_running'] is True
    assert result['all_expected_services_have_storage_mount'] is True
    assert result['all_expected_services_share_storage_source'] is True
    assert result['shared_storage_source'] == '/tmp/blackbox-rust-drill/storage'
    assert result['missing_containers'] == []
    assert result['missing_storage_mount_services'] == []
    assert result['python_storage_mount_services'] == list(module.STORAGE_MOUNT_SERVICES)
    assert result['rust_storage_mount_services'] == list(
        module.RUST_CLEANUP_OWNER_CANDIDATE_SERVICES
    )
    assert result['rust_artifact_worker_storage_mount_services'] == list(
        module.RUST_ARTIFACT_WORKER_SERVICES
    )
    assert 'does not prove artifact writes' in result['non_claim']


def test_build_summary_can_index_live_docker_inspect_storage_visibility_as_nonclaim():
    module = _load_module()

    live_visibility = {
        'docker_inspect_supported': True,
        'all_expected_services_share_storage_source': True,
        'shared_storage_source': '/tmp/blackbox-rust-drill/storage',
        'non_claim': 'live docker inspect storage visibility only',
    }
    summary = module.build_summary(
        source_env_file='.env.dev',
        tmp_root=Path('/tmp/blackbox-rust-drill'),
        env_path=Path('/tmp/blackbox-rust-drill.env'),
        override_path=Path('/tmp/blackbox-rust-drill.override.yml'),
        effective_env_rewrites={'DATABASE_URL': 'postgres://postgres'},
        effective_env_overrides={
            'BLACKBOX_ENV_FILE': '/tmp/blackbox-rust-drill.env',
            'COMPOSE_PROJECT_NAME': 'blackbox-rust-drill',
            'FRONTEND_PORT': '3300',
        },
        created_dirs=[
            '/tmp/blackbox-rust-drill/postgres',
            '/tmp/blackbox-rust-drill/redis',
            '/tmp/blackbox-rust-drill/storage',
        ],
        start_command=['docker', 'compose'],
        artifact_dir=Path('/tmp/artifacts'),
        include_rust_cleanup_owner_candidate_mounts=True,
        include_rust_artifact_worker_mounts=True,
        resolved_compose_storage_visibility=None,
        live_docker_inspect_storage_visibility=live_visibility,
    )

    assert summary['live_docker_inspect_storage_visibility'] is live_visibility
    assert summary['stop_line']['cleanup_handoff_proof'] is False
    assert summary['stop_line']['storage_artifact_handoff'] is False


def test_readme_and_verification_index_resolved_compose_visibility_nonclaim():
    readme = (REPO_ROOT / 'docs/backend-rust/README.md').read_text()
    verification = (REPO_ROOT / 'docs/backend-rust/verification-evidence.md').read_text()
    normalized_readme = _normalize_whitespace(readme)
    normalized_verification = _normalize_whitespace(verification)

    assert '--emit-resolved-compose-storage-visibility' in normalized_readme
    assert 'resolved docker compose storage-mount visibility' in normalized_readme
    assert 'scaffold-only compose shape' in normalized_readme
    assert 'not live docker inspect evidence' in normalized_readme
    assert '--emit-resolved-compose-storage-visibility' in normalized_verification
    assert 'docker compose config --format json' in normalized_verification
    assert 'does **not** prove live docker inspect evidence' in verification
    assert 'rust_artifact_worker_storage_mount_services' in normalized_verification
    assert 'rust_artifact_storage_mount_services' in normalized_verification


def test_readme_and_verification_index_live_docker_inspect_mount_nonclaim():
    readme = (REPO_ROOT / 'docs/backend-rust/README.md').read_text()
    verification = (REPO_ROOT / 'docs/backend-rust/verification-evidence.md').read_text()
    normalized_readme = _normalize_whitespace(readme)
    normalized_verification = _normalize_whitespace(verification)

    assert '--emit-live-docker-inspect-storage-visibility' in normalized_readme
    assert 'live docker inspect storage visibility' in normalized_readme
    assert 'mount evidence only' in normalized_readme
    assert 'not artifact-write proof' in normalized_readme
    assert '--emit-live-docker-inspect-storage-visibility' in normalized_verification
    assert 'live docker inspect shared-storage mount evidence' in normalized_verification
    assert 'does **not** prove artifact writes' in verification
    assert 'does **not** prove Python stop-writing' in verification
