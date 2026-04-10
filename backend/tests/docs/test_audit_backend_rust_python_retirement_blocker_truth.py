from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_python_retirement_blocker_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_python_retirement_blocker_truth",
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
        "broad_public_api_blocker_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_broad_public_api_blocker_truth.py"
        ).read_text(),
        "auth_retirement_blocker_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_auth_retirement_blocker_truth.py"
        ).read_text(),
        "runtime_scheduler_blocker_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py"
        ).read_text(),
        "storage_artifact_blocker_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_storage_artifact_blocker_truth.py"
        ).read_text(),
        "approval_review_blocker_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_approval_review_blocker_truth.py"
        ).read_text(),
        "phase5_completion_readiness_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_phase5_completion_readiness_truth.py"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_python_retirement_blocker_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "phase5_blockers_ready": True,
        "broad_public_api_blocker_audit_ready": True,
        "auth_retirement_blocker_audit_ready": True,
        "runtime_scheduler_blocker_audit_ready": True,
        "storage_artifact_blocker_audit_ready": True,
        "approval_review_blocker_audit_ready": True,
        "phase5_completion_readiness_audit_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "python_retirement_blocker_truth_ready": True,
    }
    assert "python-retirement blocker truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()


def test_phase5_blocker_missing_python_retirement_top_level_statement_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "The Python retirement blocker now also points back to executable",
            "The Python retirement blocker status is handled elsewhere",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is False


def test_broad_public_api_blocker_missing_python_retirement_nonclaim_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_broad_public_api_blocker_truth.py"
    ).read_text()
    summary = _summary(
        module,
        broad_public_api_blocker_audit=audit.replace(
            "does **not** prove Python retirement",
            "does **not** prove later retirement handling",
            1,
        ),
    )

    assert summary["stop_line"]["broad_public_api_blocker_audit_ready"] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is False


def test_auth_retirement_blocker_missing_python_retirement_nonclaim_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_auth_retirement_blocker_truth.py"
    ).read_text()
    summary = _summary(
        module,
        auth_retirement_blocker_audit=audit.replace(
            "Phase 5 decommission, or Python retirement.",
            "Phase 5 decommission, or later retirement handling.",
            1,
        ),
    )

    assert summary["stop_line"]["auth_retirement_blocker_audit_ready"] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is False


def test_phase5_completion_readiness_missing_python_retirement_ready_binding_fails_audit():
    module = _load_module()
    audit = (
        REPO_ROOT / "scripts/audit_backend_rust_phase5_completion_readiness_truth.py"
    ).read_text()
    summary = _summary(
        module,
        phase5_completion_readiness_audit=audit.replace(
            'blocked_by.append("python_retirement_ready")',
            'blocked_by.append("later_retirement_ready")',
            1,
        ),
    )

    assert summary["stop_line"]["phase5_completion_readiness_audit_ready"] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is False


def test_readme_missing_python_retirement_blocker_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_python_retirement_blocker_truth.py`",
            "`removed_python_retirement_blocker_truth.py`",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is False


def test_readme_missing_python_retirement_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "The Python-retirement blocker truth audit is **not** broad public `/api`",
            "The Python-retirement blocker truth audit is **not** route expansion",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is False


def test_verification_missing_python_retirement_blocker_command_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "python3 scripts/audit_backend_rust_python_retirement_blocker_truth.py --artifacts-dir .omx/artifacts/python-retirement-blocker-truth-audit",
            "python3 scripts/removed_python_retirement_blocker_truth.py --artifacts-dir .omx/artifacts/python-retirement-blocker-truth-audit",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is False


def test_verification_missing_completed_python_retirement_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove completed Python retirement",
            "does **not** prove later retirement handling",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["python_retirement_blocker_truth_ready"] is False
