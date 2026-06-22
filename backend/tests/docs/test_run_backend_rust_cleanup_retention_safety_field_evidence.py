from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "run_backend_rust_cleanup_retention_safety_field_evidence.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "run_backend_rust_cleanup_retention_safety_field_evidence",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _rust_summary(**overrides):
    payload = {
        "generated_by": "blackbox-api-shell cleanup_retention_safety_field_evidence",
        "unscoped_owner_scope_guard": {
            "response": {
                "executed": True,
                "removed_count": 0,
                "skipped_count": 1,
                "cleanup": {
                    "skipped": [
                        {
                            "filename": "2026-04-03.tar.gz",
                            "reason": "missing_owner_scope",
                        }
                    ],
                    "safety": {
                        "owner_scope_enforced": False,
                    },
                },
            },
            "candidate_preserved": True,
            "missing_owner_scope_skip": True,
        },
        "response": {
            "artifact_class": "backup",
            "owner_user_id": "00000000-0000-0000-0000-00000000cea7",
            "directory": "/tmp/storage/backups/00000000-0000-0000-0000-00000000cea7",
            "keep": 1,
            "removed_count": 1,
            "skipped_count": 1,
            "cleanup": {
                "removed_count": 1,
                "skipped_count": 1,
                "safety": {
                    "duplicate_deletion_observed": False,
                    "visibility_orphan_observed": False,
                    "removed_candidate_paths_unique": True,
                    "removed_candidates_confined_to_scope": True,
                    "owner_scope_enforced": True,
                    "outside_scope_skip_count": 1,
                    "orphan_metadata_check_status": (
                        "not_applicable_filesystem_archive_retention"
                    ),
                    "observation": (
                        "candidate_write cleanup summary only records executable "
                        "filesystem-side safety observations, removed-path confinement, "
                        "and same-user scope evidence; it does not prove DB metadata "
                        "orphan absence, old-cleaner disablement, cleanup handoff, "
                        "storage ownership transfer, broad /api cutover, or Python retirement"
                    ),
                },
            },
            "executed": True,
            "stop_line": (
                "Rust cleanup retention execute is candidate_write-gated Phase 3 prep "
                "only: it deletes only scoped backup/export/restore-stage/generated-image "
                "retention candidates after cleanup_plan path revalidation, and does not "
                "disable Python cleanup, prove old-cleaner disablement, complete cleanup "
                "handoff, transfer storage/artifact ownership, broaden /api, or retire Python."
            ),
        },
        "checks": {
            "rust_cleanup_execution_ready": True,
            "removed_candidates_confined_to_scope": True,
            "owner_scope_enforced": True,
            "outside_scope_skip_count": 1,
            "outside_scope_skip_count_positive": True,
            "scoped_removed_candidate_deleted": True,
            "scoped_retained_candidate_preserved": True,
            "ignored_non_archive_preserved": True,
            "outside_scope_candidate_preserved": True,
            "other_user_candidate_preserved": True,
            "unscoped_candidate_preserved": True,
            "unscoped_missing_owner_scope_skip": True,
            "stop_line_preserves_nonclaims": True,
        },
        "stop_line": {
            "cleanup_retention_safety_field_evidence_ready": True,
            "old_python_cleaner_disabled": False,
            "cleanup_handoff": False,
            "storage_artifact_handoff": False,
            "broad_api_cutover": False,
            "phase5_decommission": False,
            "python_retirement": False,
        },
    }
    payload.update(overrides)
    return payload


