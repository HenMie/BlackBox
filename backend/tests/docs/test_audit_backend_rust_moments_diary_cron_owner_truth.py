from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_moments_diary_cron_owner_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_moments_diary_cron_owner_truth",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _remove_location_block(nginx_conf: str, location_line: str) -> str:
    lines = nginx_conf.splitlines(keepends=True)
    output: list[str] = []
    idx = 0
    while idx < len(lines):
        if lines[idx].strip() != location_line:
            output.append(lines[idx])
            idx += 1
            continue

        depth = lines[idx].count("{") - lines[idx].count("}")
        idx += 1
        while idx < len(lines) and depth > 0:
            depth += lines[idx].count("{") - lines[idx].count("}")
            idx += 1
        while idx < len(lines) and lines[idx].strip() == "":
            idx += 1
        continue

    return "".join(output)


def _summary(module, **overrides):
    payload = {
        "moments_service": (REPO_ROOT / "backend/app/services/moments.py").read_text(),
        "diary_service": (REPO_ROOT / "backend/app/services/diary.py").read_text(),
        "backend_config": (REPO_ROOT / "backend/app/config.py").read_text(),
        "taskiq_scheduler": (REPO_ROOT / "backend/app/taskiq_scheduler.py").read_text(),
        "diary_router": (REPO_ROOT / "backend/app/routers/diary.py").read_text(),
        "diary_public_api_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/diary.rs"
        ).read_text(),
        "moments_router": (REPO_ROOT / "backend/app/routers/moments.py").read_text(),
        "moments_public_api_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/moments.rs"
        ).read_text(),
        "moments_diary_cron_schedule_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/moments_diary_cron_schedule.rs"
        ).read_text(),
        "scheduler_domains_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/scheduler_domains.rs"
        ).read_text(),
        "candidate_write_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
        ).read_text(),
        "main_rs": (REPO_ROOT / "rust/crates/api-shell/src/main.rs").read_text(),
        "scheduler_owner_flip_guard": (
            REPO_ROOT / "rust/crates/api-shell/src/scheduler_owner_flip_guard.rs"
        ).read_text(),
        "public_api_mod_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
        ).read_text(),
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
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


def test_repo_moments_diary_cron_owner_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "moments_service_ready": True,
        "diary_service_ready": True,
        "backend_config_ready": True,
        "taskiq_scheduler_ready": True,
        "moments_diary_cron_schedule_ready": True,
        "moments_diary_cron_scheduler_preview_ready": True,
        "moments_diary_cron_scheduler_preview_traceability_ready": True,
        "moments_diary_cron_deploy_units_ready": True,
        "scheduler_owner_flip_guard_ready": True,
        "public_handler_prep_ready": True,
        "public_route_family_contract_ready": True,
        "route_owner_manifest_ready": True,
        "phase3_execution_plan_ready": True,
        "backend_rust_readme_ready": True,
        "verification_evidence_ready": True,
        "moments_diary_cron_owner_truth_ready": True,
    }
    assert "moments/diary cron owner-boundary truth is explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert summary["checks"]["public_handler_prep"][
        "rust_diary_read_sidecar_is_registered_and_guarded"
    ] is True
    assert summary["checks"]["public_handler_prep"][
        "rust_moments_read_and_like_comment_sidecar_is_registered_and_guarded"
    ] is True
    assert summary["files"]["moments_diary_cron_schedule_rs"] == (
        "rust/crates/api-shell/src/moments_diary_cron_schedule.rs"
    )
    assert summary["files"]["candidate_write_rs"] == (
        "rust/crates/api-shell/src/candidate_write.rs"
    )
    assert summary["files"]["main_rs"] == "rust/crates/api-shell/src/main.rs"
    assert summary["files"]["scheduler_owner_flip_guard"] == (
        "rust/crates/api-shell/src/scheduler_owner_flip_guard.rs"
    )
    assert summary["checks"]["moments_diary_cron_scheduler_preview"][
        "preview_stop_line_keeps_nonclaims_explicit"
    ] is True

    assert all(summary["checks"]["moments_diary_cron_deploy_units"].values())
    assert summary["checks"]["moments_diary_cron_deploy_units"][
        "dockerfile_exposes_three_one_shot_runtime_targets"
    ] is True
    assert summary["checks"]["moments_diary_cron_deploy_units"][
        "compose_exposes_three_one_shot_services_with_cron_gates"
    ] is True
    assert summary["checks"]["moments_diary_cron_deploy_units"][
        "dockerfile_exposes_worker_drill_runtime_targets"
    ] is True
    assert summary["checks"]["moments_diary_cron_deploy_units"][
        "compose_exposes_worker_drill_services_with_worker_gates"
    ] is True
    assert summary["checks"]["moments_diary_cron_deploy_units"][
        "ci_and_release_publish_each_worker_drill_unit"
    ] is True
    assert summary["moments_diary_cron_current"] == {
        "moments_diary_cron_current_ready": False,
        "moments_candidate_dispatch_current_ready": False,
        "diary_candidate_dispatch_current_ready": False,
        "python_cron_gates_current_ready": False,
        "python_worker_gates_current_ready": False,
        "scheduler_lease_dispatch_plan_current_ready": False,
        "moments_diary_cron_dependency_chain_ready": False,
        "moments_diary_cron_nonclaims_preserved": False,
    }


