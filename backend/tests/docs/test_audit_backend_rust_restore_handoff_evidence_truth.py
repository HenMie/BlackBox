from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_restore_handoff_evidence_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_restore_handoff_evidence_truth",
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
        "worker_handoff_evidence_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/worker_handoff_evidence.rs"
        ).read_text(),
        "worker_owner_flip_guard_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/worker_owner_flip_guard.rs"
        ).read_text(),
        "restore_handoff_evidence_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/restore_handoff_evidence.rs"
        ).read_text(),
        "api_shell_main_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/main.rs"
        ).read_text(),
        "api_shell_app_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/app.rs"
        ).read_text(),
        "api_shell_lib_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/lib.rs"
        ).read_text(),
        "candidate_write_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
        ).read_text(),
        "runtime_job_queue_contracts_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/runtime_job_queue_contracts.rs"
        ).read_text(),
        "storage_artifact_handoff_contracts_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/storage_artifact_handoff_contracts.rs"
        ).read_text(),
        "storage_artifact_handoff_fixture": (
            REPO_ROOT / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
        ).read_text(),
        "restore_no_dual_consumer_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_restore_no_dual_consumer_truth.py"
        ).read_text(),
        "restore_stage_swap_parity_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_restore_stage_swap_parity_truth.py"
        ).read_text(),
        "dockerfile": (REPO_ROOT / "Dockerfile").read_text(),
        "docker_compose": (REPO_ROOT / "docker-compose.yml").read_text(),
        "docker_entrypoint": (REPO_ROOT / "docker-entrypoint.sh").read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_restore_handoff_evidence_truth_is_ready_but_live_handoff_false():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "worker_handoff_packet_source_ready": True,
        "restore_specific_handoff_evaluator_ready": True,
        "restore_runtime_unit_scaffold_ready": True,
        "restore_runtime_storage_contract_ready": True,
        "restore_guard_chain_ready": True,
        "restore_stage_swap_parity_chain_ready": True,
        "docs_index_ready": True,
        "restore_handoff_evidence_truth_ready": True,
    }
    assert summary["restore_handoff_gates"] == {
        "restore_handoff_evidence_packet_ready": True,
        "restore_specific_handoff_evaluator_ready": True,
        "restore_stage_swap_parity_truth_ready": True,
        "stage_and_swap_parity_plan_ready": True,
        "stage_and_swap_parity_ready": False,
        "restore_worker_runtime_unit_ready": True,
        "restore_executor_live_handoff_ready": False,
        "python_old_restore_consumer_shutdown_proof_ready": False,
        "queue_drain_no_dual_consumer_observation_ready": False,
        "restore_status_closeout_parity_ready": False,
        "restore_in_flight_rollback_policy_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "python_retirement_ready": False,
    }
    assert "proof-gate is explicit and executable" in summary["conclusion"]
    assert "remain false" in summary["conclusion"]
    assert summary["restore_handoff_current"] == {
        "restore_handoff_evidence_current_ready": False,
        "restore_handoff_packet_current_ready": False,
        "restore_worker_runtime_unit_current_ready": False,
        "restore_live_probe_observation_ready": False,
        "restore_stage_swap_plan_current_ready": False,
        "restore_status_closeout_parity_evidence_ready": False,
        "restore_in_flight_rollback_policy_evidence_ready": False,
        "rollback_after_rust_restore_effects_evidence_ready": False,
        "restore_handoff_dependency_chain_ready": False,
        "restore_handoff_nonclaims_preserved": False,
    }


def _restore_handoff_summary(
    *,
    restore_live_probe_observation: dict | None = None,
    restore_status_closeout_parity_evidence: dict | None = None,
    restore_in_flight_rollback_policy_evidence: dict | None = None,
    rollback_after_rust_restore_effects_evidence: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "restore_handoff_packet": {
            "ready": True,
            "evidence_ref": "restore-handoff/packet.json",
        },
        "restore_worker_runtime_unit": {
            "ready": True,
            "evidence_ref": "restore-handoff/worker-runtime-unit.json",
        },
        "restore_live_probe_observation": restore_live_probe_observation
        or {
            "ready": True,
            "evidence_ref": "restore-handoff/live-probe-observation.json",
        },
        "stage_swap_parity_plan": {
            "ready": True,
            "evidence_ref": "restore-handoff/stage-swap-parity-plan.json",
        },
        "restore_status_closeout_parity_evidence": restore_status_closeout_parity_evidence
        or {
            "ready": True,
            "evidence_ref": "restore-handoff/status-closeout-parity.json",
        },
        "restore_in_flight_rollback_policy_evidence": restore_in_flight_rollback_policy_evidence
        or {
            "ready": True,
            "evidence_ref": "restore-handoff/in-flight-rollback-policy.json",
        },
        "rollback_after_rust_restore_effects_evidence": rollback_after_rust_restore_effects_evidence
        or {
            "ready": True,
            "evidence_ref": "restore-handoff/rollback-after-rust-effects.json",
        },
        "stop_line": stop_line
        or {
            "restore_handoff_evidence_truth_ready": True,
            "restore_stage_swap_parity_truth_ready": True,
            "public_route_family_matrix_truth_ready": True,
            "route_owner_manifest_schema_truth_ready": True,
            "storage_artifact_blocker_truth_ready": True,
        },
        "non_claims": non_claims
        or [
            "not restore/import execution",
            "not restore/import status closeout handoff",
            "not restore runtime handoff",
            "not storage/artifact ownership handoff",
            "not broad /api cutover",
            "not Python retirement",
        ],
    }


