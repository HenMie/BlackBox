from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_route_owner_artifact_readiness_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_route_owner_artifact_readiness_truth",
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
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "control_plane_runbook": (
            REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
        ).read_text(),
        "rollback_drill_plan": (
            REPO_ROOT / "docs/backend-rust/rollback-drill-plan.md"
        ).read_text(),
        "route_owner_switch_live_exercise": (
            REPO_ROOT / "docs/backend-rust/route-owner-switch-live-exercise-20260328.md"
        ).read_text(),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def _replace_in_section(
    content: str,
    heading: str,
    old: str,
    new: str,
    *,
    count: int = 1,
) -> str:
    marker = f"{heading}\n"
    before, sep, after = content.partition(marker)
    assert sep, f"missing section heading: {heading}"

    next_heading = after.find("\n## ")
    if next_heading == -1:
        section = after
        tail = ""
    else:
        section = after[:next_heading]
        tail = after[next_heading:]

    updated = section.replace(old, new, count)
    assert updated != section, f"missing section content to replace: {old}"
    return f"{before}{sep}{updated}{tail}"


def test_repo_route_owner_artifact_readiness_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "route_owner_packet_ready": True,
        "route_owner_manifest_ready": True,
        "control_plane_runbook_ready": True,
        "rollback_drill_plan_ready": True,
        "route_owner_switch_live_exercise_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "route_owner_artifact_readiness_truth_ready": True,
    }
    assert "route-owner artifact readiness truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert summary["route_owner_approval_current"] == {
        "route_owner_approval_current_ready": False,
        "approved_route_owner_signoff_ready": False,
        "approved_rollback_owner_signoff_ready": False,
        "route_owner_approval_dependency_chain_ready": False,
        "route_owner_approval_nonclaims_preserved": False,
    }


def _route_owner_approval_summary(
    *,
    route_owner_signoff: dict | None = None,
    rollback_owner_signoff: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    signoff = {
        "ready": True,
        "approver": "external-reviewer",
        "verdict": "approved",
        "evidence_ref": "route-owner/approval.json",
    }
    return {
        "route_owner_signoff": route_owner_signoff or dict(signoff),
        "rollback_owner_signoff": rollback_owner_signoff or dict(signoff),
        "stop_line": stop_line
        or {
            "route_owner_artifact_approved": True,
            "rollback_owner_artifact_approved": True,
            "route_owner_manifest_approval_ready": True,
            "control_plane_runbook_ready": True,
            "rollback_drill_plan_ready": True,
            "shadow_review_approval_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove broad public /api cutover.",
            "It does not prove storage/artifact handoff.",
            "It does not prove Python retirement.",
        ],
    }


def test_route_owner_approval_summary_can_satisfy_approval_only():
    module = _load_module()
    summary = _summary(
        module,
        route_owner_approval_summary=_route_owner_approval_summary(),
    )

    assert summary["route_owner_approval_current"] == {
        "route_owner_approval_current_ready": True,
        "approved_route_owner_signoff_ready": True,
        "approved_rollback_owner_signoff_ready": True,
        "route_owner_approval_dependency_chain_ready": True,
        "route_owner_approval_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is True


def test_route_owner_approval_summary_rejects_missing_approver():
    module = _load_module()
    summary = _summary(
        module,
        route_owner_approval_summary=_route_owner_approval_summary(
            route_owner_signoff={
                "ready": True,
                "approver": "",
                "verdict": "approved",
                "evidence_ref": "route-owner/approval.json",
            },
        ),
    )

    assert summary["route_owner_approval_current"][
        "approved_route_owner_signoff_ready"
    ] is False
    assert summary["route_owner_approval_current"][
        "route_owner_approval_current_ready"
    ] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is True


def test_route_owner_approval_summary_rejects_missing_shadow_review_dependency():
    module = _load_module()
    summary = _summary(
        module,
        route_owner_approval_summary=_route_owner_approval_summary(
            stop_line={
                "route_owner_artifact_approved": True,
                "rollback_owner_artifact_approved": True,
                "route_owner_manifest_approval_ready": True,
                "control_plane_runbook_ready": True,
                "rollback_drill_plan_ready": True,
                "shadow_review_approval_ready": False,
            },
        ),
    )

    assert summary["route_owner_approval_current"][
        "route_owner_approval_dependency_chain_ready"
    ] is False
    assert summary["route_owner_approval_current"][
        "route_owner_approval_current_ready"
    ] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is True


def test_route_owner_approval_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        route_owner_approval_summary=_route_owner_approval_summary(
            non_claims=["Route-owner approval proves broad public /api cutover."],
        ),
    )

    assert summary["route_owner_approval_current"][
        "route_owner_approval_nonclaims_preserved"
    ] is False
    assert summary["route_owner_approval_current"][
        "route_owner_approval_current_ready"
    ] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is True


def test_packet_missing_external_verdict_pending_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_approval_packet=packet.replace(
            "Approval-ready; external verdict pending",
            "Approved and signed off",
        ),
    )

    assert summary["stop_line"]["route_owner_packet_ready"] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is False