def _moments_diary_cron_summary(
    *,
    moments_candidate_dispatch: dict | None = None,
    diary_candidate_dispatch: dict | None = None,
    python_cron_gates: dict | None = None,
    python_worker_gates: dict | None = None,
    scheduler_lease_dispatch_plan: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    evidence = {
        "ready": True,
        "evidence_ref": "moments-diary-cron/evidence.json",
    }
    return {
        "moments_candidate_dispatch": moments_candidate_dispatch or dict(evidence),
        "diary_candidate_dispatch": diary_candidate_dispatch or dict(evidence),
        "python_cron_gates": python_cron_gates or dict(evidence),
        "python_worker_gates": python_worker_gates or dict(evidence),
        "scheduler_lease_dispatch_plan": scheduler_lease_dispatch_plan
        or dict(evidence),
        "stop_line": stop_line
        or {
            "moments_diary_cron_owner_truth_ready": True,
            "moments_diary_cron_schedule_ready": True,
            "scheduler_owner_flip_guard_ready": True,
            "public_route_family_contract_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove moments cron runtime migration to Rust.",
            "It does not prove diary cron runtime migration to Rust.",
            "It does not prove scheduler owner transfer.",
            "It does not prove auto-post or auto-generation handoff.",
            "It does not prove moments/diary Python worker shutdown.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement.",
        ],
    }


def test_moments_diary_cron_summary_can_satisfy_candidate_dispatch_only():
    module = _load_module()
    summary = _summary(
        module,
        moments_diary_cron_summary=_moments_diary_cron_summary(),
    )

    assert summary["moments_diary_cron_current"] == {
        "moments_diary_cron_current_ready": True,
        "moments_candidate_dispatch_current_ready": True,
        "diary_candidate_dispatch_current_ready": True,
        "python_cron_gates_current_ready": True,
        "python_worker_gates_current_ready": True,
        "scheduler_lease_dispatch_plan_current_ready": True,
        "moments_diary_cron_dependency_chain_ready": True,
        "moments_diary_cron_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is True


def test_moments_diary_cron_summary_rejects_missing_diary_dispatch_evidence():
    module = _load_module()
    summary = _summary(
        module,
        moments_diary_cron_summary=_moments_diary_cron_summary(
            diary_candidate_dispatch={
                "ready": True,
                "evidence_ref": "",
            },
        ),
    )

    assert summary["moments_diary_cron_current"][
        "diary_candidate_dispatch_current_ready"
    ] is False
    assert summary["moments_diary_cron_current"][
        "moments_diary_cron_current_ready"
    ] is False


def test_moments_diary_cron_summary_rejects_missing_route_family_dependency():
    module = _load_module()
    summary = _summary(
        module,
        moments_diary_cron_summary=_moments_diary_cron_summary(
            stop_line={
                "moments_diary_cron_owner_truth_ready": True,
                "moments_diary_cron_schedule_ready": True,
                "scheduler_owner_flip_guard_ready": True,
                "public_route_family_contract_ready": False,
            },
        ),
    )

    assert summary["moments_diary_cron_current"][
        "moments_diary_cron_dependency_chain_ready"
    ] is False
    assert summary["moments_diary_cron_current"][
        "moments_diary_cron_current_ready"
    ] is False


def test_moments_diary_cron_summary_rejects_generation_handoff_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        moments_diary_cron_summary=_moments_diary_cron_summary(
            non_claims=["Auto-generation handoff is complete."],
        ),
    )

    assert summary["moments_diary_cron_current"][
        "moments_diary_cron_nonclaims_preserved"
    ] is False


def test_moments_diary_cron_scheduler_preview_source_requires_schedule_key_traceability():
    module = _load_module()
    candidate_write = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "let moments_schedule_key = moments_cron_schedule_key(&target_minute);",
            "let removed_moments_schedule_key = moments_cron_schedule_key(&target_minute);",
            1,
        ),
    )

    assert summary["checks"]["moments_diary_cron_scheduler_preview"][
        "preview_role_keeps_schedule_key_traceability"
    ] is False
    assert summary["stop_line"]["moments_diary_cron_scheduler_preview_ready"] is False
    assert summary["moments_diary_cron_current"][
        "moments_diary_cron_current_ready"
    ] is False


