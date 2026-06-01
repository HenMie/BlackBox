from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_backup_restore_followup_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_backup_restore_followup_truth",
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
        "backup_restore": (
            REPO_ROOT / "backend/app/services/backup_restore.py"
        ).read_text(),
        "rust_candidate_write": (
            REPO_ROOT / "backend/app/services/rust_candidate_write.py"
        ).read_text(),
        "runtime_domain_ownership": (
            REPO_ROOT / "rust/crates/api-shell/src/runtime_domain_ownership.rs"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "phase3_plan": (
            REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
        ).read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_backup_restore_followup_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "sources_ready": True,
        "route_owner_manifest_ready": True,
        "phase3_plan_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "backup_restore_followup_truth_ready": True,
    }
    assert "backup/restore follow-up truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert summary["backup_restore_followup_current"] == {
        "backup_restore_followup_current_ready": False,
        "vector_rebuild_followup_evidence_ready": False,
        "restore_import_python_boundary_ready": False,
        "archive_storage_boundary_ready": False,
        "followup_dependency_chain_ready": False,
        "followup_nonclaims_preserved": False,
    }


def _followup_summary(
    *,
    vector_rebuild_followup: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "vector_rebuild_followup": vector_rebuild_followup
        or {
            "ready": True,
            "evidence_ref": "backup-restore/vector-rebuild-followup.json",
        },
        "restore_import_python_boundary": {
            "ready": True,
            "evidence_ref": "backup-restore/restore-import-python-boundary.json",
        },
        "archive_storage_boundary": {
            "ready": True,
            "evidence_ref": "backup-restore/archive-storage-boundary.json",
        },
        "stop_line": stop_line
        or {
            "backup_restore_followup_truth_ready": True,
            "public_route_family_matrix_truth_ready": True,
            "route_owner_manifest_schema_truth_ready": True,
            "storage_artifact_blocker_truth_ready": True,
            "route_owner_job_storage_shadow_review_pending": True,
        },
        "non_claims": non_claims
        or [
            "not backup/export/restore runtime ownership handoff",
            "not archive/storage ownership handoff",
            "not restore/import status closeout handoff",
            "not public `/api/v1/data` cutover",
            "not storage/artifact rollback handoff",
            "not Python retirement",
        ],
    }


def test_followup_summary_can_satisfy_current_gate_only():
    module = _load_module()
    summary = _summary(module, followup_summary=_followup_summary())

    assert summary["backup_restore_followup_current"] == {
        "backup_restore_followup_current_ready": True,
        "vector_rebuild_followup_evidence_ready": True,
        "restore_import_python_boundary_ready": True,
        "archive_storage_boundary_ready": True,
        "followup_dependency_chain_ready": True,
        "followup_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is True


def test_followup_summary_rejects_missing_vector_rebuild_evidence():
    module = _load_module()
    summary = _summary(
        module,
        followup_summary=_followup_summary(
            vector_rebuild_followup={"ready": True, "evidence_ref": ""}
        ),
    )

    assert (
        summary["backup_restore_followup_current"][
            "vector_rebuild_followup_evidence_ready"
        ]
        is False
    )
    assert (
        summary["backup_restore_followup_current"][
            "backup_restore_followup_current_ready"
        ]
        is False
    )
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is True


def test_followup_summary_rejects_missing_storage_dependency():
    module = _load_module()
    summary = _summary(
        module,
        followup_summary=_followup_summary(
            stop_line={
                "backup_restore_followup_truth_ready": True,
                "public_route_family_matrix_truth_ready": True,
                "route_owner_manifest_schema_truth_ready": True,
                "storage_artifact_blocker_truth_ready": False,
                "route_owner_job_storage_shadow_review_pending": True,
            },
        ),
    )

    assert (
        summary["backup_restore_followup_current"][
            "followup_dependency_chain_ready"
        ]
        is False
    )
    assert (
        summary["backup_restore_followup_current"][
            "backup_restore_followup_current_ready"
        ]
        is False
    )
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is True


def test_followup_summary_rejects_runtime_handoff_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        followup_summary=_followup_summary(
            non_claims=[
                "Backup/restore follow-up proves runtime ownership handoff.",
                "not archive/storage ownership handoff",
                "not restore/import status closeout handoff",
                "not public `/api/v1/data` cutover",
                "not storage/artifact rollback handoff",
                "not Python retirement",
            ],
        ),
    )

    assert (
        summary["backup_restore_followup_current"][
            "followup_nonclaims_preserved"
        ]
        is False
    )
    assert (
        summary["backup_restore_followup_current"][
            "backup_restore_followup_current_ready"
        ]
        is False
    )
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is True


