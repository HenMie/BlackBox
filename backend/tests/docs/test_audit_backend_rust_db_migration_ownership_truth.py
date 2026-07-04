from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_db_migration_ownership_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_db_migration_ownership_truth",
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
        "adr": (REPO_ROOT / "docs/backend-rust/db-migration-ownership-adr-20260517.md").read_text(),
        "alembic_env": (REPO_ROOT / "backend/alembic/env.py").read_text(),
        "route_owner_manifest": (REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md").read_text(),
        "phase5_blockers": (REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md").read_text(),
        "readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text(),
    }
    payload.update(overrides)
    return module.build_summary(**payload)


def test_repo_db_migration_ownership_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "adr_ready": True,
        "alembic_schema_truth_ready": True,
        "rust_sqlx_usage_mapped": True,
        "repo_truth_index_ready": True,
        "db_migration_ownership_truth_ready": True,
    }
    assert summary["schema_cutover_ready"] is False
    assert "Alembic + Python SQLAlchemy Base.metadata" in summary["migration_authority"]["current_schema_truth"]
    assert "not migration owner" in summary["migration_authority"]["rust_sqlx_role"]
    assert summary["db_migration_ownership_current"] == {
        "db_migration_ownership_current_ready": False,
        "approved_migration_owner_signoff_ready": False,
        "sqlx_drift_check_current_ready": False,
        "db_migration_dependency_chain_ready": False,
        "db_migration_nonclaims_preserved": False,
    }


def _db_migration_ownership_summary(
    *,
    migration_owner_signoff: dict | None = None,
    sqlx_drift_check: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "migration_owner_signoff": migration_owner_signoff
        or {
            "ready": True,
            "approver": "external-db-reviewer",
            "verdict": "approved",
            "evidence_ref": "db-migration/approval.json",
        },
        "sqlx_drift_check": sqlx_drift_check
        or {
            "ready": True,
            "evidence_ref": "db-migration/sqlx-drift-check.json",
        },
        "stop_line": stop_line
        or {
            "migration_owner_adr_approved": True,
            "sqlx_drift_check_ready": True,
            "rollback_compatible_policy_ready": True,
            "route_owner_manifest_db_rows_ready": True,
            "python_rollback_compatibility_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not prove broad public /api cutover.",
            "It does not prove runtime/scheduler handoff.",
            "It does not prove storage/artifact handoff.",
            "It does not prove Python retirement.",
            "It does not allow destructive Rust-only migrations before Python retirement.",
        ],
    }


def test_db_migration_ownership_summary_can_satisfy_ownership_only():
    module = _load_module()
    summary = _summary(
        module,
        db_migration_ownership_summary=_db_migration_ownership_summary(),
    )

    assert summary["db_migration_ownership_current"] == {
        "db_migration_ownership_current_ready": True,
        "approved_migration_owner_signoff_ready": True,
        "sqlx_drift_check_current_ready": True,
        "db_migration_dependency_chain_ready": True,
        "db_migration_nonclaims_preserved": True,
    }
    assert summary["schema_cutover_ready"] is False
    assert summary["stop_line"]["db_migration_ownership_truth_ready"] is True


def test_db_migration_ownership_summary_rejects_missing_approver():
    module = _load_module()
    summary = _summary(
        module,
        db_migration_ownership_summary=_db_migration_ownership_summary(
            migration_owner_signoff={
                "ready": True,
                "approver": "",
                "verdict": "approved",
                "evidence_ref": "db-migration/approval.json",
            },
        ),
    )

    assert summary["db_migration_ownership_current"][
        "approved_migration_owner_signoff_ready"
    ] is False
    assert summary["db_migration_ownership_current"][
        "db_migration_ownership_current_ready"
    ] is False
    assert summary["stop_line"]["db_migration_ownership_truth_ready"] is True


def test_db_migration_ownership_summary_rejects_missing_drift_evidence():
    module = _load_module()
    summary = _summary(
        module,
        db_migration_ownership_summary=_db_migration_ownership_summary(
            sqlx_drift_check={
                "ready": True,
                "evidence_ref": "",
            },
        ),
    )

    assert summary["db_migration_ownership_current"][
        "sqlx_drift_check_current_ready"
    ] is False
    assert summary["db_migration_ownership_current"][
        "db_migration_ownership_current_ready"
    ] is False
    assert summary["stop_line"]["db_migration_ownership_truth_ready"] is True


