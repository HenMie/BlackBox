from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "audit_backend_rust_restore_no_dual_closeout_after_rollback_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_restore_no_dual_closeout_after_rollback_truth",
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
        "worker_owner_flip_guard_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/worker_owner_flip_guard.rs"
        ).read_text(),
        "worker_handoff_evidence_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/worker_handoff_evidence.rs"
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
        "restore_no_dual_consumer_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_restore_no_dual_consumer_truth.py"
        ).read_text(),
        "restore_rollback_policy_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_restore_rollback_policy_truth.py"
        ).read_text(),
        "restore_closeout_plan_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_restore_closeout_plan_parity_truth.py"
        ).read_text(),
        "same_effects_visibility_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_restore_same_effects_python_rollback_visibility_truth.py"
        ).read_text(),
        "acceptance_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_restore_after_effects_rollback_acceptance.py"
        ).read_text(),
        "restore_no_dual_closeout_readiness_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/restore_no_dual_closeout_readiness.rs"
        ).read_text(),
        "restore_no_dual_closeout_readiness_probe_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/restore_no_dual_closeout_readiness_probe.rs"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "no_dual_closeout_observation_summary": None,
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_no_dual_closeout_after_rollback_shape_ready_but_live_gate_false():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "queue_no_dual_sources_ready": True,
        "duplicate_closeout_sources_ready": True,
        "same_effects_visibility_dependency_ready": True,
        "after_effects_acceptance_links_no_dual_closeout_ready": True,
        "restore_no_dual_closeout_readiness_ready": True,
        "docs_index_ready": True,
        "restore_no_dual_closeout_after_rollback_truth_ready": True,
    }
    assert summary["no_dual_closeout_after_rollback_gates"] == {
        "restore_no_dual_closeout_after_rollback_truth_ready": True,
        "restore_no_dual_closeout_readiness_ready": True,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_shape_ready": True,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False,
        "queue_drain_no_dual_consumer_observation_ready": False,
        "restore_executor_live_handoff_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
    }
    assert summary["files"]["restore_no_dual_closeout_readiness_rs"] == (
        "rust/crates/api-shell/src/restore_no_dual_closeout_readiness.rs"
    )
    assert summary["files"]["restore_no_dual_closeout_readiness_probe_rs"] == (
        "rust/crates/api-shell/src/bin/restore_no_dual_closeout_readiness_probe.rs"
    )
    assert summary["restore_no_dual_closeout_readiness"] == {
        "restore_no_dual_closeout_readiness_ready": True,
        "observation_shape_ready": True,
        "required_fields_ready": True,
        "observation_validation_ready": True,
        "proof_dependency_ready": True,
        "false_handoff_gates_preserved": True,
        "nonclaims_preserved": True,
        "probe_ready": True,
        "readiness_ref": (
            "rust/crates/api-shell/src/restore_no_dual_closeout_readiness.rs"
        ),
        "probe_ref": (
            "rust/crates/api-shell/src/bin/restore_no_dual_closeout_readiness_probe.rs"
        ),
        "rollback_after_rust_restore_effects_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Restore no-dual / duplicate-closeout after rollback readiness is "
            "Rust proof-shape evidence only; it does not prove rollback after "
            "Rust restore effects, restore executor live handoff, restore "
            "runtime handoff, storage/artifact handoff, broad /api, or Python "
            "retirement."
        ),
    }
    assert summary["checks"]["restore_no_dual_closeout_readiness"] == (
        summary["restore_no_dual_closeout_readiness"]
    )
    assert "async_job_closeout_count" in summary["required_live_observation_fields"]
    assert "same_effects_visibility_packet_ref" in summary["required_live_observation_fields"]
    assert any(
        "does not prove duplicate-closeout absence after rollback" in claim
        for claim in summary["non_claims"]
    )


