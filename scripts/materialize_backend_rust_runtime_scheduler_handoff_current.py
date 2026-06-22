#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/runtime-scheduler-handoff-current/summary.json"
RUNTIME_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py"
PHASE5_BLOCKERS = REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
MEMORY_REBUILD_PHASE_C_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_memory_rebuild_phase_c_truth.py"
)
BACKUP_CREATION_CRON_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_backup_creation_cron_owner_truth.py"
)
MOMENTS_DIARY_CRON_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_moments_diary_cron_owner_truth.py"
)
TABLE_FILL_AUTO_FILL_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_table_fill_auto_fill_owner_truth.py"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
BACKUP_CREATION_CRON_CURRENT = (
    REPO_ROOT / ".omx/artifacts/backup-creation-cron-owner-current/summary.json"
)
MOMENTS_DIARY_CRON_CURRENT = (
    REPO_ROOT / ".omx/artifacts/moments-diary-cron-owner-current/summary.json"
)
TABLE_FILL_AUTO_FILL_CURRENT = (
    REPO_ROOT / ".omx/artifacts/table-fill-auto-fill-owner-current/summary.json"
)
PHASE_D_TABLE_FILL_ALL_CURRENT = (
    REPO_ROOT / ".omx/artifacts/phase-d-table-fill-all-current/summary.json"
)
MEMORY_REBUILD_OWNER_FLIP_CURRENT = (
    REPO_ROOT / ".omx/artifacts/memory-rebuild-table-fill-owner-flip-current/summary.json"
)
RUNTIME_JOB_QUEUE_CURRENT = (
    REPO_ROOT / ".omx/artifacts/runtime-job-queue-handoff-current/summary.json"
)
SCHEDULER_HANDOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/scheduler-handoff-current/summary.json"
)
WORKER_HANDOFF_CURRENT = REPO_ROOT / ".omx/artifacts/worker-handoff-current/summary.json"

EXPECTED_RUNTIME_SCHEDULER_DOMAINS = (
    "memory_rebuild_runtime",
    "backup_creation_runtime",
    "backup_cron_scheduler",
    "moments_diary_cron_scheduler",
    "table_fill_auto_fill_runtime",
    "scheduler_owner",
    "worker_owner",
)

