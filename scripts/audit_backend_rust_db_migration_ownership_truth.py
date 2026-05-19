#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
ADR = REPO_ROOT / "docs/backend-rust/db-migration-ownership-adr-20260517.md"
ALEMBIC_ENV = REPO_ROOT / "backend/alembic/env.py"
ALEMBIC_VERSIONS = REPO_ROOT / "backend/alembic/versions"
RUST_ROOT = REPO_ROOT / "rust"
RUST_API_APP = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
RUST_CANDIDATE_WRITE = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
RUST_PUBLIC_API = REPO_ROOT / "rust/crates/api-shell/src/public_api"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE5_BLOCKERS = REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"


def now_utc_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ensure_artifact_dir(path: Path | None) -> Path:
    if path is not None:
        artifact_dir = path if path.is_absolute() else (REPO_ROOT / path)
    else:
        artifact_dir = (
            REPO_ROOT
            / ".omx"
            / "artifacts"
            / f"db-migration-ownership-truth-audit-{now_utc_compact()}"
        )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir.resolve()


def _read(path: Path) -> str:
    return path.read_text()


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _rust_sqlx_sources() -> list[Path]:
    roots = [REPO_ROOT / "rust/crates/api-shell/src", REPO_ROOT / "rust/crates/provider-gateway/src"]
    files: list[Path] = []
    for root in roots:
        files.extend(path for path in root.rglob("*.rs") if "target" not in path.parts)
    return sorted(files)


def _has_committed_sqlx_offline_metadata() -> bool:
    return (RUST_ROOT / ".sqlx").exists() or (RUST_ROOT / "sqlx-data.json").exists()


def audit_alembic_env(content: str) -> dict[str, bool]:
    return {
        "imports_python_base_and_models": _has_all(
            content,
            "from app.db import Base",
            "from app.models import *",
            "target_metadata = Base.metadata",
        ),
        "uses_runtime_database_url": _has_all(
            content,
            "settings = get_settings()",
            "config.set_main_option(\"sqlalchemy.url\", settings.DATABASE_URL)",
        ),
    }


def audit_rust_sqlx_usage() -> dict[str, Any]:
    files = _rust_sqlx_sources()
    sqlx_files = []
    query_files = []
    for path in files:
        content = _read(path)
        if "sqlx" in content or "PgPool" in content or "QueryBuilder" in content:
            sqlx_files.append(str(path.relative_to(REPO_ROOT)))
        if "sqlx::query" in content or "QueryBuilder" in content:
            query_files.append(str(path.relative_to(REPO_ROOT)))
    return {
        "has_rust_sqlx_usage": bool(sqlx_files),
        "has_direct_runtime_queries": bool(query_files),
        "sqlx_file_count": len(sqlx_files),
        "query_file_count": len(query_files),
        "sample_query_files": query_files[:12],
        "committed_sqlx_offline_metadata_present": _has_committed_sqlx_offline_metadata(),
    }


def audit_adr(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_alembic_as_current_schema_truth": _has_all(
            normalized,
            "Alembic + Python SQLAlchemy models remain the authoritative schema migration source",
            "backend/alembic/env.py",
            "target_metadata = Base.metadata",
            "backend/alembic/versions/",
        ),
        "requires_sqlx_drift_checks": _has_all(
            normalized,
            "SQLx drift check required",
            "Acceptable checks are: - `cd rust && cargo sqlx prepare --check --workspace` once SQLx offline metadata is committed",
            "live test database check that applies Alembic migrations first",
        ),
        "requires_rollback_compatible_policy": _has_all(
            normalized,
            "Rollback-compatible migrations only",
            "additive or dual-readable/writable",
            "Destructive Rust-only schema changes are forbidden before Python retirement",
        ),
        "couples_writes_to_route_owner_manifest": _has_all(
            normalized,
            "Route-owner coupling",
            "traffic owner, DB owner, job owner, storage owner, rollback target",
            "nginx_env_knob",
            "audit_command",
            "phase_gate",
            "stop_line",
        ),
        "keeps_nonclaims_explicit": _has_all(
            normalized,
            "Rust schema migration ownership transfer",
            "Broad public `/api` cutover",
            "Runtime/scheduler handoff",
            "Storage/artifact handoff",
            "Python retirement",
            "SQLx compile alone is sufficient schema drift proof",
        ),
    }


