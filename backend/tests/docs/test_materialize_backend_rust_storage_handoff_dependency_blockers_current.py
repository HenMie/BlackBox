from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT
    / "scripts"
    / "materialize_backend_rust_storage_handoff_dependency_blockers_current.py"
)
CLEANUP_HANDOFF_CURRENT = REPO_ROOT / ".omx/artifacts/cleanup-handoff-current/summary.json"
NARROW_ROLLBACK_CURRENT = REPO_ROOT / ".omx/artifacts/narrow-rollback-current/summary.json"
RESTORE_EXTERNAL_STORAGE_SIGNOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/restore-external-storage-signoff-current/summary.json"
)
RESTORE_MANIFEST_STORAGE_FLIP_CURRENT = (
    REPO_ROOT / ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
)
STORAGE_APPROVAL_CURRENT = REPO_ROOT / ".omx/artifacts/storage-approval-current/summary.json"
STORAGE_MIGRATION_ADR_APPROVAL_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-migration-adr-approval-current/summary.json"
)
STORAGE_ARTIFACT_HANDOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-artifact-handoff-current/summary.json"
)
APPROVAL_REVIEW_CLOSURE_CURRENT = (
    REPO_ROOT / ".omx/artifacts/approval-review-closure-current/summary.json"
)
STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "materialize_backend_rust_storage_handoff_dependency_blockers_current",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _fixture_payload(module):
    return {
        "cleanup_handoff_current_summary": module._read_json(CLEANUP_HANDOFF_CURRENT),
        "narrow_rollback_current_summary": module._read_json(NARROW_ROLLBACK_CURRENT),
        "restore_external_storage_signoff_current_summary": module._read_json(
            RESTORE_EXTERNAL_STORAGE_SIGNOFF_CURRENT
        ),
        "restore_manifest_storage_flip_current_summary": module._read_json(
            RESTORE_MANIFEST_STORAGE_FLIP_CURRENT
        ),
        "storage_approval_current_summary": module._read_json(STORAGE_APPROVAL_CURRENT),
        "storage_migration_adr_approval_current_summary": module._read_json(
            STORAGE_MIGRATION_ADR_APPROVAL_CURRENT
        ),
        "storage_artifact_handoff_current_summary": module._read_json(
            STORAGE_ARTIFACT_HANDOFF_CURRENT
        ),
        "approval_review_closure_current_summary": module._read_json(
            APPROVAL_REVIEW_CLOSURE_CURRENT
        ),
        "storage_handoff_approval_request_current_summary": module._read_json(
            STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT
        ),
        "source_refs": {
            "cleanup_handoff_current": ".omx/artifacts/cleanup-handoff-current/summary.json",
            "narrow_rollback_current": ".omx/artifacts/narrow-rollback-current/summary.json",
            "restore_external_storage_signoff_current": (
                ".omx/artifacts/restore-external-storage-signoff-current/summary.json"
            ),
            "restore_manifest_storage_flip_current": (
                ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
            ),
            "storage_approval_current": ".omx/artifacts/storage-approval-current/summary.json",
            "storage_migration_adr_approval_current": (
                ".omx/artifacts/storage-migration-adr-approval-current/summary.json"
            ),
            "storage_artifact_handoff_current": (
                ".omx/artifacts/storage-artifact-handoff-current/summary.json"
            ),
            "approval_review_closure_current": (
                ".omx/artifacts/approval-review-closure-current/summary.json"
            ),
            "storage_handoff_approval_request_current": (
                ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
            ),
        },
    }


def _summary(module, **overrides):
    payload = _fixture_payload(module)
    payload.update(overrides)
    return module.build_summary(**payload)


def _rows_by_id(summary):
    return {row["id"]: row for row in summary["dependency_rows"]}


