from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_production_verification_current.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_production_verification_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _production_profile():
    return {
        "summary_kind": "rust_only_production_profile_current",
        "current_binding_ready": True,
        "rust_only_production_profile_current_ready": True,
        "checks": {
            "python_rollback_context_preserved": True,
        },
        "stop_line": {
            "rust_only_production_profile_ready": True,
            "no_python_production_runtime_refs": True,
            "production_path_grep_ready": True,
            "python_retirement_ready": False,
        },
        "blocking_matches": [],
    }


def _post_retirement_strategy():
    return {
        "summary_kind": "post_retirement_strategy_current",
        "current_binding_ready": True,
        "checks": {
            "default_compose_excludes_python_api_worker_scheduler": True,
            "rollback_profile_exposes_python_api_worker_scheduler": True,
            "alembic_migration_history_retained": True,
            "python_rollback_runtime_removal_current_bound": True,
            "python_rollback_runtime_removal_ref_shape_ready": True,
            "output_ref_shape_ready": True,
        },
        "source_refs": {
            "output": ".omx/artifacts/post-retirement-strategy-current/summary.json",
            "python_rollback_runtime_removal_current": ".omx/artifacts/python-rollback-runtime-removal-current/summary.json",
        },
        "stop_line": {
            "post_retirement_strategy_current_ready": True,
            "python_rollback_runtime_removal_current_ready": True,
            "rollback_profile_removal_approved": False,
            "migration_history_removal_approved": False,
            "post_retirement_rollback_ready": False,
            "migration_strategy_ready": False,
        },
    }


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


def test_rust_only_production_verification_current_ready_but_not_retired():
    module = _load_module()

    summary = module.build_summary(
        production_profile_current=_production_profile(),
        post_retirement_strategy_current=_post_retirement_strategy(),
        python_rollback_runtime_removal_current=_rollback_runtime_removal_summary(),
        default_services=_default_services(),
        rollback_services=_rollback_services(),
        output_ref=".omx/artifacts/rust-only-production-verification-current/summary.json",
    )

    assert summary["summary_kind"] == "rust_only_production_verification_current"
    assert summary["current_binding_ready"] is True
    assert summary["checks"] == {
        "production_profile_current_bound": True,
        "post_retirement_strategy_current_bound": True,
        "post_retirement_strategy_ref_shape_ready": True,
        "python_rollback_runtime_removal_current_bound": True,
        "python_rollback_runtime_removal_ref_shape_ready": True,
        "default_compose_excludes_python_api_worker_scheduler": True,
        "default_compose_has_rust_runtime_services": True,
        "rollback_profile_exposes_python_api_worker_scheduler": True,
        "verification_command_contract_ready": True,
        "python_retirement_nonclaims_preserved": True,
        "current_binding_ready": True,
    }
    assert summary["service_contract"]["default_python_runtime_blockers"] == []
    assert summary["service_contract"]["rollback_missing_python_runtime_services"] == []
    assert all(row["represented"] is True for row in summary["verification_commands"])
    assert summary["stop_line"] == {
        "rust_only_production_verification_ready": True,
        "post_retirement_strategy_current_ready": True,
        "python_rollback_runtime_removal_current_ready": True,
        "storage_artifact_handoff_ready": False,
        "approval_review_closure_ready": False,
        "rollback_profile_removal_approved": False,
        "migration_history_removal_approved": False,
        "post_retirement_rollback_ready": False,
        "migration_strategy_ready": False,
        "phase5_completion_ready": False,
        "python_retirement_ready": False,
    }
    assert "It does not prove completed Python retirement." in summary["non_claims"]
    assert "default compose excludes Python API/worker/scheduler" in summary[
        "conclusion"
    ]


def test_rust_only_production_verification_rejects_default_python_runtime():
    module = _load_module()

    summary = module.build_summary(
        production_profile_current=_production_profile(),
        post_retirement_strategy_current=_post_retirement_strategy(),
        python_rollback_runtime_removal_current=_rollback_runtime_removal_summary(),
        default_services=[*_default_services(), "blackbox-api"],
        rollback_services=_rollback_services(),
        output_ref="artifact.json",
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"][
        "default_compose_excludes_python_api_worker_scheduler"
    ] is False
    assert summary["service_contract"]["default_python_runtime_blockers"] == [
        "blackbox-api"
    ]
    assert summary["stop_line"]["rust_only_production_verification_ready"] is False


