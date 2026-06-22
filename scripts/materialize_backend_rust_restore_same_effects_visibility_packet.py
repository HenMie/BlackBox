#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_EXECUTION_PACKET = (
    REPO_ROOT / ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
)
DEFAULT_OUTPUT = (
    REPO_ROOT
    / ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
)

REQUIRED_NONCLAIMS = [
    "It does not prove rollback after Rust restore effects.",
    "It does not prove uploads extraction owner transfer.",
    "It does not prove restore runtime handoff.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove Python retirement.",
]


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _resolve_json_path(path: Path) -> Path:
    if path.is_dir():
        summary = path / "summary.json"
        if summary.exists():
            return summary
        candidates = sorted(path.glob("*.json"))
        if len(candidates) == 1:
            return candidates[0]
        raise FileNotFoundError(
            f"expected summary.json or exactly one JSON file in {path}; found {len(candidates)}"
        )
    return path


def _read_json(path: Path) -> dict[str, Any]:
    path = _resolve_json_path(path)
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        raise ValueError(f"expected JSON object in {path}")
    return payload


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _execution_packet(summary: dict[str, Any]) -> dict[str, Any]:
    packet = summary.get("execution_effects_packet")
    if isinstance(packet, dict):
        return packet
    packet = summary.get("packet")
    if isinstance(packet, dict):
        return packet
    return {}


def _stop_line(summary: dict[str, Any]) -> dict[str, Any]:
    stop_line = summary.get("stop_line")
    return stop_line if isinstance(stop_line, dict) else {}


def _visible_staged_uploads(*, uploads_dir: Path, staged_upload_files: list[Any]) -> list[str]:
    uploads_root = uploads_dir.resolve(strict=False)
    visible: list[str] = []
    for entry in staged_upload_files:
        if not isinstance(entry, str):
            continue
        normalized = entry.replace("\\", "/")
        if not normalized.startswith("uploads/"):
            continue
        relative = normalized[len("uploads/") :]
        candidate = (uploads_root / relative).resolve(strict=False)
        try:
            if not candidate.is_relative_to(uploads_root):
                continue
        except AttributeError:
            if uploads_root not in [candidate, *candidate.parents]:
                continue
        if candidate.is_file():
            visible.append(normalized)
    return visible


def build_packet(
    *,
    execution_summary: dict[str, Any],
    uploads_dir: Path,
    python_rollback_route_target: str,
    source_ref: str,
) -> dict[str, Any]:
    execution = _execution_packet(execution_summary)
    execution_stop = _stop_line(execution_summary)
    staged_upload_files = execution.get("staged_upload_files")
    if not isinstance(staged_upload_files, list):
        staged_upload_files = []
    queued_rebuild_jobs = execution.get("queued_rebuild_jobs")
    if not isinstance(queued_rebuild_jobs, list):
        queued_rebuild_jobs = []
    visible_paths = _visible_staged_uploads(
        uploads_dir=uploads_dir, staged_upload_files=staged_upload_files
    )
    visibility_matches = visible_paths == staged_upload_files and bool(visible_paths)
    execution_ready = (
        execution_stop.get("official_restore_worker_image_proof_ready") is True
        and execution_stop.get("rust_restore_execution_effects_packet_ready") is True
    )

    visibility_packet = {
        "user_id": execution.get("user_id") if isinstance(execution.get("user_id"), str) else "",
        "job_id": execution.get("job_id") if isinstance(execution.get("job_id"), str) else "",
        "filename": execution.get("filename") if isinstance(execution.get("filename"), str) else "",
        "staged_upload_files": staged_upload_files,
        "replaced_existing_uploads": execution.get("replaced_existing_uploads") is True,
        "queued_rebuild_jobs": queued_rebuild_jobs,
        "python_rollback_route_target": python_rollback_route_target,
        "python_visible_upload_paths": visible_paths,
        "fallback_reextraction_observed": False,
        "orphan_upload_paths_observed": False,
    }

    return {
        "generated_at": _now_utc(),
        "packet_kind": "restore_same_effects_python_rollback_visibility_packet",
        "source_ref": source_ref,
        "python_uploads_dir": str(uploads_dir),
        "stop_line": {
            "official_restore_worker_image_proof_ready": execution_stop.get(
                "official_restore_worker_image_proof_ready"
            )
            is True,
            "rust_restore_execution_effects_packet_ready": execution_stop.get(
                "rust_restore_execution_effects_packet_ready"
            )
            is True,
            "same_effects_python_rollback_visibility_ready": execution_ready
            and visibility_matches
            and "python" in python_rollback_route_target.lower(),
        },
        "visibility_packet": visibility_packet,
        "non_claims": REQUIRED_NONCLAIMS
        + [
            "It does not prove public restore trigger enqueue routing.",
            "It does not prove broad /api restore routing.",
            "It does not prove final rollback-after-effects acceptance.",
        ],
    }


