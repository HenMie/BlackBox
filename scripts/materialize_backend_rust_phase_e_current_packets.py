#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
RESTORE_CURRENT_PACKET = REPO_ROOT / ".omx/artifacts/restore-handoff-current/summary.json"
MEDIA_CURRENT_PACKET = REPO_ROOT / ".omx/artifacts/media-current/summary.json"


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


def _stop_line(summary: dict[str, Any]) -> dict[str, Any]:
    stop_line = summary.get("stop_line", {})
    return stop_line if isinstance(stop_line, dict) else {}


def _gates(summary: dict[str, Any], key: str) -> dict[str, Any]:
    gates = summary.get(key, {})
    return gates if isinstance(gates, dict) else {}


def _ready_ref(ready: bool, evidence_ref: str) -> dict[str, Any]:
    return {"ready": bool(ready), "evidence_ref": evidence_ref if ready else ""}


def _source_refs(**paths: Path) -> dict[str, str]:
    return {name: _display(_resolve_json_path(path)) for name, path in paths.items()}


def build_restore_current_packet(
    *,
    restore_handoff_summary: dict[str, Any],
    restore_handoff_ref: str,
    restore_live_probe_summary: dict[str, Any],
    restore_live_probe_ref: str,
    public_route_family_summary: dict[str, Any],
    public_route_family_ref: str,
    route_owner_schema_summary: dict[str, Any],
    route_owner_schema_ref: str,
    storage_artifact_blocker_summary: dict[str, Any],
    storage_artifact_blocker_ref: str,
    restore_closeout_summary: dict[str, Any] | None = None,
    restore_closeout_ref: str = "",
    restore_rollback_policy_summary: dict[str, Any] | None = None,
    restore_rollback_policy_ref: str = "",
) -> dict[str, Any]:
    restore_stop = _stop_line(restore_handoff_summary)
    restore_gates = _gates(restore_handoff_summary, "restore_handoff_gates")
    restore_closeout_current = _gates(
        restore_closeout_summary or {}, "restore_closeout_current"
    )
    restore_rollback_policy_current = _gates(
        restore_rollback_policy_summary or {}, "restore_rollback_policy_current"
    )
    live_probe_stop = _stop_line(restore_live_probe_summary)
    public_route_stop = _stop_line(public_route_family_summary)
    route_owner_stop = _stop_line(route_owner_schema_summary)
    storage_stop = _stop_line(storage_artifact_blocker_summary)

    live_probe_ready = (
        live_probe_stop.get("restore_runtime_live_probe_executable") is True
        and live_probe_stop.get("restore_worker_container_ready") is True
        and live_probe_stop.get("python_old_restore_consumer_shutdown_proof_ready")
        is True
        and live_probe_stop.get("queue_drain_no_dual_consumer_observation_ready")
        is True
        and live_probe_stop.get("restore_executor_live_handoff_ready") is True
    )
    status_closeout_ready = (
        bool(restore_closeout_ref)
        and restore_closeout_current.get("restore_closeout_current_ready") is True
        and restore_closeout_current.get(
            "restore_status_closeout_parity_evidence_ready"
        )
        is True
    )
    in_flight_rollback_ready = (
        bool(restore_rollback_policy_ref)
        and restore_rollback_policy_current.get("restore_rollback_policy_current_ready")
        is True
        and restore_rollback_policy_current.get(
            "restore_in_flight_rollback_policy_ready"
        )
        is True
    )
    rollback_after_effects_ready = (
        bool(restore_rollback_policy_ref)
        and restore_rollback_policy_current.get("restore_rollback_policy_current_ready")
        is True
        and restore_rollback_policy_current.get(
            "rollback_after_rust_restore_effects_ready"
        )
        is True
    )

    return {
        "generated_at": _now_utc(),
        "packet_kind": "restore_handoff_current_evidence",
        "restore_handoff_packet": _ready_ref(
            restore_gates.get("restore_handoff_evidence_packet_ready") is True,
            f"{restore_handoff_ref}#restore_handoff_gates.restore_handoff_evidence_packet_ready",
        ),
        "restore_worker_runtime_unit": _ready_ref(
            restore_gates.get("restore_worker_runtime_unit_ready") is True,
            f"{restore_handoff_ref}#restore_handoff_gates.restore_worker_runtime_unit_ready",
        ),
        "restore_live_probe_observation": _ready_ref(
            live_probe_ready,
            f"{restore_live_probe_ref}#stop_line.restore_executor_live_handoff_ready",
        ),
        "stage_swap_parity_plan": _ready_ref(
            restore_gates.get("stage_and_swap_parity_plan_ready") is True
            and restore_gates.get("restore_stage_swap_parity_truth_ready") is True,
            f"{restore_handoff_ref}#restore_handoff_gates.stage_and_swap_parity_plan_ready",
        ),
        "restore_status_closeout_parity_evidence": _ready_ref(
            status_closeout_ready,
            f"{restore_closeout_ref}#restore_closeout_current.restore_status_closeout_parity_evidence_ready",
        ),
        "restore_in_flight_rollback_policy_evidence": _ready_ref(
            in_flight_rollback_ready,
            f"{restore_rollback_policy_ref}#restore_rollback_policy_current.restore_in_flight_rollback_policy_ready",
        ),
        "rollback_after_rust_restore_effects_evidence": _ready_ref(
            rollback_after_effects_ready,
            f"{restore_rollback_policy_ref}#restore_rollback_policy_current.rollback_after_rust_restore_effects_ready",
        ),
        "stop_line": {
            "restore_handoff_evidence_truth_ready": restore_stop.get(
                "restore_handoff_evidence_truth_ready"
            )
            is True,
            "restore_stage_swap_parity_truth_ready": restore_gates.get(
                "restore_stage_swap_parity_truth_ready"
            )
            is True,
            "public_route_family_matrix_truth_ready": public_route_stop.get(
                "public_route_family_matrix_truth_ready"
            )
            is True,
            "route_owner_manifest_schema_truth_ready": route_owner_stop.get(
                "route_owner_manifest_schema_truth_ready"
            )
            is True,
            "storage_artifact_blocker_truth_ready": storage_stop.get(
                "storage_artifact_blocker_truth_ready"
            )
            is True,
        },
        "non_claims": [
            "not restore/import execution",
            "not restore/import status closeout handoff",
            "not restore runtime handoff",
            "not storage/artifact ownership handoff",
            "not broad /api cutover",
            "not Python retirement",
        ],
        "source_summaries": {
            "restore_handoff": restore_handoff_ref,
            "restore_live_probe": restore_live_probe_ref,
            "public_route_family": public_route_family_ref,
            "route_owner_schema": route_owner_schema_ref,
            "storage_artifact_blocker": storage_artifact_blocker_ref,
            "restore_closeout": restore_closeout_ref,
            "restore_rollback_policy": restore_rollback_policy_ref,
        },
    }


