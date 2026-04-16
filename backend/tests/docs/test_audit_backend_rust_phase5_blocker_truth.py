from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_phase5_blocker_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase5_blocker_truth",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_repo_phase5_blocker_truth_audit_is_ready():
    module = _load_module()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"] == {
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "phase5_blocker_truth_ready": True,
    }
    assert "phase 5 blocker truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()


def test_phase5_blocker_missing_phase_a_audit_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_phase_a_signoff_scaffolds.py",
            "removed_phase_a_audit.py",
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_broad_public_api_audit_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_broad_public_api_blocker_truth.py",
            "removed_broad_public_api_blocker_truth.py",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_auth_retirement_blocker_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_auth_retirement_blocker_truth.py",
            "removed_auth_retirement_blocker_truth.py",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_python_retirement_blocker_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_python_retirement_blocker_truth.py",
            "removed_python_retirement_blocker_truth.py",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_gate_b5_audit_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_gate_b5_release_proof.py",
            "removed_gate_b5_audit.py",
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_auth_retirement_top_level_statement_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "The auth retirement blocker now also points back to executable",
            "The auth retirement blocker status is tracked elsewhere",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_runtime_blocker_audit_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_backup_creation_cron_owner_truth.py",
            "removed_backup_creation_cron_owner_truth.py",
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False

