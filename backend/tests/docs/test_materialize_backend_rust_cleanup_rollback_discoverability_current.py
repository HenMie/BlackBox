from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "materialize_backend_rust_cleanup_rollback_discoverability_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_cleanup_rollback_discoverability_current",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _drill_summary(module):
    ready_by_artifact_class = {
        artifact_class: True for artifact_class in module.EXPECTED_ARTIFACT_CLASSES
    }
    return {
        "generated_by": "blackbox-api-shell cleanup_quarantine_rollback_drill_evidence",
        "artifact_classes": list(module.EXPECTED_ARTIFACT_CLASSES),
        "storage_root": "/tmp/blackbox-cleanup-rollback-discoverability-test",
        "checks": {
            "all_artifact_classes_covered": True,
            "cleanup_quarantine_rollback_drill_ready": True,
            "ready_by_artifact_class": ready_by_artifact_class,
            "stop_line_preserves_nonclaims": True,
        },
        "stop_line": {
            "broad_api_cutover": False,
            "cleanup_handoff": False,
            "cleanup_quarantine_rollback_drill_ready": True,
            "old_python_cleaner_disabled": False,
            "phase5_decommission": False,
            "python_retirement": False,
            "storage_artifact_handoff": False,
        },
        "cleanup_authority_current_patch_shape": {
            "old_python_cleaner_disabled": {
                "evidence_ref": "",
                "ready": False,
                "reason": (
                    "This runner only drills Rust quarantine/restore rollback safety "
                    "and does not disable or remove the old Python cleanup path."
                ),
            },
            "rollback_discoverability": {
                "artifact_classes": list(module.EXPECTED_ARTIFACT_CLASSES),
                "evidence_ref": (
                    "<artifact-dir>/cleanup-quarantine-rollback-drill-summary.json"
                ),
                "ready": True,
                "ready_by_artifact_class": ready_by_artifact_class,
            },
        },
        "non_claims": list(module.REQUIRED_NON_CLAIMS),
        "stop_line_text": " ".join(module.REQUIRED_NON_CLAIMS),
    }


def test_cleanup_rollback_discoverability_current_builds_ready_ref_only():
    module = _load_module()

    summary = module.build_summary(
        drill_summary=_drill_summary(module),
        source_ref="unit fixture drill summary",
    )

    assert summary["summary_kind"] == "cleanup_rollback_discoverability_current"
    assert summary["source_probe"] == (
        "rust/crates/api-shell/src/bin/cleanup_quarantine_rollback_drill_evidence.rs"
    )
    assert summary["artifact_classes"] == list(module.EXPECTED_ARTIFACT_CLASSES)
    assert summary["current_binding_ready"] is True
    assert summary["cleanup_rollback_discoverability_current_ready"] is True
    assert summary["rollback_discoverability"] == {
        "ready": True,
        "evidence_scope": (
            "Rust cleanup quarantine/restore rollback drill over required artifact "
            "classes; repo-local ref only, not external signoff and not handoff."
        ),
        "ready_by_artifact_class": {
            artifact_class: True for artifact_class in module.EXPECTED_ARTIFACT_CLASSES
        },
    }
    assert all(summary["checks"].values())
    assert summary["stop_line"] == {
        "cleanup_rollback_discoverability_current_ready": True,
        "rollback_discoverability_after_real_handoff_ready": True,
        "old_python_cleaner_disabled": False,
        "cleanup_handoff_evidence_ready": False,
        "live_cleanup_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "approval_review_closure_ready": False,
        "phase5_completion_ready": False,
        "python_retirement_ready": False,
    }
    assert summary["non_claims"] == list(module.REQUIRED_NON_CLAIMS)
    assert "does not prove Phase 5 completion or Python retirement" in summary[
        "conclusion"
    ]


def test_cleanup_rollback_discoverability_current_rejects_missing_artifact_class():
    module = _load_module()
    drill_summary = _drill_summary(module)
    drill_summary["artifact_classes"] = ["backup", "export", "restore_artifact"]
    drill_summary["checks"]["ready_by_artifact_class"] = {
        "backup": True,
        "export": True,
        "restore_artifact": True,
    }
    drill_summary["cleanup_authority_current_patch_shape"]["rollback_discoverability"][
        "artifact_classes"
    ] = ["backup", "export", "restore_artifact"]

    summary = module.build_summary(
        drill_summary=drill_summary,
        source_ref="unit fixture missing upload class",
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["drill_summary_shape_ready"] is False
    assert summary["checks"]["all_artifact_classes_covered"] is False
    assert summary["checks"]["ready_by_artifact_class_all_ready"] is False
    assert summary["checks"]["rollback_discoverability_patch_shape_ready"] is False
    assert summary["stop_line"]["cleanup_rollback_discoverability_current_ready"] is False
    assert (
        summary["stop_line"]["rollback_discoverability_after_real_handoff_ready"]
        is False
    )
    assert summary["stop_line"]["python_retirement_ready"] is False


def test_cleanup_rollback_discoverability_current_rejects_python_cleanup_disablement():
    module = _load_module()
    drill_summary = _drill_summary(module)
    drill_summary["stop_line"]["old_python_cleaner_disabled"] = True
    drill_summary["cleanup_authority_current_patch_shape"]["old_python_cleaner_disabled"][
        "ready"
    ] = True

    summary = module.build_summary(
        drill_summary=drill_summary,
        source_ref="unit fixture with old cleaner disabled",
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["old_python_cleaner_not_disabled_by_drill"] is False
    assert summary["stop_line"]["old_python_cleaner_disabled"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["phase5_completion_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is False


def test_cleanup_rollback_discoverability_current_cli_writes_summary_mirror(tmp_path):
    module = _load_module()
    drill_summary_path = tmp_path / "drill-summary.json"
    output_path = tmp_path / "summary.json"
    artifacts_dir = tmp_path / "artifacts"
    drill_summary_path.write_text(
        json.dumps(_drill_summary(module), ensure_ascii=False), encoding="utf-8"
    )

    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "--drill-summary",
            str(drill_summary_path),
            "--output",
            str(output_path),
            "--artifacts-dir",
            str(artifacts_dir),
        ],
        cwd=REPO_ROOT,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    summary = json.loads(output_path.read_text())
    mirrored_summary = json.loads((artifacts_dir / "summary.json").read_text())
    mirrored_drill = json.loads((artifacts_dir / "drill-summary.json").read_text())
    command = json.loads((artifacts_dir / "command.json").read_text())

    assert result.returncode == 0
    assert summary == mirrored_summary
    assert mirrored_drill == _drill_summary(module)
    assert summary["current_binding_ready"] is True
    assert command["output"] == str(output_path)
    assert command["materialized_summary"] == str(artifacts_dir / "summary.json")
    assert command["drill_summary"] == str(artifacts_dir / "drill-summary.json")
