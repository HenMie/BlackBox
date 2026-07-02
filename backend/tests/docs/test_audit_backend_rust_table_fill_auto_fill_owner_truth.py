from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_table_fill_auto_fill_owner_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_table_fill_auto_fill_owner_truth",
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
        "table_fill_service": (
            REPO_ROOT / "backend/app/services/table_fill.py"
        ).read_text(),
        "writeback_service": (
            REPO_ROOT / "backend/app/services/rag/writeback.py"
        ).read_text(),
        "candidate_write_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
        ).read_text(),
        "table_fill_test": (
            REPO_ROOT / "backend/tests/unit/services/test_table_fill_autofill.py"
        ).read_text(),
        "writeback_test": (
            REPO_ROOT / "backend/tests/unit/rag/test_writeback.py"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "memory_rebuild_phase_c_blockers": (
            REPO_ROOT
            / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
        ).read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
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


def _replace_last(text: str, old: str, new: str) -> str:
    head, sep, tail = text.rpartition(old)
    assert sep, f"expected to find target snippet: {old!r}"
    return head + new + tail


def test_repo_table_fill_auto_fill_owner_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "table_fill_service_ready": True,
        "writeback_service_ready": True,
        "rust_due_auto_fill_foundation_ready": True,
        "unit_tests_ready": True,
        "route_owner_manifest_ready": True,
        "memory_rebuild_phase_c_blockers_ready": True,
        "phase5_blockers_ready": True,
        "phase3_execution_plan_ready": True,
        "backend_rust_readme_ready": True,
        "verification_evidence_ready": True,
        "table_fill_auto_fill_owner_truth_ready": True,
    }
    assert (
        "table-fill / auto-fill orchestration owner-boundary truth is explicit and executable"
        in summary["conclusion"].lower()
    )
    assert summary["table_fill_auto_fill_current"] == {
        "table_fill_auto_fill_current_ready": False,
        "rust_due_auto_fill_foundation_current_ready": False,
        "rust_text_generate_current_ready": False,
        "python_apply_owner_current_ready": False,
        "python_auto_fill_followup_current_ready": False,
        "table_fill_auto_fill_dependency_chain_ready": False,
        "table_fill_auto_fill_nonclaims_preserved": False,
    }


def _table_fill_summary(
    *,
    rust_text_generate: dict | None = None,
    python_apply_owner: dict | None = None,
    python_auto_fill_followup: dict | None = None,
    rust_due_auto_fill_foundation: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    evidence = {
        "ready": True,
        "evidence_ref": "table-fill-auto-fill/evidence.json",
    }
    return {
        "rust_text_generate": rust_text_generate or dict(evidence),
        "rust_due_auto_fill_foundation": rust_due_auto_fill_foundation or dict(evidence),
        "python_apply_owner": python_apply_owner or dict(evidence),
        "python_auto_fill_followup": python_auto_fill_followup or dict(evidence),
        "stop_line": stop_line
        or {
            "table_fill_auto_fill_owner_truth_ready": True,
            "rust_due_auto_fill_foundation_ready": True,
            "route_owner_manifest_ready": True,
            "memory_rebuild_phase_c_blockers_ready": True,
            "phase5_blockers_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove broad Rust table-fill application migration outside the Rust memory-writeback due-case finalize path.",
            "It does not prove broad memory_rebuild table_fill/all runtime migration beyond the already Rust-owned explicit rebuild lane.",
            "It does not prove full/default table-fill token usage ownership or full/default auto_fill_if_due orchestration migration outside the Rust memory-writeback due-case finalize path.",
            "It does not prove public auto_fill_if_due route cutover or broad table-fill orchestration cutover.",
            "It does not prove scheduler, schema, or storage owner handoff.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement.",
        ],
    }


def test_table_fill_summary_can_satisfy_text_generate_boundary_only():
    module = _load_module()
    summary = _summary(
        module,
        table_fill_summary=_table_fill_summary(),
    )

    assert summary["table_fill_auto_fill_current"] == {
        "table_fill_auto_fill_current_ready": True,
        "rust_due_auto_fill_foundation_current_ready": True,
        "rust_text_generate_current_ready": True,
        "python_apply_owner_current_ready": True,
        "python_auto_fill_followup_current_ready": True,
        "table_fill_auto_fill_dependency_chain_ready": True,
        "table_fill_auto_fill_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["table_fill_auto_fill_owner_truth_ready"] is True


def test_table_fill_summary_rejects_missing_text_generate_evidence():
    module = _load_module()
    summary = _summary(
        module,
        table_fill_summary=_table_fill_summary(
            rust_text_generate={
                "ready": True,
                "evidence_ref": "",
            },
        ),
    )

    assert summary["table_fill_auto_fill_current"][
        "rust_text_generate_current_ready"
    ] is False
    assert summary["table_fill_auto_fill_current"][
        "table_fill_auto_fill_current_ready"
    ] is False


def test_table_fill_summary_rejects_missing_phase5_dependency():
    module = _load_module()
    summary = _summary(
        module,
        table_fill_summary=_table_fill_summary(
            stop_line={
                "table_fill_auto_fill_owner_truth_ready": True,
                "rust_due_auto_fill_foundation_ready": True,
                "route_owner_manifest_ready": True,
                "memory_rebuild_phase_c_blockers_ready": True,
                "phase5_blockers_ready": False,
            },
        ),
    )

    assert summary["table_fill_auto_fill_current"][
        "table_fill_auto_fill_dependency_chain_ready"
    ] is False
    assert summary["table_fill_auto_fill_current"][
        "table_fill_auto_fill_current_ready"
    ] is False


def test_table_fill_summary_rejects_auto_fill_migration_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        table_fill_summary=_table_fill_summary(
            non_claims=["Full auto-fill orchestration migration is complete."],
        ),
    )

    assert summary["table_fill_auto_fill_current"][
        "table_fill_auto_fill_nonclaims_preserved"
    ] is False
    assert summary["table_fill_auto_fill_current"][
        "table_fill_auto_fill_current_ready"
    ] is False


def test_table_fill_service_missing_apply_call_in_fails_audit():
    module = _load_module()
    table_fill_service = (
        REPO_ROOT / "backend/app/services/table_fill.py"
    ).read_text()
    summary = _summary(
        module,
        table_fill_service=table_fill_service.replace(
            "apply_result = await apply_fill_instructions(",
            "apply_result = None  # drift",
            1,
        ),
    )

    assert summary["stop_line"]["table_fill_service_ready"] is False
    assert summary["stop_line"]["table_fill_auto_fill_owner_truth_ready"] is False


def test_writeback_service_missing_python_auto_fill_followup_fails_audit():
    module = _load_module()
    writeback_service = (
        REPO_ROOT / "backend/app/services/rag/writeback.py"
    ).read_text()
    summary = _summary(
        module,
        writeback_service=_replace_last(
            writeback_service,
            "Opt-in rollback compatibility after Rust consumer execution.",
            "Default production follow-up after Rust consumer execution.",
        ),
    )

    assert summary["stop_line"]["writeback_service_ready"] is False
    assert summary["stop_line"]["table_fill_auto_fill_owner_truth_ready"] is False


def test_candidate_write_missing_due_auto_fill_foundation_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "pub async fn execute_memory_writeback_due_auto_fill_foundation(",
            "pub async fn execute_memory_writeback_due_auto_fill_removed(",
            1,
        ),
    )

    assert summary["stop_line"]["rust_due_auto_fill_foundation_ready"] is False
    assert summary["stop_line"]["table_fill_auto_fill_owner_truth_ready"] is False


