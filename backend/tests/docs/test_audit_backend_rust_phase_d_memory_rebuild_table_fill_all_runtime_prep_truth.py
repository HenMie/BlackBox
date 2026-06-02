from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "audit_backend_rust_phase_d_memory_rebuild_table_fill_all_runtime_prep_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase_d_memory_rebuild_table_fill_all_runtime_prep_truth",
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
        "phase_d_plan": (
            REPO_ROOT / ".omx/plans/phase-d-job-runtime-replacement-20260411.md"
        ).read_text(),
        "table_fill_service": (
            REPO_ROOT / "backend/app/services/table_fill.py"
        ).read_text(),
        "rust_candidate_write_service": (
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        "table_fill_apply_plan_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_apply_plan.rs"
        ).read_text(),
        "queue_partition_plan_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/memory_rebuild_queue_partition_plan.rs"
        ).read_text(),
        "owner_flip_guard_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/memory_rebuild_owner_flip_guard.rs"
        ).read_text(),
        "runtime_start_gate_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/memory_rebuild_runtime_start_gate.rs"
        ).read_text(),
        "table_fill_apply_runtime_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_apply_runtime.rs"
        ).read_text(),
        "table_fill_response_parser_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_response_parser.rs"
        ).read_text(),
        "table_fill_sql_repository_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_sql_repository.rs"
        ).read_text(),
        "table_fill_embedding_runtime_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_embedding_runtime.rs"
        ).read_text(),
        "table_fill_batch_plan_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_batch_plan.rs"
        ).read_text(),
        "table_fill_finalize_plan_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_finalize_plan.rs"
        ).read_text(),
        "candidate_write_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
        ).read_text(),
        "app_rs": (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text(),
        "memory_rebuild_service": (
            REPO_ROOT / "backend/app/services/memory_rebuild.py"
        ).read_text(),
        "writeback_service": (
            REPO_ROOT / "backend/app/services/rag/writeback.py"
        ).read_text(),
        "runtime_domain_ownership": (
            REPO_ROOT / "rust/crates/api-shell/src/runtime_domain_ownership.rs"
        ).read_text(),
        "phase_c_blockers": (
            REPO_ROOT
            / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
        ).read_text(),
        "job_semantics_adr": (
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        "phase_d_prep_doc": (
            REPO_ROOT
            / "docs/backend-rust/phase-d-memory-rebuild-table-fill-all-runtime-prep-20260412.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "phase_d_plan_ready": True,
        "table_fill_service_ready": True,
        "rust_candidate_write_service_ready": True,
        "table_fill_apply_plan_source_ready": True,
        "queue_partition_plan_source_ready": True,
        "owner_flip_guard_source_ready": True,
        "runtime_start_gate_source_ready": True,
        "table_fill_apply_runtime_source_ready": True,
        "table_fill_response_parser_source_ready": True,
        "table_fill_sql_repository_source_ready": True,
        "table_fill_embedding_runtime_source_ready": True,
        "table_fill_batch_plan_source_ready": True,
        "table_fill_finalize_plan_source_ready": True,
        "candidate_table_fill_apply_source_ready": True,
        "app_internal_table_fill_apply_route_ready": True,
        "memory_rebuild_service_ready": True,
        "writeback_service_ready": True,
        "runtime_truth_ready": True,
        "phase_d_prep_doc_ready": True,
        "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready": True,
    }
    assert summary["phase_d_table_fill_all_current"] == {
        "phase_d_table_fill_all_current_ready": False,
        "table_fill_runtime_design_evidence_ready": False,
        "table_mutation_audit_evidence_ready": False,
        "all_dependency_evidence_ready": False,
        "queue_shutdown_rollback_evidence_ready": False,
        "table_fill_all_dependency_chain_ready": False,
        "table_fill_all_nonclaims_preserved": False,
    }
    assert [item["id"] for item in summary["missing_primitives"]] == [
        "rust_table_fill_mutation_audit_equivalent",
        "rust_per_instruction_commit_rollback_parity",
        "rust_token_usage_and_finalize_followup_parity",
        "table_fill_all_queue_partition_shutdown_and_rollback",
    ]
    assert "table_fill/all runtime prep truth is now explicit and executable" in (
        summary["conclusion"].lower()
    )


def _table_fill_summary(
    *,
    table_fill_runtime_design_evidence: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "table_fill_runtime_design_evidence": table_fill_runtime_design_evidence
        or {
            "ready": True,
            "evidence_ref": "phase-d-table-fill/runtime-design.json",
        },
        "table_mutation_audit_evidence": {
            "ready": True,
            "evidence_ref": "phase-d-table-fill/mutation-audit.json",
        },
        "all_dependency_evidence": {
            "ready": True,
            "evidence_ref": "phase-d-table-fill/all-dependency.json",
        },
        "queue_shutdown_rollback_evidence": {
            "ready": True,
            "evidence_ref": "phase-d-table-fill/queue-shutdown-rollback.json",
        },
        "stop_line": stop_line
        or {
            "phase_d_table_fill_all_prep_truth_ready": True,
            "memory_rebuild_phase_c_truth_ready": True,
            "runtime_scheduler_handoff_ready": False,
            "table_fill_all_runtime_handoff_ready": False,
            "broad_public_memory_cutover_ready": False,
            "python_retirement_ready": False,
        },
        "non_claims": non_claims
        or [
            "not Rust `table_fill` runtime ownership",
            "not Rust `all` runtime ownership",
            "not broad public `/api/v1/memory` cutover",
            "not Phase 5 decommission",
            "not Python retirement",
        ],
    }


def test_table_fill_summary_can_satisfy_current_evidence_only():
    module = _load_module()
    summary = _summary(module, table_fill_summary=_table_fill_summary())

    assert summary["phase_d_table_fill_all_current"] == {
        "phase_d_table_fill_all_current_ready": True,
        "table_fill_runtime_design_evidence_ready": True,
        "table_mutation_audit_evidence_ready": True,
        "all_dependency_evidence_ready": True,
        "queue_shutdown_rollback_evidence_ready": True,
        "table_fill_all_dependency_chain_ready": True,
        "table_fill_all_nonclaims_preserved": True,
    }
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is True
    )


def test_table_fill_summary_rejects_missing_runtime_design_evidence():
    module = _load_module()
    summary = _summary(
        module,
        table_fill_summary=_table_fill_summary(
            table_fill_runtime_design_evidence={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["phase_d_table_fill_all_current"][
        "table_fill_runtime_design_evidence_ready"
    ] is False
    assert summary["phase_d_table_fill_all_current"][
        "phase_d_table_fill_all_current_ready"
    ] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is True
    )


def test_table_fill_summary_rejects_runtime_handoff_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        table_fill_summary=_table_fill_summary(
            stop_line={
                "phase_d_table_fill_all_prep_truth_ready": True,
                "memory_rebuild_phase_c_truth_ready": True,
                "runtime_scheduler_handoff_ready": False,
                "table_fill_all_runtime_handoff_ready": True,
                "broad_public_memory_cutover_ready": False,
                "python_retirement_ready": False,
            },
        ),
    )

    assert summary["phase_d_table_fill_all_current"][
        "table_fill_all_dependency_chain_ready"
    ] is False
    assert summary["phase_d_table_fill_all_current"][
        "phase_d_table_fill_all_current_ready"
    ] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is True
    )


def test_table_fill_summary_rejects_current_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        table_fill_summary=_table_fill_summary(
            non_claims=[
                "Rust `table_fill` runtime ownership complete",
                "not Rust `all` runtime ownership",
                "not broad public `/api/v1/memory` cutover",
                "not Phase 5 decommission",
                "not Python retirement",
            ],
        ),
    )

    assert summary["phase_d_table_fill_all_current"][
        "table_fill_all_nonclaims_preserved"
    ] is False
    assert summary["phase_d_table_fill_all_current"][
        "phase_d_table_fill_all_current_ready"
    ] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is True
    )


