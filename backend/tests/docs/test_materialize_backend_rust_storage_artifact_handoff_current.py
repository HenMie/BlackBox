from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "materialize_backend_rust_storage_artifact_handoff_current.py"
)
STORAGE_SPLIT_GATE_CURRENT = (
    REPO_ROOT
    / ".omx/artifacts/storage-split-after-cleanup-summary-bind-20260602/storage-artifact-split-gate-truth-summary.json"
)
STORAGE_HANDOFF_MATRIX_CURRENT = (
    REPO_ROOT
    / ".omx/artifacts/storage-artifact-handoff-matrix-current-restore-prereqs/storage-artifact-handoff-matrix-truth-summary.json"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_storage_artifact_handoff_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _fixture_payload(module):
    return {
        "split_gate_summary": module._read_json(STORAGE_SPLIT_GATE_CURRENT),
        "handoff_matrix_summary": module._read_json(STORAGE_HANDOFF_MATRIX_CURRENT),
        "source_refs": {
            "storage_split_gate_current": ".omx/artifacts/storage-split-after-cleanup-summary-bind-20260602/storage-artifact-split-gate-truth-summary.json",
            "storage_handoff_matrix_current": ".omx/artifacts/storage-artifact-handoff-matrix-current-restore-prereqs/storage-artifact-handoff-matrix-truth-summary.json",
        },
    }


def _summary(module, **overrides):
    payload = _fixture_payload(module)
    payload.update(overrides)
    return module.build_summary(**payload)


def test_storage_artifact_handoff_current_materializes_blocked_binding_only():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "storage_artifact_handoff_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["stop_line"] == {
        "storage_artifact_handoff_ready": False,
        "cleanup_handoff_evidence_summary_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "storage_approval_verdict_ready": False,
        "rollback_discoverability_ready": False,
    }
    assert summary["approval_ref"] == ""
    assert summary["manifest_ref"] == ""
    assert set(summary["domains"]) == set(module.EXPECTED_DOMAINS)
    assert all(domain["handoff_ready"] is False for domain in summary["domains"].values())
    assert all(domain["evidence_ref"] == "" for domain in summary["domains"].values())
    assert "It does not prove broad public /api cutover." in summary["non_claims"]
    assert "It does not prove Python retirement." in summary["non_claims"]
    assert "not a handoff authorization" in summary["conclusion"]


def test_storage_artifact_handoff_current_rejects_split_gate_handoff_overclaim():
    module = _load_module()
    payload = _fixture_payload(module)
    split_gate = copy.deepcopy(payload["split_gate_summary"])
    split_gate["stop_line"]["storage_artifact_handoff_ready"] = True

    summary = _summary(module, split_gate_summary=split_gate)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["split_gate_handoff_still_blocked"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False


def test_storage_artifact_handoff_current_rejects_domain_handoff_overclaim():
    module = _load_module()
    payload = _fixture_payload(module)
    split_gate = copy.deepcopy(payload["split_gate_summary"])
    split_gate["split_gates"]["backup_artifact"]["handoff_ready"] = True

    summary = _summary(module, split_gate_summary=split_gate)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["all_split_domains_still_below_handoff"] is False
    assert summary["domains"]["backup_artifact"]["handoff_ready"] is False


def test_storage_artifact_handoff_current_rejects_missing_restore_partial_binding():
    module = _load_module()
    payload = _fixture_payload(module)
    matrix = copy.deepcopy(payload["handoff_matrix_summary"])
    matrix["restore_artifact_partial_prerequisites"][
        "restore_artifact_partial_prerequisites_ready"
    ] = False

    summary = _summary(module, handoff_matrix_summary=matrix)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["restore_partial_prerequisites_bound_below_handoff"] is False
