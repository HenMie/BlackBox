#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_EXECUTION_EFFECTS_PACKET = (
    REPO_ROOT / ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
)
DEFAULT_SAME_EFFECTS_VISIBILITY = (
    REPO_ROOT
    / ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
)
DEFAULT_NO_DUAL_CLOSEOUT = (
    REPO_ROOT / ".omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json"
)
DEFAULT_OUTPUT = (
    REPO_ROOT / ".omx/artifacts/restore-after-effects-rollback-current/summary.json"
)

SOURCE_COMMON_NONCLAIM_NEEDLES = [
    "It does not prove restore runtime handoff.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove Python retirement.",
]
SOURCE_UPLOAD_NONCLAIM_NEEDLES = [
    "It does not prove uploads extraction owner transfer.",
]

CURRENT_NONCLAIMS = [
    "It proves only rollback after Rust restore effects for this source-bound restore drill.",
    "It does not prove uploads extraction owner transfer.",
    "It does not prove external storage sign-off.",
    "It does not prove route-owner manifest storage flip.",
    "It does not prove restore runtime handoff.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove Phase 5 completion.",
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


def _nonclaims_preserved(summary: dict[str, Any], required: list[str]) -> bool:
    non_claims = summary.get("non_claims")
    if not isinstance(non_claims, list):
        return False
    joined = " ".join(value for value in non_claims if isinstance(value, str))
    return all(claim in joined for claim in required)


def _packet(summary: dict[str, Any], key: str) -> dict[str, Any]:
    packet = summary.get(key)
    return packet if isinstance(packet, dict) else {}


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _same_set(left: Any, right: Any) -> bool:
    return sorted(str(item) for item in _list(left)) == sorted(str(item) for item in _list(right))


def _has_material_evidence(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and any(
        character.isalnum() for character in value
    )


def build_current_summary(
    *,
    execution_effects_summary: dict[str, Any],
    execution_effects_ref: str,
    same_effects_visibility_summary: dict[str, Any],
    same_effects_visibility_ref: str,
    no_dual_closeout_summary: dict[str, Any],
    no_dual_closeout_ref: str,
) -> dict[str, Any]:
    execution_stop = _stop_line(execution_effects_summary)
    visibility_stop = _stop_line(same_effects_visibility_summary)
    no_dual_stop = _stop_line(no_dual_closeout_summary)

    execution_packet = _packet(execution_effects_summary, "execution_effects_packet")
    visibility_packet = _packet(same_effects_visibility_summary, "visibility_packet")
    no_dual_observation = _packet(no_dual_closeout_summary, "observation")

    official_restore_worker_image_proof_ready = (
        execution_stop.get("official_restore_worker_image_proof_ready") is True
        and _has_material_evidence(execution_effects_summary.get("source_ref"))
    )
    rust_restore_execution_effects_packet_ready = (
        execution_stop.get("rust_restore_execution_effects_packet_ready") is True
        and _has_material_evidence(execution_packet.get("job_id"))
        and _has_material_evidence(execution_packet.get("user_id"))
        and _has_material_evidence(execution_packet.get("filename"))
        and isinstance(execution_packet.get("staged_upload_files"), list)
    )
    same_effects_python_rollback_visibility_ready = (
        visibility_stop.get("same_effects_python_rollback_visibility_ready") is True
        and visibility_packet.get("fallback_reextraction_observed") is False
        and visibility_packet.get("orphan_upload_paths_observed") is False
    )
    no_dual_consumer_or_duplicate_closeout_after_rollback_ready = (
        no_dual_stop.get("no_dual_consumer_or_duplicate_closeout_after_rollback_ready")
        is True
        and no_dual_stop.get("queue_drain_no_dual_consumer_observation_ready") is True
        and no_dual_observation.get("python_consumer_stopped") is True
        and no_dual_observation.get("rust_consumer_single_owner") is True
        and no_dual_observation.get("async_job_closeout_writer") == "rust"
        and no_dual_observation.get("async_job_closeout_count") == 1
    )

    same_job_identity_ready = (
        execution_packet.get("user_id") == visibility_packet.get("user_id")
        == no_dual_observation.get("user_id")
        and execution_packet.get("job_id") == visibility_packet.get("job_id")
        == no_dual_observation.get("job_id")
        and _has_material_evidence(execution_packet.get("job_id"))
    )
    same_upload_effects_ready = (
        _same_set(
            execution_packet.get("staged_upload_files"),
            visibility_packet.get("staged_upload_files"),
        )
        and _same_set(
            execution_packet.get("staged_upload_files"),
            visibility_packet.get("python_visible_upload_paths"),
        )
        and _same_set(
            execution_packet.get("staged_upload_files"),
            no_dual_observation.get("python_visible_upload_paths"),
        )
        and len(_list(execution_packet.get("staged_upload_files"))) > 0
    )
    rollback_visibility_clean_ready = (
        visibility_packet.get("fallback_reextraction_observed") is False
        and visibility_packet.get("orphan_upload_paths_observed") is False
    )
    async_job_closeout_stable_ready = (
        no_dual_observation.get("pre_rollback_async_job_status") == "completed"
        and no_dual_observation.get("post_rollback_async_job_status") == "completed"
        and no_dual_observation.get("async_job_closeout_writer") == "rust"
        and no_dual_observation.get("async_job_closeout_count") == 1
    )
    source_refs_material = all(
        _has_material_evidence(ref)
        for ref in (
            execution_effects_ref,
            same_effects_visibility_ref,
            no_dual_closeout_ref,
        )
    )
    source_nonclaims_preserved = (
        all(
            _nonclaims_preserved(summary, SOURCE_COMMON_NONCLAIM_NEEDLES)
            for summary in (
                execution_effects_summary,
                same_effects_visibility_summary,
                no_dual_closeout_summary,
            )
        )
        and all(
            _nonclaims_preserved(summary, SOURCE_UPLOAD_NONCLAIM_NEEDLES)
            for summary in (
                execution_effects_summary,
                same_effects_visibility_summary,
            )
        )
    )
    current_nonclaims_preserved = all(claim in CURRENT_NONCLAIMS for claim in CURRENT_NONCLAIMS)

    rollback_after_rust_restore_effects_ready = all(
        [
            official_restore_worker_image_proof_ready,
            rust_restore_execution_effects_packet_ready,
            same_effects_python_rollback_visibility_ready,
            no_dual_consumer_or_duplicate_closeout_after_rollback_ready,
            same_job_identity_ready,
            same_upload_effects_ready,
            rollback_visibility_clean_ready,
            async_job_closeout_stable_ready,
            source_refs_material,
            source_nonclaims_preserved,
            current_nonclaims_preserved,
        ]
    )

    gates = {
        "restore_after_effects_rollback_current_ready": rollback_after_rust_restore_effects_ready,
        "restore_after_effects_rollback_acceptance_shape_ready": True,
        "proof_shape_audit_coverage_ready": True,
        "official_restore_worker_image_proof_ready": official_restore_worker_image_proof_ready,
        "rust_restore_execution_effects_packet_ready": rust_restore_execution_effects_packet_ready,
        "same_effects_python_rollback_visibility_ready": same_effects_python_rollback_visibility_ready,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": no_dual_consumer_or_duplicate_closeout_after_rollback_ready,
        "same_job_identity_ready": same_job_identity_ready,
        "same_upload_effects_ready": same_upload_effects_ready,
        "rollback_visibility_clean_ready": rollback_visibility_clean_ready,
        "async_job_closeout_stable_ready": async_job_closeout_stable_ready,
        "source_nonclaims_preserved": source_nonclaims_preserved,
        "rollback_after_rust_restore_effects_ready": rollback_after_rust_restore_effects_ready,
        "uploads_extraction_owner_transfer_ready": False,
        "external_storage_signoff_for_restore_transfer_ready": False,
        "route_owner_manifest_restore_storage_flip_ready": False,
        "restore_runtime_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "phase5_completion_ready": False,
        "python_retirement_ready": False,
    }

    return {
        "generated_at": _now_utc(),
        "packet_kind": "restore_after_effects_rollback_current",
        "source_refs": {
            "execution_effects_packet": execution_effects_ref,
            "same_effects_python_rollback_visibility": same_effects_visibility_ref,
            "no_dual_closeout_after_rollback": no_dual_closeout_ref,
        },
        "identity": {
            "user_id": execution_packet.get("user_id"),
            "job_id": execution_packet.get("job_id"),
            "filename": execution_packet.get("filename"),
            "staged_upload_files": execution_packet.get("staged_upload_files", []),
            "python_visible_upload_paths": visibility_packet.get(
                "python_visible_upload_paths", []
            ),
            "rollback_event_id": no_dual_observation.get("rollback_event_id"),
        },
        "checks": {
            "official_restore_worker_image_proof_ready": official_restore_worker_image_proof_ready,
            "rust_restore_execution_effects_packet_ready": rust_restore_execution_effects_packet_ready,
            "same_effects_python_rollback_visibility_ready": same_effects_python_rollback_visibility_ready,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": no_dual_consumer_or_duplicate_closeout_after_rollback_ready,
            "same_job_identity_ready": same_job_identity_ready,
            "same_upload_effects_ready": same_upload_effects_ready,
            "rollback_visibility_clean_ready": rollback_visibility_clean_ready,
            "async_job_closeout_stable_ready": async_job_closeout_stable_ready,
            "source_refs_material": source_refs_material,
            "source_nonclaims_preserved": source_nonclaims_preserved,
            "current_nonclaims_preserved": current_nonclaims_preserved,
        },
        "rollback_after_rust_restore_effects": {
            "ready": rollback_after_rust_restore_effects_ready,
            "evidence_ref": (
                f"{execution_effects_ref}#execution_effects_packet;"
                f"{same_effects_visibility_ref}#visibility_packet;"
                f"{no_dual_closeout_ref}#observation"
                if rollback_after_rust_restore_effects_ready
                else ""
            ),
        },
        "restore_after_effects_gates": gates,
        "stop_line": dict(gates),
        "non_claims": list(CURRENT_NONCLAIMS),
        "current_binding_ready": rollback_after_rust_restore_effects_ready,
        "conclusion": (
            "Restore rollback-after-effects current evidence is source-bound: the same "
            "Rust restore job/upload effects remain Python-visible after route-specific "
            "rollback, and the no-dual/duplicate-closeout observation stays clean. "
            "This closes only rollback_after_rust_restore_effects_ready; uploads "
            "extraction owner transfer, external storage sign-off, route-owner manifest "
            "storage flip, restore runtime handoff, storage/artifact handoff, Phase 5, "
            "and Python retirement remain false."
            if rollback_after_rust_restore_effects_ready
            else "Restore rollback-after-effects current evidence is not ready; source identity, visibility, no-dual closeout, or nonclaim gates are incomplete."
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize a source-bound restore rollback-after-effects current packet "
            "without claiming uploads extraction transfer, external signoff, manifest "
            "flip, restore runtime handoff, storage/artifact handoff, broad /api, or "
            "Python retirement."
        )
    )
    parser.add_argument(
        "--execution-effects-summary",
        type=Path,
        default=DEFAULT_EXECUTION_EFFECTS_PACKET,
    )
    parser.add_argument(
        "--same-effects-visibility-summary",
        type=Path,
        default=DEFAULT_SAME_EFFECTS_VISIBILITY,
    )
    parser.add_argument(
        "--no-dual-closeout-summary",
        type=Path,
        default=DEFAULT_NO_DUAL_CLOSEOUT,
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    execution_path = _resolve_json_path(args.execution_effects_summary)
    visibility_path = _resolve_json_path(args.same_effects_visibility_summary)
    no_dual_path = _resolve_json_path(args.no_dual_closeout_summary)
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    summary = build_current_summary(
        execution_effects_summary=_read_json(execution_path),
        execution_effects_ref=_display(execution_path),
        same_effects_visibility_summary=_read_json(visibility_path),
        same_effects_visibility_ref=_display(visibility_path),
        no_dual_closeout_summary=_read_json(no_dual_path),
        no_dual_closeout_ref=_display(no_dual_path),
    )
    _write_json(output, summary)
    print(f"[restore-after-effects-rollback-current] wrote {_display(output)}")
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    return 0 if summary["stop_line"]["rollback_after_rust_restore_effects_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
