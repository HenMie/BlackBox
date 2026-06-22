from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_cleanup_handoff_current.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_cleanup_handoff_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _rust_probe_summary(module):
    artifact_status = {
        "rust_write_ready": True,
        "rust_discover_or_serve_ready": True,
        "old_owner_stop_writing_ready": True,
        "old_cleanup_path_disabled_ready": True,
        "no_duplicate_deletion_or_orphan_ready": True,
        "rollback_discoverability_after_real_handoff_ready": True,
        "artifact_class_cleanup_handoff_ready": True,
        "evidence_ref": "typed prerequisite evidence",
    }
    return {
        "artifact_class_evidence": {
            artifact_class: dict(artifact_status)
            for artifact_class in module.REQUIRED_ARTIFACT_CLASSES
        },
        "old_cleanup_path_disabled_observations": [
            {
                "artifact_class": artifact_class,
                "old_cleanup_disabled_evidence_ref": (
                    f"{artifact_class} old-cleaner disabled evidence"
                ),
                "no_duplicate_deletion_or_orphan_evidence_ref": (
                    f"{artifact_class} duplicate/orphan safety evidence"
                ),
            }
            for artifact_class in module.REQUIRED_ARTIFACT_CLASSES
        ],
        "rollback_discoverability_after_real_handoff_ref": "",
        "external_storage_signoff_verdict_ref": "",
        "route_owner_manifest_storage_flip_ref": "",
        "storage_migration_adr_approval_ref": "",
        "non_claims": [
            "It does not prove live cleanup handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove route-owner transfer.",
            "It does not prove broad public /api cutover.",
            "It does not prove media/generated-image owner transfer.",
            "It does not prove restore/import execution ownership.",
            "It does not prove Python retirement.",
        ],
        "stop_line": {
            "all_artifact_classes_cleanup_handoff_ready": True,
            "old_cleanup_path_disabled_ready": True,
            "rollback_discoverability_after_real_handoff_ready": False,
            "external_storage_signoff_verdict_ready": False,
            "route_owner_manifest_storage_flip_ready": False,
            "storage_migration_adr_approval_ready": False,
            "cleanup_handoff_evidence_ready": False,
            "live_cleanup_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "broad_api_cutover_ready": False,
            "python_retirement_ready": True,
        },
        "owner_boundary": "Cleanup current summary evidence below live cleanup/storage handoff authority",
        "materializer_stop_line": (
            "Cleanup handoff current summary is Rust materialized blocker/evidence "
            "shape only: it can bind all-class cleanup prerequisite evidence to "
            "external sign-off, route-owner manifest storage flip, and storage "
            "migration ADR references, but it does not execute cleanup, disable "
            "Python cleanup, transfer live cleanup authority, complete storage/artifact "
            "handoff, broaden /api, or retire Python."
        ),
    }


