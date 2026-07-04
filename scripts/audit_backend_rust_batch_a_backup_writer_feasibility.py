#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKUP_ROUTER = REPO_ROOT / "backend/app/routers/backup.py"
BACKUP_SERVICE = REPO_ROOT / "backend/app/services/backup.py"
BACKUP_CATALOG = REPO_ROOT / "backend/app/services/backup_catalog.py"
TASKIQ_SCHEDULER = REPO_ROOT / "backend/app/taskiq_scheduler.py"
CONSTANTS = REPO_ROOT / "backend/app/constants.py"
RUST_RUNTIME_CANDIDATE_WRITE = REPO_ROOT / "rust/crates/runtime-kernel/src/candidate_write.rs"
RUST_API_CANDIDATE_WRITE = REPO_ROOT / "rust/crates/api-shell/src/candidate_write.rs"
RUST_API_APP = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
RUST_PUBLIC_API_MOD = REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
RUST_PUBLIC_API_BACKUP = REPO_ROOT / "rust/crates/api-shell/src/public_api/backup.rs"
RUST_STORAGE_PROBE = REPO_ROOT / "rust/crates/api-shell/src/bin/storage_mixed_artifact_probe.rs"
RUST_MAIN = REPO_ROOT / "rust/crates/api-shell/src/main.rs"
BACKUP_SERVICE_TEST = REPO_ROOT / "backend/tests/unit/services/test_backup_service.py"
BACKUP_ROUTER_TEST = REPO_ROOT / "backend/tests/api/test_backup_router.py"
PHASE_E_EXECUTION_BOARD = (
    REPO_ROOT / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
)
PHASE5_BLOCKERS = REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"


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
        / f"backend-rust-batch-a-backup-writer-feasibility-{now_utc_compact()}"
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


def _slice_between(content: str, start_marker: str, end_marker: str) -> str:
    try:
        start = content.index(start_marker)
    except ValueError:
        return ""
    try:
        end = content.index(end_marker, start)
    except ValueError:
        end = len(content)
    return content[start:end]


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


def _extract_candidate_variants(content: str) -> list[str]:
    match = re.search(r"pub enum CandidateWriteDomain \{(?P<body>.*?)\n\}", content, re.S)
    if match is None:
        return []
    return re.findall(r"^\s*([A-Za-z0-9_]+),$", match.group("body"), re.M)


def _extract_candidate_all_members(content: str) -> list[str]:
    match = re.search(
        r"pub const ALL: \[Self; \d+\] = \[(?P<body>.*?)\];",
        content,
        re.S,
    )
    if match is None:
        return []
    return re.findall(r"Self::([A-Za-z0-9_]+)", match.group("body"))


def audit_python_backup_owner_chain(
    backup_router: str,
    backup_service: str,
    backup_catalog: str,
    taskiq_scheduler: str,
    constants: str,
) -> dict[str, bool]:
    normalized_router = _normalize(backup_router)
    normalized_service = _normalize(backup_service)
    normalized_catalog = _normalize(backup_catalog)
    normalized_scheduler = _normalize(taskiq_scheduler)
    normalized_constants = _normalize(constants)
    return {
        "python_router_manual_backup_trigger_is_rust_ready": _has_all(
            normalized_router,
            '@router.post("/backup", response_model=BackupCreateResponse)',
            "async def trigger_backup(",
            "job_type=JobType.BACKUP",
            'payload={"target_date": target_date}',
            "await backup_user_task.kiq(str(user.id), target_date)",
            "rust_payload = await create_candidate_backup_start(",
            "return await _materialize_backup_start_public_response(",
            '@router.post("/restore", response_model=RestoreResponse)',
            '@router.post("/export", response_model=ExportResponse)',
            '@router.post("/import", response_model=ImportResponse)',
        ),
        "python_manual_backup_task_still_owns_archive_creation": _has_all(
            normalized_service,
            "@broker.task async def backup_user_task(",
            "path = await create_backup(db, uid, target)",
            "cleaned = cleanup_old_backups_if_enabled(uid)",
            '"old_backups_cleaned": cleaned',
        ),
        "python_cron_backup_task_still_owns_scheduled_archive_creation": _has_all(
            normalized_service,
            "@broker.task async def backup_cron_task(",
            'stmt = select(User).where(User.status == "active")',
            "path = await create_backup(db, user.id, today)",
            "cleaned = cleanup_old_backups_if_enabled(user.id)",
            '"old_backups_cleaned": cleaned',
        ),
        "python_backup_catalog_still_owns_archive_write_and_cleanup_helpers": _has_all(
            normalized_catalog,
            "async def create_backup(",
            'backup_path = _backup_dir(user_id) / f"{target_date.isoformat()}.tar.gz"',
            "await _write_archive(backup_path, user_data, _uploads_dir(user_id))",
            "def cleanup_old_backups(",
            'files = sorted(backup_dir.glob("*.tar.gz"))',
        ),
        "python_scheduler_and_job_contracts_still_have_no_rust_backup_flip": _has_all(
            normalized_scheduler,
            "scheduler = TaskiqScheduler(",
            "broker=broker",
            "sources=[LabelScheduleSource(broker)]",
        )
        and _has_all(
            normalized_constants,
            "class JobType(StrEnum):",
            'BACKUP = "backup"',
            'EXPORT = "export"',
            'RESTORE = "restore"',
            'IMPORT = "import"',
        ),
    }