def test_phase_d_plan_missing_queue_partition_prerequisite_fails_audit():
    module = _load_module()
    plan = (
        REPO_ROOT / ".omx/plans/phase-d-job-runtime-replacement-20260411.md"
    ).read_text()
    summary = _summary(
        module,
        phase_d_plan=plan.replace(
            "vectors-only -> full 模式的 queue partition / naming 策略",
            "queue details discussed elsewhere",
            1,
        ),
    )

    assert summary["stop_line"]["phase_d_plan_ready"] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is False
    )


def test_rust_candidate_write_service_missing_parse_client_fails_audit():
    module = _load_module()
    service = (REPO_ROOT / "backend/app/services/rust_candidate_write.py").read_text()
    summary = _summary(
        module,
        rust_candidate_write_service=service.replace(
            "async def parse_candidate_memory_table_fill_response(",
            "async def removed_parse_candidate_memory_table_fill_response(",
            1,
        ),
    )

    assert summary["stop_line"]["rust_candidate_write_service_ready"] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is False
    )


def test_table_fill_service_missing_candidate_parse_bridge_fails_audit():
    module = _load_module()
    service = (REPO_ROOT / "backend/app/services/table_fill.py").read_text()
    summary = _summary(
        module,
        table_fill_service=service.replace(
            "parsed_payload = await parse_candidate_memory_table_fill_response(",
            "parsed_payload = await removed_parse_candidate_memory_table_fill_response(",
            1,
        ),
    )

    assert summary["stop_line"]["table_fill_service_ready"] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is False
    )


