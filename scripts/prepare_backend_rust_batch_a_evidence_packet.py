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
) -> dict[str, Any]:
    flags = _packet_flags(packet_summary)
    return {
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


def prepare_batch_a_evidence_packet(
    *,
    mode: str,
    artifact_dir: Path,
    attempt_token: str,
    timestamp_utc: str,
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
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize the current Batch A template/stub tree into a scaffold-only "
            "evidence packet without claiming live Rust write proof, stop-writing proof, "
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
    args = parser.parse_args()

    timestamp_utc = now_utc_iso()
    attempt_token = args.attempt_id or now_utc_compact()
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = prepare_batch_a_evidence_packet(
        mode=args.mode,
        artifact_dir=artifact_dir,
        attempt_token=attempt_token,
        timestamp_utc=timestamp_utc,
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\n[batch-a-evidence-packet] wrote {display_path(summary_path)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
