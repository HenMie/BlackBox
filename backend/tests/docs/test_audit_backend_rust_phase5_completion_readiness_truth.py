from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_phase5_completion_readiness_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase5_completion_readiness_truth",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _production_verification_current():
    return {
        "summary_kind": "rust_only_production_verification_current",
        "current_binding_ready": True,
        "checks": {
            "production_profile_current_bound": True,
            "default_compose_excludes_python_api_worker_scheduler": True,
            "rollback_profile_exposes_python_api_worker_scheduler": True,
            "python_retirement_nonclaims_preserved": True,
        },
        "stop_line": {
            "rust_only_production_verification_ready": True,
            "storage_artifact_handoff_ready": False,
            "approval_review_closure_ready": False,
            "phase5_completion_ready": False,
            "python_retirement_ready": False,
        },
    }


def _summary(module, **overrides):
    payload = {
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "phase_e_g_gap_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_phase_e_g_gap_truth.py"
        ).read_text(),
        "route_owner_readiness_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py"
        ).read_text(),
        "phase5_blocker_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_phase5_blocker_truth.py"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "storage_artifact_blocker_summary": None,
        "approval_review_closure_current_summary": None,
        "rust_only_production_verification_current_summary": (
            _production_verification_current()
        ),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_phase5_completion_readiness_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "phase5_blockers_ready": True,
        "route_owner_manifest_ready": True,
        "phase_e_g_gap_audit_ready": True,
        "route_owner_readiness_audit_ready": True,
        "phase5_blocker_audit_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "phase5_completion_truth_ready": True,
    }
    assert summary["phase5_completion_ready"] is False
    assert summary["blocked_by"] == [
        "storage_artifact_handoff_ready",
        "approval_review_closure_ready",
        "python_retirement_ready",
    ]
    assert summary["readiness"]["rust_only_production_verification_ready"] is True
    assert summary["phase5_completion_current"] == {
        "phase5_completion_current_ready": False,
        "all_completion_domains_ready": False,
        "completion_dependency_chain_ready": False,
        "python_retirement_proof_ready": False,
        "phase5_completion_nonclaims_preserved": False,
    }
    assert summary["phase_e_g_current_partial_progress"] == {
        "phase_e_g_current_partial_progress_ready": False,
        "phase_e_g_gap_truth_ready": False,
        "remaining_flow_plan_current_partial_progress_ready": False,
        "remaining_flow_plan_truth_ready": False,
        "full_replacement_current_plan_partial_progress_ready": False,
        "full_replacement_current_plan_truth_ready": False,
        "phase5_completion_truth_ready": False,
        "broad_api_readiness_current_partial_progress_ready": False,
        "broad_api_readiness_gate_truth_ready": False,
        "phase_f_broad_cutover_still_blocked": False,
        "leader_only_f3_cutover_still_blocked": False,
        "storage_artifact_partial_progress_ready": False,
        "storage_artifact_handoff_still_blocked": False,
        "broad_public_api_cutover_still_blocked": False,
        "python_retirement_still_blocked": False,
        "safe_current_lane_still_bounded_prep": False,
        "remaining_flow_plan_still_approval_first_only": False,
        "phase_e_g_gap_closure_still_blocked": False,
    }
    assert summary["storage_artifact_partial_progress"] == {
        "storage_artifact_partial_progress_ready": False,
        "restore_artifact_partial_prerequisites_ready": False,
        "rust_restore_execution_effects_packet_ready": False,
        "same_effects_python_rollback_visibility_ready": False,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False,
        "restore_after_effects_current_partial_progress_ready": False,
        "restore_after_effects_current_bound": False,
        "external_storage_signoff_for_restore_transfer_ready": False,
        "route_owner_manifest_restore_storage_flip_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "rollback_after_rust_restore_effects_still_blocked": False,
        "restore_after_effects_rollback_current_ready": False,
        "uploads_extraction_owner_transfer_ready": False,
        "storage_artifact_handoff_still_blocked": False,
    }
    assert summary["approval_review_partial_progress"] == {
        "approval_review_partial_progress_ready": False,
        "approval_review_current_binding_ready": False,
        "approval_review_dependency_chain_ready": False,
        "phase_a_signoff_current_ready": False,
        "route_owner_approval_current_ready": False,
        "storage_approval_current_ready": False,
        "shadow_review_current_ready": False,
        "approved_closure_signoff_still_pending": False,
        "approval_review_nonclaims_preserved": False,
        "approval_review_closure_still_blocked": False,
    }
    assert "truthful no" in summary["conclusion"].lower()


