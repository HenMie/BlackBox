from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_post_retirement_strategy_current.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_post_retirement_strategy_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _default_services():
    return [
        "postgres",
        "redis",
        "blackbox-rust-api",
        "blackbox-rust-memory-writeback-worker",
        "blackbox-frontend",
        "blackbox-gateway",
    ]


def _rollback_services():
    return [
        *_default_services(),
        "blackbox-api",
        "blackbox-worker",
        "blackbox-scheduler",
    ]


def _rollback_runtime_removal_summary():
    return {
        "summary_kind": "python_rollback_runtime_removal_current",
        "current_binding_ready": True,
        "checks": {
            "default_compose_excludes_python_api_worker_scheduler": True,
            "rollback_profile_exposes_python_api_worker_scheduler": True,
            "rollback_profile_removal_still_blocked": True,
            "alembic_migration_history_retained": True,
            "migration_history_removal_still_blocked": True,
            "output_ref_shape_ready": True,
        },
        "source_refs": {
            "output": ".omx/artifacts/python-rollback-runtime-removal-current/summary.json"
        },
        "stop_line": {
            "python_rollback_runtime_removal_current_ready": True,
            "rollback_profile_removal_approved": False,
            "migration_history_removal_approved": False,
            "python_rollback_runtime_removal_ready": False,
            "post_retirement_rollback_ready": False,
            "migration_strategy_ready": False,
            "python_retirement_ready": False,
        },
    }


def test_post_retirement_strategy_current_ready_but_no_removal_approval(tmp_path):
    module = _load_module()
    alembic_root = tmp_path / "backend" / "alembic"
    versions = alembic_root / "versions"
    versions.mkdir(parents=True)
    (versions / "0001_initial.py").write_text("# migration history\n")

    summary = module.build_summary(
        default_services=_default_services(),
        rollback_services=_rollback_services(),
        alembic_root=alembic_root,
        alembic_versions=versions,
        python_rollback_runtime_removal_current=_rollback_runtime_removal_summary(),
        output_ref=".omx/artifacts/post-retirement-strategy-current/summary.json",
    )

    assert summary["summary_kind"] == "post_retirement_strategy_current"
    assert summary["current_binding_ready"] is True
    assert summary["checks"] == {
        "default_compose_excludes_python_api_worker_scheduler": True,
        "rollback_profile_exposes_python_api_worker_scheduler": True,
        "alembic_migration_history_retained": True,
        "python_rollback_context_preserved_for_policy": True,
        "python_rollback_runtime_removal_current_bound": True,
        "python_rollback_runtime_removal_ref_shape_ready": True,
        "output_ref_shape_ready": True,
        "post_retirement_policy_nonclaims_preserved": True,
        "current_binding_ready": True,
    }
    assert summary["service_contract"]["default_python_runtime_blockers"] == []
    assert summary["service_contract"]["rollback_missing_python_runtime_services"] == []
    assert summary["migration_history_contract"]["alembic_version_file_count"] == 1
    assert summary["stop_line"] == {
        "post_retirement_strategy_current_ready": True,
        "python_rollback_runtime_removal_current_ready": True,
        "post_retirement_rollback_policy_current_ready": True,
        "migration_history_retention_strategy_current_ready": True,
        "rollback_profile_removal_approved": False,
        "migration_history_removal_approved": False,
        "post_retirement_rollback_ready": False,
        "migration_strategy_ready": False,
        "storage_artifact_handoff_ready": False,
        "approval_review_closure_ready": False,
        "phase5_completion_ready": False,
        "python_retirement_ready": False,
    }
    assert summary["source_refs"][
        "python_rollback_runtime_removal_current"
    ] == ".omx/artifacts/python-rollback-runtime-removal-current/summary.json"
    assert summary["python_rollback_runtime_removal_current"]["summary_kind"] == (
        "python_rollback_runtime_removal_current"
    )
    assert "It does not approve deleting Alembic/Python migration history." in summary[
        "non_claims"
    ]
    assert "python-rollback profile remains available" in summary["conclusion"]


