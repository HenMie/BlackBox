from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "materialize_backend_rust_full_replacement_current_plan_current.py"
)
def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_full_replacement_current_plan_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _fixture_payload(module):
    return module._build_payload(
        {
            "current_plan_truth": module.CURRENT_PLAN_TRUTH,
            "public_route_family_matrix": module.PUBLIC_ROUTE_FAMILY_MATRIX,
            "route_owner_schema": module.ROUTE_OWNER_SCHEMA,
            "storage_artifact_blocker": module.STORAGE_ARTIFACT_BLOCKER,
            "broad_api_readiness": module.BROAD_API_READINESS,
            "phase5_completion": module.PHASE5_COMPLETION,
        }
    )


def _summary(module, **overrides):
    payload = _fixture_payload(module)
    payload.update(overrides)
    return module.build_summary(**payload)


def test_full_replacement_current_plan_current_materializes_bounded_evidence_only():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "full_replacement_current_plan_current"
    assert summary["phase0_truth_freeze_evidence"]["ready"] is True
    assert summary["runtime_storage_route_prep_evidence"]["ready"] is True
    assert summary["broad_api_stop_line_evidence"]["ready"] is True
    assert summary["python_retirement_stop_line_evidence"]["ready"] is True
    assert all(summary["checks"]["current_plan_truth"].values())
    assert all(summary["checks"]["public_route_family_matrix"].values())
    assert all(summary["checks"]["storage_artifact_blocker"].values())
    assert all(summary["checks"]["broad_api_readiness"].values())
    assert all(summary["checks"]["phase5_completion"].values())
    assert summary["stop_line"] == {
        "full_replacement_current_plan_truth_ready": True,
        "public_route_family_matrix_truth_ready": True,
        "route_owner_manifest_schema_truth_ready": True,
        "storage_artifact_blocker_truth_ready": True,
        "phase5_completion_truth_ready": True,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
    }
    assert "not broad public `/api` cutover" in summary["non_claims"]
    assert "not Python retirement" in summary["non_claims"]
    assert "broad /api cutover" in summary["conclusion"]
    assert "remain non-claims" in summary["conclusion"]


def test_full_replacement_current_plan_current_rejects_broad_api_stopline_overclaim():
    module = _load_module()
    payload = _fixture_payload(module)
    broad_api = copy.deepcopy(payload["broad_api_readiness"])
    broad_api["stop_line"]["broad_api_cutover_ready"] = True

    summary = _summary(module, broad_api_readiness=broad_api)

    assert summary["broad_api_stop_line_evidence"]["ready"] is False
    assert summary["checks"]["broad_api_readiness"][
        "broad_api_cutover_ready_false"
    ] is False
    assert summary["python_retirement_stop_line_evidence"]["ready"] is True


def test_full_replacement_current_plan_current_rejects_python_retirement_overclaim():
    module = _load_module()
    payload = _fixture_payload(module)
    phase5 = copy.deepcopy(payload["phase5_completion"])
    phase5["readiness"]["python_retirement_ready"] = True

    summary = _summary(module, phase5_completion=phase5)

    assert summary["python_retirement_stop_line_evidence"]["ready"] is False
    assert summary["checks"]["phase5_completion"]["python_retirement_still_false"] is False
    assert summary["broad_api_stop_line_evidence"]["ready"] is True


def test_full_replacement_current_plan_current_rejects_route_family_cutover_claim():
    module = _load_module()
    payload = _fixture_payload(module)
    route_family = copy.deepcopy(payload["public_route_family_matrix"])
    route_family.setdefault("row_summary", {})["cutover_ready_true_rows"] = [
        "/api/v1/example"
    ]

    summary = _summary(module, public_route_family_matrix=route_family)

    assert summary["runtime_storage_route_prep_evidence"]["ready"] is False
    assert summary["checks"]["public_route_family_matrix"][
        "route_family_cutover_rows_still_empty_or_absent"
    ] is False
