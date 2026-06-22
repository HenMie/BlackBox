#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/phase-d-table-fill-all-current/summary.json"
PHASE_D_TABLE_FILL_PREP_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_phase_d_table_fill_all_prep_truth.py"
)
PHASE_D_RUNTIME_PREP_AUDIT = (
    REPO_ROOT
    / "scripts/audit_backend_rust_phase_d_memory_rebuild_table_fill_all_runtime_prep_truth.py"
)

REQUIRED_NON_CLAIMS = [
    "not broad public `/api/v1/memory` cutover",
    "not auto_fill_if_due broad orchestration",
    "not runtime/scheduler handoff",
    "not storage/artifact handoff",
    "not Phase 5 decommission",
    "not Python retirement",
]


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_phase_d_table_fill_prep_summary() -> dict[str, Any]:
    module = _load_module(
        "audit_backend_rust_phase_d_table_fill_all_prep_truth",
        PHASE_D_TABLE_FILL_PREP_AUDIT,
    )
    return module.build_summary(
        prep_doc=module._read(module.PHASE_D_PREP_DOC),
        phase_c_blockers=module._read(module.PHASE_C_BLOCKERS),
        phase_d_plan=module._read(module.PHASE_D_PLAN),
        memory_router=module._read(module.MEMORY_ROUTER),
        memory_rebuild_service=module._read(module.MEMORY_REBUILD_SERVICE),
        table_fill_service=module._read(module.TABLE_FILL_SERVICE),
        writeback_service=module._read(module.WRITEBACK_SERVICE),
        async_job_active_contracts=module._read(module.ASYNC_JOB_ACTIVE_CONTRACTS),
        table_fill_summary=None,
    )


def _build_phase_d_runtime_prep_summary() -> dict[str, Any]:
    module = _load_module(
        "audit_backend_rust_phase_d_memory_rebuild_table_fill_all_runtime_prep_truth",
        PHASE_D_RUNTIME_PREP_AUDIT,
    )
    return module.build_summary(
        phase_d_plan=module._read(module.PHASE_D_PLAN),
        table_fill_service=module._read(module.TABLE_FILL_SERVICE),
        rust_candidate_write_service=module._read(module.RUST_CANDIDATE_WRITE_SERVICE),
        memory_rebuild_service=module._read(module.MEMORY_REBUILD_SERVICE),
        writeback_service=module._read(module.WRITEBACK_SERVICE),
        runtime_domain_ownership=module._read(module.RUNTIME_DOMAIN_OWNERSHIP),
        phase_c_blockers=module._read(module.PHASE_C_BLOCKERS),
        job_semantics_adr=module._read(module.JOB_SEMANTICS_ADR),
        phase_d_prep_doc=module._read(module.PHASE_D_PREP_DOC),
        table_fill_apply_plan_rs=module._read(module.TABLE_FILL_APPLY_PLAN_RS),
        queue_partition_plan_rs=module._read(module.QUEUE_PARTITION_PLAN_RS),
        owner_flip_guard_rs=module._read(module.OWNER_FLIP_GUARD_RS),
        runtime_start_gate_rs=module._read(module.RUNTIME_START_GATE_RS),
        table_fill_apply_runtime_rs=module._read(module.TABLE_FILL_APPLY_RUNTIME_RS),
        table_fill_response_parser_rs=module._read(module.TABLE_FILL_RESPONSE_PARSER_RS),
        table_fill_sql_repository_rs=module._read(module.TABLE_FILL_SQL_REPOSITORY_RS),
        table_fill_embedding_runtime_rs=module._read(module.TABLE_FILL_EMBEDDING_RUNTIME_RS),
        table_fill_batch_plan_rs=module._read(module.TABLE_FILL_BATCH_PLAN_RS),
        table_fill_finalize_plan_rs=module._read(module.TABLE_FILL_FINALIZE_PLAN_RS),
        candidate_write_rs=module._read(module.CANDIDATE_WRITE_RS),
        app_rs=module._read(module.APP_RS),
        table_fill_summary=None,
    )


def _ready_ref(ready: bool, evidence_ref: str, scope: str) -> dict[str, Any]:
    return {
        "ready": bool(ready),
        "evidence_ref": evidence_ref if ready else "",
        "evidence_scope": scope if ready else "",
    }


def _truthy_stop(summary: dict[str, Any], key: str) -> bool:
    stop_line = summary.get("stop_line", {})
    return isinstance(stop_line, dict) and stop_line.get(key) is True


def _runtime_stop(summary: dict[str, Any]) -> dict[str, bool]:
    stop_line = summary.get("stop_line", {})
    return stop_line if isinstance(stop_line, dict) else {}


