from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_narrow_rollback_current.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_narrow_rollback_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _fixture_payload(module):
    return {
        "narrow_truth_summary": module._build_narrow_truth_summary(),
        "storage_artifact_blocker_summary": module._build_storage_artifact_blocker_summary(),
        "route_owner_manifest_schema_summary": module._build_route_owner_manifest_schema_summary(),
        "phase5_completion_summary": module._build_phase5_completion_summary(),
    }


def _summary(module, **overrides):
    payload = _fixture_payload(module)
    payload.update(overrides)
    return module.build_summary(**payload)


def test_narrow_rollback_current_materializes_current_evidence_only():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "narrow_rollback_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["switch_live_evidence"]["ready"] is True
    assert summary["chat_rollback_evidence"]["ready"] is True
    assert summary["token_rollback_evidence"]["ready"] is True
    assert summary["memory_writeback_rollback_evidence"]["ready"] is True
    assert summary["stop_line"] == {
        "narrow_rollback_truth_ready": True,
        "storage_artifact_blocker_truth_ready": True,
        "route_owner_manifest_schema_truth_ready": True,
        "phase5_completion_truth_ready": True,
        "broad_public_api_cutover_ready": True,
        "route_owner_rollback_signoff_approved": False,
        "storage_artifact_handoff_ready": False,
        "python_retirement_ready": False,
    }
    assert summary["checks"]["broad_public_api_cutover_current_ready"] is True
    assert "not broad public `/api` cutover" not in summary["non_claims"]
    assert "not public SSE route ownership transfer" in summary["non_claims"]
    assert "operator-exercisable switch/rollback drills" in summary["conclusion"]


def test_narrow_rollback_current_rejects_missing_switch_evidence():
    module = _load_module()
    payload = _fixture_payload(module)
    narrow = copy.deepcopy(payload["narrow_truth_summary"])
    narrow["stop_line"]["route_owner_switch_live_exercise_ready"] = False

    summary = _summary(module, narrow_truth_summary=narrow)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["switch_live_evidence_ready"] is False
    assert summary["switch_live_evidence"]["ready"] is False


def test_narrow_rollback_current_rejects_storage_blocker_drift():
    module = _load_module()
    payload = _fixture_payload(module)
    storage = copy.deepcopy(payload["storage_artifact_blocker_summary"])
    storage["stop_line"]["storage_artifact_blocker_truth_ready"] = False

    summary = _summary(module, storage_artifact_blocker_summary=storage)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["storage_artifact_blocker_truth_ready"] is False
    assert summary["checks"]["narrow_rollback_dependency_chain_ready"] is False


def test_narrow_rollback_current_rejects_schema_drift():
    module = _load_module()
    payload = _fixture_payload(module)
    schema = copy.deepcopy(payload["route_owner_manifest_schema_summary"])
    schema["stop_line"]["g004_schema_gate_ready"] = False

    summary = _summary(module, route_owner_manifest_schema_summary=schema)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["route_owner_manifest_schema_truth_ready"] is False
    assert summary["checks"]["narrow_rollback_dependency_chain_ready"] is False


def test_narrow_rollback_current_rejects_missing_broad_cutover_current_truth():
    module = _load_module()
    payload = _fixture_payload(module)
    phase5 = copy.deepcopy(payload["phase5_completion_summary"])
    phase5["readiness"]["broad_public_api_cutover_ready"] = False

    summary = _summary(module, phase5_completion_summary=phase5)

    assert summary["current_binding_ready"] is False
    assert summary["stop_line"]["broad_public_api_cutover_ready"] is False
    assert summary["checks"]["broad_public_api_cutover_current_ready"] is False
    assert summary["checks"]["narrow_rollback_dependency_chain_ready"] is False


def test_narrow_rollback_current_rejects_python_retirement_overclaim():
    module = _load_module()
    payload = _fixture_payload(module)
    phase5 = copy.deepcopy(payload["phase5_completion_summary"])
    phase5["readiness"]["python_retirement_ready"] = True

    summary = _summary(module, phase5_completion_summary=phase5)

    assert summary["current_binding_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True
    assert summary["checks"]["narrow_rollback_dependency_chain_ready"] is False
