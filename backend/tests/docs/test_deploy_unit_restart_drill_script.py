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
        "blackbox-rust-export-worker",
        "blackbox-rust-backup-worker",
        "blackbox-rust-restore-worker",
        "blackbox-gateway",
    ]
    assert "blackbox-rust-backup-cron-scheduler-once" not in module.RUNTIME_SERVICES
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
    assert effective.overrides == {}


def test_ensure_artifact_dir_resolves_repo_relative_path(tmp_path):
    module = _load_module()

    original_root = module.REPO_ROOT
    try:
        module.REPO_ROOT = tmp_path.resolve()
        artifact_dir = module.ensure_artifact_dir(Path(".omx/artifacts/custom-drill"))
    finally:
        module.REPO_ROOT = original_root

    assert artifact_dir == (tmp_path / ".omx" / "artifacts" / "custom-drill").resolve()
    assert artifact_dir.is_dir()


def test_compose_up_command_can_request_no_deps_force_recreate():
    module = _load_module()

    command = module.build_compose_up_command(
        ".omx/artifacts/effective.env",
        services=["blackbox-api"],
        no_build=True,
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
        "--no-build",
        "--no-deps",
        "--force-recreate",
        "blackbox-api",
    ]


def test_parse_runtime_services_accepts_subset_and_rejects_unknown():
    module = _load_module()

    assert module.parse_runtime_services("blackbox-api,blackbox-gateway") == [
        "blackbox-api",
        "blackbox-gateway",
    ]

    try:
        module.parse_runtime_services("blackbox-api,missing-service")
    except ValueError as exc:
        assert "unknown runtime service(s): missing-service" in str(exc)
    else:
        raise AssertionError("expected parse_runtime_services to reject unknown service")


def test_parse_service_image_overrides_maps_service_to_image_ref():
    module = _load_module()

    parsed = module.parse_service_image_overrides(
        [
            "blackbox-api=chouann/blackbox-api:v0.2.7",
            "blackbox-gateway=chouann/blackbox-gateway:v0.2.7",
            "blackbox-rust-restore-worker=chouann/blackbox-rust-restore-worker:v0.2.7",
        ]
    )

    assert parsed == {
        "blackbox-api": "chouann/blackbox-api:v0.2.7",
        "blackbox-gateway": "chouann/blackbox-gateway:v0.2.7",
        "blackbox-rust-restore-worker": "chouann/blackbox-rust-restore-worker:v0.2.7",
    }


def test_docker_tag_from_git_tag_strips_only_leading_v():
    module = _load_module()

    assert module.docker_tag_from_git_tag("v0.2.8") == "0.2.8"
    assert module.docker_tag_from_git_tag("0.2.8") == "0.2.8"


def test_service_image_overrides_for_git_tag_builds_per_service_refs():
    module = _load_module()

    overrides = module.service_image_overrides_for_git_tag(
        ["blackbox-api", "blackbox-gateway", "blackbox-rust-restore-worker"],
        git_tag="v0.2.8",
        image_namespace="chouann",
    )

    assert overrides == {
        "blackbox-api": "chouann/blackbox-api:0.2.8",
        "blackbox-gateway": "chouann/blackbox-gateway:0.2.8",
        "blackbox-rust-restore-worker": "chouann/blackbox-rust-restore-worker:0.2.8",
    }


def test_audit_published_tag_rollout_readiness_reads_summary_from_audit_script(tmp_path):
    module = _load_module()

    original_run_command = module.run_command
    try:
        def fake_run_command(cmd, *, env_file: str, log_path, capture=True, check=True):  # type: ignore[override]
            audit_dir = tmp_path / "artifacts" / "published-release-audit"
            audit_dir.mkdir(parents=True, exist_ok=True)
            (audit_dir / "summary.json").write_text(
                module.json.dumps(
                    {
                        "conclusion": "ready",
                        "stop_line": {"published_tag_rollback_ready": True},
                    }
                ),
                encoding="utf-8",
            )
            return module.subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        module.run_command = fake_run_command
        summary, artifact_dir = module.audit_published_tag_rollout_readiness(
            baseline_tag="v0.2.7",
            rollback_tag="v0.2.8",
            runtime_services=["blackbox-api"],
            image_namespace="chouann",
            artifact_dir=tmp_path / "artifacts",
            env_file=".env.dev",
            log_path=tmp_path / "commands.log",
        )
    finally:
        module.run_command = original_run_command

    assert summary["stop_line"]["published_tag_rollback_ready"] is True
    assert artifact_dir.endswith("published-release-audit")


