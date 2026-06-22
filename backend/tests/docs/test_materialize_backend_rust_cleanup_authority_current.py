from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "materialize_backend_rust_cleanup_authority_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_cleanup_authority_current",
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


def test_cleanup_authority_current_materializes_blocked_current_truth():
    module = _load_module()

    summary = module.build_summary(
        rust_summary=_rust_summary(),
        rust_summary_path=REPO_ROOT
        / ".omx/artifacts/cleanup-authority-current/rust-cleanup-retention-safety-summary.json",
        artifact_dir=REPO_ROOT / ".omx/artifacts/cleanup-authority-current",
    )

    assert summary["cleanup_authority_current_summary"]["source"] == (
        "run_backend_rust_cleanup_retention_safety_field_evidence.py"
    )
    assert summary["cleanup_authority_current_summary_path"] == (
        ".omx/artifacts/cleanup-authority-current/summary.json"
    )
    assert summary["cleanup_authority_current_summary"]["stop_line"] == {
        "cleanup_authority_truth_ready": False,
        "storage_compatibility_current_ready": False,
        "storage_approval_current_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "cleanup_authority_current_ready": False,
        "cleanup_retention_safety_field_evidence_ready": True,
        "old_python_cleaner_disabled": False,
        "cleanup_handoff": False,
        "storage_artifact_handoff": False,
        "broad_api_cutover": False,
        "phase5_decommission": False,
        "python_retirement": False,
    }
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
    assert summary["current_binding_ready"] is True
    assert "It does not prove Python retirement." in summary["non_claims"]
    assert "blocked current truth" in summary["conclusion"]


def test_cleanup_authority_current_rejects_missing_unscoped_guard():
    module = _load_module()
    rust_summary = _rust_summary()
    rust_summary["checks"]["unscoped_missing_owner_scope_skip"] = False
    rust_summary["unscoped_owner_scope_guard"]["missing_owner_scope_skip"] = False

    summary = module.build_summary(
        rust_summary=rust_summary,
        rust_summary_path=REPO_ROOT
        / ".omx/artifacts/cleanup-authority-current/rust-cleanup-retention-safety-summary.json",
        artifact_dir=REPO_ROOT / ".omx/artifacts/cleanup-authority-current",
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["nonclaims_preserved"] is True
    assert summary["stop_line"]["cleanup_retention_safety_field_evidence_ready"] is False


def test_cleanup_authority_current_rejects_nonclaim_regression():
    module = _load_module()
    rust_summary = _rust_summary()
    rust_summary["non_claims"] = ["Cleanup authority proves Python retirement."]

    summary = module.build_summary(
        rust_summary=rust_summary,
        rust_summary_path=REPO_ROOT
        / ".omx/artifacts/cleanup-authority-current/rust-cleanup-retention-safety-summary.json",
        artifact_dir=REPO_ROOT / ".omx/artifacts/cleanup-authority-current",
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["nonclaims_preserved"] is False
    assert summary["stop_line"]["cleanup_retention_safety_field_evidence_ready"] is True