def _observation_summary(*, non_claims: list[str] | None = None, observation: dict | None = None):
    observation = observation or {
        "user_id": "11111111-1111-4111-8111-111111111111",
        "job_id": "22222222-2222-4222-8222-222222222222",
        "rollback_event_id": "rollback-1",
        "rust_consumer_identity": "rust-restore-worker",
        "python_consumer_identity": "python-restore-worker",
        "python_consumer_stopped": True,
        "rust_consumer_single_owner": True,
        "old_owner_queue_name": "taskiq",
        "old_owner_domain_depth": 0,
        "rust_ready_queue_depth": 0,
        "rust_processing_queue_depth": 0,
        "same_effects_visibility_packet_ref": "restore-same-effects/summary.json",
        "python_visible_upload_paths": ["uploads/images/rust-restored.png"],
        "async_job_closeout_writer": "rust",
        "async_job_closeout_count": 1,
        "pre_rollback_async_job_status": "running",
        "post_rollback_async_job_status": "completed",
    }
    return {
        "stop_line": {
            "queue_drain_no_dual_consumer_observation_ready": True,
            "restore_executor_live_handoff_ready": True,
            "same_effects_python_rollback_visibility_ready": True,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
        },
        "observation": observation,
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


def test_live_observation_can_satisfy_no_dual_duplicate_closeout_gate_only():
    module = _load_module()
    summary = _summary(
        module,
        no_dual_closeout_observation_summary=_observation_summary(),
    )

    assert summary["checks"]["no_dual_closeout_live_observation"] == {
        "queue_drain_no_dual_consumer_observation_ready": True,
        "restore_executor_live_handoff_ready": True,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
        "live_observation_field_shape_ready": True,
        "live_observation_nonclaims_preserved": True,
    }
    assert summary["no_dual_closeout_after_rollback_gates"][
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready"
    ] is True
    assert summary["no_dual_closeout_after_rollback_gates"][
        "rollback_after_rust_restore_effects_ready"
    ] is False
    assert summary["no_dual_closeout_after_rollback_gates"][
        "storage_artifact_handoff_ready"
    ] is False
    assert summary["no_dual_closeout_after_rollback_gates"][
        "broad_public_api_cutover_ready"
    ] is False


def test_live_observation_with_python_closeout_writer_does_not_satisfy_gate():
    module = _load_module()
    observation = _observation_summary()["observation"]
    observation["async_job_closeout_writer"] = "python"
    summary = _summary(
        module,
        no_dual_closeout_observation_summary=_observation_summary(
            observation=observation
        ),
    )

    assert summary["checks"]["no_dual_closeout_live_observation"][
        "live_observation_field_shape_ready"
    ] is False
    assert summary["no_dual_closeout_after_rollback_gates"][
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready"
    ] is False


def test_live_observation_without_nonclaims_does_not_satisfy_gate():
    module = _load_module()
    summary = _summary(
        module,
        no_dual_closeout_observation_summary=_observation_summary(
            non_claims=["Storage handoff is complete."]
        ),
    )

    assert summary["checks"]["no_dual_closeout_live_observation"][
        "live_observation_nonclaims_preserved"
    ] is False
    assert summary["no_dual_closeout_after_rollback_gates"][
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready"
    ] is False


def test_missing_no_dual_consumer_source_fails_queue_no_dual_gate():
    module = _load_module()
    handoff = (
        REPO_ROOT / "rust/crates/api-shell/src/worker_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        worker_handoff_evidence_rs=handoff.replace(
            "rust_consumer_single_owner",
            "rust_single_owner_removed",
        ),
    )

    assert summary["checks"]["queue_no_dual_sources"][
        "worker_handoff_observation_shape_requires_zero_queues_and_single_owner"
    ] is False
    assert summary["stop_line"]["queue_no_dual_sources_ready"] is False


def test_missing_duplicate_closeout_identity_fails_duplicate_closeout_gate():
    module = _load_module()
    closeout = (
        REPO_ROOT / "rust/crates/api-shell/src/restore_closeout_plan.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_closeout_plan_rs=closeout.replace(
            "plan_restore_runtime_closeout_for_task_echoes_restore_task_identity",
            "plan_restore_runtime_closeout_for_task_identity_removed",
        ),
    )

    assert summary["checks"]["duplicate_closeout_sources"][
        "closeout_plan_echoes_restore_task_identity_and_preserves_success_result"
    ] is False
    assert summary["stop_line"]["duplicate_closeout_sources_ready"] is False


