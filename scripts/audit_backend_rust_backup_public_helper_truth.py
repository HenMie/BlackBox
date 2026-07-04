#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKUP_ROUTER = REPO_ROOT / "backend/app/routers/backup.py"
BACKUP_ROUTER_TEST = REPO_ROOT / "backend/tests/api/test_backup_router.py"
RUST_CANDIDATE_WRITE = REPO_ROOT / "backend/app/services/rust_candidate_write.py"
RUST_API_APP = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
BACKUP_PUBLIC_HELPER_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/backup-public-helper-current/summary.json"
)
RUST_CONTRACT_FILES = {
    "export_start": REPO_ROOT / "rust/crates/api-shell/src/async_job_export_start.rs",
    "restore_start": REPO_ROOT / "rust/crates/api-shell/src/async_job_restore_start.rs",
    "import_success": REPO_ROOT / "rust/crates/api-shell/src/async_job_import_success.rs",
    "export_download_not_ready": (
        REPO_ROOT / "rust/crates/api-shell/src/async_job_export_download_not_ready.rs"
    ),
    "export_download_missing_file": (
        REPO_ROOT / "rust/crates/api-shell/src/async_job_export_download_missing_file.rs"
    ),
    "import_error": REPO_ROOT / "rust/crates/api-shell/src/async_job_import_error.rs",
    "restore_error": REPO_ROOT / "rust/crates/api-shell/src/async_job_restore_error.rs",
}
RUST_PUBLIC_BACKUP_API = REPO_ROOT / "rust/crates/api-shell/src/public_api/backup.rs"
RUST_PUBLIC_API_MOD = REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"


