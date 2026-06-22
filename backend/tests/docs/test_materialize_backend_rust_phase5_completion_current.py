from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_phase5_completion_current.py"
AUTHORIZATION_REF = ".omx/artifacts/storage-handoff-human-authorization-current/summary.json"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_phase5_completion_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _summary(module, **overrides):
    payload = {
        "runtime_scheduler_current": module._read_json_if_exists(
            module.RUNTIME_SCHEDULER_HANDOFF_CURRENT
        ),
        "storage_artifact_current": module._read_json_if_exists(
            module.STORAGE_ARTIFACT_HANDOFF_CURRENT
        ),
        "approval_review_current": module._read_json_if_exists(
            module.APPROVAL_REVIEW_CLOSURE_CURRENT
        ),
        "storage_artifact_blocker_summary": module._read_json_if_exists(
            module.STORAGE_ARTIFACT_BLOCKER_CURRENT
        ),
        "restore_external_storage_signoff_current_summary": module._read_json_if_exists(
            module.RESTORE_EXTERNAL_STORAGE_SIGNOFF_CURRENT
        ),
        "restore_manifest_storage_flip_current_summary": module._read_json_if_exists(
            module.RESTORE_MANIFEST_STORAGE_FLIP_CURRENT
        ),
        "storage_approval_current_summary": module._read_json_if_exists(
            module.STORAGE_APPROVAL_CURRENT
        ),
        "cleanup_handoff_current_summary": module._read_json_if_exists(
            module.CLEANUP_HANDOFF_CURRENT
        ),
        "storage_handoff_dependency_blockers_current_summary": module._read_json_if_exists(
            module.STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT
        ),
        "storage_handoff_approval_request_current_summary": module._read_json_if_exists(
            module.STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT
        ),
        "rust_only_production_verification_current": module._read_json_if_exists(
            module.RUST_ONLY_PRODUCTION_VERIFICATION_CURRENT
        ),
        "python_retirement_current_summary": module._read_json_if_exists(
            module.PYTHON_RETIREMENT_CURRENT
        ),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def _assert_authorized_closeout(module, summary):
    assert summary["current_binding_ready"] is True
    assert summary["checks"]["storage_handoff_human_authorization_current_bound"] is True
    assert summary["checks"]["authorized_closeout_bound"] is True
    assert summary["checks"]["no_sample_verdict_used"] is True
    assert summary["authorized_by"] == AUTHORIZATION_REF
    assert summary["authorized_closeout"] == {
        "ready": True,
        "authorization_ref": AUTHORIZATION_REF,
        "sample_verdict_used": False,
        "post_retirement_rollback_ready": False,
        "migration_strategy_ready": False,
    }
    authorization = summary["storage_handoff_human_authorization_current"]
    assert authorization["storage_handoff_human_authorization_ready"] is True
    assert authorization["sample_verdict_used"] is False
    assert authorization["post_retirement_rollback_ready"] is False
    assert authorization["migration_strategy_ready"] is False
    for gate in module.REQUIRED_AUTHORIZATION_GATES:
        assert authorization[gate] is True


def test_phase5_completion_current_materializes_authorized_closeout():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "phase5_completion_current"
    _assert_authorized_closeout(module, summary)
    assert summary["phase5_completion_current_ready"] is True
    assert summary["phase5_completion_ready"] is True
    assert summary["all_completion_domains_ready"] is True
    assert summary["completion_dependency_chain_ready"] is True
    assert summary["blocked_by"] == []
    assert summary["stop_line"] == {
        "phase5_completion_ready": True,
        "broad_public_api_cutover_ready": True,
        "remaining_python_router_retirement_ready": True,
        "runtime_scheduler_handoff_ready": True,
        "storage_artifact_handoff_ready": True,
        "approval_review_closure_ready": True,
        "python_retirement_ready": True,
        "rust_only_production_verification_ready": True,
    }
    assert summary["checks"]["runtime_scheduler_handoff_current_bound"] is True
    assert summary["checks"]["storage_artifact_handoff_current_bound"] is True
    assert summary["checks"]["approval_review_closure_current_bound"] is True
    assert summary["checks"]["rust_only_production_verification_current_bound"] is True
    assert summary["checks"]["production_python_retirement_current_bound"] is True
    assert summary["checks"]["storage_artifact_handoff_still_blocked"] is False
    assert summary["checks"]["approval_review_closure_still_blocked"] is False
    assert summary["checks"]["runtime_scheduler_handoff_still_blocked"] is False
    assert summary["checks"]["rust_only_production_verification_still_blocked"] is False
    assert all(row["ready"] is True for row in summary["completion_domains"].values())
    assert summary["python_retirement"]["ready"] is True
    assert "Phase 5 completion is accepted" in summary["conclusion"]
    assert "Rollback-profile Python removal" in summary["conclusion"]


def test_phase5_completion_current_rejects_tampered_storage_authorization():
    module = _load_module()
    storage = copy.deepcopy(module._read_json_if_exists(module.STORAGE_ARTIFACT_HANDOFF_CURRENT))
    storage["storage_handoff_human_authorization_current"]["sample_verdict_used"] = True

    summary = _summary(module, storage_artifact_current=storage)

    assert summary["current_binding_ready"] is False
    assert summary["checks"].get("storage_handoff_human_authorization_current_bound") is not True
    assert summary["stop_line"]["phase5_completion_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False


def test_phase5_completion_current_rejects_tampered_approval_authorization_ref():
    module = _load_module()
    approval = copy.deepcopy(module._read_json_if_exists(module.APPROVAL_REVIEW_CLOSURE_CURRENT))
    approval["authorized_closeout"]["authorization_ref"] = (
        ".omx/artifacts/not-the-current-authorization/summary.json"
    )

    summary = _summary(module, approval_review_current=approval)

    assert summary["current_binding_ready"] is False
    assert summary["checks"].get("authorized_closeout_bound") is not True
    assert summary["stop_line"]["phase5_completion_ready"] is False
    assert summary["stop_line"]["approval_review_closure_ready"] is False


def test_phase5_completion_current_rejects_tampered_python_retirement_source():
    module = _load_module()
    retirement = copy.deepcopy(module._read_json_if_exists(module.PYTHON_RETIREMENT_CURRENT))
    retirement["authorized_closeout"]["migration_strategy_ready"] = True

    summary = _summary(module, python_retirement_current_summary=retirement)

    assert summary["current_binding_ready"] is False
    assert summary["checks"].get("authorized_closeout_bound") is not True
    assert summary["stop_line"]["phase5_completion_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True
