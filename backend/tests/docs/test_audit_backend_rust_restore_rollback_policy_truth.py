from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_restore_rollback_policy_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_restore_rollback_policy_truth",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _summary(module, **overrides):
    payload = {
        "runtime_job_queue_contracts_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/runtime_job_queue_contracts.rs"
        ).read_text(),
        "runtime_job_queue_contracts_fixture": (
            REPO_ROOT / "backend/tests/fixtures/rust_parity/runtime_job_queue_contracts.json"
        ).read_text(),
        "runtime_job_queue_contracts_tests": (
            REPO_ROOT / "backend/tests/contracts/test_runtime_job_queue_contracts.py"
        ).read_text(),
        "worker_owner_flip_guard_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/worker_owner_flip_guard.rs"
        ).read_text(),
        "restore_handoff_evidence_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/restore_handoff_evidence.rs"
        ).read_text(),
        "candidate_write_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
        ).read_text(),
        "restore_closeout_plan_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/restore_closeout_plan.rs"
        ).read_text(),
        "control_plane_rollback_runbook": (
            REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_restore_rollback_policy_truth_ready_but_live_rollback_false():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "restore_runtime_rollback_contract_ready": True,
        "restore_owner_flip_rollback_gate_ready": True,
        "restore_after_effects_input_evidence_ready": True,
        "restore_gateway_rollback_runbook_ready": True,
        "docs_index_ready": True,
        "restore_rollback_policy_truth_ready": True,
    }
    assert summary["restore_rollback_policy_gates"] == {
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
    assert summary["restore_rollback_policy_current"] == {
        "restore_rollback_policy_current_ready": False,
        "restore_in_flight_rollback_policy_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "restore_executor_live_handoff_ready": False,
        "queue_drain_no_dual_consumer_observation_ready": False,
        "restore_rollback_policy_dependency_chain_ready": False,
        "restore_rollback_policy_nonclaims_preserved": False,
    }
    assert "policy plan evidence only" in summary["conclusion"]
    assert "remain false" in summary["conclusion"]


def _restore_rollback_policy_summary(
    *,
    restore_in_flight_rollback_policy: dict | None = None,
    rollback_after_rust_restore_effects: dict | None = None,
    restore_executor_live_handoff: dict | None = None,
    queue_drain_no_dual_consumer_observation: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    evidence = {
        "ready": True,
        "evidence_ref": "restore-rollback-policy/evidence.json",
    }
    return {
        "restore_in_flight_rollback_policy": (
            restore_in_flight_rollback_policy or dict(evidence)
        ),
        "rollback_after_rust_restore_effects": (
            rollback_after_rust_restore_effects or dict(evidence)
        ),
        "restore_executor_live_handoff": restore_executor_live_handoff
        or dict(evidence),
        "queue_drain_no_dual_consumer_observation": (
            queue_drain_no_dual_consumer_observation or dict(evidence)
        ),
        "stop_line": stop_line
        or {
            "restore_rollback_policy_truth_ready": True,
            "restore_in_flight_rollback_policy_plan_ready": True,
            "restore_after_effects_input_evidence_ready": True,
            "restore_no_dual_consumer_current_ready": True,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove restore/import status closeout handoff.",
            "It does not prove restore runtime handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
    }


def test_restore_rollback_policy_summary_can_satisfy_rollback_gates_only():
    module = _load_module()
    summary = _summary(
        module,
        restore_rollback_policy_summary=_restore_rollback_policy_summary(),
    )

    assert summary["restore_rollback_policy_current"] == {
        "restore_rollback_policy_current_ready": True,
        "restore_in_flight_rollback_policy_ready": True,
        "rollback_after_rust_restore_effects_ready": True,
        "restore_executor_live_handoff_ready": True,
        "queue_drain_no_dual_consumer_observation_ready": True,
        "restore_rollback_policy_dependency_chain_ready": True,
        "restore_rollback_policy_nonclaims_preserved": True,
    }
    assert summary["restore_rollback_policy_gates"][
        "rollback_after_rust_restore_effects_ready"
    ] is True
    assert summary["restore_rollback_policy_gates"][
        "restore_runtime_handoff_ready"
    ] is False
    assert summary["restore_rollback_policy_gates"][
        "storage_artifact_handoff_ready"
    ] is False


def test_restore_rollback_policy_summary_can_bind_partial_current_policy_only():
    module = _load_module()
    summary = _summary(
        module,
        restore_rollback_policy_summary=_restore_rollback_policy_summary(
            rollback_after_rust_restore_effects={
                "ready": False,
                "evidence_ref": "",
            },
        ),
    )

    assert summary["restore_rollback_policy_current"] == {
        "restore_rollback_policy_current_ready": False,
        "restore_in_flight_rollback_policy_ready": True,
        "rollback_after_rust_restore_effects_ready": False,
        "restore_executor_live_handoff_ready": True,
        "queue_drain_no_dual_consumer_observation_ready": True,
        "restore_rollback_policy_dependency_chain_ready": True,
        "restore_rollback_policy_nonclaims_preserved": True,
    }
    assert summary["restore_rollback_policy_gates"][
        "restore_in_flight_rollback_policy_ready"
    ] is True
    assert summary["restore_rollback_policy_gates"][
        "rollback_after_rust_restore_effects_ready"
    ] is False
    assert summary["restore_rollback_policy_gates"][
        "restore_runtime_handoff_ready"
    ] is False
    assert "rollback policy plan evidence only" in summary["conclusion"]


def test_restore_rollback_policy_summary_rejects_missing_after_effects_evidence():
    module = _load_module()
    summary = _summary(
        module,
        restore_rollback_policy_summary=_restore_rollback_policy_summary(
            rollback_after_rust_restore_effects={
                "ready": True,
                "evidence_ref": "",
            },
        ),
    )

    assert summary["restore_rollback_policy_current"][
        "rollback_after_rust_restore_effects_ready"
    ] is False
    assert summary["restore_rollback_policy_current"][
        "restore_rollback_policy_current_ready"
    ] is False


def test_restore_rollback_policy_summary_rejects_separator_only_evidence_refs():
    module = _load_module()
    summary = _summary(
        module,
        restore_rollback_policy_summary=_restore_rollback_policy_summary(
            restore_executor_live_handoff={
                "ready": True,
                "evidence_ref": "----////",
            },
        ),
    )

    assert summary["restore_rollback_policy_current"][
        "restore_executor_live_handoff_ready"
    ] is False
    assert summary["restore_rollback_policy_current"][
        "restore_rollback_policy_current_ready"
    ] is False


def test_restore_rollback_policy_summary_rejects_missing_no_dual_dependency():
    module = _load_module()
    summary = _summary(
        module,
        restore_rollback_policy_summary=_restore_rollback_policy_summary(
            stop_line={
                "restore_rollback_policy_truth_ready": True,
                "restore_in_flight_rollback_policy_plan_ready": True,
                "restore_after_effects_input_evidence_ready": True,
                "restore_no_dual_consumer_current_ready": True,
                "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False,
            },
        ),
    )

    assert summary["restore_rollback_policy_current"][
        "restore_rollback_policy_dependency_chain_ready"
    ] is False
    assert summary["restore_rollback_policy_current"][
        "restore_rollback_policy_current_ready"
    ] is False


def test_restore_rollback_policy_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        restore_rollback_policy_summary=_restore_rollback_policy_summary(
            non_claims=["Python retirement is complete."],
        ),
    )

    assert summary["restore_rollback_policy_current"][
        "restore_rollback_policy_nonclaims_preserved"
    ] is False
    assert summary["restore_rollback_policy_current"][
        "restore_rollback_policy_current_ready"
    ] is False


def test_restore_rollback_policy_summary_rejects_weak_broad_api_nonclaim():
    module = _load_module()
    summary = _summary(
        module,
        restore_rollback_policy_summary=_restore_rollback_policy_summary(
            non_claims=[
                "It does not prove restore/import status closeout handoff.",
                "It does not prove restore runtime handoff.",
                "It does not prove storage/artifact ownership handoff.",
                "It does not prove broad /api cutover.",
                "It does not prove Python retirement.",
            ],
        ),
    )

    assert summary["restore_rollback_policy_current"][
        "restore_rollback_policy_nonclaims_preserved"
    ] is False
    assert summary["restore_rollback_policy_current"][
        "restore_rollback_policy_current_ready"
    ] is False


def test_missing_restore_trigger_runtime_policy_fails_contract_gate():
    module = _load_module()
    fixture = (
        REPO_ROOT / "backend/tests/fixtures/rust_parity/runtime_job_queue_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        runtime_job_queue_contracts_fixture=fixture.replace(
            "already-enqueued Python restore_user_task jobs remain on Python",
            "restore queue behavior deferred",
        ),
    )

    assert summary["checks"]["runtime_contracts"][
        "restore_trigger_contract_keeps_python_rollback_and_drain_policy"
    ] is False
    assert summary["stop_line"]["restore_runtime_rollback_contract_ready"] is False
    assert summary["stop_line"]["restore_rollback_policy_truth_ready"] is False


def test_missing_worker_owner_flip_rollback_requirement_fails_gate():
    module = _load_module()
    guard = (
        REPO_ROOT / "rust/crates/api-shell/src/worker_owner_flip_guard.rs"
    ).read_text()
    summary = _summary(
        module,
        worker_owner_flip_guard_rs=guard.replace(
            "in-flight rollback policy is not recorded",
            "rollback policy deferred elsewhere",
        ),
    )

    assert summary["checks"]["owner_flip_and_handoff"][
        "worker_owner_flip_guard_requires_restore_rollback_policy_before_owner_flip"
    ] is False
    assert summary["stop_line"]["restore_owner_flip_rollback_gate_ready"] is False
    assert summary["stop_line"]["restore_rollback_policy_truth_ready"] is False


def test_missing_after_effects_input_payload_fails_input_evidence_gate():
    module = _load_module()
    candidate = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate.replace(
            "pub staged_upload_files: Vec<String>",
            "pub upload_effects_removed: Vec<String>",
        ),
    )

    assert summary["checks"]["after_effects_input_evidence"][
        "restore_execute_response_carries_upload_effect_inputs_for_later_rollback"
    ] is False
    assert summary["stop_line"]["restore_after_effects_input_evidence_ready"] is False
    assert summary["stop_line"]["restore_rollback_policy_truth_ready"] is False


def test_missing_restore_runbook_nonclaim_fails_runbook_gate():
    module = _load_module()
    runbook = (
        REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
    ).read_text()
    summary = _summary(
        module,
        control_plane_rollback_runbook=runbook.replace(
            "not restore execution\n   handoff",
            "restore execution proof lives elsewhere",
        ),
    )

    assert summary["checks"]["runbook"][
        "runbook_has_restore_specific_gateway_rollback_without_broad_cutover"
    ] is False
    assert summary["stop_line"]["restore_gateway_rollback_runbook_ready"] is False
    assert summary["stop_line"]["restore_rollback_policy_truth_ready"] is False


def test_docs_missing_false_live_gate_fails_restore_rollback_policy_truth():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "rollback_after_rust_restore_effects_ready=false",
            "rollback_after_rust_restore_effects_ready=true",
        ),
    )

    assert summary["checks"]["docs"][
        "verification_indexes_restore_rollback_command_and_false_live_gates"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False
    assert summary["stop_line"]["restore_rollback_policy_truth_ready"] is False
