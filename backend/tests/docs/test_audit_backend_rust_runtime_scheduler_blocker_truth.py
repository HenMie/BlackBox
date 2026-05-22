from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_runtime_scheduler_blocker_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_runtime_scheduler_blocker_truth",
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
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "memory_rebuild_phase_c_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_memory_rebuild_phase_c_truth.py"
        ).read_text(),
        "backup_creation_cron_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_backup_creation_cron_owner_truth.py"
        ).read_text(),
        "moments_diary_cron_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_moments_diary_cron_owner_truth.py"
        ).read_text(),
        "table_fill_auto_fill_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_table_fill_auto_fill_owner_truth.py"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_runtime_scheduler_blocker_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "phase5_blockers_ready": True,
        "memory_rebuild_phase_c_audit_ready": True,
        "backup_creation_cron_audit_ready": True,
        "moments_diary_cron_audit_ready": True,
        "table_fill_auto_fill_audit_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "runtime_scheduler_blocker_truth_ready": True,
    }
    assert (
        "runtime/scheduler blocker wording consistency is now explicit and executable"
        in summary["conclusion"].lower()
    )


def test_phase5_blocker_missing_top_level_runtime_scheduler_audit_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py",
            "removed_runtime_scheduler_blocker_truth.py",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is False


def test_phase5_blocker_missing_runtime_scheduler_top_level_statement_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "The job-runtime/scheduler blocker now also points back to executable\n  `scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py` consistency\n  audit only: it keeps the landed Phase C memory-runtime / internal-read\n  parity, backup creation / cron, moments/diary cron, and table-fill /\n  auto-fill blocker wording synchronized\n  across the blocker matrix, sub-audits, README, and verification map, and\n  does not by itself directly prove live runtime ownership in broker,\n  scheduler, or worker implementation files.",
            "runtime scheduler truth is tracked elsewhere.",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is False


def test_memory_rebuild_phase_c_audit_missing_scope_boundary_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_memory_rebuild_phase_c_truth.py"
    ).read_text()
    summary = _summary(
        module,
        memory_rebuild_phase_c_audit=audit.replace(
            "Full `memory_rebuild_runtime` ",
            "Later runtime ownership ",
            1,
        ),
    )

    assert summary["stop_line"]["memory_rebuild_phase_c_audit_ready"] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is False


def test_backup_creation_cron_audit_missing_scheduler_nonclaim_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_backup_creation_cron_owner_truth.py"
    ).read_text()
    summary = _summary(
        module,
        backup_creation_cron_audit=audit.replace(
            '"**not** scheduler owner transfer"',
            '"**not** scheduler detail"',
            1,
        ),
    )

    assert summary["stop_line"]["backup_creation_cron_audit_ready"] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is False


def test_backup_creation_cron_audit_missing_split_producer_boundary_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_backup_creation_cron_owner_truth.py"
    ).read_text()
    summary = _summary(
        module,
        backup_creation_cron_audit=audit.replace(
            '"exact-match public backup trigger plus candidate_write cron producer "',
            '"backup cron producer details are tracked elsewhere"',
            1,
        ),
    )

    assert summary["stop_line"]["backup_creation_cron_audit_ready"] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is False


def test_backup_creation_cron_audit_missing_lease_gate_boundary_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_backup_creation_cron_owner_truth.py"
    ).read_text()
    summary = _summary(
        module,
        backup_creation_cron_audit=audit.replace(
            '"the lease-gated dispatch helper only allows candidate dispatch after "',
            '"backup cron lease details are tracked elsewhere"',
            1,
        ),
    )

    assert summary["stop_line"]["backup_creation_cron_audit_ready"] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is False


def test_backup_creation_cron_audit_missing_python_gated_boundary_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_backup_creation_cron_owner_truth.py"
    ).read_text()
    summary = _summary(
        module,
        backup_creation_cron_audit=audit.replace(
            '"scope until a later handoff."',
            '"tracked until a later handoff."',
            1,
        ),
    )

    assert summary["stop_line"]["backup_creation_cron_audit_ready"] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is False


def test_backup_creation_cron_audit_missing_scheduler_owner_flip_guard_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_backup_creation_cron_owner_truth.py"
    ).read_text()
    summary = _summary(
        module,
        backup_creation_cron_audit=audit.replace(
            '"stop-writing control surface, the scheduler owner-flip guard requires "',
            '"scheduler owner gate tracked elsewhere"',
            1,
        ),
    )

    assert summary["stop_line"]["backup_creation_cron_audit_ready"] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is False


def test_moments_diary_cron_audit_missing_auto_generation_nonclaim_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_moments_diary_cron_owner_truth.py"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_cron_audit=audit.replace(
            '"**not** auto-post or auto-generation handoff"',
            '"**not** review status"',
            1,
        ),
    )

    assert summary["stop_line"]["moments_diary_cron_audit_ready"] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is False


def test_moments_diary_cron_audit_missing_lease_gate_boundary_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_moments_diary_cron_owner_truth.py"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_cron_audit=audit.replace(
            '"dispatch helper only allows candidate dispatch after an acquired "',
            '"dispatch gate details are tracked elsewhere"',
            1,
        ),
    )

    assert summary["stop_line"]["moments_diary_cron_audit_ready"] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is False


def test_moments_diary_cron_audit_missing_scheduler_owner_flip_guard_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_moments_diary_cron_owner_truth.py"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_cron_audit=audit.replace(
            '"scheduler lease decision; the scheduler owner-flip guard requires "',
            '"scheduler owner gate tracked elsewhere"',
            1,
        ),
    )

    assert summary["stop_line"]["moments_diary_cron_audit_ready"] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is False


def test_table_fill_auto_fill_audit_missing_nonclaim_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_table_fill_auto_fill_owner_truth.py"
    ).read_text()
    summary = _summary(
        module,
        table_fill_auto_fill_audit=audit.replace(
            '"**not** scheduler, schema, or storage owner handoff"',
            '"**not** owner handoff detail"',
            1,
        ),
    )

    assert summary["stop_line"]["table_fill_auto_fill_audit_ready"] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is False


def test_readme_missing_runtime_scheduler_blocker_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_runtime_scheduler_blocker_truth.py`",
            "`removed_runtime_scheduler_blocker_truth.py`",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is False


def test_verification_missing_runtime_scheduler_blocker_command_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "python3 scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py --artifacts-dir .omx/artifacts/runtime-scheduler-blocker-truth-audit",
            "python3 scripts/removed_runtime_scheduler_blocker_truth.py --artifacts-dir .omx/artifacts/runtime-scheduler-blocker-truth-audit",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is False


def test_verification_missing_runtime_scheduler_handoff_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove backup runtime migration to Rust",
            "does **not** prove later runtime status",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is False


def test_verification_missing_direct_live_ownership_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** directly prove live runtime ownership in broker, scheduler, or worker implementation files",
            "does **not** prove direct runtime status",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is False
