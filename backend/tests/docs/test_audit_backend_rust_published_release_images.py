from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_published_release_images.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_published_release_images",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_defaults_target_two_recent_release_tags_and_auth_lane_runtime_images():
    module = _load_module()

    assert module.DEFAULT_RELEASE_TAGS == ["v0.2.9", "v0.2.11"]
    assert module.DEFAULT_IMAGE_NAMESPACE == "chouann"
    assert module.DEFAULT_RUNTIME_IMAGES == {
        "blackbox-api": "chouann/blackbox-api",
        "blackbox-rust-api": "chouann/blackbox-rust-api",
        "blackbox-gateway": "chouann/blackbox-gateway",
    }


def test_version_from_tag_drops_only_leading_v():
    module = _load_module()

    assert module.version_from_tag("v0.2.8") == "0.2.8"
    assert module.version_from_tag("0.2.8") == "0.2.8"


def test_parse_runtime_services_accepts_csv_and_defaults_to_auth_lane():
    module = _load_module()

    assert module.parse_runtime_services() == [
        "blackbox-api",
        "blackbox-rust-api",
        "blackbox-gateway",
    ]
    assert "blackbox-rust-backup-worker" in module.ALL_RUNTIME_SERVICES
    assert "blackbox-rust-backup-cron-scheduler-once" in module.ALL_RUNTIME_SERVICES
    assert "blackbox-rust-backup-cron-scheduler" in module.ALL_RUNTIME_SERVICES
    assert "blackbox-rust-moments-diary-cron-scheduler-preview" in module.ALL_RUNTIME_SERVICES
    assert "blackbox-rust-moments-diary-cron-scheduler-enqueue-once" in module.ALL_RUNTIME_SERVICES
    assert "blackbox-rust-moments-diary-cron-scheduler-duplicate-probe" in module.ALL_RUNTIME_SERVICES
    assert "blackbox-rust-moments-diary-cron-scheduler" in module.ALL_RUNTIME_SERVICES
    assert "blackbox-rust-moments-diary-worker-claim-once" in module.ALL_RUNTIME_SERVICES
    assert "blackbox-rust-moments-diary-worker-dispose-once" in module.ALL_RUNTIME_SERVICES
    assert "blackbox-rust-moments-diary-worker" in module.ALL_RUNTIME_SERVICES
    assert "blackbox-rust-restore-worker" in module.ALL_RUNTIME_SERVICES
    assert module.parse_runtime_services(raw_csv="blackbox-api,blackbox-gateway") == [
        "blackbox-api",
        "blackbox-gateway",
    ]
    assert module.parse_runtime_services(
        raw_csv="blackbox-rust-backup-cron-scheduler-once,blackbox-rust-backup-cron-scheduler"
    ) == ["blackbox-rust-backup-cron-scheduler-once", "blackbox-rust-backup-cron-scheduler"]


def test_build_runtime_images_uses_requested_namespace():
    module = _load_module()

    runtime_images = module.build_runtime_images(
        ["blackbox-api", "blackbox-worker"],
        image_namespace="demo",
    )

    assert runtime_images == {
        "blackbox-api": "demo/blackbox-api",
        "blackbox-worker": "demo/blackbox-worker",
    }


def test_check_manifest_retries_transient_registry_error_then_succeeds(tmp_path, monkeypatch):
    module = _load_module()
    log_path = tmp_path / "commands.log"
    calls = {"count": 0}

    class Completed:
        def __init__(self, returncode, stdout="", stderr="", args=None):
            self.returncode = returncode
            self.stdout = stdout
            self.stderr = stderr
            self.args = args or []

    def fake_run_command(cmd, *, log_path, check=True):  # type: ignore[override]
        calls["count"] += 1
        if calls["count"] == 1:
            return Completed(
                1,
                stdout="",
                stderr='failed to configure transport: error pinging v2 registry: Get "https://registry-1.docker.io/v2/": EOF',
                args=cmd,
            )
        return Completed(0, stdout='{"schemaVersion":2}', stderr="", args=cmd)

    monkeypatch.setattr(module, "run_command", fake_run_command)
    monkeypatch.setattr(module.time, "sleep", lambda _: None)

    present, error = module.check_manifest("chouann/blackbox-api:0.2.11", log_path=log_path)

    assert present is True
    assert error is None
    assert calls["count"] == 2


