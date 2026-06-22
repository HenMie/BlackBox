from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "materialize_backend_rust_storage_approval_current.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_storage_approval_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _rust_probe_summary(module):
    return {
        "summary_kind": "storage_approval_readiness",
        "storage_approval_verdict": None,
        "storage_approval_current_verdict": {
            "storage_approval_verdict_ready": False,
            "storage_approval_verdict_field_shape_ready": False,
            "storage_approval_verdict_nonclaims_preserved": True,
        },
        "required_approved_artifact_classes": list(
            module.REQUIRED_APPROVED_ARTIFACT_CLASSES
        ),
        "missing_approved_artifact_classes": list(
            module.REQUIRED_APPROVED_ARTIFACT_CLASSES
        ),
        "non_claims": [
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove live cleanup handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
        "stop_line": {
            "storage_approval_readiness_truth_ready": True,
            "storage_approval_verdict_ready": False,
            "cleanup_handoff_evidence_summary_ready": False,
            "route_owner_manifest_storage_flip_ready": False,
            "storage_artifact_handoff_ready": False,
            "broad_api_cutover_ready": False,
            "python_retirement_ready": True,
        },
        "owner_boundary": "Storage approval readiness below storage/artifact handoff authority",
        "materializer_stop_line": (
            "Storage approval readiness is approval-chain evidence only: it can bind "
            "an external storage approval verdict to cleanup handoff summary, route-owner "
            "manifest storage flip, and storage migration ADR references, but it does not "
            "transfer storage/artifact ownership, prove live cleanup handoff, broaden /api, "
            "complete Phase E, or retire Python."
        ),
    }


def _current_source_refs():
    return {
        "cleanup_handoff_current": ".omx/artifacts/cleanup-handoff-current/summary.json",
        "restore_manifest_storage_flip_current": (
            ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
        ),
        "storage_migration_adr_approval_current": (
            ".omx/artifacts/storage-migration-adr-approval-current/summary.json"
        ),
        "storage_handoff_dependency_blockers_current": (
            ".omx/artifacts/storage-handoff-dependency-blockers-current/summary.json"
        ),
        "storage_artifact_handoff_current": (
            ".omx/artifacts/storage-artifact-handoff-current/summary.json"
        ),
        "storage_handoff_approval_request_current": (
            ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
        ),
    }


def _current_source_summaries():
    return {
        "cleanup_handoff_current": {
            "summary_kind": "cleanup_handoff_current",
            "current_binding_ready": True,
            "cleanup_handoff_evidence_candidate_packet": {
                "candidate_packet_shape_ready": True,
                "candidate_packet_accepted": False,
                "candidate_packet_not_accepted": True,
            },
            "checks": {
                "cleanup_handoff_evidence_candidate_packet_shape_bound": True,
                "cleanup_handoff_evidence_candidate_packet_not_accepted": True,
            },
            "stop_line": {
                "cleanup_handoff_evidence_ready": False,
                "live_cleanup_handoff_ready": False,
                "storage_artifact_handoff_ready": False,
                "python_retirement_ready": True,
            },
            "non_claims": [
                "It does not prove live cleanup handoff.",
                "It does not prove storage/artifact handoff.",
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
                "approval_review_closure_ready": False,
                "phase5_completion_ready": False,
                "python_retirement_ready": False,
            },
        },
        "storage_handoff_dependency_blockers_current": {
            "summary_kind": "storage_handoff_dependency_blockers_current",
            "current_binding_ready": True,
            "dependency_rows": [
                {"id": "storage_migration_adr_approval", "status": "ready"},
                {"id": "storage_approval_verdict", "status": "blocked_current"},
            ],
            "stop_line": {
                "storage_handoff_dependency_blockers_current_ready": True,
                "storage_migration_adr_approval_ready": True,
                "cleanup_handoff_evidence_summary_ready": False,
                "route_owner_manifest_storage_flip_ready": False,
                "storage_approval_verdict_ready": False,
                "storage_artifact_handoff_ready": False,
                "approval_review_closure_ready": False,
                "phase5_completion_ready": False,
                "python_retirement_ready": True,
            },
        },
        "storage_artifact_handoff_current": {
            "summary_kind": "storage_artifact_handoff_current",
            "current_binding_ready": True,
            "stop_line": {
                "storage_artifact_handoff_ready": False,
                "cleanup_handoff_evidence_summary_ready": False,
                "route_owner_manifest_storage_flip_ready": False,
                "storage_approval_verdict_ready": False,
                "rollback_discoverability_ready": True,
                "approval_review_closure_ready": False,
                "phase5_completion_ready": False,
                "python_retirement_ready": True,
            },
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


def _summary(module, rust_probe_summary=None):
    return module.build_summary(
        rust_probe_summary=(
            _rust_probe_summary(module) if rust_probe_summary is None else rust_probe_summary
        ),
        source_ref="unit fixture",
        current_source_summaries=_current_source_summaries(),
        current_source_refs=_current_source_refs(),
    )


def test_storage_approval_current_materializes_blocked_binding_only():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "storage_approval_current"
    assert summary["rust_readiness_summary_kind"] == "storage_approval_readiness"
    assert summary["current_binding_ready"] is True
    assert summary["storage_approval_current_ready"] is False
    assert all(summary["checks"].values())
    assert summary["storage_approval_verdict"] is None
    packet = summary["storage_approval_verdict_candidate_packet"]
    assert packet["packet_kind"] == "storage_approval_verdict_candidate_packet"
    assert packet["candidate_packet_shape_ready"] is True
    assert packet["candidate_packet_accepted"] is False
    assert packet["candidate_packet_not_accepted"] is True
    assert packet["candidate_packet_checks"][
        "storage_handoff_dependency_blockers_bound"
    ] is True
    assert summary["checks"][
        "storage_approval_verdict_candidate_packet_shape_bound"
    ] is True
    assert summary["checks"][
        "storage_approval_verdict_candidate_packet_not_accepted"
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
    assert packet["candidate_refs"]["storage_handoff_approval_request_ref"] == (
        ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
    )
    assert (
        packet["candidate_packet_checks"][
            "storage_handoff_approval_request_bound_but_not_accepted"
        ]
        is True
    )
    assert summary["stop_line"] == {
        "storage_approval_readiness_truth_ready": True,
        "storage_approval_verdict_ready": False,
        "cleanup_handoff_evidence_summary_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_api_cutover_ready": False,
        "python_retirement_ready": True,
    }
    assert set(summary["missing_approved_artifact_classes"]) == set(
        module.REQUIRED_APPROVED_ARTIFACT_CLASSES
    )
    assert "It does not prove Python retirement." in summary["non_claims"]
    assert "production Python retirement context is ready" in summary["conclusion"]
    assert "candidate" in packet["blocker_reason"]


def test_storage_approval_current_rejects_bound_verdict_overclaim():
    module = _load_module()
    rust_probe_summary = _rust_probe_summary(module)
    rust_probe_summary["storage_approval_verdict"] = {"verdict": "approved"}
    rust_probe_summary["storage_approval_current_verdict"][
        "storage_approval_verdict_ready"
    ] = True
    rust_probe_summary["stop_line"]["storage_approval_verdict_ready"] = True

    summary = _summary(module, rust_probe_summary=rust_probe_summary)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["storage_approval_verdict_absent"] is False
    assert summary["storage_approval_current_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False


def test_storage_approval_current_rejects_ready_placeholder_dependency_refs():
    module = _load_module()
    rust_probe_summary = _rust_probe_summary(module)
    rust_probe_summary["storage_approval_verdict"] = {
        "external_storage_approver_identity": "storage-reviewer",
        "verdict": "approved",
        "verdict_date": "2026-06-02",
        "approved_artifact_classes": list(module.REQUIRED_APPROVED_ARTIFACT_CLASSES),
        "cleanup_handoff_summary_ref": "cleanup-handoff/summary.json",
        "route_owner_manifest_storage_flip_ref": (
            ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
        ),
        "storage_migration_adr_approval_ref": (
            "docs/backend-rust/storage-migration-adr-template.md"
        ),
        "remaining_preconditions": [],
        "owner_handoff_claimed": False,
    }
    rust_probe_summary["storage_approval_current_verdict"][
        "storage_approval_verdict_ready"
    ] = True
    rust_probe_summary["stop_line"]["storage_approval_verdict_ready"] = True
    rust_probe_summary["stop_line"]["cleanup_handoff_evidence_summary_ready"] = True
    rust_probe_summary["stop_line"]["route_owner_manifest_storage_flip_ready"] = True

    summary = _summary(module, rust_probe_summary=rust_probe_summary)

    assert summary["current_binding_ready"] is False
    assert (
        summary["checks"]["ready_verdict_dependency_refs_are_artifact_summaries"]
        is False
    )
    assert summary["storage_approval_current_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_storage_approval_current_rejects_manifest_flip_overclaim():
    module = _load_module()
    rust_probe_summary = _rust_probe_summary(module)
    rust_probe_summary["stop_line"]["route_owner_manifest_storage_flip_ready"] = True

    summary = _summary(module, rust_probe_summary=rust_probe_summary)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["route_owner_manifest_storage_flip_still_blocked"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_storage_approval_current_rejects_missing_required_artifact_classes():
    module = _load_module()
    rust_probe_summary = _rust_probe_summary(module)
    rust_probe_summary["missing_approved_artifact_classes"] = []

    summary = _summary(module, rust_probe_summary=rust_probe_summary)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["all_required_artifact_classes_still_missing"] is False


def test_storage_approval_current_rejects_unbound_dependency_blocker_candidate_source():
    module = _load_module()
    sources = _current_source_summaries()
    sources["storage_handoff_dependency_blockers_current"]["current_binding_ready"] = False

    summary = module.build_summary(
        rust_probe_summary=_rust_probe_summary(module),
        source_ref="unit fixture",
        current_source_summaries=sources,
        current_source_refs=_current_source_refs(),
    )

    assert summary["current_binding_ready"] is True
    packet = summary["storage_approval_verdict_candidate_packet"]
    assert packet["candidate_packet_shape_ready"] is True
    assert (
        packet["candidate_packet_checks"]["storage_handoff_dependency_blockers_bound"]
        is False
    )
    assert (
        summary["checks"]["storage_approval_verdict_candidate_packet_shape_bound"]
        is True
    )
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_storage_approval_current_rejects_accepted_approval_request_overclaim():
    module = _load_module()
    sources = _current_source_summaries()
    request = sources["storage_handoff_approval_request_current"]
    request["approval_request_packet"]["candidate_request_accepted"] = True
    request["approval_request_packet"]["candidate_request_not_accepted"] = False

    summary = module.build_summary(
        rust_probe_summary=_rust_probe_summary(module),
        source_ref="unit fixture",
        current_source_summaries=sources,
        current_source_refs=_current_source_refs(),
    )

    assert summary["current_binding_ready"] is False
    assert (
        summary["request_checks"]["storage_handoff_approval_request_current_bound"]
        is False
    )
    assert (
        summary["checks"]["storage_handoff_approval_request_not_accepted"] is False
    )
    assert (
        summary["storage_approval_verdict_candidate_packet"][
            "candidate_packet_checks"
        ]["storage_handoff_approval_request_bound_but_not_accepted"]
        is False
    )
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True
