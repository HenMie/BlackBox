from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "materialize_backend_rust_restore_manifest_storage_flip_current.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_restore_manifest_storage_flip_current", SCRIPT_PATH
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
                    "storage sign-off, manifest flip, restore runtime handoff, storage "
                    "handoff, or Python retirement"
                ),
            }
        return {
            "id": row_id,
            "ready": True,
            "ready_key": f"{row_id}_ready",
            "evidence_ref": f".omx/artifacts/{row_id}-current/summary.json",
            "evidence_scope": f"current {row_id} evidence only",
        }

    manifest_packet = {
        "route_family": "/api/v1/data restore/import runtime closeout residuals",
        "traffic_owner": "Rust exact-match restore trigger; Python rollback target",
        "db_write_owner": "Rust after accepted restore/import closeout proof",
        "job_emitter_owner": "Rust restore-start AsyncJob emitter",
        "scheduler_owner": "not applicable",
        "storage_artifact_owner": "Rust",
        "rollback_target": "Python",
        "accepted_evidence_refs": [
            ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json",
            ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json",
            ".omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json",
            ".omx/artifacts/restore-external-storage-signoff-current/summary.json",
            ".omx/artifacts/restore-after-effects-rollback-current/summary.json",
        ],
        "restore_execution_effects_packet_ref": (
            ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
        ),
        "same_effects_visibility_packet_ref": (
            ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
        ),
        "no_dual_closeout_observation_ref": (
            ".omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json"
        ),
        "accepted_upload_effect_paths": ["uploads/live-restore-upload.txt"],
        "fallback_reextraction_observed": False,
        "orphan_upload_paths_observed": False,
        "approval_ref": ".omx/artifacts/restore-external-storage-signoff-current/summary.json",
        "audit_command": "python3 scripts/audit_backend_rust_restore_manifest_storage_flip_truth.py",
        "stop_line": {
            "route_owner_manifest_restore_storage_flip_ready": True,
        },
    }

    return {
        "summary_kind": "restore_manifest_storage_flip_readiness",
        "dependency_rows": [row(row_id) for row_id in module.REQUIRED_DEPENDENCY_ROWS],
        "dependency_checks": {
            "required_dependency_rows_present": True,
            "dependency_rows_ready": True,
            "external_storage_signoff_for_restore_transfer_ready": False,
            "rollback_after_rust_restore_effects_ready": False,
            "rust_probe_rollback_after_effects_dependency_row_ready": True,
            "manifest_flip_dependency_acceptance_ready": False,
        },
        "manifest_flip_packet": manifest_packet,
        "manifest_flip_packet_checks": {
            "manifest_flip_packet_present": True,
            "manifest_flip_field_shape_ready": True,
            "manifest_flip_nonclaims_preserved": True,
        },
        "non_claims": [
            "It does not prove route-owner manifest storage flip.",
            "It does not prove external storage sign-off.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
        "stop_line": {
            "restore_manifest_storage_flip_readiness_truth_ready": True,
            "route_owner_manifest_restore_storage_flip_shape_ready": True,
            "route_owner_manifest_restore_storage_flip_ready": False,
            "external_storage_signoff_for_restore_transfer_ready": False,
            "rollback_after_rust_restore_effects_ready": False,
            "official_restore_worker_image_proof_ready": True,
            "rust_restore_execution_effects_packet_ready": True,
            "same_effects_python_rollback_visibility_ready": True,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
            "restore_runtime_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "broad_public_api_cutover_ready": False,
            "python_retirement_ready": True,
        },
        "owner_boundary": "Restore manifest storage flip remains below handoff authority",
        "materializer_stop_line": (
            "Restore route-owner manifest storage-flip readiness is Rust materialized "
            "proof-shape evidence only: it can bind current restore dependency rows, "
            "external sign-off references, rollback-after-effects references, and an "
            "optional accepted manifest flip packet, but it does not execute restore/import, "
            "transfer restore runtime ownership, transfer storage/artifact ownership, "
            "broaden /api, or retire Python."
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


def _storage_handoff_approval_request_current_summary():
    return {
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
    }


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
        storage_handoff_approval_request_current_summary=(
            _storage_handoff_approval_request_current_summary()
        ),
        storage_handoff_approval_request_current_ref=(
            ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
        ),
    )


def test_restore_manifest_storage_flip_current_materializes_blocked_binding_only():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "restore_manifest_storage_flip_current"
    assert summary["rust_readiness_summary_kind"] == (
        "restore_manifest_storage_flip_readiness"
    )
    assert summary["current_binding_ready"] is True
    assert summary["route_owner_manifest_storage_flip_current_ready"] is False
    assert all(summary["checks"].values())
    assert summary["manifest_flip_packet"] is not None
    assert summary["checks"]["manifest_flip_candidate_packet_shape_bound"] is True
    assert summary["checks"]["manifest_flip_candidate_packet_not_accepted"] is True
    assert summary["manifest_flip_packet"]["candidate_packet_accepted"] is False
    assert summary["manifest_flip_packet"]["candidate_packet_not_accepted"] is True
    assert summary["manifest_flip_packet_checks"]["manifest_flip_field_shape_ready"] is True
    assert summary["manifest_flip_packet_checks"]["candidate_packet_accepted"] is False
    assert summary["manifest_flip_packet_checks"]["candidate_packet_not_accepted"] is True
    assert summary["stop_line"]["route_owner_manifest_restore_storage_flip_ready"] is False
    assert summary["stop_line"]["external_storage_signoff_for_restore_transfer_ready"] is False
    assert summary["stop_line"]["rollback_after_rust_restore_effects_ready"] is True
    assert summary["dependency_checks"]["rollback_after_rust_restore_effects_ready"] is True
    assert (
        summary["dependency_checks"]["manifest_flip_dependency_acceptance_ready"]
        is False
    )
    assert summary["checks"]["rollback_after_effects_current_bound"] is True
    assert summary["request_checks"] == {
        "storage_handoff_approval_request_current_bound": True,
        "storage_handoff_approval_request_ref_shape_ready": True,
        "candidate_request_ready": True,
        "candidate_request_accepted": False,
        "candidate_request_not_accepted": True,
        "candidate_request_not_overaccepted": True,
        "storage_handoff_approval_request_preserves_final_stop_lines": True,
    }
    assert (
        summary["source_storage_handoff_approval_request_current_path"]
        == ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
    )
    assert (
        summary["storage_handoff_approval_request_current"][
            "storage_handoff_approval_request_current_bound"
        ]
        is True
    )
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
    assert summary["stop_line"]["restore_runtime_handoff_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["broad_public_api_cutover_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True
    assert "It does not prove route-owner manifest storage flip." in summary[
        "non_claims"
    ]
    assert "It does not prove rollback after Rust restore effects." not in summary[
        "non_claims"
    ]
    assert any(
        "It proves only rollback after Rust restore effects as a source-bound dependency"
        in claim
        for claim in summary["non_claims"]
    )
    assert "binds the rollback-after-effects current packet" in summary["conclusion"]
    assert "candidate manifest flip packet" in summary["conclusion"]
    assert "approval request context" in summary["conclusion"]
    assert "production Python retirement context is ready" in summary["conclusion"]


def test_restore_manifest_storage_flip_current_rejects_packet_overclaim():
    module = _load_module()
    rust_probe_summary = _rust_probe_summary(module)
    rust_probe_summary["manifest_flip_packet"] = {"route_family": "/api/v1/data"}
    rust_probe_summary["manifest_flip_packet_checks"]["manifest_flip_packet_present"] = True

    summary = _summary(module, rust_probe_summary=rust_probe_summary)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["manifest_flip_candidate_packet_shape_bound"] is False
    assert summary["checks"]["manifest_flip_candidate_packet_not_accepted"] is False
    assert summary["route_owner_manifest_storage_flip_current_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False


def test_restore_manifest_storage_flip_current_rejects_external_signoff_overclaim():
    module = _load_module()
    rust_probe_summary = _rust_probe_summary(module)
    rust_probe_summary["dependency_checks"][
        "external_storage_signoff_for_restore_transfer_ready"
    ] = True
    rust_probe_summary["stop_line"][
        "external_storage_signoff_for_restore_transfer_ready"
    ] = True

    summary = _summary(module, rust_probe_summary=rust_probe_summary)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["external_storage_signoff_still_blocked"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_restore_manifest_storage_flip_current_rejects_missing_dependency_row():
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


def test_restore_manifest_storage_flip_current_rejects_ready_placeholder_dependency_row_ref():
    module = _load_module()
    rust_probe_summary = copy.deepcopy(_rust_probe_summary(module))
    rust_probe_summary["dependency_rows"][0]["evidence_ref"] = (
        "restore worker image proof packet"
    )

    summary = _summary(module, rust_probe_summary=rust_probe_summary)

    assert summary["current_binding_ready"] is False
    assert (
        summary["checks"]["ready_dependency_row_refs_are_artifact_summaries"]
        is False
    )
    assert summary["route_owner_manifest_storage_flip_current_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_restore_manifest_storage_flip_current_rejects_unshaped_rollback_dependency_ref():
    module = _load_module()
    rust_probe_summary = copy.deepcopy(_rust_probe_summary(module))
    rollback_ref = "docs/backend-rust/restore-after-effects.md"
    for row in rust_probe_summary["dependency_rows"]:
        if row["id"] == "rollback_after_rust_restore_effects":
            row["evidence_ref"] = rollback_ref

    summary = module.build_summary(
        rust_probe_summary=rust_probe_summary,
        source_ref="unit fixture",
        rollback_after_effects_summary=_rollback_after_effects_summary(),
        rollback_after_effects_ref=rollback_ref,
    )

    assert summary["current_binding_ready"] is False
    assert (
        summary["checks"]["ready_dependency_row_refs_are_artifact_summaries"]
        is False
    )
    assert summary["checks"]["rollback_after_effects_current_bound"] is True
    assert summary["rollback_after_effects_current"]["rust_probe_dependency_row_ready"] is True
    assert summary["route_owner_manifest_storage_flip_current_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_restore_manifest_storage_flip_current_rejects_ready_placeholder_packet_refs():
    module = _load_module()
    rust_probe_summary = copy.deepcopy(_rust_probe_summary(module))
    rust_probe_summary["manifest_flip_packet"] = {
        "route_family": "/api/v1/data restore/import runtime closeout residuals",
        "db_write_owner": "Rust after accepted restore/import closeout proof",
        "storage_artifact_owner": "Rust",
        "accepted_evidence_refs": [
            "restore execution packet",
            ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json",
            "restore no-dual observation",
            "docs/backend-rust/external-storage-signoff.md",
        ],
        "restore_execution_effects_packet_ref": "restore execution packet",
        "same_effects_visibility_packet_ref": (
            ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
        ),
        "no_dual_closeout_observation_ref": "restore no-dual observation",
        "accepted_upload_effect_paths": ["uploads/restore/sample.png"],
        "approval_ref": "docs/backend-rust/external-storage-signoff.md",
        "non_claims": {
            "route_owner_manifest_restore_storage_flip_ready": True,
            "restore_runtime_handoff_ready": False,
            "storage_artifact_handoff_ready": False,
            "broad_public_api_cutover_ready": False,
            "python_retirement_ready": False,
        },
    }
    rust_probe_summary["manifest_flip_packet_checks"][
        "manifest_flip_packet_present"
    ] = True
    rust_probe_summary["manifest_flip_packet_checks"][
        "manifest_flip_field_shape_ready"
    ] = True
    rust_probe_summary["dependency_checks"][
        "external_storage_signoff_for_restore_transfer_ready"
    ] = True
    rust_probe_summary["dependency_checks"][
        "manifest_flip_dependency_acceptance_ready"
    ] = True
    rust_probe_summary["stop_line"][
        "external_storage_signoff_for_restore_transfer_ready"
    ] = True
    rust_probe_summary["stop_line"][
        "route_owner_manifest_restore_storage_flip_ready"
    ] = True

    summary = _summary(module, rust_probe_summary=rust_probe_summary)

    assert summary["current_binding_ready"] is False
    assert (
        summary["checks"]["ready_manifest_flip_packet_refs_are_artifact_summaries"]
        is False
    )
    assert summary["checks"]["manifest_flip_candidate_packet_shape_bound"] is False
    assert summary["route_owner_manifest_storage_flip_current_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_restore_manifest_storage_flip_current_rejects_unbound_rollback_packet():
    module = _load_module()
    rollback_summary = _rollback_after_effects_summary()
    rollback_summary["stop_line"]["restore_runtime_handoff_ready"] = True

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
    assert summary["route_owner_manifest_storage_flip_current_ready"] is False


def test_restore_manifest_storage_flip_current_rejects_accepted_approval_request_overclaim():
    module = _load_module()
    request_summary = _storage_handoff_approval_request_current_summary()
    request_summary["approval_request_packet"]["candidate_request_accepted"] = True
    request_summary["approval_request_packet"]["candidate_request_not_accepted"] = False

    summary = module.build_summary(
        rust_probe_summary=_rust_probe_summary(module),
        source_ref="unit fixture",
        rollback_after_effects_summary=_rollback_after_effects_summary(),
        rollback_after_effects_ref=(
            ".omx/artifacts/restore-after-effects-rollback-current/summary.json"
        ),
        storage_handoff_approval_request_current_summary=request_summary,
        storage_handoff_approval_request_current_ref=(
            ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
        ),
    )

    assert summary["current_binding_ready"] is False
    assert (
        summary["request_checks"]["storage_handoff_approval_request_current_bound"]
        is False
    )
    assert summary["checks"]["storage_handoff_approval_request_not_accepted"] is False
    assert summary["route_owner_manifest_storage_flip_current_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_restore_manifest_storage_flip_current_rejects_approval_request_final_stop_line_overclaim():
    module = _load_module()
    request_summary = _storage_handoff_approval_request_current_summary()
    request_summary["stop_line"]["route_owner_manifest_storage_flip_ready"] = True

    summary = module.build_summary(
        rust_probe_summary=_rust_probe_summary(module),
        source_ref="unit fixture",
        rollback_after_effects_summary=_rollback_after_effects_summary(),
        rollback_after_effects_ref=(
            ".omx/artifacts/restore-after-effects-rollback-current/summary.json"
        ),
        storage_handoff_approval_request_current_summary=request_summary,
        storage_handoff_approval_request_current_ref=(
            ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
        ),
    )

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
    assert summary["route_owner_manifest_storage_flip_current_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True