def test_memory_rebuild_service_missing_python_apply_loop_fails_audit():
    module = _load_module()
    service = (REPO_ROOT / "backend/app/services/memory_rebuild.py").read_text()
    summary = _summary(
        module,
        memory_rebuild_service=service.replace(
            "apply_result = await apply_fill_instructions(",
            "apply_result = None  # drift",
            1,
        ),
    )

    assert summary["stop_line"]["memory_rebuild_service_ready"] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is False
    )


def test_memory_rebuild_service_missing_python_worker_gate_fails_audit():
    module = _load_module()
    service = (REPO_ROOT / "backend/app/services/memory_rebuild.py").read_text()
    summary = _summary(
        module,
        memory_rebuild_service=service.replace(
            "if not settings.PYTHON_MEMORY_REBUILD_WORKER_ENABLED:",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["memory_rebuild_service_ready"] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is False
    )


def test_table_fill_apply_plan_missing_stop_line_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_apply_plan.rs"
    ).read_text()
    summary = _summary(
        module,
        table_fill_apply_plan_rs=source.replace(
            "pub const MEMORY_TABLE_FILL_APPLY_PLAN_STOP_LINE",
            "pub const REMOVED_MEMORY_TABLE_FILL_APPLY_PLAN_STOP_LINE",
            1,
        ),
    )

    assert summary["stop_line"]["table_fill_apply_plan_source_ready"] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is False
    )


def test_table_fill_apply_plan_runtime_integration_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_apply_plan.rs"
    ).read_text()
    summary = _summary(module, table_fill_apply_plan_rs=source + "\nuse sqlx::PgPool;\n")

    assert summary["checks"]["table_fill_apply_plan_source"][
        "rust_apply_plan_stays_pure_prep_not_db_runtime"
    ] is False
    assert summary["stop_line"]["table_fill_apply_plan_source_ready"] is False


def test_queue_partition_plan_missing_shutdown_proof_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_rebuild_queue_partition_plan.rs"
    ).read_text()
    summary = _summary(
        module,
        queue_partition_plan_rs=source.replace(
            "missing: Python table_fill start/enqueue path must be unreachable",
            "shutdown details later",
            1,
        ),
    )

    assert summary["stop_line"]["queue_partition_plan_source_ready"] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is False
    )


def test_queue_partition_plan_runtime_wiring_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_rebuild_queue_partition_plan.rs"
    ).read_text()
    summary = _summary(module, queue_partition_plan_rs=source + '\nredis::cmd("LPUSH");\n')

    assert summary["checks"]["queue_partition_plan_source"][
        "queue_partition_plan_stays_pure_prep_not_runtime_wiring"
    ] is False
    assert summary["stop_line"]["queue_partition_plan_source_ready"] is False



def test_owner_flip_guard_missing_no_dual_consumer_evidence_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_rebuild_owner_flip_guard.rs"
    ).read_text()
    summary = _summary(
        module,
        owner_flip_guard_rs=source.replace(
            "no-dual-consumer evidence is missing",
            "consumer check later",
        ),
    )

    assert summary["checks"]["owner_flip_guard_source"][
        "owner_flip_guard_turns_missing_primitives_into_decision_gate"
    ] is False
    assert summary["stop_line"]["owner_flip_guard_source_ready"] is False


def test_owner_flip_guard_runtime_wiring_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_rebuild_owner_flip_guard.rs"
    ).read_text()
    summary = _summary(module, owner_flip_guard_rs=source + '\nredis::cmd("LPUSH");\n')

    assert summary["checks"]["owner_flip_guard_source"][
        "owner_flip_guard_stays_prep_not_runtime_wiring"
    ] is False
    assert summary["stop_line"]["owner_flip_guard_source_ready"] is False

