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


def test_phase_b_auth_missing_hybrid_guard_fails_audit():
    module = _load_module()
    auth_doc = (
        REPO_ROOT / "docs/backend-rust/public-auth-gateway-verification.md"
    ).read_text()
    summary = _summary(
        module,
        public_auth_gateway_verification=auth_doc.replace(
            "This checklist verifies only the current auth route-family hybrid.",
            "This checklist verifies the full public API cutover.",
        ),
    )

    assert summary["stop_line"]["phase_b_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_phase_b_auth_missing_auth_retirement_nonclaim_fails_audit():
    module = _load_module()
    auth_doc = (
        REPO_ROOT / "docs/backend-rust/public-auth-gateway-verification.md"
    ).read_text()
    summary = _summary(
        module,
        public_auth_gateway_verification=auth_doc.replace(
            "auth retirement, or ",
            "",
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
            "Python retirement is still blocked by active Python ownership in public route\n  ingress, job runtime, scheduler, and storage/artifact surfaces.",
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
        backend_rust_readme=readme.replace(
            "Phase C read/control-plane internalization landed",
            "vectors-only Phase C landed",
            1,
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
            "storage/artifact blocker decomposition while the repaired storage context\nstays confined to the still-pending route-owner / storage sign-off row and the\ntmp drill helper stays framed as repo-side tmp drill entrypoint materialization",
            "status truth while the tmp drill helper stays framed as repo-side tmp drill entrypoint materialization",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False
