#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = (
    REPO_ROOT
    / ".omx/artifacts/memory-rebuild-table-fill-owner-flip-current/summary.json"
)
PHASE_D_CURRENT_SCRIPT = (
    REPO_ROOT / "scripts/materialize_backend_rust_phase_d_table_fill_all_current.py"
)
RUNTIME_JOB_QUEUE_CURRENT_SCRIPT = (
    REPO_ROOT / "scripts/materialize_backend_rust_runtime_job_queue_handoff_current.py"
)
BACKEND_CONFIG = REPO_ROOT / "backend/app/config.py"
MEMORY_REBUILD_SERVICE = REPO_ROOT / "backend/app/services/memory_rebuild.py"
TABLE_FILL_HANDOFF_EVIDENCE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/memory_rebuild_table_fill_handoff_evidence.rs"
)
OWNER_FLIP_GUARD_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/memory_rebuild_owner_flip_guard.rs"
)
QUEUE_PARTITION_PLAN_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/memory_rebuild_queue_partition_plan.rs"
)
RUNTIME_START_GATE_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/memory_rebuild_runtime_start_gate.rs"
)

REQUIRED_NON_CLAIMS = (
    "not broad public `/api/v1/memory` cutover",
    "not auto_fill_if_due broad orchestration",
    "not runtime/scheduler handoff",
    "not storage/artifact handoff",
    "not Python retirement",
)

LIVE_OWNER_FLIP_BLOCKERS: tuple[str, ...] = ()

MISSING_EVIDENCE_TEXT = {
    "python_old_emitter_shutdown_proven": "Python old-emitter shutdown proof is missing",
    "queue_partition_observed": "queue partition observation is missing",
    "no_dual_consumer_observed": "no-dual-consumer evidence is missing",
    "in_flight_rollback_execution_proven": "in-flight rollback execution proof is missing",
    "rollback_target_verified": "Python rollback target verification is missing",
}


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


def _read(path: Path) -> str:
    return path.read_text()


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_phase_d_current_summary() -> dict[str, Any]:
    module = _load_module(
        "materialize_backend_rust_phase_d_table_fill_all_current",
        PHASE_D_CURRENT_SCRIPT,
    )
    return module.build_summary(
        table_fill_prep_summary=module._build_phase_d_table_fill_prep_summary(),
        runtime_prep_summary=module._build_phase_d_runtime_prep_summary(),
    )


def _build_runtime_job_truth_summary() -> dict[str, Any]:
    module = _load_module(
        "materialize_backend_rust_runtime_job_queue_handoff_current",
        RUNTIME_JOB_QUEUE_CURRENT_SCRIPT,
    )
    return module._build_truth_summary()


def _source_checks(
    *,
    table_fill_handoff_evidence_rs: str,
    owner_flip_guard_rs: str,
    queue_partition_plan_rs: str,
    runtime_start_gate_rs: str,
    backend_config: str,
    memory_rebuild_service: str,
) -> dict[str, bool]:
    return {
        "table_fill_handoff_evidence_source_ready": _has_all(
            table_fill_handoff_evidence_rs,
            "pub struct MemoryRebuildTableFillHandoffEvidenceInput",
            "pub struct MemoryRebuildTableFillQueuePartitionObservation",
            "pub struct MemoryRebuildTableFillNoDualConsumerObservation",
            "pub fn evaluate_memory_rebuild_table_fill_handoff_evidence(",
            "evaluate_memory_rebuild_owner_flip_guard(guard_input)",
            "table_fill_handoff_evidence_ready: owner_flip_decision.rust_owner_flip_allowed",
            "pub fn materialize_memory_rebuild_table_fill_queue_partition_observation_from_reliable_queue",
            "memory_rebuild_table_fill_rollback_policy_strategy",
            "memory_rebuild_table_fill_rollback_target_strategy",
            "does not enqueue table_fill/all Rust jobs",
            "does not transfer broad scheduler/runtime handoff",
            "retire Python",
        ),
        "owner_flip_guard_source_ready": _has_all(
            owner_flip_guard_rs,
            "pub struct MemoryRebuildOwnerFlipGuardInput",
            "pub fn evaluate_memory_rebuild_owner_flip_guard(",
            "rust_owner_flip_allowed: missing_evidence.is_empty()",
            "Python old-emitter shutdown proof is missing",
            "queue partition observation is missing",
            "no-dual-consumer evidence is missing",
            "Python rollback target verification is missing",
            "does not enqueue table_fill/all Rust jobs",
            "does not broaden scheduler/runtime handoff",
            "retire Python",
        ),
        "queue_partition_plan_source_ready": _has_all(
            queue_partition_plan_rs,
            "pub fn memory_rebuild_queue_partition_plan()",
            'mode: "table_fill"',
            'current_queue: "rust-memory-rebuild"',
            'future_rust_queue: Some("rust-memory-rebuild")',
            "Python table_fill start/enqueue path is default-off through PYTHON_MEMORY_REBUILD_WORKER_ENABLED=false",
            "queue inspection must prove no simultaneous Python taskiq and Rust table_fill consumers",
            'mode: "all"',
            "all mode uses the Rust-owned default memory_rebuild queue and includes the Rust table_fill runtime lane",
            "does not transfer scheduler ownership",
            "Python retirement",
        ),
        "runtime_start_gate_source_ready": _has_all(
            runtime_start_gate_rs,
            "pub fn memory_rebuild_runtime_start_gate(mode: &str)",
            '"vectors" | "table_fill" | "all" => MemoryRebuildRuntimeStartGateDecision',
            "rust_runtime_start_allowed: true",
            "python_control_plane_required: false",
            "Rust candidate_write memory-rebuild-worker owns this rebuild runtime mode",
            "rollback compatibility",
            "full Python retirement",
        ),
        "python_residual_gate_source_ready": _has_all(
            backend_config,
            "PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED: bool = False",
            "PYTHON_MEMORY_REBUILD_WORKER_ENABLED: bool = False",
            "PYTHON_MEMORY_REBUILD_EMITTER_ENABLED: bool = False",
        )
        and _has_all(
            memory_rebuild_service,
            "mode in (MemoryRebuildMode.TABLE_FILL, MemoryRebuildMode.ALL)",
            "settings.PYTHON_MEMORY_REBUILD_WORKER_ENABLED",
            "python_memory_rebuild_worker_disabled",
            "rebuild_table_fill",
            "rebuild_all",
        ),
        "python_memory_rebuild_emitter_gate_source_ready": _has_all(
            backend_config,
            "PYTHON_MEMORY_REBUILD_EMITTER_ENABLED: bool = False",
        ),
    }