def test_phase_e_g_partial_progress_artifact_tracks_blocker_fields():
    module = _load_module()

    assert module.PHASE_E_G_GAP_CURRENT_PARTIAL_PROGRESS_SUMMARY == (
        REPO_ROOT
        / ".omx/artifacts"
        / "phase-e-g-after-remaining-flow-blocker-fields-v3"
        / "summary.json"
    )


def test_storage_artifact_blocker_source_prefers_current_with_legacy_fallback(tmp_path):
    module = _load_module()

    assert module.STORAGE_ARTIFACT_BLOCKER_CURRENT_SUMMARY == (
        REPO_ROOT / ".omx/artifacts/storage-artifact-blocker-current/summary.json"
    )
    assert module.STORAGE_ARTIFACT_BLOCKER_LEGACY_RESTORE_PREREQS_SUMMARY == (
        REPO_ROOT
        / ".omx/artifacts"
        / "storage-artifact-blocker-after-restore-prereqs-binding"
        / "summary.json"
    )

    current = tmp_path / "current.json"
    legacy = tmp_path / "legacy.json"
    current.write_text('{"source": "current"}')
    legacy.write_text('{"source": "legacy"}')

    assert module._read_first_json_if_exists(current, legacy) == {"source": "current"}
    current.unlink()
    assert module._read_first_json_if_exists(current, legacy) == {"source": "legacy"}


def _phase5_completion_summary(module, *, domain_overrides=None, non_claims=None):
    domains = {
        domain: {
            "ready": True,
            "evidence_ref": f"phase5-completion/{idx}.json",
        }
        for idx, domain in enumerate(module.EXPECTED_COMPLETION_DOMAINS)
    }
    if domain_overrides:
        for domain, override in domain_overrides.items():
            domains[domain].update(override)
    return {
        "completion_domains": domains,
        "python_retirement": {
            "ready": True,
            "evidence_ref": "phase5-completion/python-retirement.json",
        },
        "stop_line": {
            "broad_public_api_cutover_ready": True,
            "remaining_python_router_retirement_ready": True,
            "runtime_scheduler_handoff_ready": True,
            "storage_artifact_handoff_ready": True,
            "approval_review_closure_ready": True,
            "python_retirement_ready": True,
            "rust_only_production_verification_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not bypass Rust-only production verification.",
            "It does not authorize deleting historical Python migration artifacts.",
        ],
    }


def _storage_artifact_blocker_summary():
    return {
        "storage_artifact_handoff_current": {
            "storage_artifact_handoff_current_ready": False,
        },
        "restore_artifact_partial_prerequisites_current": {
            "restore_artifact_partial_prerequisites_ready": True,
            "rust_restore_execution_effects_packet_ready": True,
            "same_effects_python_rollback_visibility_ready": True,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
            "storage_artifact_handoff_still_blocked": True,
            "restore_partial_prereq_nonclaims_preserved": True,
        },
        "restore_after_effects_current": {
            "restore_after_effects_current_bound": True,
            "restore_after_effects_current_partial_progress_ready": True,
            "official_restore_worker_image_proof_ready": True,
            "rust_restore_execution_effects_packet_ready": True,
            "same_effects_python_rollback_visibility_ready": True,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
            "external_storage_signoff_for_restore_transfer_ready": False,
            "route_owner_manifest_restore_storage_flip_ready": False,
            "rollback_after_rust_restore_effects_ready": False,
            "rollback_after_rust_restore_effects_still_blocked": True,
            "restore_after_effects_rollback_current_ready": False,
            "uploads_extraction_owner_transfer_ready": False,
            "storage_artifact_handoff_still_blocked": True,
            "python_retirement_still_blocked": True,
            "restore_after_effects_nonclaims_preserved": True,
        },
    }


