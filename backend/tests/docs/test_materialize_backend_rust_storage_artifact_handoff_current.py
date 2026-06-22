from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "materialize_backend_rust_storage_artifact_handoff_current.py"
)
STORAGE_SPLIT_GATE_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-artifact-split-gate-current/summary.json"
)
STORAGE_HANDOFF_MATRIX_CURRENT = (
    REPO_ROOT
    / ".omx/artifacts/storage-artifact-handoff-matrix-current-restore-prereqs/summary.json"
)
RESTORE_EXTERNAL_STORAGE_SIGNOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/restore-external-storage-signoff-current/summary.json"
)
RESTORE_MANIFEST_STORAGE_FLIP_CURRENT = (
    REPO_ROOT / ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
)
STORAGE_APPROVAL_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-approval-current/summary.json"
)
CLEANUP_HANDOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/cleanup-handoff-current/summary.json"
)
STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-dependency-blockers-current/summary.json"
)
STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
)
APPROVAL_REVIEW_CLOSURE_CURRENT = (
    REPO_ROOT / ".omx/artifacts/approval-review-closure-current/summary.json"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_storage_artifact_handoff_current", SCRIPT_PATH
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _fixture_payload(module):
    return {
        "split_gate_summary": module._read_json(STORAGE_SPLIT_GATE_CURRENT),
        "handoff_matrix_summary": module._read_json(STORAGE_HANDOFF_MATRIX_CURRENT),
        "restore_external_storage_signoff_current_summary": module._read_json(
            RESTORE_EXTERNAL_STORAGE_SIGNOFF_CURRENT
        ),
        "restore_manifest_storage_flip_current_summary": module._read_json(
            RESTORE_MANIFEST_STORAGE_FLIP_CURRENT
        ),
        "storage_approval_current_summary": module._read_json(STORAGE_APPROVAL_CURRENT),
        "cleanup_handoff_current_summary": module._read_json(CLEANUP_HANDOFF_CURRENT),
        "storage_handoff_dependency_blockers_current_summary": module._read_json(
            STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT
        ),
        "storage_handoff_approval_request_current_summary": module._read_json(
            STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT
        ),
        "approval_review_closure_current_summary": module._read_json(
            APPROVAL_REVIEW_CLOSURE_CURRENT
        ),
        "source_refs": {
            "storage_split_gate_current": ".omx/artifacts/storage-artifact-split-gate-current/summary.json",
            "storage_handoff_matrix_current": ".omx/artifacts/storage-artifact-handoff-matrix-current-restore-prereqs/summary.json",
            "restore_external_storage_signoff_current": ".omx/artifacts/restore-external-storage-signoff-current/summary.json",
            "restore_manifest_storage_flip_current": ".omx/artifacts/restore-manifest-storage-flip-current/summary.json",
            "storage_approval_current": ".omx/artifacts/storage-approval-current/summary.json",
            "cleanup_handoff_current": ".omx/artifacts/cleanup-handoff-current/summary.json",
            "storage_handoff_dependency_blockers_current": (
                ".omx/artifacts/storage-handoff-dependency-blockers-current/summary.json"
            ),
            "storage_handoff_approval_request_current": (
                ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
            ),
            "approval_review_closure_current": (
                ".omx/artifacts/approval-review-closure-current/summary.json"
            ),
        },
    }


def _summary(module, **overrides):
    payload = _fixture_payload(module)
    payload.update(overrides)
    return module.build_summary(**payload)


def test_storage_artifact_handoff_current_materializes_blocked_binding_only():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "storage_artifact_handoff_current"
    assert summary["current_binding_ready"] is True
    assert all(summary["checks"].values())
    assert summary["checks"]["storage_handoff_human_authorization_current_bound"] is True
    assert summary["checks"]["authorized_closeout_bound"] is True
    assert summary["checks"]["no_sample_verdict_used"] is True
    assert summary["checks"]["all_current_source_refs_are_artifact_summaries"] is True
    for source_key in module.EXPECTED_SOURCE_REF_KEYS:
        assert summary["checks"][f"{source_key}_ref_shape_ready"] is True
    assert summary["stop_line"] == {
        "storage_artifact_handoff_ready": True,
        "external_storage_signoff_verdict_ready": True,
        "cleanup_handoff_evidence_summary_ready": True,
        "route_owner_manifest_storage_flip_ready": True,
        "storage_approval_verdict_ready": True,
        "rollback_discoverability_ready": True,
        "approval_review_closure_ready": True,
        "phase5_completion_ready": True,
        "python_retirement_ready": True,
    }
    assert summary["approval_ref"] == (
        ".omx/artifacts/storage-handoff-human-authorization-current/summary.json"
    )
    assert summary["manifest_ref"] == summary["approval_ref"]
    assert summary["authorized_closeout"] == {
        "ready": True,
        "authorization_ref": summary["approval_ref"],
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
    assert all(
        row["handoff_ready"] is True
        and row["evidence_ref"] == summary["approval_ref"]
        and row["blocker_ref"] == ""
        for row in summary["domains"].values()
    )
    packet = summary["storage_artifact_handoff_candidate_packet"]
    assert packet["packet_kind"] == "storage_artifact_handoff_candidate_packet"
    assert packet["candidate_packet_accepted"] is True
    assert packet["candidate_packet_not_accepted"] is False
    assert packet["accepted_authorization_ref"] == summary["approval_ref"]
    assert "Storage/artifact handoff is accepted" in summary["conclusion"]
    assert "Rollback-profile Python removal" in summary["conclusion"]

def test_storage_artifact_handoff_current_rejects_unshaped_storage_split_ref():
    module = _load_module()
    payload = _fixture_payload(module)
    payload["source_refs"] = copy.deepcopy(payload["source_refs"])
    payload["source_refs"][
        "storage_split_gate_current"
    ] = ".omx/artifacts/storage-artifact-split-gate-current/storage-artifact-split-gate-truth-summary.json"

    summary = module.build_summary(**payload)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["storage_split_gate_current_ref_shape_ready"] is False
    assert summary["checks"]["all_current_source_refs_are_artifact_summaries"] is False


def test_storage_artifact_handoff_current_rejects_unshaped_handoff_matrix_ref():
    module = _load_module()
    payload = _fixture_payload(module)
    payload["source_refs"] = copy.deepcopy(payload["source_refs"])
    payload["source_refs"][
        "storage_handoff_matrix_current"
    ] = ".omx/artifacts/storage-artifact-handoff-matrix-current-restore-prereqs/storage-artifact-handoff-matrix-truth-summary.json"

    summary = module.build_summary(**payload)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["storage_handoff_matrix_current_ref_shape_ready"] is False
    assert summary["checks"]["all_current_source_refs_are_artifact_summaries"] is False


def test_storage_artifact_handoff_current_rejects_unshaped_restore_external_ref():
    module = _load_module()
    payload = _fixture_payload(module)
    payload["source_refs"] = copy.deepcopy(payload["source_refs"])
    payload["source_refs"][
        "restore_external_storage_signoff_current"
    ] = "restore-external-storage-signoff-current/summary.json"

    summary = module.build_summary(**payload)

    assert summary["current_binding_ready"] is False
    assert (
        summary["checks"]["restore_external_storage_signoff_current_ref_shape_ready"]
        is False
    )
    assert summary["checks"]["all_current_source_refs_are_artifact_summaries"] is False


def test_storage_artifact_handoff_current_rejects_unshaped_restore_manifest_ref():
    module = _load_module()
    payload = _fixture_payload(module)
    payload["source_refs"] = copy.deepcopy(payload["source_refs"])
    payload["source_refs"][
        "restore_manifest_storage_flip_current"
    ] = ".omx/artifacts/restore-manifest-storage-flip-current/not-summary.json"

    summary = module.build_summary(**payload)

    assert summary["current_binding_ready"] is False
    assert (
        summary["checks"]["restore_manifest_storage_flip_current_ref_shape_ready"]
        is False
    )
    assert summary["checks"]["all_current_source_refs_are_artifact_summaries"] is False


def test_storage_artifact_handoff_current_rejects_unshaped_storage_approval_ref():
    module = _load_module()
    payload = _fixture_payload(module)
    payload["source_refs"] = copy.deepcopy(payload["source_refs"])
    payload["source_refs"][
        "storage_approval_current"
    ] = ".omx/artifacts/../storage-approval-current/summary.json"

    summary = module.build_summary(**payload)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["storage_approval_current_ref_shape_ready"] is False
    assert summary["checks"]["all_current_source_refs_are_artifact_summaries"] is False


def test_storage_artifact_handoff_current_rejects_missing_cleanup_ref():
    module = _load_module()
    payload = _fixture_payload(module)
    payload["source_refs"] = copy.deepcopy(payload["source_refs"])
    payload["source_refs"].pop("cleanup_handoff_current")

    summary = module.build_summary(**payload)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["cleanup_handoff_current_ref_shape_ready"] is False
    assert summary["checks"]["all_current_source_refs_are_artifact_summaries"] is False


def test_storage_artifact_handoff_current_rejects_unshaped_dependency_blockers_ref():
    module = _load_module()
    payload = _fixture_payload(module)
    payload["source_refs"] = copy.deepcopy(payload["source_refs"])
    payload["source_refs"][
        "storage_handoff_dependency_blockers_current"
    ] = ".omx/artifacts/storage-handoff-dependency-blockers-current/not-summary.json"

    summary = module.build_summary(**payload)

    assert summary["current_binding_ready"] is False
    assert (
        summary["checks"][
            "storage_handoff_dependency_blockers_current_ref_shape_ready"
        ]
        is False
    )
    assert summary["checks"]["all_current_source_refs_are_artifact_summaries"] is False


def test_storage_artifact_handoff_current_rejects_unshaped_approval_review_ref():
    module = _load_module()
    payload = _fixture_payload(module)
    payload["source_refs"] = copy.deepcopy(payload["source_refs"])
    payload["source_refs"][
        "approval_review_closure_current"
    ] = ".omx/artifacts/approval-review-closure-current/not-summary.json"

    summary = module.build_summary(**payload)

    assert summary["current_binding_ready"] is False
    assert (
        summary["checks"]["approval_review_closure_current_ref_shape_ready"]
        is False
    )
    assert summary["checks"]["all_current_source_refs_are_artifact_summaries"] is False


def test_storage_artifact_handoff_current_rejects_split_gate_handoff_overclaim():
    module = _load_module()
    payload = _fixture_payload(module)
    split_gate = copy.deepcopy(payload["split_gate_summary"])
    split_gate["stop_line"]["storage_artifact_handoff_ready"] = True

    summary = _summary(module, split_gate_summary=split_gate)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["split_gate_handoff_still_blocked"] is False
    assert summary["checks"]["storage_handoff_human_authorization_current_bound"] is not True
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False


def test_storage_artifact_handoff_current_rejects_domain_handoff_overclaim():
    module = _load_module()
    payload = _fixture_payload(module)
    split_gate = copy.deepcopy(payload["split_gate_summary"])
    split_gate["split_gates"]["backup_artifact"]["handoff_ready"] = True

    summary = _summary(module, split_gate_summary=split_gate)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["all_split_domains_still_below_handoff"] is False
    assert summary["checks"]["storage_handoff_human_authorization_current_bound"] is not True
    assert summary["domains"]["backup_artifact"]["handoff_ready"] is False


def test_storage_artifact_handoff_current_rejects_missing_restore_partial_binding():
    module = _load_module()
    payload = _fixture_payload(module)
    matrix = copy.deepcopy(payload["handoff_matrix_summary"])
    matrix["restore_artifact_partial_prerequisites"]["rows"] = {}

    summary = _summary(module, handoff_matrix_summary=matrix)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["restore_partial_prerequisites_truth_bound"] is False


def test_storage_artifact_handoff_current_accepts_blocked_current_restore_packets():
    module = _load_module()
    payload = _fixture_payload(module)
    matrix = copy.deepcopy(payload["handoff_matrix_summary"])
    rows = matrix["restore_artifact_partial_prerequisites"]["rows"]
    rows["rust_restore_execution_effects_packet"]["status"] = "blocked_current"
    rows["rust_restore_execution_effects_packet"]["ready"] = False

    summary = _summary(module, handoff_matrix_summary=matrix)

    assert summary["current_binding_ready"] is True
    assert summary["checks"]["restore_partial_prerequisites_truth_bound"] is True
    assert (
        summary["restore_artifact_partial_prerequisites_current"]["rows"][
            "rust_restore_execution_effects_packet"
        ]["status"]
        == "blocked_current"
    )


def test_storage_artifact_handoff_current_accepts_mixed_restore_packet_progress():
    module = _load_module()
    payload = _fixture_payload(module)
    matrix = copy.deepcopy(payload["handoff_matrix_summary"])
    partial = matrix["restore_artifact_partial_prerequisites"]
    rows = partial["rows"]
    partial["restore_artifact_partial_prerequisites_ready"] = False
    rows["rust_restore_execution_effects_packet"].update(
        {"ready": True, "status": "ready"}
    )
    rows["same_effects_python_rollback_visibility"].update(
        {"ready": False, "status": "blocked_current"}
    )
    rows["no_dual_consumer_or_duplicate_closeout_after_rollback"].update(
        {"ready": False, "status": "blocked_current"}
    )

    summary = _summary(module, handoff_matrix_summary=matrix)

    assert summary["current_binding_ready"] is True
    assert summary["checks"]["restore_partial_prerequisites_truth_bound"] is True
    current = summary["restore_artifact_partial_prerequisites_current"]
    assert current["restore_artifact_partial_prerequisites_ready"] is False
    assert current["rows"]["rust_restore_execution_effects_packet"]["status"] == "ready"
    assert (
        current["rows"]["same_effects_python_rollback_visibility"]["status"]
        == "blocked_current"
    )


def test_storage_artifact_handoff_current_requires_restore_external_signoff_binding():
    module = _load_module()
    payload = _fixture_payload(module)
    external = copy.deepcopy(
        payload["restore_external_storage_signoff_current_summary"]
    )
    external["checks"]["rollback_after_effects_current_bound"] = False

    summary = _summary(
        module,
        restore_external_storage_signoff_current_summary=external,
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["restore_storage_readiness_current_bound"] is False
    assert (
        summary["restore_storage_readiness_current"][
            "restore_external_storage_signoff_current_bound"
        ]
        is False
    )
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False


def test_storage_artifact_handoff_current_requires_restore_manifest_flip_binding():
    module = _load_module()
    payload = _fixture_payload(module)
    manifest = copy.deepcopy(payload["restore_manifest_storage_flip_current_summary"])
    manifest["stop_line"]["rollback_after_rust_restore_effects_ready"] = False

    summary = _summary(
        module,
        restore_manifest_storage_flip_current_summary=manifest,
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["restore_storage_readiness_current_bound"] is False
    assert (
        summary["restore_storage_readiness_current"][
            "restore_manifest_storage_flip_current_bound"
        ]
        is False
    )
    assert summary["stop_line"]["route_owner_manifest_storage_flip_ready"] is False


def test_storage_artifact_handoff_current_requires_storage_approval_binding():
    module = _load_module()
    payload = _fixture_payload(module)
    approval = copy.deepcopy(payload["storage_approval_current_summary"])
    approval["checks"]["nonclaims_preserved"] = False

    summary = _summary(module, storage_approval_current_summary=approval)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["restore_storage_readiness_current_bound"] is False
    assert (
        summary["restore_storage_readiness_current"]["storage_approval_current_bound"]
        is False
    )
    assert summary["stop_line"]["storage_approval_verdict_ready"] is False


def test_storage_artifact_handoff_current_requires_cleanup_current_binding():
    module = _load_module()
    payload = _fixture_payload(module)
    cleanup = copy.deepcopy(payload["cleanup_handoff_current_summary"])
    cleanup["checks"]["nonclaims_preserved"] = False

    summary = _summary(module, cleanup_handoff_current_summary=cleanup)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["cleanup_handoff_current_bound"] is False
    assert summary["cleanup_handoff_current"]["cleanup_handoff_current_bound"] is False
    assert summary["checks"]["storage_handoff_human_authorization_current_bound"] is not True


def test_storage_artifact_handoff_current_requires_dependency_blocker_binding():
    module = _load_module()
    payload = _fixture_payload(module)
    blockers = copy.deepcopy(
        payload["storage_handoff_dependency_blockers_current_summary"]
    )
    blockers["current_binding_ready"] = False
    blockers["checks"]["authorized_closeout_bound"] = False
    blockers["authorized_closeout"]["ready"] = False

    summary = _summary(
        module,
        storage_handoff_dependency_blockers_current_summary=blockers,
    )

    assert summary["current_binding_ready"] is False
    assert (
        summary["checks"]["storage_handoff_dependency_blockers_current_bound"]
        is False
    )
    assert summary["checks"]["storage_handoff_dependency_rows_still_blocked"] is False
    assert (
        summary["storage_handoff_dependency_blockers_current"][
            "rollback_discoverability_after_real_handoff_ready"
        ]
        is True
    )
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_storage_artifact_handoff_current_rejects_tampered_external_authorization():
    module = _load_module()
    payload = _fixture_payload(module)
    external = copy.deepcopy(
        payload["restore_external_storage_signoff_current_summary"]
    )
    external["storage_handoff_human_authorization_current"][
        "sample_verdict_used"
    ] = True

    summary = _summary(
        module,
        restore_external_storage_signoff_current_summary=external,
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["storage_handoff_human_authorization_current_bound"] is not True
    assert (
        summary["storage_artifact_handoff_candidate_packet"][
            "candidate_packet_accepted"
        ]
        is False
    )
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_storage_artifact_handoff_current_rejects_missing_rollback_ready_ref():
    module = _load_module()
    payload = _fixture_payload(module)
    dependency_blockers = copy.deepcopy(
        payload["storage_handoff_dependency_blockers_current_summary"]
    )
    dependency_blockers["checks"]["rollback_discoverability_ready_ref_bound"] = False
    dependency_blockers["dependency_rows"][0]["ref_gate_bound"] = False

    summary = _summary(
        module,
        storage_handoff_dependency_blockers_current_summary=dependency_blockers,
    )

    assert summary["current_binding_ready"] is False
    assert (
        summary["checks"]["storage_artifact_handoff_candidate_packet_shape_bound"]
        is False
    )
    assert (
        summary["storage_artifact_handoff_candidate_packet"][
            "candidate_packet_checks"
        ]["rollback_discoverability_ready_ref_bound"]
        is False
    )
    assert (
        summary["storage_artifact_handoff_candidate_packet"][
            "candidate_packet_shape_ready"
        ]
        is False
    )
    assert summary["stop_line"]["rollback_discoverability_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_storage_artifact_handoff_current_rejects_tampered_approval_review_authorization():
    module = _load_module()
    payload = _fixture_payload(module)
    approval_review = copy.deepcopy(payload["approval_review_closure_current_summary"])
    approval_review["authorized_closeout"][
        "authorization_ref"
    ] = ".omx/artifacts/not-the-current-authorization/summary.json"

    summary = _summary(
        module,
        approval_review_closure_current_summary=approval_review,
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["storage_handoff_human_authorization_current_bound"] is not True
    assert summary["checks"]["authorized_closeout_bound"] is not True
    assert summary["stop_line"]["approval_review_closure_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_storage_artifact_handoff_current_rejects_manifest_flip_acceptance_overclaim():
    module = _load_module()
    payload = _fixture_payload(module)
    manifest = copy.deepcopy(payload["restore_manifest_storage_flip_current_summary"])
    manifest["stop_line"]["route_owner_manifest_restore_storage_flip_ready"] = True
    manifest["manifest_flip_packet"]["candidate_packet_accepted"] = True
    manifest["manifest_flip_packet"]["candidate_packet_not_accepted"] = False
    manifest["manifest_flip_packet_checks"]["candidate_packet_accepted"] = True
    manifest["manifest_flip_packet_checks"]["candidate_packet_not_accepted"] = False
    manifest["checks"]["manifest_flip_candidate_packet_not_accepted"] = False

    summary = _summary(
        module,
        restore_manifest_storage_flip_current_summary=manifest,
    )

    assert summary["current_binding_ready"] is False
    assert (
        summary["checks"]["storage_artifact_handoff_candidate_packet_shape_bound"]
        is False
    )
    assert (
        summary["storage_artifact_handoff_candidate_packet"][
            "candidate_packet_checks"
        ]["manifest_flip_candidate_shape_bound_but_not_accepted"]
        is False
    )
    assert summary["stop_line"]["route_owner_manifest_storage_flip_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
