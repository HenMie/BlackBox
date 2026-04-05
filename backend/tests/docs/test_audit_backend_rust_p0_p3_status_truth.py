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


def test_repo_p0_p3_status_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "phase_a_ready": True,
        "phase_b_ready": True,
        "gate_b5_ready": True,
        "phase_c_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "p0_p3_status_truth_ready": True,
    }
    assert "p0-p3 repo-side status truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()


def test_phase_a_packet_missing_external_signoff_pending_fails_audit():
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


def test_gate_b5_missing_split_runtime_tag_pair_blocker_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "docs/backend-rust/published-release-image-audit-20260401.md"
    ).read_text()
    summary = _summary(
        module,
        published_release_image_audit=audit.replace(
            "the repo still needs **two released tags from the split-runtime publication workflow era** before a truthful published-tag baseline/rollback pair exists",
            "the repo already has the released split-runtime pair it needs",
        ),
    )

    assert summary["stop_line"]["gate_b5_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_phase_c_missing_vectors_only_stop_line_fails_audit():
    module = _load_module()
    phase_c = (
        REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
    ).read_text()
    summary = _summary(
        module,
        memory_rebuild_phase_c=phase_c.replace(
            "This artifact **does** claim Rust runtime ownership for the **vectors-only** memory rebuild lane.",
            "This artifact claims full memory runtime migration.",
        ),
    )

    assert summary["stop_line"]["phase_c_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_readme_missing_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "The P0-P3 repo-side status truth audit is **not** completed Phase A external sign-off",
            "The P0-P3 repo-side status truth audit is migration progress",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False


def test_verification_missing_python_retirement_nonclaim_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    target = """## P0-P3 repo-side status truth audit

Run
`python3 scripts/audit_backend_rust_p0_p3_status_truth.py --artifacts-dir .omx/artifacts/p0-p3-status-truth-audit`
to confirm `route-owner-approval-packet-20260328.md`,
`public-auth-gateway-verification.md`,
`published-release-image-audit-20260401.md`,
`memory-rebuild-runtime-phase-c-blockers-20260331.md`, and the README execution
addendum still keep the current P0-P3 repo-side status truthful.

This verification maps P0-P3 repo-side status truth only:

- it does **not** prove completed Phase A external sign-off
- it does **not** prove completed Phase B auth retirement
- it does **not** prove Gate B.5 published-tag rollback closure
- it does **not** prove broad public `/api` cutover
- it does **not** prove Python retirement
"""
    replacement = target.replace(
        "- it does **not** prove Python retirement",
        "- it does **not** prove helper movement",
    )
    summary = _summary(
        module,
        verification_evidence=verification.replace(target, replacement),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["p0_p3_status_truth_ready"] is False
