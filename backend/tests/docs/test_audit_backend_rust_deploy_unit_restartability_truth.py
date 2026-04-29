from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_deploy_unit_restartability_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_deploy_unit_restartability_truth",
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
        "deploy_unit_restart_drill": (
            REPO_ROOT / "docs/backend-rust/deploy-unit-restart-drill-20260331.md"
        ).read_text(),
        "deploy_unit_inventory": (
            REPO_ROOT / "docs/backend-rust/deploy-unit-inventory.md"
        ).read_text(),
        "deploy_split_review": (
            REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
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


def test_repo_deploy_unit_restartability_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "deploy_unit_restart_drill_ready": True,
        "deploy_unit_inventory_ready": True,
        "deploy_split_review_ready": True,
        "phase5_blockers_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "deploy_unit_restartability_truth_ready": True,
    }
    assert "deploy-unit restartability truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()


def test_restart_drill_missing_local_distinct_image_boundary_fails_audit():
    module = _load_module()
    content = (
        REPO_ROOT / "docs/backend-rust/deploy-unit-restart-drill-20260331.md"
    ).read_text()
    summary = _summary(
        module,
        deploy_unit_restart_drill=content.replace(
            "it is **not yet** proof across two already-published release tags",
            "it is now proof across two already-published release tags",
        ),
    )

    assert summary["stop_line"]["deploy_unit_restart_drill_ready"] is False
    assert summary["stop_line"]["deploy_unit_restartability_truth_ready"] is False


def test_inventory_missing_rust_memory_rebuild_restart_line_fails_audit():
    module = _load_module()
    inventory = (REPO_ROOT / "docs/backend-rust/deploy-unit-inventory.md").read_text()
    summary = _summary(
        module,
        deploy_unit_inventory=inventory.replace(
            "- `blackbox-rust-memory-rebuild-worker` can be restarted independently\n"
            "  without changing the Python runtime services or gateway\n",
            "",
        ),
    )

    assert summary["stop_line"]["deploy_unit_inventory_ready"] is False
    assert summary["stop_line"]["deploy_unit_restartability_truth_ready"] is False




def test_inventory_missing_artifact_worker_stop_line_fails_audit():
    module = _load_module()
    inventory = (REPO_ROOT / "docs/backend-rust/deploy-unit-inventory.md").read_text()
    summary = _summary(
        module,
        deploy_unit_inventory=inventory.replace(
            "- stop line: this specific drill predates `blackbox-rust-export-worker` and\n"
            "  `blackbox-rust-backup-worker`; a newer published-tag restart drill now covers those artifact-worker services via `v0.2.12` / `v0.2.13`, but this inventory artifact itself still records only the older pre-artifact-worker service-scoped restart set\n",
            "",
        ),
    )

    assert summary["stop_line"]["deploy_unit_inventory_ready"] is False
    assert summary["stop_line"]["deploy_unit_restartability_truth_ready"] is False

def test_deploy_review_missing_published_tag_stop_line_fails_audit():
    module = _load_module()
    review = (REPO_ROOT / "docs/backend-rust/deploy-split-review.md").read_text()
    summary = _summary(
        module,
        deploy_split_review=review.replace(
            "still falls short of a published-tag rollback",
            "now proves published-tag rollback",
        ),
    )

    assert summary["stop_line"]["deploy_split_review_ready"] is False
    assert summary["stop_line"]["deploy_unit_restartability_truth_ready"] is False


def test_readme_missing_restartability_truth_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_deploy_unit_restartability_truth.py`",
            "`removed_restartability_truth.py`",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["deploy_unit_restartability_truth_ready"] is False


def test_phase5_missing_storage_blocker_decomposition_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "The storage/artifact blocker now points back to executable compatibility,\n  cleanup-authority, media/image, export/restore, and approval-readiness audits\n  instead of a single prose-only handoff summary.",
            "The storage/artifact blocker stays summarized at a high level.",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_blockers_ready"] is False
    assert summary["stop_line"]["deploy_unit_restartability_truth_ready"] is False


def test_readme_missing_storage_blocker_decomposition_binding_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "service-scoped restartability\n   beneath the executable storage/artifact blocker decomposition plus local",
            "service-scoped restartability plus local",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["deploy_unit_restartability_truth_ready"] is False


def test_verification_missing_storage_handoff_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove storage/artifact ownership transfer",
            "does **not** prove ownership state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["deploy_unit_restartability_truth_ready"] is False


def test_verification_missing_storage_blocker_decomposition_binding_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "service-scoped runtime-unit restartability\nbeneath the executable storage/artifact blocker decomposition plus local",
            "service-scoped runtime-unit restartability plus local",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["deploy_unit_restartability_truth_ready"] is False