def test_runtime_ownership_missing_followup_notes_fails_audit():
    module = _load_module()
    runtime_domain_ownership = (
        REPO_ROOT / "rust/crates/api-shell/src/runtime_domain_ownership.rs"
    ).read_text()
    summary = _summary(
        module,
        runtime_domain_ownership=runtime_domain_ownership.replace(
            "storage/artifact rollback",
            "storage rollback",
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is False


def test_phase3_plan_missing_followup_nonclaim_fails_audit():
    module = _load_module()
    phase3_plan = (
        REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
    ).read_text()
    summary = _summary(
        module,
        phase3_plan=phase3_plan.replace(
            "no public `/api/v1/data` cutover",
            "no route change",
        ),
    )

    assert summary["stop_line"]["phase3_plan_ready"] is False
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is False


def test_phase5_blockers_missing_followup_audit_reference_fails_audit():
    module = _load_module()
    phase5_blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=phase5_blockers.replace(
            "scripts/audit_backend_rust_backup_restore_followup_truth.py",
            "removed_backup_restore_followup_truth.py",
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is False


def test_phase5_blockers_missing_restore_prep_followup_scope_fails_audit():
    module = _load_module()
    phase5_blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=phase5_blockers.replace(
            "The landed `backup_restore_vector_rebuild_followup` anchor plus candidate_write restore-start job-emitter prep helper",
            "The landed `backup_restore_vector_rebuild_followup` anchor without restore-start prep helper scope",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is False


def test_phase5_blockers_missing_restore_route_validation_scope_fails_audit():
    module = _load_module()
    phase5_blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=phase5_blockers.replace(
            "route-level non-basename archive filename guard before service lookup",
            "non-basename archive filename guard",
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is False


def test_phase5_blockers_missing_restore_execution_nonclaim_fails_audit():
    module = _load_module()
    phase5_blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=phase5_blockers.replace(
            "not restore execution handoff",
            "not restore route drift",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is False


def test_manifest_missing_export_trigger_download_split_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| `/api/v1/data` export trigger + download (`POST /export`, `GET /export/{job_id}/download`) | hybrid (gateway exact-match → Rust) | production | hybrid (Rust public trigger/download handlers; Python router still mounted for rollback) | Rust | Rust | Python | Python |",
            "| `/api/v1/data` export trigger + download (`POST /export`, `GET /export/{job_id}/download`) | hybrid (gateway exact-match → Rust) | production | hybrid (Rust public trigger/download handlers; Python router still mounted for rollback) | Rust | Rust | Rust | Python |",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is False


def test_manifest_missing_restore_import_python_boundary_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "restore execution/import closeout, archive read/write, post-restore follow-up, and storage/artifact rollback remain Python-owned",
            "restore/import closeout remains Python-owned",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is False


def test_readme_missing_followup_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "The backup/restore vector-rebuild follow-up truth audit is **not**",
            "The backup/restore follow-up note is",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is False


def test_import_branch_missing_import_closeout_line_fails_audit():
    module = _load_module()
    backup_restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()
    summary = _summary(
        module,
        backup_restore=backup_restore.replace(
            '"message": "Import (replace) completed",',
            '"message": "Import completed",',
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is False


def test_followup_validator_missing_expected_character_guard_fails_audit():
    module = _load_module()
    backup_restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()
    summary = _summary(
        module,
        backup_restore=backup_restore.replace(
            "expected_character_ids=unique_character_ids,",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is False


def test_followup_validator_missing_queue_order_guard_fails_audit():
    module = _load_module()
    backup_restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()
    summary = _summary(
        module,
        backup_restore=backup_restore.replace(
            "if queued_positions != sorted(queued_positions):",
            "if queued_positions == sorted(queued_positions):",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is False


def test_followup_validator_missing_nil_id_guard_fails_audit():
    module = _load_module()
    backup_restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()
    summary = _summary(
        module,
        backup_restore=backup_restore.replace(
            "if character_uuid.int == 0 or job_uuid.int == 0:",
            "if False:",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is False


def test_followup_validator_missing_nil_requested_id_filter_fails_audit():
    module = _load_module()
    backup_restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()
    summary = _summary(
        module,
        backup_restore=backup_restore.replace(
            "character_id for character_id in dict.fromkeys(character_ids) if character_id.int != 0",
            "list(dict.fromkeys(character_ids))",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is False


def test_followup_validator_missing_warning_alignment_guard_fails_audit():
    module = _load_module()
    backup_restore = (REPO_ROOT / "backend/app/services/backup_restore.py").read_text()
    summary = _summary(
        module,
        backup_restore=backup_restore.replace(
            "if len(warnings) != len(missing_character_ids):",
            "if len(warnings) < 0:",
            1,
        ),
    )

    assert summary["stop_line"]["sources_ready"] is False
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is False


def test_verification_missing_followup_rollback_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove storage/artifact rollback handoff",
            "does **not** prove rollback state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["backup_restore_followup_truth_ready"] is False
