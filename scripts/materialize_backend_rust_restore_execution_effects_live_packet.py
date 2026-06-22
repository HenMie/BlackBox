#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_JOB_STATUS = (
    REPO_ROOT / ".omx/artifacts/restore-execution-effects-live-source-20260602/job-status.json"
)
DEFAULT_OUTPUT = (
    REPO_ROOT / ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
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


def _result_payload(job_status: dict[str, Any]) -> dict[str, Any]:
    result = job_status.get("result")
    if isinstance(result, dict):
        return result
    return {}


def _string_value(payload: dict[str, Any], key: str) -> str:
    value = payload.get(key)
    return value if isinstance(value, str) else ""


def _list_value(payload: dict[str, Any], key: str) -> list[Any]:
    value = payload.get(key)
    return value if isinstance(value, list) else []


def _bool_value(payload: dict[str, Any], key: str) -> bool:
    return payload.get(key) is True


def build_packet(
    *,
    job_status: dict[str, Any],
    worker_image: str,
    worker_status: str,
    queue_observation: dict[str, Any],
    queue_injection_method: str,
    source_ref: str,
) -> dict[str, Any]:
    result = _result_payload(job_status)
    queued_rebuild_jobs = _list_value(result, "queued_rebuild_jobs")
    warnings = _list_value(result, "warnings")
    staged_upload_files = _list_value(result, "staged_upload_files")
    error = result.get("error")
    closeout_error_message = job_status.get("error_message")
    if closeout_error_message == "":
        closeout_error_message = None

    execution_effects_packet = {
        "user_id": _string_value(result, "user_id"),
        "job_id": _string_value(result, "job_id") or _string_value(job_status, "id"),
        "filename": _string_value(result, "filename"),
        "status": _string_value(result, "status"),
        "staged_upload_files": staged_upload_files,
        "replaced_existing_uploads": _bool_value(result, "replaced_existing_uploads"),
        "queued_rebuild_jobs": queued_rebuild_jobs,
        "warnings": warnings,
        "error": error,
        "closeout_result": {
            "status": _string_value(result, "status"),
            "staged_upload_files": staged_upload_files,
            "queued_rebuild_jobs": queued_rebuild_jobs,
        },
        "closeout_error_message": closeout_error_message,
    }

    job_completed = job_status.get("status") == "completed"
    image_selected = worker_image.startswith("local/blackbox-rust-restore-worker:")
    worker_healthy = "healthy" in worker_status.lower()
    queue_empty = (
        queue_observation.get("restore_queue_depth") == 0
        and queue_observation.get("restore_dead_letter_depth") == 0
    )
    method_disclosed = queue_injection_method in {
        "manual_restore_execute_envelope",
        "public_restore_trigger_envelope",
    }
    live_effects_ready = (
        job_completed
        and execution_effects_packet["status"] == "ok"
        and bool(execution_effects_packet["user_id"])
        and bool(execution_effects_packet["job_id"])
        and bool(execution_effects_packet["filename"])
        and bool(staged_upload_files)
        and isinstance(execution_effects_packet["replaced_existing_uploads"], bool)
        and isinstance(queued_rebuild_jobs, list)
        and isinstance(warnings, list)
        and queue_empty
        and method_disclosed
    )
    official_image_ready = image_selected and worker_healthy

    return {
        "generated_at": _now_utc(),
        "packet_kind": "restore_execution_effects_live_packet",
        "source_ref": source_ref,
        "queue_injection_method": queue_injection_method,
        "worker": {
            "image": worker_image,
            "status": worker_status,
        },
        "queue_observation": queue_observation,
        "stop_line": {
            "official_restore_worker_image_proof_ready": official_image_ready,
            "rust_restore_execution_effects_packet_ready": official_image_ready
            and live_effects_ready,
        },
        "execution_effects_packet": execution_effects_packet,
        "non_claims": REQUIRED_NONCLAIMS
        + [
            "It does not prove public restore trigger enqueue routing.",
            "It does not prove broad /api restore routing.",
        ],
    }


def _empty_execution_effects_packet() -> dict[str, Any]:
    return {
        "user_id": "",
        "job_id": "",
        "filename": "",
        "status": "",
        "staged_upload_files": [],
        "replaced_existing_uploads": False,
        "queued_rebuild_jobs": [],
        "warnings": [],
        "error": None,
        "closeout_result": {
            "status": "",
            "staged_upload_files": [],
            "queued_rebuild_jobs": [],
        },
        "closeout_error_message": None,
    }


def build_missing_source_packet(
    *,
    missing_inputs: list[str],
    worker_image: str,
    worker_status: str,
    queue_observation: dict[str, Any],
    queue_injection_method: str,
    source_ref: str,
) -> dict[str, Any]:
    image_selected = worker_image.startswith("local/blackbox-rust-restore-worker:")
    worker_healthy = "healthy" in worker_status.lower()
    queue_empty = (
        queue_observation.get("restore_queue_depth") == 0
        and queue_observation.get("restore_dead_letter_depth") == 0
    )
    method_disclosed = queue_injection_method in {
        "manual_restore_execute_envelope",
        "public_restore_trigger_envelope",
    }
    official_image_ready = image_selected and worker_healthy
    return {
        "generated_at": _now_utc(),
        "packet_kind": "restore_execution_effects_live_packet",
        "source_ref": source_ref,
        "source_status": {
            "ready": False,
            "missing_inputs": missing_inputs,
            "blocker": (
                "Live restore execution-effects job-status source is missing or "
                "unreadable, so the execution-effects packet remains blocked."
            ),
        },
        "queue_injection_method": queue_injection_method,
        "worker": {
            "image": worker_image,
            "status": worker_status,
        },
        "queue_observation": queue_observation,
        "checks": {
            "job_status_source_ready": False,
            "worker_image_observed": image_selected,
            "worker_healthy": worker_healthy,
            "queue_empty": queue_empty,
            "queue_injection_method_disclosed": method_disclosed,
        },
        "stop_line": {
            "official_restore_worker_image_proof_ready": official_image_ready,
            "rust_restore_execution_effects_packet_ready": False,
        },
        "execution_effects_packet": _empty_execution_effects_packet(),
        "non_claims": REQUIRED_NONCLAIMS
        + [
            "It does not prove public restore trigger enqueue routing.",
            "It does not prove broad /api restore routing.",
            "Missing live job-status evidence keeps rust_restore_execution_effects_packet_ready=false.",
        ],
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Materialize a live Rust restore execution-effects packet from observed job closeout evidence."
    )
    parser.add_argument("--job-status-json", type=Path, default=DEFAULT_JOB_STATUS)
    parser.add_argument("--worker-image", required=True)
    parser.add_argument("--worker-status", required=True)
    parser.add_argument("--restore-queue-depth", type=int, required=True)
    parser.add_argument("--restore-dead-letter-depth", type=int, required=True)
    parser.add_argument(
        "--queue-injection-method",
        choices=["manual_restore_execute_envelope", "public_restore_trigger_envelope"],
        required=True,
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--allow-missing-source",
        action="store_true",
        help=(
            "Write a blocked current packet when the live job-status source is missing "
            "instead of failing before materialization."
        ),
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    source_path = args.job_status_json if args.job_status_json.is_absolute() else REPO_ROOT / args.job_status_json
    try:
        source_path = _resolve_json_path(args.job_status_json)
        if not source_path.exists():
            raise FileNotFoundError(source_path)
        job_status = _read_json(source_path)
    except FileNotFoundError:
        if not args.allow_missing_source:
            raise
        output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
        packet = build_missing_source_packet(
            missing_inputs=[f"job_status_json:{_display(source_path)}"],
            worker_image=args.worker_image,
            worker_status=args.worker_status,
            queue_observation={
                "restore_queue_depth": args.restore_queue_depth,
                "restore_dead_letter_depth": args.restore_dead_letter_depth,
            },
            queue_injection_method=args.queue_injection_method,
            source_ref=_display(source_path),
        )
        _write_json(output, packet)
        print(f"[restore-execution-effects-live-packet] wrote {_display(output)}")
        print(json.dumps(packet["stop_line"], indent=2, ensure_ascii=False))
        return 0
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    packet = build_packet(
        job_status=job_status,
        worker_image=args.worker_image,
        worker_status=args.worker_status,
        queue_observation={
            "restore_queue_depth": args.restore_queue_depth,
            "restore_dead_letter_depth": args.restore_dead_letter_depth,
        },
        queue_injection_method=args.queue_injection_method,
        source_ref=_display(source_path),
    )
    _write_json(output, packet)
    print(f"[restore-execution-effects-live-packet] wrote {_display(output)}")
    print(json.dumps(packet["stop_line"], indent=2, ensure_ascii=False))
    return 0 if packet["stop_line"]["rust_restore_execution_effects_packet_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
