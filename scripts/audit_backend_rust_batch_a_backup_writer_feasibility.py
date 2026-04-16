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
RUST_PUBLIC_API_MOD = REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
RUST_PUBLIC_API_BACKUP = REPO_ROOT / "rust/crates/api-shell/src/public_api/backup.rs"
RUST_MAIN = REPO_ROOT / "rust/crates/api-shell/src/main.rs"
PHASE_E_EXECUTION_BOARD = (
    REPO_ROOT / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
)
PHASE5_BLOCKERS = REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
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
        "python_router_still_has_no_backup_create_public_route": _has_all(
            normalized_router,
            '@router.post("/restore", response_model=RestoreResponse)',
            '@router.post("/export", response_model=ExportResponse)',
            '@router.post("/import", response_model=ImportResponse)',
        )
        and 'def trigger_backup(' not in backup_router
        and '@router.post("/backup"' not in backup_router
        and '@router.post("/backups"' not in backup_router,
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
            'EXPORT = "export"',
            'RESTORE = "restore"',
            'IMPORT = "import"',
        )
        and 'BACKUP = "backup"' not in constants,
    }


def audit_rust_backup_writer_gap(
    runtime_candidate_write: str,
    api_candidate_write: str,
    public_api_mod: str,
    public_api_backup: str,
    rust_main: str,
) -> dict[str, bool]:
    variants = _extract_candidate_variants(runtime_candidate_write)
    normalized_api_candidate = _normalize(api_candidate_write)
    normalized_public_mod = _normalize(public_api_mod)
    normalized_public_backup = _normalize(public_api_backup)
    return {
        "rust_internal_backup_artifact_primitive_is_landed": variants == [
            "ChatMessageStream",
            "TokenUsageLedger",
            "MemoryWriteback",
            "ExportArtifact",
            "BackupArtifact",
        ]
        and "BackupArtifact" in runtime_candidate_write,
        "rust_public_backup_surface_remains_get_only": _has_all(
            normalized_public_mod,
            '.route("/api/v1/data/backups", get(backup::get_backup_list))',
            '.route("/api/v1/data/exports", get(backup::get_export_history))',
            '.route("/api/v1/data/jobs/{job_id}", get(backup::get_job_status))',
            '.route("/api/v1/data/export", post(backup::trigger_export))',
        )
        and _has_all(
            normalized_public_backup,
            "pub async fn get_backup_list(",
            "pub async fn get_export_history(",
            "pub async fn get_job_status(",
            "pub async fn trigger_export(",
        )
        and '"/api/v1/data/backup"' not in public_api_mod
        and 'pub async fn trigger_backup(' not in public_api_backup,
        "rust_internal_backup_start_execute_queue_and_worker_are_landed": _has_all(
            normalized_api_candidate,
            "pub struct CandidateBackupStartRequest",
            "pub struct CandidateBackupExecuteRequest",
            "async fn start_backup_runtime(",
            "async fn execute_backup_runtime(",
            "async fn enqueue_backup_runtime(",
            "pub async fn run_backup_worker(",
        )
        and 'Some("backup-worker")' in rust_main,
    }


