from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "materialize_backend_rust_approval_review_closure_current.py"
)
AUTHORIZATION_REF = ".omx/artifacts/storage-handoff-human-authorization-current/summary.json"
STORAGE_ARTIFACT_HANDOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-artifact-handoff-current/summary.json"
)
PHASE5_COMPLETION_CURRENT = (
    REPO_ROOT / ".omx/artifacts/phase5-completion-current/summary.json"
)
PYTHON_RETIREMENT_CURRENT = (
    REPO_ROOT / ".omx/artifacts/python-retirement-current/summary.json"
)
STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-dependency-blockers-current/summary.json"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_approval_review_closure_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _fixture_payload(module):
    return {
        "truth_summary": module._build_truth_summary(),
        "storage_artifact_handoff_current_summary": module._read_json_if_exists(
            STORAGE_ARTIFACT_HANDOFF_CURRENT
        ),
        "phase5_completion_current_summary": module._read_json_if_exists(
            PHASE5_COMPLETION_CURRENT
        ),
        "python_retirement_current_summary": module._read_json_if_exists(
            PYTHON_RETIREMENT_CURRENT
        ),
        "storage_handoff_dependency_blockers_current_summary": (
            module._read_json_if_exists(STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT)
        ),
        "source_refs": {
            "storage_artifact_handoff_current": ".omx/artifacts/storage-artifact-handoff-current/summary.json",
            "phase5_completion_current": ".omx/artifacts/phase5-completion-current/summary.json",
            "python_retirement_current": ".omx/artifacts/python-retirement-current/summary.json",
            "storage_handoff_dependency_blockers_current": ".omx/artifacts/storage-handoff-dependency-blockers-current/summary.json",
        },
    }


def _summary(module, **overrides):
    payload = _fixture_payload(module)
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


def test_approval_review_closure_current_materializes_authorized_closeout():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "approval_review_closure_current"
    _assert_authorized_closeout(module, summary)
    assert summary["approval_review_closure_signoff"] == {
        "ready": True,
        "approver": "operator-ledger-authorization",
        "verdict": "approved",
        "evidence_ref": AUTHORIZATION_REF,
        "sample_verdict_used": False,
    }
    assert summary["stop_line"] == {
        "phase_a_signoff_current_ready": True,
        "route_owner_approval_current_ready": True,
        "storage_approval_current_ready": True,
        "shadow_review_current_ready": True,
        "approved_closure_signoff_ready": True,
        "approval_review_closure_ready": True,
        "runtime_scheduler_handoff_ready": True,
        "storage_artifact_handoff_ready": True,
        "phase5_completion_ready": True,
        "python_retirement_ready": True,
    }
    assert summary["checks"]["approval_review_dependency_chain_ready"] is True
    assert summary["checks"]["current_source_refs_are_artifact_summaries"] is True
    assert summary["checks"]["current_source_refs_are_canonical_current_artifacts"] is True
    assert summary["checks"]["current_blocker_chain_ready"] is True
    assert summary["checks"]["approved_closure_signoff_still_pending"] is False
    assert summary["approval_review_closure_candidate_packet"]["candidate_packet_accepted"] is True
    assert summary["approval_review_closure_candidate_packet"]["accepted_authorization_ref"] == AUTHORIZATION_REF
    assert "Approval/review closure is accepted" in summary["conclusion"]
    assert "rollback-profile Python removal" in summary["conclusion"]


def test_approval_review_closure_current_rejects_unshaped_source_ref():
    module = _load_module()
    payload = _fixture_payload(module)
    source_refs = dict(payload["source_refs"])
    source_refs["storage_artifact_handoff_current"] = (
        "docs/backend-rust/storage-artifact-handoff-current.md"
    )

    summary = _summary(module, source_refs=source_refs)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["current_source_refs_are_artifact_summaries"] is False
    assert summary["checks"]["current_source_refs_are_canonical_current_artifacts"] is False
    assert summary["stop_line"]["approval_review_closure_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert "authorized_closeout" not in summary


def test_approval_review_closure_current_rejects_tampered_embedded_authorization():
    module = _load_module()
    payload = _fixture_payload(module)
    storage = copy.deepcopy(payload["storage_artifact_handoff_current_summary"])
    storage["storage_handoff_human_authorization_current"]["sample_verdict_used"] = True

    summary = _summary(module, storage_artifact_handoff_current_summary=storage)

    assert summary["current_binding_ready"] is False
    assert summary["checks"].get("storage_handoff_human_authorization_current_bound") is not True
    assert summary["stop_line"]["approval_review_closure_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False


def test_approval_review_closure_current_rejects_tampered_authorization_ref():
    module = _load_module()
    payload = _fixture_payload(module)
    phase5 = copy.deepcopy(payload["phase5_completion_current_summary"])
    phase5["authorized_closeout"]["authorization_ref"] = (
        ".omx/artifacts/not-the-current-authorization/summary.json"
    )

    summary = _summary(module, phase5_completion_current_summary=phase5)

    assert summary["current_binding_ready"] is False
    assert summary["checks"].get("authorized_closeout_bound") is not True
    assert summary["stop_line"]["approval_review_closure_ready"] is False
    assert summary["stop_line"]["phase5_completion_ready"] is False