def test_restore_handoff_summary_can_satisfy_current_evidence_gate_only():
    module = _load_module()
    summary = _summary(
        module,
        restore_handoff_summary=_restore_handoff_summary(),
    )

    assert summary["restore_handoff_current"] == {
        "restore_handoff_evidence_current_ready": True,
        "restore_handoff_packet_current_ready": True,
        "restore_worker_runtime_unit_current_ready": True,
        "restore_live_probe_observation_ready": True,
        "restore_stage_swap_plan_current_ready": True,
        "restore_status_closeout_parity_evidence_ready": True,
        "restore_in_flight_rollback_policy_evidence_ready": True,
        "rollback_after_rust_restore_effects_evidence_ready": True,
        "restore_handoff_dependency_chain_ready": True,
        "restore_handoff_nonclaims_preserved": True,
    }
    assert summary["restore_handoff_gates"]["restore_runtime_handoff_ready"] is False
    assert summary["restore_handoff_gates"]["storage_artifact_handoff_ready"] is False
    assert summary["restore_handoff_gates"]["python_retirement_ready"] is False
    assert summary["stop_line"]["restore_handoff_evidence_truth_ready"] is True


def test_restore_handoff_summary_rejects_missing_status_closeout_and_rollback_evidence():
    module = _load_module()
    summary = _summary(
        module,
        restore_handoff_summary=_restore_handoff_summary(
            restore_status_closeout_parity_evidence={
                "ready": True,
                "evidence_ref": "",
            },
            restore_in_flight_rollback_policy_evidence={
                "ready": True,
                "evidence_ref": "",
            },
            rollback_after_rust_restore_effects_evidence={
                "ready": True,
                "evidence_ref": "",
            },
        ),
    )

    assert (
        summary["restore_handoff_current"][
            "restore_status_closeout_parity_evidence_ready"
        ]
        is False
    )
    assert (
        summary["restore_handoff_current"][
            "restore_in_flight_rollback_policy_evidence_ready"
        ]
        is False
    )
    assert (
        summary["restore_handoff_current"][
            "rollback_after_rust_restore_effects_evidence_ready"
        ]
        is False
    )
    assert (
        summary["restore_handoff_current"][
            "restore_handoff_evidence_current_ready"
        ]
        is False
    )
    assert summary["stop_line"]["restore_handoff_evidence_truth_ready"] is True


def test_restore_handoff_summary_rejects_missing_live_probe_evidence():
    module = _load_module()
    summary = _summary(
        module,
        restore_handoff_summary=_restore_handoff_summary(
            restore_live_probe_observation={"ready": True, "evidence_ref": ""}
        ),
    )

    assert (
        summary["restore_handoff_current"]["restore_live_probe_observation_ready"]
        is False
    )
    assert (
        summary["restore_handoff_current"][
            "restore_handoff_evidence_current_ready"
        ]
        is False
    )
    assert summary["stop_line"]["restore_handoff_evidence_truth_ready"] is True


def test_restore_handoff_summary_rejects_missing_storage_dependency():
    module = _load_module()
    summary = _summary(
        module,
        restore_handoff_summary=_restore_handoff_summary(
            stop_line={
                "restore_handoff_evidence_truth_ready": True,
                "restore_stage_swap_parity_truth_ready": True,
                "public_route_family_matrix_truth_ready": True,
                "route_owner_manifest_schema_truth_ready": True,
                "storage_artifact_blocker_truth_ready": False,
            },
        ),
    )

    assert (
        summary["restore_handoff_current"][
            "restore_handoff_dependency_chain_ready"
        ]
        is False
    )
    assert (
        summary["restore_handoff_current"][
            "restore_handoff_evidence_current_ready"
        ]
        is False
    )
    assert summary["stop_line"]["restore_handoff_evidence_truth_ready"] is True


