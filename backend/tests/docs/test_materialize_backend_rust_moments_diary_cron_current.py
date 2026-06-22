from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "materialize_backend_rust_moments_diary_cron_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_moments_diary_cron_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _truth_summary(module):
    return module._build_truth_summary()


def test_moments_diary_cron_current_materializes_candidate_dispatch_packet():
    module = _load_module()

    summary = module.build_summary(truth_summary=_truth_summary(module))

    assert summary["summary_kind"] == "moments_diary_cron_owner_current"
    assert summary["current_binding_ready"] is True
    assert summary["checks"]["moments_diary_cron_current_ready"] is True
    assert summary["checks"]["runtime_job_queue_contract_truth_ready"] is True
    assert summary["moments_candidate_dispatch"]["ready"] is True
    assert summary["diary_candidate_dispatch"]["ready"] is True
    assert summary["python_cron_gates"]["ready"] is True
    assert summary["python_worker_gates"]["ready"] is True
    assert summary["scheduler_lease_dispatch_plan"]["ready"] is True
    assert summary["stop_line"] == {
        "moments_diary_cron_owner_truth_ready": True,
        "moments_diary_cron_schedule_ready": True,
        "scheduler_owner_flip_guard_ready": True,
        "public_route_family_contract_ready": True,
        "moments_diary_cron_current_ready": True,
    }
    assert (
        "It does not prove auto-post or auto-generation handoff."
        in summary["non_claims"]
    )
    assert "It does not prove Python retirement." in summary["non_claims"]
    assert "candidate dispatch" in summary["conclusion"]


def test_moments_diary_cron_current_rejects_missing_diary_dispatch_evidence():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    runtime = {
        "runtime_domains": {
            "moments_publish_ai_reply": {"ready": True, "evidence_ref": "runtime-job-queue/moments-worker-closeout-readiness-bound"},
            "diary_generation": {"ready": False, "evidence_ref": ""},
        },
        "checks": {
            "runtime_job_queue_contract_truth_ready": True,
            "moments_diary_worker_execution_foundation_ready": True,
            "moments_diary_worker_closeout_readiness_bound": True,
        },
    }

    summary = module.build_summary(truth_summary=truth, runtime_job_queue_summary=runtime)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["diary_candidate_dispatch_current_ready"] is False
    assert summary["diary_candidate_dispatch"]["ready"] is False


def test_moments_diary_cron_current_rejects_missing_route_family_dependency():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    truth["stop_line"]["public_route_family_contract_ready"] = False

    summary = module.build_summary(truth_summary=truth)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["moments_diary_cron_dependency_chain_ready"] is False


def test_moments_diary_cron_current_rejects_nonclaim_regression():
    module = _load_module()
    truth = copy.deepcopy(_truth_summary(module))
    summary = module.build_summary(
        truth_summary=truth,
        non_claims=["Python retirement is complete."],
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["moments_diary_cron_nonclaims_preserved"] is False
    assert summary["checks"]["moments_diary_cron_current_ready"] is False
