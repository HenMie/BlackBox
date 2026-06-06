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
        "broad_public_api_cutover_ready",
        "auth_retirement_ready",
        "runtime_scheduler_handoff_ready",
        "storage_artifact_handoff_ready",
        "approval_review_closure_ready",
        "python_retirement_ready",
    ]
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
        "storage_artifact_handoff_still_blocked": False,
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
            "auth_retirement_ready": True,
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
            "Phase G still lacks broad public `/api` cutover, full "
            "runtime/storage owner migration, approval closure, and Python "
            "retirement proof."
        ),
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
        "broad_public_api_cutover_ready",
        "auth_retirement_ready",
        "runtime_scheduler_handoff_ready",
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
            "this blocks truthful Phase 5 completion",
            "this is tracked elsewhere",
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


def test_phase_e_g_current_partial_progress_rejects_broad_cutover_overclaim():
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
        "storage_artifact_handoff_still_blocked": True,
    }
    assert summary["readiness"]["storage_artifact_handoff_ready"] is False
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


def test_phase5_blocker_missing_auth_completion_boundary_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "this blocks truthful Phase 5 completion",
            "this is tracked elsewhere",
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
            "n/a | Python (Rust direct upload/delete sidecars and candidate_write file write/delete/visibility prep only; "
            "no storage handoff) | Python |",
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
            "| `/api/v1/data` backup trigger (`POST /backup`) | hybrid (gateway exact-match → Rust) | production | hybrid (Rust public trigger handler; Python router still mounted for rollback) | Rust | Rust | Python | Python |",
            "| `/api/v1/data` backup trigger (`POST /backup`) | Python | production | Python | Python | Python | Python | Python |",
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
            2,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["phase5_completion_truth_ready"] is False


def test_verification_missing_auth_retirement_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    section_start = verification.index("## Phase 5 completion readiness truth audit")
    section_end = verification.index("## Remaining-flow plan truth audit")
    section = verification[section_start:section_end]
    summary = _summary(
        module,
        verification_evidence=(
            verification[:section_start]
            + section.replace(
                "does **not** prove auth retirement",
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
