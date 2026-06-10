from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "materialize_backend_rust_restore_rollback_policy_current_summary.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_restore_rollback_policy_current_summary",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _policy_truth_summary(**gate_overrides):
    gates = {
        "restore_rollback_policy_truth_ready": True,
        "restore_in_flight_rollback_policy_plan_ready": True,
        "restore_after_effects_input_evidence_ready": True,
        "restore_in_flight_rollback_policy_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "restore_executor_live_handoff_ready": False,
        "queue_drain_no_dual_consumer_observation_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "python_retirement_ready": False,
    }
    gates.update(gate_overrides)
    return {
        "stop_line": {
            "restore_runtime_rollback_contract_ready": True,
            "restore_owner_flip_rollback_gate_ready": True,
            "restore_after_effects_input_evidence_ready": True,
            "restore_gateway_rollback_runbook_ready": True,
            "docs_index_ready": True,
            "restore_rollback_policy_truth_ready": True,
        },
        "restore_rollback_policy_gates": gates,
    }


def _no_dual_summary(*, non_claims: list[str] | None = None, **stop_overrides):
    stop_line = {
        "queue_drain_no_dual_consumer_observation_ready": True,
        "restore_executor_live_handoff_ready": True,
        "same_effects_python_rollback_visibility_ready": True,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
    }
    stop_line.update(stop_overrides)
    return {
        "stop_line": stop_line,
        "non_claims": non_claims
        or [
            "It does not prove rollback after Rust restore effects.",
            "It does not prove restore executor live handoff.",
            "It does not prove restore runtime handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
    }


def _after_effects_summary(**gate_overrides):
    gates = {
        "restore_after_effects_rollback_acceptance_shape_ready": True,
        "proof_shape_audit_coverage_ready": True,
        "rollback_after_rust_restore_effects_ready": False,
        "uploads_extraction_owner_transfer_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "python_retirement_ready": False,
    }
    gates.update(gate_overrides)
    return {"restore_after_effects_gates": gates}


def _summary(module, **overrides):
    payload = {
        "restore_rollback_policy_truth_summary": _policy_truth_summary(),
        "restore_rollback_policy_truth_ref": "restore-rollback-policy-truth/summary.json",
        "no_dual_closeout_summary": _no_dual_summary(),
        "no_dual_closeout_ref": "restore-no-dual-closeout/summary.json",
        "restore_after_effects_summary": _after_effects_summary(),
        "restore_after_effects_ref": "restore-after-effects/summary.json",
    }
    payload.update(overrides)
    return module.build_current_summary(**payload)


def test_current_summary_binds_partial_policy_without_after_effects_overclaim():
    module = _load_module()

    summary = _summary(module)

    assert summary["restore_in_flight_rollback_policy"] == {
        "ready": True,
        "evidence_ref": (
            "restore-rollback-policy-truth/summary.json"
            "#restore_rollback_policy_gates.restore_in_flight_rollback_policy_plan_ready;"
            "restore-no-dual-closeout/summary.json"
            "#stop_line.no_dual_consumer_or_duplicate_closeout_after_rollback_ready"
        ),
    }
    assert summary["rollback_after_rust_restore_effects"] == {
        "ready": False,
        "evidence_ref": "",
    }
    assert summary["restore_executor_live_handoff"]["ready"] is True
    assert summary["queue_drain_no_dual_consumer_observation"]["ready"] is True
    assert summary["restore_rollback_policy_current"] == {
        "restore_rollback_policy_current_ready": False,
        "restore_in_flight_rollback_policy_ready": True,
        "rollback_after_rust_restore_effects_ready": False,
        "restore_executor_live_handoff_ready": True,
        "queue_drain_no_dual_consumer_observation_ready": True,
        "restore_rollback_policy_dependency_chain_ready": True,
        "restore_rollback_policy_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["restore_rollback_policy_current_ready"] is False
    assert "It does not prove restore/import status closeout handoff." in summary["non_claims"]
    assert "It does not prove restore runtime handoff." in summary["non_claims"]
    assert "It does not prove broad public /api cutover." in summary["non_claims"]
    assert "It does not prove Python retirement." in summary["non_claims"]


def test_current_summary_rejects_missing_no_dual_observation():
    module = _load_module()

    summary = _summary(
        module,
        no_dual_closeout_summary=_no_dual_summary(
            no_dual_consumer_or_duplicate_closeout_after_rollback_ready=False
        ),
    )

    assert summary["restore_in_flight_rollback_policy"]["ready"] is False
    assert summary["restore_executor_live_handoff"]["ready"] is False
    assert summary["restore_rollback_policy_current"][
        "restore_rollback_policy_dependency_chain_ready"
    ] is False
    assert summary["restore_rollback_policy_current"][
        "restore_rollback_policy_current_ready"
    ] is False


def test_current_summary_rejects_missing_input_nonclaims():
    module = _load_module()

    summary = _summary(
        module,
        no_dual_closeout_summary=_no_dual_summary(non_claims=["Python retirement is done."]),
    )

    assert summary["restore_in_flight_rollback_policy"]["ready"] is False
    assert summary["stop_line"]["restore_no_dual_consumer_current_ready"] is False


def test_current_summary_rejects_separator_only_refs():
    module = _load_module()

    summary = _summary(
        module,
        restore_rollback_policy_truth_ref="----////",
    )

    assert summary["restore_in_flight_rollback_policy"]["ready"] is False
    assert summary["restore_executor_live_handoff"]["ready"] is True
    assert summary["restore_rollback_policy_current"][
        "restore_in_flight_rollback_policy_ready"
    ] is False


def test_current_summary_can_satisfy_current_ready_only_with_after_effects_acceptance():
    module = _load_module()

    summary = _summary(
        module,
        restore_after_effects_summary=_after_effects_summary(
            rollback_after_rust_restore_effects_ready=True
        ),
    )

    assert summary["rollback_after_rust_restore_effects"]["ready"] is True
    assert summary["restore_rollback_policy_current"] == {
        "restore_rollback_policy_current_ready": True,
        "restore_in_flight_rollback_policy_ready": True,
        "rollback_after_rust_restore_effects_ready": True,
        "restore_executor_live_handoff_ready": True,
        "queue_drain_no_dual_consumer_observation_ready": True,
        "restore_rollback_policy_dependency_chain_ready": True,
        "restore_rollback_policy_nonclaims_preserved": True,
    }
    assert "It does not prove storage/artifact ownership handoff." in summary["non_claims"]


def test_main_writes_current_summary(tmp_path, monkeypatch):
    module = _load_module()

    def write_summary(name: str, payload: dict):
        path = tmp_path / name
        path.mkdir()
        (path / "summary.json").write_text(json.dumps(payload, ensure_ascii=False))
        return path

    policy = write_summary("policy", _policy_truth_summary())
    no_dual = write_summary("no-dual", _no_dual_summary())
    after_effects = write_summary("after-effects", _after_effects_summary())
    output = tmp_path / "restore-rollback-policy-current" / "summary.json"

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "materialize_backend_rust_restore_rollback_policy_current_summary.py",
            "--restore-rollback-policy-truth-summary",
            str(policy),
            "--no-dual-closeout-summary",
            str(no_dual),
            "--restore-after-effects-summary",
            str(after_effects),
            "--output",
            str(output),
        ],
    )

    assert module.main() == 0
    payload = json.loads(output.read_text())
    assert payload["packet_kind"] == "restore_rollback_policy_current_summary"
    assert payload["restore_in_flight_rollback_policy"]["ready"] is True
    assert payload["rollback_after_rust_restore_effects"]["ready"] is False