def test_build_summary_records_partial_cleanup_authority_current_without_handoff(tmp_path):
    module = _load_module()

    rust_summary_path = tmp_path / "rust-summary.json"
    current_summary_path = tmp_path / "cleanup-authority-current" / "summary.json"
    summary = module.build_summary(
        rust_summary=_rust_summary(),
        rust_summary_path=rust_summary_path,
        current_summary_path=current_summary_path,
        artifact_dir=tmp_path,
        log_path=tmp_path / "commands.log",
    )

    assert summary["checks"] == {
        "rust_cleanup_execution_ready": True,
        "removed_candidates_confined_to_scope": True,
        "owner_scope_enforced": True,
        "outside_scope_skip_count_positive": True,
        "outside_scope_candidate_preserved": True,
        "other_user_candidate_preserved": True,
        "unscoped_candidate_preserved": True,
        "unscoped_missing_owner_scope_skip": True,
        "nonclaims_preserved": True,
    }
    assert summary["stop_line"] == {
        "cleanup_retention_safety_field_evidence_ready": True,
        "cleanup_authority_current_ready": False,
        "old_python_cleaner_disabled": False,
        "cleanup_handoff": False,
        "storage_artifact_handoff": False,
        "broad_api_cutover": False,
        "phase5_decommission": False,
        "python_retirement": False,
    }
    current = summary["cleanup_authority_current_summary"]
    assert current["rust_cleanup_execution"]["ready"] is True
    assert current["path_and_same_user_confinement"] == {
        "ready": True,
        "evidence_ref": str(rust_summary_path),
        "removed_candidates_confined_to_scope": True,
        "owner_scope_enforced": True,
        "outside_scope_skip_count": 1,
        "unscoped_candidate_preserved": True,
        "unscoped_missing_owner_scope_skip": True,
    }
    assert current["old_python_cleaner_disabled"] == {
        "ready": False,
        "evidence_ref": "",
        "reason": (
            "This runner executes Rust candidate cleanup-retention safety evidence only "
            "and does not disable or remove the old Python cleanup path."
        ),
    }
    assert current["rollback_discoverability"]["ready"] is False
    assert current["stop_line"]["cleanup_authority_current_ready"] is False
    assert current["stop_line"]["cleanup_retention_safety_field_evidence_ready"] is True
    assert "It does not prove broad public /api cutover." in current["non_claims"]
    assert "It does not prove broad /api cutover." in current["non_claims"]
    assert "It does not disable Python cleanup." in current["non_claims"]


def test_default_current_summary_path_targets_materialized_packet():
    module = _load_module()

    assert module.DEFAULT_CURRENT_SUMMARY_PATH == (
        REPO_ROOT / ".omx/artifacts/cleanup-authority-current-materialized/summary.json"
    )


def test_build_summary_refuses_ready_when_outside_scope_skip_missing(tmp_path):
    module = _load_module()
    rust_summary = _rust_summary()
    rust_summary["checks"]["outside_scope_skip_count_positive"] = False
    rust_summary["response"]["cleanup"]["safety"]["outside_scope_skip_count"] = 0
    rust_summary["stop_line"]["cleanup_retention_safety_field_evidence_ready"] = False

    summary = module.build_summary(
        rust_summary=rust_summary,
        rust_summary_path=tmp_path / "rust-summary.json",
        current_summary_path=tmp_path / "cleanup-authority-current" / "summary.json",
        artifact_dir=tmp_path,
        log_path=tmp_path / "commands.log",
    )

    assert summary["checks"]["outside_scope_skip_count_positive"] is False
    assert summary["stop_line"]["cleanup_retention_safety_field_evidence_ready"] is False
    assert summary["cleanup_authority_current_summary"]["rust_cleanup_execution"][
        "ready"
    ] is False
    assert summary["cleanup_authority_current_summary"][
        "path_and_same_user_confinement"
    ]["ready"] is False
    assert summary["cleanup_authority_current_summary"]["stop_line"][
        "cleanup_authority_current_ready"
    ] is False


def test_build_summary_refuses_ready_when_unscoped_owner_guard_missing(tmp_path):
    module = _load_module()
    rust_summary = _rust_summary()
    rust_summary["checks"]["unscoped_missing_owner_scope_skip"] = False
    rust_summary["unscoped_owner_scope_guard"]["missing_owner_scope_skip"] = False
    rust_summary["stop_line"]["cleanup_retention_safety_field_evidence_ready"] = False

    summary = module.build_summary(
        rust_summary=rust_summary,
        rust_summary_path=tmp_path / "rust-summary.json",
        current_summary_path=tmp_path / "cleanup-authority-current" / "summary.json",
        artifact_dir=tmp_path,
        log_path=tmp_path / "commands.log",
    )

    assert summary["checks"]["unscoped_missing_owner_scope_skip"] is False
    assert summary["stop_line"]["cleanup_retention_safety_field_evidence_ready"] is False
    assert summary["cleanup_authority_current_summary"][
        "path_and_same_user_confinement"
    ]["unscoped_missing_owner_scope_skip"] is False
    assert summary["cleanup_authority_current_summary"]["rust_cleanup_execution"][
        "ready"
    ] is False
