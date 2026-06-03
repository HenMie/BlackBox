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
MEMORY_REBUILD_PHASE_C_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_memory_rebuild_phase_c_truth.py"
BACKUP_CREATION_CRON_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_backup_creation_cron_owner_truth.py"
MOMENTS_DIARY_CRON_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_moments_diary_cron_owner_truth.py"
TABLE_FILL_AUTO_FILL_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_table_fill_auto_fill_owner_truth.py"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"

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
    "It does not prove full runtime/scheduler handoff.",
    "It does not prove live broker/scheduler/worker ownership.",
    "It does not prove old-emitter shutdown.",
    "It does not prove old-consumer shutdown.",
    "It does not prove storage/artifact handoff.",
    "It does not prove Phase 5 decommission.",
    "It does not prove Python retirement.",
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


def _load_audit_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_runtime_scheduler_blocker_truth", RUNTIME_AUDIT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {RUNTIME_AUDIT}")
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

    domains: dict[str, dict[str, Any]] = {}
    blocker_refs = {
        "memory_rebuild_runtime": "vectors-only memory rebuild lane is current-bound; full memory_rebuild_runtime handoff remains outside scope.",
        "backup_creation_runtime": "backup trigger / candidate cron producer prep exists below runtime migration.",
        "backup_cron_scheduler": "backup cron scheduler owner flip still requires live uniqueness, old-emitter shutdown, rollback, and no-dual-scheduler evidence.",
        "moments_diary_cron_scheduler": "moments/diary cron preview/lease prep exists below worker enqueue, write, and scheduler owner transfer.",
        "table_fill_auto_fill_runtime": "table-fill application, auto-fill orchestration, and finalize follow-up remain Python-owned.",
        "scheduler_owner": "top-level scheduler ownership remains Python until all domain handoff and no-dual-scheduler evidence exists.",
        "worker_owner": "top-level worker/runtime ownership remains Python for non-migrated domains until live broker/worker ownership evidence exists.",
    }
    for domain in EXPECTED_RUNTIME_SCHEDULER_DOMAINS:
        domains[domain] = {
            "handoff_ready": False,
            "evidence_ref": "",
            "blocker_ref": blocker_refs[domain],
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
        },
        "checks": {
            "runtime_scheduler_blocker_truth_ready": truth_ready,
            "memory_rebuild_phase_c_audit_ready": memory_ready,
            "backup_creation_cron_audit_ready": backup_ready,
            "moments_diary_cron_audit_ready": moments_ready,
            "table_fill_auto_fill_audit_ready": table_fill_ready,
            "phase5_blockers_ready": phase5_ready,
            "source_chain_ready": source_chain_ready,
            "runtime_scheduler_handoff_still_blocked": True,
            "nonclaims_preserved": truth_ready,
        },
        "runtime_domains": domains,
        "domains": domains,
        "live_runtime_ownership": {
            "handoff_ready": False,
            "evidence_ref": "",
            "blocker_ref": "Live broker/scheduler/worker ownership evidence is not present; current audit is blocker-bound only.",
        },
        "stop_line": {
            "full_runtime_scheduler_handoff_ready": False,
            "old_emitters_shutdown_ready": False,
            "old_consumers_shutdown_ready": False,
            "no_dual_scheduler_ready": False,
            "runtime_rollback_ready": False,
            "live_broker_worker_scheduler_ready": False,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": source_chain_ready,
        "truth_summary_checks": checks,
        "conclusion": (
            "Runtime/scheduler handoff current evidence is source-bound as blocked "
            "current truth: landed vectors-only memory runtime, backup cron prep, "
            "moments/diary cron prep, and table-fill owner-boundary evidence remain "
            "below full runtime/scheduler handoff. Live broker/scheduler/worker "
            "ownership, old-emitter shutdown, old-consumer shutdown, no-dual-scheduler "
            "evidence, runtime rollback, Phase 5 decommission, and Python retirement "
            "remain non-claims."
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
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