def test_audit_auth_hybrid_truth_readiness_reads_summary_from_audit_script(tmp_path):
    module = _load_module()

    original_run_command = module.run_command
    try:
        def fake_run_command(cmd, *, env_file: str, log_path, capture=True, check=True):  # type: ignore[override]
            audit_dir = tmp_path / "artifacts" / "auth-hybrid-truth-audit"
            audit_dir.mkdir(parents=True, exist_ok=True)
            (audit_dir / "summary.json").write_text(
                module.json.dumps(
                    {
                        "conclusion": "auth hybrid ready",
                        "stop_line": {"auth_hybrid_truth_audit_ready": True},
                    }
                ),
                encoding="utf-8",
            )
            return module.subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        module.run_command = fake_run_command
        summary, artifact_dir = module.audit_auth_hybrid_truth_readiness(
            artifact_dir=tmp_path / "artifacts",
            env_file=".env.dev",
            log_path=tmp_path / "commands.log",
        )
    finally:
        module.run_command = original_run_command

    assert summary["stop_line"]["auth_hybrid_truth_audit_ready"] is True
    assert artifact_dir.endswith("auth-hybrid-truth-audit")


def test_deprecated_service_image_alias_can_merge_with_explicit_rollback_overrides():
    module = _load_module()

    parsed = module.parse_service_image_overrides(
        [
            "blackbox-api=chouann/blackbox-api:v0.2.7",
            "blackbox-api=chouann/blackbox-api:v0.2.6",
        ]
    )

    assert parsed == {
        "blackbox-api": "chouann/blackbox-api:v0.2.6",
    }


def test_materialize_effective_env_preserves_explicit_image_overrides(tmp_path):
    module = _load_module()
    env_file = tmp_path / ".env.dev"
    env_file.write_text(
        "\n".join(
            [
                "DATABASE_URL=postgresql+asyncpg://blackbox:blackbox@localhost:5432/blackbox",
                "REDIS_URL=redis://127.0.0.1:6379/0",
                "BLACKBOX_API_IMAGE=chouann/blackbox-api:latest",
            ]
        )
        + "\n"
    )
    artifact_dir = tmp_path / "artifacts"
    artifact_dir.mkdir()

    original_root = module.REPO_ROOT
    try:
        module.REPO_ROOT = tmp_path
        effective = module.materialize_effective_env(
            ".env.dev",
            artifact_dir=artifact_dir,
            explicit_overrides={"BLACKBOX_API_IMAGE": "chouann/blackbox-api:v0.2.7"},
            output_name="compose-effective-rollback.env",
        )
    finally:
        module.REPO_ROOT = original_root

    content = effective.path.read_text()
    assert effective.path.name == "compose-effective-rollback.env"
    assert "BLACKBOX_API_IMAGE=chouann/blackbox-api:v0.2.7" in content
    assert effective.overrides == {"BLACKBOX_API_IMAGE": "chouann/blackbox-api:v0.2.7"}


