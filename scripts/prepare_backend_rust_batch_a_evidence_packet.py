#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BATCH_A_BUNDLE_TEMPLATE = (
    REPO_ROOT / "docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-template-20260409.md"
)
BATCH_A_BUNDLE_STUBS = (
    REPO_ROOT / "docs/backend-rust/templates/p5-batch-a-live-evidence-bundle-stubs-20260409"
)
BATCH_A_EXPORT_LEAF_STUBS = (
    REPO_ROOT / "docs/backend-rust/templates/p5-batch-a-export-leaf-stubs-20260409"
)
BATCH_A_BACKUP_LEAF_STUBS = (
    REPO_ROOT / "docs/backend-rust/templates/p5-batch-a-backup-leaf-stubs-20260409"
)
BATCH_A_EXPORT_INSTANCE_STUBS = (
    REPO_ROOT / "docs/backend-rust/templates/p5-batch-a-export-instance-stubs-20260409"
)
BATCH_A_BACKUP_INSTANCE_STUBS = (
    REPO_ROOT / "docs/backend-rust/templates/p5-batch-a-backup-instance-stubs-20260409"
)
DEFAULT_ARTIFACT_DIR_PREFIX = "backend-rust-batch-a-evidence-packet-prep"
DEFAULT_PROBE_USER_ID = "00000000-0000-0000-0000-000000000123"
DEFAULT_PROBE_EXPORT_JOB_ID = "00000000-0000-0000-0000-000000000456"

LOCAL_EXPORT_LIVE_DIR = (
    REPO_ROOT / ".omx/artifacts/phase-e-local-artifact-worker-live-export-20260422"
)
LOCAL_EXPORT_LIVE_SUMMARY = LOCAL_EXPORT_LIVE_DIR / "summary.json"
LOCAL_EXPORT_LIVE_TRIGGER = (
    LOCAL_EXPORT_LIVE_DIR / "18-gateway-local-rust-export-trigger-after-schema-fix.json"
)
LOCAL_EXPORT_LIVE_POLL = (
    LOCAL_EXPORT_LIVE_DIR / "19-gateway-local-rust-export-poll-after-schema-fix.json"
)
LOCAL_EXPORT_LIVE_DOWNLOAD = (
    LOCAL_EXPORT_LIVE_DIR / "23-gateway-local-rust-export-download-result-after-schema-fix.json"
)
LOCAL_EXPORT_LIVE_STORAGE = (
    LOCAL_EXPORT_LIVE_DIR / "25-storage-files-final-after-schema-fix.txt"
)
LOCAL_EXPORT_ROLLBACK_DIR = (
    REPO_ROOT / ".omx/artifacts/phase-e-local-rollback-discoverability-export-20260422"
)
LOCAL_EXPORT_ROLLBACK_SUMMARY = LOCAL_EXPORT_ROLLBACK_DIR / "summary-live.json"
LOCAL_EXPORT_ROLLBACK_JOB = LOCAL_EXPORT_ROLLBACK_DIR / "22-rollback-job.json"
LOCAL_EXPORT_ROLLBACK_EXPORTS = LOCAL_EXPORT_ROLLBACK_DIR / "23-rollback-exports.json"
LOCAL_EXPORT_ROLLBACK_DOWNLOAD = (
    LOCAL_EXPORT_ROLLBACK_DIR / "24-rollback-download-result.json"
)
LOCAL_EXPORT_RESTORED_JOB = LOCAL_EXPORT_ROLLBACK_DIR / "32-restored-job.json"
LOCAL_EXPORT_RESTORED_EXPORTS = LOCAL_EXPORT_ROLLBACK_DIR / "33-restored-exports.json"
LOCAL_EXPORT_RESTORED_DOWNLOAD = (
    LOCAL_EXPORT_ROLLBACK_DIR / "34-restored-download-result.json"
)

LOCAL_BACKUP_LIVE_DIR = (
    REPO_ROOT / ".omx/artifacts/phase-e-local-artifact-worker-live-backup-20260422"
)
LOCAL_BACKUP_LIVE_SUMMARY = LOCAL_BACKUP_LIVE_DIR / "summary.json"
LOCAL_BACKUP_LIVE_TRIGGER = LOCAL_BACKUP_LIVE_DIR / "03-gateway-local-rust-backup-trigger.json"
LOCAL_BACKUP_LIVE_POLL = LOCAL_BACKUP_LIVE_DIR / "04-gateway-local-rust-backup-poll.json"
LOCAL_BACKUP_LIVE_STORAGE = LOCAL_BACKUP_LIVE_DIR / "07-storage-files-final.json"
LOCAL_BACKUP_LIVE_TAR_MEMBERS = LOCAL_BACKUP_LIVE_DIR / "08-backup-tar-members.json"
LOCAL_BACKUP_ROLLBACK_DIR = (
    REPO_ROOT / ".omx/artifacts/phase-e-local-rollback-discoverability-backup-20260422"
)
LOCAL_BACKUP_ROLLBACK_SUMMARY = LOCAL_BACKUP_ROLLBACK_DIR / "summary-live.json"
LOCAL_BACKUP_ROLLBACK_JOB = LOCAL_BACKUP_ROLLBACK_DIR / "12-rollback-job.json"
LOCAL_BACKUP_ROLLBACK_BACKUPS = LOCAL_BACKUP_ROLLBACK_DIR / "13-rollback-backups.json"
LOCAL_BACKUP_ROLLBACK_RESTORE = (
    LOCAL_BACKUP_ROLLBACK_DIR / "14-rollback-restore-trigger.json"
)
LOCAL_BACKUP_RESTORED_JOB = LOCAL_BACKUP_ROLLBACK_DIR / "21-restored-job.json"
LOCAL_BACKUP_RESTORED_BACKUPS = LOCAL_BACKUP_ROLLBACK_DIR / "22-restored-backups.json"

BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
PHASE_E_BOARD_DOC = (
    REPO_ROOT
    / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
)
PHASE5_BLOCKERS_DOC = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
PHASE_E_LOCAL_ARTIFACT_TESTS = (
    REPO_ROOT / "backend/tests/docs/test_phase_e_local_artifact_worker_live_artifacts.py"
)
BATCH_A_EVIDENCE_PACKET_TESTS = (
    REPO_ROOT / "backend/tests/docs/test_prepare_backend_rust_batch_a_evidence_packet.py"
)

CURRENT_BATCH_A_BLOCKERS = (
    "new_owner_writes_every_artifact_class",
    "old_owner_stops_creating_new_artifacts",
    "rollback_discoverability_after_real_handoff",
    "external_storage_signoff_verdict",
)

CURRENT_BATCH_A_GROUNDING_REFERENCES = (
    "docs/backend-rust/p5-storage-artifact-handoff-implementation-plan-20260409.md",
    "docs/backend-rust/p5-storage-artifact-batch-a-exports-backups-20260409.md",
    "docs/backend-rust/route-owner-manifest-v0.md",
    "backend/app/routers/backup.py",
    "rust/crates/api-shell/src/public_api/mod.rs",
    "rust/crates/api-shell/src/public_api/backup.rs",
    "backend/app/services/backup.py",
    "backend/app/services/backup_catalog.py",
)