def _storage_artifact_blocker_g087_mixed_summary():
    return {
        "storage_artifact_handoff_current": {
            "storage_artifact_handoff_current_ready": False,
        },
        "restore_artifact_partial_prerequisites_current": {
            "restore_artifact_partial_prerequisites_ready": False,
            "rust_restore_execution_effects_packet_ready": True,
            "same_effects_python_rollback_visibility_ready": False,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False,
            "storage_artifact_handoff_still_blocked": True,
            "restore_partial_prereq_nonclaims_preserved": True,
        },
        "restore_after_effects_current": {
            "restore_after_effects_current_bound": True,
            "restore_after_effects_current_partial_progress_ready": False,
            "official_restore_worker_image_proof_ready": True,
            "rust_restore_execution_effects_packet_ready": True,
            "same_effects_python_rollback_visibility_ready": False,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False,
            "external_storage_signoff_for_restore_transfer_ready": False,
            "route_owner_manifest_restore_storage_flip_ready": False,
            "rollback_after_rust_restore_effects_ready": False,
            "rollback_after_rust_restore_effects_still_blocked": True,
            "restore_after_effects_rollback_current_ready": False,
            "uploads_extraction_owner_transfer_ready": False,
            "storage_artifact_handoff_still_blocked": True,
            "python_retirement_still_blocked": True,
            "restore_after_effects_nonclaims_preserved": True,
        },
    }


def _phase_e_g_gap_partial_progress_summary():
    return {
        "remaining_flow_plan_current_partial_progress": {
            "remaining_flow_plan_current_partial_progress_ready": True,
            "remaining_flow_plan_truth_ready": True,
            "full_replacement_current_plan_partial_progress_ready": True,
            "full_replacement_current_plan_truth_ready": True,
            "phase5_completion_truth_ready": True,
            "broad_api_readiness_current_partial_progress_ready": True,
            "broad_api_readiness_gate_truth_ready": True,
            "phase_f_broad_cutover_still_blocked": True,
            "leader_only_f3_cutover_still_blocked": True,
            "phase_e_g_current_partial_progress_ready": True,
            "phase_e_g_gap_truth_ready": True,
            "storage_artifact_partial_progress_ready": True,
            "storage_artifact_handoff_still_blocked": True,
            "broad_public_api_cutover_still_blocked": True,
            "python_retirement_still_blocked": True,
            "safe_current_lane_still_bounded_prep": True,
            "remaining_flow_plan_still_approval_first_only": True,
        },
        "phase_e_g_gap_closure_current": {
            "phase_e_g_gap_closure_current_ready": False,
            "phase_e_gap_closure_ready": False,
            "phase_g_gap_closure_ready": False,
            "phase_e_g_dependency_chain_ready": False,
            "phase_e_g_nonclaims_preserved": False,
        },
        "stop_line": {
            "phase_e_g_gap_truth_ready": True,
        },
        "conclusion": (
            "Phase E/G gap truth is now explicit and executable across the "
            "remaining-flow plan, Phase 5 blocker matrix, storage ADR/drill, "
            "route-owner packet, README index, and verification map. The repo "
            "keeps both phases grounded as blocker-burn-down truth only: "
            "Phase E still lacks old-cleaner disablement, rollback "
            "discoverability after a real handoff, cleanup authority "
            "single-chain transfer, and external storage sign-off, while "
            "Phase G no longer treats broad public ingress or source-bound "
            "runtime/scheduler as the blocking gaps but still lacks "
            "storage/artifact owner migration, approval closure, Rust-only "
            "production verification, production-path cleanup, "
            "post-retirement rollback/migration-history proof, and Python "
            "retirement proof."
        ),
    }


