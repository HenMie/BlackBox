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
        "diary_cron_uniqueness_bundle",
        "backup_cron_uniqueness_bundle",
        "full_scheduler_handoff_after_adr_review",
    ]
    assert summary["landed_anchor"] == "python_taskiq_scheduler_plus_python_cron_lanes"
    assert summary["stop_line"] == {
        "sources_ready": True,
        "doc_ready": True,
        "phase_d_cron_domains_prep_truth_ready": True,
    }
    assert "moments is the first truthful uniqueness-proof candidate" in summary[
        "conclusion"
    ].lower()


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