def _current_source_summaries():
    return {
        "narrow_rollback_current": {
            "summary_kind": "narrow_rollback_current",
            "current_binding_ready": True,
            "checks": {"narrow_rollback_nonclaims_preserved": True},
            "stop_line": {
                "narrow_rollback_truth_ready": True,
                "route_owner_rollback_signoff_approved": False,
                "storage_artifact_handoff_ready": False,
                "python_retirement_ready": False,
            },
            "non_claims": ["It does not prove Python retirement."],
        },
        "restore_external_storage_signoff_current": {
            "summary_kind": "restore_external_storage_signoff_current",
            "current_binding_ready": True,
            "stop_line": {
                "external_storage_signoff_for_restore_transfer_shape_ready": True,
                "external_storage_signoff_for_restore_transfer_ready": False,
                "external_storage_signoff_verdict_ready": False,
                "storage_artifact_handoff_ready": False,
                "python_retirement_ready": True,
            },
            "non_claims": [
                "It does not prove external approver sign-off.",
                "It does not prove external storage sign-off.",
                "It does not prove storage/artifact ownership handoff.",
                "It does not prove Python retirement.",
            ],
        },
        "restore_manifest_storage_flip_current": {
            "summary_kind": "restore_manifest_storage_flip_current",
            "current_binding_ready": True,
            "checks": {"manifest_flip_candidate_packet_shape_bound": True},
            "stop_line": {
                "route_owner_manifest_restore_storage_flip_shape_ready": True,
                "route_owner_manifest_restore_storage_flip_ready": False,
                "storage_artifact_handoff_ready": False,
                "python_retirement_ready": True,
            },
            "non_claims": [
                "It does not prove route-owner manifest storage flip.",
                "It does not prove storage/artifact ownership handoff.",
                "It does not prove Python retirement.",
            ],
        },
        "storage_migration_adr_approval_current": {
            "summary_kind": "storage_migration_adr_approval_current",
            "current_binding_ready": True,
            "stop_line": {
                "storage_migration_adr_approval_ready": True,
                "external_storage_signoff_verdict_ready": False,
                "route_owner_manifest_storage_flip_ready": False,
                "cleanup_handoff_evidence_summary_ready": False,
                "storage_artifact_handoff_ready": False,
                "phase5_completion_ready": False,
                "python_retirement_ready": False,
            },
            "non_claims": ["It does not prove Python retirement."],
        },
        "storage_approval_current": {
            "summary_kind": "storage_approval_current",
            "current_binding_ready": True,
            "stop_line": {
                "storage_approval_verdict_ready": False,
                "cleanup_handoff_evidence_summary_ready": False,
                "route_owner_manifest_storage_flip_ready": False,
                "storage_artifact_handoff_ready": False,
                "python_retirement_ready": True,
            },
            "non_claims": ["It does not prove Python retirement."],
        },
        "storage_artifact_handoff_current": {
            "summary_kind": "storage_artifact_handoff_current",
            "current_binding_ready": True,
            "stop_line": {
                "cleanup_handoff_evidence_summary_ready": False,
                "route_owner_manifest_storage_flip_ready": False,
                "storage_approval_verdict_ready": False,
                "rollback_discoverability_ready": False,
                "storage_artifact_handoff_ready": False,
            },
            "non_claims": ["It does not prove Python retirement."],
        },
        "storage_handoff_approval_request_current": {
            "summary_kind": "storage_handoff_approval_request_current",
            "current_binding_ready": True,
            "storage_handoff_approval_request_current_ready": True,
            "approval_request_packet": {
                "packet_kind": "storage_handoff_approval_request_packet",
                "candidate_request_ready": True,
                "candidate_request_accepted": False,
                "candidate_request_not_accepted": True,
            },
            "checks": {
                "final_stop_lines_preserved": True,
            },
            "stop_line": {
                "storage_handoff_approval_request_current_ready": True,
                "candidate_request_ready": True,
                "external_storage_signoff_verdict_ready": False,
                "route_owner_manifest_storage_flip_ready": False,
                "cleanup_handoff_evidence_summary_ready": False,
                "storage_approval_verdict_ready": False,
                "approval_review_closure_ready": False,
                "storage_artifact_handoff_ready": False,
                "phase5_completion_ready": False,
                "python_retirement_ready": True,
            },
        },
    }


def _current_source_refs():
    return {
        "narrow_rollback_current": ".omx/artifacts/narrow-rollback-current/summary.json",
        "restore_external_storage_signoff_current": (
            ".omx/artifacts/restore-external-storage-signoff-current/summary.json"
        ),
        "restore_manifest_storage_flip_current": (
            ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
        ),
        "storage_migration_adr_approval_current": (
            ".omx/artifacts/storage-migration-adr-approval-current/summary.json"
        ),
        "storage_approval_current": ".omx/artifacts/storage-approval-current/summary.json",
        "storage_artifact_handoff_current": (
            ".omx/artifacts/storage-artifact-handoff-current/summary.json"
        ),
        "storage_handoff_approval_request_current": (
            ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
        ),
    }


def _summary(module, rust_probe_summary=None):
    return module.build_summary(
        rust_probe_summary=(
            _rust_probe_summary(module)
            if rust_probe_summary is None
            else rust_probe_summary
        ),
        source_ref="unit fixture",
        current_source_summaries=_current_source_summaries(),
        current_source_refs=_current_source_refs(),
    )


def _summary_with_sources(module, *, current_source_summaries):
    return module.build_summary(
        rust_probe_summary=_rust_probe_summary(module),
        source_ref="unit fixture",
        current_source_summaries=current_source_summaries,
        current_source_refs=_current_source_refs(),
    )


