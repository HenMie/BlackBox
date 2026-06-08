from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_storage_compatibility_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_storage_compatibility_truth",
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
        "storage_mixed_drill": (
            REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
        ).read_text(),
        "storage_migration_adr": (
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        "route_owner_approval_packet": (
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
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


def test_repo_storage_compatibility_truth_audit_is_ready():
    module = _load_module()

    summary = module.build_summary(
        storage_mixed_drill=(
            REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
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
        "storage_mixed_drill_ready": True,
        "storage_migration_adr_ready": True,
        "route_owner_approval_packet_ready": True,
        "route_owner_manifest_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "storage_compatibility_truth_ready": True,
    }
    assert "storage mixed old/new artifact compatibility truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert summary["storage_compatibility_current"] == {
        "storage_compatibility_current_ready": False,
        "mixed_artifact_drill_current_ready": False,
        "python_rollback_visibility_current_ready": False,
        "python_cleanup_boundary_current_ready": False,
        "storage_compatibility_dependency_chain_ready": False,
        "storage_compatibility_nonclaims_preserved": False,
    }


def _storage_compatibility_summary(
    *,
    mixed_artifact_drill: dict | None = None,
    python_rollback_visibility: dict | None = None,
    python_cleanup_boundary: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "mixed_artifact_drill": mixed_artifact_drill
        or {
            "ready": True,
            "evidence_ref": "storage/mixed-artifact-drill.json",
        },
        "python_rollback_visibility": python_rollback_visibility
        or {
            "ready": True,
            "evidence_ref": "storage/python-rollback-visibility.json",
        },
        "python_cleanup_boundary": python_cleanup_boundary
        or {
            "ready": True,
            "cleanup_owner": "Python",
            "evidence_ref": "storage/python-cleanup-boundary.json",
        },
        "stop_line": stop_line
        or {
            "storage_mixed_drill_ready": True,
            "storage_migration_adr_ready": True,
            "route_owner_approval_packet_ready": True,
            "storage_compatibility_truth_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove cleanup-handoff proof.",
            "It does not prove broad public /api cutover.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement.",
        ],
    }


def test_storage_compatibility_summary_can_satisfy_compatibility_only():
    module = _load_module()
    summary = _summary(
        module,
        storage_compatibility_summary=_storage_compatibility_summary(),
    )

    assert summary["storage_compatibility_current"] == {
        "storage_compatibility_current_ready": True,
        "mixed_artifact_drill_current_ready": True,
        "python_rollback_visibility_current_ready": True,
        "python_cleanup_boundary_current_ready": True,
        "storage_compatibility_dependency_chain_ready": True,
        "storage_compatibility_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["storage_compatibility_truth_ready"] is True


def test_storage_compatibility_summary_rejects_missing_rollback_visibility():
    module = _load_module()
    summary = _summary(
        module,
        storage_compatibility_summary=_storage_compatibility_summary(
            python_rollback_visibility={
                "ready": True,
                "evidence_ref": "",
            },
        ),
    )

    assert summary["storage_compatibility_current"][
        "python_rollback_visibility_current_ready"
    ] is False
    assert summary["storage_compatibility_current"][
        "storage_compatibility_current_ready"
    ] is False
    assert summary["stop_line"]["storage_compatibility_truth_ready"] is True


def test_storage_compatibility_summary_rejects_non_python_cleanup_owner():
    module = _load_module()
    summary = _summary(
        module,
        storage_compatibility_summary=_storage_compatibility_summary(
            python_cleanup_boundary={
                "ready": True,
                "cleanup_owner": "Rust",
                "evidence_ref": "storage/python-cleanup-boundary.json",
            },
        ),
    )

    assert summary["storage_compatibility_current"][
        "python_cleanup_boundary_current_ready"
    ] is False
    assert summary["storage_compatibility_current"][
        "storage_compatibility_current_ready"
    ] is False
    assert summary["stop_line"]["storage_compatibility_truth_ready"] is True


def test_storage_compatibility_summary_rejects_missing_dependency():
    module = _load_module()
    summary = _summary(
        module,
        storage_compatibility_summary=_storage_compatibility_summary(
            stop_line={
                "storage_mixed_drill_ready": True,
                "storage_migration_adr_ready": True,
                "route_owner_approval_packet_ready": False,
                "storage_compatibility_truth_ready": True,
            },
        ),
    )

    assert summary["storage_compatibility_current"][
        "storage_compatibility_dependency_chain_ready"
    ] is False
    assert summary["storage_compatibility_current"][
        "storage_compatibility_current_ready"
    ] is False
    assert summary["stop_line"]["storage_compatibility_truth_ready"] is True


def test_storage_compatibility_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        storage_compatibility_summary=_storage_compatibility_summary(
            non_claims=["Storage compatibility proves storage handoff."],
        ),
    )

    assert summary["storage_compatibility_current"][
        "storage_compatibility_nonclaims_preserved"
    ] is False
    assert summary["storage_compatibility_current"][
        "storage_compatibility_current_ready"
    ] is False
    assert summary["stop_line"]["storage_compatibility_truth_ready"] is True


def test_storage_drill_missing_python_cleanup_stop_line_fails_audit():
    module = _load_module()
    drill = (
        REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
    ).read_text()

    summary = module.build_summary(
        storage_mixed_drill=drill.replace(
            "Cleanup authority remains singular and Python-owned during the drill.",
            "Cleanup authority may move later during the drill.",
        ),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["storage_mixed_drill_ready"] is False
    assert summary["stop_line"]["storage_compatibility_truth_ready"] is False


def test_storage_adr_missing_cleaner_handoff_block_fails_audit():
    module = _load_module()
    storage_adr = (
        REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
    ).read_text()

    summary = module.build_summary(
        storage_mixed_drill=(
            REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
        ).read_text(),
        storage_migration_adr=storage_adr.replace(
            "handoff blocked until cleaner-handoff proof exists",
            "handoff ready after compatibility proof exists",
        ),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["storage_migration_adr_ready"] is False
    assert summary["stop_line"]["storage_compatibility_truth_ready"] is False


def test_route_owner_packet_missing_pending_storage_signoff_fails_audit():
    module = _load_module()
    packet = (
        REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
    ).read_text()

    summary = module.build_summary(
        storage_mixed_drill=(
            REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        route_owner_approval_packet=packet.replace(
            "keeps the ADR pending until cleaner-handoff proof exists",
            "marks the ADR approved from compatibility drill evidence",
        ),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["route_owner_approval_packet_ready"] is False
    assert summary["stop_line"]["storage_compatibility_truth_ready"] is False


def test_route_owner_manifest_missing_python_storage_owner_boundary_fails_audit():
    module = _load_module()
    manifest = (
        REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
    ).read_text()

    summary = module.build_summary(
        storage_mixed_drill=(
            REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        route_owner_manifest=manifest.replace(
            "storage/artifact ownership remains Python until storage ADR approval",
            "storage ownership is approved",
            1,
        ),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["storage_compatibility_truth_ready"] is False


def test_route_owner_manifest_collapsed_restore_import_row_fails_audit():
    module = _load_module()
    manifest = (
        REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
    ).read_text()

    summary = module.build_summary(
        storage_mixed_drill=(
            REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        route_owner_manifest=manifest.replace(
            "| `/api/v1/data` restore/import writes except trigger (`POST /import`; "
            "restore worker/closeout) | Python | production | Python | Python | "
            "Python | Python | Python |",
            "| `/api/v1/data` restore/import writes (`POST /restore`, `POST /import`) | "
            "Python | production | Python | Python | Python | Python | Python |",
            1,
        ),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["route_owner_manifest_ready"] is False
    assert summary["stop_line"]["storage_compatibility_truth_ready"] is False


def test_phase5_storage_blocker_missing_python_owner_truth_fails_audit():
    module = _load_module()
    phase5 = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()

    summary = _summary(
        module,
        phase5_blockers=phase5.replace(
            "backups, exports, restore side effects, and cleanup authority are still Python-owned",
            "backups, exports, restore side effects, and cleanup authority can move to Rust",
            1,
        ),
    )

    assert summary["checks"]["phase5_blockers"][
        "keeps_storage_blocker_python_owned"
    ] is False
    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["storage_compatibility_truth_ready"] is False


def test_readme_missing_storage_truth_audit_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = module.build_summary(
        storage_mixed_drill=(
            REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_storage_compatibility_truth.py`",
            "`removed_storage_compatibility_truth.py`",
        ),
        verification_evidence=(
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["storage_compatibility_truth_ready"] is False


def test_verification_missing_cleanup_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()

    summary = module.build_summary(
        storage_mixed_drill=(
            REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
        ).read_text(),
        storage_migration_adr=(
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        route_owner_approval_packet=(
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        phase5_blockers=(
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        backend_rust_readme=(REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        verification_evidence=verification.replace(
            "does **not** prove cleanup-handoff / old-cleaner-disablement proof",
            "does **not** prove cleanup state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["storage_compatibility_truth_ready"] is False
