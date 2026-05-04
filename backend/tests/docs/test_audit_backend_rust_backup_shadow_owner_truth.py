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
            "| `/api/v1/data` restore/import writes except trigger (`POST /import`; restore worker/closeout) | Python | production | Python | Python | Python | Python | Python |",
            "| `/api/v1/data` restore/import writes except trigger (`POST /import`; restore worker/closeout) | Rust | production | Rust | Rust | Rust | Rust | Rust |",
            1,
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


def test_manifest_missing_export_trigger_download_split_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()

    summary = module.build_summary(
        route_owner_manifest=manifest.replace(
            "| `/api/v1/data` export trigger + download (`POST /export`, `GET /export/{job_id}/download`) | hybrid (gateway exact-match → Rust) | production | hybrid (Rust public trigger/download handlers; Python router still mounted for rollback) | Rust | Rust | Python | Python |",
            "| `/api/v1/data` export trigger + download (`POST /export`, `GET /export/{job_id}/download`) | hybrid (gateway exact-match → Rust) | production | hybrid (Rust public trigger/download handlers; Python router still mounted for rollback) | Rust | Rust | Rust | Python |",
            1,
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


def test_manifest_missing_backup_storage_exclusion_row_fails_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()

    summary = module.build_summary(
        route_owner_manifest=manifest.replace(
            "| backup/export/restore | storage/artifact ownership remains Python until storage ADR approval |",
            "| backup/export/restore | storage plan exists |",
            1,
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


def test_phase5_missing_helper_materializer_stop_line_fails_audit():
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
            "and `GET /api/v1/data/jobs/{job_id}` family, but backup/export/restore writes, download/file-serving, storage ownership, and rollback target remain Python-owned.",
            "backup state moved broadly.",
            1,
        ),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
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
            "The backup shadow owner-boundary truth audit is **not** storage/artifact",
            "This audit is **not** storage/artifact",
            1,
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["backup_shadow_owner_truth_ready"] is False


def test_readme_missing_storage_decomposition_binding_fails_audit():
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
            "so the backup public-read shadow lane stays grounded as Rust internal\n   control-plane only beneath the executable storage/artifact blocker\n   decomposition rather than drifting into public `/api/v1/data`,\n   storage/artifact, runtime ownership transfer, or Phase 5 decommission\n   claims.",
            "so the backup public-read shadow lane stays grounded as a narrow internal lane.",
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


def test_verification_missing_storage_decomposition_binding_fails_audit():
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
            "still keep the backup public-read shadow lane grounded as Rust internal\ncontrol-plane only beneath the executable storage/artifact blocker\ndecomposition.",
            "still keep the backup public-read shadow lane grounded as Rust internal control-plane only.",
            1,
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
        "- it does **not** prove storage/artifact ownership handoff\n- it does **not** prove backup/export/restore runtime ownership handoff\n- it does **not** prove Phase 5 decommission\n- it does **not** prove Python retirement\n",
        "- it does **not** prove storage/artifact ownership handoff\n",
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
