#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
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
            "- Why it is currently authoritative: `POST /api/v1/data/export` still lands on "
            "Python, `AsyncJob` status/attempt updates remain Python-owned, archive creation "
            "still runs through the Python backup/export service, and the narrow hybrid "
            "`GET /api/v1/data/exports` family does not transfer export write ownership.\n"
            "- Baseline observation captured at: {timestamp_utc}\n\n"
            "If any item is unknown, write `unknown` rather than implying success.\n"
        ),
        "rollback_command": (
            "1. Restore the selected export write trigger to the Python route "
            "`backend/app/routers/backup.py::trigger_export`.\n"
            "2. Restore job execution to `app.services.backup.export_user_task` so archive "
            "creation returns to "
            "`app.services.backup_catalog.export_file_path(...)` / `_write_archive(...)`.\n"
            "3. Re-check Python-owned export visibility through `GET /api/v1/data/exports` "
            "and `GET /api/v1/data/jobs/{job_id}` before claiming rollback success.\n"
        ),
        "summary_note": (
            "current repo baseline still shows Python owning export job creation, "
            "archive write, and export cleanup"
        ),
    },
    "backups": {
        "pre_switch_python_producer": (
            "# Pre-switch Python producer\n\n"
            "- Python producer path: `app.services.backup.backup_user_task` / "
            "`app.services.backup.backup_cron_task` -> "
            "`app.services.backup_catalog.create_backup` -> `_write_archive`\n"
            "- Why it is currently authoritative: backup archive creation and retention cleanup "
            "still run through Python, `create_backup(...)` still writes under "
            "`storage/backups/<user_id>/...`, and the narrow hybrid backup public-read GET "
            "family does not transfer backup archive write ownership.\n"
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
        "summary_note": (
            "current repo baseline still shows Python owning backup archive creation, "
            "cron/manual backup emission, and backup cleanup"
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


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def _shared_pre_switch_owner_state(timestamp_utc: str) -> str:
    refs = "\n".join(f"  - `{ref}`" for ref in CURRENT_BATCH_A_GROUNDING_REFERENCES)
    blockers = "\n".join(f"  - `{blocker}`" for blocker in CURRENT_BATCH_A_BLOCKERS)
    return (
        "# Pre-switch owner state\n\n"
        "- Current write owner truth: Python still owns Batch A export/backup writes through "
        "`backend/app/routers/backup.py`, `app.services.backup`, and "
        "`app.services.backup_catalog`.\n"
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

        rollback_command = (
            packet_root
            / artifact_class
            / "rollback-discoverability"
            / "rollback-command.txt"
        )
        _write_text(rollback_command, baseline["rollback_command"])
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

    return grounded_files, packet_summary


def _packet_flags(packet_summary: dict[str, Any]) -> dict[str, Any]:
    if "artifact_class" in packet_summary:
        return {
            "candidate_ready": bool(packet_summary["candidate_ready"]),
            "ownership_handoff_claimable": bool(
                packet_summary["ownership_handoff_claimable"]
            ),
            "rollback_target_explicit": bool(packet_summary["rollback_target_explicit"]),
            "rust_write_proof_ready": bool(packet_summary["rust_write_proof_ready"]),
            "python_stop_writing_ready": bool(
                packet_summary["python_stop_writing_ready"]
            ),
            "rollback_discoverability_ready": bool(
                packet_summary["rollback_discoverability_ready"]
            ),
            "external_signoff_ready": bool(packet_summary["external_signoff_ready"]),
            "per_class_status": {
                packet_summary["artifact_class"]: {
                    "candidate_ready": bool(packet_summary["candidate_ready"]),
                    "ownership_handoff_claimable": bool(
                        packet_summary["ownership_handoff_claimable"]
                    ),
                    "rollback_target_explicit": bool(
                        packet_summary["rollback_target_explicit"]
                    ),
                    "rust_write_proof_ready": bool(packet_summary["rust_write_proof_ready"]),
                    "python_stop_writing_ready": bool(
                        packet_summary["python_stop_writing_ready"]
                    ),
                    "rollback_discoverability_ready": bool(
                        packet_summary["rollback_discoverability_ready"]
                    ),
                    "external_signoff_ready": bool(packet_summary["external_signoff_ready"]),
                }
            },
        }

    class_keys = ("exports", "backups")
    per_class_status = {
        key: {
            "candidate_ready": bool(packet_summary[key]["candidate_ready"]),
            "ownership_handoff_claimable": bool(
                packet_summary[key]["ownership_handoff_claimable"]
            ),
            "rollback_target_explicit": bool(packet_summary[key]["rollback_target_explicit"]),
            "rust_write_proof_ready": bool(packet_summary[key]["rust_write_proof_ready"]),
            "python_stop_writing_ready": bool(packet_summary[key]["python_stop_writing_ready"]),
            "rollback_discoverability_ready": bool(
                packet_summary[key]["rollback_discoverability_ready"]
            ),
            "external_signoff_ready": bool(packet_summary[key]["external_signoff_ready"]),
        }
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
            else "Batch A packet scaffold plus current Python owner baseline grounded "
            "from repo truth only; no live Rust write proof or ownership-handoff claim "
            "was created."
        ),
        "stop_line": {
            "repo_side_batch_a_packet_scaffold_materialized": True,
            "live_batch_a_evidence": False,
            "rust_write_proof": False,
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
    return summary


def prepare_batch_a_evidence_packet(
    *,
    mode: str,
    artifact_dir: Path,
    attempt_token: str,
    timestamp_utc: str,
    populate_current_truth: bool = False,
) -> dict[str, Any]:
    config = MODE_CONFIGS[mode]
    packet_root = artifact_dir / f"{config.packet_root_prefix}-{attempt_token}"
    if packet_root.exists() and any(packet_root.iterdir()):
        raise FileExistsError(
            f"Refusing to overwrite existing Batch A packet scaffold: {packet_root}"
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
    if populate_current_truth:
        grounded_files, packet_summary = populate_current_owner_baseline(
            packet_root=packet_root,
            mode=mode,
            timestamp_utc=timestamp_utc,
            packet_summary=packet_summary,
        )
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
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize the current Batch A template/stub tree into a scaffold-only "
            "evidence packet, with an optional current-owner baseline grounding pass, "
            "without claiming live Rust write proof, stop-writing proof, rollback "
            "discoverability after a real handoff, storage/artifact ownership handoff, "
            "Phase 5 decommission, or Python retirement."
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
            "After materializing the scaffold, populate the current Python owner baseline "
            "for exports/backups into the generated pre-switch and rollback-grounding files "
            "without claiming any live Rust write proof, owner flip, or handoff."
        ),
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
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\n[batch-a-evidence-packet] wrote {display_path(summary_path)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
