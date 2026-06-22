from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_token_usage_ledger_current.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_token_usage_ledger_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _truth_summary(module):
    return module._build_truth_summary()


def test_token_usage_ledger_current_materializes_rust_chat_linked_write_truth():
    module = _load_module()

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["summary_kind"] == "token_usage_ledger_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["token_usage_route_family"]["ready"] is True
    assert summary["token_usage_route_family"]["traffic_owner"] == "rust public conversation/chat-import route-family"
    assert summary["token_usage_route_family"]["db_write_owner"] == "rust"
    assert summary["token_usage_route_family"]["rollback_target"] == "n/a"
    assert summary["chat_linked_write"]["ready"] is True
    assert "candidate_write.generate_text" in summary["chat_linked_write"]["scope"]
    assert summary["stop_line"] == {
        "broad_public_api_cutover_ready": False,
        "storage_artifact_handoff_ready": False,
        "runtime_scheduler_handoff_ready": False,
        "approval_review_closure_ready": False,
        "phase5_decommission_ready": False,
        "python_retirement_ready": False,
    }
    assert "It does not prove completed Python retirement." in summary["non_claims"]
    assert "does not prove broad public `/api` cutover" in summary["conclusion"]


def test_token_usage_ledger_current_rejects_owner_chain_drift():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["hybrid_candidate_domain_owner_chain"]["candidate_domains"][1]["traffic_owner"] = "python"

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["token_usage_route_family_current"] is False


def test_token_usage_ledger_current_rejects_missing_direct_write_evidence():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["candidate_write_rs"] = truth["candidate_write_rs"].replace(
        "insert_token_usage_write(&execution.token_usage)",
        "insert_token_usage_write_removed_for_test",
    )

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["token_usage_rust_generation_path_present"] is False


def test_token_usage_ledger_current_rejects_manifest_drift():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["route_owner_manifest"] = truth["route_owner_manifest"].replace(
        "public `/api/v1/usage/tokens` read/manual aggregate remains a separate Rust-owned route-family",
        "public route family wording removed for drift test",
    )

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["token_usage_public_read_manual_aggregate_separate"] is False