def test_cleanup_handoff_current_materializes_blocked_current_binding_only():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "cleanup_handoff_current"
    assert summary["current_binding_ready"] is True
    assert summary["cleanup_handoff_current_ready"] is False
    assert all(summary["checks"].values())
    packet = summary["cleanup_handoff_evidence_candidate_packet"]
    assert packet["candidate_packet_shape_ready"] is True
    assert packet["candidate_packet_accepted"] is False
    assert packet["candidate_packet_not_accepted"] is True
    assert packet["candidate_packet_checks"][
        "external_signoff_shape_bound_but_verdict_absent"
    ] is True
    assert packet["candidate_packet_checks"][
        "manifest_flip_candidate_shape_bound_but_not_accepted"
    ] is True
    assert summary["checks"][
        "cleanup_handoff_evidence_candidate_packet_shape_bound"
    ] is True
    assert summary["checks"][
        "cleanup_handoff_evidence_candidate_packet_not_accepted"
    ] is True
    assert summary["request_checks"] == {
        "storage_handoff_approval_request_current_bound": True,
        "storage_handoff_approval_request_ref_shape_ready": True,
        "candidate_request_ready": True,
        "candidate_request_accepted": False,
        "candidate_request_not_accepted": True,
        "candidate_request_not_overaccepted": True,
        "storage_handoff_approval_request_preserves_final_stop_lines": True,
    }
    assert summary["checks"]["storage_handoff_approval_request_current_bound"] is True
    assert summary["checks"]["storage_handoff_approval_request_not_accepted"] is True
    assert (
        summary["checks"]["storage_handoff_approval_request_not_overaccepted"] is True
    )
    assert (
        summary["checks"][
            "storage_handoff_approval_request_preserves_final_stop_lines"
        ]
        is True
    )
    assert (
        packet["candidate_packet_checks"][
            "storage_handoff_approval_request_bound_but_not_accepted"
        ]
        is True
    )
    assert packet["storage_handoff_approval_request_current"][
        "storage_handoff_approval_request_current_bound"
    ] is True
    assert set(summary["artifact_class_evidence"]) == set(
        module.REQUIRED_ARTIFACT_CLASSES
    )
    assert summary["stop_line"] == {
        "all_artifact_classes_cleanup_handoff_ready": True,
        "old_cleanup_path_disabled_ready": True,
        "rollback_discoverability_after_real_handoff_ready": False,
        "external_storage_signoff_verdict_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "storage_migration_adr_approval_ready": False,
        "cleanup_handoff_evidence_ready": False,
        "live_cleanup_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_api_cutover_ready": False,
        "python_retirement_ready": True,
    }
    assert "It does not prove restore/runtime scheduler handoff." in summary[
        "non_claims"
    ]
    assert "It does not prove Phase 5 completion." in summary["non_claims"]
    assert "candidate cleanup handoff evidence packet" in summary["conclusion"]
    assert "storage-handoff approval context" in summary["conclusion"]
    assert "production Python retirement context is ready" in summary["conclusion"]


