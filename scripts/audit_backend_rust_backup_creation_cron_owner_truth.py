#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKUP_SERVICE = REPO_ROOT / "backend/app/services/backup.py"
BACKUP_CATALOG = REPO_ROOT / "backend/app/services/backup_catalog.py"
TASKIQ_SCHEDULER = REPO_ROOT / "backend/app/taskiq_scheduler.py"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
PHASE3_EXECUTION_PLAN = REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"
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
        / f"backend-rust-backup-creation-cron-owner-truth-{now_utc_compact()}"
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


def audit_backup_service(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "backup_user_task_keeps_python_runtime_and_artifact_chain": _has_all(
            normalized,
            "@broker.task async def backup_user_task(",
            "path = await create_backup(db, uid, target)",
            "cleaned = cleanup_old_backups_if_enabled(uid)",
            "\"old_backups_cleaned\": cleaned",
        ),
        "backup_cron_task_keeps_python_scheduler_runtime_and_cleanup_chain": _has_all(
            normalized,
            "@broker.task async def backup_cron_task(",
            "stmt = select(User).where(User.status == \"active\")",
            "path = await create_backup(db, user.id, today)",
            "cleaned = cleanup_old_backups_if_enabled(user.id)",
            "\"old_backups_cleaned\": cleaned",
        ),
    }


def audit_backup_catalog(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "backup_catalog_keeps_python_artifact_creation_and_cleanup_helpers": _has_all(
            normalized,
            "async def create_backup(",
            "backup_path = _backup_dir(user_id) / f\"{target_date.isoformat()}.tar.gz\"",
            "await _write_archive(backup_path, user_data, _uploads_dir(user_id))",
            "def cleanup_old_backups(",
            "files = sorted(backup_dir.glob(\"*.tar.gz\"))",
        ),
    }