def test_runtime_start_gate_missing_table_fill_blocker_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_rebuild_runtime_start_gate.rs"
    ).read_text()
    summary = _summary(
        module,
        runtime_start_gate_rs=source.replace(
            "table_fill runtime start remains Python-owned",
            "table_fill can start elsewhere",
            1,
        ),
    )

    assert summary["stop_line"]["runtime_start_gate_source_ready"] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is False
    )


def test_runtime_start_gate_queue_cutover_claim_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_rebuild_runtime_start_gate.rs"
    ).read_text()
    summary = _summary(
        module,
        runtime_start_gate_rs=source + '\nconst QUEUE: &str = "rust-memory-rebuild-table-fill";\n',
    )

    assert summary["checks"]["runtime_start_gate_source"][
        "runtime_start_gate_stays_prep_not_queue_cutover"
    ] is False
    assert summary["stop_line"]["runtime_start_gate_source_ready"] is False


def test_table_fill_apply_runtime_missing_repository_trait_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_apply_runtime.rs"
    ).read_text()
    summary = _summary(
        module,
        table_fill_apply_runtime_rs=source.replace(
            "pub trait MemoryTableFillMutationRepository",
            "pub trait RemovedMemoryTableFillMutationRepository",
            1,
        ),
    )

    assert summary["stop_line"]["table_fill_apply_runtime_source_ready"] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is False
    )


def test_table_fill_apply_runtime_live_sql_wiring_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_apply_runtime.rs"
    ).read_text()
    summary = _summary(module, table_fill_apply_runtime_rs=source + "\nuse sqlx::PgPool;\n")

    assert summary["checks"]["table_fill_apply_runtime_source"][
        "rust_apply_runtime_stays_repository_neutral_not_live_wiring"
    ] is False
    assert summary["stop_line"]["table_fill_apply_runtime_source_ready"] is False



def test_table_fill_response_parser_missing_coat_parser_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_response_parser.rs"
    ).read_text()
    summary = _summary(
        module,
        table_fill_response_parser_rs=source.replace(
            "pub fn parse_memory_table_fill_coat_response(",
            "pub fn removed_parse_memory_table_fill_coat_response(",
            1,
        ),
    )

    assert summary["stop_line"]["table_fill_response_parser_source_ready"] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is False
    )


def test_table_fill_response_parser_live_runtime_wiring_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_response_parser.rs"
    ).read_text()
    summary = _summary(module, table_fill_response_parser_rs=source + "\nuse sqlx::PgPool;\n")

    assert summary["checks"]["table_fill_response_parser_source"][
        "rust_response_parser_stays_pure_parser_not_live_runtime"
    ] is False
    assert summary["stop_line"]["table_fill_response_parser_source_ready"] is False

def test_table_fill_sql_repository_missing_audit_insert_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_sql_repository.rs"
    ).read_text()
    summary = _summary(
        module,
        table_fill_sql_repository_rs=source.replace(
            "INSERT INTO memory_audit_log",
            "INSERT INTO removed_audit_table",
            1,
        ),
    )

    assert summary["stop_line"]["table_fill_sql_repository_source_ready"] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is False
    )


def test_table_fill_sql_repository_route_wiring_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_sql_repository.rs"
    ).read_text()
    summary = _summary(module, table_fill_sql_repository_rs=source + '\naxum::Router::new().route("/x", get(handler));\n')

    assert summary["checks"]["table_fill_sql_repository_source"][
        "sql_repository_stays_unmounted_not_owner_flip"
    ] is False
    assert summary["stop_line"]["table_fill_sql_repository_source_ready"] is False



def test_table_fill_embedding_runtime_missing_gateway_trait_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_embedding_runtime.rs"
    ).read_text()
    summary = _summary(
        module,
        table_fill_embedding_runtime_rs=source.replace(
            "pub trait MemoryTableFillEmbeddingGateway",
            "pub trait RemovedMemoryTableFillEmbeddingGateway",
            1,
        ),
    )

    assert summary["stop_line"]["table_fill_embedding_runtime_source_ready"] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is False
    )