def test_check_manifest_does_not_retry_missing_manifest(tmp_path, monkeypatch):
    module = _load_module()
    log_path = tmp_path / "commands.log"
    calls = {"count": 0}

    class Completed:
        def __init__(self, returncode, stdout="", stderr="", args=None):
            self.returncode = returncode
            self.stdout = stdout
            self.stderr = stderr
            self.args = args or []

    def fake_run_command(cmd, *, log_path, check=True):  # type: ignore[override]
        calls["count"] += 1
        return Completed(
            1,
            stdout="",
            stderr="no such manifest: docker.io/chouann/blackbox-rust-export-worker:0.2.11",
            args=cmd,
        )

    monkeypatch.setattr(module, "run_command", fake_run_command)
    monkeypatch.setattr(module.time, "sleep", lambda _: None)

    present, error = module.check_manifest(
        "chouann/blackbox-rust-export-worker:0.2.11",
        log_path=log_path,
    )

    assert present is False
    assert error == "no such manifest: docker.io/chouann/blackbox-rust-export-worker:0.2.11"
    assert calls["count"] == 1


def test_runtime_target_for_service_matches_release_workflow_target_names():
    module = _load_module()

    assert module.runtime_target_for_service("blackbox-api") == "api-runtime"
    assert module.runtime_target_for_service("blackbox-rust-api") == "rust-api-runtime"
    assert (
        module.runtime_target_for_service("blackbox-rust-export-worker")
        == "rust-export-worker-runtime"
    )
    assert (
        module.runtime_target_for_service("blackbox-rust-backup-worker")
        == "rust-backup-worker-runtime"
    )
    assert (
        module.runtime_target_for_service("blackbox-rust-backup-cron-scheduler-once")
        == "rust-backup-cron-scheduler-once-runtime"
    )
    assert (
        module.runtime_target_for_service("blackbox-rust-backup-cron-scheduler")
        == "rust-backup-cron-scheduler-runtime"
    )
    assert (
        module.runtime_target_for_service("blackbox-rust-moments-diary-cron-scheduler-preview")
        == "rust-moments-diary-cron-scheduler-preview-runtime"
    )
    assert (
        module.runtime_target_for_service("blackbox-rust-moments-diary-cron-scheduler-enqueue-once")
        == "rust-moments-diary-cron-scheduler-enqueue-once-runtime"
    )
    assert (
        module.runtime_target_for_service("blackbox-rust-moments-diary-cron-scheduler-duplicate-probe")
        == "rust-moments-diary-cron-scheduler-duplicate-probe-runtime"
    )
    assert (
        module.runtime_target_for_service("blackbox-rust-moments-diary-cron-scheduler")
        == "rust-moments-diary-cron-scheduler-runtime"
    )
    assert (
        module.runtime_target_for_service("blackbox-rust-moments-diary-worker-claim-once")
        == "rust-moments-diary-worker-claim-once-runtime"
    )
    assert (
        module.runtime_target_for_service("blackbox-rust-moments-diary-worker-dispose-once")
        == "rust-moments-diary-worker-dispose-once-runtime"
    )
    assert (
        module.runtime_target_for_service("blackbox-rust-moments-diary-worker")
        == "rust-moments-diary-worker-runtime"
    )
    assert (
        module.runtime_target_for_service("blackbox-rust-restore-worker")
        == "rust-restore-worker-runtime"
    )


def test_ensure_artifact_dir_resolves_repo_relative_path(tmp_path):
    module = _load_module()

    original_root = module.REPO_ROOT
    try:
        module.REPO_ROOT = tmp_path.resolve()
        artifact_dir = module.ensure_artifact_dir(
            Path(".omx/artifacts/published-release-audit")
        )
    finally:
        module.REPO_ROOT = original_root

    assert artifact_dir == (
        tmp_path / ".omx" / "artifacts" / "published-release-audit"
    ).resolve()
    assert artifact_dir.is_dir()