def audit_rust_backup_writer_gap(
    runtime_candidate_write: str,
    api_candidate_write: str,
    rust_api_app: str,
    public_api_mod: str,
    public_api_backup: str,
    rust_main: str,
) -> dict[str, bool]:
    variants = _extract_candidate_variants(runtime_candidate_write)
    all_members = _extract_candidate_all_members(runtime_candidate_write)
    expected_domains = [
        "ChatMessageStream",
        "TokenUsageLedger",
        "MemoryWriteback",
        "ExportArtifact",
        "BackupArtifact",
        "RestoreTrigger",
    ]
    normalized_api_candidate = _normalize(api_candidate_write)
    normalized_api_app = _normalize(rust_api_app)
    normalized_public_mod = _normalize(public_api_mod)
    normalized_public_backup = _normalize(public_api_backup)
    return {
        "rust_internal_backup_artifact_primitive_is_landed": variants == expected_domains
        and all_members == expected_domains
        and "BackupArtifact" in runtime_candidate_write,
        "rust_public_backup_surface_includes_manual_trigger_only": _has_all(
            normalized_public_mod,
            '.route("/api/v1/data/backup", post(backup::trigger_backup))',
            '.route("/api/v1/data/backups", get(backup::get_backup_list))',
            '.route("/api/v1/data/exports", get(backup::get_export_history))',
            '.route("/api/v1/data/jobs/{job_id}", get(backup::get_job_status))',
            '.route("/api/v1/data/export", post(backup::trigger_export))',
        )
        and _has_all(
            normalized_public_backup,
            "pub async fn trigger_backup(",
            "pub async fn get_backup_list(",
            "pub async fn get_export_history(",
            "pub async fn get_job_status(",
            "pub async fn trigger_export(",
        ),
        "rust_internal_backup_start_execute_queue_and_worker_are_landed": _has_all(
            normalized_api_candidate,
            "pub struct CandidateBackupStartRequest",
            "pub(crate) fn validate_backup_target_date(",
            "backup target_date must use YYYY-MM-DD",
            "pub struct CandidateBackupExecuteRequest",
            "async fn start_backup_runtime(",
            "async fn execute_backup_runtime(",
            "async fn enqueue_backup_runtime(",
            "pub async fn run_backup_worker(",
        )
        and _has_all(
            normalized_api_app,
            "async fn candidate_write_backup_start(",
            "validate_backup_target_date(&request.target_date).map_err(map_candidate_write_error)?",
            "router_rejects_candidate_write_backup_start_invalid_target_date_before_service_lookup",
        )
        and 'Some("backup-worker")' in rust_main,
    }


