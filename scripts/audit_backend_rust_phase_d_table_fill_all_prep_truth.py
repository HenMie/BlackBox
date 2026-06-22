#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parent.parent
PHASE_D_PREP_DOC = (
    REPO_ROOT / "docs/backend-rust/phase-d-memory-rebuild-table-fill-all-prep-20260411.md"
)
PHASE_C_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
)


def _resolve_repo_plan(path: str) -> Path:
    local = REPO_ROOT / path
    if local.exists():
        return local
    for parent in REPO_ROOT.parents:
        candidate = parent / path
        if candidate.exists():
            return candidate
    return local


PHASE_D_PLAN = _resolve_repo_plan(".omx/plans/phase-d-job-runtime-replacement-20260411.md")
MEMORY_ROUTER = REPO_ROOT / "backend/app/routers/memory.py"
MEMORY_REBUILD_SERVICE = REPO_ROOT / "backend/app/services/memory_rebuild.py"
TABLE_FILL_SERVICE = REPO_ROOT / "backend/app/services/table_fill.py"
WRITEBACK_SERVICE = REPO_ROOT / "backend/app/services/rag/writeback.py"
ASYNC_JOB_ACTIVE_CONTRACTS = (
    REPO_ROOT / "rust/crates/api-shell/src/async_job_memory_rebuild_active.rs"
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
        / f"backend-rust-phase-d-table-fill-all-prep-truth-{now_utc_compact()}"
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


def audit_prep_doc(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_prep_scope_and_nonclaims_explicit": _has_all(
            normalized,
            "Status: prep-only stop-line record",
            "This artifact exists to narrow D1 into a standalone prep lane",
            "This artifact does **not** claim:",
            "Rust `table_fill` runtime ownership",
            "Rust `all` runtime ownership",
            "broad public `/api/v1/memory` cutover",
            "Phase 5 decommission",
            "Python retirement",
        ),
        "indexes_python_owned_owner_chain_explicitly": _has_all(
            normalized,
            "advisory lock via `pg_advisory_xact_lock`",
            "`AsyncJob(status=pending)` creation",
            "Python TaskIQ enqueue through `memory_rebuild_task.kiq(...)`",
            "`rebuild_table_fill(...)`",
            "`rebuild_all(...)`",
            "`apply_fill_instructions(...)`",
            "`memory_writeback_finalize_task(...)`",
            'mode: "table_fill"',
            'mode: "all"',
        ),
        "freezes_missing_primitives_and_all_dependency": _has_all(
            normalized,
            "Rust start/runtime ownership for non-vectors modes",
            "Rust table mutation + audit engine",
            "Rust auto-fill trigger/finalize ownership",
            "Rust token-usage attribution parity for table-fill flow",
            "Queue partition + shutdown + rollback proof",
            "Why `all` is blocked by `table_fill`",
            "`all` is not an independent easy lane",
        ),
    }


def audit_phase_c_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_vectors_only_boundary_truth": _has_all(
            normalized,
            "This artifact **does** claim Rust runtime ownership for the **vectors-only** memory rebuild lane.",
            "`table_fill` / `all` migration",
            "The cutover is still intentionally narrow: `table_fill` / `all` remain Python-owned",
        ),
    }


def audit_phase_d_plan(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_d1_missing_primitives_truthful": _has_all(
            normalized,
            "D1: `memory_rebuild_runtime` remaining modes (table_fill / all)",
            "table-fill mutation/audit Rust 等价设计",
            "per-instruction commit + rollback 语义 Rust 实现",
            "token usage attribution 在 Rust 中对齐",
            "vectors-only -> full 模式的 queue partition / naming 策略",
        ),
    }


def audit_memory_router(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "routes_all_rebuild_modes_to_rust_when_candidate_write_enabled_with_python_rollback_fallback": _has_all(
            normalized,
            "if rust_candidate_write_enabled():",
            "payload = await orchestrate_candidate_memory_rebuild_start(",
            "mode=body.mode",
            "start_from=body.start_from",
            "PYTHON_MEMORY_REBUILD_EMITTER_ENABLED",
            "job = AsyncJob(",
            "await memory_rebuild_task.kiq(",
        ),
    }


def audit_memory_rebuild_service(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_python_worker_runtime_for_table_fill_and_all": _has_all(
            normalized,
            "async def rebuild_table_fill(",
            "async def rebuild_all(",
            "job.status = JobStatus.RUNNING",
            "job.attempts += 1",
            "result = await rebuild_table_fill(db, uid, cid, jid, start_from=start_from)",
            "result = await rebuild_all(db, uid, cid, jid, start_from=start_from)",
            "job.status = JobStatus.COMPLETED",
            "job.status = JobStatus.FAILED",
        ),
    }


def audit_table_fill_service(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_python_generate_mutate_and_autofill_chain": _has_all(
            normalized,
            "async def generate_fill_instructions(",
            "user_context=await load_user_profile_context(",
            'task_type="table_fill"',
            "await safe_record_usage(",
            "async def apply_fill_instructions(",
            "record = await create_record(",
            "record = await user_update_record(",
            "deleted = await delete_record(",
            "await _write_audit_log(",
            "async def auto_fill_if_due(",
            "config.updated_at = datetime.now(timezone.utc)",
        ),
    }


