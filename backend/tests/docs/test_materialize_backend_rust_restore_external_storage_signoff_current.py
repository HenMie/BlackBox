from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "materialize_backend_rust_restore_external_storage_signoff_current.py"
)
AUTHORIZATION_REF = ".omx/artifacts/storage-handoff-human-authorization-current/summary.json"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_restore_external_storage_signoff_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _rust_probe_summary(module):
    def row(row_id: str):
        if row_id == "rollback_after_rust_restore_effects":
            return {
                "id": row_id,
                "ready": True,
                "ready_key": f"{row_id}_ready",
                "evidence_ref": (
                    ".omx/artifacts/restore-after-effects-rollback-current/"
                    "summary.json"
                ),
                "evidence_scope": (
                    "current restore-after-effects rollback packet only; not external "
                    "sign-off, manifest flip, restore runtime handoff, storage handoff, "
                    "or Python retirement"
                ),
            }
        return {
            "id": row_id,
            "ready": True,
            "ready_key": f"{row_id}_ready",
            "evidence_ref": f".omx/artifacts/{row_id}-current/summary.json",
            "evidence_scope": f"current {row_id} evidence only",
        }

    return {
        "summary_kind": "restore_external_storage_signoff_readiness",
        "dependency_rows": [row(row_id) for row_id in module.REQUIRED_DEPENDENCY_ROWS],
        "dependency_checks": {
            "required_dependency_rows_present": True,
            "dependency_rows_ready": True,
            "partial_restore_signoff_dependency_rows_ready": True,
            "rust_probe_rollback_after_effects_dependency_row_ready": True,
        },
        "signoff_verdict": None,
        "signoff_verdict_checks": {
            "signoff_verdict_present": False,
            "signoff_verdict_field_shape_ready": False,
            "signoff_verdict_nonclaims_preserved": True,
        },
        "non_claims": [
            "It does not prove external approver sign-off.",
            "It does not prove route-owner manifest storage flip.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
        "stop_line": {
            "restore_external_storage_signoff_readiness_truth_ready": True,
            "external_storage_signoff_for_restore_transfer_shape_ready": True,
            "external_storage_signoff_for_restore_transfer_ready": False,
            "external_storage_signoff_verdict_ready": False,
            "partial_restore_signoff_dependency_rows_ready": True,
            "official_restore_worker_image_proof_ready": True,
            "rust_restore_execution_effects_packet_ready": True,
            "same_effects_python_rollback_visibility_ready": True,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
            "route_owner_manifest_restore_storage_flip_ready": False,
            "rollback_after_rust_restore_effects_ready": False,
            "restore_runtime_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "broad_public_api_cutover_ready": False,
            "python_retirement_ready": True,
        },
        "owner_boundary": "Restore external storage sign-off remains below handoff authority",
        "materializer_stop_line": (
            "Restore external storage sign-off readiness is Rust materialized "
            "proof-shape evidence only: it can bind current restore dependency rows "
            "and an optional external approver verdict for restore transfer scope, "
            "but it does not execute restore/import, flip route-owner manifest storage "
            "fields, transfer restore runtime ownership, transfer storage/artifact "
            "ownership, broaden /api, or retire Python."
        ),
    }


def _rollback_after_effects_summary():
    return {
        "packet_kind": "restore_after_effects_rollback_current",
        "current_binding_ready": True,
        "restore_after_effects_gates": {
            "rollback_after_rust_restore_effects_ready": True,
        },
        "stop_line": {
            "restore_after_effects_rollback_current_ready": True,
            "rollback_after_rust_restore_effects_ready": True,
            "uploads_extraction_owner_transfer_ready": False,
            "external_storage_signoff_for_restore_transfer_ready": False,
            "route_owner_manifest_restore_storage_flip_ready": False,
            "restore_runtime_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "broad_public_api_cutover_ready": False,
            "phase5_completion_ready": False,
            "python_retirement_ready": False,
        },
        "non_claims": [
            "It proves only rollback after Rust restore effects for this source-bound restore drill.",
            "It does not prove uploads extraction owner transfer.",
            "It does not prove external storage sign-off.",
            "It does not prove route-owner manifest storage flip.",
            "It does not prove restore runtime handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Phase 5 completion.",
            "It does not prove Python retirement.",
        ],
    }


def _current_source_refs():
    return {
        "cleanup_handoff_current": ".omx/artifacts/cleanup-handoff-current/summary.json",
        "storage_handoff_dependency_blockers_current": (
            ".omx/artifacts/storage-handoff-dependency-blockers-current/summary.json"
        ),
        "storage_handoff_approval_request_current": (
            ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
        ),
        "storage_approval_current": ".omx/artifacts/storage-approval-current/summary.json",
        "restore_manifest_storage_flip_current": (
            ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
        ),
        "storage_artifact_handoff_current": (
            ".omx/artifacts/storage-artifact-handoff-current/summary.json"
        ),
    }


def _current_source_summaries(*, accepted_with_auth=False, module=None):
    sources = {
        "cleanup_handoff_current": {
            "summary_kind": "cleanup_handoff_current",
            "current_binding_ready": True,
            "external_storage_signoff_verdict_ref": "",
            "stop_line": {
                "external_storage_signoff_verdict_ready": False,
                "storage_artifact_handoff_ready": False,
                "python_retirement_ready": True,
            },
            "non_claims": [
                "It does not prove live cleanup handoff.",
                "It does not prove storage/artifact handoff.",
                "It does not prove Python retirement.",
            ],
        },
        "storage_handoff_dependency_blockers_current": {
            "summary_kind": "storage_handoff_dependency_blockers_current",
            "current_binding_ready": True,
            "dependency_rows": [
                {"id": "external_storage_signoff_verdict", "status": "blocked_current"},
                {"id": "storage_migration_adr_approval", "status": "ready"},
            ],
            "stop_line": {
                "storage_handoff_dependency_blockers_current_ready": True,
                "external_storage_signoff_verdict_ready": False,
                "storage_artifact_handoff_ready": False,
                "approval_review_closure_ready": False,
                "phase5_completion_ready": False,
                "python_retirement_ready": True,
            },
            "non_claims": [
                "It does not prove external storage sign-off.",
                "It does not prove storage/artifact ownership handoff.",
                "It does not prove Python retirement.",
            ],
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
            "non_claims": [
                "It does not prove external storage sign-off.",
                "It does not prove storage/artifact handoff.",
                "It does not prove Python retirement.",
            ],
        },
        "storage_approval_current": {
            "summary_kind": "storage_approval_current",
            "current_binding_ready": True,
            "storage_approval_verdict_candidate_packet": {
                "candidate_packet_shape_ready": True,
                "candidate_packet_accepted": False,
                "candidate_packet_not_accepted": True,
            },
            "stop_line": {
                "storage_approval_verdict_ready": False,
                "storage_artifact_handoff_ready": False,
                "python_retirement_ready": True,
            },
        },
        "restore_manifest_storage_flip_current": {
            "summary_kind": "restore_manifest_storage_flip_current",
            "current_binding_ready": True,
            "checks": {"manifest_flip_candidate_packet_shape_bound": True},
            "stop_line": {
                "route_owner_manifest_restore_storage_flip_ready": False,
                "storage_artifact_handoff_ready": False,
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
                "rollback_discoverability_ready": False,
            },
        },
    }
    if accepted_with_auth:
        assert module is not None
        auth = module.authorization_context(
            module._read_json(module.DEFAULT_AUTHORIZATION_CURRENT),
            source_ref=AUTHORIZATION_REF,
        )
        request = sources["storage_handoff_approval_request_current"]
        request["storage_handoff_human_authorization_current"] = auth
        request["approval_request_packet"]["candidate_request_accepted"] = True
        request["approval_request_packet"]["candidate_request_not_accepted"] = False
        request["stop_line"].update(
            {
                "candidate_request_accepted": True,
                "candidate_request_not_accepted": False,
                "external_storage_signoff_verdict_ready": True,
                "route_owner_manifest_storage_flip_ready": True,
                "cleanup_handoff_evidence_summary_ready": True,
                "storage_approval_verdict_ready": True,
                "approval_review_closure_ready": True,
                "storage_artifact_handoff_ready": True,
                "phase5_completion_ready": True,
                "python_retirement_ready": True,
            }
        )
    return sources


def _summary(module, rust_probe_summary=None):
    return module.build_summary(
        rust_probe_summary=(
            _rust_probe_summary(module) if rust_probe_summary is None else rust_probe_summary
        ),
        source_ref="unit fixture",
        rollback_after_effects_summary=_rollback_after_effects_summary(),
        rollback_after_effects_ref=(
            ".omx/artifacts/restore-after-effects-rollback-current/summary.json"
        ),
        current_source_summaries=_current_source_summaries(
            accepted_with_auth=True, module=module
        ),
        current_source_refs=_current_source_refs(),
        authorization_summary=module._read_json(module.DEFAULT_AUTHORIZATION_CURRENT),
        authorization_ref=AUTHORIZATION_REF,
    )


def test_restore_external_storage_signoff_current_materializes_authorized_closeout():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "restore_external_storage_signoff_current"
    assert summary["rust_readiness_summary_kind"] == (
        "restore_external_storage_signoff_readiness"
    )
    assert summary["current_binding_ready"] is True
    assert summary["external_storage_signoff_current_ready"] is True
    assert all(summary["checks"].values())
    assert summary["checks"]["storage_handoff_human_authorization_current_bound"] is True
    assert summary["checks"]["authorized_closeout_bound"] is True
    assert summary["checks"]["no_sample_verdict_used"] is True
    assert summary["authorized_by"] == AUTHORIZATION_REF
    assert summary["authorized_closeout"] == {
        "ready": True,
        "authorization_ref": AUTHORIZATION_REF,
        "sample_verdict_used": False,
        "post_retirement_rollback_ready": False,
        "migration_strategy_ready": False,
    }
    auth = summary["storage_handoff_human_authorization_current"]
    assert auth["storage_handoff_human_authorization_ready"] is True
    assert auth["sample_verdict_used"] is False
    assert auth["post_retirement_rollback_ready"] is False
    assert auth["migration_strategy_ready"] is False
    for gate in module.REQUIRED_AUTHORIZATION_GATES:
        assert auth[gate] is True
    assert summary["signoff_verdict"]["verdict"] == "approved"
    assert summary["signoff_verdict"]["sample_verdict_used"] is False
    assert summary["signoff_verdict"]["evidence_ref"] == AUTHORIZATION_REF
    assert summary["stop_line"]["external_storage_signoff_verdict_ready"] is True
    assert (
        summary["stop_line"]["external_storage_signoff_for_restore_transfer_ready"]
        is True
    )
    assert summary["stop_line"]["route_owner_manifest_restore_storage_flip_ready"] is True
    assert summary["stop_line"]["rollback_after_rust_restore_effects_ready"] is True
    assert summary["dependency_checks"]["rollback_after_rust_restore_effects_ready"] is True
    assert summary["checks"]["rollback_after_effects_current_bound"] is True
    packet = summary["external_storage_signoff_verdict_candidate_packet"]
    assert packet["packet_kind"] == "external_storage_signoff_verdict_candidate_packet"
    assert packet["candidate_packet_shape_ready"] is True
    assert packet["candidate_packet_accepted"] is True
    assert packet["candidate_packet_not_accepted"] is False
    assert packet["accepted_authorization_ref"] == AUTHORIZATION_REF
    assert packet["candidate_packet_checks"][
        "storage_handoff_dependency_blockers_external_row_blocked"
    ] is True
    assert packet["candidate_packet_checks"][
        "storage_handoff_approval_request_current_bound_but_not_accepted"
    ] is True
    assert packet["candidate_refs"]["storage_handoff_approval_request_ref"] == (
        ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
    )
    assert packet["source_stop_lines"]["storage_handoff_approval_request_current"][
        "candidate_request_accepted"
    ] is True
    assert summary["storage_handoff_approval_request_current"] == {
        "storage_handoff_approval_request_current_ready": True,
        "storage_handoff_approval_request_current_bound": True,
        "ref_shape_ready": True,
        "candidate_request_ready": True,
        "candidate_request_accepted": True,
        "candidate_request_accepted_authorized": True,
        "candidate_request_not_accepted": False,
        "candidate_request_not_overaccepted": True,
        "storage_handoff_human_authorization_current_bound": True,
        "external_storage_signoff_verdict_ready": True,
        "route_owner_manifest_storage_flip_ready": True,
        "cleanup_handoff_evidence_summary_ready": True,
        "storage_approval_verdict_ready": True,
        "approved_closure_signoff_ready": True,
        "approval_review_closure_ready": True,
        "storage_artifact_handoff_ready": True,
        "phase5_completion_ready": True,
        "python_retirement_ready": True,
        "post_retirement_rollback_ready": False,
        "migration_strategy_ready": False,
    }
    assert summary["checks"][
        "storage_handoff_approval_request_current_bound_but_not_accepted"
    ] is True
    assert summary["checks"][
        "external_storage_signoff_verdict_candidate_packet_shape_bound"
    ] is True
    assert summary["checks"][
        "external_storage_signoff_verdict_candidate_packet_not_accepted"
    ] is True
    assert summary["rollback_after_effects_current"] == {
        "evidence_ref": ".omx/artifacts/restore-after-effects-rollback-current/summary.json",
        "packet_kind": "restore_after_effects_rollback_current",
        "current_binding_ready": True,
        "restore_after_effects_rollback_current_ready": True,
        "rollback_after_rust_restore_effects_ready": True,
        "rust_probe_dependency_row_ready": True,
        "nonclaim_boundaries_preserved": True,
    }
    assert (
        summary["checks"]["rust_probe_rollback_after_effects_dependency_row_bound"]
        is True
    )
    assert summary["stop_line"]["restore_runtime_handoff_ready"] is True
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is True
    assert summary["stop_line"]["broad_public_api_cutover_ready"] is True
    assert summary["stop_line"]["python_retirement_ready"] is True
    assert "It does not prove storage/artifact ownership handoff." in summary[
        "non_claims"
    ]
    assert "accepted from source-bound operator authorization" in summary["conclusion"]
    assert "Rollback-profile Python removal" in summary["conclusion"]


def test_restore_external_storage_signoff_current_rejects_bound_verdict_overclaim():
    module = _load_module()
    rust_probe_summary = _rust_probe_summary(module)
    rust_probe_summary["signoff_verdict"] = {"verdict": "approved"}
    rust_probe_summary["signoff_verdict_checks"]["signoff_verdict_present"] = True
    rust_probe_summary["stop_line"]["external_storage_signoff_verdict_ready"] = True

    summary = _summary(module, rust_probe_summary=rust_probe_summary)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["external_storage_signoff_verdict_absent"] is False
    assert summary["external_storage_signoff_current_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_restore_external_storage_signoff_current_rejects_ready_placeholder_dependency_row_ref():
    module = _load_module()
    rust_probe_summary = _rust_probe_summary(module)
    rust_probe_summary["dependency_rows"][0]["evidence_ref"] = (
        "restore worker image proof packet"
    )

    summary = _summary(module, rust_probe_summary=rust_probe_summary)

    assert summary["current_binding_ready"] is False
    assert (
        summary["checks"]["ready_dependency_row_refs_are_artifact_summaries"]
        is False
    )
    assert summary["external_storage_signoff_current_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_restore_external_storage_signoff_current_rejects_ready_placeholder_verdict_refs():
    module = _load_module()
    rust_probe_summary = _rust_probe_summary(module)
    rust_probe_summary["signoff_verdict"] = {
        "external_storage_approver_identity": "storage-reviewer",
        "verdict": "approved",
        "verdict_date": "2026-06-02",
        "approved_restore_transfer_boundary": "restore/upload extraction transfer boundary",
        "accepted_restore_artifact_classes": ["restore_artifact"],
        "accepted_upload_effect_paths": ["uploads/restore/sample.png"],
        "restore_execution_effects_packet_ref": "restore execution packet",
        "same_effects_visibility_packet_ref": (
            ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
        ),
        "no_dual_closeout_observation_ref": "restore no-dual observation",
        "fallback_reextraction_observed": False,
        "orphan_upload_paths_observed": False,
        "remaining_preconditions": [],
        "route_owner_manifest_restore_storage_flip_ref": (
            "docs/backend-rust/route-owner-manifest-v0.md"
        ),
    }
    rust_probe_summary["signoff_verdict_checks"]["signoff_verdict_present"] = True
    rust_probe_summary["signoff_verdict_checks"][
        "signoff_verdict_field_shape_ready"
    ] = True
    rust_probe_summary["stop_line"]["external_storage_signoff_verdict_ready"] = True
    rust_probe_summary["stop_line"][
        "external_storage_signoff_for_restore_transfer_ready"
    ] = True

    summary = _summary(module, rust_probe_summary=rust_probe_summary)

    assert summary["current_binding_ready"] is False
    assert (
        summary["checks"][
            "ready_signoff_verdict_dependency_refs_are_artifact_summaries"
        ]
        is False
    )
    assert summary["external_storage_signoff_current_ready"] is False
    assert summary["stop_line"]["route_owner_manifest_restore_storage_flip_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_restore_external_storage_signoff_current_rejects_manifest_flip_overclaim():
    module = _load_module()
    rust_probe_summary = _rust_probe_summary(module)
    rust_probe_summary["stop_line"][
        "route_owner_manifest_restore_storage_flip_ready"
    ] = True

    summary = _summary(module, rust_probe_summary=rust_probe_summary)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["route_owner_manifest_flip_still_blocked"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False


def test_restore_external_storage_signoff_current_rejects_missing_dependency_row():
    module = _load_module()
    rust_probe_summary = copy.deepcopy(_rust_probe_summary(module))
    rust_probe_summary["dependency_rows"] = [
        row
        for row in rust_probe_summary["dependency_rows"]
        if row["id"] != "same_effects_python_rollback_visibility"
    ]

    summary = _summary(module, rust_probe_summary=rust_probe_summary)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["required_dependency_rows_bound"] is False


def test_restore_external_storage_signoff_current_rejects_unbound_rollback_packet():
    module = _load_module()
    rollback_summary = _rollback_after_effects_summary()
    rollback_summary["stop_line"]["storage_artifact_handoff_ready"] = True

    summary = module.build_summary(
        rust_probe_summary=_rust_probe_summary(module),
        source_ref="unit fixture",
        rollback_after_effects_summary=rollback_summary,
        rollback_after_effects_ref=(
            ".omx/artifacts/restore-after-effects-rollback-current/summary.json"
        ),
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["rollback_after_effects_current_bound"] is False
    assert summary["stop_line"]["rollback_after_rust_restore_effects_ready"] is False
    assert summary["external_storage_signoff_current_ready"] is False


def test_restore_external_storage_signoff_current_rejects_unbound_candidate_source():
    module = _load_module()
    sources = _current_source_summaries()
    sources["storage_handoff_dependency_blockers_current"]["current_binding_ready"] = False

    summary = module.build_summary(
        rust_probe_summary=_rust_probe_summary(module),
        source_ref="unit fixture",
        rollback_after_effects_summary=_rollback_after_effects_summary(),
        rollback_after_effects_ref=(
            ".omx/artifacts/restore-after-effects-rollback-current/summary.json"
        ),
        current_source_summaries=sources,
        current_source_refs=_current_source_refs(),
    )

    assert summary["current_binding_ready"] is True
    packet = summary["external_storage_signoff_verdict_candidate_packet"]
    assert packet["candidate_packet_shape_ready"] is True
    assert (
        packet["candidate_packet_checks"][
            "storage_handoff_dependency_blockers_external_row_blocked"
        ]
        is False
    )
    assert (
        summary["checks"][
            "external_storage_signoff_verdict_candidate_packet_shape_bound"
        ]
        is True
    )
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_restore_external_storage_signoff_current_rejects_accepted_request_overclaim():
    module = _load_module()
    sources = _current_source_summaries()
    request = sources["storage_handoff_approval_request_current"]
    request["approval_request_packet"]["candidate_request_accepted"] = True
    request["approval_request_packet"]["candidate_request_not_accepted"] = False

    summary = module.build_summary(
        rust_probe_summary=_rust_probe_summary(module),
        source_ref="unit fixture",
        rollback_after_effects_summary=_rollback_after_effects_summary(),
        rollback_after_effects_ref=(
            ".omx/artifacts/restore-after-effects-rollback-current/summary.json"
        ),
        current_source_summaries=sources,
        current_source_refs=_current_source_refs(),
    )

    assert summary["current_binding_ready"] is False
    assert summary["storage_handoff_approval_request_current"][
        "candidate_request_accepted"
    ] is True
    assert summary["storage_handoff_approval_request_current"][
        "candidate_request_not_accepted"
    ] is False
    assert summary["checks"][
        "storage_handoff_approval_request_current_bound_but_not_accepted"
    ] is False
    packet = summary["external_storage_signoff_verdict_candidate_packet"]
    assert packet["candidate_packet_checks"][
        "storage_handoff_approval_request_current_bound_but_not_accepted"
    ] is False
    assert summary["stop_line"]["external_storage_signoff_verdict_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True
