from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_backup_creation_cron_owner_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_backup_creation_cron_owner_truth",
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
        "backup_service": (REPO_ROOT / "backend/app/services/backup.py").read_text(),
        "backup_catalog": (REPO_ROOT / "backend/app/services/backup_catalog.py").read_text(),
        "backend_config": (REPO_ROOT / "backend/app/config.py").read_text(),
        "taskiq_scheduler": (REPO_ROOT / "backend/app/taskiq_scheduler.py").read_text(),
        "backup_cron_schedule": (
            REPO_ROOT / "rust/crates/api-shell/src/backup_cron_schedule.rs"
        ).read_text(),
        "scheduler_domains": (
            REPO_ROOT / "rust/crates/api-shell/src/scheduler_domains.rs"
        ).read_text(),
        "scheduler_owner_flip_guard": (
            REPO_ROOT / "rust/crates/api-shell/src/scheduler_owner_flip_guard.rs"
        ).read_text(),
        "candidate_write_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
        ).read_text(),
        "main_rs": (REPO_ROOT / "rust/crates/api-shell/src/main.rs").read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "phase3_execution_plan": (
            REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_backup_creation_cron_owner_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "backup_service_ready": True,
        "backup_catalog_ready": True,
        "backend_config_ready": True,
        "taskiq_scheduler_ready": True,
        "scheduler_domains_ready": True,
        "backup_cron_schedule_ready": True,
        "scheduler_owner_flip_guard_ready": True,
        "backup_cron_scheduler_once_ready": True,
        "backup_cron_scheduler_once_traceability_ready": True,
        "backup_cron_scheduler_runtime_ready": True,
        "backup_cron_scheduler_runtime_deploy_unit_ready": True,
        "route_owner_manifest_ready": True,
        "phase5_blockers_ready": True,
        "phase3_execution_plan_ready": True,
        "backend_rust_readme_ready": True,
        "verification_evidence_ready": True,
        "backup_creation_cron_owner_truth_ready": True,
    }
    assert "backup creation / cron owner-boundary truth is explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert summary["files"]["backup_cron_schedule"] == (
        "rust/crates/api-shell/src/backup_cron_schedule.rs"
    )
    assert summary["files"]["scheduler_owner_flip_guard"] == (
        "rust/crates/api-shell/src/scheduler_owner_flip_guard.rs"
    )
    assert summary["files"]["candidate_write_rs"] == (
        "rust/crates/api-shell/src/candidate_write.rs"
    )
    assert summary["files"]["main_rs"] == "rust/crates/api-shell/src/main.rs"
    assert summary["files"]["docker_compose"] == "docker-compose.yml"
    assert summary["checks"]["backup_cron_scheduler_runtime"] == {
        "scheduler_runtime_declares_explicit_gates_and_controls": True,
        "scheduler_runtime_stop_line_keeps_nonclaims_explicit": True,
        "main_exposes_scheduler_runtime_role_without_general_scheduler_worker": True,
    }
    assert summary["checks"]["backup_cron_scheduler_runtime_deploy"] == {
        "deploy_files_expose_persistent_backup_cron_scheduler_runtime_unit": True,
        "dev_and_env_files_expose_persistent_backup_cron_scheduler_controls": True,
        "ci_and_release_publish_persistent_backup_cron_scheduler_runtime_unit": True,
    }
    assert summary["backup_creation_cron_current"] == {
        "backup_creation_cron_current_ready": False,
        "rust_candidate_backup_start_current_ready": False,
        "python_backup_cron_gate_current_ready": False,
        "scheduler_lease_dispatch_plan_current_ready": False,
        "backup_cron_scheduler_runtime_unit_current_ready": False,
        "backup_creation_cron_dependency_chain_ready": False,
        "backup_creation_cron_nonclaims_preserved": False,
    }


