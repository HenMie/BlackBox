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


def _summary(module, **overrides):
    payload = {
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "deploy_split_review": (
            REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
        ).read_text(),
        "deploy_unit_inventory": (
            REPO_ROOT / "docs/backend-rust/deploy-unit-inventory.md"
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
    assert summary["backup_shadow_owner_current"] == {
        "backup_shadow_owner_current_ready": False,
        "public_read_shadow_boundary_ready": False,
        "deploy_owner_boundary_ready": False,
        "storage_blocker_decomposition_ready": False,
        "backup_shadow_dependency_chain_ready": False,
        "backup_shadow_nonclaims_preserved": False,
    }


def _shadow_summary(
    *,
    public_read_shadow_boundary: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "public_read_shadow_boundary": public_read_shadow_boundary
        or {
            "ready": True,
            "evidence_ref": "backup-shadow/public-read-boundary.json",
        },
        "deploy_owner_boundary": {
            "ready": True,
            "evidence_ref": "backup-shadow/deploy-owner-boundary.json",
        },
        "storage_blocker_decomposition": {
            "ready": True,
            "evidence_ref": "backup-shadow/storage-decomposition.json",
        },
        "stop_line": stop_line
        or {
            "backup_shadow_owner_truth_ready": True,
            "public_route_family_matrix_truth_ready": True,
            "route_owner_manifest_schema_truth_ready": True,
            "storage_artifact_blocker_truth_ready": True,
            "route_owner_job_storage_shadow_review_pending": True,
        },
        "non_claims": non_claims
        or [
            "not public `/api/v1/data` cutover",
            "not storage/artifact ownership handoff",
            "not backup/export/restore runtime ownership handoff",
            "not Phase 5 decommission",
            "not Python retirement",
        ],
    }


def test_shadow_summary_can_satisfy_current_gate_only():
    module = _load_module()
    summary = _summary(module, shadow_summary=_shadow_summary())

    assert summary["backup_shadow_owner_current"] == {
        "backup_shadow_owner_current_ready": True,
        "public_read_shadow_boundary_ready": True,
        "deploy_owner_boundary_ready": True,
        "storage_blocker_decomposition_ready": True,
        "backup_shadow_dependency_chain_ready": True,
        "backup_shadow_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["backup_shadow_owner_truth_ready"] is True


def test_shadow_summary_rejects_missing_public_read_evidence():
    module = _load_module()
    summary = _summary(
        module,
        shadow_summary=_shadow_summary(
            public_read_shadow_boundary={"ready": True, "evidence_ref": ""}
        ),
    )

    assert (
        summary["backup_shadow_owner_current"][
            "public_read_shadow_boundary_ready"
        ]
        is False
    )
    assert (
        summary["backup_shadow_owner_current"][
            "backup_shadow_owner_current_ready"
        ]
        is False
    )
    assert summary["stop_line"]["backup_shadow_owner_truth_ready"] is True


def test_shadow_summary_rejects_missing_storage_dependency():
    module = _load_module()
    summary = _summary(
        module,
        shadow_summary=_shadow_summary(
            stop_line={
                "backup_shadow_owner_truth_ready": True,
                "public_route_family_matrix_truth_ready": True,
                "route_owner_manifest_schema_truth_ready": True,
                "storage_artifact_blocker_truth_ready": False,
                "route_owner_job_storage_shadow_review_pending": True,
            },
        ),
    )

    assert (
        summary["backup_shadow_owner_current"][
            "backup_shadow_dependency_chain_ready"
        ]
        is False
    )
    assert (
        summary["backup_shadow_owner_current"][
            "backup_shadow_owner_current_ready"
        ]
        is False
    )
    assert summary["stop_line"]["backup_shadow_owner_truth_ready"] is True


def test_shadow_summary_rejects_storage_handoff_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        shadow_summary=_shadow_summary(
            non_claims=[
                "Backup shadow lane proves storage/artifact ownership handoff.",
                "not public `/api/v1/data` cutover",
                "not backup/export/restore runtime ownership handoff",
                "not Phase 5 decommission",
                "not Python retirement",
            ],
        ),
    )

    assert (
        summary["backup_shadow_owner_current"][
            "backup_shadow_nonclaims_preserved"
        ]
        is False
    )
    assert (
        summary["backup_shadow_owner_current"][
            "backup_shadow_owner_current_ready"
        ]
        is False
    )
    assert summary["stop_line"]["backup_shadow_owner_truth_ready"] is True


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