def _approval_review_closure_current_summary():
    return {
        "current_binding_ready": True,
        "checks": {
            "approval_review_dependency_chain_ready": True,
            "approved_closure_signoff_still_pending": True,
            "approval_review_nonclaims_preserved": True,
        },
        "approval_review_closure_signoff": {
            "ready": False,
            "verdict": "pending",
            "approver": "",
            "evidence_ref": "",
        },
        "stop_line": {
            "phase_a_signoff_current_ready": True,
            "route_owner_approval_current_ready": True,
            "storage_approval_current_ready": True,
            "shadow_review_current_ready": True,
        },
    }


def test_phase5_completion_summary_can_satisfy_current_completion_only():
    module = _load_module()
    summary = _summary(
        module,
        phase5_completion_summary=_phase5_completion_summary(module),
    )

    assert summary["phase5_completion_current"] == {
        "phase5_completion_current_ready": True,
        "all_completion_domains_ready": True,
        "completion_dependency_chain_ready": True,
        "python_retirement_proof_ready": True,
        "phase5_completion_nonclaims_preserved": True,
    }
    assert summary["phase5_completion_ready"] is False
    assert summary["blocked_by"] == [
        "storage_artifact_handoff_ready",
        "approval_review_closure_ready",
        "python_retirement_ready",
    ]
    assert summary["stop_line"]["phase5_completion_truth_ready"] is True


def test_phase_e_g_current_partial_progress_is_phase5_context_only():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "Auth no longer blocks Phase 5 via a Python auth rollback target",
            "Auth status is tracked elsewhere",
            1,
        ),
        phase_e_g_gap_partial_progress_summary=(
            _phase_e_g_gap_partial_progress_summary()
        ),
    )

    assert summary["phase_e_g_current_partial_progress"] == {
        "phase_e_g_current_partial_progress_ready": True,
        "phase_e_g_gap_truth_ready": True,
        "remaining_flow_plan_current_partial_progress_ready": True,
        "remaining_flow_plan_truth_ready": True,
        "full_replacement_current_plan_partial_progress_ready": True,
        "full_replacement_current_plan_truth_ready": True,
        "phase5_completion_truth_ready": True,
        "broad_api_readiness_current_partial_progress_ready": True,
        "broad_api_readiness_gate_truth_ready": True,
        "phase_f_broad_cutover_still_blocked": True,
        "leader_only_f3_cutover_still_blocked": True,
        "storage_artifact_partial_progress_ready": True,
        "storage_artifact_handoff_still_blocked": True,
        "broad_public_api_cutover_still_blocked": True,
        "python_retirement_still_blocked": True,
        "safe_current_lane_still_bounded_prep": True,
        "remaining_flow_plan_still_approval_first_only": True,
        "phase_e_g_gap_closure_still_blocked": True,
    }
    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_completion_truth_ready"] is False


def test_phase_e_g_current_partial_progress_tracks_broad_cutover_as_historical_context():
    module = _load_module()
    phase_e_g_summary = _phase_e_g_gap_partial_progress_summary()
    phase_e_g_summary["remaining_flow_plan_current_partial_progress"][
        "broad_public_api_cutover_still_blocked"
    ] = False
    summary = _summary(
        module,
        phase_e_g_gap_partial_progress_summary=phase_e_g_summary,
    )

    assert summary["phase_e_g_current_partial_progress"][
        "broad_public_api_cutover_still_blocked"
    ] is False
    assert summary["phase_e_g_current_partial_progress"][
        "phase_e_g_current_partial_progress_ready"
    ] is False
    assert summary["readiness"]["broad_public_api_cutover_ready"] is True


def test_phase_e_g_current_partial_progress_rejects_f3_overclaim():
    module = _load_module()
    phase_e_g_summary = _phase_e_g_gap_partial_progress_summary()
    phase_e_g_summary["remaining_flow_plan_current_partial_progress"][
        "leader_only_f3_cutover_still_blocked"
    ] = False
    summary = _summary(
        module,
        phase_e_g_gap_partial_progress_summary=phase_e_g_summary,
    )

    assert summary["phase_e_g_current_partial_progress"][
        "leader_only_f3_cutover_still_blocked"
    ] is False
    assert summary["phase_e_g_current_partial_progress"][
        "phase_e_g_current_partial_progress_ready"
    ] is False


