#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
TABLE_FILL_SERVICE = REPO_ROOT / "backend/app/services/table_fill.py"
WRITEBACK_SERVICE = REPO_ROOT / "backend/app/services/rag/writeback.py"
CANDIDATE_WRITE_RS = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
TABLE_FILL_TEST = REPO_ROOT / "backend/tests/unit/services/test_table_fill_autofill.py"
WRITEBACK_TEST = REPO_ROOT / "backend/tests/unit/rag/test_writeback.py"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
MEMORY_REBUILD_PHASE_C_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
)
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
PHASE3_EXECUTION_PLAN = REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
TABLE_FILL_AUTO_FILL_OWNER_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/table-fill-auto-fill-owner-current/summary.json"
)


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
        / f"backend-rust-table-fill-auto-fill-owner-truth-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _read(path: Path) -> str:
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


def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    start = lines.index(heading) + 1
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def audit_table_fill_service(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "generate_lane_keeps_python_prompt_parse_with_rust_text_generate_only": _has_all(
            normalized,
            "async def generate_fill_instructions(",
            "llm_messages = _build_fill_prompt(",
            "user_context=await load_user_profile_context(",
            "response = await generate_candidate_text(",
            'task_type="table_fill"',
            "await safe_record_usage(",
            "return _parse_llm_response(",
        ),
        "apply_lane_keeps_python_mutation_and_audit_semantics": _has_all(
            normalized,
            "async def apply_fill_instructions(",
            "typed_fields = _extract_typed_fields(table_name, data)",
            "typed_fields = _merge_chat_summary_metadata(typed_fields, chat_summary_metadata)",
            "record = await create_record(",
            "record = await user_update_record(",
            "deleted = await delete_record(",
            "await _write_audit_log(",
        ),
        "auto_fill_lane_keeps_python_trigger_gate_and_apply_call_in": _has_all(
            normalized,
            "async def auto_fill_if_due(",
            "config = await get_auto_fill_config(db, user_id, character_id)",
            "async def _count_messages_since(",
            "effective_message_ids = effective_active_message_ids_query(conversation_id)",
            "msg_count = await _count_messages_since( db, user_id, conversation_id, config.updated_at, )",
            "if msg_count < config.update_frequency * 2:",
            "result = await generate_fill_instructions(",
            "apply_result = await apply_fill_instructions(",
            "config.updated_at = datetime.now(timezone.utc)",
        ),
    }


def audit_writeback_service(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "memory_writeback_finalize_keeps_python_rollback_compatibility_boundary": _has_all(
            normalized,
            "@broker.task async def memory_writeback_finalize_task(",
            "Opt-in rollback compatibility after Rust consumer execution.",
            "Rust owns the default dequeue + execute + due auto-fill finalize path.",
            "compatibility when PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED=true.",
            "fill_result = await auto_fill_if_due(",
            "plan = await _plan_table_fill_finalize_progress(",
            "plan_candidate_memory_table_fill_finalize(",
            'await _set_progress(user_id, progress_msg_id, "auto_filling", "running")',
            'str(plan["auto_fill_step_status"])',
            'str(plan["done_status"])',
            '"auto_fill": fill_result,',
        ),
    }


