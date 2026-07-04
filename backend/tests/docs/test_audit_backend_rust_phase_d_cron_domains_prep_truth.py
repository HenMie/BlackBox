from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_phase_d_cron_domains_prep_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase_d_cron_domains_prep_truth",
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
        "taskiq_scheduler": (REPO_ROOT / "backend/app/taskiq_scheduler.py").read_text(),
        "backup_service": (REPO_ROOT / "backend/app/services/backup.py").read_text(),
        "moments_service": (REPO_ROOT / "backend/app/services/moments.py").read_text(),
        "diary_service": (REPO_ROOT / "backend/app/services/diary.py").read_text(),
        "candidate_write_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
        ).read_text(),
        "backup_cron_schedule": (
            REPO_ROOT / "rust/crates/api-shell/src/backup_cron_schedule.rs"
        ).read_text(),
        "moments_diary_cron_schedule": (
            REPO_ROOT / "rust/crates/api-shell/src/moments_diary_cron_schedule.rs"
        ).read_text(),
        "scheduler_domains_rs": (
            REPO_ROOT / "rust/crates/api-shell/src/scheduler_domains.rs"
        ).read_text(),
        "main_rs": (REPO_ROOT / "rust/crates/api-shell/src/main.rs").read_text(),
        "job_semantics_adr": (
            REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
        ).read_text(),
        "phase_d_prep_doc": (
            REPO_ROOT / "docs/backend-rust/phase-d-cron-domains-prep-20260412.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_phase_d_cron_domains_prep_truth_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["candidate_ordering"] == [
        "moments_cron_uniqueness_bundle",
        "backup_cron_uniqueness_bundle",
        "diary_cron_uniqueness_bundle",
        "full_scheduler_handoff_after_adr_review",
    ]
    assert summary["landed_anchor"] == "python_taskiq_scheduler_plus_python_cron_lanes"
    assert summary["stop_line"] == {
        "sources_ready": True,
        "doc_ready": True,
        "phase_d_cron_domains_prep_truth_ready": True,
    }
    conclusion = summary["conclusion"].lower()
    assert "backup cron now has a candidate_write-only rust scheduler-once lease prep lane" in conclusion
    assert "moments/diary now have candidate_write-only rust scheduler preview lease prep lanes" in conclusion
    assert summary["phase_d_cron_domains_current"] == {
        "phase_d_cron_domains_current_ready": False,
        "moments_uniqueness_evidence_ready": False,
        "diary_uniqueness_evidence_ready": False,
        "backup_uniqueness_evidence_ready": False,
        "scheduler_boundary_evidence_ready": False,
        "cron_dependency_chain_ready": False,
        "cron_nonclaims_preserved": False,
    }


def _cron_summary(
    *,
    moments_uniqueness_evidence: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "moments_uniqueness_evidence": moments_uniqueness_evidence
        or {
            "ready": True,
            "evidence_ref": "phase-d-cron/moments-uniqueness.json",
        },
        "diary_uniqueness_evidence": {
            "ready": True,
            "evidence_ref": "phase-d-cron/diary-uniqueness.json",
        },
        "backup_uniqueness_evidence": {
            "ready": True,
            "evidence_ref": "phase-d-cron/backup-uniqueness.json",
        },
        "scheduler_boundary_evidence": {
            "ready": True,
            "evidence_ref": "phase-d-cron/scheduler-boundary.json",
        },
        "stop_line": stop_line
        or {
            "phase_d_cron_domains_prep_truth_ready": True,
            "runtime_scheduler_handoff_ready": False,
            "python_scheduler_shutdown_ready": False,
            "python_retirement_ready": False,
        },
        "non_claims": non_claims
        or [
            "not cron runtime ownership handoff",
            "not scheduler ownership handoff",
            "not Phase 5 decommission",
            "not Python retirement",
        ],
    }