def audit_phase_e_execution_board(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "phase_e_execution_board_keeps_backup_writer_stop_line_explicit": _has_all(
            normalized,
            "| Backup write (create/archive) | Python | **已有 internal backup runtime primitive，未切 shipped owner** |",
            "#### E2: Backup writer Rust 实现",
            "Python `backup_user_task` 与 `backup_cron_task` 仍都调用 `create_backup(...)` + `cleanup_old_backups_if_enabled(...)`",
            "当前 shipped public `/api/v1/data` 没有 backup create `POST` route，也没有 `JobType.BACKUP`",
            "Rust 已有 internal backup artifact primitive：`backup_artifact` candidate domain、backup start/execute request、queue/worker lane、以及 `/_internal/candidate-write/backup/start`",
            "Rust public backup surfaces 仍保持 GET-only read/control-plane helper；没有 `trigger_backup`",
            "因此 E2 当前只证明 internal backup runtime primitive 已落地，不是 public/manual/cron owner transfer，也不是 live owner flip",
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
            "`/_internal/candidate-write/backup/start`, and the Rust runtime now has backup",
            "start/execute queue + worker plumbing in `rust/crates/api-shell/src/candidate_write.rs`.",
            "Python `backup_user_task` and `backup_cron_task` both call `create_backup(...)` plus `cleanup_old_backups_if_enabled(...)`",
            "the shipped API still has no backup-create `POST` route or `JobType.BACKUP`",
            "public Rust backup surfaces still remain GET-only read/control-plane helpers",
            "not public/manual/cron owner transfer, not storage/artifact handoff, and not Phase 5 proof.",
        )
        and _has_all(
            normalized,
            "This artifact does **not** approve Phase 5 decommission.",
            "completed Phase 5 Python decommission",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "readme_indexes_backup_writer_feasibility_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_batch_a_backup_writer_feasibility.py`",
            "backups remain the second Batch A class",
            "Python `backup_user_task` and `backup_cron_task` still both call `create_backup(...)` plus `cleanup_old_backups_if_enabled(...)`",
            "the shipped API still has no backup-create `POST` route or `JobType.BACKUP`",
            "Rust now has a",
            "`backup_artifact` candidate domain plus internal backup start/execute",
            "queue/worker plumbing beneath `/_internal/candidate-write/backup/start`",
        ),
        "readme_keeps_backup_writer_feasibility_nonclaims_explicit": _has_all(
            execution_addendum,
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
            "Python `backup_user_task` and `backup_cron_task` still both call `create_backup(...)` plus `cleanup_old_backups_if_enabled(...)`",
            "shipped API still has no backup-create `POST` route or `JobType.BACKUP`",
            "Rust now has an",
            "internal `backup_artifact` candidate domain plus backup start/execute queue and",
            "worker plumbing beneath `/_internal/candidate-write/backup/start`",
            "public Rust backup surfaces remain GET-only read/control-plane helpers",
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
    rust_public_api_mod: str,
    rust_public_api_backup: str,
    rust_main: str,
    phase_e_execution_board: str,
    phase5_blockers: str,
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
        rust_public_api_mod,
        rust_public_api_backup,
        rust_main,
    )
    phase_e_board = audit_phase_e_execution_board(phase_e_execution_board)
    phase5 = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)

    stop_line = {
        "python_backup_owner_chain_ready": all(python_owner_chain.values()),
        "rust_backup_writer_gap_ready": all(rust_gap.values()),
        "phase_e_execution_board_ready": all(phase_e_board.values()),
        "phase5_blockers_ready": all(phase5.values()),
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
            "current Python backup owner chain, landed Rust internal primitive, Phase E "
            "execution board, top-level Phase 5 blocker wording, README index, and "
            "verification map. Backups remain blocked at internal-runtime-only status: "
            "Python still owns both manual + cron archive emission plus cleanup, the shipped "
            "API has no backup-create POST route or JobType contract, and public/manual/cron "
            "owner transfer plus rollback proof are still absent."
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
            "rust_public_api_mod": display_path(RUST_PUBLIC_API_MOD),
            "rust_public_api_backup": display_path(RUST_PUBLIC_API_BACKUP),
            "rust_main": display_path(RUST_MAIN),
            "phase_e_execution_board": display_path(PHASE_E_EXECUTION_BOARD),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "feasibility": {
            "lane": "E2 backup writer",
            "selected_candidate": "backups",
            "status": "blocked",
            "missing_primitives": [
                "manual + cron Python emitters still both call create_backup(...) plus cleanup_old_backups_if_enabled(...)",
                "no shipped public backup-create POST route or JobType.BACKUP contract exists today",
                "no public/manual/cron caller has been transferred onto the landed Rust internal backup primitive",
                "no Python stop-writing proof or rollback discoverability after a real handoff exists for backups",
            ],
            "recommended_next_slice": "land an internal backup artifact primitive first, then revisit public/manual/cron owner transfer with separate stop-writing and rollback proof",
        },
        "checks": {
            "python_backup_owner_chain": python_owner_chain,
            "rust_backup_writer_gap": rust_gap,
            "phase_e_execution_board": phase_e_board,
            "phase5_blockers": phase5,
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
        rust_public_api_mod=_read(RUST_PUBLIC_API_MOD),
        rust_public_api_backup=_read(RUST_PUBLIC_API_BACKUP),
        rust_main=_read(RUST_MAIN),
        phase_e_execution_board=_read(PHASE_E_EXECUTION_BOARD),
        phase5_blockers=_read(PHASE5_BLOCKERS),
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