def audit_candidate_write_foundation(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "rust_due_auto_fill_foundation_composes_candidate_primitives": _has_all(
            normalized,
            "pub struct CandidateMemoryWritebackDueAutoFillFoundationRequest",
            "pub struct CandidateMemoryWritebackDueAutoFillFoundationResponse",
            "pub async fn execute_memory_writeback_due_auto_fill_foundation(",
            'task_type: "table_fill".to_string()',
            "self.parse_memory_table_fill_response(&MemoryTableFillParseRequest",
            "self.apply_memory_table_fill(&parsed.apply_request).await",
            "apply_memory_table_fill_embedding(&MemoryTableFillEmbeddingRuntimeRequest",
            "table_fill_finalize_plan(&MemoryTableFillFinalizeInput",
        ),
        "rust_due_auto_fill_foundation_keeps_python_finalize_stop_line": _has_all(
            normalized,
            "CANDIDATE_MEMORY_WRITEBACK_DUE_AUTO_FILL_FOUNDATION_STOP_LINE",
            "Rust memory-writeback-worker due-case runtime",
            "without emitting the Python TaskIQ finalize payload",
            "Python memory_writeback_finalize_task is opt-in rollback compatibility only",
            "does not migrate table_fill/all memory rebuild runtime ownership",
            "retire Python",
        ),
        "rust_due_auto_fill_foundation_tests_freeze_success_and_partial_error": _has_all(
            normalized,
            "due_auto_fill_foundation_composes_rust_primitives_without_python_finalize_payload",
            "due_auto_fill_foundation_preserves_partial_error_when_apply_fails",
            "memory_table_fill_finalize_plan",
            "token_write:table_fill",
            "token_write:embedding:3",
            'auto_fill_step_status, "error"',
            'result_status, "partial_error"',
        ),
    }