def test_rust_only_production_verification_rejects_missing_rollback_profile():
    module = _load_module()

    summary = module.build_summary(
        production_profile_current=_production_profile(),
        post_retirement_strategy_current=_post_retirement_strategy(),
        python_rollback_runtime_removal_current=_rollback_runtime_removal_summary(),
        default_services=_default_services(),
        rollback_services=_default_services(),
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


def test_rust_only_production_verification_rejects_unclean_profile():
    module = _load_module()
    profile = copy.deepcopy(_production_profile())
    profile["blocking_matches"] = [{"path": "Dockerfile", "line": 1}]

    summary = module.build_summary(
        production_profile_current=profile,
        post_retirement_strategy_current=_post_retirement_strategy(),
        python_rollback_runtime_removal_current=_rollback_runtime_removal_summary(),
        default_services=_default_services(),
        rollback_services=_rollback_services(),
        output_ref="artifact.json",
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["production_profile_current_bound"] is False


def test_rust_only_production_verification_rejects_missing_post_retirement_strategy():
    module = _load_module()

    summary = module.build_summary(
        production_profile_current=_production_profile(),
        python_rollback_runtime_removal_current=_rollback_runtime_removal_summary(),
        default_services=_default_services(),
        rollback_services=_rollback_services(),
        output_ref="artifact.json",
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["post_retirement_strategy_current_bound"] is False
    assert summary["stop_line"]["post_retirement_strategy_current_ready"] is False


def test_rust_only_production_verification_rejects_unshaped_post_retirement_strategy_ref():
    module = _load_module()

    summary = module.build_summary(
        production_profile_current=_production_profile(),
        post_retirement_strategy_current=_post_retirement_strategy(),
        python_rollback_runtime_removal_current=_rollback_runtime_removal_summary(),
        post_retirement_strategy_ref="docs/post-retirement-strategy-current.json",
        default_services=_default_services(),
        rollback_services=_rollback_services(),
        output_ref=".omx/artifacts/rust-only-production-verification-current/summary.json",
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["post_retirement_strategy_ref_shape_ready"] is False
    assert summary["checks"]["post_retirement_strategy_current_bound"] is False
    assert summary["stop_line"]["post_retirement_strategy_current_ready"] is False


def test_rust_only_production_verification_rejects_unshaped_strategy_output_ref():
    module = _load_module()
    post_retirement = copy.deepcopy(_post_retirement_strategy())
    post_retirement["source_refs"]["output"] = "artifact.json"
    post_retirement["checks"]["output_ref_shape_ready"] = False

    summary = module.build_summary(
        production_profile_current=_production_profile(),
        post_retirement_strategy_current=post_retirement,
        python_rollback_runtime_removal_current=_rollback_runtime_removal_summary(),
        default_services=_default_services(),
        rollback_services=_rollback_services(),
        output_ref=".omx/artifacts/rust-only-production-verification-current/summary.json",
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["post_retirement_strategy_ref_shape_ready"] is True
    assert summary["checks"]["post_retirement_strategy_current_bound"] is False
    assert summary["stop_line"]["post_retirement_strategy_current_ready"] is False


def test_rust_only_production_verification_rejects_missing_rollback_runtime_removal_current():
    module = _load_module()

    summary = module.build_summary(
        production_profile_current=_production_profile(),
        post_retirement_strategy_current=_post_retirement_strategy(),
        default_services=_default_services(),
        rollback_services=_rollback_services(),
        output_ref=".omx/artifacts/rust-only-production-verification-current/summary.json",
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"][
        "python_rollback_runtime_removal_current_bound"
    ] is False
    assert summary["stop_line"][
        "python_rollback_runtime_removal_current_ready"
    ] is False


def test_rust_only_production_verification_rejects_unshaped_rollback_runtime_ref():
    module = _load_module()

    summary = module.build_summary(
        production_profile_current=_production_profile(),
        post_retirement_strategy_current=_post_retirement_strategy(),
        python_rollback_runtime_removal_current=_rollback_runtime_removal_summary(),
        python_rollback_runtime_removal_ref="docs/python-rollback-runtime.json",
        default_services=_default_services(),
        rollback_services=_rollback_services(),
        output_ref=".omx/artifacts/rust-only-production-verification-current/summary.json",
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"][
        "python_rollback_runtime_removal_ref_shape_ready"
    ] is False
    assert summary["checks"][
        "python_rollback_runtime_removal_current_bound"
    ] is False