def test_materialize_effective_env_can_split_baseline_and_rollback_files(tmp_path):
    module = _load_module()
    env_file = tmp_path / ".env.dev"
    env_file.write_text("BLACKBOX_API_IMAGE=chouann/blackbox-api:latest\n")
    artifact_dir = tmp_path / "artifacts"
    artifact_dir.mkdir()

    original_root = module.REPO_ROOT
    try:
        module.REPO_ROOT = tmp_path
        baseline = module.materialize_effective_env(
            ".env.dev",
            artifact_dir=artifact_dir,
            explicit_overrides={"BLACKBOX_API_IMAGE": "chouann/blackbox-api:baseline"},
            output_name="compose-effective-baseline.env",
        )
        rollback = module.materialize_effective_env(
            ".env.dev",
            artifact_dir=artifact_dir,
            explicit_overrides={"BLACKBOX_API_IMAGE": "chouann/blackbox-api:rollback"},
            output_name="compose-effective-rollback.env",
        )
    finally:
        module.REPO_ROOT = original_root

    assert baseline.path.name == "compose-effective-baseline.env"
    assert rollback.path.name == "compose-effective-rollback.env"
    assert baseline.overrides == {"BLACKBOX_API_IMAGE": "chouann/blackbox-api:baseline"}
    assert rollback.overrides == {"BLACKBOX_API_IMAGE": "chouann/blackbox-api:rollback"}


def test_verify_service_image_overrides_prefers_local_image_ids(tmp_path):
    module = _load_module()

    calls: list[tuple[str, str]] = []

    def fake_local(image_ref: str, *, env_file: str, log_path):  # type: ignore[override]
        calls.append(("local", image_ref))
        if image_ref == "chouann/blackbox-api:v0.2.7":
            return "sha256:local-api"
        return None

    def fake_remote(image_ref: str, *, env_file: str, log_path):  # type: ignore[override]
        calls.append(("remote", image_ref))
        return image_ref == "chouann/blackbox-gateway:v0.2.7"

    original_local = module.inspect_local_image_ref
    original_remote = module.inspect_remote_manifest_ref
    try:
        module.inspect_local_image_ref = fake_local
        module.inspect_remote_manifest_ref = fake_remote
        verified = module.verify_service_image_overrides(
            {
                "blackbox-api": "chouann/blackbox-api:v0.2.7",
                "blackbox-gateway": "chouann/blackbox-gateway:v0.2.7",
            },
            env_file=".omx/artifacts/effective.env",
            log_path=tmp_path / "commands.log",
        )
    finally:
        module.inspect_local_image_ref = original_local
        module.inspect_remote_manifest_ref = original_remote

    assert verified == {
        "blackbox-api": {
            "image_ref": "chouann/blackbox-api:v0.2.7",
            "source": "local-image",
            "image_id": "sha256:local-api",
        },
        "blackbox-gateway": {
            "image_ref": "chouann/blackbox-gateway:v0.2.7",
            "source": "remote-manifest",
        },
    }
    assert ("local", "chouann/blackbox-api:v0.2.7") in calls
    assert ("remote", "chouann/blackbox-gateway:v0.2.7") in calls


def test_image_tag_rollback_proof_requires_all_overridden_services_to_change():
    module = _load_module()

    assert (
        module.image_tag_rollback_proof_satisfied(
            {
                "blackbox-api": "chouann/blackbox-api:v0.2.7",
                "blackbox-gateway": "chouann/blackbox-gateway:v0.2.7",
            },
            {"blackbox-api", "blackbox-gateway"},
        )
        is True
    )
    assert (
        module.image_tag_rollback_proof_satisfied(
            {
                "blackbox-api": "chouann/blackbox-api:v0.2.7",
                "blackbox-gateway": "chouann/blackbox-gateway:v0.2.7",
            },
            {"blackbox-api"},
        )
        is False
    )


def test_image_tag_rollback_proof_stays_false_without_any_rollback_override():
    module = _load_module()

    assert (
        module.image_tag_rollback_proof_satisfied(
            {},
            {"blackbox-api"},
        )
        is False
    )


def test_summarize_changed_services_tolerates_missing_service_snapshots():
    module = _load_module()

    before = {
        "blackbox-api": module.ServiceSnapshot(
            service="blackbox-api",
            container_id="before-api",
            image="chouann/blackbox-api:before",
            image_id="sha256:before-api",
            state="running",
            health="healthy",
        )
    }
    after = {
        "blackbox-gateway": module.ServiceSnapshot(
            service="blackbox-gateway",
            container_id="after-gateway",
            image="chouann/blackbox-gateway:after",
            image_id="sha256:after-gateway",
            state="running",
            health="healthy",
        )
    }

    changed = module.summarize_changed_services(
        before,
        after,
        ["blackbox-api", "blackbox-gateway"],
    )

    assert changed == ["blackbox-api", "blackbox-gateway"]