def audit_unit_tests(table_fill_test: str, writeback_test: str) -> dict[str, bool]:
    normalized_table_fill = _normalize(table_fill_test)
    normalized_writeback = _normalize(writeback_test)
    return {
        "table_fill_tests_freeze_generate_apply_owner_boundary": _has_all(
            normalized_table_fill,
            "async def test_apply_fill_instructions_chat_summary_injects_metadata(",
            "captured_typed_fields[\"conversation_id\"] == CONV_ID",
            "captured_typed_fields[\"source_date\"] == msg_end.created_at",
            "async def test_generate_fill_instructions_candidate_write_uses_rust_text_generate(",
        ),
        "writeback_tests_freeze_finalize_followup_owner_boundary": _has_all(
            normalized_writeback,
            "async def test_memory_writeback_finalize_task_runs_python_auto_fill_after_rust_execute(",
            "auto_fill.assert_awaited_once_with(",
            "source_message_ids=[source_msg_id]",
            'assert (progress_msg_id, "auto_filling", "running", None) in progress_calls',
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "route_owner_manifest_keeps_table_fill_orchestration_python_owned": _has_all(
            normalized,
            "| memory writeback producer / consumer primitives | Python chat-triggered flow; Rust-owned public writeback-progress SSE | Rust in `candidate_write` mode for enqueue + dedicated dequeue/execute core plus due auto-fill finalize closeout | Rust for dedicated writeback queue emission and due-case finalize closeout; Python only as explicit rollback compatibility for legacy/manual finalize payloads | n/a | rust |",
            "| memory rebuild beyond vectors-only runtime | `table_fill` / `all`, broad public route ownership, and broader approval scope remain wider than the landed vectors-only cutover |",
            "| table-fill application / auto-fill orchestration | Rust owns public table-fill generate/apply, explicit `memory_rebuild table_fill/all` rebuild lanes, and the memory-writeback due-case finalize path; broad `auto_fill_if_due` orchestration and scheduler/storage handoff remain outside current scope |",
        ),
    }


def audit_memory_rebuild_phase_c_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "memory_rebuild_phase_c_blockers_keep_table_fill_outside_vectors_cutover": _has_all(
            normalized,
            "This artifact **does** claim Rust runtime ownership for the **vectors-only** memory rebuild lane.",
            "It does **not** claim full memory-domain migration, `table_fill` / `all` migration, broad public `/api/v1/memory` cutover, or Phase 5 Python retirement.",
            "The cutover is still intentionally narrow: `table_fill` / `all` remain Python-owned, and public `/api/v1/memory` traffic still lands on Python.",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "phase5_blockers_keep_table_fill_boundary_under_source_bound_runtime_readiness": _has_all(
            normalized,
            "Runtime/scheduler ownership is source-bound Rust default",
            "runtime/scheduler current packets bind memory rebuild, backup creation, backup/export/restore artifact execution, maintenance cleanup, table-fill/auto-fill",
            "Runtime/scheduler handoff no longer blocks Phase 5 readiness",
            "Python TaskIQ files remain rollback/reference and historical evidence",
            "`table_fill` / `all` as a Rust-owned default runtime lane",
            "PYTHON_MEMORY_REBUILD_WORKER_ENABLED",
            "broad `auto_fill_if_due` orchestration",
            "full runtime/scheduler handoff remain separate blockers",
            "runtime/scheduler handoff is now a completed source-bound readiness dependency for the runtime/scheduler lane only",
            "**not** storage/artifact handoff",
            "**not** approval/review closure",
            "**not** completed Python retirement",
        ),
    }


def audit_phase3_execution_plan(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "phase3_execution_plan_closes_table_fill_orchestration_as_python_stop_line": _has_all(
            normalized,
            "**table-fill / auto-fill orchestration owner-boundary re-evaluation** is now treated as closed",
            "memory-writeback due-case finalize is Rust-owned",
            "broader table-fill / auto-fill orchestration remains explicitly outside this slice",
            "`text-generate` transport in `candidate_write` mode",
            "`apply_fill_instructions(...)` still owns",
            "`memory_writeback_finalize_task(...)` is opt-in rollback compatibility",
            "no Rust table-fill application migration",
            "no broad Rust auto-fill orchestration migration outside memory-writeback due cases",
            "no public table-fill / auto-fill route cutover",
            "no scheduler, schema, or storage owner handoff",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "readme_indexes_table_fill_auto_fill_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_table_fill_auto_fill_owner_truth.py`",
            "`backend/app/services/table_fill.py`",
            "`backend/app/services/rag/writeback.py`",
            "`backend/tests/unit/services/test_table_fill_autofill.py`",
            "`backend/tests/unit/rag/test_writeback.py`",
            "`route-owner-manifest-v0.md`",
            "`memory-rebuild-runtime-phase-c-blockers-20260331.md`",
            "`phase5-decommission-blockers-20260329.md`",
            "`phase3-prereq-execution-plan.md`",
        ),
        "readme_keeps_table_fill_auto_fill_nonclaims_explicit": _has_all(
            normalized,
            "The table-fill / auto-fill orchestration owner-boundary truth audit is **not** broad Rust table-fill application migration outside the Rust memory-writeback due-case finalize path",
            "**not** broad Rust auto_fill_if_due orchestration migration",
            "**not** public auto-fill orchestration route cutover",
            "**not** scheduler, schema, or storage owner handoff",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(
        content,
        "## Table-fill / auto-fill orchestration owner-boundary truth audit",
    )
    normalized = _normalize(section)
    return {
        "verification_indexes_table_fill_auto_fill_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_table_fill_auto_fill_owner_truth.py --artifacts-dir .omx/artifacts/table-fill-auto-fill-owner-truth-audit",
            "backend/app/services/table_fill.py",
            "backend/app/services/rag/writeback.py",
            "backend/tests/unit/services/test_table_fill_autofill.py",
            "backend/tests/unit/rag/test_writeback.py",
            "route-owner-manifest-v0.md",
            "memory-rebuild-runtime-phase-c-blockers-20260331.md",
            "phase5-decommission-blockers-20260329.md",
            "phase3-prereq-execution-plan.md",
        ),
        "verification_keeps_table_fill_auto_fill_stop_line": _has_all(
            section,
            "does **not** prove broad Rust table-fill application migration outside the Rust memory-writeback due-case finalize path",
            "does **not** prove full/default table-fill token usage ownership or full/default auto_fill_if_due orchestration migration outside the Rust memory-writeback due-case finalize path",
            "does **not** prove public auto_fill_if_due route cutover or broad table-fill orchestration cutover",
            "does **not** prove scheduler, schema, or storage owner handoff",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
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


def table_fill_auto_fill_current_summary_gates(
    table_fill_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not table_fill_summary:
        return {
            "table_fill_auto_fill_current_ready": False,
            "rust_due_auto_fill_foundation_current_ready": False,
            "rust_text_generate_current_ready": False,
            "python_apply_owner_current_ready": False,
            "python_auto_fill_followup_current_ready": False,
            "table_fill_auto_fill_dependency_chain_ready": False,
            "table_fill_auto_fill_nonclaims_preserved": False,
        }

    rust_text_generate_ready = _evidence_ref_ready(
        table_fill_summary.get("rust_text_generate")
    )
    rust_due_auto_fill_foundation_ready = _evidence_ref_ready(
        table_fill_summary.get("rust_due_auto_fill_foundation")
    )
    python_apply_ready = _evidence_ref_ready(
        table_fill_summary.get("python_apply_owner")
    )
    python_auto_fill_ready = _evidence_ref_ready(
        table_fill_summary.get("python_auto_fill_followup")
    )

    stop_line = table_fill_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("table_fill_auto_fill_owner_truth_ready") is True
        and stop_line.get("rust_due_auto_fill_foundation_ready") is True
        and stop_line.get("route_owner_manifest_ready") is True
        and stop_line.get("memory_rebuild_phase_c_blockers_ready") is True
        and stop_line.get("phase5_blockers_ready") is True
    )

    non_claims = " ".join(table_fill_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove broad Rust table-fill application migration outside the Rust memory-writeback due-case finalize path."
        in non_claims
        and "It does not prove broad memory_rebuild table_fill/all runtime migration beyond the already Rust-owned explicit rebuild lane."
        in non_claims
        and "It does not prove full/default table-fill token usage ownership or full/default auto_fill_if_due orchestration migration outside the Rust memory-writeback due-case finalize path."
        in non_claims
        and "It does not prove public auto_fill_if_due route cutover or broad table-fill orchestration cutover."
        in non_claims
        and "It does not prove scheduler, schema, or storage owner handoff."
        in non_claims
        and "It does not prove Phase 5 decommission." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        rust_text_generate_ready
        and rust_due_auto_fill_foundation_ready
        and python_apply_ready
        and python_auto_fill_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "table_fill_auto_fill_current_ready": current_ready,
        "rust_due_auto_fill_foundation_current_ready": rust_due_auto_fill_foundation_ready,
        "rust_text_generate_current_ready": rust_text_generate_ready,
        "python_apply_owner_current_ready": python_apply_ready,
        "python_auto_fill_followup_current_ready": python_auto_fill_ready,
        "table_fill_auto_fill_dependency_chain_ready": dependency_ready,
        "table_fill_auto_fill_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    table_fill_service: str,
    writeback_service: str,
    candidate_write_rs: str,
    table_fill_test: str,
    writeback_test: str,
    route_owner_manifest: str,
    memory_rebuild_phase_c_blockers: str,
    phase5_blockers: str,
    phase3_execution_plan: str,
    backend_rust_readme: str,
    verification_evidence: str,
    table_fill_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    table_fill_checks = audit_table_fill_service(table_fill_service)
    writeback_checks = audit_writeback_service(writeback_service)
    candidate_write_checks = audit_candidate_write_foundation(candidate_write_rs)
    unit_test_checks = audit_unit_tests(table_fill_test, writeback_test)
    manifest_checks = audit_route_owner_manifest(route_owner_manifest)
    phase_c_checks = audit_memory_rebuild_phase_c_blockers(memory_rebuild_phase_c_blockers)
    phase5_checks = audit_phase5_blockers(phase5_blockers)
    phase3_checks = audit_phase3_execution_plan(phase3_execution_plan)
    readme_checks = audit_readme(backend_rust_readme)
    verification_checks = audit_verification_evidence(verification_evidence)
    table_fill_current = table_fill_auto_fill_current_summary_gates(
        table_fill_summary
    )

    stop_line = {
        "table_fill_service_ready": all(table_fill_checks.values()),
        "writeback_service_ready": all(writeback_checks.values()),
        "rust_due_auto_fill_foundation_ready": all(candidate_write_checks.values()),
        "unit_tests_ready": all(unit_test_checks.values()),
        "route_owner_manifest_ready": all(manifest_checks.values()),
        "memory_rebuild_phase_c_blockers_ready": all(phase_c_checks.values()),
        "phase5_blockers_ready": all(phase5_checks.values()),
        "phase3_execution_plan_ready": all(phase3_checks.values()),
        "backend_rust_readme_ready": all(readme_checks.values()),
        "verification_evidence_ready": all(verification_checks.values()),
    }
    stop_line["table_fill_auto_fill_owner_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "table_fill_auto_fill_owner_truth_ready" and not ok
    ]
    if stop_line["table_fill_auto_fill_owner_truth_ready"]:
        conclusion = (
            "Table-fill / auto-fill orchestration owner-boundary truth is explicit "
            "and executable across the Python table-fill trigger/apply path, the "
            "Python finalize rollback compatibility task, the Rust memory-writeback "
            "due auto-fill runtime closeout, the current unit-test truth sources, the "
            "route-owner manifest, the memory-rebuild and Phase 5 "
            "blocker records, the Phase 3 stop-line, the README index, and the "
            "verification map. The repo keeps broad table-fill application, "
            "broad auto-fill orchestration, and memory_rebuild table_fill/all runtime "
            "outside this slice while Rust owns memory-writeback due-case finalize "
            "closeout and Python finalize remains opt-in rollback compatibility."
        )
    else:
        conclusion = (
            "Table-fill / auto-fill orchestration owner-boundary truth still drifts "
            "across repo-facing artifacts: " + ", ".join(failing_checks) + "."
        )

    return {
        "files": {
            "table_fill_service": display_path(TABLE_FILL_SERVICE),
            "writeback_service": display_path(WRITEBACK_SERVICE),
            "candidate_write_rs": display_path(CANDIDATE_WRITE_RS),
            "table_fill_test": display_path(TABLE_FILL_TEST),
            "writeback_test": display_path(WRITEBACK_TEST),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "memory_rebuild_phase_c_blockers": display_path(
                MEMORY_REBUILD_PHASE_C_BLOCKERS
            ),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "phase3_execution_plan": display_path(PHASE3_EXECUTION_PLAN),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "table_fill_auto_fill_owner_current_summary": display_path(
                TABLE_FILL_AUTO_FILL_OWNER_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "table_fill_service": table_fill_checks,
            "writeback_service": writeback_checks,
            "candidate_write": candidate_write_checks,
            "unit_tests": unit_test_checks,
            "route_owner_manifest": manifest_checks,
            "memory_rebuild_phase_c_blockers": phase_c_checks,
            "phase5_blockers": phase5_checks,
            "phase3_execution_plan": phase3_checks,
            "backend_rust_readme": readme_checks,
            "verification_evidence": verification_checks,
            "table_fill_auto_fill_current": table_fill_current,
        },
        "table_fill_auto_fill_current": table_fill_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether table-fill / auto-fill orchestration owner-boundary "
            "truth stays explicit and non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        table_fill_service=_read(TABLE_FILL_SERVICE),
        writeback_service=_read(WRITEBACK_SERVICE),
        candidate_write_rs=_read(CANDIDATE_WRITE_RS),
        table_fill_test=_read(TABLE_FILL_TEST),
        writeback_test=_read(WRITEBACK_TEST),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        memory_rebuild_phase_c_blockers=_read(MEMORY_REBUILD_PHASE_C_BLOCKERS),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        phase3_execution_plan=_read(PHASE3_EXECUTION_PLAN),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        table_fill_summary=_read_json_if_exists(
            TABLE_FILL_AUTO_FILL_OWNER_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[table-fill-auto-fill-owner-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["table_fill_auto_fill_owner_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
