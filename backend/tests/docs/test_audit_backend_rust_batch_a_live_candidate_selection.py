from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_batch_a_live_candidate_selection.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_batch_a_live_candidate_selection",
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
        "backup_service": (REPO_ROOT / "backend/app/services/backup.py").read_text(),
        "backup_router": (REPO_ROOT / "backend/app/routers/backup.py").read_text(),
        "implementation_plan": (
            REPO_ROOT
            / "docs/backend-rust/p5-storage-artifact-handoff-implementation-plan-20260409.md"
        ).read_text(),
        "inventory_board": (
            REPO_ROOT
            / "docs/backend-rust/p5-storage-artifact-inventory-board-20260409.md"
        ).read_text(),
        "batch_a_appendix": (
            REPO_ROOT
            / "docs/backend-rust/p5-storage-artifact-batch-a-exports-backups-20260409.md"
        ).read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "packet_helper": (
            REPO_ROOT / "scripts/prepare_backend_rust_batch_a_evidence_packet.py"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_batch_a_live_candidate_selection_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["selection"]["selected_first_candidate"] == "exports"
    assert summary["selection"]["selected_second_candidate"] == "backups"
    assert summary["stop_line"] == {
        "source_topology_ready": True,
        "phase_e_docs_ready": True,
        "phase5_blockers_ready": True,
        "packet_helper_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "batch_a_live_candidate_selection_ready": True,
    }
    assert "exports remain the first truthful live owner-flip candidate" in summary[
        "conclusion"
    ].lower()


def test_backup_service_missing_cron_emitter_fails_audit():
    module = _load_module()
    backup_service = (REPO_ROOT / "backend/app/services/backup.py").read_text()
    summary = _summary(
        module,
        backup_service=backup_service.replace(
            "async def backup_cron_task() -> dict:",
            "async def cron_task_removed() -> dict:",
            1,
        ),
    )

    assert summary["stop_line"]["source_topology_ready"] is False
    assert summary["stop_line"]["batch_a_live_candidate_selection_ready"] is False


def test_phase_e_plan_missing_exports_before_backups_order_fails_audit():
    module = _load_module()
    plan = (
        REPO_ROOT
        / "docs/backend-rust/p5-storage-artifact-handoff-implementation-plan-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        implementation_plan=plan.replace(
            "### Batch A — Lowest-risk artifact classes first\n\n1. exports\n2. backups",
            "### Batch A — Lowest-risk artifact classes first\n\n1. backups\n2. exports",
            1,
        ),
    )

    assert summary["stop_line"]["phase_e_docs_ready"] is False
    assert summary["stop_line"]["batch_a_live_candidate_selection_ready"] is False


def test_phase5_blockers_missing_backup_public_read_stop_line_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "not write/download/storage handoff or Phase 5 proof.",
            "operator confidence only.",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["batch_a_live_candidate_selection_ready"] is False


def test_phase5_blockers_missing_published_batch_a_stop_line_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "rather than missing published release-path smoke.",
            "with no published evidence distinction.",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["batch_a_live_candidate_selection_ready"] is False


def test_readme_missing_batch_a_live_candidate_selection_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_batch_a_live_candidate_selection.py`",
            "`removed_batch_a_live_candidate_selection.py`",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["batch_a_live_candidate_selection_ready"] is False


def test_verification_missing_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    section_start = verification.index("## Batch A live candidate selection audit")
    section_end = verification.index("## Storage/artifact blocker truth audit")
    section = verification[section_start:section_end]
    summary = _summary(
        module,
        verification_evidence=(
            verification[:section_start]
            + section.replace(
                "does **not** prove storage/artifact ownership handoff",
                "does **not** prove artifact progress",
                1,
            )
            + verification[section_end:]
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["batch_a_live_candidate_selection_ready"] is False