def test_main_rejects_same_published_tag_for_baseline_and_rollback(monkeypatch, capsys):
    module = _load_module()

    monkeypatch.setattr(
        sys,
        "argv",
        [
            str(SCRIPT_PATH),
            "--baseline-tag",
            "v0.2.8",
            "--rollback-tag",
            "0.2.8",
        ],
    )

    try:
        module.main()
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("expected argparse to reject identical published tags")

    captured = capsys.readouterr()
    assert (
        "--baseline-tag and --rollback-tag must resolve to two distinct released versions"
        in captured.err
    )


def test_main_derives_service_image_overrides_from_published_tags(tmp_path, monkeypatch, capsys):
    module = _load_module()

    original_audit = module.audit_published_tag_rollout_readiness
    original_auth_audit = module.audit_auth_hybrid_truth_readiness
    original_materialize = module.materialize_effective_env
    original_verify = module.verify_service_image_overrides
    original_run_command = module.run_command
    original_wait = module.wait_for_services_healthy

    baseline_calls = []
    rollback_calls = []

    def fake_materialize(source_env_file, *, artifact_dir, explicit_overrides=None, output_name="compose-effective.env"):  # type: ignore[override]
        path = artifact_dir / output_name
        path.write_text("", encoding="utf-8")
        return module.EffectiveEnv(
            path=path,
            source_env_file=source_env_file,
            rewrites={},
            overrides=explicit_overrides or {},
        )

    def fake_verify(service_image_overrides, *, env_file, log_path):  # type: ignore[override]
        if env_file.endswith("compose-effective-baseline.env"):
            baseline_calls.append(dict(service_image_overrides))
        else:
            rollback_calls.append(dict(service_image_overrides))
        return {
            service: {
                "image_ref": image_ref,
                "source": "remote-manifest",
            }
            for service, image_ref in service_image_overrides.items()
        }

    snapshots = [
        {
            service: module.ServiceSnapshot(
                service=service,
                container_id=f"before-{service}",
                image=f"{service}:before",
                image_id=f"sha256:before-{service}",
                state="running",
                health="healthy",
            )
            for service in module.ALL_SERVICES
        },
        {
            service: module.ServiceSnapshot(
                service=service,
                container_id=(
                    f"after-{service}"
                    if service == "blackbox-api"
                    else f"before-{service}"
                ),
                image=f"{service}:after" if service == "blackbox-api" else f"{service}:before",
                image_id=(
                    f"sha256:after-{service}"
                    if service == "blackbox-api"
                    else f"sha256:before-{service}"
                ),
                state="running",
                health="healthy",
            )
            for service in module.ALL_SERVICES
        },
    ]

    def fake_wait(services, *, env_file, log_path, timeout_seconds):  # type: ignore[override]
        return snapshots.pop(0)

    def fake_run_command(cmd, *, env_file, log_path, capture=True, check=True):  # type: ignore[override]
        return module.subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    def fake_audit(**kwargs):  # type: ignore[override]
        return (
            {
                "conclusion": "ready",
                "stop_line": {"published_tag_rollback_ready": True},
            },
            ".omx/artifacts/fake-published-release-audit",
        )

    def fake_auth_audit(**kwargs):  # type: ignore[override]
        return (
            {
                "conclusion": "auth ready",
                "stop_line": {"auth_hybrid_truth_audit_ready": True},
            },
            ".omx/artifacts/fake-auth-hybrid-truth-audit",
        )

    try:
        module.audit_published_tag_rollout_readiness = fake_audit
        module.audit_auth_hybrid_truth_readiness = fake_auth_audit
        module.materialize_effective_env = fake_materialize
        module.verify_service_image_overrides = fake_verify
        module.run_command = fake_run_command
        module.wait_for_services_healthy = fake_wait
        monkeypatch.setattr(
            sys,
            "argv",
            [
                str(SCRIPT_PATH),
                "--env-file",
                ".env.dev",
                "--artifacts-dir",
                str(tmp_path / "artifacts"),
                "--runtime-services",
                "blackbox-api",
                "--baseline-tag",
                "v0.2.7",
                "--rollback-tag",
                "v0.2.8",
            ],
        )

        rc = module.main()
    finally:
        module.audit_published_tag_rollout_readiness = original_audit
        module.audit_auth_hybrid_truth_readiness = original_auth_audit
        module.materialize_effective_env = original_materialize
        module.verify_service_image_overrides = original_verify
        module.run_command = original_run_command
        module.wait_for_services_healthy = original_wait

    assert rc == 0
    assert baseline_calls == [
        {"blackbox-api": "chouann/blackbox-api:0.2.7"},
    ]
    assert rollback_calls == [
        {"blackbox-api": "chouann/blackbox-api:0.2.8"},
    ]
    summary = capsys.readouterr().out
    assert "auth_hybrid_truth_preflight_summary" in summary
    assert "published_tag_preflight_summary" in summary


