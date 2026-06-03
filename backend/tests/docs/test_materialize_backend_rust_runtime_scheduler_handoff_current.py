from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "materialize_backend_rust_runtime_scheduler_handoff_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_runtime_scheduler_handoff_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _truth_summary(module):
    return module._build_truth_summary()


def test_runtime_scheduler_handoff_current_materializes_blocked_boundary():
    module = _load_module()

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["summary_kind"] == "runtime_scheduler_handoff_current"
    assert summary["current_binding_ready"] is True
    assert summary["checks"]["source_chain_ready"] is True
    assert summary["checks"]["runtime_scheduler_handoff_still_blocked"] is True
    assert set(summary["runtime_domains"]) == set(module.EXPECTED_RUNTIME_SCHEDULER_DOMAINS)
    assert all(not row["handoff_ready"] for row in summary["runtime_domains"].values())
    assert all(row["evidence_ref"] == "" for row in summary["runtime_domains"].values())
    assert summary["live_runtime_ownership"]["handoff_ready"] is False
    assert summary["stop_line"] == {
        "full_runtime_scheduler_handoff_ready": False,
        "old_emitters_shutdown_ready": False,
        "old_consumers_shutdown_ready": False,
        "no_dual_scheduler_ready": False,
        "runtime_rollback_ready": False,
        "live_broker_worker_scheduler_ready": False,
    }
    assert "It does not prove storage/artifact handoff." in summary["non_claims"]
    assert "It does not prove Python retirement." in summary["non_claims"]
    assert "blocked current truth" in summary["conclusion"]


def test_runtime_scheduler_handoff_current_rejects_missing_backup_cron_truth():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["backup_creation_cron_audit_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["backup_creation_cron_audit_ready"] is False
    assert summary["checks"]["source_chain_ready"] is False


def test_runtime_scheduler_handoff_current_rejects_missing_table_fill_truth():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["table_fill_auto_fill_audit_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["table_fill_auto_fill_audit_ready"] is False
    assert summary["checks"]["source_chain_ready"] is False


def test_runtime_scheduler_handoff_current_rejects_missing_blocker_truth():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["runtime_scheduler_blocker_truth_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["runtime_scheduler_blocker_truth_ready"] is False
    assert summary["checks"]["nonclaims_preserved"] is False
