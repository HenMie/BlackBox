from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_long_tail_crud_current.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_long_tail_crud_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _fixture_payload(module):
    return {
        "long_tail_truth_summary": module._build_long_tail_truth_summary(),
        "public_route_family_matrix_summary": module._build_public_route_family_matrix_summary(),
        "route_owner_manifest_schema_summary": module._build_route_owner_manifest_schema_summary(),
        "phase5_completion_summary": module._build_phase5_completion_summary(),
        "error_report_current_summary": module._build_error_report_current_summary(),
    }


def _summary(module, **overrides):
    payload = _fixture_payload(module)
    payload.update(overrides)
    return module.build_summary(**payload)


def test_long_tail_crud_current_materializes_route_family_retirement_only():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "long_tail_crud_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["long_tail_route_family_retirement"]["ready"] is True
    assert summary["exact_error_report_route_family"]["ready"] is True
    assert summary["cleanup_runtime_boundary"]["ready"] is True
    assert summary["stop_line"] == {
        "long_tail_crud_owner_truth_ready": True,
        "public_route_family_matrix_truth_ready": True,
        "route_owner_manifest_schema_truth_ready": True,
        "phase5_completion_truth_ready": True,
        "broad_api_default_unchanged": True,
    }
    assert (
        "It does not prove cron/TaskIQ diary or moments runtime handoff."
        in summary["non_claims"]
    )
    assert "no mounted Python rollback targets" in summary["conclusion"]


def test_long_tail_crud_current_rejects_missing_route_family_retirement():
    module = _load_module()
    payload = _fixture_payload(module)
    long_tail = copy.deepcopy(payload["long_tail_truth_summary"])
    long_tail["stop_line"]["long_tail_crud_owner_truth_ready"] = False

    summary = _summary(module, long_tail_truth_summary=long_tail)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["long_tail_route_family_retirement_ready"] is False
    assert summary["long_tail_route_family_retirement"]["ready"] is False


def test_long_tail_crud_current_rejects_missing_route_matrix_dependency():
    module = _load_module()
    payload = _fixture_payload(module)
    matrix = copy.deepcopy(payload["public_route_family_matrix_summary"])
    matrix["stop_line"]["public_route_family_matrix_truth_ready"] = False

    summary = _summary(module, public_route_family_matrix_summary=matrix)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["public_route_family_matrix_truth_ready"] is False
    assert summary["checks"]["long_tail_crud_dependency_chain_ready"] is False


def test_long_tail_crud_current_rejects_route_owner_schema_drift():
    module = _load_module()
    payload = _fixture_payload(module)
    schema = copy.deepcopy(payload["route_owner_manifest_schema_summary"])
    schema["stop_line"]["g004_schema_gate_ready"] = False

    summary = _summary(module, route_owner_manifest_schema_summary=schema)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["route_owner_manifest_schema_truth_ready"] is False
    assert summary["checks"]["long_tail_crud_dependency_chain_ready"] is False


def test_long_tail_crud_current_rejects_missing_exact_error_report_exception():
    module = _load_module()
    payload = _fixture_payload(module)
    error_report = copy.deepcopy(payload["error_report_current_summary"])
    error_report["current_binding_ready"] = False

    summary = _summary(module, error_report_current_summary=error_report)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["exact_error_report_route_family_ready"] is False
    assert summary["exact_error_report_route_family"]["ready"] is False


def test_long_tail_crud_current_rejects_phase5_truth_drift():
    module = _load_module()
    payload = _fixture_payload(module)
    phase5 = copy.deepcopy(payload["phase5_completion_summary"])
    phase5["stop_line"]["phase5_completion_truth_ready"] = False

    summary = _summary(module, phase5_completion_summary=phase5)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["phase5_completion_truth_ready"] is False
    assert summary["checks"]["long_tail_crud_dependency_chain_ready"] is False
