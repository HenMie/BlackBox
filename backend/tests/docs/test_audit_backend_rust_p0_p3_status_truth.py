from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_p0_p3_status_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_p0_p3_status_truth",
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
        "route_owner_approval_packet": (
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        "public_auth_gateway_verification": (
            REPO_ROOT / "docs/backend-rust/public-auth-gateway-verification.md"
        ).read_text(),
        "published_release_image_audit": (
            REPO_ROOT / "docs/backend-rust/published-release-image-audit-20260401.md"
        ).read_text(),
        "memory_rebuild_phase_c": (
            REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
        ).read_text(),
        "route_owner_artifact_readiness_audit": (
            REPO_ROOT
            / "scripts"
            / "audit_backend_rust_route_owner_artifact_readiness_truth.py"
        ).read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "phase5_blocker_partial_progress_summary": None,
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def _replace_in_section(markdown: str, heading: str, old: str, new: str) -> str:
    prefix, remainder = markdown.split(heading, 1)
    if old not in remainder:
        raise AssertionError(f"replacement needle not found in section {heading!r}: {old!r}")
    updated_remainder = remainder.replace(old, new, 1)
    return prefix + heading + updated_remainder


def test_repo_p0_p3_status_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "phase_a_ready": True,
        "phase_b_ready": True,
        "gate_b5_ready": True,
        "phase_c_ready": True,
        "route_owner_readiness_audit_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "p0_p3_status_truth_ready": True,
    }
    assert "p0-p3 repo-side status truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert summary["p0_p3_status_current"] == {
        "p0_p3_current_evidence_ready": False,
        "phase_a_status_evidence_ready": False,
        "phase_b_auth_hybrid_evidence_ready": False,
        "gate_b5_release_evidence_ready": False,
        "phase_c_status_evidence_ready": False,
        "phase5_blocker_evidence_ready": False,
        "p0_p3_dependency_chain_ready": False,
        "p0_p3_nonclaims_preserved": False,
    }
    assert summary["phase5_blocker_current_partial_progress"] == {
        "phase5_blocker_current_partial_progress_ready": False,
        "phase5_blocker_truth_ready": False,
        "python_retirement_current_partial_progress_ready": False,
        "python_retirement_blocker_truth_ready": False,
        "phase5_current_partial_progress_ready": False,
        "phase5_completion_truth_ready": False,
        "phase5_completion_still_blocked": False,
        "phase_e_g_current_partial_progress_ready": False,
        "phase_e_g_gap_truth_ready": False,
        "remaining_flow_plan_current_partial_progress_ready": False,
        "remaining_flow_plan_truth_ready": False,
        "full_replacement_current_plan_partial_progress_ready": False,
        "full_replacement_current_plan_truth_ready": False,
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


def test_phase5_blocker_partial_progress_artifact_tracks_blocker_fields():
    module = _load_module()

    assert module.PHASE5_BLOCKER_CURRENT_PARTIAL_PROGRESS_SUMMARY == (
        REPO_ROOT
        / ".omx/artifacts"
        / "phase5-blocker-after-python-retirement-blocker-fields-v3"
        / "summary.json"
    )


def _status_summary(
    *,
    phase_a_status_evidence: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "phase_a_status_evidence": phase_a_status_evidence
        or {
            "ready": True,
            "evidence_ref": "p0-p3/phase-a-status.json",
        },
        "phase_b_auth_hybrid_evidence": {
            "ready": True,
            "evidence_ref": "p0-p3/phase-b-auth-hybrid.json",
        },
        "gate_b5_release_evidence": {
            "ready": True,
            "evidence_ref": "p0-p3/gate-b5-release.json",
        },
        "phase_c_status_evidence": {
            "ready": True,
            "evidence_ref": "p0-p3/phase-c-status.json",
        },
        "phase5_blocker_evidence": {
            "ready": True,
            "evidence_ref": "p0-p3/phase5-blocker.json",
        },
        "stop_line": stop_line
        or {
            "p0_p3_status_truth_ready": True,
            "phase5_blocker_truth_ready": True,
            "phase5_completion_truth_ready": True,
            "broad_public_api_completion_beyond_ingress_ready": False,
            "python_retirement_ready": False,
        },
        "non_claims": non_claims
        or [
            "not completed Phase A external sign-off",
            "not completed Phase B auth retirement",
            "not Gate B.5 published-tag rollback closure",
            "not broad public `/api` completion beyond ingress default",
            "not storage/artifact ownership handoff",
            "not Phase 5 decommission",
            "not Python retirement",
        ],
    }


def _phase5_blocker_partial_progress_summary():
    return {
        "stop_line": {
            "phase5_blocker_truth_ready": True,
        },
        "python_retirement_current_partial_progress": {
            "python_retirement_current_partial_progress_ready": True,
            "python_retirement_blocker_truth_ready": True,
            "phase5_current_partial_progress_ready": True,
            "phase5_completion_truth_ready": True,
            "phase5_completion_still_blocked": True,
            "phase_e_g_current_partial_progress_ready": True,
            "phase_e_g_gap_truth_ready": True,
            "remaining_flow_plan_current_partial_progress_ready": True,
            "remaining_flow_plan_truth_ready": True,
            "full_replacement_current_plan_partial_progress_ready": True,
            "full_replacement_current_plan_truth_ready": True,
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
        },
    }


def test_status_summary_can_satisfy_current_evidence_only():
    module = _load_module()
    summary = _summary(module, status_summary=_status_summary())

    assert summary["p0_p3_status_current"] == {
        "p0_p3_current_evidence_ready": True,
        "phase_a_status_evidence_ready": True,
        "phase_b_auth_hybrid_evidence_ready": True,
        "gate_b5_release_evidence_ready": True,
        "phase_c_status_evidence_ready": True,
        "phase5_blocker_evidence_ready": True,
        "p0_p3_dependency_chain_ready": True,
        "p0_p3_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is True


def test_phase5_blocker_current_partial_progress_is_p0_p3_context_only():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_approval_packet=packet.replace(
            "Status: approval-ready packet (external sign-off pending)",
            "Status: approved packet",
            1,
        ),
        phase5_blocker_partial_progress_summary=(
            _phase5_blocker_partial_progress_summary()
        ),
    )

    assert summary["phase5_blocker_current_partial_progress"] == {
        "phase5_blocker_current_partial_progress_ready": True,
        "phase5_blocker_truth_ready": True,
        "python_retirement_current_partial_progress_ready": True,
        "python_retirement_blocker_truth_ready": True,
        "phase5_current_partial_progress_ready": True,
        "phase5_completion_truth_ready": True,
        "phase5_completion_still_blocked": True,
        "phase_e_g_current_partial_progress_ready": True,
        "phase_e_g_gap_truth_ready": True,
        "remaining_flow_plan_current_partial_progress_ready": True,
        "remaining_flow_plan_truth_ready": True,
        "full_replacement_current_plan_partial_progress_ready": True,
        "full_replacement_current_plan_truth_ready": True,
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
    assert summary["stop_line"]["phase_a_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_phase5_blocker_current_partial_progress_rejects_broad_cutover_overclaim():
    module = _load_module()
    progress_summary = _phase5_blocker_partial_progress_summary()
    progress_summary["python_retirement_current_partial_progress"][
        "broad_public_api_cutover_still_blocked"
    ] = False
    summary = _summary(
        module,
        phase5_blocker_partial_progress_summary=progress_summary,
    )

    assert summary["phase5_blocker_current_partial_progress"][
        "broad_public_api_cutover_still_blocked"
    ] is False
    assert summary["phase5_blocker_current_partial_progress"][
        "phase5_blocker_current_partial_progress_ready"
    ] is False


def test_phase5_blocker_current_partial_progress_rejects_f3_overclaim():
    module = _load_module()
    progress_summary = _phase5_blocker_partial_progress_summary()
    progress_summary["python_retirement_current_partial_progress"][
        "leader_only_f3_cutover_still_blocked"
    ] = False
    summary = _summary(
        module,
        phase5_blocker_partial_progress_summary=progress_summary,
    )

    assert summary["phase5_blocker_current_partial_progress"][
        "leader_only_f3_cutover_still_blocked"
    ] is False
    assert summary["phase5_blocker_current_partial_progress"][
        "phase5_blocker_current_partial_progress_ready"
    ] is False


def test_status_summary_rejects_missing_phase_a_evidence():
    module = _load_module()
    summary = _summary(
        module,
        status_summary=_status_summary(
            phase_a_status_evidence={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["p0_p3_status_current"]["phase_a_status_evidence_ready"] is False
    assert summary["p0_p3_status_current"]["p0_p3_current_evidence_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is True


def test_status_summary_rejects_premature_python_retirement_dependency():
    module = _load_module()
    summary = _summary(
        module,
        status_summary=_status_summary(
            stop_line={
                "p0_p3_status_truth_ready": True,
                "phase5_blocker_truth_ready": True,
                "phase5_completion_truth_ready": True,
                "broad_public_api_completion_beyond_ingress_ready": False,
                "python_retirement_ready": True,
            },
        ),
    )

    assert summary["p0_p3_status_current"]["p0_p3_dependency_chain_ready"] is False
    assert summary["p0_p3_status_current"]["p0_p3_current_evidence_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is True


def test_status_summary_rejects_phase_a_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        status_summary=_status_summary(
            non_claims=[
                "Phase A external sign-off is complete.",
                "not completed Phase B auth retirement",
                "not Gate B.5 published-tag rollback closure",
                "not broad public `/api` completion beyond ingress default",
                "not storage/artifact ownership handoff",
                "not Phase 5 decommission",
                "not Python retirement",
            ],
        ),
    )

    assert summary["p0_p3_status_current"]["p0_p3_nonclaims_preserved"] is False
    assert summary["p0_p3_status_current"]["p0_p3_current_evidence_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is True


def test_phase_a_packet_missing_external_pending_guard_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_approval_packet=packet.replace(
            "Status: approval-ready packet (external sign-off pending)",
            "Status: approved packet",
        ),
    )

    assert summary["stop_line"]["phase_a_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_phase_b_auth_missing_rust_owned_no_rollback_guard_fails_audit():
    module = _load_module()
    auth_doc = (
        REPO_ROOT / "docs/backend-rust/public-auth-gateway-verification.md"
    ).read_text()
    summary = _summary(
        module,
        public_auth_gateway_verification=auth_doc.replace(
            "This checklist verifies only the current Rust-owned auth route-family with no\nPython auth rollback target.",
            "This checklist verifies the full public API completion.",
        ),
    )

    assert summary["stop_line"]["phase_b_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_phase_b_auth_missing_no_python_rollback_target_fails_audit():
    module = _load_module()
    auth_doc = (
        REPO_ROOT / "docs/backend-rust/public-auth-gateway-verification.md"
    ).read_text()
    summary = _summary(
        module,
        public_auth_gateway_verification=auth_doc.replace(
            "there is no Python auth rollback target mounted in the Python FastAPI app",
            "auth fallback remains available in Python FastAPI",
            1,
        ),
    )

    assert summary["stop_line"]["phase_b_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_gate_b5_doc_missing_unproven_stop_line_fails_audit():
    module = _load_module()
    gate_doc = (
        REPO_ROOT / "docs/backend-rust/published-release-image-audit-20260401.md"
    ).read_text()
    summary = _summary(
        module,
        published_release_image_audit=gate_doc.replace(
            "published release tags and per-unit Docker manifests are both present for\n  the audited set",
            "published-tag rollback is complete",
        ),
    )

    assert summary["stop_line"]["gate_b5_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_phase5_blockers_missing_blocker_truth_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "Python retirement is still blocked by active Python ownership in storage/artifact surfaces plus production-path grep, rollback, migration-history, and Rust-only production verification gates.",
            "Python retirement is fully unblocked.",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_phase5_blockers_missing_storage_decomposition_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "instead of a single prose-only handoff summary.",
            "instead of broad handoff review.",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_route_owner_readiness_audit_missing_repaired_storage_context_fails_audit():
    module = _load_module()
    route_owner_readiness = (
        REPO_ROOT / "scripts" / "audit_backend_rust_route_owner_artifact_readiness_truth.py"
    ).read_text()
    summary = _summary(
        module,
        route_owner_artifact_readiness_audit=route_owner_readiness.replace(
            "pending storage sign-off row",
            "later runtime context",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_readiness_audit_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_readme_missing_storage_decomposition_binding_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=_replace_in_section(
            readme,
            "## Current execution addendum",
            "and the Phase 5 storage/artifact blocker\n   still grounded beneath the executable storage/artifact blocker decomposition",
            "still grounded beneath the blocker summary rather than broad cutover",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_readme_missing_route_owner_repaired_storage_binding_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=_replace_in_section(
            readme,
            "## Current execution addendum",
            "the repaired storage context\n   still nested under the pending route-owner / storage sign-off row rather\n   than approved-state narration,",
            "later runtime context,",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_phase_c_doc_missing_vectors_only_boundary_fails_audit():
    module = _load_module()
    phase_c = (
        REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
    ).read_text()
    summary = _summary(
        module,
        memory_rebuild_phase_c=phase_c.replace(
            "This artifact **does** claim Rust runtime ownership for the **vectors-only**\nmemory rebuild lane.",
            "This artifact claims full memory runtime ownership.",
            1,
        ),
    )

    assert summary["stop_line"]["phase_c_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_readme_missing_phase_c_read_internalization_summary_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=_replace_in_section(
            readme,
            "## Current execution addendum",
            "Phase C read/control-plane\n   internalization landed",
            "vectors-only Phase C landed",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_readme_missing_storage_handoff_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=_replace_in_section(
            readme,
            "## Current execution addendum",
            "That tmp drill helper remains repo-side tmp\n   drill env/override entrypoint only for repo-local recovery setup attempts,\n   not same-stack recovery, not cleanup-handoff proof, not storage/artifact\n   handoff, not Phase 5 decommission, and not Python retirement.",
            "That tmp drill helper remains repo-side tmp\n   drill env/override entrypoint only for repo-local recovery setup attempts,\n   not same-stack recovery, not cleanup-handoff proof, not storage planning,\n   not Phase 5 decommission, and not Python retirement.",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_readme_missing_tmp_drill_setup_only_boundary_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=_replace_in_section(
            readme,
            "## Current execution addendum",
            "That tmp drill helper remains repo-side tmp\n   drill env/override entrypoint only for repo-local recovery setup attempts,\n   not same-stack recovery, not cleanup-handoff proof, not storage/artifact\n   handoff, not Phase 5 decommission, and not Python retirement.",
            "That tmp drill helper remains repo-side tmp drill entrypoint for repo-local recovery setup attempts.",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_verification_missing_storage_handoff_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=_replace_in_section(
            verification,
            "## P0-P3 repo-side status truth audit",
            "- it does **not** prove storage/artifact ownership handoff\n- it does **not** prove Phase 5 decommission\n- it does **not** prove Python retirement",
            "- it does **not** prove Phase 5 decommission\n- it does **not** prove Python retirement",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_readme_missing_phase5_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=_replace_in_section(
            readme,
            "## Current execution addendum",
            "That tmp drill helper remains repo-side tmp\n   drill env/override entrypoint only for repo-local recovery setup attempts,\n   not same-stack recovery, not cleanup-handoff proof, not storage/artifact\n   handoff, not Phase 5 decommission, and not Python retirement.",
            "That tmp drill helper remains repo-side tmp\n   drill env/override entrypoint only for repo-local recovery setup attempts,\n   not same-stack recovery, not cleanup-handoff proof, not storage/artifact\n   handoff, and not Python retirement.",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_verification_missing_tmp_drill_same_stack_nonclaims_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=_replace_in_section(
            verification,
            "## P0-P3 repo-side status truth audit",
            "- it does **not** prove same-stack postgres/bootstrap recovery\n"
            "- it does **not** prove same-stack API recovery\n",
            "",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_verification_missing_phase5_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=_replace_in_section(
            verification,
            "## P0-P3 repo-side status truth audit",
            "- it does **not** prove Phase 5 decommission\n",
            "",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_verification_missing_storage_decomposition_binding_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=_replace_in_section(
            verification,
            "## P0-P3 repo-side status truth audit",
            "still keep the current P0-P3 repo-side status grounded beneath the executable\nstorage/artifact blocker decomposition while the repaired storage context",
            "the current P0-P3 repo-side status truthful.",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_verification_missing_route_owner_repaired_storage_binding_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=_replace_in_section(
            verification,
            "## P0-P3 repo-side status truth audit",
            "storage/artifact blocker decomposition while the repaired storage context\nstays confined to the still-pending route-owner / storage sign-off row and the\nbroad public `/api` status is ingress-default only, while the\ntmp drill helper stays framed as repo-side tmp drill entrypoint materialization",
            "status truth while the tmp drill helper stays framed as repo-side tmp drill entrypoint materialization",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False
