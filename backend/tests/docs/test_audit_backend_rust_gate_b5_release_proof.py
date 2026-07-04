from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_gate_b5_release_proof.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_gate_b5_release_proof",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_repo_gate_b5_release_proof_audit_is_ready():
    module = _load_module()

    summary = module.build_summary(
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        deploy_split_review=(
            REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
        ).read_text(),
        published_release_audit=(
            REPO_ROOT / "docs/backend-rust/published-release-image-audit-20260401.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
    )

    assert summary["stop_line"] == {
        "readme_ready": True,
        "verification_evidence_ready": True,
        "deploy_split_review_ready": True,
        "published_release_doc_ready": True,
        "phase5_blockers_ready": True,
        "gate_b5_release_proof_ready": True,
    }
    assert "gate b.5 repo-side release-proof evidence is now explicit and executable" in summary[
        "conclusion"
    ].lower()


def test_readme_missing_gate_b5_section_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        backend_rust_readme=readme.replace(
            "## Current Gate B.5 deploy split status",
            "## Removed Gate B.5 deploy split status",
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        deploy_split_review=(
            REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
        ).read_text(),
        published_release_audit=(
            REPO_ROOT / "docs/backend-rust/published-release-image-audit-20260401.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["gate_b5_release_proof_ready"] is False


def test_verification_evidence_missing_python_retirement_stop_line_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()

    summary = module.build_summary(
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "does **not** prove Python retirement",
            "does **not** prove backend completion",
        ),
        deploy_split_review=(
            REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
        ).read_text(),
        published_release_audit=(
            REPO_ROOT / "docs/backend-rust/published-release-image-audit-20260401.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["gate_b5_release_proof_ready"] is False


def test_deploy_split_review_missing_published_tag_stop_line_fails_audit():
    module = _load_module()
    deploy_review = (REPO_ROOT / "docs/backend-rust/deploy-split-review.md").read_text()

    summary = module.build_summary(
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        deploy_split_review=deploy_review.replace(
            "still falls short of a published-tag rollback",
            "already proves published-tag rollback",
        ),
        published_release_audit=(
            REPO_ROOT / "docs/backend-rust/published-release-image-audit-20260401.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
    )

    assert summary["stop_line"]["deploy_split_review_ready"] is False
    assert summary["stop_line"]["gate_b5_release_proof_ready"] is False


def test_published_release_doc_missing_split_runtime_release_pair_stop_line_fails_audit():
    module = _load_module()
    published_release = (
        REPO_ROOT / "docs/backend-rust/published-release-image-audit-20260401.md"
    ).read_text()

    summary = module.build_summary(
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        deploy_split_review=(
            REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
        ).read_text(),
        published_release_audit=published_release.replace(
            "`v0.2.9` → `v0.2.11`",
            "**the required release pair**",
        ),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
    )

    assert summary["stop_line"]["published_release_doc_ready"] is False
    assert summary["stop_line"]["gate_b5_release_proof_ready"] is False


def test_phase5_blockers_reject_old_broad_api_and_runtime_scheduler_blocker_claim():
    module = _load_module()
    phase5_blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        deploy_split_review=(
            REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
        ).read_text(),
        published_release_audit=(
            REPO_ROOT / "docs/backend-rust/published-release-image-audit-20260401.md"
        ).read_text(),
        phase5_blockers=phase5_blockers.replace(
            (
                "broader expansion remains unapproved because storage/artifact "
                "ownership, shipped-path write/stop-writing/real-handoff rollback "
                "proof, and approval/review gates remain open"
            ),
            (
                "broader expansion remains unapproved because broad public route "
                "families, runtime/scheduler ownership, storage/artifact "
                "ownership, shipped-path write/stop-writing/real-handoff rollback "
                "proof, and approval/review gates remain open"
            ),
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["gate_b5_release_proof_ready"] is False
