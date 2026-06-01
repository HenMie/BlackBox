from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_shadow_review_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_shadow_review_truth",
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
        "shadow_policy": (REPO_ROOT / "docs/backend-rust/shadow-mirror-policy.md").read_text(),
        "shadow_packet": (
            REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
        ).read_text(),
        "route_owner_approval_packet": (
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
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


def test_repo_shadow_review_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "shadow_policy_ready": True,
        "shadow_packet_ready": True,
        "route_owner_approval_packet_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "shadow_review_truth_ready": True,
    }
    assert "shadow review readiness truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert summary["shadow_review_current"] == {
        "shadow_review_current_ready": False,
        "approved_shadow_review_signoff_ready": False,
        "accepted_sample_sets_ready": False,
        "shadow_review_dependency_chain_ready": False,
        "shadow_review_nonclaims_preserved": False,
    }


def _shadow_review_current_summary(
    *,
    shadow_review_signoff: dict | None = None,
    accepted_sample_sets: list[str] | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "shadow_review_signoff": shadow_review_signoff
        or {
            "ready": True,
            "approver": "external-reviewer",
            "verdict": "approved",
            "evidence_ref": "shadow-review/approval.json",
        },
        "accepted_sample_sets": accepted_sample_sets
        if accepted_sample_sets is not None
        else [
            "read-only parity capture sample set",
            "shadow replay sample set",
        ],
        "stop_line": stop_line
        or {
            "shadow_policy_read_only_ready": True,
            "shadow_packet_review_ready": True,
            "route_owner_approval_packet_ready": True,
            "phase5_blocker_nonclaims_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove live shadow enablement.",
            "It does not prove broad public /api cutover.",
            "It does not prove storage/artifact handoff.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement.",
        ],
    }


def test_shadow_review_current_summary_can_satisfy_review_only():
    module = _load_module()
    summary = _summary(
        module,
        shadow_review_summary=_shadow_review_current_summary(),
    )

    assert summary["shadow_review_current"] == {
        "shadow_review_current_ready": True,
        "approved_shadow_review_signoff_ready": True,
        "accepted_sample_sets_ready": True,
        "shadow_review_dependency_chain_ready": True,
        "shadow_review_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["shadow_review_truth_ready"] is True


def test_shadow_review_current_summary_rejects_missing_approver():
    module = _load_module()
    summary = _summary(
        module,
        shadow_review_summary=_shadow_review_current_summary(
            shadow_review_signoff={
                "ready": True,
                "approver": "",
                "verdict": "approved",
                "evidence_ref": "shadow-review/approval.json",
            },
        ),
    )

    assert summary["shadow_review_current"][
        "approved_shadow_review_signoff_ready"
    ] is False
    assert summary["shadow_review_current"]["shadow_review_current_ready"] is False
    assert summary["stop_line"]["shadow_review_truth_ready"] is True


def test_shadow_review_current_summary_rejects_empty_sample_set_list():
    module = _load_module()
    summary = _summary(
        module,
        shadow_review_summary=_shadow_review_current_summary(
            accepted_sample_sets=[],
        ),
    )

    assert summary["shadow_review_current"]["accepted_sample_sets_ready"] is False
    assert summary["shadow_review_current"]["shadow_review_current_ready"] is False
    assert summary["stop_line"]["shadow_review_truth_ready"] is True


def test_shadow_review_current_summary_rejects_missing_phase5_dependency():
    module = _load_module()
    summary = _summary(
        module,
        shadow_review_summary=_shadow_review_current_summary(
            stop_line={
                "shadow_policy_read_only_ready": True,
                "shadow_packet_review_ready": True,
                "route_owner_approval_packet_ready": True,
                "phase5_blocker_nonclaims_ready": False,
            },
        ),
    )

    assert summary["shadow_review_current"][
        "shadow_review_dependency_chain_ready"
    ] is False
    assert summary["shadow_review_current"]["shadow_review_current_ready"] is False
    assert summary["stop_line"]["shadow_review_truth_ready"] is True


def test_shadow_review_current_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        shadow_review_summary=_shadow_review_current_summary(
            non_claims=["Shadow review proves live shadow enablement."],
        ),
    )

    assert summary["shadow_review_current"][
        "shadow_review_nonclaims_preserved"
    ] is False
    assert summary["shadow_review_current"]["shadow_review_current_ready"] is False
    assert summary["stop_line"]["shadow_review_truth_ready"] is True


def test_shadow_policy_missing_pending_approver_line_fails_audit():
    module = _load_module()
    content = (REPO_ROOT / "docs/backend-rust/shadow-mirror-policy.md").read_text()
    summary = _summary(
        module,
        shadow_policy=content.replace(
            "- [ ] first live shadow sample set reviewed by approver",
            "- [x] first live shadow sample set reviewed by approver",
        ),
    )

    assert summary["stop_line"]["shadow_policy_ready"] is False
    assert summary["stop_line"]["shadow_review_truth_ready"] is False