def _backup_creation_cron_summary(
    *,
    rust_candidate_backup_start: dict | None = None,
    python_backup_cron_gate: dict | None = None,
    scheduler_lease_dispatch_plan: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    evidence = {
        "ready": True,
        "evidence_ref": "backup-creation-cron/evidence.json",
    }
    runtime_evidence = {
        "ready": True,
        "evidence_ref": "backup-creation-cron/runtime-unit.json",
    }
    return {
        "rust_candidate_backup_start": rust_candidate_backup_start or dict(evidence),
        "python_backup_cron_gate": python_backup_cron_gate or dict(evidence),
        "scheduler_lease_dispatch_plan": scheduler_lease_dispatch_plan
        or dict(evidence),
        "backup_cron_scheduler_runtime_unit": dict(runtime_evidence),
        "stop_line": stop_line
        or {
            "backup_creation_cron_owner_truth_ready": True,
            "backup_cron_schedule_ready": True,
            "scheduler_owner_flip_guard_ready": True,
            "backup_cron_scheduler_runtime_ready": True,
            "backup_cron_scheduler_runtime_deploy_unit_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove backup runtime migration to Rust.",
            "It does not prove backup artifact ownership handoff.",
            "It does not prove scheduler owner transfer.",
            "It does not prove old-emitter shutdown.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement.",
        ],
    }


def test_backup_creation_cron_summary_can_satisfy_candidate_start_only():
    module = _load_module()
    summary = _summary(
        module,
        backup_creation_cron_summary=_backup_creation_cron_summary(),
    )

    assert summary["backup_creation_cron_current"] == {
        "backup_creation_cron_current_ready": True,
        "rust_candidate_backup_start_current_ready": True,
        "python_backup_cron_gate_current_ready": True,
        "scheduler_lease_dispatch_plan_current_ready": True,
        "backup_cron_scheduler_runtime_unit_current_ready": True,
        "backup_creation_cron_dependency_chain_ready": True,
        "backup_creation_cron_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is True


def test_backup_creation_cron_summary_rejects_missing_candidate_start_evidence():
    module = _load_module()
    summary = _summary(
        module,
        backup_creation_cron_summary=_backup_creation_cron_summary(
            rust_candidate_backup_start={
                "ready": True,
                "evidence_ref": "",
            },
        ),
    )

    assert summary["backup_creation_cron_current"][
        "rust_candidate_backup_start_current_ready"
    ] is False
    assert summary["backup_creation_cron_current"][
        "backup_creation_cron_current_ready"
    ] is False


def test_backup_creation_cron_summary_rejects_missing_schedule_dependency():
    module = _load_module()
    summary = _summary(
        module,
        backup_creation_cron_summary=_backup_creation_cron_summary(
            stop_line={
                "backup_creation_cron_owner_truth_ready": True,
                "backup_cron_schedule_ready": False,
                "scheduler_owner_flip_guard_ready": True,
                "backup_cron_scheduler_runtime_ready": True,
                "backup_cron_scheduler_runtime_deploy_unit_ready": True,
            },
        ),
    )

    assert summary["backup_creation_cron_current"][
        "backup_creation_cron_dependency_chain_ready"
    ] is False
    assert summary["backup_creation_cron_current"][
        "backup_creation_cron_current_ready"
    ] is False


def test_backup_creation_cron_summary_rejects_scheduler_handoff_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        backup_creation_cron_summary=_backup_creation_cron_summary(
            non_claims=["Scheduler owner transfer is complete."],
        ),
    )

    assert summary["backup_creation_cron_current"][
        "backup_creation_cron_nonclaims_preserved"
    ] is False
    assert summary["backup_creation_cron_current"][
        "backup_creation_cron_current_ready"
    ] is False


def test_backup_cron_scheduler_once_source_requires_schedule_key_traceability():
    module = _load_module()
    candidate_write = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "let schedule_key = backup_cron_schedule_key(&target_date);",
            "let removed_schedule_key = backup_cron_schedule_key(&target_date);",
            1,
        ),
    )

    assert summary["checks"]["backup_cron_scheduler_once"][
        "scheduler_once_role_keeps_schedule_key_traceability"
    ] is False
    assert summary["stop_line"]["backup_cron_scheduler_once_ready"] is False