def test_main_stops_before_restart_when_auth_hybrid_truth_preflight_fails(
    tmp_path, monkeypatch
):
    module = _load_module()

    original_auth_audit = module.audit_auth_hybrid_truth_readiness
    original_published_audit = module.audit_published_tag_rollout_readiness
    original_materialize = module.materialize_effective_env
    original_verify = module.verify_service_image_overrides
    original_run_command = module.run_command
    original_wait = module.wait_for_services_healthy

    published_audit_called = False
    run_command_called = False

    def fake_auth_audit(**kwargs):  # type: ignore[override]
        return (
            {
                "conclusion": "auth drift",
                "stop_line": {"auth_hybrid_truth_audit_ready": False},
            },
            ".omx/artifacts/fake-auth-hybrid-truth-audit",
        )

    def fake_published_audit(**kwargs):  # type: ignore[override]
        nonlocal published_audit_called
        published_audit_called = True
        return (
            {
                "conclusion": "should not run",
                "stop_line": {"published_tag_rollback_ready": True},
            },
            ".omx/artifacts/fake-published-release-audit",
        )

    def fake_run_command(*args, **kwargs):  # type: ignore[override]
        nonlocal run_command_called
        run_command_called = True
        raise AssertionError("restart drill should stop before any compose commands run")

    try:
        module.audit_auth_hybrid_truth_readiness = fake_auth_audit
        module.audit_published_tag_rollout_readiness = fake_published_audit
        module.materialize_effective_env = lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("should not materialize env"))  # type: ignore[assignment]
        module.verify_service_image_overrides = lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("should not verify images"))  # type: ignore[assignment]
        module.run_command = fake_run_command
        module.wait_for_services_healthy = lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("should not wait for services"))  # type: ignore[assignment]
        monkeypatch.setattr(
            sys,
            "argv",
            [
                str(SCRIPT_PATH),
                "--env-file",
                ".env.dev",
                "--artifacts-dir",
                str(tmp_path / "artifacts"),
                "--runtime-services",
                "blackbox-api",
                "--baseline-tag",
                "v0.2.7",
                "--rollback-tag",
                "v0.2.8",
            ],
        )

        try:
            module.main()
        except RuntimeError as exc:
            assert "auth-hybrid truth preflight failed" in str(exc)
            assert "auth drift" in str(exc)
            assert ".omx/artifacts/fake-auth-hybrid-truth-audit" in str(exc)
        else:
            raise AssertionError("expected auth-hybrid preflight failure to stop the drill")
    finally:
        module.audit_auth_hybrid_truth_readiness = original_auth_audit
        module.audit_published_tag_rollout_readiness = original_published_audit
        module.materialize_effective_env = original_materialize
        module.verify_service_image_overrides = original_verify
        module.run_command = original_run_command
        module.wait_for_services_healthy = original_wait

    assert published_audit_called is False
    assert run_command_called is False