def test_acceptance_shape_must_require_no_dual_duplicate_closeout_item():
    module = _load_module()
    acceptance = (
        REPO_ROOT
        / "scripts/audit_backend_rust_restore_after_effects_rollback_acceptance.py"
    ).read_text()
    summary = _summary(
        module,
        acceptance_audit=acceptance.replace(
            '"id": "no_dual_consumer_or_duplicate_closeout_after_rollback"',
            '"id": "no_dual_closeout_removed"',
        ),
    )

    assert summary["checks"]["acceptance_shape"][
        "after_effects_acceptance_requires_no_dual_duplicate_closeout_item"
    ] is False
    assert summary["stop_line"][
        "after_effects_acceptance_links_no_dual_closeout_ready"
    ] is False


def test_missing_same_effects_visibility_dependency_fails_dependency_gate():
    module = _load_module()
    same_effects = (
        REPO_ROOT
        / "scripts/audit_backend_rust_restore_same_effects_python_rollback_visibility_truth.py"
    ).read_text()
    summary = _summary(
        module,
        same_effects_visibility_audit=same_effects.replace(
            '"python_visible_upload_paths"',
            '"python_visible_upload_paths_removed"',
        ),
    )

    assert summary["checks"]["same_effects_visibility_dependency"][
        "same_effects_visibility_packet_is_available_before_no_dual_claims"
    ] is False
    assert summary["stop_line"]["same_effects_visibility_dependency_ready"] is False


def test_missing_false_live_gate_fails_docs_index():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready=false",
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready=true",
        ),
    )

    assert summary["checks"]["docs"][
        "verification_indexes_no_dual_closeout_command_and_false_live_gates"
    ] is False
    assert summary["stop_line"]["docs_index_ready"] is False


def test_missing_rollback_policy_live_false_gate_fails_queue_gate():
    module = _load_module()
    rollback_policy = (
        REPO_ROOT / "scripts/audit_backend_rust_restore_rollback_policy_truth.py"
    ).read_text()
    summary = _summary(
        module,
        restore_rollback_policy_audit=rollback_policy.replace(
            '"queue_drain_no_dual_consumer_observation_ready": False',
            '"queue_drain_no_dual_consumer_observation_ready": True',
        ),
    )

    assert summary["checks"]["queue_no_dual_sources"][
        "restore_rollback_policy_audit_keeps_queue_drain_and_executor_handoff_false"
    ] is False
    assert summary["stop_line"]["queue_no_dual_sources_ready"] is False


def test_readiness_source_must_keep_false_handoff_gates():
    module = _load_module()
    readiness = (
        REPO_ROOT
        / "rust/crates/api-shell/src/restore_no_dual_closeout_readiness.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_no_dual_closeout_readiness_rs=readiness.replace(
            "broad_public_api_cutover_ready: false",
            "broad_public_api_cutover_ready: true",
        ),
    )

    assert summary["checks"]["restore_no_dual_closeout_readiness"][
        "false_handoff_gates_preserved"
    ] is False
    assert summary["restore_no_dual_closeout_readiness"][
        "restore_no_dual_closeout_readiness_ready"
    ] is False
    assert summary["stop_line"]["restore_no_dual_closeout_readiness_ready"] is False
    assert summary["stop_line"][
        "restore_no_dual_closeout_after_rollback_truth_ready"
    ] is False


def test_readiness_probe_must_expose_required_proof_flags():
    module = _load_module()
    probe = (
        REPO_ROOT
        / "rust/crates/api-shell/src/bin/restore_no_dual_closeout_readiness_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        restore_no_dual_closeout_readiness_probe_rs=probe.replace(
            "--executor-handoff-proof",
            "--live-executor-reference",
        ),
    )

    assert summary["checks"]["restore_no_dual_closeout_readiness"][
        "probe_ready"
    ] is False
    assert summary["restore_no_dual_closeout_readiness"][
        "restore_no_dual_closeout_readiness_ready"
    ] is False
    assert summary["stop_line"]["restore_no_dual_closeout_readiness_ready"] is False