def test_storage_handoff_dependency_blockers_current_materializes_source_bound_blockers():
    module = _load_module()

    summary = _summary(module)

    assert summary["summary_kind"] == "storage_handoff_dependency_blockers_current"
    assert summary["current_binding_ready"] is True
    assert summary["authorized_by"] == (
        ".omx/artifacts/storage-handoff-human-authorization-current/summary.json"
    )
    assert summary["storage_handoff_dependency_blockers_current_ready"] is True

    checks = summary["checks"]
    assert checks["storage_handoff_human_authorization_current_bound"] is True
    assert checks["authorized_closeout_bound"] is True
    assert checks["no_sample_verdict_used"] is True
    assert checks["handoff_dependency_rows_resolved_by_authorization"] is True
    assert checks["handoff_blocking_dependency_rows_still_blocked"] is False
    assert checks["storage_handoff_approval_request_accepted"] is True
    assert checks["storage_handoff_approval_request_not_accepted"] is False
    assert checks["storage_handoff_approval_request_not_overaccepted"] is True
    assert checks["storage_handoff_approval_request_preserves_final_stop_lines"] is False
    assert checks["all_current_source_refs_are_artifact_summaries"] is True
    for source_key in module.EXPECTED_SOURCE_REF_KEYS:
        assert checks[f"{source_key}_ref_shape_ready"] is True

    assert summary["stop_line"] == {
        "storage_handoff_dependency_blockers_current_ready": True,
        "rollback_discoverability_after_real_handoff_ready": True,
        "external_storage_signoff_verdict_ready": True,
        "route_owner_manifest_storage_flip_ready": True,
        "storage_migration_adr_approval_ready": True,
        "cleanup_handoff_evidence_summary_ready": True,
        "storage_approval_verdict_ready": True,
        "storage_artifact_handoff_ready": True,
        "approval_review_closure_ready": True,
        "phase5_completion_ready": True,
        "python_retirement_ready": True,
    }

    auth = summary["storage_handoff_human_authorization_current"]
    assert auth["storage_handoff_human_authorization_ready"] is True
    assert auth["sample_verdict_used"] is False
    assert auth["post_retirement_rollback_ready"] is False
    assert auth["migration_strategy_ready"] is False
    for gate in module.REQUIRED_AUTHORIZATION_GATES:
        assert auth[gate] is True

    closeout = summary["authorized_closeout"]
    assert closeout == {
        "ready": True,
        "authorization_ref": (
            ".omx/artifacts/storage-handoff-human-authorization-current/summary.json"
        ),
        "sample_verdict_used": False,
        "post_retirement_rollback_ready": False,
        "migration_strategy_ready": False,
    }

    rows = _rows_by_id(summary)
    assert set(rows) == set(module.DEPENDENCY_IDS)
    for row in rows.values():
        assert row["ready"] is True
        assert row["status"] == "ready"
        assert row["ref_gate_bound"] is True
        assert row["blocker_reason"] == ""
        assert row["accepted_authorization_ref"] == closeout["authorization_ref"]

    assert "operator authorization" in summary["conclusion"]
    assert "rollback-profile Python removal" in summary["conclusion"]
    assert "migration-history removal" in summary["conclusion"]

def test_storage_handoff_dependency_blockers_current_rejects_unshaped_source_ref():
    module = _load_module()
    payload = _fixture_payload(module)
    payload["source_refs"] = copy.deepcopy(payload["source_refs"])
    payload["source_refs"][
        "cleanup_handoff_current"
    ] = ".omx/artifacts/cleanup-handoff-current/not-summary.json"

    summary = module.build_summary(**payload)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["cleanup_handoff_current_ref_shape_ready"] is False
    assert summary["checks"]["all_current_source_refs_are_artifact_summaries"] is False


