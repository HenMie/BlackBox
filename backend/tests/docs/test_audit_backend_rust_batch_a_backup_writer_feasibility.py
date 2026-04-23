from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_batch_a_backup_writer_feasibility.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_batch_a_backup_writer_feasibility",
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
        "backup_router": (REPO_ROOT / "backend/app/routers/backup.py").read_text(),
        "backup_service": (REPO_ROOT / "backend/app/services/backup.py").read_text(),
        "backup_catalog": (
            REPO_ROOT / "backend/app/services/backup_catalog.py"
        ).read_text(),
        "taskiq_scheduler": (
            REPO_ROOT / "backend/app/taskiq_scheduler.py"
        ).read_text(),
        "constants": (REPO_ROOT / "backend/app/constants.py").read_text(),
        "rust_runtime_candidate_write": (
            REPO_ROOT / "rust/crates/runtime-kernel/src/candidate_write.rs"
        ).read_text(),
        "rust_api_candidate_write": (
            REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
        ).read_text(),
        "rust_public_api_mod": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
        ).read_text(),
        "rust_public_api_backup": (
            REPO_ROOT / "rust/crates/api-shell/src/public_api/backup.rs"
        ).read_text(),
        "rust_storage_probe": (
            REPO_ROOT / "rust/crates/api-shell/src/bin/storage_mixed_artifact_probe.rs"
        ).read_text(),
        "rust_main": (REPO_ROOT / "rust/crates/api-shell/src/main.rs").read_text(),
        "backup_service_test": (
            REPO_ROOT / "backend/tests/unit/services/test_backup_service.py"
        ).read_text(),
        "phase_e_execution_board": (
            REPO_ROOT
            / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
        ).read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "backend_rust_readme": (
            REPO_ROOT / "docs/backend-rust/README.md"
        ).read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_backup_writer_feasibility_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["feasibility"] == {
        "lane": "E2 backup writer",
        "selected_candidate": "backups",
        "status": "partial",
        "missing_primitives": [
            "no truthful published baseline/rollback pair exists yet for blackbox-rust-backup-worker on the shipped exact-match backup path",
            "Python stop-writing proof for backup archive/storage ownership is still missing",
            "no rollback discoverability after a real handoff exists for backups",
        ],
        "recommended_next_slice": "treat manual + cron backup producer transfer and repo-local Rust-produced archive/list parity as landed, keep docs/audits/tests synchronized with that narrower truth, then move to artifact-worker published baseline/rollback proof, Python stop-writing proof, and rollback discoverability",
    }
    assert summary["stop_line"] == {
        "python_backup_owner_chain_ready": True,
        "rust_backup_writer_gap_ready": True,
        "repo_local_backup_archive_parity_ready": True,
        "phase_e_execution_board_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "batch_a_backup_writer_feasibility_ready": True,
    }
    assert "backup-writer feasibility is now explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert "public/manual + cron producer transfer" in summary["conclusion"]
    assert "repo-local Rust-produced archive visibility parity" in summary["conclusion"]
    assert "backup artifact owner flip" in summary["conclusion"]


def test_constants_missing_backup_job_type_fails_audit():
    module = _load_module()
    constants = (REPO_ROOT / "backend/app/constants.py").read_text()
    summary = _summary(
        module,
        constants=constants.replace(
            '    BACKUP = "backup"\n',
            '',
            1,
        ),
    )

    assert summary["stop_line"]["python_backup_owner_chain_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False


def test_router_missing_rust_materialization_call_fails_audit():
    module = _load_module()
    backup_router = (REPO_ROOT / "backend/app/routers/backup.py").read_text()
    summary = _summary(
        module,
        backup_router=backup_router.replace(
            "return await _materialize_backup_start_public_response(",
            "return rust_payload",
            1,
        ),
    )

    assert summary["stop_line"]["python_backup_owner_chain_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False


def test_phase_e_execution_board_missing_backup_writer_stop_line_fails_audit():
    module = _load_module()
    board = (
        REPO_ROOT
        / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
    ).read_text()
    summary = _summary(
        module,
        phase_e_execution_board=board.replace(
            "因此 E2 当前已从 manual-only 推进到 **manual + cron backup producer transferred + repo-local Rust archive/list parity landed**，但仍不是 storage/artifact handoff、也不是 Phase 5 proof",
            "因此 E2 可以直接进入 owner flip。",
            1,
        ),
    )

    assert summary["stop_line"]["phase_e_execution_board_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False


def test_phase5_missing_backup_writer_feasibility_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_batch_a_backup_writer_feasibility.py",
            "removed_batch_a_backup_writer_feasibility.py",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False


def test_readme_missing_backup_writer_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "**not** scheduler owner transfer",
            "**not** owner transfer",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False


def test_readme_missing_backup_worker_published_pair_stopline_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`blackbox-rust-backup-worker`: those historical `release.yml` revisions\n   predate `rust-backup-worker-runtime`, so that artifact worker still has\n   no truthful released pair or manifest-backed rollback target.",
            "no publish-ready proof language",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False


def test_verification_missing_backup_writer_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    section_start = verification.index("## Batch A backup-writer feasibility audit")
    section_end = verification.index("## Storage/artifact blocker truth audit")
    section = verification[section_start:section_end]
    summary = _summary(
        module,
        verification_evidence=(
            verification[:section_start]
            + section.replace(
                "does **not** prove rollback discoverability after a real handoff",
                "does **not** prove backup review progress",
                1,
            )
            + verification[section_end:]
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False


def test_verification_missing_backup_worker_published_pair_stopline_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    section_start = verification.index("## Batch A backup-writer feasibility audit")
    section_end = verification.index("## Storage/artifact blocker truth audit")
    section = verification[section_start:section_end]
    summary = _summary(
        module,
        verification_evidence=(
            verification[:section_start]
            + section.replace(
                "`blackbox-rust-backup-worker`: those historical `release.yml` revisions predate `rust-backup-worker-runtime`, so that artifact worker still has no truthful released pair or manifest-backed rollback target.",
                "no publish-ready proof language",
                1,
            )
            + verification[section_end:]
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False