def test_moments_diary_cron_scheduler_preview_missing_worker_message_preview_fails_audit():
    module = _load_module()
    candidate_write = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "preview_worker_messages: Vec<MomentsDiaryWorkerRuntimeMessagePlan>",
            "preview_messages_removed: Vec<MomentsDiaryWorkerRuntimeMessagePlan>",
            1,
        ),
    )

    assert summary["checks"]["moments_diary_cron_scheduler_preview"][
        "preview_role_materializes_worker_envelope_and_queue_previews_without_enqueue"
    ] is False
    assert summary["stop_line"]["moments_diary_cron_scheduler_preview_ready"] is False
    assert summary["moments_diary_cron_current"][
        "moments_diary_cron_current_ready"
    ] is False


def test_moments_diary_cron_scheduler_preview_missing_worker_envelope_preview_fails_audit():
    module = _load_module()
    candidate_write = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "preview_worker_envelopes: Vec<MomentsDiaryWorkerTaskEnvelope>",
            "preview_worker_envelopes_removed: Vec<MomentsDiaryWorkerTaskEnvelope>",
            1,
        ),
    )

    assert summary["checks"]["moments_diary_cron_scheduler_preview"][
        "preview_role_materializes_worker_envelope_and_queue_previews_without_enqueue"
    ] is False
    assert summary["stop_line"]["moments_diary_cron_scheduler_preview_ready"] is False
    assert summary["moments_diary_cron_current"][
        "moments_diary_cron_current_ready"
    ] is False


def test_moments_diary_cron_scheduler_preview_missing_enqueue_plan_preview_fails_audit():
    module = _load_module()
    candidate_write = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "preview_reliable_queue_enqueue_plans: Vec<RedisReliableQueueEnqueuePlan>",
            "preview_reliable_queue_enqueue_plans_removed: Vec<RedisReliableQueueEnqueuePlan>",
            1,
        ),
    )

    assert summary["checks"]["moments_diary_cron_scheduler_preview"][
        "preview_role_materializes_worker_envelope_and_queue_previews_without_enqueue"
    ] is False
    assert summary["stop_line"]["moments_diary_cron_scheduler_preview_ready"] is False
    assert summary["moments_diary_cron_current"][
        "moments_diary_cron_current_ready"
    ] is False