def audit_taskiq_scheduler(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "taskiq_scheduler_stays_python_broker_wired": _has_all(
            normalized,
            "scheduler = TaskiqScheduler(",
            "broker=broker",
            "sources=[LabelScheduleSource(broker)]",
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "route_owner_manifest_keeps_backup_route_and_scheduler_python_owned": _has_all(
            normalized,
            "| `/api/v1/data` export trigger + download (`POST /export`, `GET /export/{job_id}/download`) | hybrid (gateway exact-match → Rust) | production | hybrid (Rust public trigger/download handlers; Python router still mounted for rollback) | Rust | Rust | Python | Python |",
            "| `/api/v1/data` backup/restore/import writes (`POST /restore`, `POST /import`) | Python | production | Python | Python | Python | Python | Python |",
            "- scheduler owner = Python",
            "| full cron runtime | blocked on job semantics ADR and scheduler uniqueness proof |",
            "| backup/export/restore | storage/artifact ownership remains Python until storage ADR approval |",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "phase5_blockers_keep_backup_runtime_scheduler_storage_on_python": _has_all(
            normalized,
            "Job runtime and scheduler ownership still remain partly Python",
            "`backend/app/taskiq_scheduler.py` still defines the production",
            "`backend/app/services/backup.py` still exposes Python-owned `@broker.task`",
            "Storage / artifact ownership still remains Python",
            "`backend/app/services/backup_catalog.py` still defines the live backup,",
        ),
    }


def audit_phase3_execution_plan(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "phase3_execution_plan_closes_backup_creation_cron_as_python_stop_line": _has_all(
            normalized,
            "**backup creation / cron owner-boundary re-evaluation** is now treated as closed",
            "backup creation and cron boundaries remain explicitly Python-owned",
            "`backup_user_task` / `backup_cron_task` still own the live runtime path into backup artifact creation and cleanup",
            "TaskIQ scheduler wiring remains attached to the Python broker instead of any Rust runtime lane",
            "no backup runtime migration to Rust",
            "no backup artifact owner handoff",
            "no scheduler owner transfer",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "readme_indexes_backup_creation_cron_truth_audit": _has_all(
            execution_addendum,
            "28a. `audit_backend_rust_backup_creation_cron_owner_truth.py` now audits",
            "`backend/app/services/backup.py`",
            "`backend/app/services/backup_catalog.py`",
            "`backend/app/taskiq_scheduler.py`",
            "`route-owner-manifest-v0.md`",
            "`phase5-decommission-blockers-20260329.md`",
            "`phase3-prereq-execution-plan.md`",
            "so backup creation / cron stays grounded as Python-owned runtime, artifact, and scheduler truth rather than drifting into backup runtime handoff, artifact owner transfer, scheduler ownership transfer, or Phase 5 decommission claims.",
        ),
        "readme_keeps_backup_creation_cron_nonclaims_explicit": _has_all(
            normalized,
            "The backup creation / cron owner-boundary truth audit is **not** backup runtime migration to Rust",
            "**not** backup artifact ownership handoff",
            "**not** scheduler owner transfer",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Backup creation / cron owner-boundary truth audit")
    normalized = _normalize(section)
    return {
        "verification_indexes_backup_creation_cron_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_backup_creation_cron_owner_truth.py --artifacts-dir .omx/artifacts/backup-creation-cron-owner-truth-audit",
            "backend/app/services/backup.py",
            "backend/app/services/backup_catalog.py",
            "backend/app/taskiq_scheduler.py",
            "route-owner-manifest-v0.md",
            "phase5-decommission-blockers-20260329.md",
            "phase3-prereq-execution-plan.md",
        ),
        "verification_keeps_backup_creation_cron_stop_line": _has_all(
            section,
            "does **not** prove backup runtime migration to Rust",
            "does **not** prove backup artifact ownership handoff",
            "does **not** prove scheduler owner transfer",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }


def build_summary(
    *,
    backup_service: str,
    backup_catalog: str,
    taskiq_scheduler: str,
    route_owner_manifest: str,
    phase5_blockers: str,
    phase3_execution_plan: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, Any]:
    backup_service_checks = audit_backup_service(backup_service)
    backup_catalog_checks = audit_backup_catalog(backup_catalog)
    scheduler_checks = audit_taskiq_scheduler(taskiq_scheduler)
    manifest_checks = audit_route_owner_manifest(route_owner_manifest)
    phase5_checks = audit_phase5_blockers(phase5_blockers)
    phase3_checks = audit_phase3_execution_plan(phase3_execution_plan)
    readme_checks = audit_readme(backend_rust_readme)
    verification_checks = audit_verification_evidence(verification_evidence)

    stop_line = {
        "backup_service_ready": all(backup_service_checks.values()),
        "backup_catalog_ready": all(backup_catalog_checks.values()),
        "taskiq_scheduler_ready": all(scheduler_checks.values()),
        "route_owner_manifest_ready": all(manifest_checks.values()),
        "phase5_blockers_ready": all(phase5_checks.values()),
        "phase3_execution_plan_ready": all(phase3_checks.values()),
        "backend_rust_readme_ready": all(readme_checks.values()),
        "verification_evidence_ready": all(verification_checks.values()),
    }
    stop_line["backup_creation_cron_owner_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "backup_creation_cron_owner_truth_ready" and not ok
    ]
    if stop_line["backup_creation_cron_owner_truth_ready"]:
        conclusion = (
            "Backup creation / cron owner-boundary truth is explicit and executable "
            "across the Python backup tasks, backup artifact helpers, TaskIQ scheduler "
            "wiring, route-owner manifest, Phase 5 blocker matrix, Phase 3 execution "
            "plan stop-line, README index, and verification map. The repo keeps backup "
            "creation runtime, cleanup authority, and scheduler ownership on Python "
            "while any Rust backup-runtime or artifact handoff remains out of scope."
        )
    else:
        conclusion = (
            "Backup creation / cron owner-boundary truth still drifts across repo-facing "
            "artifacts: " + ", ".join(failing_checks) + "."
        )

    return {
        "files": {
            "backup_service": display_path(BACKUP_SERVICE),
            "backup_catalog": display_path(BACKUP_CATALOG),
            "taskiq_scheduler": display_path(TASKIQ_SCHEDULER),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "phase3_execution_plan": display_path(PHASE3_EXECUTION_PLAN),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "backup_service": backup_service_checks,
            "backup_catalog": backup_catalog_checks,
            "taskiq_scheduler": scheduler_checks,
            "route_owner_manifest": manifest_checks,
            "phase5_blockers": phase5_checks,
            "phase3_execution_plan": phase3_checks,
            "backend_rust_readme": readme_checks,
            "verification_evidence": verification_checks,
        },
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether backup creation / cron owner-boundary truth stays "
            "explicit and non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        backup_service=_read(BACKUP_SERVICE),
        backup_catalog=_read(BACKUP_CATALOG),
        taskiq_scheduler=_read(TASKIQ_SCHEDULER),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        phase3_execution_plan=_read(PHASE3_EXECUTION_PLAN),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[backup-creation-cron-owner-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["backup_creation_cron_owner_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