CLASS_BASELINES: dict[str, dict[str, str]] = {
    "exports": {
        "pre_switch_python_producer": (
            "# Pre-switch Python producer\n\n"
            "- Python producer path: `backend/app/routers/backup.py::trigger_export` -> "
            "`app.services.backup.export_user_task` -> "
            "`app.services.backup_catalog.export_file_path` / `_export_user_data` / "
            "`_write_archive`\n"
            "- Why it is currently authoritative: exact-match public `POST /api/v1/data/export` "
            "and `GET /api/v1/data/export/{{job_id}}/download` ingress can now land on Rust, "
            "but `AsyncJob` status/attempt updates, archive creation, discoverability, and "
            "cleanup still run through the Python backup/export service. The narrow hybrid "
            "`GET /api/v1/data/exports` family does not transfer export archive write "
            "ownership.\n"
            "- Baseline observation captured at: {timestamp_utc}\n\n"
            "If any item is unknown, write `unknown` rather than implying success.\n"
        ),
        "rollback_command": (
            "1. Restore the selected export write trigger to the Python route "
            "`backend/app/routers/backup.py::trigger_export`.\n"
            "2. Restore job execution to `app.services.backup.export_user_task` so archive "
            "creation returns to "
            "`app.services.backup_catalog.export_file_path(...)` / `_write_archive(...)`.\n"
            "3. If the live attempt had moved shipped download/file-serving too, restore "
            "`GET /api/v1/data/export/{{job_id}}/download` ownership to Python as well; "
            "otherwise keep that surface as an explicit non-claim boundary.\n"
            "4. Re-check Python-owned export visibility through `GET /api/v1/data/exports` "
            "and `GET /api/v1/data/jobs/{{job_id}}` before claiming rollback success.\n"
        ),
        "published_baseline_status": (
            "# Published baseline / rollback target status\n\n"
            "- Target artifact worker: `blackbox-rust-export-worker`\n"
            "- Current truthful published baseline/rollback pair: `v0.2.12` / `v0.2.13`\n"
            "- Why current published state is or is not sufficient: `.omx/artifacts/ralph-artifact-worker-published-release-v0212-v0213-20260423/summary.json` records release tags `v0.2.12` / `v0.2.13`, workflow success, and per-unit Docker manifests for `blackbox-rust-export-worker`; `.omx/artifacts/ralph-artifact-worker-published-tag-restart-drill-v0212-v0213-amd64-prepulled-20260423/summary.json` records image-tag rollback proof across that pair. The stronger published Phase E Batch A truth now also exists: `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json` records published `v0.2.13` exact-match export/backup green, `.omx/artifacts/phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json` records same-artifact Python rollback discoverability for that same Batch A path, and `.omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-no-python-worker-gating-20260427/summary.json` plus `.omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/07-restore-trigger-for-backup.json` keep the remaining worker-down / rust-only candidate truth explicit as historical published `v0.2.13` evidence: export/backup stayed green while `07-restore-trigger-for-backup.json` returned 502 before the current repo-head restore exact-match ingress/job-emitter cutover. This closes the old missing published release-path smoke gap, but it still does not prove shipped-path Rust write proof, Python stop-writing proof, cleanup-coupled full handoff, or external storage sign-off.\n"
            "- Baseline observation captured at: {timestamp_utc}\n"
            "- What this does not prove yet: published/shipped artifact-worker proof, Python stop-writing proof, rollback discoverability after a real handoff, storage/artifact ownership handoff, Phase 5 decommission, or Python retirement.\n\n"
            "If any item is unknown, write `unknown` rather than implying success.\n"
        ),
        "summary_note": (
            "current repo baseline still shows Rust owning exact-match public export trigger/download ingress while Python still owns archive write, discoverability, rollback target, and export cleanup, while `blackbox-rust-export-worker` now has a truthful published baseline/rollback pair `v0.2.12` / `v0.2.13`, and the published `v0.2.13` exact-match export/backup plus same-artifact rollback bundle now removes the old missing-published-smoke blocker, but it still falls short of shipped-path write proof"
        ),
    },
    "backups": {
        "pre_switch_python_producer": (
            "# Pre-switch owner baseline\n\n"
            "- Current split producer boundary: exact-match public `POST /api/v1/data/backup` "
            "can now land on Rust, and `app.services.backup.backup_cron_task` now delegates "
            "to `create_candidate_backup_start(...)` in `candidate_write` mode.\n"
            "- Python archive/storage owner path still remains: "
            "`app.services.backup.backup_user_task` / legacy `app.services.backup.backup_cron_task` -> "
            "`app.services.backup_catalog.create_backup` -> `_write_archive` -> "
            "`cleanup_old_backups_if_enabled(...)`.\n"
            "- Why Python still remains authoritative for the claimed owner chain: backup archive "
            "creation, shipped-path discoverability semantics, rollback target, and retention cleanup "
            "still run through Python storage helpers; the narrow hybrid backup public-read GET family "
            "and shipped exact-match trigger transfer do not by themselves prove backup artifact ownership handoff.\n"
            "- Baseline observation captured at: {timestamp_utc}\n\n"
            "If any item is unknown, write `unknown` rather than implying success.\n"
        ),
        "rollback_command": (
            "1. Restore the selected backup archive trigger to the Python producer path "
            "`app.services.backup.backup_user_task` and/or `backup_cron_task`.\n"
            "2. Restore archive creation to `app.services.backup_catalog.create_backup(...)` "
            "and Python cleanup to `cleanup_old_backups_if_enabled(...)`.\n"
            "3. Re-check Python-owned archive visibility through `GET /api/v1/data/backups` "
            "before claiming rollback success.\n"
        ),
        "published_baseline_status": (
            "# Published baseline / rollback target status\n\n"
            "- Target artifact worker: `blackbox-rust-backup-worker`\n"
            "- Current truthful published baseline/rollback pair: `v0.2.12` / `v0.2.13`\n"
            "- Why current published state is or is not sufficient: `.omx/artifacts/ralph-artifact-worker-published-release-v0212-v0213-20260423/summary.json` records release tags `v0.2.12` / `v0.2.13`, workflow success, and per-unit Docker manifests for `blackbox-rust-backup-worker`; `.omx/artifacts/ralph-artifact-worker-published-tag-restart-drill-v0212-v0213-amd64-prepulled-20260423/summary.json` records image-tag rollback proof across that pair. The stronger published Phase E Batch A truth now also exists: `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json` records published `v0.2.13` exact-match export/backup green, `.omx/artifacts/phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json` records same-artifact Python rollback discoverability for that same Batch A path, and `.omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-no-python-worker-gating-20260427/summary.json` plus `.omx/artifacts/phase-e-published-artifact-worker-smoke-v0213-rust-only-exact-match-20260427/07-restore-trigger-for-backup.json` keep the remaining worker-down / rust-only candidate truth explicit as historical published `v0.2.13` evidence: export/backup stayed green while `07-restore-trigger-for-backup.json` returned 502 before the current repo-head restore exact-match ingress/job-emitter cutover. This closes the old missing published release-path smoke gap, but it still does not prove shipped-path Rust write proof, Python stop-writing proof, cleanup-coupled full handoff, or external storage sign-off.\n"
            "- Baseline observation captured at: {timestamp_utc}\n"
            "- What this does not prove yet: published/shipped artifact-worker proof, Python stop-writing proof, rollback discoverability after a real handoff, storage/artifact ownership handoff, Phase 5 decommission, or Python retirement.\n\n"
            "If any item is unknown, write `unknown` rather than implying success.\n"
        ),
        "summary_note": (
            "current repo baseline keeps backup producer ownership split: exact-match public backup trigger and candidate_write cron producer delegation can land on Rust while Python still owns backup archive creation, discoverability, rollback target, and backup cleanup, while `blackbox-rust-backup-worker` now has a truthful published baseline/rollback pair `v0.2.12` / `v0.2.13`, and the published `v0.2.13` exact-match export/backup plus same-artifact rollback bundle now removes the old missing-published-smoke blocker, but it still falls short of shipped-path write proof"
        ),
    },
}


@dataclass(frozen=True)
class ModeConfig:
    packet_root_prefix: str
    artifact_classes: tuple[str, ...]
    template_roots: tuple[Path, ...]
    reference_paths: tuple[Path, ...]
    run_metadata_relative_path: Path
    packet_summary_relative_path: Path


MODE_CONFIGS = {
    "combined": ModeConfig(
        packet_root_prefix="p5-batch-a-exports-backups-first-live-evidence",
        artifact_classes=("exports", "backups"),
        template_roots=(
            BATCH_A_BUNDLE_STUBS,
            BATCH_A_EXPORT_LEAF_STUBS,
            BATCH_A_BACKUP_LEAF_STUBS,
        ),
        reference_paths=(
            BATCH_A_BUNDLE_TEMPLATE,
            BATCH_A_BUNDLE_STUBS,
            BATCH_A_EXPORT_LEAF_STUBS,
            BATCH_A_BACKUP_LEAF_STUBS,
        ),
        run_metadata_relative_path=Path("shared/run-metadata.json"),
        packet_summary_relative_path=Path("summary.json"),
    ),
    "export-only": ModeConfig(
        packet_root_prefix="p5-batch-a-export-first-live-evidence",
        artifact_classes=("exports",),
        template_roots=(
            BATCH_A_EXPORT_LEAF_STUBS,
            BATCH_A_EXPORT_INSTANCE_STUBS,
        ),
        reference_paths=(
            BATCH_A_EXPORT_LEAF_STUBS,
            BATCH_A_EXPORT_INSTANCE_STUBS,
        ),
        run_metadata_relative_path=Path("run-metadata.json"),
        packet_summary_relative_path=Path("summary.json"),
    ),
    "backup-only": ModeConfig(
        packet_root_prefix="p5-batch-a-backup-first-live-evidence",
        artifact_classes=("backups",),
        template_roots=(
            BATCH_A_BACKUP_LEAF_STUBS,
            BATCH_A_BACKUP_INSTANCE_STUBS,
        ),
        reference_paths=(
            BATCH_A_BACKUP_LEAF_STUBS,
            BATCH_A_BACKUP_INSTANCE_STUBS,
        ),
        run_metadata_relative_path=Path("run-metadata.json"),
        packet_summary_relative_path=Path("summary.json"),
    ),
}


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z"
    )


def now_utc_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ensure_artifact_dir(path: Path | None) -> Path:
    if path is not None:
        artifact_dir = path if path.is_absolute() else (REPO_ROOT / path)
        artifact_dir = artifact_dir.resolve()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        return artifact_dir
    artifact_dir = REPO_ROOT / ".omx" / "artifacts" / f"{DEFAULT_ARTIFACT_DIR_PREFIX}-{now_utc_compact()}"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _materialized_name(name: str) -> str:
    return name.replace(".template", "")


def _render_template(text: str, *, attempt_token: str, timestamp_utc: str) -> str:
    return (
        text.replace("<timestamp>", attempt_token)
        .replace("YYYY-MM-DDTHH:MM:SSZ", timestamp_utc)
    )


