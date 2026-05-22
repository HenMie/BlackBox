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
            "Python-owned follow-up after Rust consumer execution.",
            "Rust-owned follow-up after Rust consumer execution.",
        ),
    )

    assert summary["stop_line"]["writeback_service_ready"] is False
    assert summary["stop_line"]["table_fill_auto_fill_owner_truth_ready"] is False


def test_route_owner_manifest_missing_python_owned_row_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| table-fill application / auto-fill orchestration | not part of post-chat memory-writeback producer / consumer primitives; remains Python-owned outside current Phase 3 allowed-domain scope |",
            "| table-fill application / auto-fill orchestration | ready for Rust |",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["table_fill_auto_fill_owner_truth_ready"] is False


def test_phase3_execution_plan_missing_python_owned_conclusion_fails_audit():
    module = _load_module()
    execution_plan = (
        REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
    ).read_text()
    summary = _summary(
        module,
        phase3_execution_plan=execution_plan.replace(
            "no Rust auto-fill orchestration migration",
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
            "does **not** prove full/default table-fill token usage ownership or full/default auto-fill orchestration migration",
            "does **not** prove owner state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["table_fill_auto_fill_owner_truth_ready"] is False