def test_db_migration_ownership_summary_rejects_missing_rollback_dependency():
    module = _load_module()
    summary = _summary(
        module,
        db_migration_ownership_summary=_db_migration_ownership_summary(
            stop_line={
                "migration_owner_adr_approved": True,
                "sqlx_drift_check_ready": True,
                "rollback_compatible_policy_ready": False,
                "route_owner_manifest_db_rows_ready": True,
                "python_rollback_compatibility_ready": True,
            },
        ),
    )

    assert summary["db_migration_ownership_current"][
        "db_migration_dependency_chain_ready"
    ] is False
    assert summary["db_migration_ownership_current"][
        "db_migration_ownership_current_ready"
    ] is False
    assert summary["stop_line"]["db_migration_ownership_truth_ready"] is True


def test_db_migration_ownership_summary_rejects_downstream_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        db_migration_ownership_summary=_db_migration_ownership_summary(
            non_claims=["DB migration approval proves Python retirement."],
        ),
    )

    assert summary["db_migration_ownership_current"][
        "db_migration_nonclaims_preserved"
    ] is False
    assert summary["db_migration_ownership_current"][
        "db_migration_ownership_current_ready"
    ] is False
    assert summary["stop_line"]["db_migration_ownership_truth_ready"] is True


def test_missing_alembic_base_metadata_binding_fails_audit():
    module = _load_module()
    alembic_env = (REPO_ROOT / "backend/alembic/env.py").read_text()
    summary = _summary(
        module,
        alembic_env=alembic_env.replace("target_metadata = Base.metadata", "target_metadata = None", 1),
    )

    assert summary["stop_line"]["alembic_schema_truth_ready"] is False
    assert summary["stop_line"]["db_migration_ownership_truth_ready"] is False


def test_adr_missing_sqlx_drift_check_fails_audit():
    module = _load_module()
    adr = (REPO_ROOT / "docs/backend-rust/db-migration-ownership-adr-20260517.md").read_text()
    summary = _summary(
        module,
        adr=adr.replace("cargo sqlx prepare --check --workspace", "cargo check --workspace", 1),
    )

    assert summary["stop_line"]["adr_ready"] is False
    assert summary["stop_line"]["db_migration_ownership_truth_ready"] is False


def test_adr_missing_rollback_compatible_policy_fails_audit():
    module = _load_module()
    adr = (REPO_ROOT / "docs/backend-rust/db-migration-ownership-adr-20260517.md").read_text()
    summary = _summary(
        module,
        adr=adr.replace(
            "Destructive Rust-only schema changes are forbidden before Python retirement",
            "Destructive Rust-only schema changes may be allowed before Python retirement",
            1,
        ),
    )

    assert summary["stop_line"]["adr_ready"] is False
    assert summary["stop_line"]["db_migration_ownership_truth_ready"] is False


def test_readme_missing_audit_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        readme=readme.replace(
            "audit_backend_rust_db_migration_ownership_truth.py",
            "removed_db_migration_ownership_truth.py",
            1,
        ),
    )

    assert summary["stop_line"]["repo_truth_index_ready"] is False
    assert summary["stop_line"]["db_migration_ownership_truth_ready"] is False


def test_verification_missing_nonclaim_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "SQLx compile alone is not schema ownership",
            "SQLx compile documents schema ownership",
            1,
        ),
    )

    assert summary["stop_line"]["repo_truth_index_ready"] is False
    assert summary["stop_line"]["db_migration_ownership_truth_ready"] is False


def test_phase5_missing_python_retirement_active_ownership_blocker_fails_audit():
    module = _load_module()
    phase5 = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=phase5.replace(
            "Python retirement is still blocked by active Python ownership in "
            "storage/artifact surfaces plus production-path grep, rollback, "
            "migration-history, and Rust-only production verification gates.",
            "Python retirement can proceed from DB migration truth alone.",
            1,
        ),
    )

    assert summary["stop_line"]["repo_truth_index_ready"] is False
    assert summary["stop_line"]["db_migration_ownership_truth_ready"] is False
