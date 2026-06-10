from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_cleanup_handoff_backup_packet_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_cleanup_handoff_backup_packet_truth",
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
        "acceptance_gap_summary": module._read_json(module.ACCEPTANCE_GAP_AUDIT),
        "backup_stop_writing_summary": module._read_json(
            module.BACKUP_STOP_WRITING_ACCEPTANCE_AUDIT
        ),
        "backup_same_artifact_python_rollback_summary": module._read_json(
            module.BACKUP_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT
        ),
        "backup_cleanup_disabled_window_summary": module._read_json(
            module.BACKUP_CLEANUP_DISABLED_WINDOW_AUDIT
        ),
        "export_stop_writing_summary": module._read_json(
            module.EXPORT_STOP_WRITING_ACCEPTANCE_AUDIT
        ),
        "export_same_artifact_python_rollback_summary": module._read_json(
            module.EXPORT_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT
        ),
        "export_cleanup_disabled_window_live_precheck_summary": module._read_json(
            module.EXPORT_CLEANUP_DISABLED_WINDOW_LIVE_PRECHECK
        ),
        "export_cleanup_disabled_window_fresh_candidate_summary": module._read_json(
            module.EXPORT_CLEANUP_DISABLED_WINDOW_FRESH_CANDIDATE
        ),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "export_cleanup_disabled_window_current_summary": None,
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def _backup_export_packet_current_summary(
    *,
    stop_line_overrides: dict | None = None,
    matrix_overrides: dict | None = None,
    non_claims: list[str] | None = None,
    conclusion: str | None = None,
) -> dict:
    stop_line = {
        "backup_evidence_alignment_ready": True,
        "export_evidence_alignment_ready": True,
        "export_cleanup_disabled_window_gap_ready": True,
        "fresh_export_cleanup_disabled_candidate_ready": True,
        "docs_index_ready": True,
        "backup_artifact_packet_ready": True,
        "export_artifact_write_rollback_packet_ready": True,
        "export_artifact_cleanup_path_packet_ready": False,
        "cleanup_handoff_evaluator_packet_ready": False,
        "phase_e_complete": False,
        "python_retirement": False,
        "cleanup_handoff_backup_export_packet_truth_ready": True,
    }
    if stop_line_overrides:
        stop_line.update(stop_line_overrides)

    def artifact_row(artifact_class: str) -> dict:
        backup_ready = artifact_class == "backup_artifact"
        export_partial_ready = artifact_class == "export_artifact"
        return {
            "artifact_class": artifact_class,
            "rust_write_ready": backup_ready or export_partial_ready,
            "rust_discover_or_serve_ready": backup_ready or export_partial_ready,
            "old_owner_stop_writing_ready": backup_ready or export_partial_ready,
            "old_cleanup_path_disabled_ready": backup_ready,
            "no_duplicate_deletion_or_orphan_ready": backup_ready,
            "artifact_class_cleanup_handoff_ready": backup_ready,
        }

    matrix = [
        artifact_row("backup_artifact"),
        artifact_row("export_artifact"),
        artifact_row("restore_artifact"),
        artifact_row("upload_media_generated_image"),
    ]
    if matrix_overrides:
        for row in matrix:
            row.update(matrix_overrides.get(row["artifact_class"], {}))
    return {
        "stop_line": stop_line,
        "expected_artifact_class_evidence": matrix,
        "non_claims": non_claims
        or [
            "not global cleanup-handoff readiness",
            "not storage/artifact ownership handoff",
            "not external storage sign-off",
            "not route-owner manifest storage flip",
            "not Phase E completion",
            "not Python retirement",
        ],
        "conclusion": conclusion
        or (
            "Backup/export cleanup handoff evidence packet truth is executable. "
            "This remains a partial packet only; global cleanup handoff still "
            "requires export cleanup disablement, restore/upload rows, real "
            "post-handoff rollback discoverability, external sign-off, route-owner "
            "manifest storage flip, and Phase E completion."
        ),
    }