def test_storage_artifact_partial_progress_does_not_satisfy_phase5_completion():
    module = _load_module()
    summary = _summary(
        module,
        storage_artifact_blocker_summary=_storage_artifact_blocker_summary(),
    )

    assert summary["storage_artifact_partial_progress"] == {
        "storage_artifact_partial_progress_ready": True,
        "restore_artifact_partial_prerequisites_ready": True,
        "rust_restore_execution_effects_packet_ready": True,
        "same_effects_python_rollback_visibility_ready": True,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": True,
        "restore_after_effects_current_partial_progress_ready": True,
        "restore_after_effects_current_bound": True,
        "external_storage_signoff_for_restore_transfer_ready": False,
        "route_owner_manifest_restore_storage_flip_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "rollback_after_rust_restore_effects_still_blocked": True,
        "restore_after_effects_rollback_current_ready": False,
        "uploads_extraction_owner_transfer_ready": False,
        "storage_artifact_handoff_still_blocked": True,
    }
    assert summary["readiness"]["storage_artifact_handoff_ready"] is False


def test_storage_artifact_partial_progress_accepts_rollback_after_effects_current_packet():
    module = _load_module()
    blocker_summary = _storage_artifact_blocker_summary()
    blocker_summary["restore_after_effects_current"][
        "rollback_after_rust_restore_effects_ready"
    ] = True
    blocker_summary["restore_after_effects_current"][
        "rollback_after_rust_restore_effects_still_blocked"
    ] = False
    blocker_summary["restore_after_effects_current"][
        "restore_after_effects_rollback_current_ready"
    ] = True

    summary = _summary(
        module,
        storage_artifact_blocker_summary=blocker_summary,
    )

    assert summary["storage_artifact_partial_progress"][
        "storage_artifact_partial_progress_ready"
    ] is True
    assert summary["storage_artifact_partial_progress"][
        "rollback_after_rust_restore_effects_ready"
    ] is True
    assert summary["storage_artifact_partial_progress"][
        "rollback_after_rust_restore_effects_still_blocked"
    ] is False
    assert summary["storage_artifact_partial_progress"][
        "restore_after_effects_rollback_current_ready"
    ] is True
    assert summary["readiness"]["storage_artifact_handoff_ready"] is False
    assert summary["phase5_completion_ready"] is False


def test_storage_artifact_partial_progress_binds_g087_mixed_restore_packet():
    module = _load_module()
    summary = _summary(
        module,
        storage_artifact_blocker_summary=(
            _storage_artifact_blocker_g087_mixed_summary()
        ),
    )

    assert summary["storage_artifact_partial_progress"] == {
        "storage_artifact_partial_progress_ready": False,
        "restore_artifact_partial_prerequisites_ready": False,
        "rust_restore_execution_effects_packet_ready": True,
        "same_effects_python_rollback_visibility_ready": False,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False,
        "restore_after_effects_current_partial_progress_ready": False,
        "restore_after_effects_current_bound": True,
        "external_storage_signoff_for_restore_transfer_ready": False,
        "route_owner_manifest_restore_storage_flip_ready": False,
        "rollback_after_rust_restore_effects_ready": False,
        "rollback_after_rust_restore_effects_still_blocked": True,
        "restore_after_effects_rollback_current_ready": False,
        "uploads_extraction_owner_transfer_ready": False,
        "storage_artifact_handoff_still_blocked": True,
    }
    assert summary["readiness"]["storage_artifact_handoff_ready"] is False
    assert summary["readiness"]["python_retirement_ready"] is False
    assert summary["phase5_completion_ready"] is False


