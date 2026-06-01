from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_auth_retirement_blocker_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_auth_retirement_blocker_truth",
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
        "auth_hybrid_truth_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_auth_hybrid_truth.py"
        ).read_text(),
        "auth_review_evidence_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_auth_review_evidence.py"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_auth_retirement_blocker_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "phase5_blockers_ready": True,
        "auth_hybrid_truth_audit_ready": True,
        "auth_review_evidence_audit_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "auth_retirement_blocker_truth_ready": True,
    }
    assert summary["auth_retirement_current"] == {
        "auth_retirement_current_ready": False,
        "auth_route_owner_transfer_ready": False,
        "python_rollback_removed_ready": False,
        "auth_review_signoff_ready": False,
        "auth_retirement_nonclaims_preserved": False,
    }
    assert "auth-retirement blocker truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()


def _auth_retirement_summary(*, rollback=None, non_claims=None):
    return {
        "auth_route_family": {
            "ready": True,
            "evidence_ref": "auth-retirement/route-family-owner-transfer.json",
        },
        "python_rollback_removed": rollback
        if rollback is not None
        else {
            "ready": True,
            "evidence_ref": "auth-retirement/python-rollback-removed.json",
        },
        "auth_review_signoff": {
            "ready": True,
            "evidence_ref": "auth-retirement/review-signoff.json",
        },
        "stop_line": {
            "auth_retirement_ready": True,
            "auth_route_family_owner_transfer_ready": True,
            "auth_python_rollback_removed_ready": True,
            "auth_review_signoff_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove broad public /api cutover.",
            "It does not prove Python retirement.",
        ],
    }


def test_auth_retirement_summary_can_satisfy_current_retirement_only():
    module = _load_module()
    summary = _summary(
        module,
        auth_retirement_summary=_auth_retirement_summary(),
    )

    assert summary["auth_retirement_current"] == {
        "auth_retirement_current_ready": True,
        "auth_route_owner_transfer_ready": True,
        "python_rollback_removed_ready": True,
        "auth_review_signoff_ready": True,
        "auth_retirement_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["auth_retirement_blocker_truth_ready"] is True
    assert "python retirement" in summary["conclusion"].lower()


def test_auth_retirement_summary_rejects_missing_python_rollback_evidence():
    module = _load_module()
    summary = _summary(
        module,
        auth_retirement_summary=_auth_retirement_summary(
            rollback={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["auth_retirement_current"][
        "python_rollback_removed_ready"
    ] is False
    assert summary["auth_retirement_current"][
        "auth_retirement_current_ready"
    ] is False
    assert summary["stop_line"]["auth_retirement_blocker_truth_ready"] is True


def test_auth_retirement_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        auth_retirement_summary=_auth_retirement_summary(
            non_claims=["Auth retirement proves Python retirement."],
        ),
    )

    assert summary["auth_retirement_current"][
        "auth_retirement_nonclaims_preserved"
    ] is False
    assert summary["auth_retirement_current"][
        "auth_retirement_current_ready"
    ] is False
    assert summary["stop_line"]["auth_retirement_blocker_truth_ready"] is True


def test_phase5_blocker_missing_auth_retirement_blocker_reference_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "scripts/audit_backend_rust_auth_retirement_blocker_truth.py",
            "removed_auth_retirement_blocker_truth.py",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["auth_retirement_blocker_truth_ready"] is False


def test_phase5_blocker_missing_auth_retirement_top_level_statement_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "The auth retirement blocker now also points back to executable\n  `scripts/audit_backend_rust_auth_retirement_blocker_truth.py` blocker\n  truth only: it keeps the route-family-specific auth hybrid, Python\n  rollback dependency, reviewer-facing auth packet/blocker evidence, README\n  index, and verification map synchronized as auth retirement blocked by\n  current repo truth rather than drifting into broad public `/api` cutover,\n  live approver sign-off, Phase 5 decommission, or Python retirement.",
            "auth retirement status is handled elsewhere.",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["auth_retirement_blocker_truth_ready"] is False


def test_auth_hybrid_truth_missing_auth_retirement_nonclaim_fails_audit():
    module = _load_module()
    audit = (REPO_ROOT / "scripts/audit_backend_rust_auth_hybrid_truth.py").read_text()
    summary = _summary(
        module,
        auth_hybrid_truth_audit=audit.replace(
            "does **not** prove auth retirement",
            "does **not** prove route retirement",
            1,
        ),
    )

    assert summary["stop_line"]["auth_hybrid_truth_audit_ready"] is False
    assert summary["stop_line"]["auth_retirement_blocker_truth_ready"] is False


def test_auth_review_evidence_missing_auth_retirement_nonclaim_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_auth_review_evidence.py"
    ).read_text()
    summary = _summary(
        module,
        auth_review_evidence_audit=audit.replace(
            "it does **not** prove auth retirement",
            "it does **not** prove route retirement",
            1,
        ),
    )

    assert summary["stop_line"]["auth_review_evidence_audit_ready"] is False
    assert summary["stop_line"]["auth_retirement_blocker_truth_ready"] is False


def test_readme_missing_auth_retirement_blocker_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_auth_retirement_blocker_truth.py`",
            "`removed_auth_retirement_blocker_truth.py`",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["auth_retirement_blocker_truth_ready"] is False


def test_readme_missing_auth_retirement_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "The auth-retirement blocker truth audit is **not** broad public `/api`\n  cutover, **not** auth retirement, **not** live approver sign-off, **not**\n  Phase 5 decommission, and **not** Python retirement.",
            "The auth-retirement blocker truth audit is review-only.",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["auth_retirement_blocker_truth_ready"] is False


def test_verification_missing_auth_retirement_blocker_command_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "python3 scripts/audit_backend_rust_auth_retirement_blocker_truth.py --artifacts-dir .omx/artifacts/auth-retirement-blocker-truth-audit",
            "python3 scripts/removed_auth_retirement_blocker_truth.py --artifacts-dir .omx/artifacts/auth-retirement-blocker-truth-audit",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["auth_retirement_blocker_truth_ready"] is False


def test_verification_missing_phase5_blocker_closure_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "This verification maps auth-retirement blocker truth only:\n\n- it does **not** prove broad public `/api` cutover\n- it does **not** prove auth retirement\n- it does **not** prove live approver sign-off\n- it does **not** prove Phase 5 decommission\n- it does **not** prove Python retirement\n- it does **not** prove Phase 5 blocker closure",
            "This verification maps auth-retirement blocker truth only:\n\n- it does **not** prove broad public `/api` cutover\n- it does **not** prove auth retirement\n- it does **not** prove live approver sign-off\n- it does **not** prove Phase 5 decommission\n- it does **not** prove Python retirement\n- it does **not** prove later blocker handling",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["auth_retirement_blocker_truth_ready"] is False