def test_display_path_falls_back_to_absolute_when_outside_repo(tmp_path):
    module = _load_module()

    displayed = module.display_path(tmp_path / "summary.json")

    assert displayed == str(tmp_path / "summary.json")


def test_detect_publication_mode_distinguishes_monolith_and_split_runtime_shapes():
    module = _load_module()

    assert (
        module.detect_publication_mode("images: ${{ env.IMAGE }}")
        == "monolith_blackbox"
    )
    assert (
        module.detect_publication_mode(
            "images: ${{ env.IMAGE }}-${{ matrix.image_suffix }}"
        )
        == "per_runtime_split"
    )
    assert (
        module.detect_publication_mode("BACKEND_IMAGE:\nFRONTEND_IMAGE:")
        == "backend_frontend_split"
    )


def test_build_publication_plan_marks_historical_monolith_tags_incompatible():
    module = _load_module()

    plan = module.build_publication_plan(
        "v0.2.7",
        workflow_text="images: ${{ env.IMAGE }}",
        requested_runtime_services=[
            "blackbox-api",
            "blackbox-rust-api",
            "blackbox-gateway",
        ],
        image_namespace="chouann",
    )

    assert plan.publication_mode == "monolith_blackbox"
    assert plan.compatible_with_requested_runtime_services is False
    assert "published only the historical monolith image" in plan.compatibility_reason
    assert plan.image_targets == {"blackbox": "chouann/blackbox"}
    assert plan.missing_requested_runtime_services == [
        "blackbox-api",
        "blackbox-rust-api",
        "blackbox-gateway",
    ]


def test_build_publication_plan_marks_split_runtime_workflow_without_artifact_worker_targets_incompatible():
    module = _load_module()

    workflow_text = """
images: ${{ env.IMAGE }}-${{ matrix.image_suffix }}
- runtime_target: api-runtime
  image_suffix: api
- runtime_target: rust-api-runtime
  image_suffix: rust-api
- runtime_target: gateway-runtime
  image_suffix: gateway
"""
    plan = module.build_publication_plan(
        "v0.2.11",
        workflow_text=workflow_text,
        requested_runtime_services=[
            "blackbox-rust-export-worker",
            "blackbox-rust-backup-worker",
        ],
        image_namespace="chouann",
    )

    assert plan.publication_mode == "per_runtime_split"
    assert plan.compatible_with_requested_runtime_services is False
    assert (
        "does not publish the requested runtime service(s): "
        "blackbox-rust-export-worker, blackbox-rust-backup-worker"
        in plan.compatibility_reason
    )
    assert plan.image_targets == {
        "blackbox-rust-export-worker": "chouann/blackbox-rust-export-worker",
        "blackbox-rust-backup-worker": "chouann/blackbox-rust-backup-worker",
    }
    assert plan.missing_requested_runtime_services == [
        "blackbox-rust-export-worker",
        "blackbox-rust-backup-worker",
    ]


def test_list_local_tags_returns_ordered_tag_list_from_git_output(tmp_path):
    module = _load_module()
    log_path = tmp_path / "commands.log"

    original_run_command = module.run_command

    def fake_run_command(cmd, *, log_path, check=True):  # type: ignore[override]
        class Completed:
            returncode = 0
            stdout = "v0.2.7\nv0.2.8\n"
            stderr = ""
            args = cmd

        return Completed()

    module.run_command = fake_run_command
    try:
        assert module.list_local_tags(log_path=log_path) == ["v0.2.7", "v0.2.8"]
    finally:
        module.run_command = original_run_command