def build_media_current_packet(
    *,
    media_owner_summary: dict[str, Any],
    media_owner_ref: str,
    broad_api_summary: dict[str, Any],
    broad_api_ref: str,
    public_route_family_summary: dict[str, Any],
    public_route_family_ref: str,
    storage_artifact_blocker_summary: dict[str, Any],
    storage_artifact_blocker_ref: str,
) -> dict[str, Any]:
    media_stop = _stop_line(media_owner_summary)
    broad_api_stop = _stop_line(broad_api_summary)
    public_route_stop = _stop_line(public_route_family_summary)
    storage_stop = _stop_line(storage_artifact_blocker_summary)

    media_truth_ready = media_stop.get("media_owner_truth_ready") is True
    route_family_truth_ready = (
        public_route_stop.get("public_route_family_matrix_truth_ready") is True
    )
    storage_blocker_truth_ready = (
        storage_stop.get("storage_artifact_blocker_truth_ready") is True
    )

    return {
        "generated_at": _now_utc(),
        "packet_kind": "media_current_evidence",
        "metadata_list_exception": _ready_ref(
            media_truth_ready and route_family_truth_ready,
            f"{media_owner_ref}#stop_line.media_owner_truth_ready",
        ),
        "candidate_write_helper_boundary": _ready_ref(
            media_truth_ready,
            f"{media_owner_ref}#stop_line.media_route_sources_ready",
        ),
        "route_family_storage_boundary": _ready_ref(
            route_family_truth_ready and storage_blocker_truth_ready,
            f"{public_route_family_ref}#stop_line.public_route_family_matrix_truth_ready",
        ),
        "stop_line": {
            "media_owner_truth_ready": media_truth_ready,
            "broad_api_default_unchanged": broad_api_stop.get(
                "broad_public_api_blocker_truth_ready"
            )
            is True,
            "route_family_cutover_blocked": route_family_truth_ready,
            "storage_artifact_handoff_blocked": storage_blocker_truth_ready,
        },
        "non_claims": [
            "It does not prove image job runtime ownership handoff.",
            "It does not prove generated-image MediaAsset / MessageMedia ownership handoff.",
            "It does not prove media upload/delete/file-serving ownership handoff.",
            "It does not prove route-family-complete public media cutover.",
            "It does not prove Phase 5 decommission.",
            "It does not prove Python retirement.",
        ],
        "source_summaries": {
            "media_owner": media_owner_ref,
            "broad_api": broad_api_ref,
            "public_route_family": public_route_family_ref,
            "storage_artifact_blocker": storage_artifact_blocker_ref,
        },
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize Phase E current evidence packets consumed by storage/restore/media audits."
        )
    )
    parser.add_argument("--restore-handoff-summary", type=Path, required=True)
    parser.add_argument("--restore-live-probe-summary", type=Path, required=True)
    parser.add_argument("--restore-closeout-summary", type=Path)
    parser.add_argument("--restore-rollback-policy-summary", type=Path)
    parser.add_argument("--media-owner-summary", type=Path, required=True)
    parser.add_argument("--broad-api-summary", type=Path, required=True)
    parser.add_argument("--public-route-family-summary", type=Path, required=True)
    parser.add_argument("--route-owner-schema-summary", type=Path, required=True)
    parser.add_argument("--storage-artifact-blocker-summary", type=Path, required=True)
    parser.add_argument("--restore-output", type=Path, default=RESTORE_CURRENT_PACKET)
    parser.add_argument("--media-output", type=Path, default=MEDIA_CURRENT_PACKET)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    paths = {
        "restore_handoff": args.restore_handoff_summary,
        "restore_live_probe": args.restore_live_probe_summary,
        "media_owner": args.media_owner_summary,
        "broad_api": args.broad_api_summary,
        "public_route_family": args.public_route_family_summary,
        "route_owner_schema": args.route_owner_schema_summary,
        "storage_artifact_blocker": args.storage_artifact_blocker_summary,
    }
    refs = _source_refs(**paths)
    restore_closeout_summary = (
        _read_json(args.restore_closeout_summary)
        if args.restore_closeout_summary is not None
        else None
    )
    restore_rollback_policy_summary = (
        _read_json(args.restore_rollback_policy_summary)
        if args.restore_rollback_policy_summary is not None
        else None
    )
    restore_closeout_ref = (
        _display(_resolve_json_path(args.restore_closeout_summary))
        if args.restore_closeout_summary is not None
        else ""
    )
    restore_rollback_policy_ref = (
        _display(_resolve_json_path(args.restore_rollback_policy_summary))
        if args.restore_rollback_policy_summary is not None
        else ""
    )
    restore_packet = build_restore_current_packet(
        restore_handoff_summary=_read_json(args.restore_handoff_summary),
        restore_handoff_ref=refs["restore_handoff"],
        restore_live_probe_summary=_read_json(args.restore_live_probe_summary),
        restore_live_probe_ref=refs["restore_live_probe"],
        public_route_family_summary=_read_json(args.public_route_family_summary),
        public_route_family_ref=refs["public_route_family"],
        route_owner_schema_summary=_read_json(args.route_owner_schema_summary),
        route_owner_schema_ref=refs["route_owner_schema"],
        storage_artifact_blocker_summary=_read_json(args.storage_artifact_blocker_summary),
        storage_artifact_blocker_ref=refs["storage_artifact_blocker"],
        restore_closeout_summary=restore_closeout_summary,
        restore_closeout_ref=restore_closeout_ref,
        restore_rollback_policy_summary=restore_rollback_policy_summary,
        restore_rollback_policy_ref=restore_rollback_policy_ref,
    )
    media_packet = build_media_current_packet(
        media_owner_summary=_read_json(args.media_owner_summary),
        media_owner_ref=refs["media_owner"],
        broad_api_summary=_read_json(args.broad_api_summary),
        broad_api_ref=refs["broad_api"],
        public_route_family_summary=_read_json(args.public_route_family_summary),
        public_route_family_ref=refs["public_route_family"],
        storage_artifact_blocker_summary=_read_json(args.storage_artifact_blocker_summary),
        storage_artifact_blocker_ref=refs["storage_artifact_blocker"],
    )
    restore_output = args.restore_output if args.restore_output.is_absolute() else REPO_ROOT / args.restore_output
    media_output = args.media_output if args.media_output.is_absolute() else REPO_ROOT / args.media_output
    _write_json(restore_output, restore_packet)
    _write_json(media_output, media_packet)
    print(f"[phase-e-current-packets] wrote {_display(restore_output)}")
    print(f"[phase-e-current-packets] wrote {_display(media_output)}")
    print(
        json.dumps(
            {
                "restore_stop_line": restore_packet["stop_line"],
                "media_stop_line": media_packet["stop_line"],
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