def test_backup_service_missing_cleanup_call_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()
    summary = _summary(
        module,
        backup_service=backup_service.replace(
            "cleaned = cleanup_old_backups_if_enabled(uid)",
            "cleaned = 0",
            1,
        ),
    )

    assert summary["stop_line"]["backup_service_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_backup_service_missing_cron_disable_gate_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()
    summary = _summary(
        module,
        backup_service=backup_service.replace(
            "if not settings.PYTHON_BACKUP_CRON_ENABLED:",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["backup_service_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_backend_config_missing_backup_cron_gate_fails_audit():
    module = _load_module()
    config = (REPO_ROOT / "backend/app/config.py").read_text()
    summary = _summary(
        module,
        backend_config=config.replace(
            "PYTHON_BACKUP_CRON_ENABLED: bool = False",
            "PYTHON_BACKUP_CRON_ENABLED: bool = True",
            1,
        ),
    )

    assert summary["stop_line"]["backend_config_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_backup_service_missing_cron_start_response_validation_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()
    summary = _summary(
        module,
        backup_service=backup_service.replace(
            "validated_job = _validate_candidate_backup_cron_start_payload(",
            "validated_job = rust_job",
            1,
        ),
    )

    assert summary["stop_line"]["backup_service_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_backup_service_missing_cron_start_string_type_guard_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()
    summary = _summary(
        module,
        backup_service=backup_service.replace(
            '    if not all(isinstance(payload[key], str) for key in ("job_id", "status", "target_date")):\n'
            "        raise ValueError(error_message)\n",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["backup_service_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_scheduler_missing_python_broker_binding_fails_audit():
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

    assert summary["stop_line"]["taskiq_scheduler_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_backup_cron_schedule_missing_stop_line_fails_audit():
    module = _load_module()
    backup_cron_schedule = (
        REPO_ROOT / "rust/crates/api-shell/src/backup_cron_schedule.rs"
    ).read_text()
    summary = _summary(
        module,
        backup_cron_schedule=backup_cron_schedule.replace(
            "Phase 2 prep only",
            "production scheduler integration",
            1,
        ),
    )

    assert summary["stop_line"]["backup_cron_schedule_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_backup_cron_schedule_missing_key_symbol_fails_audit():
    module = _load_module()
    backup_cron_schedule = (
        REPO_ROOT / "rust/crates/api-shell/src/backup_cron_schedule.rs"
    ).read_text()
    summary = _summary(
        module,
        backup_cron_schedule=backup_cron_schedule.replace(
            "pub fn build_backup_cron_schedule_plan(",
            "pub fn removed_backup_cron_schedule_plan(",
            1,
        ),
    )

    assert summary["stop_line"]["backup_cron_schedule_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_backup_cron_schedule_missing_lease_gated_dispatch_helper_fails_audit():
    module = _load_module()
    backup_cron_schedule = (
        REPO_ROOT / "rust/crates/api-shell/src/backup_cron_schedule.rs"
    ).read_text()
    summary = _summary(
        module,
        backup_cron_schedule=backup_cron_schedule.replace(
            "pub fn build_backup_cron_lease_gated_dispatch_plan(",
            "pub fn removed_build_backup_cron_lease_gated_dispatch_plan(",
            1,
        ),
    )

    assert summary["stop_line"]["backup_cron_schedule_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_backup_cron_schedule_missing_dispatch_helper_stop_line_fails_audit():
    module = _load_module()
    backup_cron_schedule = (
        REPO_ROOT / "rust/crates/api-shell/src/backup_cron_schedule.rs"
    ).read_text()
    summary = _summary(
        module,
        backup_cron_schedule=backup_cron_schedule.replace(
            "only allows candidate dispatch after an acquired scheduler lease decision",
            "allows candidate dispatch unconditionally",
            1,
        ),
    )

    assert summary["stop_line"]["backup_cron_schedule_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_backup_cron_schedule_missing_observation_mismatch_branch_fails_audit():
    module = _load_module()
    backup_cron_schedule = (
        REPO_ROOT / "rust/crates/api-shell/src/backup_cron_schedule.rs"
    ).read_text()
    summary = _summary(
        module,
        backup_cron_schedule=backup_cron_schedule.replace(
            "| SchedulerLeaseDecision::ObservationMismatch { .. } => (false, Vec::new()),",
            "=> (false, Vec::new()),",
            1,
        ),
    )

    assert summary["stop_line"]["backup_cron_schedule_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_backup_cron_scheduler_once_missing_role_fails_audit():
    module = _load_module()
    candidate_write = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "backup-cron-scheduler-once",
            "backup-cron-scheduler-production",
        ),
    )

    assert summary["stop_line"]["backup_cron_scheduler_once_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_backup_cron_scheduler_once_missing_python_gate_fails_audit():
    module = _load_module()
    candidate_write = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "PYTHON_BACKUP_CRON_ENABLED",
            "PYTHON_BACKUP_CRON_UNGUARDED",
        ),
    )

    assert summary["checks"]["backup_cron_scheduler_once"][
        "scheduler_once_role_declares_candidate_write_and_python_cron_guards"
    ] is False
    assert summary["stop_line"]["backup_cron_scheduler_once_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_backup_cron_scheduler_once_missing_lease_before_dispatch_fails_audit():
    module = _load_module()
    candidate_write = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "RedisSchedulerLeaseStore::new(&config.redis_url)",
            "RemovedRedisSchedulerLeaseStore::new(&config.redis_url)",
            1,
        ),
    )

    assert summary["checks"]["backup_cron_scheduler_once"][
        "scheduler_once_role_acquires_lease_before_candidate_dispatch"
    ] is False
    assert summary["stop_line"]["backup_cron_scheduler_once_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_backup_cron_scheduler_once_overclaim_fails_audit():
    module = _load_module()
    candidate_write = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "does not prove Python TaskIQ scheduler shutdown",
            "proves Python TaskIQ scheduler shutdown",
            1,
        ),
    )

    assert summary["checks"]["backup_cron_scheduler_once"][
        "scheduler_once_stop_line_keeps_nonclaims_explicit"
    ] is False
    assert summary["stop_line"]["backup_cron_scheduler_once_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False



def test_backup_cron_scheduler_runtime_missing_rust_gate_fails_audit():
    module = _load_module()
    candidate_write = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "RUST_BACKUP_CRON_SCHEDULER_ENABLED",
            "RUST_BACKUP_CRON_SCHEDULER_UNGUARDED",
        ),
    )

    assert summary["checks"]["backup_cron_scheduler_runtime"][
        "scheduler_runtime_declares_explicit_gates_and_controls"
    ] is False
    assert summary["stop_line"]["backup_cron_scheduler_runtime_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_backup_cron_scheduler_runtime_overclaim_fails_audit():
    module = _load_module()
    candidate_write = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "does not prove Python TaskIQ scheduler shutdown",
            "proves Python TaskIQ scheduler shutdown",
        ),
    )

    assert summary["checks"]["backup_cron_scheduler_runtime"][
        "scheduler_runtime_stop_line_keeps_nonclaims_explicit"
    ] is False
    assert summary["stop_line"]["backup_cron_scheduler_runtime_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_backup_cron_scheduler_runtime_missing_compose_service_fails_audit():
    module = _load_module()
    compose = (REPO_ROOT / "docker-compose.yml").read_text()
    summary = _summary(
        module,
        docker_compose=compose.replace(
            "blackbox-rust-backup-cron-scheduler:",
            "blackbox-rust-backup-cron-scheduler-removed:",
            1,
        ),
    )

    assert summary["checks"]["backup_cron_scheduler_runtime_deploy"][
        "deploy_files_expose_persistent_backup_cron_scheduler_runtime_unit"
    ] is False
    assert summary["stop_line"]["backup_cron_scheduler_runtime_deploy_unit_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False

def test_scheduler_owner_flip_guard_missing_backup_domain_fails_audit():
    module = _load_module()
    guard = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_owner_flip_guard.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_owner_flip_guard=guard.replace(
            "SUPPORTED_SCHEDULER_OWNER_FLIP_DOMAINS.contains(&domain)",
            "SUPPORTED_SCHEDULER_OWNER_FLIP_DOMAINS.contains(&removed_domain)",
            1,
        ),
    )

    assert summary["stop_line"]["scheduler_owner_flip_guard_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_scheduler_owner_flip_guard_missing_no_dual_scheduler_gate_fails_audit():
    module = _load_module()
    guard = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_owner_flip_guard.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_owner_flip_guard=guard.replace(
            "no_dual_scheduler_observed: bool",
            "dual_scheduler_observed: bool",
            1,
        ),
    )

    assert summary["stop_line"]["scheduler_owner_flip_guard_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_route_owner_manifest_missing_cron_stop_line_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| full cron runtime | blocked on job semantics ADR and scheduler uniqueness proof |",
            "| full cron runtime | available for migration |",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_route_owner_manifest_missing_backup_trigger_split_row_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| `/api/v1/data` backup trigger (`POST /backup`) | Rust-owned route-family (exact backup trigger exception -> Rust; no mounted Python backup public ingress rollback target) | production | Rust AsyncJob/backup closeout for the narrow runtime lane; Python route is compatibility/reference only and not mounted | Rust for manual and cron backup producer entrypoints when enabled | Python scheduler remains authoritative; Rust has no full scheduler handoff | Python | No mounted Python POST /api/v1/data/backup rollback target; restore reviewed Python route mount or approved backup ingress service before rollback; backup_user_task and backup_cron_task remain residual runtime services |",
            "| `/api/v1/data` backup trigger (`POST /backup`) | Python | production | Python | Python | Python | Python | Python |",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_phase3_execution_plan_missing_later_split_boundary_note_fails_audit():
    module = _load_module()
    execution_plan = (
        REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
    ).read_text()
    summary = _summary(
        module,
        phase3_execution_plan=execution_plan.replace(
            "Later Phase E follow-up (current repo truth):",
            "Later follow-up omitted:",
            1,
        ),
    )

    assert summary["stop_line"]["phase3_execution_plan_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_readme_missing_backup_creation_cron_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_backup_creation_cron_owner_truth.py`",
            "`removed_backup_creation_cron_owner_truth.py`",
            1,
        ),
    )

    assert summary["stop_line"]["backend_rust_readme_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_verification_missing_dispatch_helper_stop_line_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "only allows candidate dispatch after an acquired scheduler lease\ndecision",
            "allows candidate dispatch unconditionally",
        ).replace(
            "only allows candidate dispatch after an acquired scheduler lease decision",
            "allows candidate dispatch unconditionally",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False


def test_verification_missing_scheduler_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove scheduler owner transfer",
            "does **not** prove scheduler state",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["backup_creation_cron_owner_truth_ready"] is False
