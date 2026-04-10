from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_auth_hybrid_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_auth_hybrid_truth",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _read_repo_overlay(path: Path) -> str:
    candidate = REPO_ROOT / path
    if candidate.exists():
        return candidate.read_text()
    for parent in REPO_ROOT.parents:
        fallback = parent / path
        if fallback.exists():
            return fallback.read_text()
    return candidate.read_text()


def _summary(module, **overrides):
    payload = {
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
        "entrypoint": (REPO_ROOT / "docker-entrypoint.sh").read_text(),
        "manifest": (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text(),
        "public_auth_verification": (
            REPO_ROOT / "docs/backend-rust/public-auth-gateway-verification.md"
        ).read_text(),
        "rollback_runbook": (
            REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
        ).read_text(),
        "auth_compat_gate": (
            REPO_ROOT / "docs/backend-rust/auth-compat-gate-notes.md"
        ).read_text(),
        "auth_owner_boundary_prd": _read_repo_overlay(
            Path(
                ".omx/plans/prd-backend-rust-auth-session-compatibility-owner-boundary-re-evaluation.md"
            )
        ),
        "auth_owner_boundary_test_spec": _read_repo_overlay(
            Path(
                ".omx/plans/test-spec-backend-rust-auth-session-compatibility-owner-boundary-re-evaluation.md"
            )
        ),
        "auth_guardrails_prd": _read_repo_overlay(
            Path(
                ".omx/plans/prd-backend-rust-auth-session-contract-only-parity-guardrails.md"
            )
        ),
        "auth_guardrails_test_spec": _read_repo_overlay(
            Path(
                ".omx/plans/test-spec-backend-rust-auth-session-contract-only-parity-guardrails.md"
            )
        ),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_auth_hybrid_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "gateway_auth_boundary_present": True,
        "entrypoint_auth_defaults_present": True,
        "manifest_auth_boundary_present": True,
        "verification_doc_boundary_present": True,
        "runbook_auth_rollback_present": True,
        "auth_compat_boundary_present": True,
        "auth_plan_reconciliation_present": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "auth_hybrid_truth_audit_ready": True,
    }
    assert "broader public `/api/` stays on `DEFAULT_API_UPSTREAM`" in summary["conclusion"]
    assert "not broad public `/api` cutover, auth retirement, live approver sign-off, phase 5 decommission, or python retirement" in summary[
        "conclusion"
    ].lower()


def test_manifest_drift_to_old_auth_location_fails_truth_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()

    summary = _summary(
        module,
        manifest=manifest.replace(
            "location ^~ /api/v1/auth/",
            "location /api/v1/auth/",
        ),
    )

    assert summary["stop_line"]["manifest_auth_boundary_present"] is False
    assert summary["stop_line"]["auth_hybrid_truth_audit_ready"] is False
    assert "manifest_auth_boundary_present" in summary["conclusion"]


def test_manifest_auth_rollback_target_drift_fails_truth_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()

    summary = _summary(
        module,
        manifest=manifest.replace(
            "| `/api/v1/auth` auth/session | hybrid (gateway default → Rust) | production | hybrid (Rust public handlers; Python router still mounted) | Python | n/a | Python | Python |",
            "| `/api/v1/auth` auth/session | hybrid (gateway default → Rust) | production | hybrid (Rust public handlers; Python router still mounted) | Python | n/a | Python | Rust |",
        ),
    )

    assert summary["stop_line"]["manifest_auth_boundary_present"] is False
    assert summary["stop_line"]["auth_hybrid_truth_audit_ready"] is False
    assert "manifest_auth_boundary_present" in summary["conclusion"]


def test_public_auth_doc_missing_default_public_api_guard_fails_truth_audit():
    module = _load_module()
    verification_doc = (
        REPO_ROOT / "docs/backend-rust/public-auth-gateway-verification.md"
    ).read_text()

    summary = _summary(
        module,
        public_auth_verification=verification_doc.replace(
            "`DEFAULT_API_UPSTREAM`",
            "`REMOVED_DEFAULT_API_UPSTREAM`",
        ),
    )

    assert summary["stop_line"]["verification_doc_boundary_present"] is False
    assert summary["stop_line"]["auth_hybrid_truth_audit_ready"] is False
    assert "verification_doc_boundary_present" in summary["conclusion"]


def test_entrypoint_drift_breaks_truth_audit():
    module = _load_module()
    entrypoint = (REPO_ROOT / "docker-entrypoint.sh").read_text()

    summary = _summary(
        module,
        entrypoint=entrypoint.replace(
            'export AUTH_API_UPSTREAM="${AUTH_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export AUTH_API_UPSTREAM="${AUTH_API_UPSTREAM:-$DEFAULT_API_UPSTREAM}"',
        ),
    )

    assert summary["stop_line"]["entrypoint_auth_defaults_present"] is False
    assert summary["stop_line"]["auth_hybrid_truth_audit_ready"] is False
    assert "entrypoint_auth_defaults_present" in summary["conclusion"]


def test_readme_missing_auth_hybrid_truth_audit_index_fails_truth_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_auth_hybrid_truth.py`",
            "`removed_auth_hybrid_truth.py`",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["auth_hybrid_truth_audit_ready"] is False


def test_guardrails_prd_reverting_to_python_only_stop_line_fails_truth_audit():
    module = _load_module()
    guardrails_prd = _read_repo_overlay(
        Path(
            ".omx/plans/prd-backend-rust-auth-session-contract-only-parity-guardrails.md"
        )
    )
    summary = _summary(
        module,
        auth_guardrails_prd=guardrails_prd.replace(
            "gateway default → Rust 的 hybrid route-family，同时 Python 仍保留 rollback\n  target 角色。",
            "/api/v1/auth 仍需显式 Python-owned stop line。",
            1,
        ),
    )

    assert summary["stop_line"]["auth_plan_reconciliation_present"] is False
    assert summary["stop_line"]["auth_hybrid_truth_audit_ready"] is False


def test_historical_auth_owner_boundary_prd_missing_superseded_marker_fails_truth_audit():
    module = _load_module()
    owner_prd = _read_repo_overlay(
        Path(
            ".omx/plans/prd-backend-rust-auth-session-compatibility-owner-boundary-re-evaluation.md"
        )
    )
    summary = _summary(
        module,
        auth_owner_boundary_prd=owner_prd.replace(
            "## Historical Resolution (superseded)",
            "## Historical Resolution",
            1,
        ),
    )

    assert summary["stop_line"]["auth_plan_reconciliation_present"] is False
    assert summary["stop_line"]["auth_hybrid_truth_audit_ready"] is False


def test_readme_missing_live_approver_nonclaim_fails_truth_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "live approver sign-off",
            "reviewer completion",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["auth_hybrid_truth_audit_ready"] is False


def test_verification_missing_broad_public_cutover_nonclaim_fails_truth_audit():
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
    assert summary["stop_line"]["auth_hybrid_truth_audit_ready"] is False


def test_verification_missing_phase5_decommission_nonclaim_fails_truth_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove Phase 5 decommission",
            "does **not** prove later-stage state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["auth_hybrid_truth_audit_ready"] is False


def test_readme_missing_auth_retirement_nonclaim_fails_truth_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "The auth hybrid truth audit is **not** broad public `/api` cutover, **not**\n"
            "  auth retirement, **not** live approver sign-off, **not** Phase 5\n"
            "  decommission, and **not** Python retirement.",
            "The auth hybrid truth audit is **not** broad public `/api` cutover, **not**\n"
            "  live approver sign-off, **not** Phase 5 decommission, and **not** Python retirement.",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["auth_hybrid_truth_audit_ready"] is False


def test_verification_missing_auth_retirement_nonclaim_fails_truth_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove auth retirement\n",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["auth_hybrid_truth_audit_ready"] is False


def test_public_auth_doc_missing_auth_retirement_nonclaim_fails_truth_audit():
    module = _load_module()
    verification_doc = (
        REPO_ROOT / "docs/backend-rust/public-auth-gateway-verification.md"
    ).read_text()

    summary = _summary(
        module,
        public_auth_verification=verification_doc.replace(
            "auth retirement, or ",
            "",
            1,
        ),
    )

    assert summary["stop_line"]["verification_doc_boundary_present"] is False
    assert summary["stop_line"]["auth_hybrid_truth_audit_ready"] is False