def test_shadow_packet_missing_review_ready_stop_line_fails_audit():
    module = _load_module()
    content = (
        REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
    ).read_text()
    summary = _summary(
        module,
        shadow_packet=content.replace(
            "Status: review-ready packet (approver review pending)",
            "Status: reviewed and approved",
        ),
    )

    assert summary["stop_line"]["shadow_packet_ready"] is False
    assert summary["stop_line"]["shadow_review_truth_ready"] is False


def test_readme_missing_shadow_review_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_shadow_review_truth.py`",
            "`removed_shadow_review_truth.py`",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["shadow_review_truth_ready"] is False


def test_readme_missing_external_approver_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "external approver review completion",
            "reviewer completion",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["shadow_review_truth_ready"] is False


def test_readme_missing_phase5_decommission_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "**not** Phase 5 decommission",
            "**not** decommission state",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["shadow_review_truth_ready"] is False


def test_verification_missing_live_shadow_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove live shadow enablement",
            "does **not** prove shadow state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["shadow_review_truth_ready"] is False


def test_verification_missing_broad_public_cutover_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove broad public `/api` cutover",
            "does **not** prove route expansion",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["shadow_review_truth_ready"] is False


def test_verification_missing_python_retirement_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove Python retirement",
            "does **not** prove runtime cleanup",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["shadow_review_truth_ready"] is False


def test_route_owner_packet_missing_pending_review_state_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_approval_packet=packet.replace(
            "Review-ready packet; approver review pending",
            "Reviewed and approved",
        ),
    )

    assert summary["stop_line"]["route_owner_approval_packet_ready"] is False
    assert summary["stop_line"]["shadow_review_truth_ready"] is False


def test_phase5_blockers_missing_shadow_review_gate_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "shadow sample review sign-offs are still unchecked",
            "shadow sample review is already complete",
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["shadow_review_truth_ready"] is False


def test_phase5_blockers_missing_storage_blocker_decomposition_fails_audit():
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
    assert summary["stop_line"]["shadow_review_truth_ready"] is False


def test_readme_missing_storage_blocker_decomposition_binding_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "grounded as review-ready + approver-pending only beneath the executable\n   storage/artifact blocker decomposition rather than drifting into live\n   shadow enablement, storage/artifact ownership handoff, or broader cutover\n   claims.",
            "grounded as review-ready only.",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["shadow_review_truth_ready"] is False


def test_readme_missing_storage_handoff_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    target = """- The shadow review truth audit is **not** live shadow enablement, **not**
  external approver review completion, **not** broad public `/api` cutover,
  **not** storage/artifact ownership handoff, **not** Phase 5 decommission,
  and **not** Python retirement."""
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            target,
            """- The shadow review truth audit is **not** live shadow enablement, **not**
  external approver review completion, **not** broad public `/api` cutover,
  **not** Phase 5 decommission, and **not** Python retirement.""",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["shadow_review_truth_ready"] is False


def test_verification_missing_storage_blocker_decomposition_binding_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "still keep the shadow review lane\ngrounded as review-ready and approver-pending only beneath the executable\nstorage/artifact blocker decomposition.",
            "still keep the shadow review lane grounded as review-ready only.",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["shadow_review_truth_ready"] is False


def test_verification_missing_storage_handoff_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    target = """## Shadow review truth audit

Run
`python3 scripts/audit_backend_rust_shadow_review_truth.py --artifacts-dir .omx/artifacts/shadow-review-truth-audit`
to confirm `shadow-mirror-policy.md`,
`first-live-shadow-sample-set-packet-20260328.md`,
`route-owner-approval-packet-20260328.md`, and
`phase5-decommission-blockers-20260329.md` still keep the shadow review lane
grounded as review-ready and approver-pending only beneath the executable
storage/artifact blocker decomposition.

This verification maps shadow review truth only:

- it does **not** prove live shadow enablement
- it does **not** prove external approver review completion
- it does **not** prove broad public `/api` cutover
- it does **not** prove storage/artifact ownership handoff
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
"""
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            target,
            """## Shadow review truth audit

Run
`python3 scripts/audit_backend_rust_shadow_review_truth.py --artifacts-dir .omx/artifacts/shadow-review-truth-audit`
to confirm `shadow-mirror-policy.md`,
`first-live-shadow-sample-set-packet-20260328.md`,
`route-owner-approval-packet-20260328.md`, and
`phase5-decommission-blockers-20260329.md` still keep the shadow review lane
grounded as review-ready and approver-pending only beneath the executable
storage/artifact blocker decomposition.

This verification maps shadow review truth only:

- it does **not** prove live shadow enablement
- it does **not** prove external approver review completion
- it does **not** prove broad public `/api` cutover
- it does **not** prove Phase 5 decommission
- it does **not** prove Python retirement
""",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["shadow_review_truth_ready"] is False