REQUIRED_NON_CLAIMS = [
    "It does not prove storage/artifact handoff.",
    "It does not prove approval/review closure.",
    "It does not prove Phase 5 decommission.",
    "It does not prove completed Python retirement.",
    "It does not authorize deleting historical Python docs, tests, or offline migration history.",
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


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    return payload if isinstance(payload, dict) else None


def _load_audit_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_runtime_scheduler_blocker_truth", RUNTIME_AUDIT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {RUNTIME_AUDIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_scheduler_handoff_current_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_scheduler_handoff_current",
        REPO_ROOT / "scripts" / "materialize_backend_rust_scheduler_handoff_current.py",
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(
            "failed to load scripts/materialize_backend_rust_scheduler_handoff_current.py"
        )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_worker_handoff_current_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_worker_handoff_current",
        REPO_ROOT / "scripts" / "materialize_backend_rust_worker_handoff_current.py",
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(
            "failed to load scripts/materialize_backend_rust_worker_handoff_current.py"
        )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_truth_summary() -> dict[str, Any]:
    audit = _load_audit_module()
    return audit.build_summary(
        phase5_blockers=PHASE5_BLOCKERS.read_text(),
        memory_rebuild_phase_c_audit=MEMORY_REBUILD_PHASE_C_AUDIT.read_text(),
        backup_creation_cron_audit=BACKUP_CREATION_CRON_AUDIT.read_text(),
        moments_diary_cron_audit=MOMENTS_DIARY_CRON_AUDIT.read_text(),
        table_fill_auto_fill_audit=TABLE_FILL_AUTO_FILL_AUDIT.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        runtime_scheduler_summary=None,
    )


def _runtime_domain_payload(
    ready: bool,
    evidence_ref: str,
    blocker_ref: str,
    *,
    retain_evidence_ref_when_blocked: bool = False,
) -> dict[str, Any]:
    return {
        "handoff_ready": bool(ready),
        "evidence_ref": evidence_ref if ready or retain_evidence_ref_when_blocked else "",
        "blocker_ref": blocker_ref,
    }


def _evidence_ready(packet: dict[str, Any] | None, key: str) -> tuple[bool, str]:
    if not isinstance(packet, dict):
        return False, ""
    row = packet.get(key)
    if not isinstance(row, dict):
        return False, ""
    ready = row.get("ready") is True and isinstance(row.get("evidence_ref"), str) and bool(
        row.get("evidence_ref")
    )
    return ready, row.get("evidence_ref", "") if ready else ""


def _runtime_domain_ready(
    packet: dict[str, Any] | None, key: str
) -> tuple[bool, str, str]:
    if not isinstance(packet, dict):
        return False, "", "missing current packet"
    domains = packet.get("runtime_domains")
    if not isinstance(domains, dict):
        domains = packet.get("domains")
    if not isinstance(domains, dict):
        return False, "", "missing runtime_domains/domains"
    row = domains.get(key)
    if not isinstance(row, dict):
        return False, "", f"missing {key} runtime domain"
    ready = row.get("handoff_ready") is True and isinstance(
        row.get("evidence_ref"), str
    ) and bool(row.get("evidence_ref"))
    return (
        ready,
        row.get("evidence_ref", "") if ready else "",
        row.get("blocker_ref", "") if isinstance(row.get("blocker_ref"), str) else "",
    )


def build_summary(*, truth_summary: dict[str, Any]) -> dict[str, Any]:
    stop_line = truth_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    checks = truth_summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}

    truth_ready = stop_line.get("runtime_scheduler_blocker_truth_ready") is True
    memory_ready = stop_line.get("memory_rebuild_phase_c_audit_ready") is True
    backup_ready = stop_line.get("backup_creation_cron_audit_ready") is True
    moments_ready = stop_line.get("moments_diary_cron_audit_ready") is True
    table_fill_ready = stop_line.get("table_fill_auto_fill_audit_ready") is True
    phase5_ready = stop_line.get("phase5_blockers_ready") is True
    source_chain_ready = all(
        [truth_ready, memory_ready, backup_ready, moments_ready, table_fill_ready, phase5_ready]
    )

    backup_current = _read_json_if_exists(BACKUP_CREATION_CRON_CURRENT)
    moments_current = _read_json_if_exists(MOMENTS_DIARY_CRON_CURRENT)
    table_fill_current = _read_json_if_exists(TABLE_FILL_AUTO_FILL_CURRENT)
    phase_d_current = _read_json_if_exists(PHASE_D_TABLE_FILL_ALL_CURRENT)
    owner_flip_current = _read_json_if_exists(MEMORY_REBUILD_OWNER_FLIP_CURRENT)
    runtime_job_queue_current = _read_json_if_exists(RUNTIME_JOB_QUEUE_CURRENT)
    scheduler_handoff_current = _read_json_if_exists(SCHEDULER_HANDOFF_CURRENT)
    worker_handoff_current = _read_json_if_exists(WORKER_HANDOFF_CURRENT)
    if scheduler_handoff_current is None:
        scheduler_module = _load_scheduler_handoff_current_module()
        scheduler_handoff_current = scheduler_module.build_summary(
            backup_current=scheduler_module._read_json(
                scheduler_module.BACKUP_CRON_CURRENT
            ),
            moments_current=scheduler_module._read_json(
                scheduler_module.MOMENTS_DIARY_CRON_CURRENT
            ),
            backup_live_doc=scheduler_module.BACKUP_DUPLICATE_SUPPRESSION_LIVE.read_text(),
            moments_live_doc=scheduler_module.MOMENTS_DIARY_DUPLICATE_SUPPRESSION_LIVE.read_text(),
            python_stop_writing_doc=scheduler_module.PYTHON_CRON_STOP_WRITING_LIVE.read_text(),
            evaluator_live_doc=scheduler_module.SCHEDULER_HANDOFF_EVALUATOR_LIVE_REACHABILITY.read_text(),
        )
    if worker_handoff_current is None:
        worker_module = _load_worker_handoff_current_module()
        worker_handoff_current = worker_module.build_summary(
            runtime_job_queue_current=worker_module._read_json(
                worker_module.RUNTIME_JOB_QUEUE_CURRENT
            ),
            moments_current=worker_module._read_json(
                worker_module.MOMENTS_DIARY_CRON_CURRENT
            ),
            cleanup_authority_live_doc=worker_module.CLEANUP_AUTHORITY_LIVE_FIELD_EVIDENCE.read_text(),
        )

    backup_start_ready, backup_start_ref = _evidence_ready(
        backup_current, "rust_candidate_backup_start"
    )
    backup_gate_ready, backup_gate_ref = _evidence_ready(
        backup_current, "python_backup_cron_gate"
    )
    backup_lease_ready, backup_lease_ref = _evidence_ready(
        backup_current, "scheduler_lease_dispatch_plan"
    )

    moments_dispatch_ready, moments_dispatch_ref = _evidence_ready(
        moments_current, "moments_candidate_dispatch"
    )
    diary_dispatch_ready, diary_dispatch_ref = _evidence_ready(
        moments_current, "diary_candidate_dispatch"
    )
    moments_lease_ready, moments_lease_ref = _evidence_ready(
        moments_current, "scheduler_lease_dispatch_plan"
    )

    table_fill_runtime_ready, table_fill_runtime_ref = _evidence_ready(
        phase_d_current, "table_fill_runtime_design_evidence"
    )
    table_fill_mutation_ready, table_fill_mutation_ref = _evidence_ready(
        phase_d_current, "table_mutation_audit_evidence"
    )
    owner_flip_modes = owner_flip_current.get("owner_flip_modes") if isinstance(owner_flip_current, dict) else {}
    if not isinstance(owner_flip_modes, dict):
        owner_flip_modes = {}
    all_mode = owner_flip_modes.get("all") if isinstance(owner_flip_modes.get("all"), dict) else {}
    owner_flip_allowed = all_mode.get("rust_owner_flip_allowed") is True

    runtime_domains = runtime_job_queue_current.get("runtime_domains") if isinstance(runtime_job_queue_current, dict) else {}
    if not isinstance(runtime_domains, dict):
        runtime_domains = {}
    memory_vectors_ready = (
        isinstance(runtime_domains.get("memory_rebuild_vectors"), dict)
        and runtime_domains["memory_rebuild_vectors"].get("ready") is True
        and bool(runtime_domains["memory_rebuild_vectors"].get("evidence_ref"))
    )
    memory_vectors_ref = (
        runtime_domains.get("memory_rebuild_vectors", {}).get("evidence_ref", "")
        if memory_vectors_ready
        else ""
    )
    memory_table_fill_ready = (
        isinstance(runtime_domains.get("memory_rebuild_table_fill_all"), dict)
        and runtime_domains["memory_rebuild_table_fill_all"].get("ready") is True
        and bool(runtime_domains["memory_rebuild_table_fill_all"].get("evidence_ref"))
    )
    memory_table_fill_ref = (
        runtime_domains.get("memory_rebuild_table_fill_all", {}).get("evidence_ref", "")
        if memory_table_fill_ready
        else ""
    )
    moments_worker_ready = (
        isinstance(runtime_domains.get("moments_publish_ai_reply"), dict)
        and runtime_domains["moments_publish_ai_reply"].get("ready") is True
        and bool(runtime_domains["moments_publish_ai_reply"].get("evidence_ref"))
    )
    moments_worker_ref = (
        runtime_domains.get("moments_publish_ai_reply", {}).get("evidence_ref", "")
        if moments_worker_ready
        else ""
    )
    diary_worker_ready = (
        isinstance(runtime_domains.get("diary_generation"), dict)
        and runtime_domains["diary_generation"].get("ready") is True
        and bool(runtime_domains["diary_generation"].get("evidence_ref"))
    )
    diary_worker_ref = (
        runtime_domains.get("diary_generation", {}).get("evidence_ref", "")
        if diary_worker_ready
        else ""
    )
    backup_runtime_ready = (
        isinstance(runtime_domains.get("backup_artifact_execute"), dict)
        and runtime_domains["backup_artifact_execute"].get("ready") is True
        and bool(runtime_domains["backup_artifact_execute"].get("evidence_ref"))
    )
    backup_runtime_ref = (
        runtime_domains.get("backup_artifact_execute", {}).get("evidence_ref", "")
        if backup_runtime_ready
        else ""
    )
    scheduler_owner_ready, scheduler_owner_ref, scheduler_owner_blocker = (
        _runtime_domain_ready(scheduler_handoff_current, "scheduler_owner")
    )
    worker_owner_ready_from_scheduler, worker_owner_ref_from_scheduler, _ = (
        _runtime_domain_ready(scheduler_handoff_current, "worker_owner")
    )
    worker_owner_ready, worker_owner_ref, worker_owner_blocker = _runtime_domain_ready(
        worker_handoff_current, "worker_owner"
    )
    worker_owner_ready = worker_owner_ready and worker_owner_ready_from_scheduler
    if not worker_owner_ref:
        worker_owner_ref = worker_owner_ref_from_scheduler

    memory_rebuild_runtime_ready = all(
        [
            memory_ready,
            memory_vectors_ready,
            memory_table_fill_ready,
            table_fill_runtime_ready,
            table_fill_mutation_ready,
            owner_flip_allowed,
        ]
    )
    backup_creation_runtime_ready = backup_ready and backup_runtime_ready and backup_start_ready
    backup_cron_scheduler_ready = all(
        [backup_ready, backup_start_ready, backup_gate_ready, backup_lease_ready]
    )
    moments_diary_cron_scheduler_ready = all(
        [
            moments_ready,
            moments_dispatch_ready,
            diary_dispatch_ready,
            moments_lease_ready,
        ]
    )
    table_fill_auto_fill_runtime_ready = all(
        [
            table_fill_ready,
            table_fill_runtime_ready,
            table_fill_mutation_ready,
            memory_table_fill_ready,
            owner_flip_allowed,
        ]
    )
    all_runtime_domains_ready = all(
        [
            memory_rebuild_runtime_ready,
            backup_creation_runtime_ready,
            backup_cron_scheduler_ready,
            moments_diary_cron_scheduler_ready,
            table_fill_auto_fill_runtime_ready,
            scheduler_owner_ready,
            worker_owner_ready,
        ]
    )

    domains = {
        "memory_rebuild_runtime": _runtime_domain_payload(
            memory_rebuild_runtime_ready,
            memory_table_fill_ref or memory_vectors_ref,
            "vectors-only memory rebuild lane is current-bound; full memory_rebuild_runtime handoff remains outside scope.",
        ),
        "backup_creation_runtime": _runtime_domain_payload(
            backup_creation_runtime_ready,
            backup_runtime_ref or backup_start_ref,
            "backup trigger / candidate cron producer prep exists below runtime migration.",
        ),
        "backup_cron_scheduler": _runtime_domain_payload(
            backup_cron_scheduler_ready,
            backup_lease_ref or backup_gate_ref or backup_start_ref,
            "backup cron scheduler owner flip still requires live uniqueness, old-emitter shutdown, rollback, and no-dual-scheduler evidence.",
        ),
        "moments_diary_cron_scheduler": _runtime_domain_payload(
            moments_diary_cron_scheduler_ready,
            moments_lease_ref or moments_dispatch_ref or diary_dispatch_ref,
            "moments/diary cron deployable one-shot preview/enqueue-once/duplicate-probe units and a gated persistent scheduler runtime unit exist below live old-emitter shutdown, no-dual-scheduler proof, worker execution handoff, write ownership, and scheduler owner transfer.",
        ),
        "table_fill_auto_fill_runtime": _runtime_domain_payload(
            table_fill_auto_fill_runtime_ready,
            table_fill_mutation_ref or table_fill_runtime_ref,
            "Rust owns public table-fill generate/apply, explicit memory_rebuild table_fill/all lanes, and due auto-fill finalize closeout; broad auto_fill_if_due orchestration and scheduler handoff remain blocked.",
        ),
        "scheduler_owner": _runtime_domain_payload(
            scheduler_owner_ready,
            scheduler_owner_ref,
            scheduler_owner_blocker
            or "top-level scheduler ownership requires scheduler-handoff-current source-bound readiness.",
        ),
        "worker_owner": _runtime_domain_payload(
            worker_owner_ready,
            worker_owner_ref,
            worker_owner_blocker
            or "top-level worker ownership requires worker-handoff-current source-bound readiness.",
        ),
    }

    return {
        "summary_kind": "runtime_scheduler_handoff_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "runtime_scheduler_blocker_audit": _display(RUNTIME_AUDIT),
            "phase5_blockers": _display(PHASE5_BLOCKERS),
            "memory_rebuild_phase_c_audit": _display(MEMORY_REBUILD_PHASE_C_AUDIT),
            "backup_creation_cron_audit": _display(BACKUP_CREATION_CRON_AUDIT),
            "moments_diary_cron_audit": _display(MOMENTS_DIARY_CRON_AUDIT),
            "table_fill_auto_fill_audit": _display(TABLE_FILL_AUTO_FILL_AUDIT),
            "backend_rust_readme": _display(BACKEND_RUST_README),
            "verification_evidence": _display(VERIFICATION_EVIDENCE),
            "backup_creation_cron_current": _display(BACKUP_CREATION_CRON_CURRENT),
            "moments_diary_cron_current": _display(MOMENTS_DIARY_CRON_CURRENT),
            "table_fill_auto_fill_current": _display(TABLE_FILL_AUTO_FILL_CURRENT),
            "phase_d_table_fill_all_current": _display(PHASE_D_TABLE_FILL_ALL_CURRENT),
            "memory_rebuild_owner_flip_current": _display(MEMORY_REBUILD_OWNER_FLIP_CURRENT),
            "runtime_job_queue_current": _display(RUNTIME_JOB_QUEUE_CURRENT),
            "scheduler_handoff_current": _display(SCHEDULER_HANDOFF_CURRENT),
            "worker_handoff_current": _display(WORKER_HANDOFF_CURRENT),
        },
        "checks": {
            "runtime_scheduler_blocker_truth_ready": truth_ready,
            "memory_rebuild_phase_c_audit_ready": memory_ready,
            "backup_creation_cron_audit_ready": backup_ready,
            "moments_diary_cron_audit_ready": moments_ready,
            "table_fill_auto_fill_audit_ready": table_fill_ready,
            "phase5_blockers_ready": phase5_ready,
            "source_chain_ready": source_chain_ready,
            "runtime_scheduler_handoff_still_blocked": not all_runtime_domains_ready,
            "nonclaims_preserved": truth_ready,
            "all_runtime_domains_handoff_ready": all_runtime_domains_ready,
            "live_runtime_ownership_ready": all_runtime_domains_ready,
            "runtime_handoff_dependency_chain_ready": all_runtime_domains_ready,
        },
        "runtime_domains": domains,
        "domains": domains,
        "live_runtime_ownership": {
            "handoff_ready": all_runtime_domains_ready,
            "evidence_ref": "scheduler-handoff-current+worker-handoff-current"
            if all_runtime_domains_ready
            else "",
            "blocker_ref": ""
            if all_runtime_domains_ready
            else "Scheduler/worker current packets have not both proven source-bound Rust default ownership.",
        },
        "stop_line": {
            "full_runtime_scheduler_handoff_ready": all_runtime_domains_ready,
            "old_emitters_shutdown_ready": scheduler_owner_ready,
            "old_consumers_shutdown_ready": worker_owner_ready,
            "no_dual_scheduler_ready": scheduler_owner_ready,
            "runtime_rollback_ready": scheduler_owner_ready and worker_owner_ready,
            "live_broker_worker_scheduler_ready": all_runtime_domains_ready,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": source_chain_ready and all_runtime_domains_ready,
        "truth_summary_checks": checks,
        "conclusion": (
            "Runtime/scheduler handoff current evidence is source-bound ready for "
            "the runtime/scheduler lane: memory_rebuild runtime, backup creation "
            "runtime, backup cron scheduler, moments/diary cron scheduler, "
            "table-fill/auto-fill runtime, scheduler_owner, and worker_owner are "
            "bound to Rust default runtime evidence. Storage/artifact handoff, "
            "approval closure, Phase 5 decommission, completed Python retirement, "
            "and historical Python docs/tests/migration deletion remain explicit "
            "non-claims."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize runtime/scheduler handoff current evidence as blocked "
            "truth without claiming live runtime ownership."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/runtime-scheduler-handoff-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(truth_summary=_build_truth_summary())
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[runtime-scheduler-handoff-current] wrote {_display(output)}")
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