def test_build_summary_marks_monolith_release_tags_incompatible_with_requested_runtime_services():
    module = _load_module()

    release_checks = [
        module.ReleaseCheck(
            tag="v0.2.7",
            git_tag_present=True,
            github_release_present=True,
            github_release_url="https://example.invalid/v0.2.7",
            workflow_run_present=True,
            workflow_run_id="123",
            workflow_conclusion="success",
        ),
        module.ReleaseCheck(
            tag="v0.2.8",
            git_tag_present=True,
            github_release_present=True,
            github_release_url="https://example.invalid/v0.2.8",
            workflow_run_present=True,
            workflow_run_id="456",
            workflow_conclusion="success",
        ),
    ]
    publication_plans = [
        module.PublicationPlan(
            tag="v0.2.7",
            publication_mode="monolith_blackbox",
            compatible_with_requested_runtime_services=False,
            compatibility_reason=(
                "tag v0.2.7 published only the historical monolith image "
                "chouann/blackbox:<tag> instead of separate split-runtime "
                "images for blackbox-api, blackbox-rust-api, blackbox-gateway"
            ),
            image_targets={"blackbox": "chouann/blackbox"},
            missing_requested_runtime_services=[
                "blackbox-api",
                "blackbox-rust-api",
                "blackbox-gateway",
            ],
        ),
        module.PublicationPlan(
            tag="v0.2.8",
            publication_mode="monolith_blackbox",
            compatible_with_requested_runtime_services=False,
            compatibility_reason=(
                "tag v0.2.8 published only the historical monolith image "
                "chouann/blackbox:<tag> instead of separate split-runtime "
                "images for blackbox-api, blackbox-rust-api, blackbox-gateway"
            ),
            image_targets={"blackbox": "chouann/blackbox"},
            missing_requested_runtime_services=[
                "blackbox-api",
                "blackbox-rust-api",
                "blackbox-gateway",
            ],
        ),
    ]
    manifest_checks = [
        module.ImageManifestCheck(
            tag="v0.2.7",
            target="blackbox",
            image_ref="chouann/blackbox:0.2.7",
            manifest_present=True,
            error=None,
        ),
        module.ImageManifestCheck(
            tag="v0.2.8",
            target="blackbox",
            image_ref="chouann/blackbox:0.2.8",
            manifest_present=True,
            error=None,
        ),
    ]

    summary = module.build_summary(
        ["v0.2.7", "v0.2.8"],
        release_checks,
        publication_plans,
        manifest_checks,
        {"blackbox-api": "chouann/blackbox-api"},
        [],
    )

    assert summary["stop_line"] == {
        "published_release_evidence_present": True,
        "published_image_manifests_present": True,
        "requested_runtime_publication_compatible": False,
        "compatible_local_release_tags_present": False,
        "audited_distinct_release_versions_present": True,
        "published_tag_rollback_ready": False,
    }
    assert "historical published image manifests are inspectable" in summary["conclusion"]
    assert "do not publish a truthful released baseline for the requested runtime services" in summary["conclusion"]
    assert "No local tags currently point at a split-runtime publication workflow" in summary["conclusion"]
    assert "published-tag rollback remains unproven" in summary["conclusion"]
    assert summary["manifest_checks"]["v0.2.7"]["all_present"] is True
    assert summary["compatible_local_release_tags"] == []