def test_storage_handoff_dependency_blockers_current_rejects_unbound_narrow_rollback_current():
    module = _load_module()
    payload = _fixture_payload(module)
    narrow = copy.deepcopy(payload["narrow_rollback_current_summary"])
    narrow["current_binding_ready"] = False

    summary = _summary(module, narrow_rollback_current_summary=narrow)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["narrow_rollback_current_bound"] is False
    assert (
        summary["checks"]["rollback_discoverability_ready_ref_context_bound"]
        is False
    )
    rollback_row = _rows_by_id(summary)["rollback_discoverability_after_real_handoff"]
    assert rollback_row["ref_gate_bound"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_storage_handoff_dependency_blockers_current_rejects_narrow_rollback_overclaim():
    module = _load_module()
    payload = _fixture_payload(module)
    narrow = copy.deepcopy(payload["narrow_rollback_current_summary"])
    narrow["stop_line"]["storage_artifact_handoff_ready"] = True
    narrow["stop_line"]["python_retirement_ready"] = True

    summary = _summary(module, narrow_rollback_current_summary=narrow)

    assert summary["current_binding_ready"] is False
    assert (
        summary["checks"][
            "narrow_rollback_stop_line_preserves_storage_and_retirement_blockers"
        ]
        is False
    )
    assert (
        summary["checks"]["rollback_discoverability_ready_ref_context_bound"]
        is False
    )
    rollback_row = _rows_by_id(summary)["rollback_discoverability_after_real_handoff"]
    assert rollback_row["ref_gate_bound"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_storage_handoff_dependency_blockers_current_rejects_storage_migration_overclaim():
    module = _load_module()
    payload = _fixture_payload(module)
    migration = copy.deepcopy(payload["storage_migration_adr_approval_current_summary"])
    migration["stop_line"]["storage_artifact_handoff_ready"] = True
    migration["stop_line"]["python_retirement_ready"] = True

    summary = _summary(
        module,
        storage_migration_adr_approval_current_summary=migration,
    )

    assert summary["current_binding_ready"] is False
    assert (
        summary["checks"]["storage_migration_adr_approval_ready_without_handoff"]
        is False
    )
    assert _rows_by_id(summary)["storage_migration_adr_approval"][
        "ref_gate_bound"
    ] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_storage_handoff_dependency_blockers_current_rejects_unbound_cleanup_current():
    module = _load_module()
    payload = _fixture_payload(module)
    cleanup = copy.deepcopy(payload["cleanup_handoff_current_summary"])
    cleanup["current_binding_ready"] = False

    summary = _summary(module, cleanup_handoff_current_summary=cleanup)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["cleanup_handoff_current_bound"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False


def test_storage_handoff_dependency_blockers_current_rejects_unshaped_cleanup_rollback_ref():
    module = _load_module()
    payload = _fixture_payload(module)
    cleanup = copy.deepcopy(payload["cleanup_handoff_current_summary"])
    cleanup["stop_line"]["rollback_discoverability_after_real_handoff_ready"] = True
    cleanup["rollback_discoverability_after_real_handoff_ref"] = (
        "docs/backend-rust/cleanup-rollback.md"
    )

    summary = _summary(module, cleanup_handoff_current_summary=cleanup)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["cleanup_downstream_blockers_preserved"] is False
    assert summary["checks"]["rollback_discoverability_ready_ref_bound"] is False
    assert _rows_by_id(summary)["rollback_discoverability_after_real_handoff"][
        "ref_gate_bound"
    ] is False
    assert (
        summary["stop_line"]["rollback_discoverability_after_real_handoff_ready"]
        is False
    )


def test_storage_handoff_dependency_blockers_current_rejects_external_signoff_overclaim():
    module = _load_module()
    payload = _fixture_payload(module)
    external = copy.deepcopy(payload["restore_external_storage_signoff_current_summary"])
    external["stop_line"]["external_storage_signoff_verdict_ready"] = True
    external["checks"]["external_storage_signoff_verdict_absent"] = False
    external["signoff_verdict"] = {"verdict": "approved"}

    summary = _summary(
        module,
        restore_external_storage_signoff_current_summary=external,
    )

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["restore_external_signoff_blocker_preserved"] is False
    assert _rows_by_id(summary)["external_storage_signoff_verdict"][
        "ref_gate_bound"
    ] is False
    assert summary["stop_line"]["external_storage_signoff_verdict_ready"] is False


def test_storage_handoff_dependency_blockers_current_rejects_unbound_external_signoff_candidate():
    module = _load_module()
    payload = _fixture_payload(module)
    external = copy.deepcopy(payload["restore_external_storage_signoff_current_summary"])
    external.pop("external_storage_signoff_verdict_candidate_packet", None)
    external["checks"][
        "external_storage_signoff_verdict_candidate_packet_shape_bound"
    ] = False

    summary = _summary(
        module,
        restore_external_storage_signoff_current_summary=external,
    )

    assert summary["current_binding_ready"] is False
    assert (
        summary["checks"]["external_storage_signoff_candidate_packet_shape_bound"]
        is False
    )
    external_row = _rows_by_id(summary)["external_storage_signoff_verdict"]
    assert external_row["ref_gate_bound"] is False
    assert external_row["source_stop_lines"]["candidate_packet_present"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_storage_handoff_dependency_blockers_current_rejects_accepted_manifest_candidate():
    module = _load_module()
    payload = _fixture_payload(module)
    manifest = copy.deepcopy(payload["restore_manifest_storage_flip_current_summary"])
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
    assert summary["checks"]["manifest_flip_candidate_packet_shape_bound"] is False
    assert summary["checks"]["manifest_flip_candidate_packet_not_accepted"] is False
    row = _rows_by_id(summary)["route_owner_manifest_storage_flip"]
    assert row["ref_gate_bound"] is False
    assert row["source_stop_lines"]["candidate_packet_accepted"] is True
    assert summary["stop_line"]["route_owner_manifest_storage_flip_ready"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_storage_handoff_dependency_blockers_current_rejects_handoff_stopline_overclaim():
    module = _load_module()
    payload = _fixture_payload(module)
    handoff = copy.deepcopy(payload["storage_artifact_handoff_current_summary"])
    handoff.pop("storage_handoff_human_authorization_current", None)

    summary = _summary(module, storage_artifact_handoff_current_summary=handoff)

    assert summary["current_binding_ready"] is False
    assert "authorized_by" not in summary
    assert (
        summary["checks"].get("storage_handoff_human_authorization_current_bound")
        is not True
    )
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False


def test_storage_handoff_dependency_blockers_current_rejects_unbound_storage_approval_candidate():
    module = _load_module()
    payload = _fixture_payload(module)
    approval = copy.deepcopy(payload["storage_approval_current_summary"])
    approval.pop("storage_approval_verdict_candidate_packet", None)
    approval["checks"]["storage_approval_verdict_candidate_packet_shape_bound"] = False

    summary = _summary(module, storage_approval_current_summary=approval)

    assert summary["current_binding_ready"] is False
    assert summary["checks"]["storage_approval_candidate_packet_shape_bound"] is False
    approval_row = _rows_by_id(summary)["storage_approval_verdict"]
    assert approval_row["ref_gate_bound"] is False
    assert approval_row["source_stop_lines"]["candidate_packet_present"] is False
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_storage_handoff_dependency_blockers_current_rejects_unbound_approval_closure_candidate():
    module = _load_module()
    payload = _fixture_payload(module)
    approval_review = copy.deepcopy(payload["approval_review_closure_current_summary"])
    approval_review.pop("approval_review_closure_candidate_packet", None)
    approval_review["checks"]["approval_review_closure_candidate_packet_shape_bound"] = (
        False
    )

    summary = _summary(
        module,
        approval_review_closure_current_summary=approval_review,
    )

    assert summary["current_binding_ready"] is False
    assert (
        summary["checks"]["approval_review_closure_candidate_packet_shape_bound"]
        is False
    )
    row = _rows_by_id(summary)["approval_review_closure"]
    assert row["ref_gate_bound"] is False
    assert row["source_stop_lines"]["candidate_packet_present"] is False
    assert summary["stop_line"]["approval_review_closure_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True


def test_storage_handoff_dependency_blockers_current_rejects_approval_closure_overclaim():
    module = _load_module()
    payload = _fixture_payload(module)
    approval_review = copy.deepcopy(payload["approval_review_closure_current_summary"])
    approval_review["authorized_closeout"]["sample_verdict_used"] = True

    summary = _summary(
        module,
        approval_review_closure_current_summary=approval_review,
    )

    assert summary["current_binding_ready"] is False
    assert "authorized_by" not in summary
    assert (
        summary["checks"].get("storage_handoff_human_authorization_current_bound")
        is not True
    )
    assert _rows_by_id(summary)["approval_review_closure"][
        "ref_gate_bound"
    ] is False
    assert summary["stop_line"]["approval_review_closure_ready"] is False
    assert summary["stop_line"]["python_retirement_ready"] is True
    assert summary["stop_line"]["storage_artifact_handoff_ready"] is False
