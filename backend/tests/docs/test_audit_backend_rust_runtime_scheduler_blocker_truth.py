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
    assert summary["runtime_scheduler_current"] == {
        "runtime_scheduler_handoff_current_ready": False,
        "all_runtime_domains_handoff_ready": False,
        "live_runtime_ownership_ready": False,
        "runtime_handoff_dependency_chain_ready": False,
        "runtime_scheduler_nonclaims_preserved": False,
    }
    assert (
        "runtime/scheduler blocker wording consistency is now explicit and executable"
        in summary["conclusion"].lower()
    )
    assert summary["checks"]["moments_diary_cron_audit"][
        "keeps_moments_diary_cron_lane_python_owned"
    ] is True
    assert summary["checks"]["backup_creation_cron_audit"][
        "keeps_backup_cron_runtime_unit_below_owner_transfer"
    ] is True


def _runtime_scheduler_summary(module, *, domain_overrides=None, non_claims=None):
    domains = {
        domain: {
            "handoff_ready": True,
            "evidence_ref": f"runtime-scheduler/{idx}.json",
        }
        for idx, domain in enumerate(module.EXPECTED_RUNTIME_SCHEDULER_DOMAINS)
    }
    if domain_overrides:
        for domain, override in domain_overrides.items():
            domains[domain].update(override)
    return {
        "runtime_domains": domains,
        "live_runtime_ownership": {
            "handoff_ready": True,
            "evidence_ref": "runtime-scheduler/live-broker-worker-scheduler.json",
        },
        "stop_line": {
            "full_runtime_scheduler_handoff_ready": True,
            "old_emitters_shutdown_ready": True,
            "old_consumers_shutdown_ready": True,
            "no_dual_scheduler_ready": True,
            "runtime_rollback_ready": True,
            "live_broker_worker_scheduler_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove storage/artifact handoff.",
            "It does not prove Python retirement.",
        ],
    }


def test_runtime_scheduler_summary_can_satisfy_current_handoff_only():
    module = _load_module()
    summary = _summary(
        module,
        runtime_scheduler_summary=_runtime_scheduler_summary(module),
    )

    assert summary["runtime_scheduler_current"] == {
        "runtime_scheduler_handoff_current_ready": True,
        "all_runtime_domains_handoff_ready": True,
        "live_runtime_ownership_ready": True,
        "runtime_handoff_dependency_chain_ready": True,
        "runtime_scheduler_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is True
    assert "does not directly prove live runtime ownership" in summary["conclusion"]


def test_runtime_scheduler_summary_rejects_missing_domain_evidence():
    module = _load_module()
    summary = _summary(
        module,
        runtime_scheduler_summary=_runtime_scheduler_summary(
            module,
            domain_overrides={"scheduler_owner": {"evidence_ref": ""}},
        ),
    )

    assert summary["runtime_scheduler_current"][
        "all_runtime_domains_handoff_ready"
    ] is False
    assert summary["runtime_scheduler_current"][
        "runtime_scheduler_handoff_current_ready"
    ] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is True


def test_runtime_scheduler_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        runtime_scheduler_summary=_runtime_scheduler_summary(
            module,
            non_claims=["Runtime handoff proves Python retirement."],
        ),
    )

    assert summary["runtime_scheduler_current"][
        "runtime_scheduler_nonclaims_preserved"
    ] is False
    assert summary["runtime_scheduler_current"][
        "runtime_scheduler_handoff_current_ready"
    ] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is True


def test_phase5_blocker_missing_top_level_runtime_scheduler_audit_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "scripts/materialize_backend_rust_runtime_scheduler_handoff_current.py",
            "removed_runtime_scheduler_handoff_current.py",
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
            "The runtime/scheduler handoff now points back to executable G100 current",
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
            '"max-iteration controls, the scheduler owner-flip guard requires "',
            '"scheduler owner gate tracked elsewhere"',
            1,
        ),
    )

    assert summary["stop_line"]["backup_creation_cron_audit_ready"] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is False


def test_backup_creation_cron_audit_missing_runtime_unit_gate_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_backup_creation_cron_owner_truth.py"
    ).read_text()
    summary = _summary(
        module,
        backup_creation_cron_audit=audit.replace(
            '"RUST_BACKUP_CRON_SCHEDULER_ENABLED=true, repeatedly invokes that "',
            '"backup cron runtime gate tracked elsewhere"',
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


def test_moments_diary_cron_audit_missing_worker_envelope_preview_boundary_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_moments_diary_cron_owner_truth.py"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_cron_audit=audit.replace(
            '"preview_role_materializes_worker_envelope_and_queue_previews_without_enqueue"',
            '"preview_worker_envelope_boundary_removed"',
            1,
        ),
    )

    assert summary["stop_line"]["moments_diary_cron_audit_ready"] is False
    assert summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] is False


def test_moments_diary_cron_audit_missing_enqueue_once_boundary_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_moments_diary_cron_owner_truth.py"
    ).read_text()
    summary = _summary(
        module,
        moments_diary_cron_audit=audit.replace(
            '"enqueue_once_uses_reliable_queue_enqueue_only_after_gate"',
            '"enqueue_once_boundary_removed"',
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
            '"job-semantics approval, live scheduler uniqueness proof, "',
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