def test_build_summary_marks_ready_only_when_audited_pair_is_distinct_and_compatible():
    module = _load_module()

    release_checks = [
        module.ReleaseCheck(
            tag="v0.2.9",
            git_tag_present=True,
            github_release_present=True,
            github_release_url="https://example.invalid/v0.2.9",
            workflow_run_present=True,
            workflow_run_id="456",
            workflow_conclusion="success",
        ),
        module.ReleaseCheck(
            tag="v0.2.11",
            git_tag_present=True,
            github_release_present=True,
            github_release_url="https://example.invalid/v0.2.11",
            workflow_run_present=True,
            workflow_run_id="789",
            workflow_conclusion="success",
        ),
    ]
    publication_plans = [
        module.PublicationPlan(
            tag="v0.2.9",
            publication_mode="per_runtime_split",
            compatible_with_requested_runtime_services=True,
            compatibility_reason=None,
            image_targets={
                "blackbox-api": "chouann/blackbox-api",
                "blackbox-rust-api": "chouann/blackbox-rust-api",
                "blackbox-gateway": "chouann/blackbox-gateway",
            },
            missing_requested_runtime_services=[],
        ),
        module.PublicationPlan(
            tag="v0.2.11",
            publication_mode="per_runtime_split",
            compatible_with_requested_runtime_services=True,
            compatibility_reason=None,
            image_targets={
                "blackbox-api": "chouann/blackbox-api",
                "blackbox-rust-api": "chouann/blackbox-rust-api",
                "blackbox-gateway": "chouann/blackbox-gateway",
            },
            missing_requested_runtime_services=[],
        ),
    ]
    manifest_checks = [
        module.ImageManifestCheck(
            tag="v0.2.9",
            target="blackbox-api",
            image_ref="chouann/blackbox-api:0.2.9",
            manifest_present=True,
            error=None,
        ),
        module.ImageManifestCheck(
            tag="v0.2.9",
            target="blackbox-rust-api",
            image_ref="chouann/blackbox-rust-api:0.2.9",
            manifest_present=True,
            error=None,
        ),
        module.ImageManifestCheck(
            tag="v0.2.9",
            target="blackbox-gateway",
            image_ref="chouann/blackbox-gateway:0.2.9",
            manifest_present=True,
            error=None,
        ),
        module.ImageManifestCheck(
            tag="v0.2.11",
            target="blackbox-api",
            image_ref="chouann/blackbox-api:0.2.11",
            manifest_present=True,
            error=None,
        ),
        module.ImageManifestCheck(
            tag="v0.2.11",
            target="blackbox-rust-api",
            image_ref="chouann/blackbox-rust-api:0.2.11",
            manifest_present=True,
            error=None,
        ),
        module.ImageManifestCheck(
            tag="v0.2.11",
            target="blackbox-gateway",
            image_ref="chouann/blackbox-gateway:0.2.11",
            manifest_present=True,
            error=None,
        ),
    ]

    summary = module.build_summary(
        ["v0.2.9", "v0.2.11"],
        release_checks,
        publication_plans,
        manifest_checks,
        {
            "blackbox-api": "chouann/blackbox-api",
            "blackbox-rust-api": "chouann/blackbox-rust-api",
            "blackbox-gateway": "chouann/blackbox-gateway",
        },
        ["v0.2.9", "v0.2.11"],
    )

    assert summary["stop_line"] == {
        "published_release_evidence_present": True,
        "published_image_manifests_present": True,
        "requested_runtime_publication_compatible": True,
        "compatible_local_release_tags_present": True,
        "audited_distinct_release_versions_present": True,
        "published_tag_rollback_ready": True,
    }
    assert "both present for the audited set" in summary["conclusion"]