def test_table_fill_embedding_runtime_live_provider_wiring_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_embedding_runtime.rs"
    ).read_text()
    summary = _summary(
        module,
        table_fill_embedding_runtime_rs=source + "\nexecute_embedding_runtime();\n",
    )

    assert summary["checks"]["table_fill_embedding_runtime_source"][
        "embedding_runtime_stays_repository_neutral_not_live_wiring"
    ] is False
    assert summary["stop_line"]["table_fill_embedding_runtime_source_ready"] is False


def test_table_fill_finalize_plan_missing_token_task_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_finalize_plan.rs"
    ).read_text()
    summary = _summary(
        module,
        table_fill_finalize_plan_rs=source.replace(
            'task_type: "table_fill".to_string()',
            'task_type: "main_chat".to_string()',
            1,
        ),
    )

    assert summary["stop_line"]["table_fill_finalize_plan_source_ready"] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is False
    )


def test_table_fill_finalize_plan_live_wiring_fails_audit():
    module = _load_module()
    source = (
        REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_finalize_plan.rs"
    ).read_text()
    summary = _summary(module, table_fill_finalize_plan_rs=source + "\nuse sqlx::PgPool;\n")

    assert summary["checks"]["table_fill_finalize_plan_source"][
        "finalize_plan_stays_pure_plan_not_live_followup_runtime"
    ] is False
    assert summary["stop_line"]["table_fill_finalize_plan_source_ready"] is False


def test_candidate_table_fill_apply_missing_gate_fails_audit():
    module = _load_module()
    source = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=source.replace(
            'forbid_production_write("memory table-fill apply primitive")',
            'forbid_production_write("renamed primitive")',
            1,
        ),
    )

    assert summary["stop_line"]["candidate_table_fill_apply_source_ready"] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is False
    )


def test_candidate_table_fill_apply_queue_cutover_claim_fails_audit():
    module = _load_module()
    source = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=source + '\nconst RUST_MEMORY_REBUILD_TABLE_FILL_QUEUE_NAME: &str = "x";\n',
    )

    assert summary["checks"]["candidate_table_fill_apply_source"][
        "candidate_write_apply_primitive_does_not_add_table_fill_queue_cutover"
    ] is False
    assert summary["stop_line"]["candidate_table_fill_apply_source_ready"] is False


def test_candidate_write_missing_runtime_start_gate_fails_audit():
    module = _load_module()
    source = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=source.replace(
            "validate_candidate_memory_rebuild_runtime_start_mode(&request.mode)",
            "Ok::<(), String>(())",
        ),
    )

    assert summary["checks"]["candidate_table_fill_apply_source"][
        "candidate_write_runtime_start_validates_gate_before_enqueue"
    ] is False
    assert summary["stop_line"]["candidate_table_fill_apply_source_ready"] is False


def test_app_table_fill_apply_public_route_claim_fails_audit():
    module = _load_module()
    source = (REPO_ROOT / "rust/crates/api-shell/src/app.rs").read_text()
    summary = _summary(
        module,
        app_rs=source + '\n.route("/api/v1/memory/table-fill-apply", post(handler))\n',
    )

    assert summary["stop_line"]["app_internal_table_fill_apply_route_ready"] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is False
    )


def test_runtime_truth_missing_table_fill_all_python_note_fails_audit():
    module = _load_module()
    ownership = (
        REPO_ROOT / "rust/crates/api-shell/src/runtime_domain_ownership.rs"
    ).read_text()
    summary = _summary(
        module,
        runtime_domain_ownership=ownership.replace(
            "table_fill/all plus memory public rebuild/status routes and all public writes except exact vector-clear DELETE remain Python-owned",
            "public /api traffic remains hybrid-owned",
            1,
        ),
    )

    assert summary["stop_line"]["runtime_truth_ready"] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is False
    )


def test_prep_doc_missing_missing_primitives_section_fails_audit():
    module = _load_module()
    doc = (
        REPO_ROOT
        / "docs/backend-rust/phase-d-memory-rebuild-table-fill-all-runtime-prep-20260412.md"
    ).read_text()
    summary = _summary(
        module,
        phase_d_prep_doc=doc.replace(
            "## Exact missing primitives before a truthful `table_fill` / `all` owner flip",
            "## Notes",
            1,
        ),
    )

    assert summary["stop_line"]["phase_d_prep_doc_ready"] is False
    assert (
        summary["stop_line"][
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        ]
        is False
    )
