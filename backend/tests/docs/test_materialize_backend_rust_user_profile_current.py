from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_user_profile_current.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_user_profile_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _truth_summary(module):
    return module._build_truth_summary()


def test_user_profile_current_materializes_rust_owned_without_python_rollback():
    module = _load_module()

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["summary_kind"] == "user_profile_retirement_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["user_profile_route_family"]["ready"] is True
    assert summary["python_rollback_removed"]["ready"] is True
    assert summary["user_profile_review_signoff"]["ready"] is True
    assert summary["stop_line"] == {
        "user_profile_retirement_ready": True,
        "user_profile_route_family_owner_transfer_ready": True,
        "user_profile_python_rollback_removed_ready": True,
        "user_profile_review_signoff_ready": True,
    }
    assert "It does not prove broad public /api cutover." in summary["non_claims"]
    assert "It does not prove non-user-profile Python router retirement." in summary["non_claims"]
    assert "It does not prove Python retirement." in summary["non_claims"]
    assert "no longer mounts user_profiles.router" in summary["conclusion"]


def test_user_profile_current_rejects_missing_contract_truth():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["user_profile_contract_truth_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["user_profile_contract_truth_ready"] is False
    assert summary["checks"]["user_profile_dependency_chain_ready"] is False


def test_user_profile_current_rejects_missing_route_boundary():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["route_family_boundary_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["route_family_boundary_ready"] is False
    assert summary["checks"]["user_profile_route_family_owner_transfer_ready"] is False
    assert summary["user_profile_route_family"]["ready"] is False


def test_user_profile_current_rejects_mounted_python_rollback_target():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["python_user_profile_reference_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["python_user_profile_reference_ready"] is False
    assert summary["checks"]["user_profile_python_rollback_removed_ready"] is False
    assert summary["python_rollback_removed"]["ready"] is False


def test_user_profile_current_rejects_missing_truth_nonclaims():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["non_claims"] = ["It does not prove broad public /api cutover."]

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["user_profile_retirement_nonclaims_preserved"] is False
