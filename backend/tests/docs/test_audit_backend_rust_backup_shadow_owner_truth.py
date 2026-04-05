from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_backup_shadow_owner_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_backup_shadow_owner_truth",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_repo_backup_shadow_owner_truth_audit_is_ready():
    module = _load_module()

    summary = module.build_summary(
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        deploy_split_review=(
            REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
        ).read_text(),
        deploy_unit_inventory=(
            REPO_ROOT / "docs/backend-rust/deploy-unit-inventory.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"] == {
        "route_owner_manifest_ready": True,
        "deploy_split_review_ready": True,
        "deploy_unit_inventory_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "backup_shadow_owner_truth_ready": True,
    }
    assert "backup shadow owner-boundary truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()


def test_manifest_missing_backup_python_owner_truth_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()

    summary = module.build_summary(
        route_owner_manifest=manifest.replace(
            "| `/api/v1/data` backup/export/restore | Python | production | Python | Python | Python | Python | Python |",
            "| `/api/v1/data` backup/export/restore | Rust | production | Rust | Rust | Rust | Rust | Rust |",
        ),
        deploy_split_review=(
            REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
        ).read_text(),
        deploy_unit_inventory=(
            REPO_ROOT / "docs/backend-rust/deploy-unit-inventory.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["backup_shadow_owner_truth_ready"] is False


def test_deploy_review_missing_nonclaim_stop_line_fails_audit():
    module = _load_module()
    deploy_review = (
        REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        deploy_split_review=deploy_review.replace(
            "default public `/api/` upstream still points to Python",
            "default public `/api/` upstream now points to Rust",
        ),
        deploy_unit_inventory=(
            REPO_ROOT / "docs/backend-rust/deploy-unit-inventory.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["deploy_split_review_ready"] is False
    assert summary["stop_line"]["backup_shadow_owner_truth_ready"] is False


def test_readme_missing_backup_shadow_owner_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        deploy_split_review=(
            REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
        ).read_text(),
        deploy_unit_inventory=(
            REPO_ROOT / "docs/backend-rust/deploy-unit-inventory.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_backup_shadow_owner_truth.py`",
            "`removed_backup_shadow_owner_truth.py`",
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["backup_shadow_owner_truth_ready"] is False


def test_phase5_missing_storage_blocker_decomposition_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = module.build_summary(
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        deploy_split_review=(
            REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
        ).read_text(),
        deploy_unit_inventory=(
            REPO_ROOT / "docs/backend-rust/deploy-unit-inventory.md"
        ).read_text(),
        phase5_blockers=blockers.replace(
            "The storage/artifact blocker now points back to executable compatibility,\n  cleanup-authority, media/image, export/restore, and approval-readiness audits\n  instead of a single prose-only handoff summary.",
            "The storage/artifact blocker stays summarized at a high level.",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["backup_shadow_owner_truth_ready"] is False


def test_readme_missing_storage_handoff_or_phase5_nonclaim_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        deploy_split_review=(
            REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
        ).read_text(),
        deploy_unit_inventory=(
            REPO_ROOT / "docs/backend-rust/deploy-unit-inventory.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "The backup shadow owner-boundary truth audit is **not** public",
            "This audit is **not** public",
            1,
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["backup_shadow_owner_truth_ready"] is False


def test_verification_missing_python_retirement_nonclaim_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()

    summary = module.build_summary(
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        deploy_split_review=(
            REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
        ).read_text(),
        deploy_unit_inventory=(
            REPO_ROOT / "docs/backend-rust/deploy-unit-inventory.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "does **not** prove Python retirement",
            "does **not** prove backend completion",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["backup_shadow_owner_truth_ready"] is False


def test_verification_missing_storage_handoff_or_phase5_nonclaim_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    section_start = verification.index("## Backup shadow owner-boundary truth audit")
    section_end = verification.index("\n## ", section_start + 1)
    section = verification[section_start:section_end]
    broken_section = section.replace(
        "- it does **not** prove public `/api/v1/data` owner transfer\n- it does **not** prove storage/artifact ownership handoff\n- it does **not** prove backup/export/restore runtime ownership handoff\n- it does **not** prove Phase 5 decommission\n- it does **not** prove Python retirement\n",
        "- it does **not** prove public `/api/v1/data` owner transfer\n",
        1,
    )

    summary = module.build_summary(
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        deploy_split_review=(
            REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
        ).read_text(),
        deploy_unit_inventory=(
            REPO_ROOT / "docs/backend-rust/deploy-unit-inventory.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(section, broken_section, 1),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["backup_shadow_owner_truth_ready"] is False
