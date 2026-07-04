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
        "rust_api_app": (
            REPO_ROOT / "rust/crates/api-shell/src/app.rs"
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
        "backup_router_test": (
            REPO_ROOT / "backend/tests/api/test_backup_router.py"
        ).read_text(),
        "phase_e_execution_board": (
            REPO_ROOT
            / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
        ).read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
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
            "published baseline/rollback pair is closed for blackbox-rust-backup-worker on the shipped exact-match backup path, but shipped-path Rust write proof is still missing",
            "branch-level candidate-write guards now skip Python backup enqueue/archive/cleanup, but final Python stop-writing proof for backup archive/storage ownership is still missing",
            "no rollback discoverability after a real handoff exists for backups",
        ],
        "recommended_next_slice": "treat manual + cron backup producer transfer, repo-local Rust-produced archive/list parity, branch-level candidate-write non-Python-writer guards, and the published artifact-worker baseline/rollback pair as landed, keep docs/audits/tests synchronized with that narrower truth, then move to final Python stop-writing proof and rollback discoverability",
    }
    assert summary["stop_line"] == {
        "python_backup_owner_chain_ready": True,
        "rust_backup_writer_gap_ready": True,
        "repo_local_backup_archive_parity_ready": True,
        "branch_level_backup_non_python_writer_guards_ready": True,
        "phase_e_execution_board_ready": True,
        "phase5_blockers_ready": True,
        "route_owner_manifest_ready": True,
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
    assert "branch-level non-Python-writer guards" in summary["conclusion"]




def test_repo_backup_writer_feasibility_conclusion_keeps_local_backup_live_and_rollback_slices_narrow():
    module = _load_module()
    summary = _summary(module)

    assert "public/manual + cron producer transfer" in summary["conclusion"]
    assert "repo-local Rust-produced archive visibility parity" in summary["conclusion"]
    assert "local repo-head Rust backup live proof now also exists" in summary["conclusion"]
    assert "local repo-head backup rollback discoverability supplement now also exists" in summary["conclusion"]
    assert "skip local Python AsyncJob creation, TaskIQ backup enqueue, Python backup archive creation, and Python backup cleanup" in summary["conclusion"]
    assert "rollback discoverability after a real handoff" in summary["conclusion"]


def test_backup_branch_level_non_python_writer_guards_are_audited():
    module = _load_module()
    summary = _summary(module)

    assert summary["checks"]["branch_level_backup_non_python_writer_guards"] == {
        "public_candidate_backup_trigger_skips_python_async_job_and_taskiq_enqueue": True,
        "cron_candidate_backup_producer_skips_python_archive_create_and_cleanup": True,
    }


def test_router_trigger_backup_missing_candidate_write_non_python_guard_fails_audit():
    module = _load_module()
    backup_router_test = (REPO_ROOT / "backend/tests/api/test_backup_router.py").read_text()
    summary = _summary(
        module,
        backup_router_test=backup_router_test.replace(
            "async def test_trigger_backup_candidate_write_path_skips_python_async_job_creation_and_writer_enqueue(",
            "async def removed_backup_non_python_boundary_test(",
            1,
        ),
    )

    assert summary["stop_line"]["branch_level_backup_non_python_writer_guards_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False


def test_cron_candidate_write_missing_python_archive_cleanup_guard_fails_audit():
    module = _load_module()
    backup_service_test = (
        REPO_ROOT / "backend/tests/unit/services/test_backup_service.py"
    ).read_text()
    summary = _summary(
        module,
        backup_service_test=backup_service_test.replace(
            "mock_create_backup.assert_not_awaited()",
            "assert mock_create_backup.called is False",
        ),
    )

    assert summary["stop_line"]["branch_level_backup_non_python_writer_guards_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False

def test_backup_start_route_validation_missing_fails_audit():
    module = _load_module()
    rust_api_candidate_write = (
        REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_api_candidate_write=rust_api_candidate_write.replace(
            "pub(crate) fn validate_backup_target_date(",
            "fn removed_backup_target_date_validator(",
            1,
        ),
    )

    assert summary["stop_line"]["rust_backup_writer_gap_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False


def test_backup_start_route_validation_order_missing_fails_audit():
    module = _load_module()
    rust_api_app = (
        REPO_ROOT / "rust/crates/api-shell/src/app.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            "validate_backup_target_date(&request.target_date).map_err(map_candidate_write_error)?",
            "// backup target date validation moved after service lookup",
            1,
        ),
    )

    assert summary["stop_line"]["rust_backup_writer_gap_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False


def test_backup_start_route_validation_regression_missing_fails_audit():
    module = _load_module()
    rust_api_app = (
        REPO_ROOT / "rust/crates/api-shell/src/app.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_api_app=rust_api_app.replace(
            "router_rejects_candidate_write_backup_start_invalid_target_date_before_service_lookup",
            "router_removed_candidate_write_backup_start_validation_regression",
            1,
        ),
    )

    assert summary["stop_line"]["rust_backup_writer_gap_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False


def test_runtime_candidate_write_catalog_without_restore_trigger_fails_audit():
    module = _load_module()
    candidate_write = (
        REPO_ROOT / "rust/crates/runtime-kernel/src/candidate_write.rs"
    ).read_text()
    summary = _summary(
        module,
        rust_runtime_candidate_write=candidate_write.replace(
            "    RestoreTrigger,\n",
            "",
            1,
        ).replace(
            "        Self::RestoreTrigger,\n",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["rust_backup_writer_gap_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False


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
            "因此 E2 当前已从 manual-only 推进到 **manual + cron backup producer transferred + repo-local Rust archive/list parity landed + branch-level non-Python-writer guards landed**，但仍不是 final Python stop-writing proof、storage/artifact handoff、也不是 Phase 5 proof",
            "因此 E2 可以直接进入 owner flip。",
            1,
        ),
    )

    assert summary["stop_line"]["phase_e_execution_board_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False



def test_phase5_missing_backup_branch_level_guard_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "Focused API/unit regressions now further guard that the public/manual candidate branch skips local Python `AsyncJob` creation plus `backup_user_task.kiq(...)`, and that the cron candidate branch skips Python `create_backup(...)` plus backup cleanup.",
            "No branch-level guard detail.",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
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


def test_phase5_missing_backup_local_rollback_supplement_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            ".omx/artifacts/phase-e-local-rollback-discoverability-backup-20260422/summary-live.json",
            ".omx/artifacts/missing-backup-rollback-supplement/summary-live.json",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False


def test_route_owner_manifest_missing_backup_storage_python_owner_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| `/api/v1/data` backup trigger (`POST /backup`) | Rust-owned route-family "
            "(exact backup trigger exception -> Rust; no mounted Python backup public "
            "ingress rollback target) | production | Rust AsyncJob/backup closeout "
            "for the narrow runtime lane; Python route is compatibility/reference "
            "only and not mounted | Rust for manual and cron backup producer "
            "entrypoints when enabled | Python scheduler remains authoritative; "
            "Rust has no full scheduler handoff | Python | No mounted Python POST "
            "/api/v1/data/backup rollback target; restore reviewed Python route "
            "mount or approved backup ingress service before rollback; "
            "backup_user_task and backup_cron_task remain residual runtime services |",
            "| `/api/v1/data` backup trigger (`POST /backup`) | Rust-owned route-family "
            "(exact backup trigger exception -> Rust; no mounted Python backup public "
            "ingress rollback target) | production | Rust broad storage handoff | Rust | "
            "Rust | Rust | n/a |",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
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
            "truthful published baseline/rollback pair `v0.2.12` → `v0.2.13` now extends\n   to `blackbox-rust-backup-worker`",
            "no publish-ready proof language",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False



def test_verification_missing_backup_branch_level_guard_reference_fails_audit():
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
                "branch-level candidate-write non-Python-writer guards for public/manual backup trigger and cron producer paths",
                "branch-level guard detail removed",
                1,
            )
            + verification[section_end:]
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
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
                "truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-backup-worker`",
                "no publish-ready proof language",
                1,
            )
            + verification[section_end:]
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False


def test_readme_missing_backup_local_rollback_supplement_stopline_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            ".omx/artifacts/phase-e-local-rollback-discoverability-backup-20260422/summary-live.json",
            ".omx/artifacts/missing-backup-rollback-supplement/summary-live.json",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False


def test_verification_missing_backup_local_rollback_supplement_stopline_fails_audit():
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
                ".omx/artifacts/phase-e-local-rollback-discoverability-backup-20260422/summary-live.json",
                ".omx/artifacts/missing-backup-rollback-supplement/summary-live.json",
                1,
            )
            + verification[section_end:]
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] is False