def test_cleanup_handoff_current_rejects_downstream_ref_overclaim():
    module = _load_module()
    rust_probe_summary = _rust_probe_summary(module)
    rust_probe_summary["rollback_discoverability_after_real_handoff_ref"] = (
        "post-handoff rollback packet"
    )
    rust_probe_summary["stop_line"][
        "rollback_discoverability_after_real_handoff_ready"
    ] = True

    summary = _summary(module, rust_probe_summary=rust_probe_summary)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["rollback_discoverability_ref_gate_bound"] is False
    assert summary["stop_line"]["live_cleanup_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_cleanup_handoff_current_rejects_ready_placeholder_dependency_ref():
    module = _load_module()
    rust_probe_summary = _rust_probe_summary(module)
    rust_probe_summary["external_storage_signoff_verdict_ref"] = (
        "approved external storage signoff verdict"
    )
    rust_probe_summary["stop_line"]["external_storage_signoff_verdict_ready"] = True

    summary = _summary(module, rust_probe_summary=rust_probe_summary)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["external_signoff_ref_gate_bound"] is False
    assert summary["stop_line"]["cleanup_handoff_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_cleanup_handoff_current_accepts_repo_local_storage_migration_adr_ref_only():
    module = _load_module()
    rust_probe_summary = _rust_probe_summary(module)
    rust_probe_summary["storage_migration_adr_approval_ref"] = (
        ".omx/artifacts/storage-migration-adr-approval-current/summary.json"
    )
    rust_probe_summary["stop_line"]["storage_migration_adr_approval_ready"] = True

    summary = _summary(module, rust_probe_summary=rust_probe_summary)

    assert summary["current_binding_ready"] is True
    assert summary["checks"]["storage_migration_adr_approval_ref_gate_bound"] is True
    assert summary["stop_line"]["storage_migration_adr_approval_ready"] is True
    assert summary["stop_line"]["cleanup_handoff_evidence_ready"] is False
    assert summary["stop_line"]["live_cleanup_handoff_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_cleanup_handoff_current_rejects_candidate_external_signoff_overclaim():
    module = _load_module()
    sources = _current_source_summaries()
    sources["restore_external_storage_signoff_current"]["stop_line"][
        "external_storage_signoff_verdict_ready"
    ] = True

    summary = _summary_with_sources(module, current_source_summaries=sources)

    packet = summary["cleanup_handoff_evidence_candidate_packet"]
    assert summary["current_binding_ready"] is True
    assert packet["candidate_packet_shape_ready"] is True
    assert packet["candidate_packet_checks"][
        "external_signoff_shape_bound_but_verdict_absent"
    ] is False
    assert summary["checks"][
        "cleanup_handoff_evidence_candidate_packet_shape_bound"
    ] is True
    assert summary["stop_line"]["cleanup_handoff_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_cleanup_handoff_current_rejects_accepted_approval_request_overclaim():
    module = _load_module()
    sources = _current_source_summaries()
    request = sources["storage_handoff_approval_request_current"]
    request["approval_request_packet"]["candidate_request_accepted"] = True
    request["approval_request_packet"]["candidate_request_not_accepted"] = False

    summary = _summary_with_sources(module, current_source_summaries=sources)

    packet = summary["cleanup_handoff_evidence_candidate_packet"]
    assert summary["current_binding_ready"] is False
    assert (
        summary["request_checks"]["storage_handoff_approval_request_current_bound"]
        is False
    )
    assert summary["checks"]["storage_handoff_approval_request_not_accepted"] is False
    assert packet["candidate_packet_shape_ready"] is False
    assert (
        packet["candidate_packet_checks"][
            "storage_handoff_approval_request_bound_but_not_accepted"
        ]
        is False
    )
    assert summary["stop_line"]["cleanup_handoff_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_cleanup_handoff_current_rejects_approval_request_stop_line_overclaim():
    module = _load_module()
    sources = _current_source_summaries()
    request = sources["storage_handoff_approval_request_current"]
    request["stop_line"]["cleanup_handoff_evidence_summary_ready"] = True

    summary = _summary_with_sources(module, current_source_summaries=sources)

    assert summary["current_binding_ready"] is False
    assert (
        summary["request_checks"][
            "storage_handoff_approval_request_preserves_final_stop_lines"
        ]
        is False
    )
    assert (
        summary["checks"][
            "storage_handoff_approval_request_preserves_final_stop_lines"
        ]
        is False
    )
    assert summary["stop_line"]["cleanup_handoff_evidence_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_cleanup_handoff_current_rejects_live_handoff_overclaim():
    module = _load_module()
    rust_probe_summary = _rust_probe_summary(module)
    rust_probe_summary["stop_line"]["live_cleanup_handoff_ready"] = True

    summary = _summary(module, rust_probe_summary=rust_probe_summary)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["live_cleanup_handoff_still_blocked"] is False
    assert summary["cleanup_handoff_current_ready"] is False


def test_cleanup_handoff_current_rejects_incomplete_artifact_class_binding():
    module = _load_module()
    rust_probe_summary = _rust_probe_summary(module)
    rust_probe_summary["artifact_class_evidence"] = copy.deepcopy(
        rust_probe_summary["artifact_class_evidence"]
    )
    rust_probe_summary["artifact_class_evidence"]["restore_artifact"][
        "old_cleanup_path_disabled_ready"
    ] = False

    summary = _summary(module, rust_probe_summary=rust_probe_summary)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["all_artifact_classes_cleanup_prereq_ready"] is False


def test_cleanup_handoff_current_backfills_repo_no_overclaim_nonclaims():
    module = _load_module()
    rust_probe_summary = _rust_probe_summary(module)
    rust_probe_summary["non_claims"] = ["It does not prove Python retirement."]

    summary = _summary(module, rust_probe_summary=rust_probe_summary)

    assert summary["current_binding_ready"] is True
    assert summary["checks"]["nonclaims_preserved"] is True
    assert "It does not prove storage/artifact handoff." in summary["non_claims"]
    assert "It does not prove Phase 5 completion." in summary["non_claims"]