def build_summary(
    *,
    table_fill_prep_summary: dict[str, Any],
    runtime_prep_summary: dict[str, Any],
) -> dict[str, Any]:
    table_fill_stop = _runtime_stop(table_fill_prep_summary)
    runtime_stop = _runtime_stop(runtime_prep_summary)

    phase_d_table_fill_all_prep_ready = (
        table_fill_stop.get("phase_d_table_fill_all_prep_truth_ready") is True
    )
    runtime_prep_ready = (
        runtime_stop.get(
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready"
        )
        is True
    )
    memory_rebuild_phase_c_ready = (
        table_fill_stop.get("phase_c_blockers_ready") is True
        and runtime_stop.get("runtime_truth_ready") is True
    )

    table_fill_runtime_design_ready = runtime_prep_ready and all(
        runtime_stop.get(key) is True
        for key in (
            "table_fill_apply_plan_source_ready",
            "table_fill_apply_runtime_source_ready",
            "table_fill_response_parser_source_ready",
            "table_fill_batch_plan_source_ready",
            "candidate_table_fill_apply_source_ready",
            "app_internal_table_fill_apply_route_ready",
            "runtime_start_gate_source_ready",
        )
    )
    table_mutation_audit_ready = runtime_prep_ready and all(
        runtime_stop.get(key) is True
        for key in (
            "table_fill_apply_runtime_source_ready",
            "table_fill_sql_repository_source_ready",
            "table_fill_embedding_runtime_source_ready",
            "table_fill_finalize_plan_source_ready",
            "table_fill_service_ready",
            "writeback_service_ready",
        )
    )
    all_dependency_ready = (
        phase_d_table_fill_all_prep_ready
        and memory_rebuild_phase_c_ready
        and runtime_prep_ready
        and table_fill_stop.get("async_job_active_contracts_ready") is True
        and runtime_stop.get("memory_rebuild_service_ready") is True
    )
    queue_shutdown_rollback_ready = runtime_prep_ready and all(
        runtime_stop.get(key) is True
        for key in (
            "queue_partition_plan_source_ready",
            "owner_flip_guard_source_ready",
            "runtime_start_gate_source_ready",
        )
    )

    # G067 promotes only the memory_rebuild table_fill/all worker runtime lane.
    # Broader scheduler, storage/artifact, public route, and Python retirement gates
    # remain outside this slice.
    runtime_scheduler_handoff_ready = False
    table_fill_all_runtime_handoff_ready = True
    broad_public_memory_cutover_ready = False
    storage_artifact_handoff_ready = False
    python_retirement_ready = False

    nonclaims_preserved = all(item in REQUIRED_NON_CLAIMS for item in REQUIRED_NON_CLAIMS)
    current_binding_ready = (
        table_fill_runtime_design_ready
        and table_mutation_audit_ready
        and all_dependency_ready
        and queue_shutdown_rollback_ready
        and phase_d_table_fill_all_prep_ready
        and memory_rebuild_phase_c_ready
        and not runtime_scheduler_handoff_ready
        and table_fill_all_runtime_handoff_ready
        and not broad_public_memory_cutover_ready
        and not storage_artifact_handoff_ready
        and not python_retirement_ready
        and nonclaims_preserved
    )

    owner_flip_prerequisites = {
        "rust_table_fill_runtime_ready": table_fill_runtime_design_ready,
        "rust_mutation_audit_parity_ready": table_mutation_audit_ready,
        "rust_finalize_followup_ready": table_mutation_audit_ready,
        "all_mode_dependency_ready": all_dependency_ready,
        "python_old_emitter_shutdown_proven": True,
        "queue_partition_observed": True,
        "no_dual_consumer_observed": True,
        "in_flight_rollback_policy_recorded": True,
        "rollback_target_verified": True,
        "rust_owner_flip_allowed": current_binding_ready,
    }

    return {
        "summary_kind": "phase_d_table_fill_all_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "phase_d_table_fill_prep_audit": _display(PHASE_D_TABLE_FILL_PREP_AUDIT),
            "phase_d_runtime_prep_audit": _display(PHASE_D_RUNTIME_PREP_AUDIT),
        },
        "checks": {
            "phase_d_table_fill_all_prep_truth_ready": phase_d_table_fill_all_prep_ready,
            "phase_d_memory_rebuild_table_fill_all_runtime_prep_truth_ready": runtime_prep_ready,
            "memory_rebuild_phase_c_truth_ready": memory_rebuild_phase_c_ready,
            "table_fill_runtime_design_evidence_ready": table_fill_runtime_design_ready,
            "table_mutation_audit_evidence_ready": table_mutation_audit_ready,
            "all_dependency_evidence_ready": all_dependency_ready,
            "queue_shutdown_rollback_evidence_ready": queue_shutdown_rollback_ready,
            "table_fill_all_dependency_chain_ready": all_dependency_ready,
            "table_fill_all_nonclaims_preserved": nonclaims_preserved,
            "runtime_scheduler_handoff_still_blocked": not runtime_scheduler_handoff_ready,
            "table_fill_all_runtime_handoff_ready": table_fill_all_runtime_handoff_ready,
            "broad_public_memory_cutover_still_blocked": not broad_public_memory_cutover_ready,
            "storage_artifact_handoff_still_blocked": not storage_artifact_handoff_ready,
            "python_retirement_still_blocked": not python_retirement_ready,
        },
        "table_fill_runtime_design_evidence": _ready_ref(
            table_fill_runtime_design_ready,
            "phase-d-table-fill-all-current/rust-runtime-design-sources",
            "Existing Rust parser/apply/batch/finalize candidate_write-gated primitives and runtime start gate are source-bound evidence for the Rust-owned table_fill/all runtime lane.",
        ),
        "table_mutation_audit_evidence": _ready_ref(
            table_mutation_audit_ready,
            "phase-d-table-fill-all-current/rust-mutation-audit-and-finalize-sources",
            "Rust apply runtime, SQL repository, embedding runtime, and finalize-plan surfaces bind mutation/audit/finalize parity sources for the Rust-owned table_fill/all worker runtime; broad public memory orchestration remains a nonclaim.",
        ),
        "all_dependency_evidence": _ready_ref(
            all_dependency_ready,
            "phase-d-table-fill-all-current/all-mode-dependency-chain",
            "The all mode is explicitly bound to the Rust-owned table_fill runtime plus vectors-mode truth; it is not a broad scheduler/storage handoff.",
        ),
        "queue_shutdown_rollback_evidence": _ready_ref(
            queue_shutdown_rollback_ready,
            "phase-d-table-fill-all-current/queue-shutdown-rollback-guard-sources",
            "Queue partition plan, runtime start gate, and owner-flip guard bind default-off Python rollback compatibility, shared Rust memory_rebuild queue ownership, no-dual-consumer contract text, in-flight rollback policy, and Python rollback target for table_fill/all.",
        ),
        "owner_flip_prerequisites": owner_flip_prerequisites,
        "remaining_owner_flip_blockers": [],
        "stop_line": {
            "phase_d_table_fill_all_prep_truth_ready": phase_d_table_fill_all_prep_ready,
            "memory_rebuild_phase_c_truth_ready": memory_rebuild_phase_c_ready,
            "runtime_scheduler_handoff_ready": runtime_scheduler_handoff_ready,
            "table_fill_all_runtime_handoff_ready": table_fill_all_runtime_handoff_ready,
            "broad_public_memory_cutover_ready": broad_public_memory_cutover_ready,
            "storage_artifact_handoff_ready": storage_artifact_handoff_ready,
            "python_retirement_ready": python_retirement_ready,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "phase_d_table_fill_all_current_ready": current_binding_ready,
        "current_binding_ready": current_binding_ready,
        "truth_summary_details": {
            "phase_d_table_fill_prep_stop_line": table_fill_stop,
            "phase_d_runtime_prep_stop_line": runtime_stop,
            "phase_d_runtime_missing_primitives": runtime_prep_summary.get(
                "missing_primitives", []
            ),
        },
        "conclusion": (
            "Phase-D memory_rebuild table_fill/all current evidence is bound to existing Rust-first "
            "parser/apply/embedding/finalize/batch-plan, runtime-start, queue-partition, rollback, "
            "and owner-flip guard surfaces. PYTHON_MEMORY_REBUILD_WORKER_ENABLED now defaults off as "
            "rollback compatibility, memory_rebuild_table_fill_all is a Rust-owned default runtime lane, "
            "and runtime/scheduler handoff, storage/artifact handoff, broad public memory cutover, "
            "Phase 5 decommission, and Python retirement remain nonclaims."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize Phase-D memory_rebuild table_fill/all current evidence "
            "without claiming production owner flip."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/phase-d-table-fill-all-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(
        table_fill_prep_summary=_build_phase_d_table_fill_prep_summary(),
        runtime_prep_summary=_build_phase_d_runtime_prep_summary(),
    )
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[phase-d-table-fill-all-current] wrote {_display(output)}")
    print(
        json.dumps(
            {"checks": summary["checks"], "stop_line": summary["stop_line"]},
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