def test_packet_missing_auth_no_python_scope_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_approval_packet=packet.replace(
            "auth Rust-owned/no-Python-rollback scope now also needs to be explicitly frozen into the reviewed scope",
            "auth follow-up scope is documented",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_packet_ready"] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is False


def test_manifest_missing_storage_owner_pending_boundary_fails_audit():
    module = _load_module()
    manifest = (
        REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "storage/artifact ownership remains Python until storage ADR approval",
            "storage ownership is approved",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is False


def test_manifest_missing_media_storage_boundary_fails_audit():
    module = _load_module()
    manifest = (
        REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "broad storage/artifact ownership handoff remains Python/pending",
            "broad storage/artifact ownership handoff is approved",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is False


def test_runbook_missing_approval_ready_stop_line_fails_audit():
    module = _load_module()
    runbook = (
        REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
    ).read_text()
    summary = _summary(
        module,
        control_plane_runbook=runbook.replace(
            "approval-ready draft for the current narrow candidate-write",
            "This runbook is the approved route-owner artifact.",
        ),
    )

    assert summary["stop_line"]["control_plane_runbook_ready"] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is False


def test_rollback_plan_missing_approved_route_owner_nonclaim_fails_audit():
    module = _load_module()
    plan = (REPO_ROOT / "docs/backend-rust/rollback-drill-plan.md").read_text()
    summary = _summary(
        module,
        rollback_drill_plan=plan.replace(
            "approved route-owner artifact",
            "finalized owner state",
        ),
    )

    assert summary["stop_line"]["rollback_drill_plan_ready"] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is False


def test_live_exercise_missing_approval_status_gap_fails_audit():
    module = _load_module()
    exercise = (
        REPO_ROOT / "docs/backend-rust/route-owner-switch-live-exercise-20260328.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_switch_live_exercise=exercise.replace(
            "approval status** of the\nroute-owner / rollback-owner artifact",
            "The remaining gap is broader rollout polish",
        ),
    )

    assert summary["stop_line"]["route_owner_switch_live_exercise_ready"] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is False


def test_readme_missing_route_owner_readiness_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_route_owner_artifact_readiness_truth.py`",
            "`removed_route_owner_artifact_readiness_truth.py`",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is False


def test_phase5_missing_storage_blocker_decomposition_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "The storage/artifact blocker now points back to executable compatibility,\n  cleanup-authority, media/image, export/restore, and approval-readiness audits\n  instead of a single prose-only handoff summary.",
            "The storage/artifact blocker stays summarized at a high level.",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is False


def test_packet_missing_storage_repaired_context_pending_truth_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_approval_packet=packet.replace(
            "later same-stack repair attempt now records healthy postgres/api recovery for that tmp stack as operational context only",
            "later runtime context exists",
            1,
        ),
    )

    assert summary["stop_line"]["route_owner_packet_ready"] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is False


def test_readme_missing_storage_blocker_decomposition_binding_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "approval-ready with external\n   verdict pending beneath the executable storage/artifact blocker\n   decomposition",
            "approval-ready with external verdict pending",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is False


def test_readme_missing_route_owner_repaired_context_binding_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "same-stack repaired cleanup live\n   boot/repair operational context that still lives only inside that pending\n   row",
            "later runtime context",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is False


def test_readme_missing_route_owner_fresh_refresh_binding_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "fresh healthy-at-probe refresh now",
            "later runtime context now",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is False


def test_readme_missing_pending_signoff_row_binding_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "route-owner / storage sign-off row remains\n   pending-state repo truth",
            "follow-up row remains pending-state repo truth",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is False


def test_verification_missing_approved_signoff_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=_replace_in_section(
            verification,
            "## Route-owner artifact readiness truth audit",
            "does **not** prove approved route-owner / rollback-owner sign-off",
            "does **not** prove approval state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is False


def test_verification_missing_pending_signoff_row_binding_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=_replace_in_section(
            verification,
            "## Route-owner artifact readiness truth audit",
            "route-owner / storage sign-off row remains pending-state repo truth",
            "follow-up row remains pending-state repo truth",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is False


def test_verification_missing_route_owner_repaired_context_binding_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=_replace_in_section(
            verification,
            "## Route-owner artifact readiness truth audit",
            "same-stack repaired cleanup live boot/repair operational context",
            "later runtime context",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is False


def test_verification_missing_pending_signoff_row_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=_replace_in_section(
            verification,
            "## Route-owner artifact readiness truth audit",
            "does **not** prove route-owner / storage sign-off row closure",
            "does **not** prove sign-off progress",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is False


def test_verification_missing_storage_blocker_decomposition_binding_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=_replace_in_section(
            verification,
            "## Route-owner artifact readiness truth audit",
            "approval-ready with external verdict\npending beneath the executable storage/artifact blocker decomposition only",
            "approval-ready with external verdict pending only.",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["route_owner_artifact_readiness_truth_ready"] is False
