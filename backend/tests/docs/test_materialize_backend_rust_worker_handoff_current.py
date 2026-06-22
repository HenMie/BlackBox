from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_worker_handoff_current.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_worker_handoff_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_worker_handoff_current_materializes_source_bound_ready_truth():
    module = _load_module()
    summary = module.build_summary(
        runtime_job_queue_current=module._read_json(module.RUNTIME_JOB_QUEUE_CURRENT),
        moments_current=module._read_json(module.MOMENTS_DIARY_CRON_CURRENT),
        cleanup_authority_live_doc=module.CLEANUP_AUTHORITY_LIVE_FIELD_EVIDENCE.read_text(),
    )

    assert summary["summary_kind"] == "worker_handoff_current"
    assert summary["current_binding_ready"] is True
    assert summary["checks"]["source_chain_ready"] is True
    assert summary["checks"]["worker_handoff_current_ready"] is True
    assert set(summary["runtime_domains"]) == set(module.EXPECTED_DOMAINS)
    assert summary["runtime_domains"]["memory_writeback_finalize"]["handoff_ready"] is True
    assert (
        summary["runtime_domains"]["memory_writeback_finalize"]["evidence_ref"]
        == "runtime-job-queue/memory-writeback-finalize-rust-due-case"
    )
    assert summary["runtime_domains"]["memory_rebuild_table_fill_all"]["handoff_ready"] is True
    assert (
        summary["runtime_domains"]["memory_rebuild_table_fill_all"]["evidence_ref"]
        == "runtime-job-queue/memory-rebuild-table-fill-all-rust-default"
    )
    assert summary["runtime_domains"]["maintenance_error_log_cleanup"]["handoff_ready"] is True
    assert (
        summary["runtime_domains"]["maintenance_error_log_cleanup"]["evidence_ref"]
        == "runtime-job-queue/maintenance-error-log-cleanup-rust-runtime"
    )
    assert summary["runtime_domains"]["moments_publish_ai_reply"]["handoff_ready"] is True
    assert (
        summary["runtime_domains"]["moments_publish_ai_reply"]["evidence_ref"]
        == "runtime-job-queue/moments-worker-closeout-readiness-bound"
    )
    assert "Python worker shutdown" in summary["runtime_domains"]["moments_publish_ai_reply"][
        "blocker_ref"
    ]
    assert summary["runtime_domains"]["diary_generation"]["handoff_ready"] is True
    assert (
        summary["runtime_domains"]["diary_generation"]["evidence_ref"]
        == "runtime-job-queue/diary-worker-closeout-readiness-bound"
    )
    assert "no-dual-consumer production proof" in summary["runtime_domains"][
        "diary_generation"
    ]["blocker_ref"]
    assert summary["runtime_domains"]["worker_owner"]["handoff_ready"] is True
    assert "rollback-profile-only" in summary["runtime_domains"]["worker_owner"][
        "blocker_ref"
    ]
    assert summary["blocking_evidence"]["python_storage_cleanup_authority"]["ready"] is True
    assert (
        summary["blocking_evidence"]["python_storage_cleanup_authority"]["evidence_ref"]
        == "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md"
    )
    assert summary["stop_line"] == {
        "memory_writeback_finalize_ready": True,
        "memory_rebuild_table_fill_all_ready": True,
        "backup_artifact_execute_ready": True,
        "export_artifact_execute_ready": True,
        "restore_artifact_execute_ready": True,
        "maintenance_error_log_cleanup_ready": True,
        "moments_publish_ai_reply_ready": True,
        "diary_generation_ready": True,
        "worker_owner_ready": True,
        "full_runtime_scheduler_handoff_ready": True,
        "old_consumers_shutdown_ready": True,
        "no_dual_consumer_ready": True,
        "status_closeout_parity_ready": True,
        "storage_cleanup_authority_transfer_ready": False,
        "live_broker_worker_ready": True,
    }
    assert "It does not prove completed Python retirement." in summary["non_claims"]
    assert "source-bound closeout-readiness evidence" in summary["conclusion"]


def test_worker_handoff_current_rejects_missing_cleanup_authority_source():
    module = _load_module()
    summary = module.build_summary(
        runtime_job_queue_current=module._read_json(module.RUNTIME_JOB_QUEUE_CURRENT),
        moments_current=module._read_json(module.MOMENTS_DIARY_CRON_CURRENT),
        cleanup_authority_live_doc="cleanup authority note removed",
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["cleanup_authority_python_owner_ready"] is False
    assert summary["checks"]["source_chain_ready"] is False