def test_build_summary_keeps_published_tag_rollback_unready_when_audit_covers_only_one_distinct_release_version():
    module = _load_module()

    release_checks = [
        module.ReleaseCheck(
            tag="v0.2.10",
            git_tag_present=True,
            github_release_present=True,
            github_release_url="https://example.invalid/v0.2.10",
            workflow_run_present=True,
            workflow_run_id="789",
            workflow_conclusion="success",
        ),
        module.ReleaseCheck(
            tag="0.2.10",
            git_tag_present=True,
            github_release_present=True,
            github_release_url="https://example.invalid/0.2.10",
            workflow_run_present=True,
            workflow_run_id="790",
            workflow_conclusion="success",
        ),
    ]
    publication_plans = [
        module.PublicationPlan(
            tag="v0.2.10",
            publication_mode="per_runtime_split",
            compatible_with_requested_runtime_services=True,
            compatibility_reason=None,
            image_targets={
                "blackbox-api": "chouann/blackbox-api",
                "blackbox-rust-api": "chouann/blackbox-rust-api",
                "blackbox-gateway": "chouann/blackbox-gateway",
            },
            missing_requested_runtime_services=[],
        ),
        module.PublicationPlan(
            tag="0.2.10",
            publication_mode="per_runtime_split",
            compatible_with_requested_runtime_services=True,
            compatibility_reason=None,
            image_targets={
                "blackbox-api": "chouann/blackbox-api",
                "blackbox-rust-api": "chouann/blackbox-rust-api",
                "blackbox-gateway": "chouann/blackbox-gateway",
            },
            missing_requested_runtime_services=[],
        ),
    ]
    manifest_checks = [
        module.ImageManifestCheck(
            tag="v0.2.10",
            target="blackbox-api",
            image_ref="chouann/blackbox-api:0.2.10",
            manifest_present=True,
            error=None,
        ),
        module.ImageManifestCheck(
            tag="v0.2.10",
            target="blackbox-rust-api",
            image_ref="chouann/blackbox-rust-api:0.2.10",
            manifest_present=True,
            error=None,
        ),
        module.ImageManifestCheck(
            tag="v0.2.10",
            target="blackbox-gateway",
            image_ref="chouann/blackbox-gateway:0.2.10",
            manifest_present=True,
            error=None,
        ),
        module.ImageManifestCheck(
            tag="0.2.10",
            target="blackbox-api",
            image_ref="chouann/blackbox-api:0.2.10",
            manifest_present=True,
            error=None,
        ),
        module.ImageManifestCheck(
            tag="0.2.10",
            target="blackbox-rust-api",
            image_ref="chouann/blackbox-rust-api:0.2.10",
            manifest_present=True,
            error=None,
        ),
        module.ImageManifestCheck(
            tag="0.2.10",
            target="blackbox-gateway",
            image_ref="chouann/blackbox-gateway:0.2.10",
            manifest_present=True,
            error=None,
        ),
    ]

    summary = module.build_summary(
        ["v0.2.10", "0.2.10"],
        release_checks,
        publication_plans,
        manifest_checks,
        {
            "blackbox-api": "chouann/blackbox-api",
            "blackbox-rust-api": "chouann/blackbox-rust-api",
            "blackbox-gateway": "chouann/blackbox-gateway",
        },
        ["v0.2.9", "v0.2.10"],
    )

    assert summary["stop_line"] == {
        "published_release_evidence_present": True,
        "published_image_manifests_present": True,
        "requested_runtime_publication_compatible": True,
        "compatible_local_release_tags_present": True,
        "audited_distinct_release_versions_present": False,
        "published_tag_rollback_ready": False,
    }
    assert "does not yet cover two distinct released versions" in summary["conclusion"]


def test_build_summary_keeps_published_tag_rollback_unready_without_split_runtime_tag_pair():
    module = _load_module()

    release_checks = [
        module.ReleaseCheck(
            tag="v0.2.10",
            git_tag_present=True,
            github_release_present=True,
            github_release_url="https://example.invalid/v0.2.10",
            workflow_run_present=True,
            workflow_run_id="789",
            workflow_conclusion="success",
        )
    ]
    publication_plans = [
        module.PublicationPlan(
            tag="v0.2.10",
            publication_mode="per_runtime_split",
            compatible_with_requested_runtime_services=True,
            compatibility_reason=None,
            image_targets={
                "blackbox-api": "chouann/blackbox-api",
                "blackbox-rust-api": "chouann/blackbox-rust-api",
                "blackbox-gateway": "chouann/blackbox-gateway",
            },
            missing_requested_runtime_services=[],
        )
    ]
    manifest_checks = [
        module.ImageManifestCheck(
            tag="v0.2.10",
            target="blackbox-api",
            image_ref="chouann/blackbox-api:0.2.10",
            manifest_present=True,
            error=None,
        ),
        module.ImageManifestCheck(
            tag="v0.2.10",
            target="blackbox-rust-api",
            image_ref="chouann/blackbox-rust-api:0.2.10",
            manifest_present=True,
            error=None,
        ),
        module.ImageManifestCheck(
            tag="v0.2.10",
            target="blackbox-gateway",
            image_ref="chouann/blackbox-gateway:0.2.10",
            manifest_present=True,
            error=None,
        ),
    ]

    summary = module.build_summary(
        ["v0.2.10"],
        release_checks,
        publication_plans,
        manifest_checks,
        {
            "blackbox-api": "chouann/blackbox-api",
            "blackbox-rust-api": "chouann/blackbox-rust-api",
            "blackbox-gateway": "chouann/blackbox-gateway",
        },
        ["v0.2.10"],
    )

    assert summary["stop_line"] == {
        "published_release_evidence_present": True,
        "published_image_manifests_present": True,
        "requested_runtime_publication_compatible": True,
        "compatible_local_release_tags_present": False,
        "audited_distinct_release_versions_present": False,
        "published_tag_rollback_ready": False,
    }
    assert "does not yet cover two distinct released versions" in summary["conclusion"]


