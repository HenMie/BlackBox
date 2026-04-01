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

    assert module.DEFAULT_RELEASE_TAGS == ["v0.2.7", "v0.2.8"]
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
    assert module.parse_runtime_services(raw_csv="blackbox-api,blackbox-gateway") == [
        "blackbox-api",
        "blackbox-gateway",
    ]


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


def test_build_summary_marks_stop_line_when_release_exists_but_manifests_are_missing():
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
    manifest_checks = [
        module.ImageManifestCheck(
            tag="v0.2.7",
            service="blackbox-api",
            image_ref="chouann/blackbox-api:0.2.7",
            manifest_present=False,
            error="no such manifest",
        ),
        module.ImageManifestCheck(
            tag="v0.2.8",
            service="blackbox-api",
            image_ref="chouann/blackbox-api:0.2.8",
            manifest_present=False,
            error="no such manifest",
        ),
    ]

    summary = module.build_summary(
        ["v0.2.7", "v0.2.8"],
        release_checks,
        manifest_checks,
        {"blackbox-api": "chouann/blackbox-api"},
    )

    assert summary["stop_line"] == {
        "published_release_evidence_present": True,
        "published_image_manifests_present": False,
        "published_tag_rollback_ready": False,
    }
    assert "not currently inspectable" in summary["conclusion"]
    assert "published-tag rollback remains unproven" in summary["conclusion"]
    assert summary["manifest_checks"]["v0.2.7"]["all_present"] is False


def test_build_summary_marks_ready_only_when_releases_and_manifests_both_exist():
    module = _load_module()

    release_checks = [
        module.ReleaseCheck(
            tag="v0.2.8",
            git_tag_present=True,
            github_release_present=True,
            github_release_url="https://example.invalid/v0.2.8",
            workflow_run_present=True,
            workflow_run_id="456",
            workflow_conclusion="success",
        )
    ]
    manifest_checks = [
        module.ImageManifestCheck(
            tag="v0.2.8",
            service="blackbox-api",
            image_ref="chouann/blackbox-api:0.2.8",
            manifest_present=True,
            error=None,
        ),
        module.ImageManifestCheck(
            tag="v0.2.8",
            service="blackbox-rust-api",
            image_ref="chouann/blackbox-rust-api:0.2.8",
            manifest_present=True,
            error=None,
        ),
        module.ImageManifestCheck(
            tag="v0.2.8",
            service="blackbox-gateway",
            image_ref="chouann/blackbox-gateway:0.2.8",
            manifest_present=True,
            error=None,
        ),
    ]

    summary = module.build_summary(
        ["v0.2.8"],
        release_checks,
        manifest_checks,
        {
            "blackbox-api": "chouann/blackbox-api",
            "blackbox-rust-api": "chouann/blackbox-rust-api",
            "blackbox-gateway": "chouann/blackbox-gateway",
        },
    )

    assert summary["stop_line"] == {
        "published_release_evidence_present": True,
        "published_image_manifests_present": True,
        "published_tag_rollback_ready": True,
    }
    assert "both present for the audited set" in summary["conclusion"]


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
        "check_manifest",
        lambda image_ref, *, log_path: (
            False,
            f"no such manifest: {image_ref}",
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
    assert summary["stop_line"]["published_release_evidence_present"] is True
    assert summary["stop_line"]["published_image_manifests_present"] is False
    assert summary["stop_line"]["published_tag_rollback_ready"] is False