def test_repo_cleanup_handoff_backup_packet_truth_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "backup_evidence_alignment_ready": True,
        "export_evidence_alignment_ready": True,
        "export_cleanup_disabled_window_gap_ready": True,
        "fresh_export_cleanup_disabled_candidate_ready": True,
        "docs_index_ready": True,
        "backup_artifact_packet_ready": True,
        "export_artifact_write_rollback_packet_ready": True,
        "export_artifact_cleanup_path_packet_ready": False,
        "cleanup_handoff_evaluator_packet_ready": False,
        "phase_e_complete": False,
        "python_retirement": False,
        "cleanup_handoff_backup_export_packet_truth_ready": True,
    }
    packet = summary["cleanup_handoff_evidence_input"]
    assert packet["domain"] == "cleanup_authority"
    assert packet["artifact_write_observations"] == [
        {
            "artifact_class": "backup_artifact",
            "rust_write_evidence_ref": (
                ".omx/artifacts/phase-e-backup-stop-writing-acceptance-audit/"
                "summary.json#job=c6c83981-d287-4f81-a9f9-2467fbe7297a"
                "#filename=2026-04-27.tar.gz#size=747"
            ),
            "rust_discover_or_serve_evidence_ref": (
                ".omx/artifacts/phase-e-backup-same-artifact-python-rollback-"
                "v0213-20260430/summary.json#job=c6c83981-d287-4f81-a9f9-"
                "2467fbe7297a#filename=2026-04-27.tar.gz"
            ),
            "old_owner_stop_writing_evidence_ref": (
                ".omx/artifacts/phase-e-backup-stop-writing-acceptance-audit/"
                "summary.json#job=c6c83981-d287-4f81-a9f9-2467fbe7297a"
                "#filename=2026-04-27.tar.gz#size=747"
            ),
        },
        {
            "artifact_class": "export_artifact",
            "rust_write_evidence_ref": (
                ".omx/artifacts/phase-e-export-stop-writing-acceptance-audit/"
                "summary.json#job=dec6b422-735a-4eb3-9287-f7130923f9e9"
                "#filename=dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz"
                "#size=747"
            ),
            "rust_discover_or_serve_evidence_ref": (
                ".omx/artifacts/phase-e-export-same-artifact-python-rollback-"
                "v0213-20260430/summary.json#job=dec6b422-735a-4eb3-9287-"
                "f7130923f9e9#filename=dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz"
            ),
            "old_owner_stop_writing_evidence_ref": (
                ".omx/artifacts/phase-e-export-stop-writing-acceptance-audit/"
                "summary.json#job=dec6b422-735a-4eb3-9287-f7130923f9e9"
                "#filename=dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz"
                "#size=747"
            ),
        }
    ]
    assert packet["old_cleanup_path_disabled_observations"][0] == {
        "artifact_class": "backup_artifact",
        "old_cleanup_disabled_evidence_ref": (
            ".omx/artifacts/phase-e-backup-cleanup-disabled-window-v0213-"
            "20260430/summary.json#job=c6c83981-d287-4f81-a9f9-"
            "2467fbe7297a#filename=2026-04-27.tar.gz"
        ),
        "no_duplicate_deletion_or_orphan_evidence_ref": (
            ".omx/artifacts/phase-e-backup-cleanup-disabled-window-v0213-"
            "20260430/summary.json#job=c6c83981-d287-4f81-a9f9-"
            "2467fbe7297a#filename=2026-04-27.tar.gz"
        ),
    }
    backup_row = summary["expected_artifact_class_evidence"][0]
    assert backup_row == {
        "artifact_class": "backup_artifact",
        "rust_write_ready": True,
        "rust_discover_or_serve_ready": True,
        "old_owner_stop_writing_ready": True,
        "old_cleanup_path_disabled_ready": True,
        "no_duplicate_deletion_or_orphan_ready": True,
        "artifact_class_cleanup_handoff_ready": True,
    }
    assert all(
        not row["artifact_class_cleanup_handoff_ready"]
        for row in summary["expected_artifact_class_evidence"][1:]
    )
    export_row = summary["expected_artifact_class_evidence"][1]
    assert export_row == {
        "artifact_class": "export_artifact",
        "rust_write_ready": True,
        "rust_discover_or_serve_ready": True,
        "old_owner_stop_writing_ready": True,
        "old_cleanup_path_disabled_ready": False,
        "no_duplicate_deletion_or_orphan_ready": False,
        "artifact_class_cleanup_handoff_ready": False,
    }
    assert "not global cleanup-handoff readiness" in summary["non_claims"]
    assert summary["checks"]["export_cleanup_disabled_window_gap"] == {
        "accepted_export_absent_from_checked_live_stacks": True,
        "synthetic_cleanup_owner_switch_probe_recorded": True,
        "export_cleanup_disabled_window_for_accepted_artifact_stays_missing": True,
    }
    assert summary["checks"]["export_cleanup_disabled_window_candidate"] == {
        "fresh_cleanup_owner_export_cleanup_disabled_candidate_ready": True,
        "candidate_keeps_published_acceptance_boundary_unready": True,
        "candidate_nonclaims_preserve_export_packet_boundary": True,
    }
    assert summary["backup_export_packet_current"] == {
        "backup_export_packet_current_summary_ready": False,
        "current_stop_line_ready": False,
        "partial_packet_boundary_preserved": False,
        "artifact_matrix_boundary_preserved": False,
        "packet_nonclaims_preserved": False,
    }
    assert summary["export_cleanup_disabled_window_current"] == {
        "export_cleanup_disabled_window_current_summary_ready": False,
        "fresh_candidate_ready": False,
        "published_vs_fresh_boundary_ready": False,
        "same_published_artifact_ready": False,
        "packet_boundary_preserved": False,
        "export_cleanup_path_packet_ready": False,
    }