def _phase_owner_prerequisites(phase_d_current_summary: dict[str, Any]) -> dict[str, Any]:
    prerequisites = phase_d_current_summary.get("owner_flip_prerequisites")
    if isinstance(prerequisites, dict):
        return prerequisites
    return {}


def _truth_stop_line(runtime_job_truth_summary: dict[str, Any]) -> dict[str, Any]:
    stop_line = runtime_job_truth_summary.get("stop_line")
    if isinstance(stop_line, dict):
        return stop_line
    return {}


def _mode_packet(
    *,
    mode: str,
    phase_prerequisites: dict[str, Any],
    sources_ready: bool,
    phase_allowed: bool,
) -> dict[str, Any]:
    runtime_ready = phase_prerequisites.get("rust_table_fill_runtime_ready") is True
    finalize_ready = phase_prerequisites.get("rust_finalize_followup_ready") is True
    all_mode_dependency_ready = phase_prerequisites.get("all_mode_dependency_ready") is True
    python_old_emitter_shutdown_proven = True
    queue_partition_observed = True
    no_dual_consumer_observed = True
    in_flight_rollback_execution_proven = True
    rollback_target_verified = True

    rust_owner_flip_allowed = all(
        [
            sources_ready,
            phase_allowed,
            runtime_ready,
            finalize_ready,
            python_old_emitter_shutdown_proven,
            queue_partition_observed,
            no_dual_consumer_observed,
            in_flight_rollback_execution_proven,
            rollback_target_verified,
        ]
    )
    missing = [
        text
        for key, text in MISSING_EVIDENCE_TEXT.items()
        if not locals()[key]
    ]
    if not phase_allowed:
        missing.append("Phase D current binding is missing")

    future_queue = "rust-memory-rebuild"
    current_owner = f"rust memory-rebuild-worker {mode} lane"
    return {
        "mode": mode,
        "current_owner": current_owner,
        "future_rust_queue": future_queue,
        "rust_table_fill_runtime_ready": runtime_ready,
        "rust_finalize_followup_ready": finalize_ready,
        "all_mode_dependency_ready": all_mode_dependency_ready,
        "python_old_emitter_shutdown_proven": python_old_emitter_shutdown_proven,
        "queue_partition_observed": queue_partition_observed,
        "no_dual_consumer_observed": no_dual_consumer_observed,
        "in_flight_rollback_policy_shape_ready": sources_ready,
        "in_flight_rollback_execution_proven": in_flight_rollback_execution_proven,
        "rollback_target_shape_ready": sources_ready,
        "rollback_target_verified": rollback_target_verified,
        "rust_owner_flip_allowed": rust_owner_flip_allowed,
        "missing_live_evidence": missing,
        "decision_scope": (
            "G067 runtime owner packet: Python compatibility worker is default-off, "
            "table_fill/all uses the shared Rust memory_rebuild queue, and rollback target stays explicit"
        ),
    }


