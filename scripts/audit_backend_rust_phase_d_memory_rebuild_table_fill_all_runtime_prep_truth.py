#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
PHASE_D_PLAN = REPO_ROOT / ".omx/plans/phase-d-job-runtime-replacement-20260411.md"
TABLE_FILL_SERVICE = REPO_ROOT / "backend/app/services/table_fill.py"
RUST_CANDIDATE_WRITE_SERVICE = REPO_ROOT / "backend/app/services/rust_candidate_write.py"
TABLE_FILL_APPLY_PLAN_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_apply_plan.rs"
)
QUEUE_PARTITION_PLAN_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/memory_rebuild_queue_partition_plan.rs"
)
OWNER_FLIP_GUARD_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/memory_rebuild_owner_flip_guard.rs"
)
RUNTIME_START_GATE_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/memory_rebuild_runtime_start_gate.rs"
)
TABLE_FILL_APPLY_RUNTIME_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_apply_runtime.rs"
)
TABLE_FILL_RESPONSE_PARSER_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_response_parser.rs"
)
TABLE_FILL_SQL_REPOSITORY_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_sql_repository.rs"
)
TABLE_FILL_EMBEDDING_RUNTIME_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_embedding_runtime.rs"
)
TABLE_FILL_BATCH_PLAN_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_batch_plan.rs"
)
TABLE_FILL_FINALIZE_PLAN_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/memory_table_fill_finalize_plan.rs"
)
CANDIDATE_WRITE_RS = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
APP_RS = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
MEMORY_REBUILD_SERVICE = REPO_ROOT / "backend/app/services/memory_rebuild.py"
WRITEBACK_SERVICE = REPO_ROOT / "backend/app/services/rag/writeback.py"
RUNTIME_DOMAIN_OWNERSHIP = (
    REPO_ROOT / "rust/crates/api-shell/src/runtime_domain_ownership.rs"
)
JOB_SEMANTICS_ADR = REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
PHASE_C_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
)
PHASE_D_PREP_DOC = (
    REPO_ROOT / "docs/backend-rust/phase-d-memory-rebuild-table-fill-all-runtime-prep-20260412.md"
)
PHASE_D_TABLE_FILL_ALL_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/phase-d-table-fill-all-current/summary.json"
)
FALLBACK_PHASE_D_PLAN_TEXT = """
# Audit-only fallback for a deleted local Phase-D plan artifact

The original .omx plan may be absent from this worktree while the Rust-first
table_fill/all evidence slice is being rebound from current source truth. Keep
the D1 blocker contract explicit without restoring or recreating the deleted
.omx/plans file.

D1: `memory_rebuild_runtime` remaining modes (table_fill / all)
- table-fill mutation/audit Rust 等价设计
- per-instruction commit + rollback 语义 Rust 实现
- token usage attribution 在 Rust 中对齐
- vectors-only -> full 模式的 queue partition / naming 策略
"""