def audit_repo_truth_sources(
    *,
    route_owner_manifest: str,
    phase5_blockers: str,
    readme: str,
    verification_evidence: str,
) -> dict[str, bool]:
    manifest = _normalize(route_owner_manifest)
    blockers = _normalize(phase5_blockers)
    readme_norm = _normalize(readme)
    verification_norm = _normalize(verification_evidence)
    return {
        "manifest_default_keeps_db_write_python_without_approval": _has_all(
            manifest,
            "Until a domain is explicitly approved for migration:",
            "- DB write owner = Python",
            "A domain row must not list both Python and Rust as production write owner.",
        ),
        "phase5_keeps_python_retirement_blocked_by_active_python_ownership": _has_all(
            blockers,
            "Broad public `/api` route ownership still lands on Python",
            "Job runtime and scheduler ownership still remain partly Python",
            "Storage / artifact ownership still remains Python",
            "Python retirement is still blocked by active Python ownership",
        ),
        "readme_indexes_db_migration_audit": _has_all(
            readme_norm,
            "db-migration-ownership-adr-20260517.md",
            "audit_backend_rust_db_migration_ownership_truth.py",
            "Alembic/Python model remains schema truth",
        ),
        "verification_indexes_db_migration_audit": _has_all(
            verification_norm,
            "DB / migration ownership truth evidence",
            "audit_backend_rust_db_migration_ownership_truth.py",
            "SQLx compile alone is not schema ownership",
        ),
    }


def build_summary(
    *,
    adr: str,
    alembic_env: str,
    route_owner_manifest: str,
    phase5_blockers: str,
    readme: str,
    verification_evidence: str,
) -> dict[str, Any]:
    alembic_checks = audit_alembic_env(alembic_env)
    rust_sqlx = audit_rust_sqlx_usage()
    adr_checks = audit_adr(adr)
    truth_checks = audit_repo_truth_sources(
        route_owner_manifest=route_owner_manifest,
        phase5_blockers=phase5_blockers,
        readme=readme,
        verification_evidence=verification_evidence,
    )
    schema_cutover_ready = False
    stop_line = {
        "adr_ready": all(adr_checks.values()),
        "alembic_schema_truth_ready": all(alembic_checks.values()),
        "rust_sqlx_usage_mapped": rust_sqlx["has_rust_sqlx_usage"] and rust_sqlx["has_direct_runtime_queries"],
        "repo_truth_index_ready": all(truth_checks.values()),
        "db_migration_ownership_truth_ready": False,
    }
    stop_line["db_migration_ownership_truth_ready"] = (
        stop_line["adr_ready"]
        and stop_line["alembic_schema_truth_ready"]
        and stop_line["rust_sqlx_usage_mapped"]
        and stop_line["repo_truth_index_ready"]
    )
    return {
        "files": {
            "adr": "docs/backend-rust/db-migration-ownership-adr-20260517.md",
            "alembic_env": "backend/alembic/env.py",
            "alembic_versions": "backend/alembic/versions",
            "route_owner_manifest": "docs/backend-rust/route-owner-manifest-v0.md",
            "phase5_blockers": "docs/backend-rust/phase5-decommission-blockers-20260329.md",
            "readme": "docs/backend-rust/README.md",
            "verification_evidence": "docs/backend-rust/verification-evidence.md",
        },
        "checks": {
            "adr": adr_checks,
            "alembic_env": alembic_checks,
            "rust_sqlx": rust_sqlx,
            "repo_truth": truth_checks,
        },
        "schema_cutover_ready": schema_cutover_ready,
        "migration_authority": {
            "current_schema_truth": "Alembic + Python SQLAlchemy Base.metadata",
            "rust_sqlx_role": "runtime query user under route-owner/candidate-write gates, not migration owner",
            "future_cutover_requires": [
                "approved migration-owner ADR",
                "SQLx drift check in CI or live Alembic-applied database gate",
                "rollback-compatible schema policy evidence",
                "route-owner manifest DB-owner rows with audit commands",
                "Python rollback compatibility or Python retirement for affected domains",
            ],
        },
        "stop_line": stop_line,
        "conclusion": (
            "DB/migration ownership truth is explicit: Alembic/Python SQLAlchemy remains the current schema truth, Rust SQLx direct queries are mapped as runtime query usage, and future Rust schema ownership is blocked on drift checks plus rollback-compatible migration-owner approval. This does not prove schema cutover, broad /api cutover, new production write ownership, or Python retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts-dir", type=Path)
    args = parser.parse_args()
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        adr=_read(ADR),
        alembic_env=_read(ALEMBIC_ENV),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        readme=_read(README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
    )
    (artifact_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"[db-migration-ownership-truth] wrote {artifact_dir / 'summary.json'}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["db_migration_ownership_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
