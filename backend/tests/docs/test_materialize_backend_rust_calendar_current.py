from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_calendar_current.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_calendar_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _summaries(module):
    return {
        "calendar_truth_summary": module._build_calendar_truth_summary(),
        "public_route_family_matrix_summary": (
            module._build_public_route_family_matrix_summary()
        ),
        "route_owner_manifest_schema_summary": module._build_route_owner_schema_summary(),
    }


def test_calendar_current_materializes_rollback_scoped_regex_exceptions_only():
    module = _load_module()

    summary = module.build_summary(**_summaries(module))

    assert summary["summary_kind"] == "calendar_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["calendar_month_read_boundary"]["ready"] is True
    assert summary["anniversary_write_boundary"]["ready"] is True
    assert summary["approval_boundary"]["ready"] is True
    assert summary["source_refs"]["backend_main"] == "backend/app/main.py"
    assert summary["truth_summary_checks"]["python_calendar_router"][
        "python_calendar_router_not_mounted"
    ] is True
    assert summary["stop_line"] == {
        "calendar_contract_prep_truth_ready": True,
        "public_route_family_matrix_truth_ready": True,
        "route_owner_manifest_schema_truth_ready": True,
        "broad_api_default_unchanged": True,
        "route_owner_shadow_review_pending": True,
    }
    assert "not full production /api/v1/calendar route-family ownership" in summary[
        "non_claims"
    ]
    assert "not MediaAsset storage/artifact ownership transfer" in summary["non_claims"]
    assert "rollback-scoped regex exceptions" in summary["conclusion"]


def test_calendar_current_rejects_missing_calendar_truth():
    module = _load_module()
    payload = _summaries(module)
    payload["calendar_truth_summary"] = copy.deepcopy(payload["calendar_truth_summary"])
    payload["calendar_truth_summary"]["stop_line"][
        "calendar_contract_prep_truth_ready"
    ] = False

    summary = module.build_summary(**payload)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["calendar_contract_prep_truth_ready"] is False
    assert summary["checks"]["calendar_dependency_chain_ready"] is False
    assert summary["checks"]["calendar_nonclaims_preserved"] is False


def test_calendar_current_rejects_missing_public_route_matrix_truth():
    module = _load_module()
    payload = _summaries(module)
    payload["public_route_family_matrix_summary"] = copy.deepcopy(
        payload["public_route_family_matrix_summary"]
    )
    payload["public_route_family_matrix_summary"]["stop_line"][
        "public_route_family_matrix_truth_ready"
    ] = False

    summary = module.build_summary(**payload)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["public_route_family_matrix_truth_ready"] is False
    assert summary["checks"]["broad_api_default_unchanged"] is False
    assert summary["checks"]["calendar_dependency_chain_ready"] is False


def test_calendar_current_rejects_missing_route_owner_schema_truth():
    module = _load_module()
    payload = _summaries(module)
    payload["route_owner_manifest_schema_summary"] = copy.deepcopy(
        payload["route_owner_manifest_schema_summary"]
    )
    payload["route_owner_manifest_schema_summary"]["stop_line"][
        "route_owner_manifest_schema_truth_ready"
    ] = False

    summary = module.build_summary(**payload)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["route_owner_manifest_schema_truth_ready"] is False
    assert summary["checks"]["approval_boundary_current_ready"] is False
    assert summary["checks"]["route_owner_shadow_review_pending"] is False
    assert summary["approval_boundary"]["ready"] is False


def test_calendar_current_rejects_missing_route_boundary():
    module = _load_module()
    payload = _summaries(module)
    payload["calendar_truth_summary"] = copy.deepcopy(payload["calendar_truth_summary"])
    payload["calendar_truth_summary"]["stop_line"][
        "route_family_matrix_boundary_ready"
    ] = False

    summary = module.build_summary(**payload)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["route_family_matrix_boundary_ready"] is False
    assert summary["checks"]["calendar_month_read_current_ready"] is False
    assert summary["checks"]["anniversary_write_current_ready"] is False
    assert summary["calendar_month_read_boundary"]["ready"] is False
    assert summary["anniversary_write_boundary"]["ready"] is False