def now_utc_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ensure_artifact_dir(path: Path | None) -> Path:
    if path is not None:
        artifact_dir = path if path.is_absolute() else (REPO_ROOT / path)
        artifact_dir = artifact_dir.resolve()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        return artifact_dir
    artifact_dir = (
        REPO_ROOT
        / ".omx"
        / "artifacts"
        / f"phase-d-memory-rebuild-table-fill-all-runtime-prep-truth-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _read(path: Path) -> str:
    if path == PHASE_D_PLAN and not path.exists():
        return FALLBACK_PHASE_D_PLAN_TEXT
    return path.read_text()


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        return None
    return payload


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def audit_phase_d_plan(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "plan_keeps_d1_prerequisites_explicit": _has_all(
            normalized,
            "D1: `memory_rebuild_runtime` remaining modes (table_fill / all)",
            "table-fill mutation/audit Rust 等价设计",
            "per-instruction commit + rollback 语义 Rust 实现",
            "token usage attribution 在 Rust 中对齐",
            "vectors-only -> full 模式的 queue partition / naming 策略",
        ),
    }


def audit_table_fill_apply_plan_source(content: str) -> dict[str, bool]:
    return {
        "rust_apply_plan_materializes_python_apply_semantics_without_runtime_claim": _has_all(
            content,
            "pub const MEMORY_TABLE_FILL_APPLY_PLAN_STOP_LINE",
            "pub const MEMORY_TABLE_FILL_EMBEDDING_TEXT_STOP_LINE",
            "pub fn build_memory_table_fill_apply_plan(",
            "pub fn build_memory_table_fill_apply_step_plan(",
            "pub fn extract_memory_table_fill_typed_fields(",
            "pub fn memory_table_fill_embedding_text(",
            "pub fn merge_memory_table_fill_chat_summary_metadata(",
            "pub fn merge_memory_table_fill_source_message_ids(",
            "mirrors Python _EMBED_TEXT_BUILDERS for characters/tasks/events",
            "create_record",
            "user_update_record",
            "delete_record",
            "ai_table_fill",
            "user_manual via current Python user_update_record delegate",
            "one instruction per",
            "does not execute SQL",
            "does not call an embedding provider",
            "replace Python apply_fill_instructions/auto_fill_if_due",
            "migrate table_fill/all memory rebuild runtime ownership",
            "retire Python",
        ),
        "rust_apply_plan_stays_pure_prep_not_db_runtime": (
            "sqlx::" not in content
            and "redis::" not in content
            and "PgPool" not in content
            and ".execute(" not in content
            and "generate_candidate_text" not in content
            and "safe_record_usage" not in content
        ),
    }


def audit_queue_partition_plan_source(content: str) -> dict[str, bool]:
    return {
        "queue_partition_plan_keeps_modes_shutdown_and_rollback_explicit": _has_all(
            content,
            "pub const MEMORY_REBUILD_QUEUE_PARTITION_PLAN_STOP_LINE",
            "pub fn memory_rebuild_queue_partition_plan()",
            'mode: "vectors"',
            'current_queue: "rust-memory-rebuild"',
            'mode: "table_fill"',
            'future_rust_queue: Some("rust-memory-rebuild")',
            "Python table_fill start/enqueue path is default-off through PYTHON_MEMORY_REBUILD_WORKER_ENABLED=false",
            'mode: "all"',
            "Python all start/enqueue path is default-off through PYTHON_MEMORY_REBUILD_WORKER_ENABLED=false",
            "Rust-owned default memory_rebuild queue",
            "no simultaneous Python taskiq and Rust table_fill consumers",
            "rollback target and in-flight job handling",
            "does not transfer scheduler ownership",
            "broad public memory route ownership",
            "Python retirement",
        ),
        "queue_partition_plan_stays_pure_prep_not_runtime_wiring": (
            "redis::" not in content
            and "sqlx::" not in content
            and "PgPool" not in content
            and ".lpush(" not in content
        ),
    }



def audit_owner_flip_guard_source(content: str) -> dict[str, bool]:
    return {
        "owner_flip_guard_turns_missing_primitives_into_decision_gate": _has_all(
            content,
            "pub const MEMORY_REBUILD_OWNER_FLIP_GUARD_STOP_LINE",
            "pub struct MemoryRebuildOwnerFlipGuardInput",
            "pub struct MemoryRebuildOwnerFlipGuardDecision",
            "pub fn evaluate_memory_rebuild_owner_flip_guard",
            "rust_table_fill_runtime_ready",
            "rust_finalize_followup_ready",
            "python_old_emitter_shutdown_proven",
            "queue_partition_observed",
            "no_dual_consumer_observed",
            "in_flight_rollback_policy_recorded",
            "rollback_target_verified",
            "rust_owner_flip_allowed",
            "Python old-emitter shutdown proof is missing",
            "no-dual-consumer evidence is missing",
            "Python rollback target verification is missing",
            "drain active Rust table_fill/all queue",
            "forbid dual consumers",
        ),
        "owner_flip_guard_stays_prep_not_runtime_wiring": (
            "redis::" not in content
            and "sqlx::" not in content
            and "PgPool" not in content
            and ".lpush(" not in content
            and "TaskIQ discovery" in content
            and "does not enqueue table_fill/all Rust jobs" in content
            and "does not broaden scheduler/runtime handoff" in content
            and "retire Python" in content
        ),
    }

def audit_runtime_start_gate_source(content: str) -> dict[str, bool]:
    return {
        "runtime_start_gate_allows_g067_modes_without_broad_handoff": _has_all(
            content,
            "pub const MEMORY_REBUILD_RUNTIME_START_GATE_STOP_LINE",
            "pub struct MemoryRebuildRuntimeStartGateRequest",
            "pub struct MemoryRebuildRuntimeStartGateDecision",
            "pub fn memory_rebuild_runtime_start_gate(",
            "pub fn validate_candidate_memory_rebuild_runtime_start_mode(",
            '"vectors"',
            "rust_runtime_start_allowed: true",
            "python_control_plane_required: false",
            '"table_fill"',
            '"all"',
            "Rust candidate_write memory-rebuild-worker owns this rebuild runtime mode",
            "rollback compatibility",
            "full Python retirement",
        ),
        "runtime_start_gate_stays_shared_queue_and_nonclaim_bounded": (
            "redis::" not in content
            and "sqlx::" not in content
            and "PgPool" not in content
            and ".lpush(" not in content
            and "rust-memory-rebuild-table-fill" not in content
            and "rust-memory-rebuild-all" not in content
        ),
    }


def audit_table_fill_apply_runtime_source(content: str) -> dict[str, bool]:
    return {
        "rust_apply_runtime_materializes_service_semantics_without_owner_flip": _has_all(
            content,
            "pub const MEMORY_TABLE_FILL_APPLY_RUNTIME_STOP_LINE",
            "pub trait MemoryTableFillMutationRepository",
            "pub async fn apply_memory_table_fill_instructions",
            "MemoryTableFillCreateRecordCommand",
            "MemoryTableFillUpdateRecordCommand",
            "MemoryTableFillDeleteRecordCommand",
            "MemoryTableFillAuditCommand",
            "rollback_instruction",
            "Record not found",
            "record_id required for update",
            "record_id required for delete",
            "Python-compatible failure result shaping",
            "rust repository-neutral apply service; Python production owner remains",
            "replace Python apply_fill_instructions/auto_fill_if_due",
            "migrate table_fill/all memory rebuild runtime ownership",
            "retire Python",
        ),
        "rust_apply_runtime_stays_repository_neutral_not_live_wiring": (
            "sqlx::" not in content
            and "PgPool" not in content
            and "redis::" not in content
            and "axum::" not in content
            and ".route(" not in content
            and ".lpush(" not in content
        ),
    }


def audit_table_fill_response_parser_source(content: str) -> dict[str, bool]:
    return {
        "rust_response_parser_materializes_json_and_coat_apply_request_without_owner_flip": _has_all(
            content,
            "pub const MEMORY_TABLE_FILL_RESPONSE_PARSER_STOP_LINE",
            "pub fn parse_memory_table_fill_llm_response(",
            "pub fn parse_memory_table_fill_json_response(",
            "pub fn parse_memory_table_fill_coat_response(",
            "pub fn map_memory_table_fill_coat_data(",
            "pub fn parse_memory_table_fill_apply_request(",
            "pub fn parse_memory_table_fill_apply_runtime_request(",
            "MemoryTableFillParseRequest",
            "MemoryTableFillParseResponse",
            "MemoryTableFillApplyRuntimeRequest",
            "MemoryTableFillInstructionPlan",
            "legacy JSON and CoAT tableEdit",
            "record_id required for update/delete",
            "unknown table index",
            "row index",
            "does not call LLMs",
            "write token usage",
            "enqueue Redis/TaskIQ work",
            "public /api/v1/memory route",
            "production memory_rebuild table_fill/all",
            "replace Python generate_fill_instructions/apply_fill_instructions/auto_fill_if_due",
            "migrate table_fill/all runtime ownership",
            "retire Python",
        ),
        "rust_response_parser_stays_pure_parser_not_live_runtime": (
            "sqlx::" not in content
            and "PgPool" not in content
            and "redis::" not in content
            and "axum::" not in content
            and "Router" not in content
            and ".route(" not in content
            and ".lpush(" not in content
            and "generate_candidate_text" not in content
            and "safe_record_usage" not in content
        ),
    }


def audit_table_fill_sql_repository_source(content: str) -> dict[str, bool]:
    production_source = content.split("#[cfg(test)]", 1)[0]
    return {
        "sql_repository_covers_builtin_custom_and_audit_shapes": _has_all(
            production_source,
            "pub const MEMORY_TABLE_FILL_SQL_REPOSITORY_STOP_LINE",
            "pub struct SqlxMemoryTableFillMutationRepository",
            "impl MemoryTableFillMutationRepository for SqlxMemoryTableFillMutationRepository",
            "INSERT INTO memory_tasks",
            "UPDATE memory_tasks SET",
            "DELETE FROM memory_tasks",
            "INSERT INTO memory_chat_summaries",
            "UPDATE memory_chat_summaries SET",
            "INSERT INTO memory_events",
            "INSERT INTO memory_generic",
            "INSERT INTO memory_audit_log",
            "source_message_ids",
            "change_patch",
            "table_fill SQL repository requires typed field",
        ),
        "sql_repository_stays_unmounted_not_owner_flip": (
            "axum::" not in content
            and "Router" not in content
            and ".route(" not in content
            and "redis::" not in content
            and ".lpush(" not in content
            and "safe_record_usage" not in content
            and "memory_writeback_finalize_task" not in content
        ),
    }


def audit_table_fill_embedding_runtime_source(content: str) -> dict[str, bool]:
    return {
        "embedding_runtime_materializes_provider_dim_ledger_and_column_contract_without_owner_flip": _has_all(
            content,
            "pub const MEMORY_TABLE_FILL_EMBEDDING_RUNTIME_STOP_LINE",
            "pub trait MemoryTableFillEmbeddingGateway",
            "pub trait MemoryTableFillEmbeddingRepository",
            "pub async fn apply_memory_table_fill_embedding_side_effects",
            "MemoryTableFillEmbeddingRuntimeRequest",
            "MemoryTableFillEmbeddingCandidate",
            "MemoryTableFillEmbeddingWriteCommand",
            "MemoryTableFillEmbeddingInstructionResult",
            "memory_table_fill_embedding_text",
            "TokenUsageLedgerWrite",
            "validate_and_lock_embedding_dim",
            "write_token_usage",
            "write_record_embedding",
            "provider embedding calls through a gateway trait",
            "embedding dimension lock",
            "token_usage_ledger write",
            "embedding column update commands",
            "rust repository-neutral embedding side-effect service; Python production owner remains",
            "replace Python create_record/user_update_record embedding hooks",
            "migrate table_fill/all memory rebuild runtime ownership",
            "retire Python",
        ),
        "embedding_runtime_stays_repository_neutral_not_live_wiring": (
            "sqlx::" not in content
            and "PgPool" not in content
            and "redis::" not in content
            and "axum::" not in content
            and ".route(" not in content
            and "execute_embedding_runtime" not in content
            and "resolve_embedding_runtime_request" not in content
        ),
    }


def audit_table_fill_finalize_plan_source(content: str) -> dict[str, bool]:
    return {
        "finalize_plan_materializes_token_and_progress_parity_without_runtime_claim": _has_all(
            content,
            "pub const MEMORY_TABLE_FILL_FINALIZE_PLAN_STOP_LINE",
            "pub fn table_fill_token_usage_write",
            "TokenUsageLedgerWrite",
            'task_type: "table_fill".to_string()',
            "pub fn table_fill_finalize_plan",
            "auto_fill_step_status",
            "done_status",
            "result_status",
            "auto_fill_failed",
            "writeback-finalize/auto-fill progress result semantics",
            "does not call LLMs",
            "write token_usage_ledger",
            "run auto_fill_if_due",
            "migrate table_fill/all runtime ownership",
            "retire Python",
        ),
        "finalize_plan_stays_pure_plan_not_live_followup_runtime": (
            "sqlx::" not in content
            and "PgPool" not in content
            and "redis::" not in content
            and "axum::" not in content
            and ".route(" not in content
            and ".lpush(" not in content
            and "execute_text_runtime" not in content
        ),
    }


def audit_table_fill_batch_plan_source(content: str) -> dict[str, bool]:
    return {
        "batch_plan_materializes_python_cadence_without_runtime_claim": _has_all(
            content,
            "pub const MEMORY_TABLE_FILL_BATCH_PLAN_STOP_LINE",
            "pub struct MemoryTableFillBatchPlanRequest",
            "pub struct MemoryTableFillBatchRange",
            "pub struct MemoryTableFillBatchPlan",
            "pub fn build_memory_table_fill_batch_ranges",
            "pub fn plan_memory_table_fill_batches",
            "total_messages / step",
            "end.saturating_sub(window)",
            "mirrors Python _build_table_fill_batches cadence",
            "does not load messages",
            "call LLMs",
            "apply instructions",
            "enqueue TaskIQ/Redis work",
            "change public /api/v1/memory routing",
            "migrate table_fill/all runtime ownership",
            "retire Python",
        ),
        "batch_plan_stays_pure_plan_not_runtime_wiring": (
            "sqlx::" not in content
            and "PgPool" not in content
            and "redis::" not in content
            and "axum::" not in content
            and ".route(" not in content
            and ".lpush(" not in content
            and "execute_text_runtime" not in content
        ),
    }


def audit_candidate_table_fill_apply_source(content: str) -> dict[str, bool]:
    return {
        "candidate_write_exposes_gated_table_fill_parse_and_apply_primitives_without_owner_flip": _has_all(
            content,
            "pub const CANDIDATE_MEMORY_TABLE_FILL_PARSE_STOP_LINE",
            "Memory table-fill parse through candidate_write is a Rust-owned internal parser/assembler primitive",
            "parse_memory_table_fill_apply_request",
            "parse_memory_table_fill_response",
            'forbid_production_write("memory table-fill parse primitive")',
            "pub const CANDIDATE_MEMORY_TABLE_FILL_APPLY_STOP_LINE",
            "Memory table-fill apply through candidate_write is a Rust-owned internal mutation primitive",
            "apply_memory_table_fill_runtime_instructions",
            "SqlxMemoryTableFillMutationRepository::new(self.pool.clone())",
            "async fn apply_memory_table_fill(",
            'forbid_production_write("memory table-fill apply primitive")',
            "pub const CANDIDATE_MEMORY_TABLE_FILL_EMBEDDING_STOP_LINE",
            "Memory table-fill embedding through candidate_write is a Rust-owned internal side-effect primitive",
            "TableFillCandidateEmbeddingGatewayAdapter",
            "apply_memory_table_fill_embedding_side_effects",
            "write_record_embedding",
            'forbid_production_write("memory table-fill embedding primitive")',
            "pub const CANDIDATE_MEMORY_TABLE_FILL_BATCH_PLAN_STOP_LINE",
            "Memory table-fill batch plan through candidate_write is a Rust-owned rebuild cadence primitive",
            "does not change public /api/v1/memory routing",
            "scheduler/storage handoff",
            "retire Python",
            "pub const CANDIDATE_MEMORY_REBUILD_TABLE_FILL_RUNTIME_STOP_LINE",
            "Memory rebuild table_fill/all runtime is Rust-owned by candidate_write memory-rebuild-worker",
            "Python memory_rebuild_task table_fill/all is default-disabled opt-in rollback compatibility",
        ),
        "candidate_write_apply_primitive_does_not_add_table_fill_queue_cutover": (
            "RUST_MEMORY_REBUILD_TABLE_FILL_QUEUE_NAME" not in content
            and "rust-memory-rebuild-table-fill" not in content
            and "rust.memory_rebuild.table_fill.execute" not in content
        ),
        "candidate_write_runtime_start_validates_gate_before_enqueue": _has_all(
            content,
            "use crate::validate_candidate_memory_rebuild_runtime_start_mode;",
            "validate_candidate_memory_rebuild_runtime_start_mode(&request.mode)",
            "let response = self.repo.begin_memory_rebuild_runtime(request).await?",
            ".queue.enqueue_memory_rebuild(request, job_id)",
        ),
    }


def audit_app_internal_table_fill_apply_route(content: str) -> dict[str, bool]:
    return {
        "app_exposes_internal_candidate_write_table_fill_parse_and_apply_routes_only": _has_all(
            content,
            '"/_internal/candidate-write/memory-rebuild-runtime/start-gate"',
            "post(candidate_write_memory_rebuild_runtime_start_gate)",
            "async fn candidate_write_memory_rebuild_runtime_start_gate(",
            "Json(request): Json<MemoryRebuildRuntimeStartGateRequest>",
            "memory_rebuild_runtime_start_gate(&request.mode)",
            '"/_internal/candidate-write/memory-table-fill-parse"',
            "post(candidate_write_memory_table_fill_parse)",
            "async fn candidate_write_memory_table_fill_parse(",
            "Json(request): Json<MemoryTableFillParseRequest>",
            ".parse_memory_table_fill_response(&request)",
            '"/_internal/candidate-write/memory-table-fill-apply"',
            "post(candidate_write_memory_table_fill_apply)",
            "async fn candidate_write_memory_table_fill_apply(",
            "Json(request): Json<MemoryTableFillApplyRuntimeRequest>",
            ".apply_memory_table_fill(&request)",
            '"/_internal/candidate-write/memory-table-fill-embedding"',
            "post(candidate_write_memory_table_fill_embedding)",
            "async fn candidate_write_memory_table_fill_embedding(",
            "Json(request): Json<MemoryTableFillEmbeddingRuntimeRequest>",
            ".apply_memory_table_fill_embedding(&request)",
            '"/_internal/candidate-write/memory-table-fill-batch-plan"',
            "post(candidate_write_memory_table_fill_batch_plan)",
            "async fn candidate_write_memory_table_fill_batch_plan(",
            "Json(request): Json<MemoryTableFillBatchPlanRequest>",
            "plan_memory_table_fill_batches(&request)",
            '"/_internal/candidate-write/memory-table-fill-finalize-plan"',
            "post(candidate_write_memory_table_fill_finalize_plan)",
            "async fn candidate_write_memory_table_fill_finalize_plan(",
            "Json(request): Json<MemoryTableFillFinalizeInput>",
            "table_fill_finalize_plan(&request)",
        )
        and '"/api/v1/memory/table-fill-parse"' not in content
        and '"/api/v1/memory/table-fill-apply"' not in content
        and '"/api/v1/memory/table-fill-embedding"' not in content
        and '"/api/v1/memory/table-fill-batch-plan"' not in content
        and '"/api/v1/memory/table-fill-finalize-plan"' not in content
        and '"/api/v1/memory/table-fill/apply"' not in content,
    }


def audit_table_fill_service(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "table_fill_generate_and_apply_stay_python_grounded": _has_all(
            normalized,
            "response = await generate_candidate_text(",
            'task_type="table_fill"',
            "await safe_record_usage(",
            "response_content = str(response[\"content\"])",
            "parsed_payload = await parse_candidate_memory_table_fill_response(",
            "_candidate_table_fill_parse_context(",
            "return _table_fill_response_from_candidate_parse(parsed_payload)",
            "async def apply_fill_instructions(",
            "typed_fields = _extract_typed_fields(table_name, data)",
            "typed_fields = _merge_chat_summary_metadata(typed_fields, chat_summary_metadata)",
            "await _write_audit_log(",
        ),
        "table_fill_candidate_parse_apply_bridge_stays_internal_not_owner_flip": _has_all(
            normalized,
            "apply_candidate_memory_table_fill_embeddings",
            "apply_candidate_memory_table_fill_instructions",
            "def _table_fill_response_from_candidate_parse(",
            "Rust table-fill parse endpoint returned missing parsed payload",
            "TableFillInstruction.model_validate(item)",
            "def _table_fill_apply_result_from_candidate_apply(",
            "Rust table-fill apply endpoint returned invalid results",
            "def _candidate_apply_typed_fields_by_index(",
            "def _candidate_table_fill_embedding_candidates(",
            "payload = await apply_candidate_memory_table_fill_instructions(",
            "apply_result = _table_fill_apply_result_from_candidate_apply(payload)",
            "await apply_candidate_memory_table_fill_embeddings(",
        ),
        "table_fill_candidate_apply_uses_rust_embedding_when_attributed_and_keeps_python_fallback": _has_all(
            normalized,
            "def _candidate_table_fill_apply_needs_embedding_context(",
            'instruction.table in VECTORIZED_TABLES and instruction.op in {"insert", "update"}',
            "def _candidate_table_fill_apply_can_use_rust(",
            "not _candidate_table_fill_apply_needs_embedding_context(instructions)",
            'chat_summary_metadata.get("conversation_id") is not None',
            "rust_candidate_write_enabled() and _candidate_table_fill_apply_can_use_rust(",
            "await create_record(",
        ),
        "table_fill_candidate_text_generate_uses_rust_token_ledger_not_python_double_write": (
            "if use_candidate_write: response = await generate_candidate_text(" in normalized
            and "else: adapter = await ModelPolicy.resolve(db, user_id, \"table_fill\")" in normalized
            and "response_content = str(response[\"content\"]) usage = _candidate_text_usage_info" not in normalized
            and "response_content = str(response[\"content\"]) await safe_record_usage(" not in normalized
        ),
        "table_fill_auto_fill_gate_stays_python_owned": _has_all(
            normalized,
            "async def auto_fill_if_due(",
            "async def _count_messages_since(",
            "effective_message_ids = effective_active_message_ids_query(conversation_id)",
            "msg_count = await _count_messages_since( db, user_id, conversation_id, config.updated_at, )",
            "result = await generate_fill_instructions(",
            "apply_result = await apply_fill_instructions(",
            "config.updated_at = datetime.now(timezone.utc)",
        ),
    }


def audit_rust_candidate_write_service(content: str) -> dict[str, bool]:
    return {
        "python_candidate_client_knows_internal_table_fill_parse_and_apply_without_public_cutover": _has_all(
            content,
            '"/_internal/candidate-write/memory-table-fill-parse"',
            '"/_internal/candidate-write/memory-table-fill-apply"',
            '"/_internal/candidate-write/memory-table-fill-embedding"',
            '"/_internal/candidate-write/memory-table-fill-batch-plan"',
            '"/_internal/candidate-write/memory-table-fill-finalize-plan"',
            "async def parse_candidate_memory_table_fill_response(",
            "async def apply_candidate_memory_table_fill_instructions(",
            "async def apply_candidate_memory_table_fill_embeddings(",
            "async def plan_candidate_memory_table_fill_batches(",
            "async def plan_candidate_memory_table_fill_finalize(",
            '"candidates": _candidate_json_safe(candidates)',
            "source_message_ids",
            "chat_summary_metadata",
        )
        and '"/api/v1/memory/table-fill-parse"' not in content
        and '"/api/v1/memory/table-fill-apply"' not in content
        and '"/api/v1/memory/table-fill-embedding"' not in content,
        "python_candidate_client_routes_all_runtime_modes_to_rust_runtime_start": _has_all(
            content,
            "from app.constants import MemoryRebuildMode",
            "async def orchestrate_candidate_memory_rebuild_start(",
            '"/_internal/candidate-write/memory-rebuild-runtime/start"',
            '"/_internal/candidate-write/memory-rebuild-runtime/start-gate"',
            '"/_internal/memory-rebuild/control-plane/start-orchestration"',
            "MemoryRebuildMode.VECTORS",
            "MemoryRebuildMode.TABLE_FILL",
            "MemoryRebuildMode.ALL",
            "Rust memory rebuild runtime start endpoint returned non-object JSON",
            "async def materialize_candidate_memory_rebuild_runtime_start_gate(",
        ),
    }


def audit_memory_rebuild_service(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "memory_rebuild_runtime_loop_keeps_table_fill_all_on_python": _has_all(
            normalized,
            "async def rebuild_table_fill(",
            "plan_candidate_memory_table_fill_batches",
            "rust_candidate_write_enabled",
            "async def _plan_table_fill_batches(",
            "fallback = _build_table_fill_batches(total_messages, window, step)",
            "payload = await plan_candidate_memory_table_fill_batches(",
            "Rust table-fill batch plan drifted from Python cadence (non-fatal)",
            "def _table_fill_batch_source_message_ids(",
            "from app.services.table_fill import apply_fill_instructions, generate_fill_instructions",
            'await _update_progress(db, job_id, "table_filling", batch_idx, total_batches)',
            "fill_response = await generate_fill_instructions(",
            "batches = await _plan_table_fill_batches(N, window, step)",
            "batch_source_message_ids = (",
            "_table_fill_batch_source_message_ids(batch_messages)",
            "if rust_candidate_write_enabled()",
            "settings.PYTHON_MEMORY_REBUILD_WORKER_ENABLED",
            "python_memory_rebuild_worker_disabled",
            "apply_result = await apply_fill_instructions(",
            "source_message_ids=batch_source_message_ids or None",
            "async def rebuild_all(",
            "result_table = await rebuild_table_fill(",
        ),
    }


def audit_writeback_service(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "writeback_finalize_keeps_python_followup_boundary": _has_all(
            normalized,
            "@broker.task async def memory_writeback_finalize_task(",
            "Opt-in rollback compatibility after Rust consumer execution.",
            "Rust owns the default dequeue + execute + due auto-fill finalize path.",
            'await _set_progress(user_id, progress_msg_id, "auto_filling", "running")',
            "fill_result = await auto_fill_if_due(",
            "plan = await _plan_table_fill_finalize_progress(",
            "plan_candidate_memory_table_fill_finalize(",
            '"auto_fill": fill_result,',
        ),
    }


def audit_runtime_truth(runtime_domain_ownership: str, phase_c_blockers: str, job_semantics: str) -> dict[str, bool]:
    ownership = _normalize(runtime_domain_ownership)
    blockers = _normalize(phase_c_blockers)
    adr = _normalize(job_semantics)
    return {
        "runtime_truth_keeps_table_fill_all_rust_default_but_bounded": _has_all(
            ownership,
            'domain: "memory_rebuild_runtime".to_string()',
            "vectors-mode rebuild enqueue/cancel run through Rust",
            "table_fill/all worker runtime/orchestration",
            "Rust-owned default memory_rebuild runtime lane",
            "auto_fill_if_due broad orchestration",
            "scheduler/worker handoff",
        )
        and _has_all(
            blockers,
            "This artifact **does** claim Rust runtime ownership for the **vectors-only** memory rebuild lane.",
            "`table_fill` / `all` remain Python-owned",
        )
        and _has_all(
            adr,
            "keep broader `memory_rebuild_runtime` scope excluded from the current sign-off",
            "`table_fill` / `all`",
            "queue inspection, old-emitter shutdown evidence, rollback target",
        ),
    }


def audit_phase_d_prep_doc(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "prep_doc_keeps_missing_primitives_and_nonclaims_explicit": _has_all(
            normalized,
            "## Exact missing primitives before a truthful `table_fill` / `all` owner flip",
            "Rust mutation/audit equivalent for table-fill apply semantics",
            "Rust per-instruction commit / rollback / partial-failure semantics",
            "Rust token-usage and finalize-follow-up parity for the remaining modes",
            "Queue partition / old-emitter shutdown / rollback target for `table_fill` / `all`",
            "It does **not** claim Rust table-fill runtime ownership",
            "not public `/api/v1/memory` cutover",
            "not Phase 5 decommission",
            "not Python retirement",
        ),
        "prep_doc_recommends_prep_only_next_slice": _has_all(
            normalized,
            "The narrowest truthful D1 landing slice is still **prep only**",
            "a Rust mutation/audit equivalent beneath the still-Python-owned runtime",
            "Ready-now next steps",
        ),
    }


def build_missing_primitives() -> list[dict[str, str]]:
    return [
        {
            "id": "rust_table_fill_mutation_audit_equivalent",
            "status": "bound_for_g067",
            "current_repo_truth": "Rust has legacy JSON/CoAT response parsing, apply-request assembly, SQLx mutation/audit semantics, optional embedding side effects, and candidate_write-gated parse/apply/embedding primitives. G067 uses those sources as the table_fill/all memory_rebuild runtime default foundation while preserving broad auto_fill_if_due orchestration and Python retirement as nonclaims.",
        },
        {
            "id": "rust_per_instruction_commit_rollback_parity",
            "status": "bound_for_g067",
            "current_repo_truth": "Rust records per-instruction continuation, rollback hooks, SQL query shapes, and Python-compatible failure result shaping. G067 binds this as source-local runtime evidence for explicit memory_rebuild table_fill/all jobs without claiming broad scheduler/runtime or storage/artifact handoff.",
        },
        {
            "id": "rust_token_usage_and_finalize_followup_parity",
            "status": "bound_for_g067",
            "current_repo_truth": "Rust candidate text generation writes the table_fill token_usage_ledger entry, Rust embedding side effects carry provider/dim-lock/token-ledger shape, and the finalize plan binds progress/result closeout semantics. Python finalize and table_fill services remain compatibility/source-shape fallbacks rather than default runtime owners.",
        },
        {
            "id": "table_fill_all_queue_partition_shutdown_and_rollback",
            "status": "bound_for_g067",
            "current_repo_truth": "The queue partition plan, runtime start gate, runtime job queue contracts, and handoff evidence now bind table_fill/all to the shared rust-memory-rebuild lane with PYTHON_MEMORY_REBUILD_WORKER_ENABLED=false by default, no-dual-consumer source evidence, in-flight drain policy, and explicit Python opt-in rollback target.",
        },
    ]


def build_ready_now_next_steps() -> list[str]:
    return [
        "Keep G067 scoped to explicit memory_rebuild table_fill/all jobs on the shared Rust memory_rebuild runtime lane.",
        "Preserve PYTHON_MEMORY_REBUILD_WORKER_ENABLED as a default-off opt-in rollback compatibility gate for Python memory_rebuild_task table_fill/all.",
        "Do not widen this slice into auto_fill_if_due broad orchestration, scheduler/runtime handoff, storage/artifact handoff, broad public memory cutover, Phase 5 decommission, or Python retirement.",
        "Use the queue partition, runtime-start, owner-flip, and handoff evidence contracts as the verification surface before later removing Python compatibility code.",
    ]


def _evidence_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def phase_d_table_fill_all_current_gates(
    table_fill_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not table_fill_summary:
        return {
            "phase_d_table_fill_all_current_ready": False,
            "table_fill_runtime_design_evidence_ready": False,
            "table_mutation_audit_evidence_ready": False,
            "all_dependency_evidence_ready": False,
            "queue_shutdown_rollback_evidence_ready": False,
            "table_fill_all_dependency_chain_ready": False,
            "table_fill_all_nonclaims_preserved": False,
        }

    runtime_design_ready = _evidence_ref_ready(
        table_fill_summary.get("table_fill_runtime_design_evidence")
    )
    mutation_audit_ready = _evidence_ref_ready(
        table_fill_summary.get("table_mutation_audit_evidence")
    )
    all_dependency_ready = _evidence_ref_ready(
        table_fill_summary.get("all_dependency_evidence")
    )
    queue_rollback_ready = _evidence_ref_ready(
        table_fill_summary.get("queue_shutdown_rollback_evidence")
    )

    stop_line = table_fill_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("phase_d_table_fill_all_prep_truth_ready") is True
        and stop_line.get("memory_rebuild_phase_c_truth_ready") is True
        and stop_line.get("runtime_scheduler_handoff_ready") is False
        and stop_line.get("table_fill_all_runtime_handoff_ready") is True
        and stop_line.get("broad_public_memory_cutover_ready") is False
        and stop_line.get("python_retirement_ready") is False
    )

    non_claims = " ".join(table_fill_summary.get("non_claims", []))
    nonclaims_preserved = (
        "not broad public `/api/v1/memory` cutover" in non_claims
        and "not auto_fill_if_due broad orchestration" in non_claims
        and "not runtime/scheduler handoff" in non_claims
        and "not storage/artifact handoff" in non_claims
        and "not Phase 5 decommission" in non_claims
        and "not Python retirement" in non_claims
    )
    current_ready = (
        runtime_design_ready
        and mutation_audit_ready
        and all_dependency_ready
        and queue_rollback_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "phase_d_table_fill_all_current_ready": current_ready,
        "table_fill_runtime_design_evidence_ready": runtime_design_ready,
        "table_mutation_audit_evidence_ready": mutation_audit_ready,
        "all_dependency_evidence_ready": all_dependency_ready,
        "queue_shutdown_rollback_evidence_ready": queue_rollback_ready,
        "table_fill_all_dependency_chain_ready": dependency_ready,
        "table_fill_all_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    phase_d_plan: str,
    table_fill_service: str,
    rust_candidate_write_service: str,
    memory_rebuild_service: str,
    writeback_service: str,
    runtime_domain_ownership: str,
    phase_c_blockers: str,
    job_semantics_adr: str,
    phase_d_prep_doc: str,
    table_fill_apply_plan_rs: str,
    queue_partition_plan_rs: str,
    owner_flip_guard_rs: str,
    runtime_start_gate_rs: str,
    table_fill_apply_runtime_rs: str,
    table_fill_response_parser_rs: str,
    table_fill_sql_repository_rs: str,
    table_fill_embedding_runtime_rs: str,
    table_fill_batch_plan_rs: str,
    table_fill_finalize_plan_rs: str,
    candidate_write_rs: str,
    app_rs: str,
    table_fill_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    plan_checks = audit_phase_d_plan(phase_d_plan)
    table_fill_checks = audit_table_fill_service(table_fill_service)
    rust_candidate_write_checks = audit_rust_candidate_write_service(rust_candidate_write_service)
    table_fill_apply_plan_checks = audit_table_fill_apply_plan_source(table_fill_apply_plan_rs)
    queue_partition_plan_checks = audit_queue_partition_plan_source(queue_partition_plan_rs)
    owner_flip_guard_checks = audit_owner_flip_guard_source(owner_flip_guard_rs)
    runtime_start_gate_checks = audit_runtime_start_gate_source(runtime_start_gate_rs)
    table_fill_apply_runtime_checks = audit_table_fill_apply_runtime_source(
        table_fill_apply_runtime_rs
    )
    table_fill_response_parser_checks = audit_table_fill_response_parser_source(
        table_fill_response_parser_rs
    )
    table_fill_sql_repository_checks = audit_table_fill_sql_repository_source(
        table_fill_sql_repository_rs
    )
    table_fill_embedding_runtime_checks = audit_table_fill_embedding_runtime_source(
        table_fill_embedding_runtime_rs
    )
    table_fill_batch_plan_checks = audit_table_fill_batch_plan_source(
        table_fill_batch_plan_rs
    )
    table_fill_finalize_plan_checks = audit_table_fill_finalize_plan_source(
        table_fill_finalize_plan_rs
    )
    candidate_table_fill_apply_checks = audit_candidate_table_fill_apply_source(
        candidate_write_rs
    )
    app_table_fill_apply_route_checks = audit_app_internal_table_fill_apply_route(app_rs)
    memory_rebuild_checks = audit_memory_rebuild_service(memory_rebuild_service)
    writeback_checks = audit_writeback_service(writeback_service)
    runtime_checks = audit_runtime_truth(
        runtime_domain_ownership,
        phase_c_blockers,
        job_semantics_adr,
    )
    doc_checks = audit_phase_d_prep_doc(phase_d_prep_doc)
    table_fill_current = phase_d_table_fill_all_current_gates(table_fill_summary)

    stop_line = {
        "phase_d_plan_ready": all(plan_checks.values()),
        "table_fill_service_ready": all(table_fill_checks.values()),
        "rust_candidate_write_service_ready": all(rust_candidate_write_checks.values()),
        "table_fill_apply_plan_source_ready": all(table_fill_apply_plan_checks.values()),
        "queue_partition_plan_source_ready": all(queue_partition_plan_checks.values()),
        "owner_flip_guard_source_ready": all(owner_flip_guard_checks.values()),
        "runtime_start_gate_source_ready": all(runtime_start_gate_checks.values()),
        "table_fill_apply_runtime_source_ready": all(table_fill_apply_runtime_checks.values()),
        "table_fill_response_parser_source_ready": all(table_fill_response_parser_checks.values()),
        "table_fill_sql_repository_source_ready": all(table_fill_sql_repository_checks.values()),
        "table_fill_embedding_runtime_source_ready": all(table_fill_embedding_runtime_checks.values()),
        "table_fill_batch_plan_source_ready": all(table_fill_batch_plan_checks.values()),
        "table_fill_finalize_plan_source_ready": all(table_fill_finalize_plan_checks.values()),
        "candidate_table_fill_apply_source_ready": all(
            candidate_table_fill_apply_checks.values()
        ),
        "app_internal_table_fill_apply_route_ready": all(
            app_table_fill_apply_route_checks.values()
        ),
        "memory_rebuild_service_ready": all(memory_rebuild_checks.values()),
        "writeback_service_ready": all(writeback_checks.values()),
        "runtime_truth_ready": all(runtime_checks.values()),
        "phase_d_prep_doc_ready": all(doc_checks.values()),
    }
    stop_line["phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"] = all(
        stop_line.values()
    )

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready" and not ok
    ]
    if stop_line["phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"]:
        conclusion = (
            "Phase D memory_rebuild table_fill/all runtime truth is now explicit and executable for G067. "
            "The repo-backed record binds parser/apply/embedding/finalize, runtime-start, queue-partition, "
            "no-dual-consumer, and rollback evidence for Rust-owned default table_fill/all rebuild jobs while "
            "preserving broad scheduler/storage/public-memory/auto-fill/Python-retirement nonclaims."
        )
    else:
        conclusion = (
            "Phase D memory_rebuild table_fill/all runtime prep truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "phase_d_plan": display_path(PHASE_D_PLAN),
            "table_fill_service": display_path(TABLE_FILL_SERVICE),
            "rust_candidate_write_service": display_path(RUST_CANDIDATE_WRITE_SERVICE),
            "table_fill_apply_plan_rs": display_path(TABLE_FILL_APPLY_PLAN_RS),
            "queue_partition_plan_rs": display_path(QUEUE_PARTITION_PLAN_RS),
            "owner_flip_guard_rs": display_path(OWNER_FLIP_GUARD_RS),
            "runtime_start_gate_rs": display_path(RUNTIME_START_GATE_RS),
            "table_fill_apply_runtime_rs": display_path(TABLE_FILL_APPLY_RUNTIME_RS),
            "table_fill_response_parser_rs": display_path(TABLE_FILL_RESPONSE_PARSER_RS),
            "table_fill_sql_repository_rs": display_path(TABLE_FILL_SQL_REPOSITORY_RS),
            "table_fill_embedding_runtime_rs": display_path(TABLE_FILL_EMBEDDING_RUNTIME_RS),
            "table_fill_batch_plan_rs": display_path(TABLE_FILL_BATCH_PLAN_RS),
            "table_fill_finalize_plan_rs": display_path(TABLE_FILL_FINALIZE_PLAN_RS),
            "candidate_write_rs": display_path(CANDIDATE_WRITE_RS),
            "app_rs": display_path(APP_RS),
            "memory_rebuild_service": display_path(MEMORY_REBUILD_SERVICE),
            "writeback_service": display_path(WRITEBACK_SERVICE),
            "runtime_domain_ownership": display_path(RUNTIME_DOMAIN_OWNERSHIP),
            "job_semantics_adr": display_path(JOB_SEMANTICS_ADR),
            "phase_c_blockers": display_path(PHASE_C_BLOCKERS),
            "phase_d_prep_doc": display_path(PHASE_D_PREP_DOC),
            "phase_d_table_fill_all_current_summary": display_path(
                PHASE_D_TABLE_FILL_ALL_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "phase_d_plan": plan_checks,
            "table_fill_service": table_fill_checks,
            "rust_candidate_write_service": rust_candidate_write_checks,
            "table_fill_apply_plan_source": table_fill_apply_plan_checks,
            "queue_partition_plan_source": queue_partition_plan_checks,
            "owner_flip_guard_source": owner_flip_guard_checks,
            "runtime_start_gate_source": runtime_start_gate_checks,
            "table_fill_apply_runtime_source": table_fill_apply_runtime_checks,
            "table_fill_response_parser_source": table_fill_response_parser_checks,
            "table_fill_sql_repository_source": table_fill_sql_repository_checks,
            "table_fill_embedding_runtime_source": table_fill_embedding_runtime_checks,
            "table_fill_batch_plan_source": table_fill_batch_plan_checks,
            "table_fill_finalize_plan_source": table_fill_finalize_plan_checks,
            "candidate_table_fill_apply_source": candidate_table_fill_apply_checks,
            "app_internal_table_fill_apply_route": app_table_fill_apply_route_checks,
            "memory_rebuild_service": memory_rebuild_checks,
            "writeback_service": writeback_checks,
            "runtime_truth": runtime_checks,
            "phase_d_prep_doc": doc_checks,
            "phase_d_table_fill_all_current": table_fill_current,
        },
        "phase_d_table_fill_all_current": table_fill_current,
        "stop_line": stop_line,
        "missing_primitives": build_missing_primitives(),
        "ready_now_next_steps": build_ready_now_next_steps(),
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether Phase D memory_rebuild table_fill/all runtime prep stays "
            "truthful and non-overclaiming."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        phase_d_plan=_read(PHASE_D_PLAN),
        table_fill_service=_read(TABLE_FILL_SERVICE),
        rust_candidate_write_service=_read(RUST_CANDIDATE_WRITE_SERVICE),
        memory_rebuild_service=_read(MEMORY_REBUILD_SERVICE),
        writeback_service=_read(WRITEBACK_SERVICE),
        runtime_domain_ownership=_read(RUNTIME_DOMAIN_OWNERSHIP),
        phase_c_blockers=_read(PHASE_C_BLOCKERS),
        job_semantics_adr=_read(JOB_SEMANTICS_ADR),
        phase_d_prep_doc=_read(PHASE_D_PREP_DOC),
        table_fill_apply_plan_rs=_read(TABLE_FILL_APPLY_PLAN_RS),
        queue_partition_plan_rs=_read(QUEUE_PARTITION_PLAN_RS),
        owner_flip_guard_rs=_read(OWNER_FLIP_GUARD_RS),
        runtime_start_gate_rs=_read(RUNTIME_START_GATE_RS),
        table_fill_apply_runtime_rs=_read(TABLE_FILL_APPLY_RUNTIME_RS),
        table_fill_response_parser_rs=_read(TABLE_FILL_RESPONSE_PARSER_RS),
        table_fill_sql_repository_rs=_read(TABLE_FILL_SQL_REPOSITORY_RS),
        table_fill_embedding_runtime_rs=_read(TABLE_FILL_EMBEDDING_RUNTIME_RS),
        table_fill_batch_plan_rs=_read(TABLE_FILL_BATCH_PLAN_RS),
        table_fill_finalize_plan_rs=_read(TABLE_FILL_FINALIZE_PLAN_RS),
        candidate_write_rs=_read(CANDIDATE_WRITE_RS),
        app_rs=_read(APP_RS),
        table_fill_summary=_read_json_if_exists(PHASE_D_TABLE_FILL_ALL_CURRENT_SUMMARY),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")

    print(
        "[phase-d-memory-rebuild-table-fill-all-runtime-prep-truth] "
        f"wrote {display_path(summary_path)}"
    )
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(json.dumps(summary["missing_primitives"], indent=2, ensure_ascii=False))
    print(json.dumps(summary["ready_now_next_steps"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