def test_restore_handoff_summary_rejects_runtime_handoff_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        restore_handoff_summary=_restore_handoff_summary(
            non_claims=[
                "Restore handoff evidence proves restore runtime handoff.",
                "not restore/import execution",
                "not storage/artifact ownership handoff",
                "not broad /api cutover",
                "not Python retirement",
            ],
        ),
    )

    assert (
        summary["restore_handoff_current"]["restore_handoff_nonclaims_preserved"]
        is False
    )
    assert (
        summary["restore_handoff_current"][
            "restore_handoff_evidence_current_ready"
        ]
        is False
    )
    assert summary["stop_line"]["restore_handoff_evidence_truth_ready"] is True


def test_restore_live_probe_summary_can_satisfy_executor_observation_without_handoff():
    module = _load_module()
    summary = _summary(
        module,
        restore_runtime_live_probe_summary={
            "stop_line": {
                "restore_runtime_live_probe_executable": True,
                "restore_worker_container_ready": True,
                "python_old_restore_consumer_shutdown_proof_ready": True,
                "queue_drain_no_dual_consumer_observation_ready": True,
                "restore_executor_live_handoff_ready": True,
            },
            "non_claims": [
                "This probe is live docker/redis observation only for the selected compose project.",
                "It does not execute restore/import work.",
                "It does not prove status closeout parity, rollback after Rust restore effects, storage/artifact handoff, broad /api cutover, or Python retirement.",
            ],
        },
    )

    assert summary["restore_runtime_live_probe_gates"] == {
        "restore_executor_live_handoff_ready": True,
        "python_old_restore_consumer_shutdown_proof_ready": True,
        "queue_drain_no_dual_consumer_observation_ready": True,
    }
    assert summary["restore_handoff_gates"][
        "restore_executor_live_handoff_ready"
    ] is True
    assert summary["restore_handoff_gates"][
        "python_old_restore_consumer_shutdown_proof_ready"
    ] is True
    assert summary["restore_handoff_gates"][
        "queue_drain_no_dual_consumer_observation_ready"
    ] is True
    assert summary["restore_handoff_gates"]["restore_runtime_handoff_ready"] is False
    assert summary["restore_handoff_gates"]["storage_artifact_handoff_ready"] is False
    assert summary["restore_handoff_gates"]["python_retirement_ready"] is False


def test_restore_live_probe_summary_without_nonclaims_does_not_satisfy_executor_gate():
    module = _load_module()
    summary = _summary(
        module,
        restore_runtime_live_probe_summary={
            "stop_line": {
                "restore_runtime_live_probe_executable": True,
                "restore_worker_container_ready": True,
                "python_old_restore_consumer_shutdown_proof_ready": True,
                "queue_drain_no_dual_consumer_observation_ready": True,
                "restore_executor_live_handoff_ready": True,
            },
            "non_claims": ["Restore executor handoff is ready for owner transfer."],
        },
    )

    assert summary["restore_runtime_live_probe_gates"] == {
        "restore_executor_live_handoff_ready": False,
        "python_old_restore_consumer_shutdown_proof_ready": False,
        "queue_drain_no_dual_consumer_observation_ready": False,
    }
    assert summary["restore_handoff_gates"][
        "restore_executor_live_handoff_ready"
    ] is False


def test_restore_specific_evaluator_missing_route_gate_fails():
    module = _load_module()
    app_source = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        api_shell_app_rs=app_source.replace(
            '"/_internal/candidate-write/restore/handoff/evaluate"',
            '"/_internal/candidate-write/restore/handoff/removed"',
        ),
    )

    assert summary["checks"]["restore_specific_handoff_evaluator"][
        "candidate_write_route_exposes_restore_specific_evaluator_only_in_candidate_write"
    ] is False
    assert summary["stop_line"]["restore_specific_handoff_evaluator_ready"] is False
    assert summary["stop_line"]["restore_handoff_evidence_truth_ready"] is False


def test_restore_specific_evaluator_requires_identity_material_refs():
    module = _load_module()
    restore_handoff = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_handoff_evidence_rs=restore_handoff.replace(
            "!value.trim().is_empty() && has_identity_material(value)",
            "!value.trim().is_empty()",
            1,
        ),
    )

    assert summary["checks"]["restore_specific_handoff_evaluator"][
        "restore_specific_evaluator_combines_worker_and_restore_gates"
    ] is False
    assert summary["stop_line"]["restore_specific_handoff_evaluator_ready"] is False
    assert summary["stop_line"]["restore_handoff_evidence_truth_ready"] is False


