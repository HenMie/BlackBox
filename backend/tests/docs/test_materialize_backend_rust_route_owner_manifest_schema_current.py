from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "materialize_backend_rust_route_owner_manifest_schema_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_route_owner_manifest_schema_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _truth_summary(module):
    return module._build_truth_summary()


def test_route_owner_manifest_schema_current_materializes_schema_only_gate():
    module = _load_module()

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["summary_kind"] == "route_owner_manifest_schema_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["schema_evidence"]["ready"] is True
    assert summary["manifest_schema_review"]["ready"] is True
    assert summary["manifest_schema_review"]["verdict"] == "approved"
    assert "Schema-only review" in summary["manifest_schema_review"]["evidence_scope"]
    assert summary["stop_line"] == {
        "contract_schema_ready": True,
        "audit_commands_and_nginx_knobs_ready": True,
        "phase_gates_and_stop_lines_ready": True,
        "manifest_pointer_ready": True,
        "docs_index_ready": True,
        "g004_schema_gate_ready": True,
    }
    assert "It does not prove route-family owner transfer." in summary["non_claims"]
    assert "schema-only G004 proof" in summary["conclusion"]


def test_route_owner_manifest_schema_current_rejects_missing_contract_schema():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["contract_schema_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["contract_schema_ready"] is False
    assert summary["checks"]["g004_schema_gate_ready"] is False
    assert summary["schema_evidence"]["ready"] is False
    assert summary["manifest_schema_review"]["verdict"] == ""


def test_route_owner_manifest_schema_current_rejects_missing_phase_stop_lines():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["phase_gates_and_stop_lines_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["phase_gates_and_stop_lines_ready"] is False
    assert summary["checks"]["schema_dependency_chain_ready"] is False


def test_route_owner_manifest_schema_current_rejects_missing_docs_index():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["docs_index_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["docs_index_ready"] is False
    assert summary["checks"]["route_owner_schema_nonclaims_preserved"] is False
    assert summary["manifest_schema_review"]["ready"] is False
