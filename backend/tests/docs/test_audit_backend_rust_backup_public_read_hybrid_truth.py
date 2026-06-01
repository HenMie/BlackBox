from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "audit_backend_rust_backup_public_read_hybrid_truth.py"
)


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_backup_public_read_hybrid_truth",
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
        "nginx_conf": (REPO_ROOT / "nginx.conf").read_text(),
        "entrypoint": (REPO_ROOT / "docker-entrypoint.sh").read_text(),
        "manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "public_backup_verification": (
            REPO_ROOT / "docs/backend-rust/public-backup-read-gateway-verification.md"
        ).read_text(),
        "rollback_runbook": (
            REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
        ).read_text(),
        "backup_public_read_smoke": (
            REPO_ROOT / "backend/tests/integration/test_rust_public_backup_read_contract.py"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_backup_public_read_hybrid_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "gateway_backup_public_read_boundary_present": True,
        "entrypoint_backup_public_read_defaults_present": True,
        "manifest_backup_public_read_boundary_present": True,
        "verification_doc_boundary_present": True,
        "runbook_backup_public_read_rollback_present": True,
        "opt_in_smoke_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "backup_public_read_hybrid_truth_audit_ready": True,
    }
    assert "backup public-read hybrid truth sources now agree" in summary["conclusion"].lower()
    assert "not broad public `/api` cutover" in summary["conclusion"].lower()
    assert summary["backup_public_read_current"] == {
        "backup_public_read_current_ready": False,
        "gateway_boundary_ready": False,
        "rollback_target_ready": False,
        "opt_in_smoke_current_ready": False,
        "backup_public_read_dependency_chain_ready": False,
        "backup_public_read_nonclaims_preserved": False,
    }


def _backup_public_read_summary(
    *,
    opt_in_smoke: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "gateway_boundary": {
            "ready": True,
            "evidence_ref": "backup-public-read/gateway-boundary.json",
        },
        "python_rollback_target": {
            "ready": True,
            "evidence_ref": "backup-public-read/python-rollback-target.json",
        },
        "opt_in_smoke": opt_in_smoke
        or {
            "ready": True,
            "evidence_ref": "backup-public-read/opt-in-smoke.json",
        },
        "stop_line": stop_line
        or {
            "backup_public_read_hybrid_truth_ready": True,
            "broad_api_default_unchanged": True,
            "write_download_storage_boundaries_preserved": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove broad public /api cutover.",
            "It does not prove backup/export/restore write ownership handoff.",
            "It does not prove download/file-serving handoff.",
            "It does not prove storage/artifact ownership handoff.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement.",
        ],
    }