def test_phase5_blocker_missing_top_level_runtime_scheduler_blocker_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py",
            "removed_runtime_scheduler_blocker_truth.py",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_storage_blocker_audit_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_storage_artifact_blocker_truth.py",
            "removed_storage_artifact_blocker_truth.py",
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_route_owner_readiness_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py",
            "removed_route_owner_artifact_readiness_truth.py",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_approval_review_blocker_audit_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_approval_review_blocker_truth.py",
            "removed_approval_review_blocker_truth.py",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_route_owner_pending_verdict_statement_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "approval-ready with external verdict pending only",
            "approval-ready with later review handling",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_cleanup_handoff_feasibility_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_cleanup_handoff_feasibility_truth.py",
            "removed_cleanup_handoff_feasibility_truth.py",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_phase_e_storage_gap_truth_statement_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "remaining-flow planning truth",
            "remaining-flow prep truth",
            2,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_completion_readiness_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_phase5_completion_readiness_truth.py",
            "removed_phase5_completion_readiness_truth.py",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_completion_truthful_no_statement_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "blocker truth only: no",
            "tracked elsewhere",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_followup_audit_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_backup_restore_followup_truth.py",
            "removed_backup_restore_followup_truth.py",
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_backup_public_helper_audit_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_backup_public_helper_truth.py",
            "removed_backup_public_helper_truth.py",
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_backup_public_read_review_evidence_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_backup_public_read_review_evidence.py",
            "removed_backup_public_read_review_evidence.py",
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_storage_approval_pending_truth_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "approval-ready plus approver-pending",
            "handled elsewhere",
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_repair_followup_truth_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            ".omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/",
            ".omx/artifacts/removed-live-repair-attempt/",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_fresh_refresh_truth_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            ".omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/",
            ".omx/artifacts/removed-cleanup-refresh/",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_storage_visibility_truth_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "That same refresh also records the current Python storage-visible services\n  `blackbox-rust-drill-blackbox-api-1`,\n  `blackbox-rust-drill-blackbox-worker-1`, and\n  `blackbox-rust-drill-blackbox-scheduler-1` still bind-mounting\n  `/app/backend/storage`, while the current Rust services\n  `blackbox-rust-drill-blackbox-rust-api-1`,\n  `blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1`, and\n  `blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1` have no\n  `/app/backend/storage` bind mount in `docker inspect`.\n",
            "",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_runtime_decomposition_truth_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "In Phase 5 closeout wording, that same runtime/scheduler blocker now also\n  points back to executable vectors-only memory-rebuild, backup creation /\n  cron, moments/diary cron, and table-fill / auto-fill owner-boundary audits\n  instead of a single prose-only runtime blocker summary.",
            "job runtime details summarized elsewhere.",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_top_level_runtime_scheduler_truth_statement_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "The job-runtime/scheduler blocker now also points back to executable\n"
            "  `scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py` consistency\n"
            "  audit only: it keeps the landed Phase C memory-runtime / internal-read\n"
            "  parity, backup creation / cron, moments/diary cron, and table-fill /\n"
            "  auto-fill blocker wording synchronized\n"
            "  across the blocker matrix, sub-audits, README, and verification map, and\n"
            "  does not by itself directly prove live runtime ownership in broker,\n"
            "  scheduler, or worker implementation files.",
            "runtime scheduler truth is tracked elsewhere.",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_readme_missing_runtime_blocker_audit_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_table_fill_auto_fill_owner_truth.py`",
            "`removed_table_fill_auto_fill_owner_truth.py`",
            2,
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False

def test_readme_missing_top_level_runtime_scheduler_blocker_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_runtime_scheduler_blocker_truth.py`",
            "`removed_runtime_scheduler_blocker_truth.py`",
            1,
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_readme_missing_broad_public_api_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_broad_public_api_blocker_truth.py`",
            "`removed_broad_public_api_blocker_truth.py`",
            1,
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_readme_missing_auth_retirement_blocker_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_auth_retirement_blocker_truth.py`",
            "`removed_auth_retirement_blocker_truth.py`",
            1,
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_readme_missing_auth_retirement_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "The auth-retirement blocker truth audit is **not** broad public `/api`",
            "The auth-retirement blocker truth audit is **not** route expansion",
            1,
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_readme_missing_python_retirement_blocker_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_python_retirement_blocker_truth.py`",
            "`removed_python_retirement_blocker_truth.py`",
            1,
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_readme_missing_python_retirement_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "The Python-retirement blocker truth audit is **not** broad public `/api`",
            "The Python-retirement blocker truth audit is **not** route expansion",
            1,
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_verification_missing_runtime_blocker_command_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "audit_backend_rust_moments_diary_cron_owner_truth.py",
            "removed_moments_diary_cron_owner_truth.py",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False

def test_verification_missing_top_level_runtime_scheduler_command_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "audit_backend_rust_runtime_scheduler_blocker_truth.py",
            "removed_runtime_scheduler_blocker_truth.py",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_verification_missing_broad_public_api_truth_command_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "audit_backend_rust_broad_public_api_blocker_truth.py",
            "removed_broad_public_api_blocker_truth.py",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_verification_missing_auth_retirement_blocker_truth_command_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "`audit_backend_rust_broad_public_api_blocker_truth.py`,\n`audit_backend_rust_auth_retirement_blocker_truth.py`,\n`audit_backend_rust_auth_review_evidence.py`,",
            "`audit_backend_rust_broad_public_api_blocker_truth.py`,\n`removed_auth_retirement_blocker_truth.py`,\n`audit_backend_rust_auth_review_evidence.py`,",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_verification_missing_python_retirement_blocker_truth_command_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "audit_backend_rust_python_retirement_blocker_truth.py",
            "removed_python_retirement_blocker_truth.py",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_phase5_blocker_missing_post_handoff_rollback_boundary_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=blockers.replace(
            "same-stack Python cleanup probe as present-state operational context only,",
            "same-stack cleanup context,",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False




def test_readme_missing_phase5_truth_audit_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_phase5_blocker_truth.py`",
            "`removed_phase5_blocker_truth.py`",
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_readme_missing_phase5_repaired_cleanup_context_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "same-stack repaired cleanup live boot/repair operational\n   context",
            "later runtime context",
        ).replace(
            "same-stack repaired cleanup live\n   boot/repair operational context",
            "later runtime context",
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_readme_missing_phase5_fresh_refresh_context_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    target = (
        "21. `audit_backend_rust_phase5_blocker_truth.py` now audits the top-level\n"
        "   `phase5-decommission-blockers-20260329.md` matrix against the executable\n"
        "   auth review, auth-retirement blocker, Phase A sign-off,\n"
        "   `audit_backend_rust_storage_artifact_blocker_truth.py` storage/artifact\n"
        "   blocker decomposition, and\n"
        "   `audit_backend_rust_gate_b5_release_proof.py` Gate B.5 release-proof guards,\n"
        "   including the same-stack repaired cleanup live boot/repair operational\n"
        "   context plus the fresh healthy-at-probe refresh and the current\n"
        "   Python-vs-Rust storage visibility split that still sit beneath the\n"
        "   storage/artifact blocker chain as operational context only rather than\n"
        "   handoff proof, so Phase 5 blocker summaries cannot collapse back into vague\n"
        "   pending prose."
    )

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            target,
            target.replace(
                "fresh healthy-at-probe refresh",
                "later runtime detail",
                1,
            ),
            1,
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_readme_missing_phase5_storage_visibility_context_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    target = (
        "21. `audit_backend_rust_phase5_blocker_truth.py` now audits the top-level\n"
        "   `phase5-decommission-blockers-20260329.md` matrix against the executable\n"
        "   auth review, auth-retirement blocker, Phase A sign-off,\n"
        "   `audit_backend_rust_storage_artifact_blocker_truth.py` storage/artifact\n"
        "   blocker decomposition, and\n"
        "   `audit_backend_rust_gate_b5_release_proof.py` Gate B.5 release-proof guards,\n"
        "   including the same-stack repaired cleanup live boot/repair operational\n"
        "   context plus the fresh healthy-at-probe refresh and the current\n"
        "   Python-vs-Rust storage visibility split that still sit beneath the\n"
        "   storage/artifact blocker chain as operational context only rather than\n"
        "   handoff proof, so Phase 5 blocker summaries cannot collapse back into vague\n"
        "   pending prose."
    )

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            target,
            target.replace(
                "Python-vs-Rust storage visibility split",
                "storage visibility detail removed",
                1,
            ),
            1,
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_readme_missing_storage_blocker_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "The storage/artifact blocker truth audit is **not** storage/artifact",
            "The storage blocker audit is not artifact",
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_verification_evidence_missing_no_decommission_stop_line_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "does **not** prove Phase 5 decommission",
            "does **not** prove backend completion",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_verification_missing_phase5_storage_visibility_context_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    section_start = verification.index("## Phase 5 blocker truth audit")
    section_end = verification.index("## Runtime/scheduler blocker truth audit")
    section = verification[section_start:section_end]

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            verification[:section_start]
            + section.replace(
                "healthy-at-probe refresh plus the current Python-vs-Rust storage visibility\n"
                "split explicit as operational context only beneath the storage/artifact blocker\n"
                "chain, while also keeping export-first candidate-selection and live-writer-feasibility\n"
                "truth explicit beneath that same storage/artifact blocker chain, and while keeping the\n"
                "job-runtime/scheduler blocker decomposition explicit across the\n"
                "vectors-only memory rebuild lane plus the still-Python backup cron,\n"
                "moments/diary cron, and table-fill / auto-fill follow-up lanes.",
                "healthy-at-probe refresh plus later runtime context beneath the storage/artifact blocker chain.",
                1,
            )
            + verification[section_end:]
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_verification_evidence_missing_storage_handoff_nonclaim_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove storage state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_verification_evidence_missing_phase5_repaired_cleanup_context_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "same-stack\nrepaired cleanup live boot/repair operational context",
            "later runtime context",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_readme_missing_approval_review_blocker_audit_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_approval_review_blocker_truth.py`",
            "`removed_approval_review_blocker_truth.py`",
            1,
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False


def test_verification_missing_approval_review_blocker_truth_command_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()

    summary = module.build_summary(
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "`audit_backend_rust_approval_review_blocker_truth.py`,\n`audit_backend_rust_phase_a_signoff_scaffolds.py`,",
            "`removed_approval_review_blocker_truth.py`,\n`audit_backend_rust_phase_a_signoff_scaffolds.py`,",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase5_blocker_truth_ready"] is False