def test_main_deduplicates_compatible_local_tag_aliases_by_release_version(tmp_path, monkeypatch):
    module = _load_module()

    monkeypatch.setattr(module, "git_tag_present", lambda tag, *, log_path: True)
    monkeypatch.setattr(
        module,
        "github_release_info",
        lambda tag, *, log_path: (True, f"https://example.invalid/{tag}"),
    )
    monkeypatch.setattr(
        module,
        "workflow_run_info",
        lambda tag, *, log_path: (True, f"run-{tag}", "success"),
    )
    monkeypatch.setattr(
        module,
        "list_local_tags",
        lambda *, log_path: ["v0.2.10", "0.2.10"],
    )
    monkeypatch.setattr(
        module,
        "workflow_file_for_tag",
        lambda tag, *, log_path: (
            "images: ${{ env.IMAGE }}-${{ matrix.image_suffix }}\n"
            "- runtime_target: api-runtime\n"
            "- runtime_target: rust-api-runtime\n"
            "- runtime_target: gateway-runtime\n"
        ),
    )
    monkeypatch.setattr(
        module,
        "check_manifest",
        lambda image_ref, *, log_path: (True, None),
    )

    original_argv = sys.argv
    try:
        sys.argv = [
            str(SCRIPT_PATH),
            "--artifacts-dir",
            str(tmp_path / "artifacts"),
            "--release-tag",
            "v0.2.10",
            "--release-tag",
            "0.2.10",
        ]
        rc = module.main()
    finally:
        sys.argv = original_argv

    assert rc == 0
    summary = json.loads((tmp_path / "artifacts" / "summary.json").read_text())
    assert summary["compatible_local_release_tags"] == ["v0.2.10"]
    assert summary["stop_line"]["compatible_local_release_tags_present"] is False
    assert summary["stop_line"]["audited_distinct_release_versions_present"] is False
    assert summary["stop_line"]["published_tag_rollback_ready"] is False


def test_main_writes_summary_json_with_expected_stop_line(tmp_path, monkeypatch, capsys):
    module = _load_module()

    monkeypatch.setattr(
        module,
        "git_tag_present",
        lambda tag, *, log_path: True,
    )
    monkeypatch.setattr(
        module,
        "github_release_info",
        lambda tag, *, log_path: (True, f"https://example.invalid/{tag}"),
    )
    monkeypatch.setattr(
        module,
        "workflow_run_info",
        lambda tag, *, log_path: (True, f"run-{tag}", "success"),
    )
    monkeypatch.setattr(
        module,
        "list_local_tags",
        lambda *, log_path: ["v0.2.7", "v0.2.8"],
    )
    monkeypatch.setattr(
        module,
        "workflow_file_for_tag",
        lambda tag, *, log_path: "images: ${{ env.IMAGE }}",
    )
    monkeypatch.setattr(
        module,
        "check_manifest",
        lambda image_ref, *, log_path: (
            True,
            None,
        ),
    )

    original_argv = sys.argv
    try:
        sys.argv = [
            str(SCRIPT_PATH),
            "--artifacts-dir",
            str(tmp_path / "artifacts"),
            "--release-tag",
            "v0.2.7",
        ]
        rc = module.main()
    finally:
        sys.argv = original_argv

    assert rc == 0
    captured = capsys.readouterr().out
    assert "summary.json" in captured
    summary = json.loads((tmp_path / "artifacts" / "summary.json").read_text())
    assert summary["release_tags"] == ["v0.2.7"]
    assert summary["compatible_local_release_tags"] == []
    assert summary["stop_line"]["published_release_evidence_present"] is True
    assert summary["stop_line"]["published_image_manifests_present"] is True
    assert summary["stop_line"]["requested_runtime_publication_compatible"] is False
    assert summary["stop_line"]["compatible_local_release_tags_present"] is False
    assert summary["stop_line"]["audited_distinct_release_versions_present"] is False
    assert summary["stop_line"]["published_tag_rollback_ready"] is False
