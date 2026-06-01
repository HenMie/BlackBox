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
    }
    payload.update(overrides)
    return module.build_summary(**payload)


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