def now_utc_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ensure_artifact_dir(path: Path | None) -> Path:
    if path is not None:
        artifact_dir = path if path.is_absolute() else (REPO_ROOT / path)
        artifact_dir = artifact_dir.resolve()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        return artifact_dir
    artifact_dir = (
        REPO_ROOT
        / ".omx"
        / "artifacts"
        / f"backend-rust-backup-public-helper-truth-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _read(path: Path) -> str:
    return path.read_text()


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        return None
    return payload


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    start = lines.index(heading) + 1
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def _table_rows(markdown: str, heading: str) -> list[dict[str, str]]:
    lines = markdown.splitlines()
    start = lines.index(heading)
    table_start = start + 1
    while table_start < len(lines) and not lines[table_start].startswith("|"):
        table_start += 1
    headers = [cell.strip() for cell in lines[table_start].split("|")[1:-1]]
    rows: list[dict[str, str]] = []
    for line in lines[table_start + 2 :]:
        if not line.startswith("|"):
            break
        values = [cell.strip() for cell in line.split("|")[1:-1]]
        rows.append(dict(zip(headers, values, strict=True)))
    return rows


def _find_domain_row(content: str, fragment: str) -> dict[str, str] | None:
    return next(
        (
            row
            for row in _table_rows(content, "## Domain manifest v0")
            if fragment in row["Route prefix / domain"]
        ),
        None,
    )


def audit_backup_router(content: str, tests: str) -> dict[str, bool]:
    normalized = _normalize(content)
    normalized_tests = _normalize(tests)
    return {
        "router_keeps_exact_start_materializers_beneath_python_public_routes": _has_all(
            normalized,
            "async def _materialize_export_start_public_response(",
            "await materialize_candidate_export_start_response(job_id=str(job_id))",
            "\"message\": \"Export job started. Check status with GET /api/v1/data/jobs/{job_id}.\"",
            "Rust export start materialize response validation failed",
            "async def _materialize_restore_start_public_response(",
            "await materialize_candidate_restore_start_response(job_id=str(job_id))",
            "\"message\": \"Restore job started. Your data will be read-only during restore.\"",
            "Rust restore start materialize response validation failed",
        ),
        "router_keeps_exact_success_and_error_materializers_beneath_python_public_routes": _has_all(
            normalized,
            "async def _materialize_import_success_public_response(",
            "await materialize_candidate_import_success_response(",
            "\"status\": \"completed\"",
            "Rust import success materialize response validation failed",
            "async def _materialize_export_download_not_ready_public_detail(",
            "await materialize_candidate_export_download_not_ready_detail(status=status_value)",
            "Rust export download not-ready response validation failed",
            "async def _materialize_export_download_missing_file_public_detail(",
            "await materialize_candidate_export_download_missing_file_detail()",
            "Rust export download missing-file response validation failed",
            "async def _materialize_import_invalid_archive_public_detail(",
            "await materialize_candidate_import_invalid_archive_detail()",
            "\"File must be a .tar.gz archive\"",
            "async def _materialize_import_archive_too_large_public_detail(",
            "await materialize_candidate_import_archive_too_large_detail()",
            "Archive too large (max 500MB)",
            "async def _materialize_restore_backup_not_found_public_detail(",
            "await materialize_candidate_restore_backup_not_found_detail()",
            "\"Backup not found\"",
        ),
        "router_validates_candidate_start_response_identity_before_materializing": _has_all(
            normalized,
            "def _validate_candidate_start_keys(",
            "set(payload.keys()) != expected_keys",
            "def _candidate_start_string(",
            "not isinstance(value, str)",
            "def _parse_candidate_start_job_id(",
            "if job_id.int == 0:",
            "async def _validate_candidate_start_job_identity(",
            "select(AsyncJob).where(AsyncJob.id == job_id)",
            "job.user_id != user_id",
            "job.job_type != expected_job_type",
            "job.status != JobStatus.PENDING",
            "job.payload != expected_payload",
            "def _validate_candidate_backup_start_payload(",
            'expected_keys={"job_id", "status", "target_date"}',
            "_candidate_start_string(payload, \"status\"",
            "rust_target_date = _candidate_start_string(",
            "job_id = _validate_candidate_backup_start_payload(",
            "expected_job_type=JobType.BACKUP",
            "expected_payload={\"target_date\": target_date}",
            "def _validate_candidate_export_start_payload(",
            'expected_keys={"job_id", "status", "message"}',
            "expected_message=\"Export job started. Check status with GET /api/v1/data/jobs/{job_id}.\"",
            "job_id = _validate_candidate_export_start_payload(rust_payload)",
            "expected_job_type=JobType.EXPORT",
            "expected_payload=None",
            "def _validate_candidate_restore_start_payload(",
            "expected_message=\"Restore job started. Your data will be read-only during restore.\"",
            "job_id = _validate_candidate_restore_start_payload(rust_payload)",
            "expected_job_type=JobType.RESTORE",
            "expected_payload={\"filename\": body.filename}",
        )
        and _has_all(
            normalized_tests,
            "test_trigger_backup_candidate_write_rejects_invalid_persisted_start_job_identity",
            "test_trigger_export_candidate_write_rejects_invalid_persisted_start_job_identity",
            "test_trigger_restore_success_candidate_write_rejects_invalid_persisted_start_job_identity",
            "test_candidate_start_payload_rejects_non_string_fields",
            '"missing_job"',
            '"wrong_user"',
            '"wrong_status"',
            '"payload_mismatch"',
            "materialize_mock.assert_not_awaited()",
            "mock_backup_task.kiq.assert_not_awaited()",
            "mock_export_task.kiq.assert_not_awaited()",
            "mock_task.kiq.assert_not_awaited()",
        )
        and normalized.count('expected_keys={"job_id", "status", "message"}') >= 2,
        "router_keeps_helpers_out_of_owner_flip_claims": _has_all(
            normalized,
            "@router.post(\"/export\", response_model=ExportResponse)",
            "@router.post(\"/restore\", response_model=RestoreResponse)",
            "@router.post(\"/import\", response_model=ImportResponse)",
            "async def _materialize_export_download_not_ready_public_detail(",
            "async def _materialize_export_download_missing_file_public_detail(",
            "if rust_candidate_write_enabled():",
            "rust_payload = await create_candidate_export_start(user_id=user.id)",
            "return await _materialize_export_start_public_response(job_id)",
            "return await _materialize_restore_start_public_response(job_id)",
            "return await _materialize_import_success_public_response(",
        ),
    }


def audit_rust_candidate_write(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "rust_client_exposes_backup_public_helper_materializers": _has_all(
            normalized,
            "\"/_internal/backup/export-start/materialize\"",
            "\"/_internal/backup/restore-start/materialize\"",
            "\"/_internal/backup/import-success/materialize\"",
            "\"/_internal/backup/export-download/not-ready/materialize\"",
            "\"/_internal/backup/export-download/missing-file/materialize\"",
            "\"/_internal/backup/import-error/invalid-archive/materialize\"",
            "\"/_internal/backup/import-error/archive-too-large/materialize\"",
            "\"/_internal/backup/restore-error/backup-not-found/materialize\"",
        ),
    }


def audit_rust_api_app(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "rust_api_app_registers_backup_public_helper_materializers": _has_all(
            normalized,
            "\"/_internal/backup/export-start/materialize\"",
            "post(export_start_materialize)",
            "\"/_internal/backup/restore-start/materialize\"",
            "post(restore_start_materialize)",
            "\"/_internal/backup/import-success/materialize\"",
            "post(import_success_materialize)",
            "\"/_internal/backup/import-error/invalid-archive/materialize\"",
            "post(import_invalid_archive_materialize)",
            "\"/_internal/backup/import-error/archive-too-large/materialize\"",
            "post(import_archive_too_large_materialize)",
            "\"/_internal/backup/export-download/not-ready/materialize\"",
            "post(export_download_not_ready_materialize)",
            "\"/_internal/backup/export-download/missing-file/materialize\"",
            "post(export_download_missing_file_materialize)",
            "\"/_internal/backup/restore-error/backup-not-found/materialize\"",
            "post(restore_backup_not_found_materialize)",
        ),
    }


def audit_rust_contracts(contract_texts: dict[str, str]) -> dict[str, bool]:
    normalized = {name: _normalize(text) for name, text in contract_texts.items()}
    return {
        "rust_contract_catalogs_cover_backup_public_helper_family": _has_all(
            normalized["export_start"],
            "pub fn export_start_contracts()",
            "pub fn materialize_export_start_response(",
        )
        and _has_all(
            normalized["restore_start"],
            "pub fn restore_start_contracts()",
            "pub fn materialize_restore_start_response(",
        )
        and _has_all(
            normalized["import_success"],
            "pub fn import_success_contracts()",
            "pub fn materialize_import_success_response(",
        )
        and _has_all(
            normalized["export_download_not_ready"],
            "pub fn export_download_not_ready_contracts()",
            "pub fn materialize_export_download_not_ready_detail(",
        )
        and _has_all(
            normalized["export_download_missing_file"],
            "pub fn export_download_missing_file_contracts()",
            "pub fn materialize_export_download_missing_file_detail()",
        )
        and _has_all(
            normalized["import_error"],
            "pub fn import_error_contracts()",
            "pub fn materialize_import_invalid_archive_detail()",
            "pub fn materialize_import_archive_too_large_detail()",
        )
        and _has_all(
            normalized["restore_error"],
            "pub fn restore_error_contracts()",
            "pub fn materialize_restore_backup_not_found_detail()",
        ),
    }


def audit_rust_public_api(backup_api: str, public_api_mod: str) -> dict[str, bool]:
    backup_api_normalized = _normalize(backup_api)
    public_api_mod_normalized = _normalize(public_api_mod)
    return {
        "rust_public_api_registers_unrouted_backup_read_handlers": _has_all(
            backup_api_normalized,
            "pub async fn get_backup_list(",
            "pub async fn get_export_history(",
            "pub async fn get_job_status(",
            "materialize_backup_list_response(&backups)",
            "materialize_export_history_response(&exports)",
            "materialize_async_job_backup_status(&job)",
            "backup job status lookup service is not configured",
        )
        and _has_all(
            public_api_mod_normalized,
            "pub mod backup;",
            ".route(\"/api/v1/data/backups\", get(backup::get_backup_list))",
            ".route(\"/api/v1/data/exports\", get(backup::get_export_history))",
            ".route(\"/api/v1/data/jobs/{job_id}\", get(backup::get_job_status))",
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    public_read_row = _find_domain_row(
        content, "backup public-read/download/status GET family"
    )
    export_trigger_download_row = _find_domain_row(
        content, "export trigger + download"
    )
    backup_trigger_row = _find_domain_row(content, "backup trigger (`POST /backup`)")
    restore_trigger_row = _find_domain_row(content, "restore trigger (`POST /restore`)")
    import_trigger_row = _find_domain_row(content, "import trigger (`POST /import`)")
    restore_import_residual_row = _find_domain_row(
        content, "restore/import runtime closeout residuals"
    )
    if (
        public_read_row is None
        or export_trigger_download_row is None
        or backup_trigger_row is None
        or restore_trigger_row is None
        or import_trigger_row is None
        or restore_import_residual_row is None
    ):
        return {"route_owner_manifest_keeps_backup_owner_split_truthful": False}

    return {
        "route_owner_manifest_keeps_backup_owner_split_truthful": (
            public_read_row["Traffic owner"]
            == "Rust-owned route-family (backup public-read/download/status GETs → Rust; no mounted Python /api/v1/data public ingress rollback target)"
            and public_read_row["DB write owner"]
            == "n/a for read/download/status GETs; POST backup/export/restore/import writes remain outside this row"
            and public_read_row["Job emitter owner"]
            == "Rust for exact public /api/v1/data backup/export/restore/import ingress rows; Python residual runtime/services remain below the public ingress boundary"
            and public_read_row["Scheduler owner"]
            == "Python for scheduler/runtime ownership outside this read/download/status row"
            and public_read_row["Storage / artifact owner"] == "Python"
            and public_read_row["Rollback target"] == "n/a"
            and export_trigger_download_row["Traffic owner"]
            == "Rust-owned route-family (exact POST /export and download GET -> Rust; no mounted Python export public ingress rollback target)"
            and export_trigger_download_row["DB write owner"]
            == "Rust AsyncJob/export closeout for narrow runtime lane; Python export route is compatibility/reference only and not mounted; Python storage/archive residuals remain below ingress"
            and export_trigger_download_row["Job emitter owner"]
            == "Rust for export job emission"
            and export_trigger_download_row["Scheduler owner"]
            == "Rust worker lane only; no broad scheduler handoff"
            and export_trigger_download_row["Storage / artifact owner"] == "Python"
            and "No mounted Python POST /api/v1/data/export or export download rollback target"
            in export_trigger_download_row["Rollback target"]
            and backup_trigger_row["Traffic owner"]
            == "Rust-owned route-family (exact backup trigger exception -> Rust; no mounted Python backup public ingress rollback target)"
            and backup_trigger_row["Storage / artifact owner"] == "Python"
            and "No mounted Python POST /api/v1/data/backup rollback target"
            in backup_trigger_row["Rollback target"]
            and restore_trigger_row["Traffic owner"]
            == "Rust-owned route-family (exact restore trigger exception -> Rust; no mounted Python restore public ingress rollback target)"
            and restore_trigger_row["Job emitter owner"] == "Rust emits Python restore_user_task"
            and restore_trigger_row["Scheduler owner"] == "Python"
            and restore_trigger_row["Storage / artifact owner"] == "Python"
            and "No mounted Python POST /api/v1/data/restore rollback target"
            in restore_trigger_row["Rollback target"]
            and import_trigger_row["Traffic owner"]
            == "Rust-owned route-family (exact import trigger exception -> Rust; no mounted Python import public ingress rollback target)"
            and import_trigger_row["Storage / artifact owner"]
            == "Python for broad backup/export/restore artifacts and cleanup authority; Rust owns only the exact import upload temp archive consumption/staging side effects for this route"
            and "No mounted Python POST /api/v1/data/import rollback target"
            in import_trigger_row["Rollback target"]
            and restore_import_residual_row["Traffic owner"]
            == "Python for restore/import runtime closeout residuals below public ingress; public /api/v1/data ingress routes are Rust-owned exact exceptions"
            and restore_import_residual_row["DB write owner"]
            == "Python for restore runtime/status closeout residuals outside exact Rust public import replacement path"
            and restore_import_residual_row["Job emitter owner"]
            == "Python for restore worker/runtime residuals below exact Rust backup/export/restore/import public ingress exceptions"
            and restore_import_residual_row["Scheduler owner"] == "Python"
            and restore_import_residual_row["Storage / artifact owner"] == "Python"
            and "No mounted Python public /api/v1/data ingress rollback target"
            in restore_import_residual_row["Rollback target"]
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    truthful_statement = _normalize(_section(content, "## Truthful current statement"))
    return {
        "phase5_indexes_backup_public_helper_truth_audit": _has_all(
            normalized,
            "scripts/audit_backend_rust_backup_public_helper_truth.py",
        ),
        "phase5_keeps_backup_public_helper_truth_narrow": _has_all(
            truthful_statement,
            "Rust now serves the public `/api/v1/data` backup/export/restore/import/read ingress routes (`/backups`, `/exports`, `/export/{job_id}/download`, `/jobs/{job_id}`, `/backup`, `/export`, `/restore`, and `/import`) through exact gateway-scoped Rust routing with no mounted Python `/api/v1/data` public ingress rollback target",
            "Restore/import runtime closeout beyond exact trigger routes, scheduler/runtime, storage/artifact safety, and broad `/api` ownership stay below that public ingress boundary and remain separate nonclaims",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    current_status = _normalize(_section(content, "## Current backup public-read route-family status"))
    return {
        "indexes_backup_public_helper_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_backup_public_helper_truth.py`",
            "`backend/app/routers/backup.py`",
            "`backend/app/services/rust_candidate_write.py`",
            "`rust/crates/api-shell/src/app.rs`",
            "`rust/crates/api-shell/src/async_job_export_start.rs`",
            "`rust/crates/api-shell/src/async_job_restore_start.rs`",
            "`rust/crates/api-shell/src/async_job_import_success.rs`",
            "`phase5-decommission-blockers-20260329.md`",
        ),
        "keeps_backup_public_helper_nonclaims_explicit": _has_all(
            current_status,
            "The backup public-helper truth audit is **not** public `/api/v1/data` write-route ownership handoff",
            "The backup public-helper truth audit is **not** backup/export/restore write ownership handoff",
            "**not** backup/export/restore runtime ownership handoff",
            "**not** export file-serving or archive/storage ownership handoff",
            "**not** restore/import executor handoff",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        )
        and _has_all(
            normalized,
            "Rust now serves the narrow backup public-read GET family through the gateway",
            "while the helper materializers keep POST/download error and success semantics grounded without implying write/runtime/file-serving/storage handoff",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Backup public-helper truth audit")
    normalized = _normalize(section)
    return {
        "indexes_backup_public_helper_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_backup_public_helper_truth.py --artifacts-dir .omx/artifacts/backup-public-helper-truth-audit",
            "backend/app/routers/backup.py",
            "backend/app/services/rust_candidate_write.py",
            "rust/crates/api-shell/src/app.rs",
            "rust/crates/api-shell/src/public_api/backup.rs",
            "rust/crates/api-shell/src/public_api/mod.rs",
            "route-owner-manifest-v0.md",
            "phase5-decommission-blockers-20260329.md",
        ),
        "keeps_backup_public_helper_stop_line_truthful": _has_all(
            section,
            "does **not** prove backup/export/restore write ownership handoff",
            "does **not** prove backup/export/restore runtime ownership handoff",
            "does **not** prove export file-serving or archive/storage ownership handoff",
            "does **not** prove restore/import executor handoff",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }


def _evidence_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def backup_public_helper_current_summary_gates(
    backup_public_helper_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not backup_public_helper_summary:
        return {
            "backup_public_helper_current_ready": False,
            "helper_materializers_current_ready": False,
            "route_owner_boundary_current_ready": False,
            "write_runtime_storage_boundary_ready": False,
            "backup_public_helper_dependency_chain_ready": False,
            "backup_public_helper_nonclaims_preserved": False,
        }

    helper_materializers_ready = _evidence_ref_ready(
        backup_public_helper_summary.get("helper_materializers")
    )
    route_owner_boundary_ready = _evidence_ref_ready(
        backup_public_helper_summary.get("route_owner_boundary")
    )
    write_runtime_storage_boundary_ready = _evidence_ref_ready(
        backup_public_helper_summary.get("write_runtime_storage_boundary")
    )

    stop_line = backup_public_helper_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("backup_public_helper_truth_ready") is True
        and stop_line.get("backup_public_read_gateway_ready") is True
        and stop_line.get("write_runtime_storage_boundaries_preserved") is True
    )

    non_claims_value = backup_public_helper_summary.get("non_claims", [])
    non_claims = (
        " ".join(non_claims_value)
        if isinstance(non_claims_value, list)
        else str(non_claims_value)
    )
    nonclaims_preserved = (
        "It does not prove backup/export/restore write ownership handoff."
        in non_claims
        and "It does not prove backup/export/restore runtime ownership handoff."
        in non_claims
        and "It does not prove export file-serving or archive/storage ownership handoff."
        in non_claims
        and "It does not prove restore/import executor handoff." in non_claims
        and "It does not prove Phase 5 decommission." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        helper_materializers_ready
        and route_owner_boundary_ready
        and write_runtime_storage_boundary_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "backup_public_helper_current_ready": current_ready,
        "helper_materializers_current_ready": helper_materializers_ready,
        "route_owner_boundary_current_ready": route_owner_boundary_ready,
        "write_runtime_storage_boundary_ready": write_runtime_storage_boundary_ready,
        "backup_public_helper_dependency_chain_ready": dependency_ready,
        "backup_public_helper_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    backup_router: str,
    backup_router_tests: str,
    rust_candidate_write: str,
    rust_api_app: str,
    rust_public_backup_api: str,
    rust_public_api_mod: str,
    route_owner_manifest: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
    rust_contract_texts: dict[str, str],
    backup_public_helper_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    router = audit_backup_router(backup_router, backup_router_tests)
    rust_client = audit_rust_candidate_write(rust_candidate_write)
    rust_api_app_audit = audit_rust_api_app(rust_api_app)
    rust_contracts = audit_rust_contracts(rust_contract_texts)
    rust_public_api = audit_rust_public_api(rust_public_backup_api, rust_public_api_mod)
    route_owner_manifest_audit = audit_route_owner_manifest(route_owner_manifest)
    phase5 = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    backup_public_helper_current = backup_public_helper_current_summary_gates(
        backup_public_helper_summary
    )

    stop_line = {
        "backup_router_ready": all(router.values()),
        "rust_candidate_write_ready": all(rust_client.values()),
        "rust_api_app_ready": all(rust_api_app_audit.values()),
        "rust_contracts_ready": all(rust_contracts.values()),
        "rust_public_api_ready": all(rust_public_api.values()),
        "route_owner_manifest_ready": all(route_owner_manifest_audit.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["backup_public_helper_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "backup_public_helper_truth_ready" and not ok
    ]
    if stop_line["backup_public_helper_truth_ready"]:
        conclusion = (
            "Backup public-helper truth is now explicit and executable across "
            "the Python `/api/v1/data` router, Rust candidate-write helper "
            "client, Rust contract catalogs, Rust public backup-read route "
            "capability, route-owner manifest, Phase 5 blocker matrix, README "
            "index, and verification map. The repo now serves the narrow "
            "backup public-read GET family through the gateway while these "
            "helpers keep POST/download semantics grounded; backup/export/restore "
            "write ownership, file-serving or archive/storage ownership, "
            "restore/import execution, and Python retirement remain outside "
            "the current scope."
        )
    else:
        conclusion = (
            "Backup public-helper truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "backup_router": display_path(BACKUP_ROUTER),
            "backup_router_tests": display_path(BACKUP_ROUTER_TEST),
            "rust_candidate_write": display_path(RUST_CANDIDATE_WRITE),
            "rust_api_app": display_path(RUST_API_APP),
            "rust_public_backup_api": display_path(RUST_PUBLIC_BACKUP_API),
            "rust_public_api_mod": display_path(RUST_PUBLIC_API_MOD),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "backup_public_helper_current_summary": display_path(
                BACKUP_PUBLIC_HELPER_CURRENT_SUMMARY
            ),
            "rust_contracts": {
                name: display_path(path) for name, path in RUST_CONTRACT_FILES.items()
            },
        },
        "checks": {
            "backup_router": router,
            "rust_candidate_write": rust_client,
            "rust_api_app": rust_api_app_audit,
            "rust_contracts": rust_contracts,
            "rust_public_api": rust_public_api,
            "route_owner_manifest": route_owner_manifest_audit,
            "phase5_blockers": phase5,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "backup_public_helper_current": backup_public_helper_current,
        },
        "backup_public_helper_current": backup_public_helper_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether the landed backup public helper materializers stay "
            "explicit, narrow, and non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        help="Optional artifact directory path.",
    )
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        backup_router=_read(BACKUP_ROUTER),
        backup_router_tests=_read(BACKUP_ROUTER_TEST),
        rust_candidate_write=_read(RUST_CANDIDATE_WRITE),
        rust_api_app=_read(RUST_API_APP),
        rust_public_backup_api=_read(RUST_PUBLIC_BACKUP_API),
        rust_public_api_mod=_read(RUST_PUBLIC_API_MOD),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        rust_contract_texts={
            name: _read(path) for name, path in RUST_CONTRACT_FILES.items()
        },
        backup_public_helper_summary=_read_json_if_exists(
            BACKUP_PUBLIC_HELPER_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[backup-public-helper-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["backup_public_helper_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
