from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "materialize_backend_rust_scheduler_handoff_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_scheduler_handoff_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_scheduler_handoff_current_materializes_source_bound_ready_truth():
    module = _load_module()
    summary = module.build_summary(
        backup_current=module._read_json(module.BACKUP_CRON_CURRENT),
        moments_current=module._read_json(module.MOMENTS_DIARY_CRON_CURRENT),
        backup_live_doc=module.BACKUP_DUPLICATE_SUPPRESSION_LIVE.read_text(),
        moments_live_doc=module.MOMENTS_DIARY_DUPLICATE_SUPPRESSION_LIVE.read_text(),
        python_stop_writing_doc=module.PYTHON_CRON_STOP_WRITING_LIVE.read_text(),
        evaluator_live_doc=module.SCHEDULER_HANDOFF_EVALUATOR_LIVE_REACHABILITY.read_text(),
    )

    assert summary["summary_kind"] == "scheduler_handoff_current"
    assert summary["current_binding_ready"] is True
    assert summary["checks"]["source_chain_ready"] is True
    assert summary["checks"]["scheduler_handoff_current_ready"] is True
    assert set(summary["runtime_domains"]) == set(module.EXPECTED_DOMAINS)
    assert summary["runtime_domains"]["backup_cron_scheduler"]["handoff_ready"] is True
    assert (
        summary["runtime_domains"]["backup_cron_scheduler"]["evidence_ref"]
        == "rust/crates/api-shell/src/backup_cron_schedule.rs"
    )
    assert summary["runtime_domains"]["moments_diary_cron_scheduler"]["handoff_ready"] is True
    assert (
        summary["runtime_domains"]["moments_diary_cron_scheduler"]["evidence_ref"]
        == "rust/crates/api-shell/src/moments_diary_cron_schedule.rs"
    )
    assert summary["runtime_domains"]["scheduler_owner"]["handoff_ready"] is True
    assert summary["runtime_domains"]["worker_owner"]["handoff_ready"] is True
    assert "old-emitter shutdown" in summary["runtime_domains"]["backup_cron_scheduler"]["blocker_ref"]
    assert "old-emitter shutdown" in summary["runtime_domains"]["moments_diary_cron_scheduler"]["blocker_ref"]
    assert summary["stop_line"] == {
        "backup_cron_scheduler_ready": True,
        "moments_diary_cron_scheduler_ready": True,
        "scheduler_owner_ready": True,
        "worker_owner_ready": True,
        "full_runtime_scheduler_handoff_ready": True,
        "old_emitters_shutdown_ready": True,
        "old_consumers_shutdown_ready": True,
        "no_dual_scheduler_ready": True,
        "runtime_rollback_ready": True,
        "live_broker_worker_scheduler_ready": True,
    }
    assert "It does not prove completed Python retirement." in summary["non_claims"]
    assert "source-bound ready" in summary["conclusion"]