def test_route_owner_manifest_missing_python_owned_row_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| table-fill application / auto-fill orchestration | Rust owns public table-fill generate/apply, explicit `memory_rebuild table_fill/all` rebuild lanes, and the memory-writeback due-case finalize path; broad `auto_fill_if_due` orchestration and scheduler/storage handoff remain outside current scope |",
            "| table-fill application / auto-fill orchestration | ready for Rust |",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["table_fill_auto_fill_owner_truth_ready"] is False


def test_phase5_blockers_missing_source_bound_runtime_readiness_fails_audit():
    module = _load_module()
    phase5_blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=phase5_blockers.replace(
            "Runtime/scheduler handoff no longer blocks Phase 5 readiness",
            "Runtime/scheduler handoff is still pending",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["table_fill_auto_fill_owner_truth_ready"] is False


def test_phase5_blockers_missing_auto_fill_orchestration_stop_line_fails_audit():
    module = _load_module()
    phase5_blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=phase5_blockers.replace(
            "broad `auto_fill_if_due` orchestration",
            "full auto_fill_if_due orchestration is Rust-owned",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["table_fill_auto_fill_owner_truth_ready"] is False


def test_phase3_execution_plan_missing_python_owned_conclusion_fails_audit():
    module = _load_module()
    execution_plan = (
        REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
    ).read_text()
    summary = _summary(
        module,
        phase3_execution_plan=execution_plan.replace(
            "no broad Rust auto-fill orchestration migration outside memory-writeback due cases",
            "Rust auto-fill orchestration migrated",
            1,
        ),
    )

    assert summary["stop_line"]["phase3_execution_plan_ready"] is False
    assert summary["stop_line"]["table_fill_auto_fill_owner_truth_ready"] is False


def test_readme_missing_table_fill_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_table_fill_auto_fill_owner_truth.py`",
            "`removed_table_fill_truth.py`",
        ),
    )

    assert summary["stop_line"]["backend_rust_readme_ready"] is False
    assert summary["stop_line"]["table_fill_auto_fill_owner_truth_ready"] is False


def test_verification_missing_storage_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=_replace_last(
            verification,
            "does **not** prove full/default table-fill token usage ownership or full/default auto_fill_if_due orchestration migration outside the Rust memory-writeback due-case finalize path",
            "does **not** prove owner state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["table_fill_auto_fill_owner_truth_ready"] is False