def test_restore_runtime_unit_missing_compose_service_fails():
    module = _load_module()
    compose = (REPO_ROOT / "docker-compose.yml").read_text()
    summary = _summary(
        module,
        docker_compose=compose.replace(
            "blackbox-rust-restore-worker:",
            "blackbox-rust-restore-worker-removed:",
            1,
        ),
    )

    assert summary["checks"]["restore_runtime_unit_scaffold"][
        "compose_exposes_dedicated_restore_worker_service_with_candidate_mode"
    ] is False
    assert summary["stop_line"]["restore_runtime_unit_scaffold_ready"] is False
    assert summary["stop_line"]["restore_handoff_evidence_truth_ready"] is False


def test_restore_runtime_unit_missing_expired_requeue_before_claim_fails():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "requeue_one_expired_restore_processing_payload()\n            .await?",
            "restore_processing_requeue_removed()\n            .await?",
            1,
        ),
    )

    assert summary["checks"]["restore_runtime_unit_scaffold"][
        "restore_worker_loop_dequeues_rust_restore_queue_and_executes_restore_runtime"
    ] is False
    assert summary["stop_line"]["restore_runtime_unit_scaffold_ready"] is False
    assert summary["stop_line"]["restore_handoff_evidence_truth_ready"] is False


def test_worker_handoff_packet_without_restore_executor_support_fails():
    module = _load_module()
    owner_flip = (
        REPO_ROOT / "rust/crates/api-shell/src/worker_owner_flip_guard.rs"
    ).read_text()
    summary = _summary(
        module,
        worker_owner_flip_guard_rs=owner_flip.replace(
            '"restore_executor"',
            '"restore_executor_removed"',
        ),
    )

    assert summary["checks"]["worker_handoff_packet"][
        "owner_flip_guard_supports_restore_executor_but_requires_all_live_evidence"
    ] is False
    assert summary["stop_line"]["worker_handoff_packet_source_ready"] is False
    assert summary["stop_line"]["restore_handoff_evidence_truth_ready"] is False


def test_storage_contract_claiming_live_restore_handoff_fails():
    module = _load_module()
    fixture = (
        REPO_ROOT / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        storage_artifact_handoff_fixture=fixture.replace(
            '"handoff_ready": false',
            '"handoff_ready": true',
            3,
        ),
    )

    assert summary["checks"]["restore_runtime_storage_contracts"][
        "restore_fixture_keeps_live_handoff_gates_missing"
    ] is False
    assert summary["stop_line"]["restore_runtime_storage_contract_ready"] is False
    assert summary["stop_line"]["restore_handoff_evidence_truth_ready"] is False


def test_removing_queue_drain_gate_fails_restore_handoff_truth():
    module = _load_module()
    fixture = (
        REPO_ROOT / "backend/tests/fixtures/rust_parity/storage_artifact_handoff_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        storage_artifact_handoff_fixture=fixture.replace(
            '"queue_drain_no_dual_consumer_observation",',
            '"queue_observation_elsewhere",',
            1,
        ),
    )

    assert summary["checks"]["restore_runtime_storage_contracts"][
        "restore_fixture_keeps_live_handoff_gates_missing"
    ] is False
    assert summary["stop_line"]["restore_handoff_evidence_truth_ready"] is False


def test_removing_stage_swap_false_live_gate_fails_restore_handoff_truth():
    module = _load_module()
    stage_swap_audit = (
        REPO_ROOT / "scripts/audit_backend_rust_restore_stage_swap_parity_truth.py"
    ).read_text()
    summary = _summary(
        module,
        restore_stage_swap_parity_audit=stage_swap_audit.replace(
            '"stage_and_swap_parity_ready": False',
            '"stage_and_swap_parity_ready": True',
        ),
    )

    assert summary["checks"]["restore_stage_swap_parity_chain"][
        "restore_stage_swap_audit_feeds_handoff_packet_without_claiming_live_handoff"
    ] is False
    assert summary["stop_line"]["restore_stage_swap_parity_chain_ready"] is False
    assert summary["stop_line"]["restore_handoff_evidence_truth_ready"] is False


def test_docs_missing_nonclaim_fails_restore_handoff_truth():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove restore runtime handoff",
            "restore runtime handoff is documented elsewhere",
        ),
    )

    assert summary["stop_line"]["docs_index_ready"] is False
    assert summary["stop_line"]["restore_handoff_evidence_truth_ready"] is False