def test_backup_export_packet_current_summary_is_evidence_only_not_base_stop_line():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_cleanup_handoff_backup_packet_truth.py`",
            "`removed_cleanup_handoff_backup_packet_truth.py`",
            1,
        ),
        backup_export_packet_summary=_backup_export_packet_current_summary(),
    )

    assert summary["backup_export_packet_current"] == {
        "backup_export_packet_current_summary_ready": True,
        "current_stop_line_ready": True,
        "partial_packet_boundary_preserved": True,
        "artifact_matrix_boundary_preserved": True,
        "packet_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["docs_index_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_backup_export_packet_truth_ready"] is False


def test_backup_export_packet_current_summary_rejects_export_cleanup_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        backup_export_packet_summary=_backup_export_packet_current_summary(
            stop_line_overrides={"export_artifact_cleanup_path_packet_ready": True}
        ),
    )

    assert summary["backup_export_packet_current"][
        "partial_packet_boundary_preserved"
    ] is False
    assert summary["backup_export_packet_current"][
        "backup_export_packet_current_summary_ready"
    ] is False


def test_backup_export_packet_current_summary_rejects_matrix_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        backup_export_packet_summary=_backup_export_packet_current_summary(
            matrix_overrides={
                "export_artifact": {"artifact_class_cleanup_handoff_ready": True}
            }
        ),
    )

    assert summary["backup_export_packet_current"][
        "artifact_matrix_boundary_preserved"
    ] is False
    assert summary["backup_export_packet_current"][
        "backup_export_packet_current_summary_ready"
    ] is False


def test_backup_export_packet_current_summary_rejects_overclaiming_nonclaims():
    module = _load_module()
    summary = _summary(
        module,
        backup_export_packet_summary=_backup_export_packet_current_summary(
            non_claims=["global cleanup-handoff readiness"],
            conclusion="Backup/export packet completes global cleanup handoff.",
        ),
    )

    assert summary["backup_export_packet_current"][
        "packet_nonclaims_preserved"
    ] is False
    assert summary["backup_export_packet_current"][
        "backup_export_packet_current_summary_ready"
    ] is False


def _export_cleanup_disabled_window_current_summary(
    *,
    stop_line_overrides: dict | None = None,
    evidence_boundary_overrides: dict | None = None,
    non_claims: list[str] | None = None,
) -> dict:
    stop_line = {
        "fresh_local_export_cleanup_disabled_window_candidate_ready": True,
        "published_export_stop_writing_acceptance_ready": False,
        "same_accepted_export_cleanup_disabled_window_ready": False,
        "export_artifact_cleanup_path_packet_ready": False,
        "cleanup_handoff_evaluator_packet_ready": False,
        "phase_e_complete": False,
        "python_retirement": False,
    }
    if stop_line_overrides:
        stop_line.update(stop_line_overrides)
    evidence_boundary = {
        "fresh_candidate_role": "fresh_local_export_cleanup_disabled_window_candidate",
        "fresh_candidate_job_id": "decabf85-7335-4b38-be0a-cfaefeb9fe49",
        "fresh_candidate_filename": "decabf85-7335-4b38-be0a-cfaefeb9fe49.tar.gz",
        "fresh_candidate_size_bytes": 746,
        "published_acceptance_role": (
            "published rust-only exact-match export stop-writing acceptance"
        ),
        "published_acceptance_ready": True,
        "published_accepted_job_id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
        "published_accepted_filename": (
            "dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz"
        ),
        "published_accepted_size_bytes": 747,
        "fresh_candidate_matches_published_acceptance": False,
        "fresh_candidate_is_distinct_from_published_acceptance": True,
        "packet_boundary": (
            "A fresh candidate can prove only the fresh cleanup-disabled path. It "
            "cannot populate the published accepted export artifact cleanup-path row "
            "unless it matches the published accepted job, filename, and size."
        ),
    }
    if evidence_boundary_overrides:
        evidence_boundary.update(evidence_boundary_overrides)
    return {
        "checks": {
            "fresh_local_smoke_export_completed": True,
            "same_export_artifact_found_on_shared_storage": True,
            "process_level_cleanup_owner_switch_enabled": True,
            "accepted_export_existed_before_cleanup_window": True,
            "cleanup_owner_skip_deleted_zero_with_keep_zero": True,
            "accepted_export_remained_after_cleanup_window": True,
            "accepted_export_size_unchanged": True,
            "export_list_entry_preserved_after_cleanup_window": True,
            "export_download_preserved_after_cleanup_window": True,
        },
        "evidence_boundary": evidence_boundary,
        "stop_line": stop_line,
        "non_claims": non_claims
        or [
            "not published export stop-writing acceptance",
            "not the published accepted export artifact cleanup-disabled-window proof",
            "not Python old-owner stop-writing proof",
            "not global cleanup-handoff readiness",
            "not storage/artifact ownership handoff",
            "not external storage sign-off",
            "not route-owner manifest storage flip",
            "not Phase E completion",
            "not Python retirement",
        ],
    }


def test_export_cleanup_disabled_current_boundary_is_evidence_only():
    module = _load_module()
    summary = _summary(
        module,
        export_cleanup_disabled_window_current_summary=(
            _export_cleanup_disabled_window_current_summary()
        ),
    )

    assert summary["export_cleanup_disabled_window_current"] == {
        "export_cleanup_disabled_window_current_summary_ready": True,
        "fresh_candidate_ready": True,
        "published_vs_fresh_boundary_ready": True,
        "same_published_artifact_ready": False,
        "packet_boundary_preserved": True,
        "export_cleanup_path_packet_ready": False,
    }
    assert summary["stop_line"]["export_artifact_cleanup_path_packet_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_backup_export_packet_truth_ready"] is True


def test_export_cleanup_disabled_current_boundary_accepts_same_published_artifact_only():
    module = _load_module()
    summary = _summary(
        module,
        export_cleanup_disabled_window_current_summary=(
            _export_cleanup_disabled_window_current_summary(
                stop_line_overrides={
                    "published_export_stop_writing_acceptance_ready": True,
                    "same_accepted_export_cleanup_disabled_window_ready": True,
                    "export_artifact_cleanup_path_packet_ready": True,
                },
                evidence_boundary_overrides={
                    "fresh_candidate_job_id": "dec6b422-735a-4eb3-9287-f7130923f9e9",
                    "fresh_candidate_filename": "dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz",
                    "fresh_candidate_size_bytes": 747,
                    "fresh_candidate_matches_published_acceptance": True,
                    "fresh_candidate_is_distinct_from_published_acceptance": False,
                    "packet_boundary": (
                        "This is the same published accepted export artifact cleanup-disabled-window proof; "
                        "it can populate the export_artifact cleanup-path row but remains below global handoff."
                    ),
                },
                non_claims=[
                    "not global cleanup-handoff readiness",
                    "not storage/artifact ownership handoff",
                    "not external storage sign-off",
                    "not route-owner manifest storage flip",
                    "not Phase E completion",
                    "not Python retirement",
                ],
            )
        ),
    )

    assert summary["export_cleanup_disabled_window_current"] == {
        "export_cleanup_disabled_window_current_summary_ready": True,
        "fresh_candidate_ready": True,
        "published_vs_fresh_boundary_ready": False,
        "same_published_artifact_ready": True,
        "packet_boundary_preserved": True,
        "export_cleanup_path_packet_ready": True,
    }
    assert summary["stop_line"]["export_artifact_cleanup_path_packet_ready"] is True
    assert summary["stop_line"]["cleanup_handoff_evaluator_packet_ready"] is False
    export_row = summary["expected_artifact_class_evidence"][1]
    assert export_row == {
        "artifact_class": "export_artifact",
        "rust_write_ready": True,
        "rust_discover_or_serve_ready": True,
        "old_owner_stop_writing_ready": True,
        "old_cleanup_path_disabled_ready": True,
        "no_duplicate_deletion_or_orphan_ready": True,
        "artifact_class_cleanup_handoff_ready": True,
    }
    assert "not global cleanup-handoff readiness" in summary["non_claims"]


def test_export_cleanup_disabled_current_boundary_rejects_packet_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        export_cleanup_disabled_window_current_summary=(
            _export_cleanup_disabled_window_current_summary(
                stop_line_overrides={"export_artifact_cleanup_path_packet_ready": True}
            )
        ),
    )

    assert summary["export_cleanup_disabled_window_current"][
        "packet_boundary_preserved"
    ] is False
    assert summary["export_cleanup_disabled_window_current"][
        "export_cleanup_disabled_window_current_summary_ready"
    ] is False


def test_backup_packet_truth_fails_when_stop_writing_scope_does_not_match_rollback():
    module = _load_module()
    rollback = module._read_json(module.BACKUP_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT)
    rollback["accepted_backup_artifact"]["job_id"] = (
        "00000000-0000-0000-0000-00000000ffff"
    )
    summary = _summary(
        module,
        backup_same_artifact_python_rollback_summary=rollback,
    )

    assert (
        summary["checks"]["backup_evidence_alignment"][
            "same_artifact_python_rollback_matches_backup_scope"
        ]
        is False
    )
    assert summary["stop_line"]["cleanup_handoff_backup_export_packet_truth_ready"] is False


def test_backup_export_packet_truth_fails_when_export_scope_does_not_match_rollback():
    module = _load_module()
    rollback = module._read_json(module.EXPORT_SAME_ARTIFACT_PYTHON_ROLLBACK_AUDIT)
    rollback["accepted_export_artifact"]["job_id"] = (
        "00000000-0000-0000-0000-00000000eeee"
    )
    summary = _summary(
        module,
        export_same_artifact_python_rollback_summary=rollback,
    )

    assert (
        summary["checks"]["export_evidence_alignment"][
            "same_artifact_python_rollback_matches_export_scope"
        ]
        is False
    )
    assert summary["stop_line"]["cleanup_handoff_backup_export_packet_truth_ready"] is False


def test_backup_export_packet_truth_fails_when_export_cleanup_gap_is_overclaimed():
    module = _load_module()
    precheck = module._read_json(module.EXPORT_CLEANUP_DISABLED_WINDOW_LIVE_PRECHECK)
    precheck["stop_line"]["export_cleanup_disabled_window_for_accepted_artifact_ready"] = True
    summary = _summary(
        module,
        export_cleanup_disabled_window_live_precheck_summary=precheck,
    )

    assert (
        summary["checks"]["export_cleanup_disabled_window_gap"][
            "export_cleanup_disabled_window_for_accepted_artifact_stays_missing"
        ]
        is False
    )
    assert summary["stop_line"]["cleanup_handoff_backup_export_packet_truth_ready"] is False


def test_backup_export_packet_truth_fails_when_fresh_export_cleanup_candidate_overclaims():
    module = _load_module()
    candidate = module._read_json(module.EXPORT_CLEANUP_DISABLED_WINDOW_FRESH_CANDIDATE)
    candidate["stop_line"]["export_artifact_cleanup_path_packet_ready"] = True
    summary = _summary(
        module,
        export_cleanup_disabled_window_fresh_candidate_summary=candidate,
    )

    assert (
        summary["checks"]["export_cleanup_disabled_window_candidate"][
            "candidate_keeps_published_acceptance_boundary_unready"
        ]
        is False
    )
    assert summary["stop_line"]["cleanup_handoff_backup_export_packet_truth_ready"] is False


def test_backup_packet_truth_fails_when_docs_do_not_index_nonclaim():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "cleanup-owner export cleanup-disabled candidate",
            "published export cleanup handoff completion",
        ),
    )

    assert summary["stop_line"]["docs_index_ready"] is False
    assert summary["stop_line"]["cleanup_handoff_backup_export_packet_truth_ready"] is False