def test_cron_summary_can_satisfy_current_evidence_only():
    module = _load_module()
    summary = _summary(module, cron_summary=_cron_summary())

    assert summary["phase_d_cron_domains_current"] == {
        "phase_d_cron_domains_current_ready": True,
        "moments_uniqueness_evidence_ready": True,
        "diary_uniqueness_evidence_ready": True,
        "backup_uniqueness_evidence_ready": True,
        "scheduler_boundary_evidence_ready": True,
        "cron_dependency_chain_ready": True,
        "cron_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["phase_d_cron_domains_prep_truth_ready"] is True


def test_cron_summary_rejects_missing_moments_uniqueness_evidence():
    module = _load_module()
    summary = _summary(
        module,
        cron_summary=_cron_summary(
            moments_uniqueness_evidence={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["phase_d_cron_domains_current"][
        "moments_uniqueness_evidence_ready"
    ] is False
    assert summary["phase_d_cron_domains_current"][
        "phase_d_cron_domains_current_ready"
    ] is False
    assert summary["stop_line"]["phase_d_cron_domains_prep_truth_ready"] is True


def test_cron_summary_rejects_scheduler_handoff_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        cron_summary=_cron_summary(
            stop_line={
                "phase_d_cron_domains_prep_truth_ready": True,
                "runtime_scheduler_handoff_ready": True,
                "python_scheduler_shutdown_ready": False,
                "python_retirement_ready": False,
            },
        ),
    )

    assert summary["phase_d_cron_domains_current"][
        "cron_dependency_chain_ready"
    ] is False
    assert summary["phase_d_cron_domains_current"][
        "phase_d_cron_domains_current_ready"
    ] is False
    assert summary["stop_line"]["phase_d_cron_domains_prep_truth_ready"] is True


def test_cron_summary_rejects_current_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        cron_summary=_cron_summary(
            non_claims=[
                "cron runtime ownership handoff complete",
                "not scheduler ownership handoff",
                "not Phase 5 decommission",
                "not Python retirement",
            ],
        ),
    )

    assert summary["phase_d_cron_domains_current"][
        "cron_nonclaims_preserved"
    ] is False
    assert summary["phase_d_cron_domains_current"][
        "phase_d_cron_domains_current_ready"
    ] is False
    assert summary["stop_line"]["phase_d_cron_domains_prep_truth_ready"] is True


def test_moments_missing_minute_lock_fails_audit():
    module = _load_module()
    moments = (REPO_ROOT / "backend/app/services/moments.py").read_text()
    summary = _summary(
        module,
        moments_service=moments.replace(
            "if not await _acquire_minute_publish_lock(user.id, char.id, local_now):",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_d_cron_domains_prep_truth_ready"] is False


def test_job_semantics_adr_missing_uniqueness_bundle_gate_fails_audit():
    module = _load_module()
    adr = (REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md").read_text()
    summary = _summary(
        module,
        job_semantics_adr=adr.replace(
            "name the lease/lock owner, observation command, and rollback behavior.",
            "name the future scheduler later.",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_d_cron_domains_prep_truth_ready"] is False


def test_backup_cron_scheduler_once_missing_role_fails_audit():
    module = _load_module()
    candidate_write = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "backup-cron-scheduler-once",
            "backup-cron-scheduler-production",
        ),
    )

    assert summary["source_checks"][
        "rust_backup_scheduler_once_declares_candidate_write_lease_gated_prep"
    ] is False
    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_d_cron_domains_prep_truth_ready"] is False


def test_backup_cron_scheduler_once_missing_lease_dispatch_gate_fails_audit():
    module = _load_module()
    schedule = (
        REPO_ROOT / "rust/crates/api-shell/src/backup_cron_schedule.rs"
    ).read_text()
    summary = _summary(
        module,
        backup_cron_schedule=schedule.replace(
            "pub fn build_backup_cron_lease_gated_dispatch_plan(",
            "pub fn removed_backup_cron_lease_gated_dispatch_plan(",
            1,
        ),
    )

    assert summary["source_checks"][
        "rust_backup_scheduler_once_declares_candidate_write_lease_gated_prep"
    ] is False
    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_d_cron_domains_prep_truth_ready"] is False


def test_backup_cron_scheduler_once_missing_central_domain_fails_audit():
    module = _load_module()
    scheduler_domains = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_domains.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_domains_rs=scheduler_domains.replace(
            'pub const BACKUP_CRON_SCHEDULER_DOMAIN: &str = "backup_cron";',
            'pub const BACKUP_CRON_SCHEDULER_DOMAIN: &str = "backup_cron_later";',
            1,
        ),
    )

    assert summary["source_checks"][
        "rust_backup_scheduler_once_declares_candidate_write_lease_gated_prep"
    ] is False
    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_d_cron_domains_prep_truth_ready"] is False


def test_moments_diary_scheduler_preview_missing_role_fails_audit():
    module = _load_module()
    candidate_write = (REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs").read_text()
    summary = _summary(
        module,
        candidate_write_rs=candidate_write.replace(
            "moments-diary-cron-scheduler-preview",
            "moments-diary-cron-scheduler-production",
        ),
    )

    assert summary["source_checks"][
        "rust_moments_diary_scheduler_preview_declares_candidate_write_lease_gated_prep"
    ] is False
    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_d_cron_domains_prep_truth_ready"] is False


def test_moments_diary_scheduler_preview_missing_lease_dispatch_gate_fails_audit():
    module = _load_module()
    schedule = (
        REPO_ROOT / "rust/crates/api-shell/src/moments_diary_cron_schedule.rs"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_cron_schedule=schedule.replace(
            "pub fn build_moments_diary_cron_lease_gated_dispatch_plan(",
            "pub fn removed_moments_diary_cron_lease_gated_dispatch_plan(",
            1,
        ),
    )

    assert summary["source_checks"][
        "rust_moments_diary_scheduler_preview_declares_candidate_write_lease_gated_prep"
    ] is False
    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_d_cron_domains_prep_truth_ready"] is False


def test_moments_diary_scheduler_preview_missing_central_domain_fails_audit():
    module = _load_module()
    scheduler_domains = (
        REPO_ROOT / "rust/crates/api-shell/src/scheduler_domains.rs"
    ).read_text()
    summary = _summary(
        module,
        scheduler_domains_rs=scheduler_domains.replace(
            'pub const MOMENTS_CRON_SCHEDULER_DOMAIN: &str = "moments_cron";',
            'pub const MOMENTS_CRON_SCHEDULER_DOMAIN: &str = "moments_cron_later";',
            1,
        ),
    )

    assert summary["source_checks"][
        "rust_moments_diary_scheduler_preview_declares_candidate_write_lease_gated_prep"
    ] is False
    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["phase_d_cron_domains_prep_truth_ready"] is False


def test_doc_missing_candidate_ordering_fails_audit():
    module = _load_module()
    doc = (
        REPO_ROOT / "docs/backend-rust/phase-d-cron-domains-prep-20260412.md"
    ).read_text()
    summary = _summary(
        module,
        phase_d_prep_doc=doc.replace(
            "moments cron uniqueness-proof bundle",
            "cron bundle later",
            1,
        ),
    )

    assert summary["stop_line"]["doc_ready"] is False
    assert summary["stop_line"]["phase_d_cron_domains_prep_truth_ready"] is False