def test_backup_public_read_summary_can_satisfy_read_boundary_only():
    module = _load_module()
    summary = _summary(
        module,
        backup_public_read_summary=_backup_public_read_summary(),
    )

    assert summary["backup_public_read_current"] == {
        "backup_public_read_current_ready": True,
        "gateway_boundary_ready": True,
        "rollback_target_ready": True,
        "opt_in_smoke_current_ready": True,
        "backup_public_read_dependency_chain_ready": True,
        "backup_public_read_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["backup_public_read_hybrid_truth_audit_ready"] is True
    assert "download/file-serving handoff" in summary["conclusion"]


def test_backup_public_read_summary_rejects_missing_smoke_evidence():
    module = _load_module()
    summary = _summary(
        module,
        backup_public_read_summary=_backup_public_read_summary(
            opt_in_smoke={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["backup_public_read_current"]["opt_in_smoke_current_ready"] is False
    assert summary["backup_public_read_current"][
        "backup_public_read_current_ready"
    ] is False
    assert summary["stop_line"]["backup_public_read_hybrid_truth_audit_ready"] is True


def test_backup_public_read_summary_rejects_missing_storage_boundary_dependency():
    module = _load_module()
    summary = _summary(
        module,
        backup_public_read_summary=_backup_public_read_summary(
            stop_line={
                "backup_public_read_hybrid_truth_ready": True,
                "broad_api_default_unchanged": True,
                "write_download_storage_boundaries_preserved": False,
            },
        ),
    )

    assert summary["backup_public_read_current"][
        "backup_public_read_dependency_chain_ready"
    ] is False
    assert summary["backup_public_read_current"][
        "backup_public_read_current_ready"
    ] is False
    assert summary["stop_line"]["backup_public_read_hybrid_truth_audit_ready"] is True


def test_backup_public_read_summary_rejects_write_handoff_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        backup_public_read_summary=_backup_public_read_summary(
            non_claims=[
                "Backup public-read evidence proves backup/export/restore write ownership handoff."
            ],
        ),
    )

    assert summary["backup_public_read_current"][
        "backup_public_read_nonclaims_preserved"
    ] is False
    assert summary["backup_public_read_current"][
        "backup_public_read_current_ready"
    ] is False
    assert summary["stop_line"]["backup_public_read_hybrid_truth_audit_ready"] is True


def test_manifest_missing_backup_read_python_rollback_fails_truth_audit():
    module = _load_module()
    manifest = (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text()

    summary = _summary(
        module,
        manifest=manifest.replace(
            "| `/api/v1/data` backup public-read GET family (`/backups`, `/exports`, `/jobs/{job_id}`) | hybrid (gateway default → Rust) | production | hybrid (Rust public-read query handlers; Python router still mounted for rollback) | Python | Python | Python | Python |",
            "| `/api/v1/data` backup public-read GET family (`/backups`, `/exports`, `/jobs/{job_id}`) | hybrid (gateway default → Rust) | production | hybrid (Rust public-read query handlers; Python router still mounted for rollback) | Python | Python | Python | Rust |",
        ),
    )

    assert summary["stop_line"]["manifest_backup_public_read_boundary_present"] is False
    assert summary["stop_line"]["backup_public_read_hybrid_truth_audit_ready"] is False


def test_public_backup_doc_missing_write_handoff_nonclaim_fails_truth_audit():
    module = _load_module()
    doc = (
        REPO_ROOT / "docs/backend-rust/public-backup-read-gateway-verification.md"
    ).read_text()

    summary = _summary(
        module,
        public_backup_verification=doc.replace(
            "It does **not** prove broad public `/api` cutover, backup/export/restore write\nownership handoff, `GET /api/v1/data/export/{job_id}/download`\ndownload/file-serving handoff, storage/artifact ownership handoff, Phase 5\ndecommission, or Python retirement.",
            "It only proves backup state.",
        ),
    )

    assert summary["stop_line"]["verification_doc_boundary_present"] is False
    assert summary["stop_line"]["backup_public_read_hybrid_truth_audit_ready"] is False


def test_runbook_missing_backup_read_route_family_scope_fails_truth_audit():
    module = _load_module()
    runbook = (
        REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
    ).read_text()

    summary = _summary(
        module,
        rollback_runbook=runbook.replace(
            "This rollback is route-family-specific; `POST /api/v1/data/export`,\n   `POST /api/v1/data/restore`, `POST /api/v1/data/import`,\n   `GET /api/v1/data/export/{job_id}/download`, file-serving, and\n   storage/artifact ownership all remain Python-owned, so the exercise is not\n   broad public `/api` cutover, write ownership handoff, or Phase 5 proof.",
            "This rollback is a broad API rollback.",
        ),
    )

    assert summary["stop_line"]["runbook_backup_public_read_rollback_present"] is False
    assert summary["stop_line"]["backup_public_read_hybrid_truth_audit_ready"] is False


def test_smoke_missing_missing_job_404_contract_fails_truth_audit():
    module = _load_module()
    smoke = (
        REPO_ROOT / "backend/tests/integration/test_rust_public_backup_read_contract.py"
    ).read_text()

    summary = _summary(
        module,
        backup_public_read_smoke=smoke.replace(
            'assert body["detail"] == "Async Job not found"',
            'assert body["detail"] == "missing"',
        ),
    )

    assert summary["stop_line"]["opt_in_smoke_ready"] is False
    assert summary["stop_line"]["backup_public_read_hybrid_truth_audit_ready"] is False


def test_readme_missing_backup_public_read_truth_index_fails_truth_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()

    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_backup_public_read_hybrid_truth.py`",
            "`removed_backup_public_read_truth.py`",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["backup_public_read_hybrid_truth_audit_ready"] is False


def test_verification_missing_download_nonclaim_fails_truth_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()

    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove `GET /api/v1/data/export/{job_id}/download` handoff",
            "does **not** prove backup state",
            1,
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["backup_public_read_hybrid_truth_audit_ready"] is False