def audit_repo_local_backup_archive_parity(
    rust_api_candidate_write: str,
    rust_storage_probe: str,
    backup_service_test: str,
) -> dict[str, bool]:
    normalized_api_candidate = _normalize(rust_api_candidate_write)
    normalized_probe = _normalize(rust_storage_probe)
    normalized_test = _normalize(backup_service_test)
    return {
        "shared_rust_archive_writer_is_used_by_backup_runtime_and_probe": _has_all(
            normalized_api_candidate,
            "pub fn write_storage_archive(",
            "write_storage_archive(",
            "&archive_data.payload",
            "&archive_data.uploads_root",
            "async fn execute_backup_runtime(",
            "let archive_path = backups_dir.join(format!(\"{target_date}.tar.gz\"));",
        )
        and _has_all(
            normalized_probe,
            "storage_mixed_artifact_probe write-backup-archive",
            '"write-backup-archive" => write_backup_archive(&args[2..])',
            "write_storage_archive(archive_path, &payload, &uploads_dir)?;",
            "write-compatible-artifacts",
            "list-backups",
        )
        and 'Command::new("tar")' not in rust_storage_probe,
        "repo_local_probe_runs_rust_writer_then_python_discoverability": _has_all(
            normalized_test,
            '"storage_mixed_artifact_probe"',
            '"write-compatible-artifacts"',
            'str(storage_root)',
            '"2026-03-31.tar.gz"',
            "created = json.loads(completed.stdout)",
            "backup_list = list_backups(USER_ID)",
            'tarfile.open(created["backup_path"], "r:gz")',
            "assert any(item[\"filename\"] == \"2026-03-31.tar.gz\" for item in backup_list)",
        ),
    }


def audit_branch_level_backup_non_python_writer_guards(
    backup_router_test: str,
    backup_service_test: str,
) -> dict[str, bool]:
    normalized_router_test = _normalize(backup_router_test)
    normalized_service_test = _normalize(backup_service_test)
    return {
        "public_candidate_backup_trigger_skips_python_async_job_and_taskiq_enqueue": _has_all(
            normalized_router_test,
            "async def test_trigger_backup_candidate_write_path_skips_python_async_job_creation_and_writer_enqueue",
            '"app.routers.backup.create_candidate_backup_start"',
            '"app.routers.backup.rust_candidate_write_enabled"',
            '"app.routers.backup.backup_user_task"',
            "mock_backup_task.kiq = AsyncMock()",
            "mock_backup_task.kiq.assert_not_awaited()",
            "mock_db.add.assert_not_called()",
            "mock_db.commit.assert_not_awaited()",
            "mock_db.refresh.assert_not_awaited()",
        ),
        "cron_candidate_backup_producer_skips_python_archive_create_and_cleanup": _has_all(
            normalized_service_test,
            "async def test_candidate_write_cron_delegates_to_rust_backup_start",
            "async def test_candidate_write_cron_rejects_invalid_rust_start_response_before_success_result",
            '"app.services.backup.create_candidate_backup_start"',
            '"app.services.backup.create_backup"',
            '"app.services.backup.cleanup_old_backups_if_enabled"',
            '"Rust backup start response validation failed"',
            "mock_create_backup.assert_not_awaited()",
            "mock_cleanup.assert_not_called()",
        ),
    }