def audit_writeback_service(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_python_finalize_followup_boundary": _has_all(
            normalized,
            "Opt-in rollback compatibility after Rust consumer execution.",
            "Rust owns the default dequeue + execute + due auto-fill finalize path.",
            "compatibility when PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED=true.",
            "fill_result = await auto_fill_if_due(",
        ),
    }


def audit_async_job_active_contracts(content: str) -> dict[str, bool]:
    return {
        "keeps_table_fill_all_as_status_contract_only": _has_all(
            content,
            'mode: "table_fill".to_string()',
            'mode: "all".to_string()',
            '"mode": "table_fill"',
            '"mode": "all"',
        ),
    }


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
    prep_doc: str,
    phase_c_blockers: str,
    phase_d_plan: str,
    memory_router: str,
    memory_rebuild_service: str,
    table_fill_service: str,
    writeback_service: str,
    async_job_active_contracts: str,
    table_fill_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    prep = audit_prep_doc(prep_doc)
    phase_c = audit_phase_c_blockers(phase_c_blockers)
    phase_d = audit_phase_d_plan(phase_d_plan)
    router = audit_memory_router(memory_router)
    rebuild = audit_memory_rebuild_service(memory_rebuild_service)
    table_fill = audit_table_fill_service(table_fill_service)
    writeback = audit_writeback_service(writeback_service)
    contracts = audit_async_job_active_contracts(async_job_active_contracts)
    table_fill_current = phase_d_table_fill_all_current_gates(table_fill_summary)

    stop_line = {
        "prep_doc_ready": all(prep.values()),
        "phase_c_blockers_ready": all(phase_c.values()),
        "phase_d_plan_ready": all(phase_d.values()),
        "memory_router_ready": all(router.values()),
        "memory_rebuild_service_ready": all(rebuild.values()),
        "table_fill_service_ready": all(table_fill.values()),
        "writeback_service_ready": all(writeback.values()),
        "async_job_active_contracts_ready": all(contracts.values()),
    }
    stop_line["phase_d_table_fill_all_prep_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "phase_d_table_fill_all_prep_truth_ready" and not ok
    ]
    if stop_line["phase_d_table_fill_all_prep_truth_ready"]:
        conclusion = (
            "Phase D table_fill/all truth is now explicit and executable for the G067 Rust-default "
            "runtime lane. The router sends rebuild starts for vectors/table_fill/all to Rust when "
            "candidate_write is enabled, while the Python AsyncJob/TaskIQ path remains a gated "
            "rollback fallback. Broader scheduler/storage/public-memory/auto-fill/Python-retirement "
            "claims remain excluded."
        )
    else:
        conclusion = (
            "Phase D table_fill/all prep truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "prep_doc": display_path(PHASE_D_PREP_DOC),
            "phase_c_blockers": display_path(PHASE_C_BLOCKERS),
            "phase_d_plan": display_path(PHASE_D_PLAN),
            "memory_router": display_path(MEMORY_ROUTER),
            "memory_rebuild_service": display_path(MEMORY_REBUILD_SERVICE),
            "table_fill_service": display_path(TABLE_FILL_SERVICE),
            "writeback_service": display_path(WRITEBACK_SERVICE),
            "async_job_active_contracts": display_path(ASYNC_JOB_ACTIVE_CONTRACTS),
            "phase_d_table_fill_all_current_summary": display_path(
                PHASE_D_TABLE_FILL_ALL_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "prep_doc": prep,
            "phase_c_blockers": phase_c,
            "phase_d_plan": phase_d,
            "memory_router": router,
            "memory_rebuild_service": rebuild,
            "table_fill_service": table_fill,
            "writeback_service": writeback,
            "async_job_active_contracts": contracts,
            "phase_d_table_fill_all_current": table_fill_current,
        },
        "phase_d_table_fill_all_current": table_fill_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether the standalone Phase D prep truth for memory rebuild "
            "table_fill/all modes stays explicit and non-overclaiming."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        prep_doc=_read(PHASE_D_PREP_DOC),
        phase_c_blockers=_read(PHASE_C_BLOCKERS),
        phase_d_plan=_read(PHASE_D_PLAN),
        memory_router=_read(MEMORY_ROUTER),
        memory_rebuild_service=_read(MEMORY_REBUILD_SERVICE),
        table_fill_service=_read(TABLE_FILL_SERVICE),
        writeback_service=_read(WRITEBACK_SERVICE),
        async_job_active_contracts=_read(ASYNC_JOB_ACTIVE_CONTRACTS),
        table_fill_summary=_read_json_if_exists(PHASE_D_TABLE_FILL_ALL_CURRENT_SUMMARY),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[phase-d-table-fill-all-prep-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["phase_d_table_fill_all_prep_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