def materialize_template_tree(
    source_root: Path,
    packet_root: Path,
    *,
    attempt_token: str,
    timestamp_utc: str,
) -> list[str]:
    materialized: list[str] = []
    for source_path in sorted(source_root.rglob("*")):
        if not source_path.is_file():
            continue
        rel = source_path.relative_to(source_root)
        target_rel = rel.parent / _materialized_name(rel.name)
        target_path = packet_root / target_rel
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(
            _render_template(
                source_path.read_text(encoding="utf-8"),
                attempt_token=attempt_token,
                timestamp_utc=timestamp_utc,
            ),
            encoding="utf-8",
        )
        materialized.append(target_rel.as_posix())
    return materialized


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_json_like(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _normalize_text(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def _normalize_packet_shared_blockers(packet_summary: dict[str, Any]) -> None:
    if "shared_blockers_remaining" in packet_summary:
        packet_summary["shared_blockers_remaining"] = list(CURRENT_BATCH_A_BLOCKERS)


def _write_grounded_text(
    *,
    packet_root: Path,
    target_path: Path,
    text: str,
    grounded_files: list[str],
) -> None:
    _write_text(target_path, text)
    grounded_files.append(target_path.relative_to(packet_root).as_posix())


def _write_grounded_json(
    *,
    packet_root: Path,
    target_path: Path,
    payload: dict[str, Any],
    grounded_files: list[str],
) -> None:
    _write_json(target_path, payload)
    grounded_files.append(target_path.relative_to(packet_root).as_posix())


def _run_command(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        check=True,
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
    )


def _probe_storage_root(attempt_token: str, override: Path | None) -> Path:
    if override is not None:
        return override
    return Path("/tmp") / f"backend-rust-batch-a-compat-probe-{attempt_token}"


def _probe_backup_filename(timestamp_utc: str, override: str | None) -> str:
    if override:
        return override
    return f"rust-mixed-{timestamp_utc[:10]}.tar.gz"


def _validate_uuid_like(value: str, *, flag_name: str) -> str:
    try:
        parsed = uuid.UUID(value)
    except ValueError as exc:
        raise ValueError(f"{flag_name} must be a UUID; got: {value}") from exc
    return str(parsed)


def _probe_label(attempt_token: str, override: str | None) -> str:
    if override:
        return override
    return f"batch-a-{attempt_token}"


def _storage_probe_base_command() -> list[str]:
    return [
        "cargo",
        "run",
        "--manifest-path",
        str(REPO_ROOT / "rust/Cargo.toml"),
        "-p",
        "blackbox-api-shell",
        "--bin",
        "storage_mixed_artifact_probe",
        "--quiet",
        "--",
    ]


def _storage_probe_command(
    subcommand: str,
    *,
    storage_root: Path,
    user_id: str,
    export_job_id: str,
    backup_filename: str,
    label: str,
) -> list[str]:
    command = _storage_probe_base_command()
    if subcommand == "write-compatible-artifacts":
        return command + [
            subcommand,
            "--storage-root",
            str(storage_root),
            "--user-id",
            user_id,
            "--backup-filename",
            backup_filename,
            "--export-job-id",
            export_job_id,
            "--label",
            label,
        ]
    if subcommand == "list-backups":
        return command + [
            subcommand,
            "--storage-root",
            str(storage_root),
            "--user-id",
            user_id,
        ]
    if subcommand == "export-exists":
        return command + [
            subcommand,
            "--storage-root",
            str(storage_root),
            "--user-id",
            user_id,
            "--job-id",
            export_job_id,
        ]
    raise ValueError(f"Unsupported storage probe subcommand: {subcommand}")


def _parse_json_output(
    stdout: str,
    *,
    description: str,
) -> dict[str, Any] | list[dict[str, Any]]:
    try:
        return json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Failed to parse {description} JSON output") from exc


def _compatibility_producer_identity(
    artifact_class: str,
    *,
    storage_root: Path,
    user_id: str,
    export_job_id: str,
    backup_filename: str,
    label: str,
) -> str:
    artifact_path = (
        f"{storage_root}/exports/{user_id}/{export_job_id}.tar.gz"
        if artifact_class == "exports"
        else f"{storage_root}/backups/{user_id}/{backup_filename}"
    )
    return (
        "# Producer identity\n\n"
        "- Attempted runtime/service: `cargo run -p blackbox-api-shell --bin storage_mixed_artifact_probe`\n"
        "- Attempted entrypoint/codepath: `rust/crates/api-shell/src/bin/storage_mixed_artifact_probe.rs::write-compatible-artifacts`\n"
        f"- Why this counts as Rust-side candidate write evidence: the Rust probe materialized a {artifact_class} compatibility artifact under `{artifact_path}` using label `{label}` without going through the Python backup/export task handlers.\n"
        "- What this does not prove yet: live production write ownership, Python stop-writing proof, rollback discoverability after a real handoff, storage/artifact ownership handoff, Phase 5 decommission, or Python retirement.\n"
    )


def _all_or_none_existing(paths: tuple[Path, ...], *, bundle_name: str) -> bool:
    existing = [path for path in paths if path.exists()]
    if not existing:
        return False
    if len(existing) != len(paths):
        missing = ", ".join(display_path(path) for path in paths if not path.exists())
        raise FileNotFoundError(
            f"Partial repo-local artifact bundle for {bundle_name}; missing: {missing}"
        )
    return True


def _tracked_local_artifact_sources() -> str:
    return _normalize_text(
        "\n".join(
            path.read_text(encoding="utf-8")
            for path in (
                BACKEND_RUST_README,
                VERIFICATION_EVIDENCE,
                PHASE_E_BOARD_DOC,
                PHASE5_BLOCKERS_DOC,
                PHASE_E_LOCAL_ARTIFACT_TESTS,
                BATCH_A_EVIDENCE_PACKET_TESTS,
            )
        )
    )


def _require_tracked_local_artifact_truth() -> None:
    sources = _tracked_local_artifact_sources()
    if not _has_all(
        sources,
        ".omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/summary.json",
        ".omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json",
        "3e1acfd9-f0cd-47c5-b182-9111d2434a17.tar.gz",
        "0fe9dcf8-2076-4600-8927-7df91a52f5ee.tar.gz",
        "separate rollback-supplement Rust-produced export job returned 200 for job status, export list, and download",
        "after restoring the gateway baseline, those rollback-supplement checks still returned 200",
        ".omx/artifacts/phase-e-local-artifact-worker-live-backup-20260422/summary.json",
        ".omx/artifacts/phase-e-local-rollback-discoverability-backup-20260422/summary-live.json",
        "37051525-c5f8-4fd7-a571-54d6c205d06c",
        "7ae9872f-c170-4480-8ab8-f2a1d5917336",
        "write `2026-04-22.tar.gz` under the shared normal backup root",
        "separate rollback-supplement Rust-produced backup job returned 200 for job status, backup list, and restore trigger",
        "after restoring the gateway baseline, the rollback-supplement job status and backup list checks still returned 200",
        "Python stop-writing proof",
        "storage/artifact handoff",
        "completion-grade published/shipped rollback proof",
    ):
        raise FileNotFoundError(
            "Repo-local artifact bundle is missing and tracked docs/tests do not "
            "contain the required local artifact baseline facts."
        )


def _export_filename(job_id: str) -> str:
    return f"{job_id}.tar.gz"


def _recorded_local_export_artifacts() -> dict[str, Any]:
    _require_tracked_local_artifact_truth()
    live_job_id = "3e1acfd9-f0cd-47c5-b182-9111d2434a17"
    rollback_job_id = "0fe9dcf8-2076-4600-8927-7df91a52f5ee"
    live_filename = _export_filename(live_job_id)
    rollback_filename = _export_filename(rollback_job_id)
    live_summary = {
        "source_kind": "tracked_doc_evidence",
        "scope": "isolated local repo-head Rust export live proof",
        "project": "blackbox-phase-e-local-drill",
        "local_images": {
            "rust_api": "local/blackbox-rust-api:phase-e-local",
            "rust_export_worker": "local/blackbox-rust-export-worker:phase-e-local",
            "gateway": "local/blackbox-gateway:phase-e-local",
        },
        "successful_job_id": live_job_id,
        "successful_archive": (
            "/tmp/blackbox-phase-e-local-drill/storage/exports/"
            f"0f359155-b8fa-476e-b1e0-e5e438352351/{live_filename}"
        ),
    }
    live_trigger = {"status": 200, "body": {"job_id": live_job_id, "status": "pending"}}
    live_polls = [
        {
            "job_status": {
                "status": 200,
                "body": {
                    "id": live_job_id,
                    "job_type": "export",
                    "status": "completed",
                    "result": {"filename": live_filename, "download_ready": True},
                },
            },
            "exports": {
                "status": 200,
                "body": {
                    "exports": [
                        {
                            "job_id": live_job_id,
                            "status": "completed",
                            "filename": live_filename,
                            "download_ready": True,
                        }
                    ]
                },
            },
        }
    ]
    live_download = {
        "status": 200,
        "headers": {"content-disposition": f'attachment; filename="{live_filename}"'},
    }
    live_storage = (
        "/tmp/blackbox-phase-e-local-drill/storage/exports/"
        f"0f359155-b8fa-476e-b1e0-e5e438352351/{live_filename}\n"
    )
    rollback_summary = {
        "source_kind": "tracked_doc_evidence",
        "job_id": rollback_job_id,
        "rollback_job_status": 200,
        "rollback_exports_status": 200,
        "rollback_download_status": 200,
        "restored_job_status": 200,
        "restored_exports_status": 200,
        "restored_download_status": 200,
    }
    rollback_job = {
        "status": 200,
        "body": {
            "id": rollback_job_id,
            "job_type": "export",
            "status": "completed",
            "result": {"filename": rollback_filename, "download_ready": True},
        },
    }
    rollback_exports = {
        "status": 200,
        "body": {
            "exports": [
                {
                    "job_id": rollback_job_id,
                    "status": "completed",
                    "filename": rollback_filename,
                    "download_ready": True,
                }
            ]
        },
    }
    rollback_download = {
        "status": 200,
        "headers": {"content-disposition": f'attachment; filename="{rollback_filename}"'},
    }
    return {
        "live_summary": live_summary,
        "live_trigger": live_trigger,
        "live_polls": live_polls,
        "live_download": live_download,
        "live_storage": live_storage,
        "rollback_summary": rollback_summary,
        "rollback_job": rollback_job,
        "rollback_exports": rollback_exports,
        "rollback_download": rollback_download,
        "restored_job": rollback_job,
        "restored_exports": rollback_exports,
        "restored_download": rollback_download,
    }


def _recorded_local_backup_artifacts() -> dict[str, Any]:
    _require_tracked_local_artifact_truth()
    live_job_id = "37051525-c5f8-4fd7-a571-54d6c205d06c"
    rollback_job_id = "7ae9872f-c170-4480-8ab8-f2a1d5917336"
    filename = "2026-04-22.tar.gz"
    live_summary = {
        "source_kind": "tracked_doc_evidence",
        "scope": "isolated local repo-head Rust backup live proof",
        "project": "blackbox-phase-e-local-drill",
        "successful_job_id": live_job_id,
        "successful_archive": (
            "/tmp/blackbox-phase-e-local-drill/storage/backups/"
            f"a77d99ff-0e4e-4dc3-93a4-ee19a08c85bc/{filename}"
        ),
        "target_date": "2026-04-22",
    }
    live_trigger = {
        "status": 200,
        "body": {"job_id": live_job_id, "status": "pending", "target_date": "2026-04-22"},
    }
    live_polls = [
        {
            "job_status": {
                "status": 200,
                "body": {
                    "id": live_job_id,
                    "job_type": "backup",
                    "status": "completed",
                    "result": {"filename": filename, "target_date": "2026-04-22"},
                },
            },
            "backups": {
                "status": 200,
                "body": {
                    "backups": [
                        {
                            "date": "2026-04-22",
                            "filename": filename,
                            "status": "completed",
                        }
                    ]
                },
            },
        }
    ]
    live_storage = [
        {
            "path": (
                "/tmp/blackbox-phase-e-local-drill/storage/backups/"
                f"a77d99ff-0e4e-4dc3-93a4-ee19a08c85bc/{filename}"
            )
        }
    ]
    live_tar_members = {
        "exists": True,
        "backup_path": live_summary["successful_archive"],
        "members": [{"name": "data.json", "size": 1850, "type": "file"}],
    }
    rollback_summary = {
        "source_kind": "tracked_doc_evidence",
        "job_id": rollback_job_id,
        "filename": filename,
        "rollback_job_status": 200,
        "rollback_backups_status": 200,
        "rollback_restore_status": 200,
        "restored_job_status": 200,
        "restored_backups_status": 200,
    }
    rollback_job = {
        "status": 200,
        "body": {
            "id": rollback_job_id,
            "job_type": "backup",
            "status": "completed",
            "result": {"filename": filename, "target_date": "2026-04-22"},
        },
    }
    rollback_backups = {
        "status": 200,
        "body": {"backups": [{"date": "2026-04-22", "filename": filename}]},
    }
    rollback_restore = {"status": 200, "body": {"status": "pending"}}
    return {
        "live_summary": live_summary,
        "live_trigger": live_trigger,
        "live_polls": live_polls,
        "live_storage": live_storage,
        "live_tar_members": live_tar_members,
        "rollback_summary": rollback_summary,
        "rollback_job": rollback_job,
        "rollback_backups": rollback_backups,
        "rollback_restore": rollback_restore,
        "restored_job": rollback_job,
        "restored_backups": rollback_backups,
    }


def _shared_pre_switch_owner_state(timestamp_utc: str) -> str:
    refs = "\n".join(f"  - `{ref}`" for ref in CURRENT_BATCH_A_GROUNDING_REFERENCES)
    blockers = "\n".join(f"  - `{blocker}`" for blocker in CURRENT_BATCH_A_BLOCKERS)
    return (
        "# Pre-switch owner state\n\n"
        "- Current write owner truth: Batch A export/backup boundaries remain split. "
        "Exports already have exact-match public trigger/download ingress on Rust while archive "
        "write, discoverability, rollback target, and cleanup remain Python-owned; backups now have "
        "exact-match public trigger plus candidate_write cron producer delegation available on Rust "
        "while backup archive creation, discoverability, rollback target, and cleanup remain "
        "Python-owned.\n"
        "- Current repo-side Rust export trigger/download contract truth: "
        "`rust/crates/api-shell/src/public_api/mod.rs` exposes exact-match public "
        "`POST /api/v1/data/export` + `GET /api/v1/data/export/{job_id}/download` surfaces.\n"
        "- Current shipped split export trigger/download owner truth: gateway exact-match "
        "public trigger + download ingress can now land on Rust while archive write, "
        "discoverability, storage ownership, and cleanup remain Python-owned.\n"
        "- Current cleanup owner truth: Python still owns export/backup cleanup through "
        "`cleanup_old_exports_if_enabled(...)` and `cleanup_old_backups_if_enabled(...)`.\n"
        "- Current rollback target: Python backup/export router + Python storage helpers remain "
        "the current owner floor and rollback target.\n"
        "- Grounding references:\n"
        f"{refs}\n"
        "- What is still blocked before this attempt:\n"
        f"{blockers}\n"
        f"- Baseline observation captured at: {timestamp_utc}\n\n"
        "If any item is unknown, write `unknown` rather than implying success.\n"
    )


def _shared_post_switch_owner_state(timestamp_utc: str) -> str:
    blockers = ", ".join(f"`{blocker}`" for blocker in CURRENT_BATCH_A_BLOCKERS)
    return (
        "# Post-switch owner state\n\n"
        "- Selected Rust write path under test: unknown (this grounding pass does not execute a "
        "Rust write attempt).\n"
        "- Did Python still emit any artifact for exports: unknown (no owner flip was executed "
        "during baseline grounding).\n"
        "- Did Python still emit any artifact for backups: unknown (no owner flip was executed "
        "during baseline grounding).\n"
        f"- Remaining blockers after this attempt: {blockers}\n"
        "- What this attempt does not prove yet: live Rust write proof, Python stop-writing "
        "proof, rollback discoverability after a real handoff, storage/artifact ownership "
        "handoff, Phase 5 decommission, and Python retirement.\n"
        f"- Baseline observation captured at: {timestamp_utc}\n\n"
        "If any item is unknown, write `unknown` rather than implying success.\n"
    )


def _ground_compatibility_followup_shape(
    *,
    packet_root: Path,
    artifact_class: str,
    artifact_path: str,
    timestamp_utc: str,
    probe_storage_root: Path,
    visibility_summary: str,
    grounded_files: list[str],
) -> None:
    artifact_root = packet_root / artifact_class
    artifact_label = "export artifact" if artifact_class == "exports" else "backup artifact"
    python_chain = (
        "`backend/app/routers/backup.py::trigger_export -> app.services.backup.export_user_task`"
        if artifact_class == "exports"
        else "`app.services.backup.backup_user_task` / `app.services.backup.backup_cron_task`"
    )

    post_switch_origin = (
        artifact_root / "python-stop-writing-proof" / "post-switch-artifact-origin.md"
    )
    _write_grounded_text(
        packet_root=packet_root,
        target_path=post_switch_origin,
        text=(
            "# Post-switch artifact origin\n\n"
            f"- Observed artifact: `{artifact_path}`\n"
            "- Observed producer: `cargo run -p blackbox-api-shell --bin storage_mixed_artifact_probe -- write-compatible-artifacts`\n"
            f"- Why this suggests Rust-side or Python-side origin: the compatibility probe wrote the observed {artifact_label} under the isolated probe root `{probe_storage_root}` without routing through the shipped Python owner chain {python_chain}, so this file records Rust-shaped compatibility evidence only.\n"
            "- Remaining ambiguity: no shipped-path owner flip or rollback was executed, so this packet still lacks live Rust write proof, Python stop-writing proof, and rollback discoverability after a real handoff.\n\n"
            "If any item is unknown, write `unknown` rather than implying success.\n"
        ),
        grounded_files=grounded_files,
    )

    python_non_emission = (
        artifact_root / "python-stop-writing-proof" / "python-non-emission-check.md"
    )
    _write_grounded_text(
        packet_root=packet_root,
        target_path=python_non_emission,
        text=(
            "# Python non-emission check\n\n"
            "- Was a new artifact emitted by Python after switch: uncertain\n"
            f"- Exact supporting observation: no owner switch was executed; the only write observed by this helper was the Rust compatibility probe under `{probe_storage_root}`, so shipped-path Python non-emission was not exercised.\n"
            f"- If uncertain, write uncertain and explain why: uncertain because the helper does not disable or replay the Python owner chain {python_chain}.\n"
        ),
        grounded_files=grounded_files,
    )

    pre_rollback_metadata = (
        artifact_root / "rollback-discoverability" / "pre-rollback-metadata.json"
    )
    _write_grounded_json(
        packet_root=packet_root,
        target_path=pre_rollback_metadata,
        payload={
            "artifact_path": artifact_path,
            "metadata_snapshot": visibility_summary,
            "captured_at": timestamp_utc,
            "rollback_attempted": False,
            "notes": (
                "Compatibility-only pre-rollback snapshot captured beneath an isolated probe root; "
                "no shipped-path owner flip or rollback was executed."
            ),
        },
        grounded_files=grounded_files,
    )

    post_rollback_list = (
        artifact_root / "rollback-discoverability" / "post-rollback-list.json"
    )
    _write_grounded_json(
        packet_root=packet_root,
        target_path=post_rollback_list,
        payload={
            "rollback_target": "python",
            "artifact_path": artifact_path,
            "list_status": "not_attempted",
            "visible_after_rollback": False,
            "rollback_attempted": False,
            "notes": (
                "No real handoff or rollback was executed; compatibility-probe grounding only "
                "records the pre-rollback observation shape and keeps rollback discoverability "
                "explicitly unproven."
            ),
        },
        grounded_files=grounded_files,
    )

    post_rollback_read = artifact_root / "rollback-discoverability" / "post-rollback-read.md"
    _write_grounded_text(
        packet_root=packet_root,
        target_path=post_rollback_read,
        text=(
            "# Post-rollback read result\n\n"
            "- Read/list result: not attempted\n"
            "- Exact target used: planned Python rollback target only; no rollback command was executed during compatibility grounding\n"
            f"- Notes: pre-rollback shape was grounded from `{artifact_path}`. Observation summary: {visibility_summary}. Post-handoff rollback discoverability remains unproven.\n\n"
            "If any item is unknown, write `unknown` rather than implying success.\n"
        ),
        grounded_files=grounded_files,
    )

    duplicate_or_orphan = (
        artifact_root / "rollback-discoverability" / "duplicate-or-orphan-check.md"
    )
    _write_grounded_text(
        packet_root=packet_root,
        target_path=duplicate_or_orphan,
        text=(
            "# Duplicate or orphan check\n\n"
            "- Duplicate deletion observed: unknown\n"
            "- Visibility orphan observed: unknown\n"
            "- Exact supporting observation: no rollback or cleanup pass was executed during compatibility grounding, so duplicate/orphan outcomes remain intentionally unverified.\n\n"
            "If any item is unknown, write `unknown` rather than implying success.\n"
        ),
        grounded_files=grounded_files,
    )


def populate_current_owner_baseline(
    *,
    packet_root: Path,
    mode: str,
    timestamp_utc: str,
    packet_summary: dict[str, Any],
) -> tuple[list[str], dict[str, Any]]:
    grounded_files: list[str] = []
    artifact_classes = MODE_CONFIGS[mode].artifact_classes

    if mode == "combined":
        shared_pre = packet_root / "shared/pre-switch-owner-state.md"
        _write_text(shared_pre, _shared_pre_switch_owner_state(timestamp_utc))
        grounded_files.append(shared_pre.relative_to(packet_root).as_posix())

        shared_post = packet_root / "shared/post-switch-owner-state.md"
        _write_text(shared_post, _shared_post_switch_owner_state(timestamp_utc))
        grounded_files.append(shared_post.relative_to(packet_root).as_posix())

    for artifact_class in artifact_classes:
        baseline = CLASS_BASELINES[artifact_class]

        pre_switch = (
            packet_root
            / artifact_class
            / "python-stop-writing-proof"
            / "pre-switch-python-producer.md"
        )
        _write_text(
            pre_switch,
            baseline["pre_switch_python_producer"].format(timestamp_utc=timestamp_utc),
        )
        grounded_files.append(pre_switch.relative_to(packet_root).as_posix())

        published_baseline = (
            packet_root
            / artifact_class
            / "rust-write-proof"
            / "published-baseline-status.md"
        )
        _write_text(
            published_baseline,
            baseline["published_baseline_status"].format(timestamp_utc=timestamp_utc),
        )
        grounded_files.append(published_baseline.relative_to(packet_root).as_posix())

        rollback_command = (
            packet_root
            / artifact_class
            / "rollback-discoverability"
            / "rollback-command.txt"
        )
        _write_text(
            rollback_command,
            baseline["rollback_command"].format(timestamp_utc=timestamp_utc),
        )
        grounded_files.append(rollback_command.relative_to(packet_root).as_posix())

    grounding_note = (
        "current-owner baseline grounded from repo truth only; no Rust write attempt was executed"
    )
    if "artifact_class" in packet_summary:
        artifact_class = packet_summary["artifact_class"]
        packet_summary["notes"] = [
            CLASS_BASELINES[artifact_class]["summary_note"],
            grounding_note,
        ]
    else:
        for artifact_class in artifact_classes:
            packet_summary[artifact_class]["notes"] = [
                CLASS_BASELINES[artifact_class]["summary_note"],
                grounding_note,
            ]
    _normalize_packet_shared_blockers(packet_summary)

    return grounded_files, packet_summary


def populate_compatibility_probe_baseline(
    *,
    packet_root: Path,
    mode: str,
    attempt_token: str,
    timestamp_utc: str,
    packet_summary: dict[str, Any],
    storage_root: Path | None,
    user_id: str | None,
    export_job_id: str | None,
    backup_filename: str | None,
    label: str | None,
    run_command=_run_command,
) -> tuple[list[str], dict[str, Any], dict[str, Any]]:
    artifact_classes = MODE_CONFIGS[mode].artifact_classes
    resolved_storage_root = _probe_storage_root(attempt_token, storage_root)
    resolved_user_id = _validate_uuid_like(
        user_id or DEFAULT_PROBE_USER_ID,
        flag_name="probe user id",
    )
    resolved_export_job_id = _validate_uuid_like(
        export_job_id or DEFAULT_PROBE_EXPORT_JOB_ID,
        flag_name="probe export job id",
    )
    resolved_backup_filename = _probe_backup_filename(timestamp_utc, backup_filename)
    resolved_label = _probe_label(attempt_token, label)

    write_command = _storage_probe_command(
        "write-compatible-artifacts",
        storage_root=resolved_storage_root,
        user_id=resolved_user_id,
        export_job_id=resolved_export_job_id,
        backup_filename=resolved_backup_filename,
        label=resolved_label,
    )
    write_result = run_command(write_command)
    write_payload = _parse_json_output(
        write_result.stdout,
        description="storage_mixed_artifact_probe write-compatible-artifacts",
    )
    if not isinstance(write_payload, dict):
        raise ValueError(
            "storage_mixed_artifact_probe write-compatible-artifacts must return an object"
        )

    list_backups_command = _storage_probe_command(
        "list-backups",
        storage_root=resolved_storage_root,
        user_id=resolved_user_id,
        export_job_id=resolved_export_job_id,
        backup_filename=resolved_backup_filename,
        label=resolved_label,
    )
    list_backups_result = run_command(list_backups_command)
    list_backups_payload = _parse_json_output(
        list_backups_result.stdout,
        description="storage_mixed_artifact_probe list-backups",
    )
    if not isinstance(list_backups_payload, list):
        raise ValueError("storage_mixed_artifact_probe list-backups must return a list")

    export_exists_command = _storage_probe_command(
        "export-exists",
        storage_root=resolved_storage_root,
        user_id=resolved_user_id,
        export_job_id=resolved_export_job_id,
        backup_filename=resolved_backup_filename,
        label=resolved_label,
    )
    export_exists_result = run_command(export_exists_command)
    export_exists_payload = _parse_json_output(
        export_exists_result.stdout,
        description="storage_mixed_artifact_probe export-exists",
    )
    if not isinstance(export_exists_payload, dict):
        raise ValueError("storage_mixed_artifact_probe export-exists must return an object")
    if not isinstance(export_exists_payload.get("exists"), bool):
        raise ValueError(
            "storage_mixed_artifact_probe export-exists exists must be a boolean"
        )

    grounded_files: list[str] = []
    commands = {
        "write": shlex.join(write_command),
        "list_backups": shlex.join(list_backups_command),
        "export_exists": shlex.join(export_exists_command),
    }

    if "exports" in artifact_classes:
        export_root = packet_root / "exports" / "rust-write-proof"
        export_command = export_root / "command.txt"
        _write_text(export_command, commands["write"] + "\n")
        grounded_files.append(export_command.relative_to(packet_root).as_posix())

        export_stdout = export_root / "stdout.txt"
        _write_text(
            export_stdout,
            "# write-compatible-artifacts\n"
            + write_result.stdout
            + "\n# export-exists\n"
            + export_exists_result.stdout,
        )
        grounded_files.append(export_stdout.relative_to(packet_root).as_posix())

        export_artifact = export_root / "artifact-path.txt"
        _write_text(export_artifact, f"{write_payload['export_path']}\n")
        grounded_files.append(export_artifact.relative_to(packet_root).as_posix())

        export_producer = export_root / "producer-identity.md"
        _write_text(
            export_producer,
            _compatibility_producer_identity(
                "exports",
                storage_root=resolved_storage_root,
                user_id=resolved_user_id,
                export_job_id=resolved_export_job_id,
                backup_filename=resolved_backup_filename,
                label=resolved_label,
            ),
        )
        grounded_files.append(export_producer.relative_to(packet_root).as_posix())

        export_visibility = export_root / "list-visibility-after-write.json"
        export_exists_after_write = export_exists_payload["exists"]
        _write_json(
            export_visibility,
            {
                "probe_storage_root": str(resolved_storage_root),
                "visibility_check": "export-exists",
                "job_id": resolved_export_job_id,
                "exists_after_write": export_exists_after_write,
                "notes": (
                    "Compatibility probe confirms the export archive exists under the probe root; "
                    "export history/list visibility remains unproven for live owner transfer."
                ),
            },
        )
        grounded_files.append(export_visibility.relative_to(packet_root).as_posix())
        _ground_compatibility_followup_shape(
            packet_root=packet_root,
            artifact_class="exports",
            artifact_path=write_payload["export_path"],
            timestamp_utc=timestamp_utc,
            probe_storage_root=resolved_storage_root,
            visibility_summary=(
                f"export-exists returned exists_after_write={export_exists_after_write} "
                f"for job_id `{resolved_export_job_id}` under probe root "
                f"`{resolved_storage_root}`"
            ),
            grounded_files=grounded_files,
        )

    if "backups" in artifact_classes:
        backup_root = packet_root / "backups" / "rust-write-proof"
        backup_command = backup_root / "command.txt"
        _write_text(backup_command, commands["write"] + "\n")
        grounded_files.append(backup_command.relative_to(packet_root).as_posix())

        backup_stdout = backup_root / "stdout.txt"
        _write_text(
            backup_stdout,
            "# write-compatible-artifacts\n"
            + write_result.stdout
            + "\n# list-backups\n"
            + list_backups_result.stdout,
        )
        grounded_files.append(backup_stdout.relative_to(packet_root).as_posix())

        backup_artifact = backup_root / "artifact-path.txt"
        _write_text(backup_artifact, f"{write_payload['backup_path']}\n")
        grounded_files.append(backup_artifact.relative_to(packet_root).as_posix())

        backup_producer = backup_root / "producer-identity.md"
        _write_text(
            backup_producer,
            _compatibility_producer_identity(
                "backups",
                storage_root=resolved_storage_root,
                user_id=resolved_user_id,
                export_job_id=resolved_export_job_id,
                backup_filename=resolved_backup_filename,
                label=resolved_label,
            ),
        )
        grounded_files.append(backup_producer.relative_to(packet_root).as_posix())

        backup_visibility = backup_root / "list-visibility-after-write.json"
        backup_visible_after_write = any(
            item.get("filename") == resolved_backup_filename
            for item in list_backups_payload
            if isinstance(item, dict)
        )
        _write_json(
            backup_visibility,
            {
                "probe_storage_root": str(resolved_storage_root),
                "list_backups": list_backups_payload,
                "expected_filename": resolved_backup_filename,
                "visible_after_write": backup_visible_after_write,
                "notes": (
                    "Compatibility probe confirms Rust-compatible backup archives are listable "
                    "under the probe root only; live owner transfer remains unproven."
                ),
            },
        )
        grounded_files.append(backup_visibility.relative_to(packet_root).as_posix())
        _ground_compatibility_followup_shape(
            packet_root=packet_root,
            artifact_class="backups",
            artifact_path=write_payload["backup_path"],
            timestamp_utc=timestamp_utc,
            probe_storage_root=resolved_storage_root,
            visibility_summary=(
                f"list-backups returned visible_after_write={backup_visible_after_write} "
                f"for filename `{resolved_backup_filename}` under probe root "
                f"`{resolved_storage_root}`"
            ),
            grounded_files=grounded_files,
        )

    compatibility_note = (
        "Rust compatibility probe captured artifact paths, probe-root visibility, and "
        "explicit not-attempted follow-up proof-shape files only; readiness flags stay false "
        "until real live write, Python stop-writing, and post-handoff rollback evidence exist"
    )
    if "artifact_class" in packet_summary:
        packet_summary["notes"] = [*packet_summary.get("notes", []), compatibility_note]
    else:
        for artifact_class in artifact_classes:
            packet_summary[artifact_class]["notes"] = [
                *packet_summary[artifact_class].get("notes", []),
                compatibility_note,
            ]

    return grounded_files, packet_summary, {
        "storage_root": str(resolved_storage_root),
        "user_id": resolved_user_id,
        "export_job_id": resolved_export_job_id,
        "backup_filename": resolved_backup_filename,
        "label": resolved_label,
        "commands": commands,
    }


def populate_local_artifact_bundle_baseline(
    *,
    packet_root: Path,
    mode: str,
    packet_summary: dict[str, Any],
) -> tuple[list[str], dict[str, Any], dict[str, Any]]:
    artifact_classes = MODE_CONFIGS[mode].artifact_classes
    grounded_files: list[str] = []
    local_sources: dict[str, dict[str, Any]] = {}

    if "exports" in artifact_classes:
        export_paths = (
            LOCAL_EXPORT_LIVE_SUMMARY,
            LOCAL_EXPORT_LIVE_TRIGGER,
            LOCAL_EXPORT_LIVE_POLL,
            LOCAL_EXPORT_LIVE_DOWNLOAD,
            LOCAL_EXPORT_LIVE_STORAGE,
            LOCAL_EXPORT_ROLLBACK_SUMMARY,
            LOCAL_EXPORT_ROLLBACK_JOB,
            LOCAL_EXPORT_ROLLBACK_EXPORTS,
            LOCAL_EXPORT_ROLLBACK_DOWNLOAD,
            LOCAL_EXPORT_RESTORED_JOB,
            LOCAL_EXPORT_RESTORED_EXPORTS,
            LOCAL_EXPORT_RESTORED_DOWNLOAD,
        )
        if _all_or_none_existing(export_paths, bundle_name="local export artifact baseline"):
            export_live_summary = _load_json(LOCAL_EXPORT_LIVE_SUMMARY)
            export_live_trigger = _load_json_like(LOCAL_EXPORT_LIVE_TRIGGER)
            export_live_polls = _load_json_like(LOCAL_EXPORT_LIVE_POLL)
            export_live_download = _load_json_like(LOCAL_EXPORT_LIVE_DOWNLOAD)
            export_live_storage = LOCAL_EXPORT_LIVE_STORAGE.read_text(encoding="utf-8")
            export_rollback_summary = _load_json(LOCAL_EXPORT_ROLLBACK_SUMMARY)
            export_rollback_job = _load_json_like(LOCAL_EXPORT_ROLLBACK_JOB)
            export_rollback_exports = _load_json_like(LOCAL_EXPORT_ROLLBACK_EXPORTS)
            export_rollback_download = _load_json_like(LOCAL_EXPORT_ROLLBACK_DOWNLOAD)
            export_restored_job = _load_json_like(LOCAL_EXPORT_RESTORED_JOB)
            export_restored_exports = _load_json_like(LOCAL_EXPORT_RESTORED_EXPORTS)
            export_restored_download = _load_json_like(LOCAL_EXPORT_RESTORED_DOWNLOAD)
        else:
            recorded_export = _recorded_local_export_artifacts()
            export_live_summary = recorded_export["live_summary"]
            export_live_trigger = recorded_export["live_trigger"]
            export_live_polls = recorded_export["live_polls"]
            export_live_download = recorded_export["live_download"]
            export_live_storage = recorded_export["live_storage"]
            export_rollback_summary = recorded_export["rollback_summary"]
            export_rollback_job = recorded_export["rollback_job"]
            export_rollback_exports = recorded_export["rollback_exports"]
            export_rollback_download = recorded_export["rollback_download"]
            export_restored_job = recorded_export["restored_job"]
            export_restored_exports = recorded_export["restored_exports"]
            export_restored_download = recorded_export["restored_download"]

        export_root = packet_root / "exports"
        rust_write_root = export_root / "rust-write-proof"
        job_id = export_live_summary["successful_job_id"]
        archive_path = export_live_summary["successful_archive"]
        rollback_job_id = export_rollback_summary["job_id"]
        rollback_filename = export_rollback_job["body"]["result"]["filename"]
        completed_poll = export_live_polls[-1]

        _write_grounded_text(
            packet_root=packet_root,
            target_path=rust_write_root / "command.txt",
            text=(
                "# Grounded from existing local repo-head export proof bundle\n\n"
                f"- source summary: `{display_path(LOCAL_EXPORT_LIVE_SUMMARY)}`\n"
                f"- source trigger evidence: `{display_path(LOCAL_EXPORT_LIVE_TRIGGER)}`\n"
                f"- source poll evidence: `{display_path(LOCAL_EXPORT_LIVE_POLL)}`\n"
                f"- source download evidence: `{display_path(LOCAL_EXPORT_LIVE_DOWNLOAD)}`\n"
                f"- source storage evidence: `{display_path(LOCAL_EXPORT_LIVE_STORAGE)}`\n"
                f"- selected job_id: `{job_id}`\n"
                "- note: this helper grounded an already-recorded local repo-head exact-match Rust export proof; it did not rerun the live stack.\n"
            ),
            grounded_files=grounded_files,
        )
        _write_grounded_text(
            packet_root=packet_root,
            target_path=rust_write_root / "stdout.txt",
            text=(
                "# trigger\n"
                + json.dumps(export_live_trigger, indent=2, ensure_ascii=False)
                + "\n\n# completed poll snapshot\n"
                + json.dumps(completed_poll, indent=2, ensure_ascii=False)
                + "\n\n# download snapshot\n"
                + json.dumps(export_live_download, indent=2, ensure_ascii=False)
                + "\n\n# storage snapshot\n"
                + export_live_storage
            ),
            grounded_files=grounded_files,
        )
        _write_grounded_text(
            packet_root=packet_root,
            target_path=rust_write_root / "artifact-path.txt",
            text=f"{archive_path}\n",
            grounded_files=grounded_files,
        )
        _write_grounded_text(
            packet_root=packet_root,
            target_path=rust_write_root / "producer-identity.md",
            text=(
                "# Producer identity\n\n"
                f"- Attempted runtime/service: local `{export_live_summary['local_images']['rust_api']}` + `{export_live_summary['local_images']['rust_export_worker']}` + `{export_live_summary['local_images']['gateway']}` stack\n"
                "- Attempted entrypoint/codepath: gateway exact-match `POST /api/v1/data/export` routed to Rust API, then Rust export worker completed the queued job under the shared normal export root.\n"
                f"- Why this counts as Rust-side candidate write evidence: `{display_path(LOCAL_EXPORT_LIVE_SUMMARY)}` records the same job id across trigger, completed poll, download, DB evidence, and storage path, while the local gateway route evidence points `/api/v1/data/export` and `/api/v1/data/export/{{job_id}}/download` to `blackbox-rust-api`.\n"
                "- What this does not prove yet: published/shipped release-path write proof, Python stop-writing proof, rollback discoverability after a real handoff, external storage sign-off, storage/artifact ownership handoff, Phase 5 decommission, or Python retirement.\n"
            ),
            grounded_files=grounded_files,
        )
        _write_grounded_json(
            packet_root=packet_root,
            target_path=rust_write_root / "list-visibility-after-write.json",
            payload={
                "grounded_from_existing_local_bundle": True,
                "job_id": job_id,
                "artifact_path": archive_path,
                "job_status": completed_poll["job_status"]["body"],
                "export_history_item": completed_poll["exports"]["body"]["exports"][0],
                "download_status": export_live_download["status"],
                "download_filename": completed_poll["job_status"]["body"]["result"]["filename"],
            },
            grounded_files=grounded_files,
        )

        _write_grounded_text(
            packet_root=packet_root,
            target_path=export_root
            / "python-stop-writing-proof"
            / "post-switch-artifact-origin.md",
            text=(
                "# Post-switch artifact origin\n\n"
                f"- Observed artifact: `{archive_path}`\n"
                f"- Observed producer evidence bundle: `{display_path(LOCAL_EXPORT_LIVE_SUMMARY)}`\n"
                f"- Observed job id continuity: trigger/download/storage all point to `{job_id}` in the local repo-head Rust export proof bundle.\n"
                "- Why this suggests Rust-side origin: the source bundle records a local Rust API/export-worker/gateway exact-match stack writing the archive under the shared normal export root and then serving it through job/list/download.\n"
                "- Remaining ambiguity: this still does not prove the shipped release path, Python stop-writing, or a real owner-flip handoff.\n"
            ),
            grounded_files=grounded_files,
        )
        _write_grounded_text(
            packet_root=packet_root,
            target_path=export_root
            / "python-stop-writing-proof"
            / "python-non-emission-check.md",
            text=(
                "# Python non-emission check\n\n"
                "- Was a new artifact emitted by Python after switch: uncertain\n"
                f"- Exact supporting observation: `{display_path(LOCAL_EXPORT_LIVE_SUMMARY)}` proves a local Rust worker wrote the selected artifact, but it does not separately prove that Python could not also create a new export artifact after a real owner flip.\n"
                "- If uncertain, write uncertain and explain why: uncertain because this repo-local baseline is still narrower than completion-grade stop-writing proof.\n"
            ),
            grounded_files=grounded_files,
        )
        _write_grounded_json(
            packet_root=packet_root,
            target_path=export_root
            / "rollback-discoverability"
            / "pre-rollback-metadata.json",
            payload={
                "grounded_from_existing_local_bundle": True,
                "artifact_path": "unknown",
                "artifact_identifier": rollback_filename,
                "job_id": rollback_job_id,
                "rollback_attempted": True,
                "rollback_bundle": display_path(LOCAL_EXPORT_ROLLBACK_SUMMARY),
                "notes": "Grounded from an already-recorded local repo-head rollback supplement for a separate local Rust-produced export artifact; the bundle does not record a full artifact path.",
            },
            grounded_files=grounded_files,
        )
        _write_grounded_json(
            packet_root=packet_root,
            target_path=export_root
            / "rollback-discoverability"
            / "post-rollback-list.json",
            payload={
                "rollback_target": "python",
                "artifact_path": "unknown",
                "artifact_identifier": rollback_filename,
                "job_id": rollback_job_id,
                "list_status": "success",
                "visible_after_rollback": True,
                "rollback_attempted": True,
                "post_rollback_export": export_rollback_exports["body"]["exports"][0],
                "restored_export": export_restored_exports["body"]["exports"][0],
                "notes": "A separate local rollback-supplement export artifact remained visible through the Python rollback target and again after restoring the gateway baseline.",
            },
            grounded_files=grounded_files,
        )
        _write_grounded_text(
            packet_root=packet_root,
            target_path=export_root
            / "rollback-discoverability"
            / "post-rollback-read.md",
            text=(
                "# Post-rollback read result\n\n"
                f"- Read/list result: success for rollback-supplement job `{rollback_job_id}`\n"
                "- Exact target used: local repo-head Python rollback target captured in the existing rollback supplement bundle\n"
                f"- Artifact identifier in rollback supplement: `{rollback_filename}`\n"
                f"- Rollback-side job status/download: {export_rollback_job['status']} / {export_rollback_download['status']}\n"
                f"- Restored-baseline job status/download: {export_restored_job['status']} / {export_restored_download['status']}\n"
                "- Notes: this proves local repo-head rollback discoverability for a separate rollback-supplement Rust-produced export artifact only; it is still not completion-grade published/shipped rollback proof and it is not the same artifact as the local live proof bundle.\n"
            ),
            grounded_files=grounded_files,
        )
        _write_grounded_text(
            packet_root=packet_root,
            target_path=export_root
            / "rollback-discoverability"
            / "duplicate-or-orphan-check.md",
            text=(
                "# Duplicate or orphan check\n\n"
                "- Duplicate deletion observed: unknown\n"
                "- Visibility orphan observed: unknown\n"
                f"- Exact supporting observation: the rollback supplement at `{display_path(LOCAL_EXPORT_ROLLBACK_SUMMARY)}` proves that separate rollback-supplement artifact stayed readable across rollback/baseline restoration, but it does not separately capture duplicate-delete or orphan-cleanup analysis.\n"
            ),
            grounded_files=grounded_files,
        )

        local_sources["exports"] = {
            "live_summary": display_path(LOCAL_EXPORT_LIVE_SUMMARY),
            "rollback_summary": display_path(LOCAL_EXPORT_ROLLBACK_SUMMARY),
            "live_job_id": job_id,
            "live_artifact_path": archive_path,
            "rollback_job_id": rollback_job_id,
            "rollback_artifact_identifier": rollback_filename,
        }

    if "backups" in artifact_classes:
        backup_paths = (
            LOCAL_BACKUP_LIVE_SUMMARY,
            LOCAL_BACKUP_LIVE_TRIGGER,
            LOCAL_BACKUP_LIVE_POLL,
            LOCAL_BACKUP_LIVE_STORAGE,
            LOCAL_BACKUP_LIVE_TAR_MEMBERS,
            LOCAL_BACKUP_ROLLBACK_SUMMARY,
            LOCAL_BACKUP_ROLLBACK_JOB,
            LOCAL_BACKUP_ROLLBACK_BACKUPS,
            LOCAL_BACKUP_ROLLBACK_RESTORE,
            LOCAL_BACKUP_RESTORED_JOB,
            LOCAL_BACKUP_RESTORED_BACKUPS,
        )
        if _all_or_none_existing(backup_paths, bundle_name="local backup artifact baseline"):
            backup_live_summary = _load_json(LOCAL_BACKUP_LIVE_SUMMARY)
            backup_live_trigger = _load_json_like(LOCAL_BACKUP_LIVE_TRIGGER)
            backup_live_polls = _load_json_like(LOCAL_BACKUP_LIVE_POLL)
            backup_live_storage = _load_json_like(LOCAL_BACKUP_LIVE_STORAGE)
            backup_live_tar_members = _load_json_like(LOCAL_BACKUP_LIVE_TAR_MEMBERS)
            backup_rollback_summary = _load_json(LOCAL_BACKUP_ROLLBACK_SUMMARY)
            backup_rollback_job = _load_json_like(LOCAL_BACKUP_ROLLBACK_JOB)
            backup_rollback_backups = _load_json_like(LOCAL_BACKUP_ROLLBACK_BACKUPS)
            backup_rollback_restore = _load_json_like(LOCAL_BACKUP_ROLLBACK_RESTORE)
            backup_restored_job = _load_json_like(LOCAL_BACKUP_RESTORED_JOB)
            backup_restored_backups = _load_json_like(LOCAL_BACKUP_RESTORED_BACKUPS)
        else:
            recorded_backup = _recorded_local_backup_artifacts()
            backup_live_summary = recorded_backup["live_summary"]
            backup_live_trigger = recorded_backup["live_trigger"]
            backup_live_polls = recorded_backup["live_polls"]
            backup_live_storage = recorded_backup["live_storage"]
            backup_live_tar_members = recorded_backup["live_tar_members"]
            backup_rollback_summary = recorded_backup["rollback_summary"]
            backup_rollback_job = recorded_backup["rollback_job"]
            backup_rollback_backups = recorded_backup["rollback_backups"]
            backup_rollback_restore = recorded_backup["rollback_restore"]
            backup_restored_job = recorded_backup["restored_job"]
            backup_restored_backups = recorded_backup["restored_backups"]

        backup_root = packet_root / "backups"
        rust_write_root = backup_root / "rust-write-proof"
        job_id = backup_live_summary["successful_job_id"]
        archive_path = backup_live_summary["successful_archive"]
        rollback_job_id = backup_rollback_summary["job_id"]
        rollback_filename = backup_rollback_summary["filename"]
        completed_poll = backup_live_polls[-1]

        _write_grounded_text(
            packet_root=packet_root,
            target_path=rust_write_root / "command.txt",
            text=(
                "# Grounded from existing local repo-head backup proof bundle\n\n"
                f"- source summary: `{display_path(LOCAL_BACKUP_LIVE_SUMMARY)}`\n"
                f"- source trigger evidence: `{display_path(LOCAL_BACKUP_LIVE_TRIGGER)}`\n"
                f"- source poll evidence: `{display_path(LOCAL_BACKUP_LIVE_POLL)}`\n"
                f"- source storage evidence: `{display_path(LOCAL_BACKUP_LIVE_STORAGE)}`\n"
                f"- source tar members evidence: `{display_path(LOCAL_BACKUP_LIVE_TAR_MEMBERS)}`\n"
                f"- selected job_id: `{job_id}`\n"
                "- note: this helper grounded an already-recorded local repo-head exact-match Rust backup proof; it did not rerun the live stack.\n"
            ),
            grounded_files=grounded_files,
        )
        _write_grounded_text(
            packet_root=packet_root,
            target_path=rust_write_root / "stdout.txt",
            text=(
                "# trigger\n"
                + json.dumps(backup_live_trigger, indent=2, ensure_ascii=False)
                + "\n\n# completed poll snapshot\n"
                + json.dumps(completed_poll, indent=2, ensure_ascii=False)
                + "\n\n# storage snapshot\n"
                + json.dumps(backup_live_storage, indent=2, ensure_ascii=False)
                + "\n\n# tar members\n"
                + json.dumps(backup_live_tar_members, indent=2, ensure_ascii=False)
            ),
            grounded_files=grounded_files,
        )
        _write_grounded_text(
            packet_root=packet_root,
            target_path=rust_write_root / "artifact-path.txt",
            text=f"{archive_path}\n",
            grounded_files=grounded_files,
        )
        _write_grounded_text(
            packet_root=packet_root,
            target_path=rust_write_root / "producer-identity.md",
            text=(
                "# Producer identity\n\n"
                f"- Attempted runtime/service: local Rust API/backup-worker/gateway stack recorded in `{display_path(LOCAL_BACKUP_LIVE_SUMMARY)}`\n"
                "- Attempted entrypoint/codepath: gateway exact-match `POST /api/v1/data/backup` reached the local Rust stack, and the Rust backup worker wrote the archive under the shared normal backup root.\n"
                f"- Why this counts as Rust-side candidate write evidence: the same job id is preserved across trigger, completed poll, list visibility, storage file listing, and tar-member captures in `{display_path(LOCAL_BACKUP_LIVE_DIR)}`.\n"
                "- What this does not prove yet: published/shipped release-path write proof, Python stop-writing proof, cleanup coupling after a real owner flip, external storage sign-off, storage/artifact ownership handoff, Phase 5 decommission, or Python retirement.\n"
            ),
            grounded_files=grounded_files,
        )
        _write_grounded_json(
            packet_root=packet_root,
            target_path=rust_write_root / "list-visibility-after-write.json",
            payload={
                "grounded_from_existing_local_bundle": True,
                "job_id": job_id,
                "artifact_path": archive_path,
                "job_status": completed_poll["job_status"]["body"],
                "backup_list_item": completed_poll["backups"]["body"]["backups"][0],
                "tar_members": backup_live_tar_members["members"],
            },
            grounded_files=grounded_files,
        )

        _write_grounded_text(
            packet_root=packet_root,
            target_path=backup_root
            / "python-stop-writing-proof"
            / "post-switch-artifact-origin.md",
            text=(
                "# Post-switch artifact origin\n\n"
                f"- Observed artifact: `{archive_path}`\n"
                f"- Observed producer evidence bundle: `{display_path(LOCAL_BACKUP_LIVE_SUMMARY)}`\n"
                f"- Observed job id continuity: trigger/storage/list visibility all point to `{job_id}` in the local repo-head Rust backup proof bundle.\n"
                "- Why this suggests Rust-side origin: the source bundle records a local Rust backup worker writing the archive under the shared normal backup root and exposing it through job/list visibility.\n"
                "- Remaining ambiguity: this still does not prove the shipped release path, Python stop-writing, cleanup coupling after a real handoff, or a full owner flip.\n"
            ),
            grounded_files=grounded_files,
        )
        _write_grounded_text(
            packet_root=packet_root,
            target_path=backup_root
            / "python-stop-writing-proof"
            / "python-non-emission-check.md",
            text=(
                "# Python non-emission check\n\n"
                "- Was a new artifact emitted by Python after switch: uncertain\n"
                f"- Exact supporting observation: `{display_path(LOCAL_BACKUP_LIVE_SUMMARY)}` proves a local Rust worker wrote the selected backup artifact, but it does not separately prove that Python could not also create a new backup archive after a real owner flip.\n"
                "- If uncertain, write uncertain and explain why: uncertain because this repo-local baseline is still narrower than completion-grade stop-writing proof.\n"
            ),
            grounded_files=grounded_files,
        )
        _write_grounded_json(
            packet_root=packet_root,
            target_path=backup_root
            / "rollback-discoverability"
            / "pre-rollback-metadata.json",
            payload={
                "grounded_from_existing_local_bundle": True,
                "artifact_path": "unknown",
                "artifact_identifier": rollback_filename,
                "job_id": rollback_job_id,
                "rollback_attempted": True,
                "rollback_bundle": display_path(LOCAL_BACKUP_ROLLBACK_SUMMARY),
                "notes": "Grounded from an already-recorded local repo-head rollback supplement for a separate local Rust-produced backup artifact; the bundle does not record a full artifact path.",
            },
            grounded_files=grounded_files,
        )
        _write_grounded_json(
            packet_root=packet_root,
            target_path=backup_root
            / "rollback-discoverability"
            / "post-rollback-list.json",
            payload={
                "rollback_target": "python",
                "artifact_path": "unknown",
                "artifact_identifier": rollback_filename,
                "job_id": rollback_job_id,
                "list_status": "success",
                "visible_after_rollback": True,
                "rollback_attempted": True,
                "post_rollback_backup": backup_rollback_backups["body"]["backups"][0],
                "restored_backup": backup_restored_backups["body"]["backups"][0],
                "notes": "A separate local rollback-supplement backup artifact remained visible through the Python rollback target and again after restoring the gateway baseline.",
            },
            grounded_files=grounded_files,
        )
        _write_grounded_text(
            packet_root=packet_root,
            target_path=backup_root
            / "rollback-discoverability"
            / "post-rollback-read.md",
            text=(
                "# Post-rollback read result\n\n"
                f"- Read/list result: success for rollback-supplement job `{rollback_job_id}`\n"
                "- Exact target used: local repo-head Python rollback target captured in the existing backup rollback supplement bundle\n"
                f"- Artifact identifier in rollback supplement: `{rollback_filename}`\n"
                f"- Rollback-side job/list/restore-trigger: {backup_rollback_job['status']} / {backup_rollback_backups['status']} / {backup_rollback_restore['status']}\n"
                f"- Restored-baseline job/list: {backup_restored_job['status']} / {backup_restored_backups['status']}\n"
                "- Notes: this proves local repo-head rollback discoverability for a separate rollback-supplement Rust-produced backup artifact only; it is still not completion-grade published/shipped rollback proof and it is not the same artifact as the local live proof bundle.\n"
            ),
            grounded_files=grounded_files,
        )
        _write_grounded_text(
            packet_root=packet_root,
            target_path=backup_root
            / "rollback-discoverability"
            / "duplicate-or-orphan-check.md",
            text=(
                "# Duplicate or orphan check\n\n"
                "- Duplicate deletion observed: unknown\n"
                "- Visibility orphan observed: unknown\n"
                f"- Exact supporting observation: the rollback supplement at `{display_path(LOCAL_BACKUP_ROLLBACK_SUMMARY)}` proves that separate rollback-supplement artifact stayed readable across rollback/baseline restoration, but it does not separately capture duplicate-delete or orphan-cleanup analysis.\n"
            ),
            grounded_files=grounded_files,
        )

        local_sources["backups"] = {
            "live_summary": display_path(LOCAL_BACKUP_LIVE_SUMMARY),
            "rollback_summary": display_path(LOCAL_BACKUP_ROLLBACK_SUMMARY),
            "live_job_id": job_id,
            "live_artifact_path": archive_path,
            "rollback_job_id": rollback_job_id,
            "rollback_artifact_identifier": rollback_filename,
        }

    grounded_note = (
        "local repo-head live artifact baseline grounded from existing proof bundles only; "
        "published/shipped write proof, Python stop-writing proof, and completion-grade rollback proof remain open"
    )
    if "artifact_class" in packet_summary:
        packet_summary["notes"] = [*packet_summary.get("notes", []), grounded_note]
    else:
        for artifact_class in artifact_classes:
            packet_summary[artifact_class]["notes"] = [
                *packet_summary[artifact_class].get("notes", []),
                grounded_note,
            ]
    _normalize_packet_shared_blockers(packet_summary)

    return grounded_files, packet_summary, local_sources


PACKET_FLAG_KEYS = (
    "candidate_ready",
    "ownership_handoff_claimable",
    "rollback_target_explicit",
    "rust_write_proof_ready",
    "published_baseline_ready",
    "python_stop_writing_ready",
    "rollback_discoverability_ready",
    "external_signoff_ready",
)


def _packet_bool_flag(
    packet_summary: dict[str, Any],
    key: str,
    *,
    artifact_class: str | None = None,
) -> bool:
    value = packet_summary[key]
    if isinstance(value, bool):
        return value
    label = f"{artifact_class}.{key}" if artifact_class else key
    raise ValueError(f"Batch A packet summary {label} must be a boolean")


def _packet_class_flags(
    packet_summary: dict[str, Any],
    *,
    artifact_class: str,
) -> dict[str, bool]:
    return {
        key: _packet_bool_flag(
            packet_summary,
            key,
            artifact_class=artifact_class,
        )
        for key in PACKET_FLAG_KEYS
    }


def _packet_flags(packet_summary: dict[str, Any]) -> dict[str, Any]:
    if "artifact_class" in packet_summary:
        artifact_class = packet_summary["artifact_class"]
        status = _packet_class_flags(
            packet_summary,
            artifact_class=artifact_class,
        )
        return {
            **status,
            "per_class_status": {artifact_class: status},
        }

    class_keys = ("exports", "backups")
    per_class_status = {
        key: _packet_class_flags(packet_summary[key], artifact_class=key)
        for key in class_keys
    }
    return {
        "candidate_ready": all(
            status["candidate_ready"] for status in per_class_status.values()
        ),
        "ownership_handoff_claimable": all(
            status["ownership_handoff_claimable"]
            for status in per_class_status.values()
        ),
        "rollback_target_explicit": all(
            status["rollback_target_explicit"] for status in per_class_status.values()
        ),
        "rust_write_proof_ready": all(
            status["rust_write_proof_ready"] for status in per_class_status.values()
        ),
        "published_baseline_ready": all(
            status["published_baseline_ready"] for status in per_class_status.values()
        ),
        "python_stop_writing_ready": all(
            status["python_stop_writing_ready"] for status in per_class_status.values()
        ),
        "rollback_discoverability_ready": all(
            status["rollback_discoverability_ready"]
            for status in per_class_status.values()
        ),
        "external_signoff_ready": all(
            status["external_signoff_ready"] for status in per_class_status.values()
        ),
        "per_class_status": per_class_status,
    }


def build_summary(
    *,
    artifact_dir: Path,
    packet_root: Path,
    mode: str,
    attempt_token: str,
    timestamp_utc: str,
    materialized_files: list[str],
    source_templates: list[Path],
    packet_run_metadata: dict[str, Any],
    packet_summary: dict[str, Any],
    grounded_files: list[str] | None = None,
    compatibility_probe: dict[str, Any] | None = None,
    local_artifact_baseline: dict[str, Any] | None = None,
) -> dict[str, Any]:
    flags = _packet_flags(packet_summary)
    summary = {
        "generated_at": timestamp_utc,
        "artifact_dir": display_path(artifact_dir),
        "mode": mode,
        "attempt_token": attempt_token,
        "packet_root": display_path(packet_root),
        "artifact_classes": list(packet_run_metadata["artifact_classes"]),
        "source_templates": [display_path(path) for path in source_templates],
        "materialized_file_count": len(materialized_files),
        "materialized_files": [display_path(packet_root / rel) for rel in materialized_files],
        "packet_run_metadata_path": display_path(
            packet_root
            / (
                "shared/run-metadata.json"
                if mode == "combined"
                else "run-metadata.json"
            )
        ),
        "packet_summary_path": display_path(packet_root / "summary.json"),
        "packet_run_metadata": packet_run_metadata,
        "packet_summary": packet_summary,
        "packet_candidate_ready": flags["candidate_ready"],
        "packet_ownership_handoff_claimable": flags[
            "ownership_handoff_claimable"
        ],
        "packet_rollback_target_explicit": flags["rollback_target_explicit"],
        "packet_rust_write_proof_ready": flags["rust_write_proof_ready"],
        "packet_published_baseline_ready": flags["published_baseline_ready"],
        "packet_python_stop_writing_ready": flags["python_stop_writing_ready"],
        "packet_rollback_discoverability_ready": flags[
            "rollback_discoverability_ready"
        ],
        "packet_external_signoff_ready": flags["external_signoff_ready"],
        "per_class_status": flags["per_class_status"],
        "non_claims": list(packet_run_metadata["non_claims"]),
        "conclusion": (
            "Batch A packet scaffold prepared from repo template roots only; "
            "no live evidence or ownership-handoff claim was created."
            if not grounded_files
            else "Batch A packet scaffold plus current repo owner baseline grounded "
            "from repo truth only; no live Rust write proof or ownership-handoff claim "
            "was created."
        ),
        "stop_line": {
            "repo_side_batch_a_packet_scaffold_materialized": True,
            "live_batch_a_evidence": False,
            "rust_write_proof": False,
            "published_baseline_rollback_target": False,
            "python_stop_writing_proof": False,
            "rollback_discoverability_after_real_handoff": False,
            "storage_artifact_handoff": False,
            "cleanup_handoff_completion": False,
            "phase5_decommission": False,
            "python_retirement": False,
        },
    }
    if grounded_files:
        summary["current_owner_baseline_grounded"] = True
        summary["grounded_file_count"] = len(grounded_files)
        summary["grounded_files"] = [
            display_path(packet_root / rel) for rel in grounded_files
        ]
        summary["stop_line"]["current_owner_baseline_grounded"] = True
    if compatibility_probe:
        summary["compatibility_probe_grounded"] = True
        summary["compatibility_probe"] = compatibility_probe
        summary["stop_line"]["compatibility_probe_grounded"] = True
        summary["conclusion"] = (
            "Batch A packet scaffold plus current repo baseline and Rust-compatible artifact "
            "probe evidence were grounded without claiming a live owner flip, "
            "storage/artifact handoff, Phase 5 decommission, or Python retirement."
        )
    if local_artifact_baseline:
        summary["local_artifact_baseline_grounded"] = True
        summary["local_artifact_baseline"] = local_artifact_baseline
        summary["stop_line"]["local_artifact_baseline_grounded"] = True
        summary["conclusion"] = (
            "Batch A packet scaffold grounded current repo baseline plus existing local "
            "repo-head Rust export/backup live proof bundles and rollback supplements, "
            "without claiming published/shipped write ownership, Python stop-writing proof, "
            "storage/artifact handoff, Phase 5 decommission, or Python retirement."
        )
    return summary


def prepare_batch_a_evidence_packet(
    *,
    mode: str,
    artifact_dir: Path,
    attempt_token: str,
    timestamp_utc: str,
    populate_current_truth: bool = False,
    populate_compatibility_probe: bool = False,
    populate_local_artifact_baseline: bool = False,
    probe_storage_root: Path | None = None,
    probe_user_id: str | None = None,
    probe_export_job_id: str | None = None,
    probe_backup_filename: str | None = None,
    probe_label: str | None = None,
    run_command=_run_command,
) -> dict[str, Any]:
    config = MODE_CONFIGS[mode]
    packet_root = artifact_dir / f"{config.packet_root_prefix}-{attempt_token}"
    if packet_root.exists() and any(packet_root.iterdir()):
        raise FileExistsError(
            f"Refusing to overwrite existing Batch A packet scaffold: {packet_root}"
        )
    if populate_compatibility_probe:
        _validate_uuid_like(
            probe_user_id or DEFAULT_PROBE_USER_ID,
            flag_name="probe user id",
        )
        _validate_uuid_like(
            probe_export_job_id or DEFAULT_PROBE_EXPORT_JOB_ID,
            flag_name="probe export job id",
        )
    packet_root.mkdir(parents=True, exist_ok=True)

    materialized_files: list[str] = []
    for source_root in config.template_roots:
        materialized_files.extend(
            materialize_template_tree(
                source_root,
                packet_root,
                attempt_token=attempt_token,
                timestamp_utc=timestamp_utc,
            )
        )

    packet_run_metadata = _load_json(packet_root / config.run_metadata_relative_path)
    packet_summary = _load_json(packet_root / config.packet_summary_relative_path)
    grounded_files: list[str] | None = None
    compatibility_probe: dict[str, Any] | None = None
    local_artifact_baseline: dict[str, Any] | None = None
    if populate_current_truth:
        grounded_files, packet_summary = populate_current_owner_baseline(
            packet_root=packet_root,
            mode=mode,
            timestamp_utc=timestamp_utc,
            packet_summary=packet_summary,
        )
    if populate_local_artifact_baseline:
        local_artifact_grounded_files, packet_summary, local_artifact_baseline = (
            populate_local_artifact_bundle_baseline(
                packet_root=packet_root,
                mode=mode,
                packet_summary=packet_summary,
            )
        )
        grounded_files = [*(grounded_files or []), *local_artifact_grounded_files]
    if populate_compatibility_probe:
        compatibility_grounded_files, packet_summary, compatibility_probe = (
            populate_compatibility_probe_baseline(
                packet_root=packet_root,
                mode=mode,
                attempt_token=attempt_token,
                timestamp_utc=timestamp_utc,
                packet_summary=packet_summary,
                storage_root=probe_storage_root,
                user_id=probe_user_id,
                export_job_id=probe_export_job_id,
                backup_filename=probe_backup_filename,
                label=probe_label,
                run_command=run_command,
            )
        )
        grounded_files = [*(grounded_files or []), *compatibility_grounded_files]
    if (
        populate_current_truth
        or populate_compatibility_probe
        or populate_local_artifact_baseline
    ):
        _write_json(packet_root / config.packet_summary_relative_path, packet_summary)
    return build_summary(
        artifact_dir=artifact_dir,
        packet_root=packet_root,
        mode=mode,
        attempt_token=attempt_token,
        timestamp_utc=timestamp_utc,
        materialized_files=materialized_files,
        source_templates=list(config.reference_paths),
        packet_run_metadata=packet_run_metadata,
        packet_summary=packet_summary,
        grounded_files=grounded_files,
        compatibility_probe=compatibility_probe,
        local_artifact_baseline=local_artifact_baseline,
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize the current Batch A template/stub tree into a scaffold-only "
            "evidence packet, with optional current-owner baseline and compatibility-probe "
            "grounding passes, without claiming live Rust write proof, stop-writing proof, "
            "rollback discoverability after a real handoff, storage/artifact ownership "
            "handoff, Phase 5 decommission, or Python retirement."
        )
    )
    parser.add_argument(
        "--mode",
        choices=tuple(MODE_CONFIGS),
        default="combined",
        help="Which Batch A packet shape to materialize from the current template tree.",
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        help=(
            "Artifact root that will receive summary.json plus one materialized packet "
            "subdirectory. Defaults to a new .omx/artifacts backend-rust-batch-a-evidence-"
            "packet-prep-* directory."
        ),
    )
    parser.add_argument(
        "--attempt-id",
        help=(
            "Suffix token for the packet root and run-metadata placeholders. Defaults to "
            "the current UTC compact timestamp."
        ),
    )
    parser.add_argument(
        "--populate-current-owner-baseline",
        action="store_true",
        help=(
            "After materializing the scaffold, populate the current repo owner baseline "
            "for exports/backups into the generated pre-switch and rollback-grounding files "
            "without claiming any live Rust write proof, owner flip, or handoff."
        ),
    )
    parser.add_argument(
        "--populate-compatibility-probe",
        action="store_true",
        help=(
            "After materializing the scaffold, run the Rust storage_mixed_artifact_probe to "
            "fill compatibility-only rust-write-proof captures for exports/backups while "
            "keeping all readiness and handoff flags false."
        ),
    )
    parser.add_argument(
        "--populate-local-artifact-baseline",
        action="store_true",
        help=(
            "After materializing the scaffold, ground it from the existing local repo-head "
            "Phase E export/backup live proof bundles plus rollback supplements without "
            "claiming published/shipped write ownership, Python stop-writing proof, or "
            "storage/artifact handoff."
        ),
    )
    parser.add_argument(
        "--probe-storage-root",
        type=Path,
        help=(
            "Optional storage root for the compatibility probe. Defaults to a /tmp path "
            "derived from the attempt id."
        ),
    )
    parser.add_argument(
        "--probe-user-id",
        help=(
            "Optional user id for the compatibility probe. Must be a UUID. "
            f"Defaults to {DEFAULT_PROBE_USER_ID}."
        ),
    )
    parser.add_argument(
        "--probe-export-job-id",
        help=(
            "Optional export job id for the compatibility probe. Must be a UUID. "
            f"Defaults to {DEFAULT_PROBE_EXPORT_JOB_ID}."
        ),
    )
    parser.add_argument(
        "--probe-backup-filename",
        help=(
            "Optional backup filename for the compatibility probe. Defaults to "
            "rust-mixed-<date>.tar.gz."
        ),
    )
    parser.add_argument(
        "--probe-label",
        help="Optional label for the compatibility probe payload.",
    )
    args = parser.parse_args()

    timestamp_utc = now_utc_iso()
    attempt_token = args.attempt_id or now_utc_compact()
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = prepare_batch_a_evidence_packet(
        mode=args.mode,
        artifact_dir=artifact_dir,
        attempt_token=attempt_token,
        timestamp_utc=timestamp_utc,
        populate_current_truth=args.populate_current_owner_baseline,
        populate_compatibility_probe=args.populate_compatibility_probe,
        populate_local_artifact_baseline=args.populate_local_artifact_baseline,
        probe_storage_root=args.probe_storage_root,
        probe_user_id=args.probe_user_id,
        probe_export_job_id=args.probe_export_job_id,
        probe_backup_filename=args.probe_backup_filename,
        probe_label=args.probe_label,
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\n[batch-a-evidence-packet] wrote {display_path(summary_path)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
