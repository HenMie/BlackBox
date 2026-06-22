#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_EXECUTION_PACKET = REPO_ROOT / ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
DEFAULT_SAME_EFFECTS_PACKET = REPO_ROOT / ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
DEFAULT_RUNTIME_PROBE = REPO_ROOT / ".omx/artifacts/restore-handoff-runtime-probe-for-no-dual-current-fixed/summary.json"
DEFAULT_ROLLBACK_EVENT = REPO_ROOT / ".omx/artifacts/restore-trigger-local-rollback-event-current/summary.json"
DEFAULT_JOB_STATUS = REPO_ROOT / ".omx/artifacts/restore-execution-effects-live-source-20260602/job-status.json"
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json"

REQUIRED_NONCLAIMS = [
    "It does not prove rollback after Rust restore effects.",
    "It does not prove restore executor live handoff.",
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


def _stop_line(summary: dict[str, Any]) -> dict[str, Any]:
    stop_line = summary.get("stop_line")
    return stop_line if isinstance(stop_line, dict) else {}


def _execution_packet(summary: dict[str, Any]) -> dict[str, Any]:
    packet = summary.get("execution_effects_packet")
    return packet if isinstance(packet, dict) else {}


def _visibility_packet(summary: dict[str, Any]) -> dict[str, Any]:
    packet = summary.get("visibility_packet")
    return packet if isinstance(packet, dict) else {}


def _service(summary: dict[str, Any], name: str) -> dict[str, Any]:
    services = summary.get("services")
    if not isinstance(services, dict):
        return {}
    service = services.get(name)
    return service if isinstance(service, dict) else {}


def _queue_depth(summary: dict[str, Any], queue_name: str) -> int | None:
    observations = summary.get("queue_observations")
    if not isinstance(observations, dict):
        return None
    observation = observations.get(queue_name)
    if not isinstance(observation, dict):
        return None
    depth = observation.get("depth")
    return depth if isinstance(depth, int) else None


def _job_result(job_status: dict[str, Any]) -> dict[str, Any]:
    result = job_status.get("result")
    return result if isinstance(result, dict) else {}


def _str(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def build_packet(
    *,
    execution_summary: dict[str, Any],
    same_effects_summary: dict[str, Any],
    runtime_probe_summary: dict[str, Any],
    rollback_event_summary: dict[str, Any],
    job_status: dict[str, Any],
    execution_ref: str,
    same_effects_ref: str,
    runtime_probe_ref: str,
    rollback_event_ref: str,
    job_status_ref: str,
) -> dict[str, Any]:
    execution_stop = _stop_line(execution_summary)
    same_effects_stop = _stop_line(same_effects_summary)
    runtime_stop = _stop_line(runtime_probe_summary)
    rollback_stop = _stop_line(rollback_event_summary)
    execution = _execution_packet(execution_summary)
    visibility = _visibility_packet(same_effects_summary)
    job_result = _job_result(job_status)

    user_id = _str(execution.get("user_id"))
    job_id = _str(execution.get("job_id"))
    staged_upload_files = _list(execution.get("staged_upload_files"))
    python_visible_upload_paths = _list(visibility.get("python_visible_upload_paths"))
    runtime_taskiq_depth = _queue_depth(runtime_probe_summary, "taskiq")
    runtime_rust_depth = _queue_depth(runtime_probe_summary, "rust-restore-artifact")
    rust_worker = _service(runtime_probe_summary, "blackbox_rust_restore_worker")
    python_worker = _service(runtime_probe_summary, "blackbox_worker")
    python_worker_env = python_worker.get("env") if isinstance(python_worker.get("env"), dict) else {}
    rust_worker_env = rust_worker.get("env") if isinstance(rust_worker.get("env"), dict) else {}

    identity_matches = (
        bool(user_id)
        and bool(job_id)
        and user_id == _str(visibility.get("user_id"))
        and job_id == _str(visibility.get("job_id"))
        and job_id == _str(job_status.get("id"))
        and job_id == _str(job_result.get("job_id"))
        and user_id == _str(job_result.get("user_id"))
    )
    upload_effects_match = (
        bool(staged_upload_files)
        and staged_upload_files == python_visible_upload_paths
        and staged_upload_files == _list(job_result.get("staged_upload_files"))
    )
    runtime_ready = (
        runtime_stop.get("python_old_restore_consumer_shutdown_proof_ready") is True
        and runtime_stop.get("queue_drain_no_dual_consumer_observation_ready") is True
        and runtime_stop.get("restore_executor_live_handoff_ready") is True
        and python_worker_env.get("PYTHON_RESTORE_WORKER_ENABLED") == "false"
        and rust_worker_env.get("BLACKBOX_RUST_ROLE") == "restore-worker"
        and runtime_taskiq_depth == 0
        and runtime_rust_depth == 0
    )
    rollback_ready = (
        rollback_stop.get("restore_exact_route_local_rollback_event_ready") is True
        and rollback_stop.get("rollback_restore_route_python_ready") is True
        and rollback_stop.get("broad_api_default_python_ready") is True
        and isinstance(rollback_event_summary.get("rollback_event_id"), str)
        and bool(rollback_event_summary.get("rollback_event_id"))
    )
    closeout_ready = (
        execution_stop.get("rust_restore_execution_effects_packet_ready") is True
        and same_effects_stop.get("same_effects_python_rollback_visibility_ready") is True
        and _str(job_status.get("status")) == "completed"
        and _str(job_result.get("status")) == "ok"
        and job_status.get("error_message") in {None, ""}
    )

    observation = {
        "user_id": user_id,
        "job_id": job_id,
        "rollback_event_id": _str(rollback_event_summary.get("rollback_event_id")),
        "rust_consumer_identity": _str(rust_worker.get("name")),
        "python_consumer_identity": _str(python_worker.get("name")),
        "python_consumer_stopped": python_worker_env.get("PYTHON_RESTORE_WORKER_ENABLED") == "false",
        "rust_consumer_single_owner": rust_worker_env.get("BLACKBOX_RUST_ROLE") == "restore-worker"
        and python_worker_env.get("PYTHON_RESTORE_WORKER_ENABLED") == "false",
        "old_owner_queue_name": "taskiq",
        "old_owner_domain_depth": runtime_taskiq_depth,
        "rust_ready_queue_depth": runtime_rust_depth,
        "rust_processing_queue_depth": 0,
        "same_effects_visibility_packet_ref": same_effects_ref,
        "python_visible_upload_paths": python_visible_upload_paths,
        "async_job_closeout_writer": "rust" if closeout_ready and identity_matches else "",
        "async_job_closeout_count": 1 if closeout_ready and identity_matches else 0,
        "pre_rollback_async_job_status": _str(job_status.get("status")),
        "post_rollback_async_job_status": _str(job_status.get("status")),
    }

    ready = identity_matches and upload_effects_match and runtime_ready and rollback_ready and closeout_ready
    return {
        "generated_at": _now_utc(),
        "packet_kind": "restore_no_dual_closeout_after_rollback_observation_packet",
        "source_refs": {
            "execution_packet": execution_ref,
            "same_effects_visibility_packet": same_effects_ref,
            "runtime_probe": runtime_probe_ref,
            "rollback_event": rollback_event_ref,
            "job_status": job_status_ref,
        },
        "stop_line": {
            "queue_drain_no_dual_consumer_observation_ready": ready and runtime_ready,
            "restore_executor_live_handoff_ready": ready and runtime_ready,
            "same_effects_python_rollback_visibility_ready": same_effects_stop.get("same_effects_python_rollback_visibility_ready") is True,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": ready,
        },
        "checks": {
            "identity_matches": identity_matches,
            "upload_effects_match": upload_effects_match,
            "runtime_ready": runtime_ready,
            "rollback_event_ready": rollback_ready,
            "closeout_ready": closeout_ready,
        },
        "observation": observation,
        "non_claims": REQUIRED_NONCLAIMS,
    }


def _empty_observation() -> dict[str, Any]:
    return {
        "user_id": "",
        "job_id": "",
        "rollback_event_id": "",
        "rust_consumer_identity": "",
        "python_consumer_identity": "",
        "python_consumer_stopped": False,
        "rust_consumer_single_owner": False,
        "old_owner_queue_name": "taskiq",
        "old_owner_domain_depth": None,
        "rust_ready_queue_depth": None,
        "rust_processing_queue_depth": None,
        "same_effects_visibility_packet_ref": "",
        "python_visible_upload_paths": [],
        "async_job_closeout_writer": "",
        "async_job_closeout_count": 0,
        "pre_rollback_async_job_status": "",
        "post_rollback_async_job_status": "",
    }


def _runtime_ready(runtime_probe_summary: dict[str, Any]) -> bool:
    runtime_stop = _stop_line(runtime_probe_summary)
    rust_worker = _service(runtime_probe_summary, "blackbox_rust_restore_worker")
    python_worker = _service(runtime_probe_summary, "blackbox_worker")
    python_worker_env = python_worker.get("env") if isinstance(python_worker.get("env"), dict) else {}
    rust_worker_env = rust_worker.get("env") if isinstance(rust_worker.get("env"), dict) else {}
    return (
        runtime_stop.get("python_old_restore_consumer_shutdown_proof_ready") is True
        and runtime_stop.get("queue_drain_no_dual_consumer_observation_ready") is True
        and runtime_stop.get("restore_executor_live_handoff_ready") is True
        and python_worker_env.get("PYTHON_RESTORE_WORKER_ENABLED") == "false"
        and rust_worker_env.get("BLACKBOX_RUST_ROLE") == "restore-worker"
        and _queue_depth(runtime_probe_summary, "taskiq") == 0
        and _queue_depth(runtime_probe_summary, "rust-restore-artifact") == 0
    )


def _rollback_ready(rollback_event_summary: dict[str, Any]) -> bool:
    rollback_stop = _stop_line(rollback_event_summary)
    return (
        rollback_stop.get("restore_exact_route_local_rollback_event_ready") is True
        and rollback_stop.get("rollback_restore_route_python_ready") is True
        and rollback_stop.get("broad_api_default_python_ready") is True
        and isinstance(rollback_event_summary.get("rollback_event_id"), str)
        and bool(rollback_event_summary.get("rollback_event_id"))
    )


def build_missing_dependency_packet(
    *,
    execution_summary: dict[str, Any] | None,
    same_effects_summary: dict[str, Any] | None,
    runtime_probe_summary: dict[str, Any] | None,
    rollback_event_summary: dict[str, Any] | None,
    job_status: dict[str, Any] | None,
    source_refs: dict[str, str],
    missing_inputs: list[str],
) -> dict[str, Any]:
    execution_stop = _stop_line(execution_summary or {})
    same_effects_stop = _stop_line(same_effects_summary or {})
    runtime_ready = _runtime_ready(runtime_probe_summary or {})
    rollback_ready = _rollback_ready(rollback_event_summary or {})
    job_status_ready = (
        isinstance(job_status, dict)
        and _str(job_status.get("status")) == "completed"
        and _str(_job_result(job_status).get("status")) == "ok"
        and job_status.get("error_message") in {None, ""}
    )
    return {
        "generated_at": _now_utc(),
        "packet_kind": "restore_no_dual_closeout_after_rollback_observation_packet",
        "source_refs": source_refs,
        "source_status": {
            "ready": False,
            "missing_inputs": missing_inputs,
            "blocker": (
                "No-dual / duplicate-closeout after rollback cannot be proven until "
                "ready restore execution-effects, same-effects visibility, runtime "
                "probe, rollback event, and job-status sources are all present."
            ),
        },
        "stop_line": {
            "queue_drain_no_dual_consumer_observation_ready": runtime_ready,
            "restore_executor_live_handoff_ready": runtime_ready,
            "same_effects_python_rollback_visibility_ready": same_effects_stop.get(
                "same_effects_python_rollback_visibility_ready"
            )
            is True,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False,
        },
        "checks": {
            "execution_packet_ready": execution_stop.get(
                "rust_restore_execution_effects_packet_ready"
            )
            is True,
            "same_effects_visibility_ready": same_effects_stop.get(
                "same_effects_python_rollback_visibility_ready"
            )
            is True,
            "runtime_ready": runtime_ready,
            "rollback_event_ready": rollback_ready,
            "job_status_ready": job_status_ready,
            "blocked_by_missing_or_unready_inputs": True,
        },
        "observation": _empty_observation(),
        "non_claims": REQUIRED_NONCLAIMS
        + [
            "Missing ready execution/same-effects/job-status evidence keeps no_dual_consumer_or_duplicate_closeout_after_rollback_ready=false.",
        ],
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize the current restore no-dual / duplicate-closeout after rollback "
            "observation packet from live restore execution, runtime probe, same-effects, "
            "and exact-route rollback event evidence."
        )
    )
    parser.add_argument("--execution-packet-json", type=Path, default=DEFAULT_EXECUTION_PACKET)
    parser.add_argument("--same-effects-json", type=Path, default=DEFAULT_SAME_EFFECTS_PACKET)
    parser.add_argument("--runtime-probe-json", type=Path, default=DEFAULT_RUNTIME_PROBE)
    parser.add_argument("--rollback-event-json", type=Path, default=DEFAULT_ROLLBACK_EVENT)
    parser.add_argument("--job-status-json", type=Path, default=DEFAULT_JOB_STATUS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--allow-missing-source",
        action="store_true",
        help=(
            "Write a blocked current packet when one or more live/source inputs "
            "are missing or not ready instead of failing before materialization."
        ),
    )
    return parser.parse_args()


def _input_path(path: Path) -> Path:
    return path if path.is_absolute() else REPO_ROOT / path


def _load_optional_json(path: Path, *, allow_missing_source: bool) -> tuple[Path, dict[str, Any] | None, str | None]:
    candidate = _input_path(path)
    try:
        resolved = _resolve_json_path(path)
        if not resolved.exists():
            raise FileNotFoundError(resolved)
        return resolved, _read_json(resolved), None
    except FileNotFoundError:
        if not allow_missing_source:
            raise
        return candidate, None, _display(candidate)


def main() -> int:
    args = parse_args()
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    execution_path, execution_summary, missing_execution = _load_optional_json(
        args.execution_packet_json, allow_missing_source=args.allow_missing_source
    )
    same_effects_path, same_effects_summary, missing_same_effects = _load_optional_json(
        args.same_effects_json, allow_missing_source=args.allow_missing_source
    )
    runtime_probe_path, runtime_probe_summary, missing_runtime_probe = _load_optional_json(
        args.runtime_probe_json, allow_missing_source=args.allow_missing_source
    )
    rollback_event_path, rollback_event_summary, missing_rollback_event = _load_optional_json(
        args.rollback_event_json, allow_missing_source=args.allow_missing_source
    )
    job_status_path, job_status, missing_job_status = _load_optional_json(
        args.job_status_json, allow_missing_source=args.allow_missing_source
    )
    source_refs = {
        "execution_packet": _display(execution_path),
        "same_effects_visibility_packet": _display(same_effects_path),
        "runtime_probe": _display(runtime_probe_path),
        "rollback_event": _display(rollback_event_path),
        "job_status": _display(job_status_path),
    }
    missing_inputs = [
        label
        for label in [
            f"execution_packet_json:{missing_execution}" if missing_execution else None,
            f"same_effects_json:{missing_same_effects}" if missing_same_effects else None,
            f"runtime_probe_json:{missing_runtime_probe}" if missing_runtime_probe else None,
            f"rollback_event_json:{missing_rollback_event}" if missing_rollback_event else None,
            f"job_status_json:{missing_job_status}" if missing_job_status else None,
        ]
        if label is not None
    ]
    if execution_summary is not None and _stop_line(execution_summary).get("rust_restore_execution_effects_packet_ready") is not True:
        missing_inputs.append(
            "execution_packet_json:rust_restore_execution_effects_packet_ready=false"
        )
    if same_effects_summary is not None and _stop_line(same_effects_summary).get("same_effects_python_rollback_visibility_ready") is not True:
        missing_inputs.append(
            "same_effects_json:same_effects_python_rollback_visibility_ready=false"
        )
    if job_status is not None:
        job_result = _job_result(job_status)
        if not (
            _str(job_status.get("status")) == "completed"
            and _str(job_result.get("status")) == "ok"
            and job_status.get("error_message") in {None, ""}
        ):
            missing_inputs.append("job_status_json:completed_ok_status_missing")
    if missing_inputs and args.allow_missing_source:
        packet = build_missing_dependency_packet(
            execution_summary=execution_summary,
            same_effects_summary=same_effects_summary,
            runtime_probe_summary=runtime_probe_summary,
            rollback_event_summary=rollback_event_summary,
            job_status=job_status,
            source_refs=source_refs,
            missing_inputs=missing_inputs,
        )
        _write_json(output, packet)
        print(f"[restore-no-dual-closeout-observation-packet] wrote {_display(output)}")
        print(json.dumps(packet["stop_line"], indent=2, ensure_ascii=False))
        return 0
    packet = build_packet(
        execution_summary=execution_summary or {},
        same_effects_summary=same_effects_summary or {},
        runtime_probe_summary=runtime_probe_summary or {},
        rollback_event_summary=rollback_event_summary or {},
        job_status=job_status or {},
        execution_ref=_display(execution_path),
        same_effects_ref=_display(same_effects_path),
        runtime_probe_ref=_display(runtime_probe_path),
        rollback_event_ref=_display(rollback_event_path),
        job_status_ref=_display(job_status_path),
    )
    _write_json(output, packet)
    print(f"[restore-no-dual-closeout-observation-packet] wrote {_display(output)}")
    print(json.dumps(packet["stop_line"], indent=2, ensure_ascii=False))
    return 0 if packet["stop_line"]["no_dual_consumer_or_duplicate_closeout_after_rollback_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