def test_moments_diary_cron_scheduler_preview_rejects_live_enqueue_call():
    module = _load_module()
    candidate_write = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write
        + "\nasync fn accidental_live_enqueue(q: &()) { q.enqueue_ready(()).await; }\n",
    )

    assert summary["checks"]["moments_diary_cron_scheduler_preview"][
        "enqueue_once_uses_reliable_queue_enqueue_only_after_gate"
    ] is False
    assert summary["stop_line"]["moments_diary_cron_scheduler_preview_ready"] is False
    assert summary["moments_diary_cron_current"][
        "moments_diary_cron_current_ready"
    ] is False


def test_moments_diary_cron_scheduler_enqueue_once_missing_rust_gate_fails_audit():
    module = _load_module()
    candidate_write = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "rust_moments_diary_cron_enqueue_not_enabled",
            "rust_enqueue_gate_removed",
            1,
        ),
    )

    assert summary["checks"]["moments_diary_cron_scheduler_preview"][
        "enqueue_once_role_is_explicitly_gated_and_nonclaiming"
    ] is False
    assert summary["stop_line"]["moments_diary_cron_scheduler_preview_ready"] is False
    assert summary["moments_diary_cron_current"][
        "moments_diary_cron_current_ready"
    ] is False


def test_moments_diary_cron_deploy_units_missing_compose_service_fails_audit():
    module = _load_module()
    compose = (REPO_ROOT / "docker-compose.yml").read_text()
    summary = _summary(
        module,
        docker_compose=compose.replace(
            "RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED: \"true\"",
            "RUST_MOMENTS_DIARY_CRON_ENQUEUE_ENABLED: \"false\"",
            1,
        ),
    )

    assert summary["checks"]["moments_diary_cron_deploy_units"][
        "compose_exposes_three_one_shot_services_with_cron_gates"
    ] is False
    assert summary["stop_line"]["moments_diary_cron_deploy_units_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_moments_diary_worker_drill_deploy_units_missing_worker_gate_fails_audit():
    module = _load_module()
    compose = (REPO_ROOT / "docker-compose.yml").read_text()
    summary = _summary(
        module,
        docker_compose=compose.replace(
            'RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_ENABLED: "true"',
            'RUST_MOMENTS_DIARY_WORKER_DISPOSE_ONCE_ENABLED: "false"',
            1,
        ),
    )

    assert summary["checks"]["moments_diary_cron_deploy_units"][
        "compose_exposes_worker_drill_services_with_worker_gates"
    ] is False
    assert summary["stop_line"]["moments_diary_cron_deploy_units_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_moments_diary_worker_execution_foundation_deploy_unit_missing_gate_fails_audit():
    module = _load_module()
    compose = (REPO_ROOT / "docker-compose.yml").read_text()
    summary = _summary(
        module,
        docker_compose=compose.replace(
            "RUST_MOMENTS_DIARY_WORKER_ENABLED: ${RUST_MOMENTS_DIARY_WORKER_ENABLED:-true}",
            "RUST_MOMENTS_DIARY_WORKER_ENABLED: ${RUST_MOMENTS_DIARY_WORKER_ENABLED:-false}",
            1,
        ),
    )

    assert summary["checks"]["moments_diary_cron_deploy_units"][
        "compose_exposes_worker_execution_foundation_service_with_worker_gates"
    ] is False
    assert summary["stop_line"]["moments_diary_cron_deploy_units_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_public_route_family_fixture_promoting_moments_diary_cutover_fails_audit():
    module = _load_module()
    fixture = json.loads(
        (
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
        ).read_text()
    )
    for row in fixture["contracts"]:
        if row["route_family"] == "/api/v1/moments + /api/v1/diary":
            row["cutover_ready"] = True
            row["scheduler_owner"] = "Rust"
            row["job_semantics_approval"] = "approved"
            break

    summary = _summary(
        module,
        public_route_family_fixture=json.dumps(fixture),
    )

    assert summary["stop_line"]["public_route_family_contract_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_moments_service_missing_cron_disable_gate_fails_audit():
    module = _load_module()
    moments = (REPO_ROOT / "backend/app/services/moments.py").read_text()
    summary = _summary(
        module,
        moments_service=moments.replace(
            "if not settings.PYTHON_MOMENTS_CRON_ENABLED:",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["moments_service_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_diary_service_missing_cron_disable_gate_fails_audit():
    module = _load_module()
    diary = (REPO_ROOT / "backend/app/services/diary.py").read_text()
    summary = _summary(
        module,
        diary_service=diary.replace(
            "if not settings.PYTHON_DIARY_CRON_ENABLED:",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["diary_service_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_backend_config_missing_moments_diary_cron_gates_fails_audit():
    module = _load_module()
    config = (REPO_ROOT / "backend/app/config.py").read_text()
    summary = _summary(
        module,
        backend_config=config.replace(
            "PYTHON_MOMENTS_CRON_ENABLED: bool = False",
            "PYTHON_MOMENTS_CRON_ENABLED: bool = True",
            1,
        ),
    )

    assert summary["stop_line"]["backend_config_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_backend_config_missing_moments_diary_worker_gates_fails_audit():
    module = _load_module()
    config = (REPO_ROOT / "backend/app/config.py").read_text()
    summary = _summary(
        module,
        backend_config=config.replace(
            "PYTHON_DIARY_WORKER_ENABLED: bool = False",
            "PYTHON_DIARY_WORKER_ENABLED: bool = True",
            1,
        ),
    )

    assert summary["stop_line"]["backend_config_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_moments_service_missing_worker_disable_gate_fails_audit():
    module = _load_module()
    moments = (REPO_ROOT / "backend/app/services/moments.py").read_text()
    summary = _summary(
        module,
        moments_service=moments.replace(
            "if not settings.PYTHON_MOMENTS_WORKER_ENABLED:",
            "if False:",
        ),
    )

    assert summary["stop_line"]["moments_service_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_diary_service_missing_worker_disable_gate_fails_audit():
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

    assert summary["stop_line"]["diary_service_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_moments_diary_cron_schedule_missing_stop_line_fails_audit():
    module = _load_module()
    schedule_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/moments_diary_cron_schedule.rs"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_cron_schedule_rs=schedule_rs.replace(
            "Phase 2 prep only",
            "production cron handoff",
            1,
        ),
    )

    assert summary["stop_line"]["moments_diary_cron_schedule_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_moments_diary_cron_schedule_missing_key_symbol_fails_audit():
    module = _load_module()
    schedule_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/moments_diary_cron_schedule.rs"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_cron_schedule_rs=schedule_rs.replace(
            "pub fn build_moments_cron_schedule_plan(",
            "pub fn removed_moments_cron_schedule_plan(",
            1,
        ),
    )

    assert summary["stop_line"]["moments_diary_cron_schedule_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_moments_diary_cron_schedule_missing_lease_gated_dispatch_helper_fails_audit():
    module = _load_module()
    schedule_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/moments_diary_cron_schedule.rs"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_cron_schedule_rs=schedule_rs.replace(
            "pub fn build_moments_diary_cron_lease_gated_dispatch_plan(",
            "pub fn removed_moments_diary_cron_lease_gated_dispatch_plan(",
            1,
        ),
    )

    assert summary["stop_line"]["moments_diary_cron_schedule_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_moments_diary_cron_schedule_missing_dispatch_helper_stop_line_fails_audit():
    module = _load_module()
    schedule_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/moments_diary_cron_schedule.rs"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_cron_schedule_rs=schedule_rs.replace(
            "only allows candidate dispatch after an acquired scheduler lease decision",
            "allows candidate dispatch unconditionally",
            1,
        ),
    )

    assert summary["stop_line"]["moments_diary_cron_schedule_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_moments_diary_cron_schedule_missing_observation_mismatch_branch_fails_audit():
    module = _load_module()
    schedule_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/moments_diary_cron_schedule.rs"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_cron_schedule_rs=schedule_rs.replace(
            "| SchedulerLeaseDecision::ObservationMismatch { .. } => (false, Vec::new()),",
            "=> (false, Vec::new()),",
            1,
        ),
    )

    assert summary["stop_line"]["moments_diary_cron_schedule_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_moments_diary_cron_schedule_runtime_side_effect_fails_audit():
    module = _load_module()
    schedule_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/moments_diary_cron_schedule.rs"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_cron_schedule_rs=schedule_rs + "\nuse sqlx::PgPool;\n",
    )

    assert summary["checks"]["moments_diary_cron_schedule_rs"][
        "moments_diary_cron_schedule_has_no_runtime_or_storage_side_effects"
    ] is False
    assert summary["stop_line"]["moments_diary_cron_schedule_ready"] is False


def test_scheduler_owner_flip_guard_missing_diary_domain_fails_audit():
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
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_scheduler_owner_flip_guard_missing_rollback_target_gate_fails_audit():
    module = _load_module()
    guard = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_owner_flip_guard.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_owner_flip_guard=guard.replace(
            "rollback_target_verified: bool",
            "rollback_target_seen: bool",
            1,
        ),
    )

    assert summary["stop_line"]["scheduler_owner_flip_guard_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_moments_service_missing_cron_schedule_fails_audit():
    module = _load_module()
    moments = (REPO_ROOT / "backend/app/services/moments.py").read_text()
    summary = _summary(
        module,
        moments_service=moments.replace(
            '@broker.task(schedule=[{"cron": "* * * * *"}])',
            "@broker.task",
            1,
        ),
    )

    assert summary["stop_line"]["moments_service_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_diary_service_missing_fixed_time_gate_fails_audit():
    module = _load_module()
    diary = (REPO_ROOT / "backend/app/services/diary.py").read_text()
    summary = _summary(
        module,
        diary_service=diary.replace(
            "if not _is_fixed_time_hit(user_now, rule.time):",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["diary_service_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_route_owner_manifest_missing_cron_exclusion_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| moments / diary cron domains | cron and auto-post semantics still Python-owned |",
            "| moments / diary cron domains | ready for migration |",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_diary_public_hybrid_requires_generation_nginx_route_exception():
    module = _load_module()
    summary = _summary(
        module,
        nginx_conf=_remove_location_block(
            (REPO_ROOT / "nginx.conf").read_text(),
            "location = /api/v1/diary/generate {",
        ),
    )

    assert summary["checks"]["public_handler_prep"][
        "rust_diary_read_sidecar_is_registered_and_guarded"
    ] is False
    assert summary["stop_line"]["public_handler_prep_ready"] is False


def test_diary_public_handler_prep_missing_query_guard_fails_audit():
    module = _load_module()
    diary_public_api_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/diary.rs"
    ).read_text()
    summary = _summary(
        module,
        diary_public_api_rs=diary_public_api_rs.replace(
            "diary_public_handler_prep_keeps_read_and_generation_query_shapes",
            "diary_public_handler_prep_query_shape_removed",
            1,
        ),
    )

    assert summary["checks"]["public_handler_prep"][
        "rust_diary_read_sidecar_is_registered_and_guarded"
    ] is False
    assert summary["stop_line"]["public_handler_prep_ready"] is False


def test_moments_public_hybrid_requires_generation_nginx_route_exception():
    module = _load_module()
    summary = _summary(
        module,
        nginx_conf=_remove_location_block(
            (REPO_ROOT / "nginx.conf").read_text(),
            "location = /api/v1/moments/generate {",
        ),
    )

    assert summary["checks"]["public_handler_prep"][
        "rust_moments_read_and_like_comment_sidecar_is_registered_and_guarded"
    ] is False
    assert summary["stop_line"]["public_handler_prep_ready"] is False


def test_moments_public_handler_prep_missing_interaction_query_guard_fails_audit():
    module = _load_module()
    moments_public_api_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/moments.rs"
    ).read_text()
    summary = _summary(
        module,
        moments_public_api_rs=moments_public_api_rs.replace(
            "moments_public_handler_prep_keeps_read_and_write_query_shapes_scoped",
            "moments_public_handler_prep_read_write_query_shape_removed",
            1,
        ),
    )

    assert summary["checks"]["public_handler_prep"][
        "rust_moments_read_and_like_comment_sidecar_is_registered_and_guarded"
    ] is False
    assert summary["stop_line"]["public_handler_prep_ready"] is False


def test_diary_public_handler_prep_missing_db_boundary_guard_fails_audit():
    module = _load_module()
    diary_public_api_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/diary.rs"
    ).read_text()
    for sentinel in (
        "get_diary_by_date_valid_request_reaches_db_pool_boundary",
        "list_diary_entries_valid_request_reaches_db_pool_boundary",
        "list_diary_dates_valid_request_reaches_db_pool_boundary",
        "generate_diary_valid_request_reaches_db_pool_boundary",
    ):
        summary = _summary(
            module,
            diary_public_api_rs=diary_public_api_rs.replace(
                sentinel,
                "diary_db_boundary_guard_removed",
                1,
            ),
        )

        assert summary["checks"]["public_handler_prep"][
            "rust_diary_read_sidecar_is_registered_and_guarded"
        ] is False
        assert summary["stop_line"]["public_handler_prep_ready"] is False


def test_moments_public_handler_prep_missing_db_boundary_guard_fails_audit():
    module = _load_module()
    moments_public_api_rs = (
        REPO_ROOT / "rust/crates/api-shell/src/public_api/moments.rs"
    ).read_text()
    for sentinel in (
        "get_moments_feed_valid_request_reaches_db_pool_boundary",
        "list_interactions_valid_request_reaches_db_pool_boundary",
        "generate_moment_valid_request_reaches_db_pool_boundary",
    ):
        summary = _summary(
            module,
            moments_public_api_rs=moments_public_api_rs.replace(
                sentinel,
                "moments_db_boundary_guard_removed",
                1,
            ),
        )

        assert summary["checks"]["public_handler_prep"][
            "rust_moments_read_and_like_comment_sidecar_is_registered_and_guarded"
        ] is False
        assert summary["stop_line"]["public_handler_prep_ready"] is False


def test_phase3_execution_plan_missing_scheduler_stop_line_fails_audit():
    module = _load_module()
    execution_plan = (
        REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
    ).read_text()
    summary = _summary(
        module,
        phase3_execution_plan=execution_plan.replace(
            "wired directly to the Python broker",
            "wired directly to Rust",
            1,
        ),
    )

    assert summary["stop_line"]["phase3_execution_plan_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_readme_missing_moments_diary_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_moments_diary_cron_owner_truth.py`",
            "`removed_moments_diary_cron_owner_truth.py`",
            1,
        ),
    )

    assert summary["stop_line"]["backend_rust_readme_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_verification_missing_dispatch_helper_stop_line_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "only allows\ncandidate dispatch after an acquired scheduler lease decision",
            "allows candidate dispatch unconditionally",
        ).replace(
            "only allows candidate dispatch after an acquired scheduler lease decision",
            "allows candidate dispatch unconditionally",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_verification_missing_auto_generation_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove auto-post or auto-generation handoff",
            "does **not** prove generation state",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_moments_diary_cron_scheduler_preview_missing_role_fails_audit():
    module = _load_module()
    candidate_write = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "moments-diary-cron-scheduler-preview",
            "moments-diary-cron-scheduler-production",
        ),
    )

    assert summary["stop_line"]["moments_diary_cron_scheduler_preview_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False


def test_moments_diary_cron_scheduler_preview_overclaim_fails_audit():
    module = _load_module()
    candidate_write = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "returns lease-gated dispatch previews without enqueueing workers",
            "returns live worker enqueue proof",
            1,
        ),
    )

    assert summary["checks"]["moments_diary_cron_scheduler_preview"][
        "preview_stop_line_keeps_nonclaims_explicit"
    ] is False
    assert summary["stop_line"]["moments_diary_cron_scheduler_preview_ready"] is False
    assert summary["stop_line"]["moments_diary_cron_owner_truth_ready"] is False