def test_post_retirement_strategy_rejects_default_python_runtime(tmp_path):
    module = _load_module()
    alembic_root = tmp_path / "backend" / "alembic"
    versions = alembic_root / "versions"
    versions.mkdir(parents=True)
    (versions / "0001_initial.py").write_text("# migration history\n")

    summary = module.build_summary(
        default_services=[*_default_services(), "blackbox-api"],
        rollback_services=_rollback_services(),
        alembic_root=alembic_root,
        alembic_versions=versions,
        python_rollback_runtime_removal_current=_rollback_runtime_removal_summary(),
        output_ref="artifact.json",
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"][
        "default_compose_excludes_python_api_worker_scheduler"
    ] is False
    assert summary["service_contract"]["default_python_runtime_blockers"] == [
        "blackbox-api"
    ]


def test_post_retirement_strategy_rejects_unshaped_output_ref(tmp_path):
    module = _load_module()
    alembic_root = tmp_path / "backend" / "alembic"
    versions = alembic_root / "versions"
    versions.mkdir(parents=True)
    (versions / "0001_initial.py").write_text("# migration history\n")

    summary = module.build_summary(
        default_services=_default_services(),
        rollback_services=_rollback_services(),
        alembic_root=alembic_root,
        alembic_versions=versions,
        python_rollback_runtime_removal_current=_rollback_runtime_removal_summary(),
        output_ref="docs/post-retirement-strategy-current.json",
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["output_ref_shape_ready"] is False


def test_post_retirement_strategy_rejects_missing_alembic_history(tmp_path):
    module = _load_module()
    alembic_root = tmp_path / "backend" / "alembic"
    versions = alembic_root / "versions"

    summary = module.build_summary(
        default_services=_default_services(),
        rollback_services=_rollback_services(),
        alembic_root=alembic_root,
        alembic_versions=versions,
        python_rollback_runtime_removal_current=_rollback_runtime_removal_summary(),
        output_ref="artifact.json",
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["alembic_migration_history_retained"] is False
    assert summary["migration_history_contract"]["alembic_version_file_count"] == 0


def test_post_retirement_strategy_rejects_missing_rollback_profile(tmp_path):
    module = _load_module()
    alembic_root = tmp_path / "backend" / "alembic"
    versions = alembic_root / "versions"
    versions.mkdir(parents=True)
    (versions / "0001_initial.py").write_text("# migration history\n")

    summary = module.build_summary(
        default_services=_default_services(),
        rollback_services=_default_services(),
        alembic_root=alembic_root,
        alembic_versions=versions,
        python_rollback_runtime_removal_current=_rollback_runtime_removal_summary(),
        output_ref="artifact.json",
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"][
        "rollback_profile_exposes_python_api_worker_scheduler"
    ] is False
    assert summary["service_contract"]["rollback_missing_python_runtime_services"] == [
        "blackbox-api",
        "blackbox-scheduler",
        "blackbox-worker",
    ]


def test_post_retirement_strategy_rejects_missing_rollback_runtime_removal_current(
    tmp_path,
):
    module = _load_module()
    alembic_root = tmp_path / "backend" / "alembic"
    versions = alembic_root / "versions"
    versions.mkdir(parents=True)
    (versions / "0001_initial.py").write_text("# migration history\n")

    summary = module.build_summary(
        default_services=_default_services(),
        rollback_services=_rollback_services(),
        alembic_root=alembic_root,
        alembic_versions=versions,
        output_ref=".omx/artifacts/post-retirement-strategy-current/summary.json",
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"][
        "python_rollback_runtime_removal_current_bound"
    ] is False
    assert summary["stop_line"][
        "python_rollback_runtime_removal_current_ready"
    ] is False


def test_post_retirement_strategy_rejects_unshaped_rollback_runtime_ref(tmp_path):
    module = _load_module()
    alembic_root = tmp_path / "backend" / "alembic"
    versions = alembic_root / "versions"
    versions.mkdir(parents=True)
    (versions / "0001_initial.py").write_text("# migration history\n")

    summary = module.build_summary(
        default_services=_default_services(),
        rollback_services=_rollback_services(),
        alembic_root=alembic_root,
        alembic_versions=versions,
        python_rollback_runtime_removal_current=_rollback_runtime_removal_summary(),
        python_rollback_runtime_removal_ref="docs/python-rollback-runtime.json",
        output_ref=".omx/artifacts/post-retirement-strategy-current/summary.json",
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"][
        "python_rollback_runtime_removal_ref_shape_ready"
    ] is False
    assert summary["checks"][
        "python_rollback_runtime_removal_current_bound"
    ] is False