def test_approval_review_partial_progress_tracks_pending_signoff_only():
    module = _load_module()
    summary = _summary(
        module,
        approval_review_closure_current_summary=(
            _approval_review_closure_current_summary()
        ),
    )

    assert summary["approval_review_partial_progress"] == {
        "approval_review_partial_progress_ready": True,
        "approval_review_current_binding_ready": True,
        "approval_review_dependency_chain_ready": True,
        "phase_a_signoff_current_ready": True,
        "route_owner_approval_current_ready": True,
        "storage_approval_current_ready": True,
        "shadow_review_current_ready": True,
        "approved_closure_signoff_still_pending": True,
        "approval_review_nonclaims_preserved": True,
        "approval_review_closure_still_blocked": True,
    }
    assert summary["readiness"]["approval_review_closure_ready"] is False


def test_approval_review_partial_progress_rejects_missing_pending_signoff():
    module = _load_module()
    payload = _approval_review_closure_current_summary()
    payload["approval_review_closure_signoff"]["verdict"] = "approved"
    payload["approval_review_closure_signoff"]["ready"] = True
    payload["checks"]["approved_closure_signoff_still_pending"] = False

    summary = _summary(
        module,
        approval_review_closure_current_summary=payload,
    )

    assert summary["approval_review_partial_progress"][
        "approval_review_partial_progress_ready"
    ] is False
    assert summary["approval_review_partial_progress"][
        "approved_closure_signoff_still_pending"
    ] is False
    assert summary["phase5_completion_ready"] is False
    assert "storage_artifact_handoff_ready" in summary["blocked_by"]


def test_storage_artifact_partial_progress_rejects_handoff_claim():
    module = _load_module()
    blocker_summary = _storage_artifact_blocker_summary()
    blocker_summary["storage_artifact_handoff_current"][
        "storage_artifact_handoff_current_ready"
    ] = True

    summary = _summary(
        module,
        storage_artifact_blocker_summary=blocker_summary,
    )

    assert summary["storage_artifact_partial_progress"][
        "storage_artifact_partial_progress_ready"
    ] is False
    assert summary["storage_artifact_partial_progress"][
        "storage_artifact_handoff_still_blocked"
    ] is False


def test_storage_artifact_partial_progress_rejects_rollback_after_effects_claim():
    module = _load_module()
    blocker_summary = _storage_artifact_blocker_summary()
    blocker_summary["restore_after_effects_current"][
        "rollback_after_rust_restore_effects_ready"
    ] = True
    blocker_summary["restore_after_effects_current"][
        "rollback_after_rust_restore_effects_still_blocked"
    ] = False

    summary = _summary(
        module,
        storage_artifact_blocker_summary=blocker_summary,
    )

    assert summary["storage_artifact_partial_progress"][
        "storage_artifact_partial_progress_ready"
    ] is False
    assert summary["storage_artifact_partial_progress"][
        "rollback_after_rust_restore_effects_ready"
    ] is True
    assert summary["readiness"]["storage_artifact_handoff_ready"] is False


def test_phase5_completion_summary_rejects_missing_domain_evidence():
    module = _load_module()
    summary = _summary(
        module,
        phase5_completion_summary=_phase5_completion_summary(
            module,
            domain_overrides={
                "runtime_scheduler_handoff_ready": {"evidence_ref": ""},
            },
        ),
    )

    assert summary["phase5_completion_current"][
        "all_completion_domains_ready"
    ] is False
    assert summary["phase5_completion_current"][
        "phase5_completion_current_ready"
    ] is False
    assert summary["phase5_completion_ready"] is False


def test_phase5_completion_summary_rejects_nonclaim_overreach():
    module = _load_module()
    summary = _summary(
        module,
        phase5_completion_summary=_phase5_completion_summary(
            module,
            non_claims=[
                "Phase 5 completion bypasses Rust-only production verification.",
            ],
        ),
    )

    assert summary["phase5_completion_current"][
        "phase5_completion_nonclaims_preserved"
    ] is False
    assert summary["phase5_completion_current"][
        "phase5_completion_current_ready"
    ] is False
    assert summary["phase5_completion_ready"] is False