def audit_phase_e_execution_board(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "phase_e_execution_board_keeps_backup_writer_stop_line_explicit": _has_all(
            normalized,
            "scripts/audit_backend_rust_batch_a_backup_writer_feasibility.py",
            "| Backup write (create/archive) | hybrid (Rust producer + repo-local Rust archive writer parity, Python storage/artifact owner) | **已有 internal backup runtime primitive，manual + cron producer 已转 Rust，且 repo-local Rust archive writer 可产出 Python list/read 可见的 backup archive；storage-artifact handoff 仍未发生** |",
            "#### E2: Backup writer Rust 实现",
            "Python `backup_cron_task` 在 `candidate_write` 模式下已改为调用 `create_candidate_backup_start(...)`，不再直接调用 `create_backup(...)` + `cleanup_old_backups_if_enabled(...)`",
            "当前 shipped public `/api/v1/data/backup` exact-match route 已落到 Rust，`backend/app/constants.py` 已有 `JobType.BACKUP`",
            "Rust 已有 backup public trigger + internal backup artifact primitive：public `trigger_backup`、`backup_artifact` candidate domain、backup start/execute request、queue/worker lane、以及 `/_internal/candidate-write/backup/start`",
            "repo-local shipped backup root 现在已有一条更窄的 Rust archive writer + list-visibility parity regression：`storage_mixed_artifact_probe` 复用 Rust `write_storage_archive(...)` 在正常 backup root 下产出 Rust-compatible archive，随后 Python `list_backups(...)` 与 `GET /api/v1/data/backups` 都能列出该 archive shape",
            "truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` 现已覆盖 `blackbox-rust-backup-worker`",
            "published release tags and per-unit Docker manifests are both present for the audited set",
            "published-tag restart drill proves image-tag rollback across that artifact-worker pair",
            "backup public trigger owner 与 cron producer 都已转到 Rust",
            "branch-level tests now guard the candidate paths against Python AsyncJob/TaskIQ enqueue/archive/cleanup emission",
            "但 storage/artifact owner chain、rollback discoverability、以及完整 handoff proof 仍未完成",
            "因此 E2 当前已从 manual-only 推进到 **manual + cron backup producer transferred + repo-local Rust archive/list parity landed + branch-level non-Python-writer guards landed**，但仍不是 final Python stop-writing proof、storage/artifact handoff、也不是 Phase 5 proof",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    truthful_statement = _normalize(_section(content, "## Truthful current statement"))
    matrix_rows = _table_rows(content, "## Current blocker matrix")
    storage_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Storage / artifact ownership still remains Python"
    )
    return {
        "phase5_storage_blocker_indexes_backup_writer_feasibility_audit": _has_all(
            storage_row["Exact repo evidence"],
            "scripts/audit_backend_rust_batch_a_live_candidate_selection.py",
            "scripts/audit_backend_rust_batch_a_export_first_live_writer_feasibility.py",
            "scripts/audit_backend_rust_batch_a_backup_writer_feasibility.py",
        ),
        "phase5_storage_blocker_keeps_backup_writer_below_handoff_claims": _has_all(
            truthful_statement,
            "Backups remain the second Batch A class. The repo now has an internal backup",
            "runtime primitive: `backup_artifact` is in the Rust candidate-domain catalog,",
            "`rust/crates/api-shell/src/public_api/mod.rs` now registers public `POST /api/v1/data/backup`",
            "`backend/app/constants.py` now includes `JobType.BACKUP`",
            "`/_internal/candidate-write/backup/start`, and the Rust runtime now has backup",
            "start/execute queue + worker plumbing in `rust/crates/api-shell/src/candidate_write.rs`.",
            "Python `backup_cron_task` now delegates to `create_candidate_backup_start(...)` in `candidate_write` mode rather than calling `create_backup(...)` plus `cleanup_old_backups_if_enabled(...)` directly",
            "manual + cron backup producer transfer",
            "public/manual backup trigger can land on Rust",
            "Focused API/unit regressions now further guard that the public/manual candidate branch skips local Python `AsyncJob` creation plus `backup_user_task.kiq(...)`",
            "the cron candidate branch skips Python `create_backup(...)` plus backup cleanup",
            ".omx/artifacts/phase-e-local-artifact-worker-live-backup-20260422/summary.json",
            ".omx/artifacts/phase-e-local-rollback-discoverability-backup-20260422/summary-live.json",
            "the separate rollback-supplement Rust-produced backup job/list/restore trigger",
            "restoring the gateway baseline kept the rollback-supplement job/list checks at 200",
            "truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-backup-worker`",
            "published release tags and per-unit Docker manifests are both present for the audited set",
            "published-tag restart drill proves image-tag rollback across that artifact-worker pair",
            "storage/artifact handoff, rollback discoverability after a real handoff, and full handoff proof are still missing",
            "not storage/artifact handoff and not Phase 5 proof",
        )
        and _has_all(
            normalized,
            "This artifact does **not** approve Phase 5 decommission.",
            "completed Phase 5 Python decommission",
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "manifest_keeps_backup_producer_below_storage_handoff": _has_all(
            normalized,
            "| `/api/v1/data` backup trigger (`POST /backup`) | Rust-owned route-family "
            "(exact backup trigger exception -> Rust; no mounted Python backup public "
            "ingress rollback target) | production | Rust AsyncJob/backup closeout "
            "for the narrow runtime lane; Python route is compatibility/reference "
            "only and not mounted | Rust for manual and cron backup producer "
            "entrypoints when enabled | Python scheduler remains authoritative; "
            "Rust has no full scheduler handoff | Python | No mounted Python POST "
            "/api/v1/data/backup rollback target; restore reviewed Python route "
            "mount or approved backup ingress service before rollback; "
            "backup_user_task and backup_cron_task remain residual runtime services |",
            "backup artifact internal runtime primitive",
            "gateway exact-match `POST /api/v1/data/backup` can now land on Rust",
            "cron now delegates to Rust backup start in `candidate_write`",
            "repo-local Rust archive/list parity exists through `write_storage_archive(...)`",
            "live shipped-worker archive/storage/cleanup owner chain and rollback target remain Python-owned until a later handoff",
            "| backup/export/restore | storage/artifact ownership remains Python until storage ADR approval |",
        )
    }


def audit_readme(content: str) -> dict[str, bool]:
    backup_item = _normalize(
        _slice_between(
            content,
            "37s5. `audit_backend_rust_batch_a_backup_writer_feasibility.py`",
            "37s6. `audit_backend_rust_phase_e_batch_b_prep_truth.py`",
        )
    )
    return {
        "readme_indexes_backup_writer_feasibility_audit": _has_all(
            backup_item,
            "`audit_backend_rust_batch_a_backup_writer_feasibility.py`",
            "backups remain the second Batch A class",
            "public `POST /api/v1/data/backup` exact-match trigger can land on Rust",
            "`JobType.BACKUP` is present",
            "Python `backup_cron_task` now delegates to `create_candidate_backup_start(...)` in `candidate_write` mode",
            "Rust now has a",
            "`backup_artifact` candidate domain plus internal backup start/execute",
            "queue/worker plumbing beneath `/_internal/candidate-write/backup/start`",
            ".omx/artifacts/phase-e-local-artifact-worker-live-backup-20260422/summary.json",
            ".omx/artifacts/phase-e-local-rollback-discoverability-backup-20260422/summary-live.json",
            "This closes a **local repo-head rollback discoverability** slice for backup only, not a published/shipped release-path proof or handoff claim.",
            "New branch-level guards now prove the public/manual candidate path skips Python `AsyncJob` creation / `backup_user_task.kiq(...)`",
            "the cron candidate path skips Python `create_backup(...)` / cleanup",
            "those guards are still below global stop-writing acceptance",
            "truthful published baseline/rollback pair `v0.2.12` → `v0.2.13` now extends to `blackbox-rust-backup-worker`",
            "published release tags and per-unit Docker manifests are both present for the audited set",
            "published-tag restart drill proves image-tag rollback across that artifact-worker pair",
        ),
        "readme_keeps_backup_writer_feasibility_nonclaims_explicit": _has_all(
            backup_item,
            "The Batch A backup-writer feasibility audit is **not** backup runtime migration to Rust,",
            "**not** backup artifact ownership handoff",
            "**not** scheduler owner transfer",
            "**not** Python stop-writing proof",
            "**not** rollback discoverability after a real handoff",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Batch A backup-writer feasibility audit")
    normalized = _normalize(section)
    return {
        "verification_indexes_backup_writer_feasibility_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_batch_a_backup_writer_feasibility.py --artifacts-dir .omx/artifacts/batch-a-backup-writer-feasibility-audit",
            "Python `backup_cron_task` now delegates to `create_candidate_backup_start(...)` in `candidate_write` mode",
            "shipped exact-match public `POST /api/v1/data/backup` route plus `JobType.BACKUP` now exist",
            "Rust now has public/internal backup start materialization plus a `backup_artifact` candidate domain",
            "internal `backup_artifact` candidate domain plus backup start/execute queue and",
            "worker plumbing beneath `/_internal/candidate-write/backup/start`",
            ".omx/artifacts/phase-e-local-artifact-worker-live-backup-20260422/summary.json",
            ".omx/artifacts/phase-e-local-rollback-discoverability-backup-20260422/summary-live.json",
            "the separate rollback-supplement Rust-produced backup job returned 200 for job status, backup list, and restore trigger",
            "truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-backup-worker`",
            "published release tags and per-unit Docker manifests are both present for the audited set",
            "published-tag restart drill proves image-tag rollback across that artifact-worker pair",
            "remaining stop-line is storage/artifact proof plus rollback discoverability rather than missing producer transfer",
            "branch-level candidate-write non-Python-writer guards for public/manual backup trigger and cron producer paths",
            "not final storage/artifact owner acceptance",
        ),
        "verification_keeps_backup_writer_feasibility_nonclaims_explicit": _has_all(
            section,
            "does **not** prove backup runtime migration to Rust",
            "does **not** prove backup artifact ownership handoff",
            "does **not** prove scheduler owner transfer",
            "does **not** prove Python stop-writing proof",
            "does **not** prove rollback discoverability after a real handoff",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }


def build_summary(
    *,
    backup_router: str,
    backup_service: str,
    backup_catalog: str,
    taskiq_scheduler: str,
    constants: str,
    rust_runtime_candidate_write: str,
    rust_api_candidate_write: str,
    rust_api_app: str,
    rust_public_api_mod: str,
    rust_public_api_backup: str,
    rust_storage_probe: str,
    rust_main: str,
    backup_service_test: str,
    backup_router_test: str,
    phase_e_execution_board: str,
    phase5_blockers: str,
    route_owner_manifest: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, Any]:
    python_owner_chain = audit_python_backup_owner_chain(
        backup_router,
        backup_service,
        backup_catalog,
        taskiq_scheduler,
        constants,
    )
    rust_gap = audit_rust_backup_writer_gap(
        rust_runtime_candidate_write,
        rust_api_candidate_write,
        rust_api_app,
        rust_public_api_mod,
        rust_public_api_backup,
        rust_main,
    )
    repo_local_backup_archive_parity = audit_repo_local_backup_archive_parity(
        rust_api_candidate_write,
        rust_storage_probe,
        backup_service_test,
    )
    branch_level_backup_non_python_writer_guards = (
        audit_branch_level_backup_non_python_writer_guards(
            backup_router_test,
            backup_service_test,
        )
    )
    phase_e_board = audit_phase_e_execution_board(phase_e_execution_board)
    phase5 = audit_phase5_blockers(phase5_blockers)
    manifest = audit_route_owner_manifest(route_owner_manifest)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)

    stop_line = {
        "python_backup_owner_chain_ready": all(python_owner_chain.values()),
        "rust_backup_writer_gap_ready": all(rust_gap.values()),
        "repo_local_backup_archive_parity_ready": all(
            repo_local_backup_archive_parity.values()
        ),
        "branch_level_backup_non_python_writer_guards_ready": all(
            branch_level_backup_non_python_writer_guards.values()
        ),
        "phase_e_execution_board_ready": all(phase_e_board.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "route_owner_manifest_ready": all(manifest.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["batch_a_backup_writer_feasibility_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "batch_a_backup_writer_feasibility_ready" and not ok
    ]
    if stop_line["batch_a_backup_writer_feasibility_ready"]:
        conclusion = (
            "Batch A backup-writer feasibility is now explicit and executable across the "
            "current Python backup owner chain, landed Rust backup public/internal primitive, "
            "repo-local Rust-produced backup archive/list parity, Phase E execution board, "
            "top-level Phase 5 blocker wording, route-owner manifest, README index, and verification map. Backups "
            "now have public/manual + cron producer transfer on the exact-match shipped path, "
            "and repo-local Rust-produced archive visibility parity now exists through the "
            "shared Rust archive writer under the normal backup root. Isolated local "
            "repo-head Rust backup live proof now also exists, and a local repo-head "
            "backup rollback discoverability supplement now also exists for the same "
            "narrow exact-match drill shape. The Python test surface now also locks "
            "branch-level non-Python-writer guards for both manual/public candidate "
            "backup trigger and candidate-write cron producer paths: they skip local "
            "Python AsyncJob creation, TaskIQ backup enqueue, Python backup archive "
            "creation, and Python backup cleanup. Those branch guards are still below "
            "global backup artifact owner flip, final Python stop-writing proof, "
            "storage/cleanup ownership transfer, and rollback discoverability after a "
            "real handoff."
        )
    else:
        conclusion = (
            "Batch A backup-writer feasibility truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "backup_service": display_path(BACKUP_SERVICE),
            "backup_catalog": display_path(BACKUP_CATALOG),
            "taskiq_scheduler": display_path(TASKIQ_SCHEDULER),
            "constants": display_path(CONSTANTS),
            "backup_router": display_path(BACKUP_ROUTER),
            "rust_runtime_candidate_write": display_path(RUST_RUNTIME_CANDIDATE_WRITE),
            "rust_api_candidate_write": display_path(RUST_API_CANDIDATE_WRITE),
            "rust_api_app": display_path(RUST_API_APP),
            "rust_public_api_mod": display_path(RUST_PUBLIC_API_MOD),
            "rust_public_api_backup": display_path(RUST_PUBLIC_API_BACKUP),
            "rust_storage_probe": display_path(RUST_STORAGE_PROBE),
            "rust_main": display_path(RUST_MAIN),
            "backup_service_test": display_path(BACKUP_SERVICE_TEST),
            "backup_router_test": display_path(BACKUP_ROUTER_TEST),
            "phase_e_execution_board": display_path(PHASE_E_EXECUTION_BOARD),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "feasibility": {
            "lane": "E2 backup writer",
            "selected_candidate": "backups",
            "status": "partial",
            "missing_primitives": [
                "published baseline/rollback pair is closed for blackbox-rust-backup-worker on the shipped exact-match backup path, but shipped-path Rust write proof is still missing",
                "branch-level candidate-write guards now skip Python backup enqueue/archive/cleanup, but final Python stop-writing proof for backup archive/storage ownership is still missing",
                "no rollback discoverability after a real handoff exists for backups",
            ],
            "recommended_next_slice": "treat manual + cron backup producer transfer, repo-local Rust-produced archive/list parity, branch-level candidate-write non-Python-writer guards, and the published artifact-worker baseline/rollback pair as landed, keep docs/audits/tests synchronized with that narrower truth, then move to final Python stop-writing proof and rollback discoverability",
        },
        "checks": {
            "python_backup_owner_chain": python_owner_chain,
            "rust_backup_writer_gap": rust_gap,
            "repo_local_backup_archive_parity": repo_local_backup_archive_parity,
            "branch_level_backup_non_python_writer_guards": branch_level_backup_non_python_writer_guards,
            "phase_e_execution_board": phase_e_board,
            "phase5_blockers": phase5,
            "route_owner_manifest": manifest,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
        },
        "stop_line": stop_line,
        "non_claims": [
            "not backup runtime migration to Rust",
            "not backup artifact ownership handoff",
            "not scheduler owner transfer",
            "not Python stop-writing proof",
            "not rollback discoverability after a real handoff",
            "not Phase 5 decommission",
            "not Python retirement",
        ],
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether Phase E E2 backup-writer work is still blocked at feasibility / "
            "missing-primitives truth rather than overstated as a Rust handoff."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        backup_router=_read(BACKUP_ROUTER),
        backup_service=_read(BACKUP_SERVICE),
        backup_catalog=_read(BACKUP_CATALOG),
        taskiq_scheduler=_read(TASKIQ_SCHEDULER),
        constants=_read(CONSTANTS),
        rust_runtime_candidate_write=_read(RUST_RUNTIME_CANDIDATE_WRITE),
        rust_api_candidate_write=_read(RUST_API_CANDIDATE_WRITE),
        rust_api_app=_read(RUST_API_APP),
        rust_public_api_mod=_read(RUST_PUBLIC_API_MOD),
        rust_public_api_backup=_read(RUST_PUBLIC_API_BACKUP),
        rust_storage_probe=_read(RUST_STORAGE_PROBE),
        rust_main=_read(RUST_MAIN),
        backup_service_test=_read(BACKUP_SERVICE_TEST),
        backup_router_test=_read(BACKUP_ROUTER_TEST),
        phase_e_execution_board=_read(PHASE_E_EXECUTION_BOARD),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[batch-a-backup-writer-feasibility] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["batch_a_backup_writer_feasibility_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