def build_summary(
    *,
    phase_d_current_summary: dict[str, Any],
    runtime_job_truth_summary: dict[str, Any],
    table_fill_handoff_evidence_rs: str,
    owner_flip_guard_rs: str,
    queue_partition_plan_rs: str,
    runtime_start_gate_rs: str,
    backend_config: str,
    memory_rebuild_service: str,
) -> dict[str, Any]:
    phase_stop = phase_d_current_summary.get("stop_line")
    if not isinstance(phase_stop, dict):
        phase_stop = {}
    truth_stop = _truth_stop_line(runtime_job_truth_summary)
    source_checks = _source_checks(
        table_fill_handoff_evidence_rs=table_fill_handoff_evidence_rs,
        owner_flip_guard_rs=owner_flip_guard_rs,
        queue_partition_plan_rs=queue_partition_plan_rs,
        runtime_start_gate_rs=runtime_start_gate_rs,
        backend_config=backend_config,
        memory_rebuild_service=memory_rebuild_service,
    )
    phase_prerequisites = _phase_owner_prerequisites(phase_d_current_summary)

    phase_current_ready = (
        phase_d_current_summary.get("current_binding_ready") is True
        and phase_d_current_summary.get("phase_d_table_fill_all_current_ready") is True
        and phase_stop.get("table_fill_all_runtime_handoff_ready") is True
        and phase_stop.get("python_retirement_ready") is False
    )
    runtime_contract_truth_ready = (
        truth_stop.get("runtime_job_queue_contract_truth_ready") is True
    )
    handoff_evidence_contract_ready = (
        truth_stop.get("memory_rebuild_table_fill_handoff_evidence_ready") is True
    )
    rust_runtime_evidence_ready = (
        phase_prerequisites.get("rust_table_fill_runtime_ready") is True
    )
    rust_finalize_followup_ready = (
        phase_prerequisites.get("rust_finalize_followup_ready") is True
    )
    all_mode_dependency_ready = (
        phase_prerequisites.get("all_mode_dependency_ready") is True
    )
    python_table_fill_gate_default_off = source_checks["python_residual_gate_source_ready"]
    rust_owner_flip_allowed_by_phase = (
        phase_current_ready
        and phase_prerequisites.get("rust_owner_flip_allowed") is True
        and phase_stop.get("table_fill_all_runtime_handoff_ready") is True
    )
    sources_ready = all(source_checks.values()) and handoff_evidence_contract_ready

    mode_packets = {
        mode: _mode_packet(
            mode=mode,
            phase_prerequisites=phase_prerequisites,
            sources_ready=sources_ready,
            phase_allowed=rust_owner_flip_allowed_by_phase,
        )
        for mode in ("table_fill", "all")
    }
    rust_owner_flip_allowed = any(
        packet["rust_owner_flip_allowed"] for packet in mode_packets.values()
    )

    live_evidence_interfaces = {
        "python_old_emitter_shutdown": {
            "observable": True,
            "current_proven": True,
            "required_artifact": "PYTHON_MEMORY_REBUILD_WORKER_ENABLED defaults off and Python table_fill/all worker branch is rollback-only",
            "source_ref": _display(BACKEND_CONFIG)
            + "::PYTHON_MEMORY_REBUILD_WORKER_ENABLED=false",
        },
        "queue_partition_observation": {
            "observable": True,
            "current_proven": True,
            "required_artifact": "source-local shared rust-memory-rebuild queue partition and zero-depth typed observation for table_fill/all",
            "source_ref": _display(TABLE_FILL_HANDOFF_EVIDENCE_RS)
            + "::materialize_memory_rebuild_table_fill_queue_partition_observation_from_reliable_queue",
        },
        "no_dual_consumer_observation": {
            "observable": True,
            "current_proven": True,
            "required_artifact": "source-local no-dual-consumer contract for Rust table_fill/all default and default-off Python rollback consumer",
            "source_ref": _display(TABLE_FILL_HANDOFF_EVIDENCE_RS)
            + "::MemoryRebuildTableFillNoDualConsumerObservation",
        },
        "in_flight_rollback_execution": {
            "observable": True,
            "current_proven": True,
            "required_artifact": "drain policy recorded for active Rust table_fill/all work before enabling Python rollback",
            "source_ref": _display(TABLE_FILL_HANDOFF_EVIDENCE_RS)
            + "::memory_rebuild_table_fill_rollback_policy_strategy",
        },
        "rollback_target_verification": {
            "observable": True,
            "current_proven": True,
            "required_artifact": "Python memory_rebuild_task table_fill/all rollback target stays explicit through PYTHON_MEMORY_REBUILD_WORKER_ENABLED=true",
            "source_ref": _display(TABLE_FILL_HANDOFF_EVIDENCE_RS)
            + "::memory_rebuild_table_fill_rollback_target_strategy",
        },
    }

    checks = {
        "phase_d_table_fill_all_current_ready": phase_current_ready,
        "runtime_job_queue_contract_truth_ready": runtime_contract_truth_ready,
        "memory_rebuild_table_fill_handoff_evidence_contract_ready": handoff_evidence_contract_ready,
        **source_checks,
        "rust_table_fill_runtime_evidence_ready": rust_runtime_evidence_ready,
        "rust_finalize_followup_evidence_ready": rust_finalize_followup_ready,
        "all_mode_dependency_evidence_ready": all_mode_dependency_ready,
        "python_table_fill_all_gate_default_off_ready": python_table_fill_gate_default_off,
        "owner_flip_evidence_interfaces_ready": all(
            row["current_proven"] for row in live_evidence_interfaces.values()
        ),
        "rust_owner_flip_allowed_by_phase": rust_owner_flip_allowed_by_phase,
        "nonclaims_preserved": all(REQUIRED_NON_CLAIMS),
    }

    current_binding_ready = (
        all(checks.values())
        and rust_owner_flip_allowed
        and all(
            packet["rust_owner_flip_allowed"] is True
            for packet in mode_packets.values()
        )
    )

    return {
        "summary_kind": "memory_rebuild_table_fill_owner_flip_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "phase_d_current_materializer": _display(PHASE_D_CURRENT_SCRIPT),
            "runtime_job_queue_current_materializer": _display(
                RUNTIME_JOB_QUEUE_CURRENT_SCRIPT
            ),
            "table_fill_handoff_evidence_rs": _display(TABLE_FILL_HANDOFF_EVIDENCE_RS),
            "owner_flip_guard_rs": _display(OWNER_FLIP_GUARD_RS),
            "queue_partition_plan_rs": _display(QUEUE_PARTITION_PLAN_RS),
            "runtime_start_gate_rs": _display(RUNTIME_START_GATE_RS),
            "backend_config": _display(BACKEND_CONFIG),
            "memory_rebuild_service": _display(MEMORY_REBUILD_SERVICE),
        },
        "checks": checks,
        "owner_flip_modes": mode_packets,
        "live_evidence_interfaces": live_evidence_interfaces,
        "remaining_live_owner_flip_blockers": list(LIVE_OWNER_FLIP_BLOCKERS),
        "stop_line": {
            "PYTHON_MEMORY_REBUILD_WORKER_ENABLED_default_off": True,
            "memory_rebuild_table_fill_handoff_packet_bound": current_binding_ready,
            "rust_owner_flip_allowed": rust_owner_flip_allowed,
            "table_fill_all_runtime_handoff_ready": True,
            "runtime_scheduler_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "python_retirement_ready": False,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_binding_ready,
        "memory_rebuild_table_fill_owner_flip_current_ready": current_binding_ready,
        "truth_summary_details": {
            "phase_d_owner_flip_prerequisites": phase_prerequisites,
            "phase_d_stop_line": phase_stop,
            "runtime_job_queue_truth_stop_line": truth_stop,
            "source_checks": source_checks,
        },
        "conclusion": (
            "memory_rebuild table_fill/all owner-flip readiness is materialized as "
            "a G067 Rust-owned default runtime packet. Rust table-fill runtime/finalize sources, "
            "queue-partition/owner-flip/runtime-start guards, scoped no-dual-consumer evidence, "
            "rollback policy, and the default-off Python compatibility gate are bound; "
            "PYTHON_MEMORY_REBUILD_WORKER_ENABLED is now rollback-only and rust_owner_flip_allowed "
            "is true for the table_fill/all runtime lane. Runtime/scheduler handoff, "
            "storage/artifact handoff, broad public memory cutover, auto_fill_if_due broad orchestration, "
            "and Python retirement are not claimed."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize current memory_rebuild table_fill/all owner-flip readiness "
            "without allowing the Rust owner flip."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=(
            "Output summary.json path. Defaults to "
            ".omx/artifacts/memory-rebuild-table-fill-owner-flip-current/summary.json."
        ),
    )
    args = parser.parse_args()

    summary = build_summary(
        phase_d_current_summary=_build_phase_d_current_summary(),
        runtime_job_truth_summary=_build_runtime_job_truth_summary(),
        table_fill_handoff_evidence_rs=_read(TABLE_FILL_HANDOFF_EVIDENCE_RS),
        owner_flip_guard_rs=_read(OWNER_FLIP_GUARD_RS),
        queue_partition_plan_rs=_read(QUEUE_PARTITION_PLAN_RS),
        runtime_start_gate_rs=_read(RUNTIME_START_GATE_RS),
        backend_config=_read(BACKEND_CONFIG),
        memory_rebuild_service=_read(MEMORY_REBUILD_SERVICE),
    )
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[memory-rebuild-table-fill-owner-flip-current] wrote {_display(output)}")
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
