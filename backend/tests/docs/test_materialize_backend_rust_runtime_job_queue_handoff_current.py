from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "materialize_backend_rust_runtime_job_queue_handoff_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_runtime_job_queue_handoff_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _truth_summary(module):
    return module._build_truth_summary()


def test_runtime_job_queue_handoff_current_materializes_blocked_boundary():
    module = _load_module()

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["summary_kind"] == "runtime_job_queue_handoff_current"
    assert summary["current_binding_ready"] is True
    assert summary["checks"]["source_chain_ready"] is True
    assert summary["checks"]["runtime_job_queue_handoff_still_blocked"] is True
    assert set(summary["runtime_domains"]) == set(
        module.EXPECTED_RUNTIME_JOB_QUEUE_DOMAINS
    )
    assert all(row["ready"] is False for row in summary["runtime_domains"].values())
    assert all(row["evidence_ref"] == "" for row in summary["runtime_domains"].values())
    assert summary["reliable_queue_production_integration"]["ready"] is False
    assert summary["scheduler_handoff"]["ready"] is False
    assert summary["stop_line"] == {
        "runtime_job_queue_contract_truth_ready": True,
        "python_old_consumers_shutdown_ready": False,
        "queue_drain_observed": False,
        "no_dual_consumer_ready": False,
        "in_flight_rollback_policy_ready": False,
        "rollback_target_ready": False,
    }
    assert "It does not prove storage/artifact ownership handoff." in summary[
        "non_claims"
    ]
    assert "It does not prove runtime/scheduler handoff." in summary["non_claims"]
    assert (
        "It does not prove live broker/scheduler/worker ownership."
        in summary["non_claims"]
    )
    assert (
        "It does not prove production reliable-queue worker ownership."
        in summary["non_claims"]
    )
    assert "It does not prove Python retirement." in summary["non_claims"]
    assert "blocked current truth" in summary["conclusion"]


def test_runtime_job_queue_handoff_current_rejects_missing_contract_truth():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["runtime_job_queue_contract_truth_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["runtime_job_queue_contract_truth_ready"] is False
    assert summary["checks"]["source_chain_ready"] is False
    assert summary["checks"]["nonclaims_preserved"] is False


def test_runtime_job_queue_handoff_current_rejects_missing_scheduler_source():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["scheduler_handoff_evidence_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["scheduler_source_ready"] is False
    assert summary["checks"]["source_chain_ready"] is False
    assert summary["scheduler_handoff"]["ready"] is False


def test_runtime_job_queue_handoff_current_rejects_missing_python_runtime_truth():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["python_taskiq_runtime_truth_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["checks"]["source_chain_ready"] is False
