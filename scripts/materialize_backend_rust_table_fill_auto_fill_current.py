#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/table-fill-auto-fill-owner-current/summary.json"
TABLE_FILL_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_table_fill_auto_fill_owner_truth.py"
TABLE_FILL_SERVICE = REPO_ROOT / "backend/app/services/table_fill.py"
WRITEBACK_SERVICE = REPO_ROOT / "backend/app/services/rag/writeback.py"
CANDIDATE_WRITE_RS = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
TABLE_FILL_TEST = REPO_ROOT / "backend/tests/unit/services/test_table_fill_autofill.py"
WRITEBACK_TEST = REPO_ROOT / "backend/tests/unit/rag/test_writeback.py"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
MEMORY_REBUILD_PHASE_C_BLOCKERS = REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
PHASE5_BLOCKERS = REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
PHASE3_EXECUTION_PLAN = REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"

REQUIRED_NON_CLAIMS = [
    "It does not prove broad Rust table-fill application migration outside the Rust memory-writeback due-case finalize path.",
    "It does not prove broad memory_rebuild table_fill/all runtime migration beyond the already Rust-owned explicit rebuild lane.",
    "It does not prove full/default table-fill token usage ownership or full/default auto_fill_if_due orchestration migration outside the Rust memory-writeback due-case finalize path.",
    "It does not prove public auto_fill_if_due route cutover or broad table-fill orchestration cutover.",
    "It does not prove scheduler, schema, or storage owner handoff.",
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
        "audit_backend_rust_table_fill_auto_fill_owner_truth", TABLE_FILL_AUDIT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {TABLE_FILL_AUDIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_truth_summary() -> dict[str, Any]:
    audit = _load_audit_module()
    return audit.build_summary(
        table_fill_service=TABLE_FILL_SERVICE.read_text(),
        writeback_service=WRITEBACK_SERVICE.read_text(),
        candidate_write_rs=CANDIDATE_WRITE_RS.read_text(),
        table_fill_test=TABLE_FILL_TEST.read_text(),
        writeback_test=WRITEBACK_TEST.read_text(),
        route_owner_manifest=ROUTE_OWNER_MANIFEST.read_text(),
        memory_rebuild_phase_c_blockers=MEMORY_REBUILD_PHASE_C_BLOCKERS.read_text(),
        phase5_blockers=PHASE5_BLOCKERS.read_text(),
        phase3_execution_plan=PHASE3_EXECUTION_PLAN.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        table_fill_summary=None,
    )


def _ready_ref(ready: bool, evidence_ref: str, scope: str) -> dict[str, Any]:
    return {
        "ready": bool(ready),
        "evidence_ref": evidence_ref if ready else "",
        "evidence_scope": scope if ready else "",
    }


def build_summary(*, truth_summary: dict[str, Any]) -> dict[str, Any]:
    stop_line = truth_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    checks = truth_summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}

    owner_truth_ready = stop_line.get("table_fill_auto_fill_owner_truth_ready") is True
    manifest_ready = stop_line.get("route_owner_manifest_ready") is True
    phase_c_ready = stop_line.get("memory_rebuild_phase_c_blockers_ready") is True
    phase5_ready = stop_line.get("phase5_blockers_ready") is True
    table_service_ready = stop_line.get("table_fill_service_ready") is True
    writeback_ready = stop_line.get("writeback_service_ready") is True
    rust_foundation_ready = stop_line.get("rust_due_auto_fill_foundation_ready") is True
    unit_tests_ready = stop_line.get("unit_tests_ready") is True
    dependency_ready = owner_truth_ready and manifest_ready and phase_c_ready and phase5_ready

    rust_text_generate_ready = table_service_ready and unit_tests_ready
    rust_due_auto_fill_foundation_ready = rust_foundation_ready and owner_truth_ready
    python_apply_ready = table_service_ready and manifest_ready and unit_tests_ready
    python_auto_fill_ready = writeback_ready and phase_c_ready and phase5_ready and unit_tests_ready
    current_ready = (
        rust_text_generate_ready
        and rust_due_auto_fill_foundation_ready
        and python_apply_ready
        and python_auto_fill_ready
        and dependency_ready
        and owner_truth_ready
    )

    return {
        "summary_kind": "table_fill_auto_fill_owner_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "table_fill_audit": _display(TABLE_FILL_AUDIT),
            "table_fill_service": _display(TABLE_FILL_SERVICE),
            "writeback_service": _display(WRITEBACK_SERVICE),
            "candidate_write_rs": _display(CANDIDATE_WRITE_RS),
            "table_fill_test": _display(TABLE_FILL_TEST),
            "writeback_test": _display(WRITEBACK_TEST),
            "route_owner_manifest": _display(ROUTE_OWNER_MANIFEST),
            "memory_rebuild_phase_c_blockers": _display(MEMORY_REBUILD_PHASE_C_BLOCKERS),
            "phase5_blockers": _display(PHASE5_BLOCKERS),
            "phase3_execution_plan": _display(PHASE3_EXECUTION_PLAN),
            "backend_rust_readme": _display(BACKEND_RUST_README),
            "verification_evidence": _display(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "table_fill_auto_fill_owner_truth_ready": owner_truth_ready,
            "table_fill_service_ready": table_service_ready,
            "writeback_service_ready": writeback_ready,
            "rust_due_auto_fill_foundation_ready": rust_foundation_ready,
            "unit_tests_ready": unit_tests_ready,
            "route_owner_manifest_ready": manifest_ready,
            "memory_rebuild_phase_c_blockers_ready": phase_c_ready,
            "phase5_blockers_ready": phase5_ready,
            "rust_text_generate_current_ready": rust_text_generate_ready,
            "rust_due_auto_fill_foundation_current_ready": rust_due_auto_fill_foundation_ready,
            "python_apply_owner_current_ready": python_apply_ready,
            "python_auto_fill_followup_current_ready": python_auto_fill_ready,
            "table_fill_auto_fill_dependency_chain_ready": dependency_ready,
            "table_fill_auto_fill_nonclaims_preserved": owner_truth_ready,
        },
        "rust_text_generate": _ready_ref(
            rust_text_generate_ready,
            _display(TABLE_FILL_SERVICE),
            "Rust-owned public table-fill generate/apply plus candidate text generation sources are route/runtime-adjacent evidence; broad auto_fill_if_due orchestration remains outside this slice.",
        ),
        "rust_due_auto_fill_foundation": _ready_ref(
            rust_due_auto_fill_foundation_ready,
            _display(CANDIDATE_WRITE_RS),
            "Rust memory-writeback due-case finalize composes table-fill primitives and closes progress/result; Python memory_writeback_finalize_task is opt-in rollback compatibility.",
        ),
        "python_apply_owner": _ready_ref(
            python_apply_ready,
            _display(TABLE_FILL_SERVICE),
            "Python service compatibility source for apply_fill_instructions mutation/audit shape; public table-fill generate/apply and explicit Rust due-case paths are Rust-owned elsewhere.",
        ),
        "python_auto_fill_followup": _ready_ref(
            python_auto_fill_ready,
            _display(WRITEBACK_SERVICE),
            "Python memory_writeback_finalize_task rollback compatibility boundary only; Rust owns default due auto-fill finalize closeout.",
        ),
        "stop_line": {
            "table_fill_auto_fill_owner_truth_ready": owner_truth_ready,
            "rust_due_auto_fill_foundation_ready": rust_foundation_ready,
            "route_owner_manifest_ready": manifest_ready,
            "memory_rebuild_phase_c_blockers_ready": phase_c_ready,
            "phase5_blockers_ready": phase5_ready,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_ready,
        "truth_summary_checks": checks,
        "conclusion": (
            "Table-fill / auto-fill current evidence is source-bound: Rust owns public table-fill generate/apply, the approved text-generate-adjacent primitive, explicit memory_rebuild table_fill/all rebuild lanes, and memory-writeback due auto-fill finalize closeout, while broad auto_fill_if_due orchestration and scheduler/storage handoff remain outside this slice. "
            "This does not prove broad auto_fill_if_due orchestration migration, public auto-fill route cutover, scheduler/schema/storage owner handoff, "
            "Phase 5 decommission, or Python retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize table-fill / auto-fill current owner-boundary evidence "
            "without claiming Rust table-fill application migration."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/table-fill-auto-fill-owner-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(truth_summary=_build_truth_summary())
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[table-fill-auto-fill-owner-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