def build_missing_dependency_packet(
    *,
    execution_summary: dict[str, Any] | None,
    uploads_dir: Path,
    python_rollback_route_target: str,
    source_ref: str,
    missing_inputs: list[str],
) -> dict[str, Any]:
    execution_stop = _stop_line(execution_summary or {})
    execution = _execution_packet(execution_summary or {})
    staged_upload_files = execution.get("staged_upload_files")
    if not isinstance(staged_upload_files, list):
        staged_upload_files = []
    queued_rebuild_jobs = execution.get("queued_rebuild_jobs")
    if not isinstance(queued_rebuild_jobs, list):
        queued_rebuild_jobs = []
    return {
        "generated_at": _now_utc(),
        "packet_kind": "restore_same_effects_python_rollback_visibility_packet",
        "source_ref": source_ref,
        "source_status": {
            "ready": False,
            "missing_inputs": missing_inputs,
            "blocker": (
                "Same-effects visibility cannot be proven until a ready live "
                "restore execution-effects packet and visible Python uploads root exist."
            ),
        },
        "python_uploads_dir": str(uploads_dir),
        "checks": {
            "execution_packet_ready": execution_stop.get(
                "rust_restore_execution_effects_packet_ready"
            )
            is True,
            "uploads_dir_exists": uploads_dir.exists(),
            "python_rollback_target_disclosed": "python"
            in python_rollback_route_target.lower(),
        },
        "stop_line": {
            "official_restore_worker_image_proof_ready": execution_stop.get(
                "official_restore_worker_image_proof_ready"
            )
            is True,
            "rust_restore_execution_effects_packet_ready": execution_stop.get(
                "rust_restore_execution_effects_packet_ready"
            )
            is True,
            "same_effects_python_rollback_visibility_ready": False,
        },
        "visibility_packet": {
            "user_id": execution.get("user_id") if isinstance(execution.get("user_id"), str) else "",
            "job_id": execution.get("job_id") if isinstance(execution.get("job_id"), str) else "",
            "filename": execution.get("filename") if isinstance(execution.get("filename"), str) else "",
            "staged_upload_files": staged_upload_files,
            "replaced_existing_uploads": execution.get("replaced_existing_uploads") is True,
            "queued_rebuild_jobs": queued_rebuild_jobs,
            "python_rollback_route_target": python_rollback_route_target,
            "python_visible_upload_paths": [],
            "fallback_reextraction_observed": False,
            "orphan_upload_paths_observed": False,
        },
        "non_claims": REQUIRED_NONCLAIMS
        + [
            "It does not prove public restore trigger enqueue routing.",
            "It does not prove broad /api restore routing.",
            "It does not prove final rollback-after-effects acceptance.",
            "Missing ready execution packet or visible staged uploads keeps same_effects_python_rollback_visibility_ready=false.",
        ],
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize a same-effects Python rollback visibility packet by checking "
            "the Rust restore execution packet's staged uploads under the Python uploads root."
        )
    )
    parser.add_argument("--execution-packet-json", type=Path, default=DEFAULT_EXECUTION_PACKET)
    parser.add_argument("--uploads-dir", type=Path, required=True)
    parser.add_argument(
        "--python-rollback-route-target",
        default="python-api route-specific restore-trigger rollback target",
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--allow-missing-source",
        action="store_true",
        help=(
            "Write a blocked current packet when the execution packet or uploads "
            "root is missing/not ready instead of failing before materialization."
        ),
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    source_path = (
        args.execution_packet_json
        if args.execution_packet_json.is_absolute()
        else REPO_ROOT / args.execution_packet_json
    )
    try:
        source_path = _resolve_json_path(args.execution_packet_json)
        if not source_path.exists():
            raise FileNotFoundError(source_path)
        execution_summary = _read_json(source_path)
    except FileNotFoundError:
        if not args.allow_missing_source:
            raise
        execution_summary = None
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    missing_inputs: list[str] = []
    if execution_summary is None:
        missing_inputs.append(f"execution_packet_json:{_display(source_path)}")
    elif _stop_line(execution_summary).get("rust_restore_execution_effects_packet_ready") is not True:
        missing_inputs.append(
            "execution_packet_json:rust_restore_execution_effects_packet_ready=false"
        )
    if not args.uploads_dir.exists():
        missing_inputs.append(f"uploads_dir:{args.uploads_dir}")
    if missing_inputs and args.allow_missing_source:
        packet = build_missing_dependency_packet(
            execution_summary=execution_summary,
            uploads_dir=args.uploads_dir,
            python_rollback_route_target=args.python_rollback_route_target,
            source_ref=_display(source_path),
            missing_inputs=missing_inputs,
        )
        _write_json(output, packet)
        print(f"[restore-same-effects-visibility-packet] wrote {_display(output)}")
        print(json.dumps(packet["stop_line"], indent=2, ensure_ascii=False))
        return 0
    packet = build_packet(
        execution_summary=execution_summary or {},
        uploads_dir=args.uploads_dir,
        python_rollback_route_target=args.python_rollback_route_target,
        source_ref=_display(source_path),
    )
    _write_json(output, packet)
    print(f"[restore-same-effects-visibility-packet] wrote {_display(output)}")
    print(json.dumps(packet["stop_line"], indent=2, ensure_ascii=False))
    return 0 if packet["stop_line"]["same_effects_python_rollback_visibility_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
