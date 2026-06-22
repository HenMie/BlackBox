from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_runtime_job_queue_contract_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_runtime_job_queue_contract_truth",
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
        "config_rs": (REPO_ROOT / "rust/crates/api-shell/src/config.rs").read_text(),
        "runtime_job_queue_contracts_probe_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/runtime_job_queue_contracts_probe.rs"
        ).read_text(),
        "runtime_job_queue_fixture": (
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/runtime_job_queue_contracts.json"
        ).read_text(),
        "backend_config": (REPO_ROOT / "backend/app/config.py").read_text(),
        "reliable_queue_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/reliable_queue.rs"
        ).read_text(),
        "reliable_queue_redis_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/reliable_queue_redis.rs"
        ).read_text(),
        "scheduler_lock_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/scheduler_lock.rs"
        ).read_text(),
        "scheduler_lock_redis_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/scheduler_lock_redis.rs"
        ).read_text(),
        "error_log_cleanup_plan_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/error_log_cleanup_plan.rs"
        ).read_text(),
        "error_log_cleanup_handoff_evidence_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/error_log_cleanup_handoff_evidence.rs"
        ).read_text(),
        "worker_owner_flip_guard_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/worker_owner_flip_guard.rs"
        ).read_text(),
        "worker_handoff_evidence_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/worker_handoff_evidence.rs"
        ).read_text(),
        "memory_rebuild_table_fill_handoff_evidence_rs": (
            REPO_ROOT
            / "rust/crates/api-shell/src/memory_rebuild_table_fill_handoff_evidence.rs"
        ).read_text(),
        "scheduler_handoff_evidence_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/scheduler_handoff_evidence.rs"
        ).read_text(),
        "moments_diary_worker_contracts_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/moments_diary_worker_contracts.rs"
        ).read_text(),
        "candidate_write_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
        ).read_text(),
        "app_rs": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "observability_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/observability.rs"
        ).read_text(),
        "main_rs": (REPO_ROOT / "rust/crates/api-shell/src/main.rs").read_text(),
        "taskiq_broker": (REPO_ROOT / "backend/app/taskiq_broker.py").read_text(),
        "taskiq_scheduler": (REPO_ROOT / "backend/app/taskiq_scheduler.py").read_text(),
        "backup_service": (REPO_ROOT / "backend/app/services/backup.py").read_text(),
        "backup_router": (REPO_ROOT / "backend/app/routers/backup.py").read_text(),
        "admin_router": (REPO_ROOT / "backend/app/routers/admin.py").read_text(),
        "memory_router": (REPO_ROOT / "backend/app/routers/memory.py").read_text(),
        "moments_router": (REPO_ROOT / "backend/app/routers/moments.py").read_text(),
        "diary_service": (REPO_ROOT / "backend/app/services/diary.py").read_text(),
        "moments_service": (REPO_ROOT / "backend/app/services/moments.py").read_text(),
        "memory_rebuild_service": (
            REPO_ROOT / "backend/app/services/memory_rebuild.py"
        ).read_text(),
        "backup_restore_service": (
            REPO_ROOT / "backend/app/services/backup_restore.py"
        ).read_text(),
        "error_log_service": (
            REPO_ROOT / "backend/app/services/error_log.py"
        ).read_text(),
        "rust_candidate_write_py": (
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        "rag_writeback_service": (
            REPO_ROOT / "backend/app/services/rag/writeback.py"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "env_example": (REPO_ROOT / ".env.example").read_text(),
        "env_dev_example": (REPO_ROOT / ".env.dev.example").read_text(),
        "dockerfile": (REPO_ROOT / "Dockerfile").read_text(),
        "docker_compose": (REPO_ROOT / "docker-compose.yml").read_text(),
        "docker_entrypoint": (REPO_ROOT / "docker-entrypoint-rust.sh").read_text(),
        "makefile": (REPO_ROOT / "Makefile").read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_runtime_job_queue_contract_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "runtime_job_queue_contract_catalog_ready": True,
        "runtime_job_queue_contracts_probe_ready": True,
        "reliable_queue_scaffold_source_ready": True,
        "reliable_queue_redis_adapter_source_ready": True,
        "scheduler_lock_scaffold_source_ready": True,
        "scheduler_lock_redis_adapter_source_ready": True,
        "error_log_cleanup_plan_source_ready": True,
        "error_log_cleanup_handoff_evidence_ready": True,
        "worker_owner_flip_guard_ready": True,
        "worker_handoff_evidence_ready": True,
        "memory_rebuild_table_fill_handoff_evidence_ready": True,
        "scheduler_handoff_evidence_ready": True,
        "moments_diary_worker_contracts_source_ready": True,
        "candidate_write_queue_source_ready": True,
        "rust_parity_surface_ready": True,
        "python_taskiq_runtime_truth_ready": True,
        "env_examples_ready": True,
        "maintenance_worker_runtime_wiring_ready": True,
        "moments_diary_worker_drill_runtime_wiring_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "runtime_job_queue_contract_truth_ready": True,
    }
    assert (
        "runtime job queue contract truth is now explicit and executable"
        in summary["conclusion"].lower()
    )
    assert summary["runtime_job_queue_handoff_current"] == {
        "runtime_job_queue_handoff_current_ready": False,
        "all_runtime_domains_handoff_ready": False,
        "reliable_queue_production_ready": False,
        "scheduler_handoff_current_ready": False,
        "runtime_job_queue_dependency_chain_ready": False,
        "runtime_job_queue_nonclaims_preserved": False,
    }
    assert summary["details"]["runtime_job_queue_contract_catalog"][
        "scoped_rust_owned_runtime_lanes_record_rollback_policy_and_target"
    ] is True
    assert summary["details"]["moments_diary_worker_contracts"][
        "worker_contracts_bind_closeout_readiness_to_manual_generation_primitives"
    ] is True


def test_runtime_job_queue_contract_probe_is_checked_as_executable_evidence():
    module = _load_module()
    summary = _summary(module)

    assert summary["files"]["runtime_job_queue_contracts_probe_rs"] == (
        "rust/crates/api-shell/src/bin/runtime_job_queue_contracts_probe.rs"
    )
    assert summary["stop_line"]["runtime_job_queue_contracts_probe_ready"] is True
    assert summary["details"]["runtime_job_queue_contracts_probe"] == {
        "probe_materializes_runtime_job_queue_contracts_json": True,
        "probe_supports_compact_machine_readable_output": True,
        "probe_round_trip_tests_bind_to_library_contracts": True,
        "probe_stays_below_runtime_handoff": True,
    }


def test_runtime_job_queue_contract_probe_missing_round_trip_gate_fails_audit():
    module = _load_module()
    probe = (
        REPO_ROOT / "rust/crates/api-shell/src/bin/runtime_job_queue_contracts_probe.rs"
    ).read_text()
    summary = _summary(
        module,
        runtime_job_queue_contracts_probe_rs=probe.replace(
            "compact_probe_output_remains_parseable",
            "compact_probe_output_removed",
            1,
        ),
    )

    assert summary["stop_line"]["runtime_job_queue_contracts_probe_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_runtime_job_queue_contract_truth_requires_maintenance_runtime_role_wiring():
    module = _load_module()
    compose = (REPO_ROOT / "docker-compose.yml").read_text()
    summary = _summary(
        module,
        docker_compose=compose.replace(
            "      BLACKBOX_RUST_ROLE: maintenance-worker\n",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["maintenance_worker_runtime_wiring_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_runtime_job_queue_contract_truth_requires_moments_diary_worker_drill_deploy_wiring():
    module = _load_module()
    compose = (REPO_ROOT / "docker-compose.yml").read_text()
    summary = _summary(
        module,
        docker_compose=compose.replace(
            'RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_ENABLED: "true"',
            'RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_ENABLED: "false"',
            1,
        ),
    )

    assert (
        summary["details"]["moments_diary_worker_drill_runtime_wiring"][
            "compose_exposes_moments_diary_worker_drill_services_with_stop_consuming_gates"
        ]
        is False
    )
    assert (
        summary["stop_line"]["moments_diary_worker_drill_runtime_wiring_ready"]
        is False
    )
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def _runtime_job_queue_handoff_summary(
    module,
    *,
    domain_overrides: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    runtime_domains = {
        domain: {
            "ready": True,
            "evidence_ref": f"runtime-job-queue/{idx}.json",
        }
        for idx, domain in enumerate(module.EXPECTED_DOMAINS)
    }
    if domain_overrides:
        for domain, overrides in domain_overrides.items():
            runtime_domains[domain].update(overrides)
    return {
        "runtime_domains": runtime_domains,
        "reliable_queue_production_integration": {
            "ready": True,
            "evidence_ref": "runtime-job-queue/reliable-queue-production.json",
        },
        "scheduler_handoff": {
            "ready": True,
            "evidence_ref": "runtime-job-queue/scheduler-handoff.json",
        },
        "stop_line": stop_line
        or {
            "runtime_job_queue_contract_truth_ready": True,
            "python_old_consumers_shutdown_ready": True,
            "queue_drain_observed": True,
            "no_dual_consumer_ready": True,
            "in_flight_rollback_policy_ready": True,
            "rollback_target_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove route-family owner transfer.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
    }


def test_runtime_job_queue_handoff_summary_can_satisfy_handoff_only():
    module = _load_module()
    summary = _summary(
        module,
        runtime_job_queue_handoff_summary=_runtime_job_queue_handoff_summary(module),
    )

    assert summary["runtime_job_queue_handoff_current"] == {
        "runtime_job_queue_handoff_current_ready": True,
        "all_runtime_domains_handoff_ready": True,
        "reliable_queue_production_ready": True,
        "scheduler_handoff_current_ready": True,
        "runtime_job_queue_dependency_chain_ready": True,
        "runtime_job_queue_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is True
    assert "does not prove runtime/scheduler handoff" in summary["conclusion"]


def test_runtime_job_queue_handoff_summary_rejects_missing_domain_evidence():
    module = _load_module()
    summary = _summary(
        module,
        runtime_job_queue_handoff_summary=_runtime_job_queue_handoff_summary(
            module,
            domain_overrides={
                "restore_artifact_execute": {"ready": True, "evidence_ref": ""}
            },
        ),
    )

    assert summary["runtime_job_queue_handoff_current"][
        "all_runtime_domains_handoff_ready"
    ] is False
    assert summary["runtime_job_queue_handoff_current"][
        "runtime_job_queue_handoff_current_ready"
    ] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is True


def test_runtime_job_queue_handoff_summary_rejects_missing_no_dual_dependency():
    module = _load_module()
    summary = _summary(
        module,
        runtime_job_queue_handoff_summary=_runtime_job_queue_handoff_summary(
            module,
            stop_line={
                "runtime_job_queue_contract_truth_ready": True,
                "python_old_consumers_shutdown_ready": True,
                "queue_drain_observed": True,
                "no_dual_consumer_ready": False,
                "in_flight_rollback_policy_ready": True,
                "rollback_target_ready": True,
            },
        ),
    )

    assert summary["runtime_job_queue_handoff_current"][
        "runtime_job_queue_dependency_chain_ready"
    ] is False
    assert summary["runtime_job_queue_handoff_current"][
        "runtime_job_queue_handoff_current_ready"
    ] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is True


def test_runtime_job_queue_handoff_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        runtime_job_queue_handoff_summary=_runtime_job_queue_handoff_summary(
            module,
            non_claims=[
                "Runtime job queue handoff proves broad public /api cutover."
            ],
        ),
    )

    assert summary["runtime_job_queue_handoff_current"][
        "runtime_job_queue_nonclaims_preserved"
    ] is False
    assert summary["runtime_job_queue_handoff_current"][
        "runtime_job_queue_handoff_current_ready"
    ] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is True


def test_readme_missing_runtime_job_queue_probe_reference_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`runtime_job_queue_contracts_probe.rs`,",
            "`runtime_job_queue_contracts_probe_removed.rs`,",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_verification_evidence_missing_runtime_job_queue_probe_reference_fails_audit():
    module = _load_module()
    evidence = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    summary = _summary(
        module,
        verification_evidence=evidence.replace(
            "runtime_job_queue_contracts_probe.rs",
            "runtime_job_queue_contracts_probe_removed.rs",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_fixture_missing_in_flight_policy_fails_audit():
    module = _load_module()
    fixture = (
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/runtime_job_queue_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        runtime_job_queue_fixture=fixture.replace(
            "active Rust export job_id finishes",
            "export rollback policy removed",
            1,
        ),
    )

    assert summary["stop_line"]["runtime_job_queue_contract_catalog_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_fixture_missing_scoped_rust_runtime_rollback_target_fails_audit():
    module = _load_module()
    fixture = (
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/runtime_job_queue_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        runtime_job_queue_fixture=fixture.replace(
            "Python memory_writeback_finalize_task opt-in rollback fallback",
            "Python finalize rollback notes",
            1,
        ),
    )

    assert summary["details"]["runtime_job_queue_contract_catalog"][
        "scoped_rust_owned_runtime_lanes_record_rollback_policy_and_target"
    ] is False
    assert summary["stop_line"]["runtime_job_queue_contract_catalog_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_fixture_missing_scheduler_handoff_stop_line_fails_audit():
    module = _load_module()
    fixture = (
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/runtime_job_queue_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        runtime_job_queue_fixture=fixture.replace(
            "does not transfer scheduler ownership",
            "scheduler handoff details are elsewhere",
            1,
        ),
    )

    assert summary["stop_line"]["runtime_job_queue_contract_catalog_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_scheduler_handoff_source_missing_no_dual_observation_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_handoff_evidence_rs=source.replace(
            "&& observation.same_schedule_key_checked",
            "&& true /* removed same schedule key check */",
            1,
        ),
    )

    assert summary["stop_line"]["scheduler_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_scheduler_handoff_source_missing_no_dual_builder_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_handoff_evidence_rs=source.replace(
            "pub fn build_scheduler_no_dual_observation(",
            "fn build_scheduler_no_dual_observation_removed(",
            1,
        ),
    )

    assert summary["stop_line"]["scheduler_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_scheduler_handoff_source_missing_no_dual_builder_derivation_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_handoff_evidence_rs=source.replace(
            "schedule_key: uniqueness.schedule_key.clone()",
            'schedule_key: "manual-schedule-key".to_string()',
            1,
        ),
    )

    assert summary["stop_line"]["scheduler_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_scheduler_handoff_source_missing_no_dual_schedule_binding_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_handoff_evidence_rs=source.replace(
            "&& observation.schedule_key == uniqueness.schedule_key",
            "&& true /* removed no-dual schedule binding */",
            1,
        ),
    )

    assert summary["stop_line"]["scheduler_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_scheduler_handoff_source_missing_no_dual_lock_binding_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_handoff_evidence_rs=source.replace(
            "&& observation.lock_key == uniqueness.lock_key",
            "&& true /* removed no-dual lock binding */",
            1,
        ),
    )

    assert summary["stop_line"]["scheduler_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_scheduler_handoff_source_missing_uniqueness_domain_binding_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_handoff_evidence_rs=source.replace(
            "&& observation.domain == domain",
            "&& true /* removed domain binding */",
            1,
        ),
    )

    assert summary["stop_line"]["scheduler_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_scheduler_handoff_source_missing_redis_owner_probe_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_handoff_evidence_rs=source.replace(
            "&& observation.duplicate_probe_current_owner_id == observation.rust_scheduler_owner_id",
            "&& true /* removed duplicate owner probe check */",
            1,
        ),
    )

    assert summary["stop_line"]["scheduler_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_scheduler_handoff_source_missing_owner_checked_release_field_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_handoff_evidence_rs=source.replace(
            "    pub owner_checked_release_evidence: String,\n",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["scheduler_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_scheduler_handoff_source_missing_owner_checked_release_guard_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_handoff_evidence_rs=source.replace(
            ") && has_evidence(&input.owner_checked_release_evidence)",
            ")",
            1,
        ),
    )

    assert summary["stop_line"]["scheduler_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_scheduler_handoff_source_requires_identity_material_refs():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_handoff_evidence_rs=source.replace(
            "!value.trim().is_empty() && has_identity_material(value)",
            "!value.trim().is_empty()",
            1,
        ),
    )

    assert summary["details"]["scheduler_handoff_evidence"][
        "scheduler_handoff_evidence_maps_to_owner_flip_guard_inputs"
    ] is False
    assert summary["stop_line"]["scheduler_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_scheduler_handoff_source_requires_material_uniqueness_evidence_ref():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_handoff_evidence_rs=source.replace(
            "|| !has_identity_material(&evidence_ref)",
            "|| false",
            1,
        ),
    )

    assert summary["details"]["scheduler_handoff_evidence"][
        "scheduler_handoff_evidence_requires_live_uniqueness_observation"
    ] is False
    assert summary["stop_line"]["scheduler_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_scheduler_handoff_source_requires_material_no_dual_evidence_ref():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_handoff_evidence_rs=source.replace(
            (
                "if evidence_ref.trim().is_empty() || !has_identity_material(&evidence_ref) {\n"
                "        return Err(SchedulerNoDualObservationBuildError::MissingEvidenceRef);\n"
                "    }"
            ),
            (
                "if evidence_ref.trim().is_empty() || false {\n"
                "        return Err(SchedulerNoDualObservationBuildError::MissingEvidenceRef);\n"
                "    }"
            ),
            1,
        ),
    )

    assert summary["details"]["scheduler_handoff_evidence"][
        "scheduler_handoff_evidence_builder_derives_no_dual_from_uniqueness_observation"
    ] is False
    assert summary["stop_line"]["scheduler_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_scheduler_handoff_source_missing_explicit_rollback_target_strategy_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_handoff_evidence_rs=source.replace(
            "scheduler_rollback_target_strategy(&input.rollback_target_evidence).is_some()",
            "true",
            1,
        ),
    )

    assert summary["details"]["scheduler_handoff_evidence"][
        "scheduler_handoff_evidence_maps_to_owner_flip_guard_inputs"
    ] is False
    assert summary["stop_line"]["scheduler_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False

def test_table_fill_handoff_source_missing_queue_partition_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT
        / "rust/crates/api-shell/src/memory_rebuild_table_fill_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        memory_rebuild_table_fill_handoff_evidence_rs=source.replace(
            "observation.rust_processing_queue_depth == 0",
            "observation.rust_processing_queue_depth <= 999",
            1,
        ),
    )

    assert (
        summary["stop_line"]["memory_rebuild_table_fill_handoff_evidence_ready"]
        is False
    )
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_table_fill_handoff_source_requires_identity_material_refs():
    module = _load_module()
    source = (
        REPO_ROOT
        / "rust/crates/api-shell/src/memory_rebuild_table_fill_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        memory_rebuild_table_fill_handoff_evidence_rs=source.replace(
            "!value.trim().is_empty() && has_identity_material(value)",
            "!value.trim().is_empty()",
            1,
        ),
    )

    assert summary["details"]["memory_rebuild_table_fill_handoff_evidence"][
        "table_fill_handoff_evidence_maps_to_owner_flip_guard_inputs"
    ] is False
    assert (
        summary["stop_line"]["memory_rebuild_table_fill_handoff_evidence_ready"]
        is False
    )
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_table_fill_handoff_source_requires_material_queue_partition_evidence_ref():
    module = _load_module()
    source = (
        REPO_ROOT
        / "rust/crates/api-shell/src/memory_rebuild_table_fill_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        memory_rebuild_table_fill_handoff_evidence_rs=source.replace(
            "|| !has_identity_material(&evidence_ref)",
            "|| false",
            1,
        ),
    )

    assert summary["details"]["memory_rebuild_table_fill_handoff_evidence"][
        "table_fill_handoff_evidence_requires_queue_partition_observation"
    ] is False
    assert (
        summary["stop_line"]["memory_rebuild_table_fill_handoff_evidence_ready"]
        is False
    )
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_table_fill_handoff_source_missing_explicit_rollback_strategy_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT
        / "rust/crates/api-shell/src/memory_rebuild_table_fill_handoff_evidence.rs"
    ).read_text()
    needle = (
        "memory_rebuild_table_fill_rollback_policy_strategy(\n"
        "                &input.in_flight_rollback_policy_evidence,\n"
        "            )\n"
        "            .is_some()"
    )
    summary = _summary(
        module,
        memory_rebuild_table_fill_handoff_evidence_rs=source.replace(
            needle,
            "true",
            1,
        ),
    )

    assert summary["details"]["memory_rebuild_table_fill_handoff_evidence"][
        "table_fill_handoff_evidence_maps_to_owner_flip_guard_inputs"
    ] is False
    assert (
        summary["stop_line"]["memory_rebuild_table_fill_handoff_evidence_ready"]
        is False
    )
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_table_fill_handoff_source_missing_explicit_rollback_target_strategy_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT
        / "rust/crates/api-shell/src/memory_rebuild_table_fill_handoff_evidence.rs"
    ).read_text()
    needle = (
        "memory_rebuild_table_fill_rollback_target_strategy(\n"
        "                &input.mode,\n"
        "                &input.rollback_target_evidence,\n"
        "            )\n"
        "            .is_some()"
    )
    summary = _summary(
        module,
        memory_rebuild_table_fill_handoff_evidence_rs=source.replace(
            needle,
            "true",
            1,
        ),
    )

    assert summary["details"]["memory_rebuild_table_fill_handoff_evidence"][
        "table_fill_handoff_evidence_requires_explicit_rollback_target_strategy"
    ] is False
    assert (
        summary["stop_line"]["memory_rebuild_table_fill_handoff_evidence_ready"]
        is False
    )
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_source_missing_dual_completion_field_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/runtime_job_queue_contracts.rs"
    ).read_text()
    summary = _summary(
        module,
        runtime_job_queue_contracts_rs=source.replace(
            "pub dual_completion_window: String,",
            "pub removed_dual_completion_window: String,",
            1,
        ),
    )

    assert summary["stop_line"]["runtime_job_queue_contract_catalog_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_fixture_missing_restore_rust_default_stop_line_fails_audit():
    module = _load_module()
    fixture = (
        REPO_ROOT
        / "backend/tests/fixtures/rust_parity/runtime_job_queue_contracts.json"
    ).read_text()
    summary = _summary(
        module,
        runtime_job_queue_fixture=fixture.replace(
            "default exact restore trigger emits rust.restore.execute",
            "restore trigger details are elsewhere",
            1,
        ),
    )

    assert summary["stop_line"]["runtime_job_queue_contract_catalog_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_backend_config_missing_backup_export_restore_emitter_gate_fails_audit():
    module = _load_module()
    config = (REPO_ROOT / "backend/app/config.py").read_text()
    summary = _summary(
        module,
        backend_config=config.replace(
            "PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED: bool = False",
            "PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED: bool = True",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_backend_config_missing_moments_emitter_gate_fails_audit():
    module = _load_module()
    config = (REPO_ROOT / "backend/app/config.py").read_text()
    summary = _summary(
        module,
        backend_config=config.replace(
            "PYTHON_MOMENTS_EMITTER_ENABLED: bool = False",
            "PYTHON_MOMENTS_EMITTER_ENABLED: bool = True",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_backend_config_reenables_error_log_cleanup_worker_gate_fails_audit():
    module = _load_module()
    config = (REPO_ROOT / "backend/app/config.py").read_text()
    summary = _summary(
        module,
        backend_config=config.replace(
            "PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED: bool = False",
            "PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED: bool = True",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_backend_config_reenables_error_log_cleanup_emitter_gate_fails_audit():
    module = _load_module()
    config = (REPO_ROOT / "backend/app/config.py").read_text()
    summary = _summary(
        module,
        backend_config=config.replace(
            "PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED: bool = False",
            "PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED: bool = True",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_runtime_metrics_missing_queue_depth_probe_fails_audit():
    module = _load_module()
    app_rs = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        app_rs=app_rs.replace('redis::cmd("LLEN")', 'redis::cmd("GET")', 3),
    )

    assert summary["stop_line"]["rust_parity_surface_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_runtime_metrics_missing_processing_queue_depth_probe_fails_audit():
    module = _load_module()
    app_rs = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        app_rs=app_rs.replace(
            "metric.processing_queue_depth = Some(processing_queue_depth)",
            "metric.processing_depth_removed = Some(processing_queue_depth)",
            1,
        ),
    )

    assert summary["stop_line"]["rust_parity_surface_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_runtime_metrics_missing_processing_deadline_depth_probe_fails_audit():
    module = _load_module()
    app_rs = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        app_rs=app_rs.replace('redis::cmd("ZCARD")', 'redis::cmd("GET")', 1),
    )

    assert summary["stop_line"]["rust_parity_surface_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_runtime_metrics_missing_processing_deadline_depth_assignment_fails_audit():
    module = _load_module()
    app_rs = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        app_rs=app_rs.replace(
            "metric.processing_deadline_depth = Some(processing_deadline_depth)",
            "metric.processing_deadline_removed = Some(processing_deadline_depth)",
            1,
        ),
    )

    assert summary["stop_line"]["rust_parity_surface_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_runtime_metrics_missing_scheduler_lock_probe_fails_audit():
    module = _load_module()
    app_rs = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        app_rs=app_rs.replace('redis::cmd("KEYS")', 'redis::cmd("GET")', 1),
    )

    assert summary["stop_line"]["rust_parity_surface_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_runtime_metrics_missing_python_runtime_gate_metrics_fails_audit():
    module = _load_module()
    app_rs = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        app_rs=app_rs.replace("python_runtime_gates_from_env", "removed_python_runtime_gates"),
    )

    assert summary["stop_line"]["rust_parity_surface_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_runtime_metrics_missing_memory_writeback_split_gate_target_fails_audit():
    module = _load_module()
    observability_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/observability.rs"
    ).read_text()
    summary = _summary(
        module,
        observability_rs=observability_rs.replace(
            "memory_writeback_execute_rollback_fallback",
            "memory_writeback_execute_removed",
            1,
        ),
    )

    assert summary["stop_line"]["rust_parity_surface_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_runtime_metrics_missing_memory_rebuild_vectors_gate_target_fails_audit():
    module = _load_module()
    observability_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/observability.rs"
    ).read_text()
    summary = _summary(
        module,
        observability_rs=observability_rs.replace(
            "memory_rebuild_vectors_rollback_fallback",
            "memory_rebuild_vectors_removed",
            1,
        ),
    )

    assert summary["stop_line"]["rust_parity_surface_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_handoff_evaluator_missing_worker_gate_fails_audit():
    module = _load_module()
    app_rs = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        app_rs=app_rs.replace(
            "worker handoff evaluation is only exposed in candidate_write mode",
            "worker handoff evaluation is exposed in candidate_write mode",
            1,
        ),
    )

    assert summary["stop_line"]["rust_parity_surface_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_backend_config_missing_memory_writeback_split_gates_fails_audit():
    module = _load_module()
    config = (REPO_ROOT / "backend/app/config.py").read_text()
    summary = _summary(
        module,
        backend_config=config.replace(
            "PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED: bool = False",
            "PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED: bool = True",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_backend_config_reenables_memory_rebuild_worker_gate_fails_audit():
    module = _load_module()
    config = (REPO_ROOT / "backend/app/config.py").read_text()
    summary = _summary(
        module,
        backend_config=config.replace(
            "PYTHON_MEMORY_REBUILD_WORKER_ENABLED: bool = False",
            "PYTHON_MEMORY_REBUILD_WORKER_ENABLED: bool = True",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_backend_config_reenables_memory_rebuild_vectors_gate_fails_audit():
    module = _load_module()
    config = (REPO_ROOT / "backend/app/config.py").read_text()
    summary = _summary(
        module,
        backend_config=config.replace(
            "PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED: bool = False",
            "PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED: bool = True",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_backend_config_missing_memory_rebuild_emitter_gate_fails_audit():
    module = _load_module()
    config = (REPO_ROOT / "backend/app/config.py").read_text()
    summary = _summary(
        module,
        backend_config=config.replace(
            "PYTHON_MEMORY_REBUILD_EMITTER_ENABLED: bool = False",
            "PYTHON_MEMORY_REBUILD_EMITTER_ENABLED: bool = True",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_backend_config_reenables_backup_export_worker_gate_fails_audit():
    module = _load_module()
    config = (REPO_ROOT / "backend/app/config.py").read_text()
    summary = _summary(
        module,
        backend_config=config.replace(
            "PYTHON_EXPORT_WORKER_ENABLED: bool = False",
            "PYTHON_EXPORT_WORKER_ENABLED: bool = True",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_backend_config_missing_moments_diary_worker_gates_fails_audit():
    module = _load_module()
    config = (REPO_ROOT / "backend/app/config.py").read_text()
    summary = _summary(
        module,
        backend_config=config.replace(
            "PYTHON_MOMENTS_WORKER_ENABLED: bool = False",
            "PYTHON_MOMENTS_WORKER_ENABLED: bool = True",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_error_log_service_missing_cleanup_worker_gate_fails_audit():
    module = _load_module()
    error_log = (REPO_ROOT / "backend/app/services/error_log.py").read_text()
    summary = _summary(
        module,
        error_log_service=error_log.replace(
            "if not settings.PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED:",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_error_log_service_missing_candidate_write_worker_skip_fails_audit():
    module = _load_module()
    error_log = (REPO_ROOT / "backend/app/services/error_log.py").read_text()
    summary = _summary(
        module,
        error_log_service=error_log.replace(
            "if rust_candidate_write_enabled():",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_admin_cleanup_router_missing_candidate_write_delegation_fails_audit():
    module = _load_module()
    admin_router = (REPO_ROOT / "backend/app/routers/admin.py").read_text()
    summary = _summary(
        module,
        admin_router=admin_router.replace(
            "if rust_candidate_write_enabled():",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_rag_writeback_missing_python_worker_gate_fails_audit():
    module = _load_module()
    rag_writeback = (REPO_ROOT / "backend/app/services/rag/writeback.py").read_text()
    summary = _summary(
        module,
        rag_writeback_service=rag_writeback.replace(
            "if not settings.PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED:",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_rag_writeback_missing_python_finalize_worker_gate_fails_audit():
    module = _load_module()
    rag_writeback = (REPO_ROOT / "backend/app/services/rag/writeback.py").read_text()
    summary = _summary(
        module,
        rag_writeback_service=rag_writeback.replace(
            "if not settings.PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED:",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_memory_rebuild_missing_python_vectors_worker_gate_fails_audit():
    module = _load_module()
    memory_rebuild = (REPO_ROOT / "backend/app/services/memory_rebuild.py").read_text()
    summary = _summary(
        module,
        memory_rebuild_service=memory_rebuild.replace(
            "not settings.PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED",
            "False",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_memory_rebuild_missing_python_table_fill_worker_gate_fails_audit():
    module = _load_module()
    memory_rebuild = (REPO_ROOT / "backend/app/services/memory_rebuild.py").read_text()
    summary = _summary(
        module,
        memory_rebuild_service=memory_rebuild.replace(
            "settings.PYTHON_MEMORY_REBUILD_WORKER_ENABLED",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_memory_router_missing_python_emitter_gate_fails_audit():
    module = _load_module()
    memory_router = (REPO_ROOT / "backend/app/routers/memory.py").read_text()
    summary = _summary(
        module,
        memory_router=memory_router.replace(
            "if not get_settings().PYTHON_MEMORY_REBUILD_EMITTER_ENABLED:",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_backup_restore_missing_python_emitter_gate_fails_audit():
    module = _load_module()
    backup_restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()
    summary = _summary(
        module,
        backup_restore_service=backup_restore.replace(
            "if not settings.PYTHON_MEMORY_REBUILD_EMITTER_ENABLED:",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_backup_router_missing_python_emitter_gate_fails_audit():
    module = _load_module()
    backup_router = (REPO_ROOT / "backend/app/routers/backup.py").read_text()
    summary = _summary(
        module,
        backup_router=backup_router.replace(
            "if not get_settings().PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED:",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_moments_router_missing_python_emitter_gate_fails_audit():
    module = _load_module()
    moments_router = (REPO_ROOT / "backend/app/routers/moments.py").read_text()
    summary = _summary(
        module,
        moments_router=moments_router.replace(
            "if not get_settings().PYTHON_MOMENTS_EMITTER_ENABLED:",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_backup_service_missing_export_worker_gate_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()
    summary = _summary(
        module,
        backup_service=backup_service.replace(
            "if not settings.PYTHON_EXPORT_WORKER_ENABLED:",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_moments_service_missing_worker_gate_fails_audit():
    module = _load_module()
    moments = (REPO_ROOT / "backend/app/services/moments.py").read_text()
    summary = _summary(
        module,
        moments_service=moments.replace(
            "if not settings.PYTHON_MOMENTS_WORKER_ENABLED:",
            "if False:",
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_diary_service_missing_worker_gate_fails_audit():
    module = _load_module()
    diary = (REPO_ROOT / "backend/app/services/diary.py").read_text()
    summary = _summary(
        module,
        diary_service=diary.replace(
            "if not settings.PYTHON_DIARY_WORKER_ENABLED:",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_missing_python_restore_taskiq_payload_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            'PYTHON_RESTORE_EXECUTE_TASK_NAME: &str = "app.services.backup:restore_user_task"',
            'PYTHON_RESTORE_EXECUTE_TASK_NAME: &str = "rust.restore.execute"',
            1,
        ),
    )

    assert summary["stop_line"]["candidate_write_queue_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_missing_invalid_processing_payload_dead_letter_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "InvalidArtifactWorkerDeadLetter", "RemovedArtifactWorkerDeadLetter"
        ),
    )

    assert summary["stop_line"]["candidate_write_queue_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_missing_artifact_processing_deadline_lane_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "ARTIFACT_WORKER_PROCESSING_DEADLINE_SUFFIX",
            "ARTIFACT_WORKER_PROCESSING_DEADLINE_REMOVED",
        ),
    )

    assert summary["stop_line"]["candidate_write_queue_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_missing_artifact_deadline_zrem_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace('redis.call("ZREM"', 'redis.call("ZCARD"'),
    )

    assert summary["stop_line"]["candidate_write_queue_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_missing_artifact_expired_requeue_script_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "REQUEUE_EXPIRED_PROCESSING_ARTIFACT_SCRIPT",
            "ARTIFACT_EXPIRED_PROCESSING_REQUEUE_REMOVED",
        ),
    )

    assert summary["stop_line"]["candidate_write_queue_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_missing_artifact_worker_requeue_loop_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "requeue_one_expired_backup_processing_payload",
            "backup_processing_requeue_removed",
        ),
    )

    assert summary["stop_line"]["candidate_write_queue_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_missing_moments_diary_claim_once_gate_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_ENABLED",
            "RUST_MOMENTS_DIARY_WORKER_CLAIM_ONCE_REMOVED",
        ),
    )

    assert summary["stop_line"]["candidate_write_queue_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_missing_moments_diary_claim_once_run_function_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "pub async fn run_moments_diary_worker_claim_once",
            "pub async fn run_moments_diary_worker_claim_removed",
            1,
        ),
    )

    assert summary["stop_line"]["candidate_write_queue_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_missing_moments_diary_dispose_once_gate_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_ENABLED",
            "RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_REMOVED",
        ),
    )

    assert summary["stop_line"]["candidate_write_queue_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_missing_moments_diary_dispose_once_run_function_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "pub async fn run_moments_diary_worker_dispose_once",
            "pub async fn run_moments_diary_worker_dispose_removed",
            1,
        ),
    )

    assert summary["stop_line"]["candidate_write_queue_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_missing_maintenance_cleanup_claim_once_gate_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "RUST_ERROR_LOG_CLEANUP_WORKER_CLAIM_ONCE_ENABLED",
            "RUST_ERROR_LOG_CLEANUP_WORKER_CLAIM_ONCE_REMOVED",
        ),
    )

    assert summary["stop_line"]["candidate_write_queue_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_missing_maintenance_cleanup_claim_once_run_function_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "pub async fn run_maintenance_error_log_cleanup_worker_claim_once",
            "pub async fn run_maintenance_error_log_cleanup_worker_claim_removed",
            1,
        ),
    )

    assert summary["stop_line"]["candidate_write_queue_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_missing_maintenance_cleanup_nonblocking_claim_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "try_dequeue_error_log_cleanup",
            "maintenance_nonblocking_claim_removed",
        ),
    )

    assert summary["stop_line"]["candidate_write_queue_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_missing_maintenance_cleanup_dispose_once_gate_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "RUST_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_ENABLED",
            "RUST_ERROR_LOG_CLEANUP_WORKER_DISPOSE_ONCE_REMOVED",
        ),
    )

    assert summary["stop_line"]["candidate_write_queue_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_missing_maintenance_cleanup_dispose_once_run_function_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "pub async fn run_maintenance_error_log_cleanup_worker_dispose_once",
            "pub async fn run_maintenance_error_log_cleanup_worker_dispose_removed",
            1,
        ),
    )

    assert summary["stop_line"]["candidate_write_queue_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_missing_maintenance_cleanup_dispose_failure_record_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "record_error_log_cleanup_failure",
            "maintenance_failure_record_removed",
        ),
    )

    assert summary["stop_line"]["candidate_write_queue_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_main_missing_moments_diary_claim_once_role_fails_audit():
    module = _load_module()
    main_rs = (REPO_ROOT / "rust/crates/api-shell/src/main.rs").read_text()
    summary = _summary(
        module,
        main_rs=main_rs.replace(
            'Some("moments-diary-worker-claim-once")',
            'Some("moments-diary-worker-claim-removed")',
            1,
        ),
    )

    assert summary["stop_line"]["rust_parity_surface_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_main_missing_moments_diary_dispose_once_role_fails_audit():
    module = _load_module()
    main_rs = (REPO_ROOT / "rust/crates/api-shell/src/main.rs").read_text()
    summary = _summary(
        module,
        main_rs=main_rs.replace(
            'Some("moments-diary-worker-dispose-once")',
            'Some("moments-diary-worker-dispose-removed")',
            1,
        ),
    )

    assert summary["stop_line"]["rust_parity_surface_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_main_missing_maintenance_cleanup_claim_once_role_fails_audit():
    module = _load_module()
    main_rs = (REPO_ROOT / "rust/crates/api-shell/src/main.rs").read_text()
    summary = _summary(
        module,
        main_rs=main_rs.replace(
            'Some("maintenance-error-log-cleanup-worker-claim-once")',
            'Some("maintenance-error-log-cleanup-worker-claim-removed")',
            1,
        ),
    )

    assert summary["stop_line"]["rust_parity_surface_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_main_missing_maintenance_cleanup_dispose_once_role_fails_audit():
    module = _load_module()
    main_rs = (REPO_ROOT / "rust/crates/api-shell/src/main.rs").read_text()
    summary = _summary(
        module,
        main_rs=main_rs.replace(
            'Some("maintenance-error-log-cleanup-worker-dispose-once")',
            'Some("maintenance-error-log-cleanup-worker-dispose-removed")',
            1,
        ),
    )

    assert summary["stop_line"]["rust_parity_surface_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_missing_cleanup_worker_dequeue_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "ErrorLogCleanupWorkerDequeue",
            "RemovedCleanupWorkerDequeued",
        ),
    )

    assert summary["stop_line"]["candidate_write_queue_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_missing_cleanup_expired_requeue_loop_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "requeue_one_expired_error_log_cleanup_processing_payload",
            "cleanup_processing_requeue_removed",
        ),
    )

    assert summary["stop_line"]["candidate_write_queue_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_candidate_write_missing_cleanup_ack_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "ack_error_log_cleanup",
            "ack_cleanup_removed",
        ),
    )

    assert summary["stop_line"]["candidate_write_queue_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_reliable_queue_missing_failure_reason_validation_fails_audit():
    module = _load_module()
    reliable_queue = (
        REPO_ROOT / "rust/crates/api-shell/src/reliable_queue.rs"
    ).read_text()
    summary = _summary(
        module,
        reliable_queue_rs=reliable_queue.replace(
            "validate_reliable_queue_failure_reason(&error)?;",
            "",
            1,
        ),
    )

    assert summary["details"]["reliable_queue_scaffold_source"][
        "failure_reason_validation_keeps_retry_dead_letter_diagnostics_explicit"
    ] is False
    assert summary["stop_line"]["reliable_queue_scaffold_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_reliable_queue_missing_live_lease_guard_fails_audit():
    module = _load_module()
    reliable_queue = (
        REPO_ROOT / "rust/crates/api-shell/src/reliable_queue.rs"
    ).read_text()
    summary = _summary(
        module,
        reliable_queue_rs=reliable_queue.replace(
            "validate_reliable_queue_live_lease",
            "validate_reliable_queue_stale_lease",
        ),
    )

    assert summary["details"]["reliable_queue_scaffold_source"][
        "pure_contract_types_cover_claim_ack_retry_dead_letter"
    ] is False
    assert summary["stop_line"]["reliable_queue_scaffold_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_reliable_queue_redis_missing_timed_ack_guard_fails_audit():
    module = _load_module()
    reliable_queue_redis = (
        REPO_ROOT / "rust/crates/api-shell/src/reliable_queue_redis.rs"
    ).read_text()
    summary = _summary(
        module,
        reliable_queue_redis_rs=reliable_queue_redis.replace(
            "build_redis_reliable_queue_ack_at",
            "build_redis_reliable_queue_stale_ack",
        ),
    )

    assert summary["details"]["reliable_queue_redis_adapter_source"][
        "redis_adapter_exposes_claim_ack_retry_dead_letter_plans"
    ] is False
    assert summary["stop_line"]["reliable_queue_redis_adapter_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_reliable_queue_scaffold_wired_to_redis_fails_audit():
    module = _load_module()
    reliable_queue = (
        REPO_ROOT / "rust/crates/api-shell/src/reliable_queue.rs"
    ).read_text()
    summary = _summary(
        module,
        reliable_queue_rs=reliable_queue + "\n// redis::cmd(\"BRPOP\") is not allowed here\n",
    )

    assert summary["stop_line"]["reliable_queue_scaffold_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_reliable_queue_redis_adapter_missing_claim_operation_fails_audit():
    module = _load_module()
    reliable_queue_redis = (
        REPO_ROOT / "rust/crates/api-shell/src/reliable_queue_redis.rs"
    ).read_text()
    summary = _summary(
        module,
        reliable_queue_redis_rs=reliable_queue_redis.replace(
            'redis.call("RPOPLPUSH"',
            'redis.call("RPOP"',
        ),
    )

    assert summary["stop_line"]["reliable_queue_redis_adapter_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_scheduler_lock_missing_observation_mismatch_guard_fails_audit():
    module = _load_module()
    scheduler_lock = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_lock.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_lock_rs=scheduler_lock.replace(
            "if existing.lock_key != lock_key {",
            "if false {",
            1,
        ),
    )

    assert summary["details"]["scheduler_lock_scaffold_source"][
        "pure_contract_types_cover_acquire_suppress_and_retry"
    ] is False
    assert summary["stop_line"]["scheduler_lock_scaffold_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_scheduler_lock_scaffold_wired_to_redis_fails_audit():
    module = _load_module()
    scheduler_lock = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_lock.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_lock_rs=scheduler_lock + "\n// redis::cmd(\"SET NX\") is not allowed here\n",
    )

    assert summary["stop_line"]["scheduler_lock_scaffold_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_scheduler_lock_redis_adapter_removing_set_nx_fails_audit():
    module = _load_module()
    scheduler_lock_redis = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_lock_redis.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_lock_redis_rs=scheduler_lock_redis.replace(
            ".arg(write.condition)",
            ".arg(\"XX\")",
            1,
        ),
    )

    assert summary["stop_line"]["scheduler_lock_redis_adapter_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_scheduler_lock_redis_adapter_removing_owner_checked_release_fails_audit():
    module = _load_module()
    scheduler_lock_redis = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_lock_redis.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_lock_redis_rs=scheduler_lock_redis.replace(
            "current_owner ~= ARGV[1]",
            "false",
            1,
        ),
    )

    assert summary["details"]["scheduler_lock_redis_adapter_source"][
        "redis_adapter_materializes_owner_checked_release_without_claiming_scheduler_transfer"
    ] is False
    assert summary["stop_line"]["scheduler_lock_redis_adapter_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_error_log_cleanup_plan_missing_stop_line_fails_audit():
    module = _load_module()
    cleanup_plan = (
        REPO_ROOT / "rust/crates/api-shell/src/error_log_cleanup_plan.rs"
    ).read_text()
    summary = _summary(
        module,
        error_log_cleanup_plan_rs=cleanup_plan.replace(
            "pub const ERROR_LOG_CLEANUP_PLAN_STOP_LINE: &str =",
            "pub const REMOVED_ERROR_LOG_CLEANUP_PLAN_STOP_LINE: &str =",
            1,
        ),
    )

    assert summary["stop_line"]["error_log_cleanup_plan_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_error_log_cleanup_plan_runtime_integration_fails_audit():
    module = _load_module()
    cleanup_plan = (
        REPO_ROOT / "rust/crates/api-shell/src/error_log_cleanup_plan.rs"
    ).read_text()
    summary = _summary(
        module,
        error_log_cleanup_plan_rs=cleanup_plan + "\nuse sqlx::PgPool;\n",
    )

    assert summary["details"]["error_log_cleanup_plan_source"][
        "cleanup_plan_has_no_direct_io_or_scheduler_integration"
    ] is False
    assert summary["stop_line"]["error_log_cleanup_plan_source_ready"] is False


def test_worker_owner_flip_guard_missing_old_consumer_gate_fails_audit():
    module = _load_module()
    guard = (
        REPO_ROOT / "rust/crates/api-shell/src/worker_owner_flip_guard.rs"
    ).read_text()
    summary = _summary(
        module,
        worker_owner_flip_guard_rs=guard.replace(
            "python_old_consumer_shutdown_proven: bool",
            "python_old_consumer_seen: bool",
            1,
        ),
    )

    assert summary["stop_line"]["worker_owner_flip_guard_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_worker_owner_flip_guard_missing_backup_domain_fails_audit():
    module = _load_module()
    guard = (
        REPO_ROOT / "rust/crates/api-shell/src/worker_owner_flip_guard.rs"
    ).read_text()
    summary = _summary(
        module,
        worker_owner_flip_guard_rs=guard.replace('"backup_artifact_execute",', ""),
    )

    assert summary["stop_line"]["worker_owner_flip_guard_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_worker_handoff_evidence_missing_processing_queue_fails_audit():
    module = _load_module()
    evidence = (
        REPO_ROOT / "rust/crates/api-shell/src/worker_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        worker_handoff_evidence_rs=evidence.replace(
            "rust_processing_queue_depth: u64",
            "rust_processing_depth_removed: u64",
            1,
        ),
    )

    assert summary["stop_line"]["worker_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_worker_handoff_evidence_missing_processing_deadline_fails_audit():
    module = _load_module()
    evidence = (
        REPO_ROOT / "rust/crates/api-shell/src/worker_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        worker_handoff_evidence_rs=evidence.replace(
            "rust_processing_deadline_depth: u64",
            "rust_processing_deadline_removed: u64",
            1,
        ),
    )

    assert summary["stop_line"]["worker_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_worker_handoff_evidence_missing_expired_processing_requeue_fails_audit():
    module = _load_module()
    evidence = (
        REPO_ROOT / "rust/crates/api-shell/src/worker_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        worker_handoff_evidence_rs=evidence.replace(
            "expired_processing_requeue_evidence: String",
            "expired_processing_requeue_removed: String",
            1,
        ),
    )

    assert summary["stop_line"]["worker_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_worker_handoff_evidence_missing_no_dual_consumer_gate_fails_audit():
    module = _load_module()
    evidence = (
        REPO_ROOT / "rust/crates/api-shell/src/worker_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        worker_handoff_evidence_rs=evidence.replace(
            "&& observation.python_consumer_stopped",
            "observation.python_consumer_visible",
            1,
        ),
    )

    assert summary["stop_line"]["worker_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_worker_handoff_evidence_requires_identity_material_refs():
    module = _load_module()
    evidence = (
        REPO_ROOT / "rust/crates/api-shell/src/worker_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        worker_handoff_evidence_rs=evidence.replace(
            "!value.trim().is_empty() && has_identity_material(value)",
            "!value.trim().is_empty()",
            1,
        ),
    )

    assert summary["details"]["worker_handoff_evidence"][
        "worker_handoff_evidence_maps_to_owner_flip_guard_inputs"
    ] is False
    assert summary["stop_line"]["worker_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_worker_handoff_evidence_requires_material_old_owner_filter_refs():
    module = _load_module()
    evidence = (
        REPO_ROOT / "rust/crates/api-shell/src/worker_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        worker_handoff_evidence_rs=evidence.replace(
            "|| !has_identity_material(&old_owner_domain_filter_evidence)",
            "|| false",
            1,
        ),
    )

    assert summary["details"]["worker_handoff_evidence"][
        "worker_handoff_evidence_requires_drain_and_old_owner_observation"
    ] is False
    assert summary["stop_line"]["worker_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_worker_handoff_evidence_missing_explicit_rollback_strategy_fails_audit():
    module = _load_module()
    evidence = (
        REPO_ROOT / "rust/crates/api-shell/src/worker_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        worker_handoff_evidence_rs=evidence.replace(
            "worker_rollback_policy_strategy(&input.in_flight_rollback_policy_evidence).is_some()",
            "true",
            1,
        ),
    )

    assert summary["details"]["worker_handoff_evidence"][
        "worker_handoff_evidence_maps_to_owner_flip_guard_inputs"
    ] is False
    assert summary["stop_line"]["worker_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_worker_handoff_evidence_missing_explicit_rollback_target_strategy_fails_audit():
    module = _load_module()
    evidence = (
        REPO_ROOT / "rust/crates/api-shell/src/worker_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        worker_handoff_evidence_rs=evidence.replace(
            "worker_rollback_target_strategy(&input.domain, &input.rollback_target_evidence)\n                .is_some()",
            "true",
            1,
        ),
    )

    assert summary["details"]["worker_handoff_evidence"][
        "worker_handoff_evidence_maps_to_owner_flip_guard_inputs"
    ] is False
    assert summary["stop_line"]["worker_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False

def test_error_log_cleanup_handoff_evidence_missing_emitter_shutdown_fails_audit():
    module = _load_module()
    evidence = (
        REPO_ROOT
        / "rust/crates/api-shell/src/error_log_cleanup_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        error_log_cleanup_handoff_evidence_rs=evidence.replace(
            "python_old_emitter_shutdown_evidence: String",
            "python_old_emitter_shutdown_removed: String",
            1,
        ),
    )

    assert summary["stop_line"]["error_log_cleanup_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_error_log_cleanup_handoff_evidence_missing_processing_deadline_fails_audit():
    module = _load_module()
    evidence = (
        REPO_ROOT
        / "rust/crates/api-shell/src/error_log_cleanup_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        error_log_cleanup_handoff_evidence_rs=evidence.replace(
            "rust_processing_deadline_depth: u64",
            "rust_processing_deadline_removed: u64",
            1,
        ),
    )

    assert summary["stop_line"]["error_log_cleanup_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_error_log_cleanup_handoff_evidence_missing_expired_requeue_fails_audit():
    module = _load_module()
    evidence = (
        REPO_ROOT
        / "rust/crates/api-shell/src/error_log_cleanup_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        error_log_cleanup_handoff_evidence_rs=evidence.replace(
            "expired_processing_requeue_evidence: String",
            "expired_processing_requeue_removed: String",
            1,
        ),
    )

    assert summary["stop_line"]["error_log_cleanup_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_error_log_cleanup_handoff_evidence_requires_material_python_filter_refs():
    module = _load_module()
    evidence = (
        REPO_ROOT
        / "rust/crates/api-shell/src/error_log_cleanup_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        error_log_cleanup_handoff_evidence_rs=evidence.replace(
            "|| !has_identity_material(&python_cleanup_task_filter_evidence)",
            "|| false",
            1,
        ),
    )

    assert summary["details"]["error_log_cleanup_handoff_evidence"][
        "error_log_cleanup_handoff_requires_queue_drain_and_no_dual_consumer"
    ] is False
    assert summary["stop_line"]["error_log_cleanup_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_error_log_cleanup_handoff_evidence_missing_explicit_rollback_target_strategy_fails_audit():
    module = _load_module()
    evidence = (
        REPO_ROOT
        / "rust/crates/api-shell/src/error_log_cleanup_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        error_log_cleanup_handoff_evidence_rs=evidence.replace(
            "worker_rollback_target_strategy(&input.domain, &input.rollback_target_evidence)\n                .is_some()",
            "true",
            1,
        ),
    )

    assert summary["details"]["error_log_cleanup_handoff_evidence"][
        "error_log_cleanup_handoff_requires_explicit_domain_rollback_target_strategy"
    ] is False
    assert summary["stop_line"]["error_log_cleanup_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False

def test_error_log_cleanup_handoff_evidence_missing_same_envelope_check_fails_audit():
    module = _load_module()
    evidence = (
        REPO_ROOT
        / "rust/crates/api-shell/src/error_log_cleanup_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        error_log_cleanup_handoff_evidence_rs=evidence.replace(
            "&& observation.same_retention_envelope_checked",
            "&& true /* removed same envelope check */",
            1,
        ),
    )

    assert summary["stop_line"]["error_log_cleanup_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_error_log_cleanup_handoff_evidence_requires_identity_material_refs():
    module = _load_module()
    evidence = (
        REPO_ROOT
        / "rust/crates/api-shell/src/error_log_cleanup_handoff_evidence.rs"
    ).read_text()
    summary = _summary(
        module,
        error_log_cleanup_handoff_evidence_rs=evidence.replace(
            "!value.trim().is_empty() && has_identity_material(value)",
            "!value.trim().is_empty()",
            1,
        ),
    )

    assert summary["details"]["error_log_cleanup_handoff_evidence"][
        "error_log_cleanup_handoff_maps_to_worker_owner_flip_guard"
    ] is False
    assert summary["stop_line"]["error_log_cleanup_handoff_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_moments_diary_worker_contract_missing_task_name_fails_audit():
    module = _load_module()
    contracts = (
        REPO_ROOT / "rust/crates/api-shell/src/moments_diary_worker_contracts.rs"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_worker_contracts_rs=contracts.replace(
            'pub const MOMENT_AI_REPLY_EXECUTE_TASK_NAME: &str = "rust.moments.ai_reply.execute";',
            'pub const MOMENT_AI_REPLY_EXECUTE_TASK_NAME: &str = "rust.moments.reply.removed";',
            1,
        ),
    )

    assert summary["stop_line"]["moments_diary_worker_contracts_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_moments_diary_worker_contract_missing_reliable_queue_message_fails_audit():
    module = _load_module()
    contracts = (
        REPO_ROOT / "rust/crates/api-shell/src/moments_diary_worker_contracts.rs"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_worker_contracts_rs=contracts.replace(
            "build_moments_diary_reliable_queue_message",
            "build_moments_diary_reliable_queue_removed",
        ),
    )

    assert summary["stop_line"]["moments_diary_worker_contracts_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_moments_diary_worker_contract_missing_claim_inspection_fails_audit():
    module = _load_module()
    contracts = (
        REPO_ROOT / "rust/crates/api-shell/src/moments_diary_worker_contracts.rs"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_worker_contracts_rs=contracts.replace(
            "inspect_moments_diary_reliable_queue_claim",
            "inspect_moments_diary_reliable_queue_claim_removed",
        ),
    )

    assert summary["stop_line"]["moments_diary_worker_contracts_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_moments_diary_worker_contract_missing_claim_result_plans_fails_audit():
    module = _load_module()
    contracts = (
        REPO_ROOT / "rust/crates/api-shell/src/moments_diary_worker_contracts.rs"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_worker_contracts_rs=contracts
        .replace(
            "pub fn build_moments_diary_reliable_queue_ack_plan(",
            "pub fn build_moments_diary_reliable_queue_ack_plan_removed(",
        )
        .replace(
            "pub fn build_moments_diary_reliable_queue_failure_plan(",
            "pub fn build_moments_diary_reliable_queue_failure_plan_removed(",
        ),
    )

    assert summary["stop_line"]["moments_diary_worker_contracts_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_moments_diary_worker_contract_missing_claim_cycle_inspection_fails_audit():
    module = _load_module()
    contracts = (
        REPO_ROOT / "rust/crates/api-shell/src/moments_diary_worker_contracts.rs"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_worker_contracts_rs=contracts.replace(
            "pub fn inspect_moments_diary_reliable_queue_claim_cycle(",
            "pub fn inspect_moments_diary_reliable_queue_claim_cycle_removed(",
            1,
        ),
    )

    assert summary["stop_line"]["moments_diary_worker_contracts_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_moments_diary_worker_contract_missing_claim_cycle_for_domain_fails_audit():
    module = _load_module()
    contracts = (
        REPO_ROOT / "rust/crates/api-shell/src/moments_diary_worker_contracts.rs"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_worker_contracts_rs=contracts.replace(
            "pub fn inspect_moments_diary_reliable_queue_claim_cycle_for_domain(",
            "pub fn inspect_moments_diary_reliable_queue_claim_cycle_for_domain_removed(",
            1,
        ),
    )

    assert summary["stop_line"]["moments_diary_worker_contracts_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_moments_diary_worker_contract_runtime_integration_fails_audit():
    module = _load_module()
    contracts = (
        REPO_ROOT / "rust/crates/api-shell/src/moments_diary_worker_contracts.rs"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_worker_contracts_rs=contracts
        + "\nuse sqlx::PgPool; // not allowed in prep-only contract\n",
    )

    assert (
        summary["details"]["moments_diary_worker_contracts"][
            "worker_contracts_have_no_direct_io_or_runtime_integration"
        ]
        is False
    )
    assert summary["stop_line"]["moments_diary_worker_contracts_source_ready"] is False


def test_moments_diary_worker_contract_missing_closeout_readiness_binding_fails_audit():
    module = _load_module()
    contracts = (
        REPO_ROOT / "rust/crates/api-shell/src/moments_diary_worker_contracts.rs"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_worker_contracts_rs=contracts.replace(
            "pub fn materialize_moments_diary_worker_closeout_readiness",
            "pub fn materialize_moments_diary_worker_closeout_removed",
            1,
        ),
    )

    assert (
        summary["details"]["moments_diary_worker_contracts"][
            "worker_contracts_bind_closeout_readiness_to_manual_generation_primitives"
        ]
        is False
    )
    assert summary["stop_line"]["moments_diary_worker_contracts_source_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_app_missing_runtime_queue_parity_surface_fails_audit():
    module = _load_module()
    app_rs = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        app_rs=app_rs.replace(
            "pub runtime_job_queue_contracts: RuntimeJobQueueContracts",
            "pub runtime_queue_contracts: RuntimeJobQueueContracts",
            1,
        ),
    )

    assert summary["stop_line"]["rust_parity_surface_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_app_missing_moments_diary_queue_config_passthrough_fails_audit():
    module = _load_module()
    app_rs = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        app_rs=app_rs.replace(
            "moments_queue_name: config.moments_queue_name.clone()",
            'moments_queue_name: crate::MOMENTS_WORKER_QUEUE_NAME.to_string()',
            1,
        ),
    )

    assert summary["stop_line"]["rust_parity_surface_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_env_examples_missing_moments_diary_queues_fail_audit():
    module = _load_module()
    env_example = (REPO_ROOT / ".env.example").read_text()
    summary = _summary(
        module,
        env_example=env_example.replace(
            "RUST_MOMENTS_QUEUE_NAME=rust-moments-worker\n",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["env_examples_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_main_adding_rust_scheduler_role_without_contract_update_fails_audit():
    module = _load_module()
    main_rs = (REPO_ROOT / "rust/crates/api-shell/src/main.rs").read_text()
    summary = _summary(
        module,
        main_rs=main_rs.replace(
            'Some("backup-worker")',
            'Some("backup-worker" | "scheduler-worker")',
            1,
        ),
    )

    assert summary["stop_line"]["rust_parity_surface_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_python_scheduler_removal_without_contract_update_fails_audit():
    module = _load_module()
    scheduler = (REPO_ROOT / "backend/app/taskiq_scheduler.py").read_text()
    summary = _summary(
        module,
        taskiq_scheduler=scheduler.replace(
            "sources=[LabelScheduleSource(broker)]",
            "sources=[]",
            1,
        ),
    )

    assert summary["stop_line"]["python_taskiq_runtime_truth_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_readme_missing_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "reliable queue scaffold is Phase 2 prep only, ",
            "",
            1,
        ).replace(
            "scheduler lock Redis adapter is Phase 2 prep only, ",
            "",
            1,
        ).replace(
            "runtime job queue contract truth audit is **not** full runtime",
            "The runtime job queue contract truth audit is tracked elsewhere",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False


def test_verification_missing_runtime_queue_command_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "reliable_queue.rs, scheduler_lock.rs, scheduler_lock_redis.rs, ",
            "",
            1,
        ).replace(
            "python3 scripts/audit_backend_rust_runtime_job_queue_contract_truth.py --artifacts-dir .omx/artifacts/runtime-job-queue-contract-truth-audit",
            "python3 scripts/removed_runtime_job_queue_contract_truth.py --artifacts-dir .omx/artifacts/runtime-job-queue-contract-truth-audit",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["runtime_job_queue_contract_truth_ready"] is False