def test_phase5_blocker_missing_auth_retired_boundary_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "Auth no longer blocks Phase 5 via a Python auth rollback target",
            "Auth status is tracked elsewhere",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["phase5_completion_truth_ready"] is False


def test_route_owner_manifest_missing_media_python_owner_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "`/api/v1/media` media/image pipeline",
            "`/api/v1/media` media/image handoff",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["phase5_completion_truth_ready"] is False


def test_route_owner_manifest_media_storage_owner_flip_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "n/a | Rust route-scoped user media only; broad storage/artifact ownership handoff remains Python/pending | n/a |",
            "n/a | Rust | Python |",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["phase5_completion_truth_ready"] is False


def test_route_owner_manifest_missing_split_backup_trigger_row_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "Rust-owned route-family (exact backup trigger exception -> Rust; no mounted Python backup public ingress rollback target)",
            "Python-owned backup trigger with mounted Python rollback target",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["phase5_completion_truth_ready"] is False


def test_phase_e_g_gap_audit_missing_python_retirement_proof_phrase_fails_audit():
    module = _load_module()
    phase_e_g = (REPO_ROOT / "scripts/audit_backend_rust_phase_e_g_gap_truth.py").read_text()
    summary = _summary(
        module,
        phase_e_g_gap_audit=phase_e_g.replace(
            "and Python retirement proof.",
            "and later retirement follow-up.",
            1,
        ),
    )

    assert summary["stop_line"]["phase_e_g_gap_audit_ready"] is False
    assert summary["stop_line"]["phase5_completion_truth_ready"] is False


def test_route_owner_readiness_missing_pending_signoff_phrase_fails_audit():
    module = _load_module()
    route_owner = (
        REPO_ROOT / "scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py"
    ).read_text()
    summary = _summary(
        module,
        route_owner_readiness_audit=route_owner.replace(
            "approval-ready with external verdict pending only",
            "approval-ready with later verdict handling",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_readiness_audit_ready"] is False
    assert summary["stop_line"]["phase5_completion_truth_ready"] is False


def test_readme_missing_phase5_completion_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_phase5_completion_readiness_truth.py`",
            "`removed_phase5_completion_readiness_truth.py`",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase5_completion_truth_ready"] is False


def test_verification_missing_public_python_rollback_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    section_start = verification.index("## Phase 5 completion readiness truth audit")
    section_end = verification.index("## Python-retirement blocker truth audit")
    section = verification[section_start:section_end]
    summary = _summary(
        module,
        verification_evidence=(
            verification[:section_start]
            + section.replace(
                "does **not** prove public Python router rollback restoration",
                "does **not** prove route-family closure",
                1,
            )
            + verification[section_end:]
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase5_completion_truth_ready"] is False


def test_phase5_blocker_audit_missing_executable_truth_phrase_fails_audit():
    module = _load_module()
    blocker_audit = (
        REPO_ROOT / "scripts/audit_backend_rust_phase5_blocker_truth.py"
    ).read_text()
    summary = _summary(
        module,
        phase5_blocker_audit=blocker_audit.replace(
            '"Phase 5 blocker truth is now explicit and executable across the "',
            '"Phase 5 blocker truth is summarized elsewhere "',
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blocker_audit_ready"] is False
    assert summary["stop_line"]["phase5_completion_truth_ready"] is False


def test_phase5_blocker_audit_missing_manifest_truth_anchor_fails_audit():
    module = _load_module()
    blocker_audit = (
        REPO_ROOT / "scripts/audit_backend_rust_phase5_blocker_truth.py"
    ).read_text()
    summary = _summary(
        module,
        phase5_blocker_audit=blocker_audit.replace(
            '"blocker matrix, route-owner manifest, README index, and verification map: auth hybrid, "',
            '"blocker matrix, README index, and verification map: auth hybrid, "',
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blocker_audit_ready"] is False
    assert summary["stop_line"]["phase5_completion_truth_ready"] is False
