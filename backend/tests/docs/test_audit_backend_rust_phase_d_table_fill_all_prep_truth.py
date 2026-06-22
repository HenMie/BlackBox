from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_phase_d_table_fill_all_prep_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase_d_table_fill_all_prep_truth",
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
        "prep_doc": (
            REPO_ROOT
            / "docs/backend-rust/phase-d-memory-rebuild-table-fill-all-prep-20260411.md"
        ).read_text(),
        "phase_c_blockers": (
            REPO_ROOT
            / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
        ).read_text(),
        "phase_d_plan": module._read(module.PHASE_D_PLAN),
        "memory_router": (REPO_ROOT / "backend/app/routers/memory.py").read_text(),
        "memory_rebuild_service": (
            REPO_ROOT / "backend/app/services/memory_rebuild.py"
        ).read_text(),
        "table_fill_service": (
            REPO_ROOT / "backend/app/services/table_fill.py"
        ).read_text(),
        "writeback_service": (
            REPO_ROOT / "backend/app/services/rag/writeback.py"
        ).read_text(),
        "async_job_active_contracts": (
            REPO_ROOT / "rust/crates/api-shell/src/async_job_memory_rebuild_active.rs"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_phase_d_table_fill_all_prep_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "prep_doc_ready": True,
        "phase_c_blockers_ready": True,
        "phase_d_plan_ready": True,
        "memory_router_ready": True,
        "memory_rebuild_service_ready": True,
        "table_fill_service_ready": True,
        "writeback_service_ready": True,
        "async_job_active_contracts_ready": True,
        "phase_d_table_fill_all_prep_truth_ready": True,
    }
    assert "phase d table_fill/all truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert summary["phase_d_table_fill_all_current"] == {
        "phase_d_table_fill_all_current_ready": False,
        "table_fill_runtime_design_evidence_ready": False,
        "table_mutation_audit_evidence_ready": False,
        "all_dependency_evidence_ready": False,
        "queue_shutdown_rollback_evidence_ready": False,
        "table_fill_all_dependency_chain_ready": False,
        "table_fill_all_nonclaims_preserved": False,
    }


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
            "table_fill_all_runtime_handoff_ready": True,
            "broad_public_memory_cutover_ready": False,
            "python_retirement_ready": False,
        },
        "non_claims": non_claims
        or [
            "not broad public `/api/v1/memory` cutover",
            "not auto_fill_if_due broad orchestration",
            "not runtime/scheduler handoff",
            "not storage/artifact handoff",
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
    assert summary["stop_line"]["phase_d_table_fill_all_prep_truth_ready"] is True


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
    assert summary["stop_line"]["phase_d_table_fill_all_prep_truth_ready"] is True


def test_table_fill_summary_rejects_runtime_handoff_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        table_fill_summary=_table_fill_summary(
            stop_line={
                "phase_d_table_fill_all_prep_truth_ready": True,
                "memory_rebuild_phase_c_truth_ready": True,
                "runtime_scheduler_handoff_ready": False,
                "table_fill_all_runtime_handoff_ready": False,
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
    assert summary["stop_line"]["phase_d_table_fill_all_prep_truth_ready"] is True


def test_table_fill_summary_rejects_current_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        table_fill_summary=_table_fill_summary(
            non_claims=[
                "not broad public `/api/v1/memory` cutover",
                "auto_fill_if_due broad orchestration complete",
                "not runtime/scheduler handoff",
                "not storage/artifact handoff",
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
    assert summary["stop_line"]["phase_d_table_fill_all_prep_truth_ready"] is True


def test_prep_doc_missing_missing_primitives_fails_audit():
    module = _load_module()
    doc = (
        REPO_ROOT
        / "docs/backend-rust/phase-d-memory-rebuild-table-fill-all-prep-20260411.md"
    ).read_text()
    summary = _summary(
        module,
        prep_doc=doc.replace(
            "Rust table mutation + audit engine",
            "Later mutation review",
            1,
        ),
    )

    assert summary["stop_line"]["prep_doc_ready"] is False
    assert summary["stop_line"]["phase_d_table_fill_all_prep_truth_ready"] is False


def test_phase_d_plan_missing_token_usage_gap_fails_audit():
    module = _load_module()
    plan = module._read(module.PHASE_D_PLAN)
    summary = _summary(
        module,
        phase_d_plan=plan.replace(
            "token usage attribution 在 Rust 中对齐",
            "token usage can be revisited later",
            1,
        ),
    )

    assert summary["stop_line"]["phase_d_plan_ready"] is False
    assert summary["stop_line"]["phase_d_table_fill_all_prep_truth_ready"] is False


def test_memory_router_missing_python_enqueue_path_fails_audit():
    module = _load_module()
    router = (REPO_ROOT / "backend/app/routers/memory.py").read_text()
    summary = _summary(
        module,
        memory_router=router.replace(
            "await memory_rebuild_task.kiq(",
            "await later_runtime.enqueue(",
            1,
        ),
    )

    assert summary["stop_line"]["memory_router_ready"] is False
    assert summary["stop_line"]["phase_d_table_fill_all_prep_truth_ready"] is False


def test_table_fill_service_missing_python_mutation_audit_boundary_fails_audit():
    module = _load_module()
    service = (REPO_ROOT / "backend/app/services/table_fill.py").read_text()
    summary = _summary(
        module,
        table_fill_service=service.replace(
            "record = await create_record(",
            "record = await skipped_create(",
            1,
        ),
    )

    assert summary["stop_line"]["table_fill_service_ready"] is False
    assert summary["stop_line"]["phase_d_table_fill_all_prep_truth_ready"] is False


def test_writeback_missing_python_finalize_boundary_fails_audit():
    module = _load_module()
    writeback = (REPO_ROOT / "backend/app/services/rag/writeback.py").read_text()
    summary = _summary(
        module,
        writeback_service=writeback.replace(
            "Opt-in rollback compatibility after Rust consumer execution.",
            "Default production follow-up after Rust consumer execution.",
            1,
        ),
    )

    assert summary["stop_line"]["writeback_service_ready"] is False
    assert summary["stop_line"]["phase_d_table_fill_all_prep_truth_ready"] is False


def test_async_job_contracts_missing_all_mode_fails_audit():
    module = _load_module()
    contracts = (
        REPO_ROOT / "rust/crates/api-shell/src/async_job_memory_rebuild_active.rs"
    ).read_text()
    summary = _summary(
        module,
        async_job_active_contracts=contracts.replace(
            'mode: "all".to_string()',
            'mode: "vectors".to_string()',
            1,
        ),
    )

    assert summary["stop_line"]["async_job_active_contracts_ready"] is False
    assert summary["stop_line"]["phase_d_table_fill_all_prep_truth_ready"] is False
