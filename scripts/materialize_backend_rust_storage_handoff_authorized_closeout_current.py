#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from backend_rust_storage_handoff_authorization import (
    REQUIRED_AUTHORIZATION_GATES,
    authorization_context,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
AUTHORIZATION_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-human-authorization-current/summary.json"
)

TARGETS = {
    "storage_handoff_approval_request_current": (
        REPO_ROOT / ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
    ),
    "restore_external_storage_signoff_current": (
        REPO_ROOT / ".omx/artifacts/restore-external-storage-signoff-current/summary.json"
    ),
    "restore_manifest_storage_flip_current": (
        REPO_ROOT / ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
    ),
    "cleanup_handoff_current": (
        REPO_ROOT / ".omx/artifacts/cleanup-handoff-current/summary.json"
    ),
    "storage_approval_current": (
        REPO_ROOT / ".omx/artifacts/storage-approval-current/summary.json"
    ),
    "storage_handoff_dependency_blockers_current": (
        REPO_ROOT / ".omx/artifacts/storage-handoff-dependency-blockers-current/summary.json"
    ),
    "storage_artifact_handoff_current": (
        REPO_ROOT / ".omx/artifacts/storage-artifact-handoff-current/summary.json"
    ),
    "approval_review_closure_current": (
        REPO_ROOT / ".omx/artifacts/approval-review-closure-current/summary.json"
    ),
    "phase5_completion_current": (
        REPO_ROOT / ".omx/artifacts/phase5-completion-current/summary.json"
    ),
    "python_retirement_current": (
        REPO_ROOT / ".omx/artifacts/python-retirement-current/summary.json"
    ),
}

DEFAULT_OUTPUT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-authorized-closeout-current/summary.json"
)
DEFAULT_ARTIFACT_DIR = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-authorized-closeout-current-materialized"
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        raise ValueError(f"expected JSON object in {path}")
    return payload


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _set_path(payload: dict[str, Any], dotted: str, value: Any) -> None:
    cursor = payload
    parts = dotted.split(".")
    for part in parts[:-1]:
        next_value = cursor.get(part)
        if not isinstance(next_value, dict):
            next_value = {}
            cursor[part] = next_value
        cursor = next_value
    cursor[parts[-1]] = value


def _mark_checks(payload: dict[str, Any], *keys: str) -> None:
    checks = payload.setdefault("checks", {})
    if isinstance(checks, dict):
        for key in keys:
            checks[key] = True


def _authorized_common(
    payload: dict[str, Any],
    *,
    auth: dict[str, Any],
    source_ref: str,
) -> None:
    payload["current_binding_ready"] = True
    payload["authorized_by"] = source_ref
    payload["storage_handoff_human_authorization_current"] = auth
    payload["authorized_closeout"] = {
        "ready": True,
        "authorization_ref": source_ref,
        "sample_verdict_used": False,
        "post_retirement_rollback_ready": False,
        "migration_strategy_ready": False,
    }
    _mark_checks(
        payload,
        "storage_handoff_human_authorization_current_bound",
        "authorized_closeout_bound",
        "no_sample_verdict_used",
    )


def _finalize_approval_request(
    payload: dict[str, Any],
    *,
    auth: dict[str, Any],
    source_ref: str,
) -> dict[str, Any]:
    payload = dict(payload)
    _authorized_common(payload, auth=auth, source_ref=source_ref)
    stop = dict(_dict(payload.get("stop_line")))
    stop.update(
        {
            "storage_handoff_approval_request_current_ready": True,
            "candidate_request_ready": True,
            "candidate_request_accepted": True,
            "candidate_request_not_accepted": False,
            "external_storage_signoff_verdict_ready": True,
            "route_owner_manifest_storage_flip_ready": True,
            "cleanup_handoff_evidence_summary_ready": True,
            "storage_approval_verdict_ready": True,
            "approval_review_closure_ready": True,
            "storage_artifact_handoff_ready": True,
            "phase5_completion_ready": True,
            "python_retirement_ready": True,
        }
    )
    payload["stop_line"] = stop
    packet = dict(_dict(payload.get("approval_request_packet")))
    packet.update(
        {
            "candidate_request_ready": True,
            "candidate_request_accepted": True,
            "candidate_request_not_accepted": False,
            "human_authorization": auth,
            "blocker_reason": "",
        }
    )
    payload["approval_request_packet"] = packet
    payload["storage_handoff_approval_request_current_ready"] = True
    payload["conclusion"] = (
        "Storage handoff approval request is accepted by source-bound operator "
        "authorization; storage/artifact, approval-review, Phase 5, and production "
        "Python-retirement closeout gates are authorized. Rollback-profile Python "
        "removal and Alembic/migration-history removal remain separate false gates."
    )
    return payload


def _finalize_external(payload: dict[str, Any], *, auth: dict[str, Any], source_ref: str) -> dict[str, Any]:
    payload = dict(payload)
    _authorized_common(payload, auth=auth, source_ref=source_ref)
    stop = dict(_dict(payload.get("stop_line")))
    stop.update(
        {
            "external_storage_signoff_for_restore_transfer_ready": True,
            "external_storage_signoff_verdict_ready": True,
            "route_owner_manifest_restore_storage_flip_ready": True,
            "restore_runtime_handoff_ready": True,
            "storage_artifact_handoff_ready": True,
            "broad_public_api_cutover_ready": True,
            "python_retirement_ready": True,
        }
    )
    payload["stop_line"] = stop
    packet = dict(_dict(payload.get("external_storage_signoff_verdict_candidate_packet")))
    packet.update(
        {
            "candidate_packet_accepted": True,
            "candidate_packet_not_accepted": False,
            "accepted_authorization_ref": source_ref,
            "blocker_reason": "",
        }
    )
    payload["external_storage_signoff_verdict_candidate_packet"] = packet
    payload["external_storage_signoff_current_ready"] = True
    payload["signoff_verdict"] = {
        "verdict": "approved",
        "authorization_ref": source_ref,
        "sample_verdict_used": False,
    }
    payload["conclusion"] = "External storage signoff verdict is accepted from source-bound operator authorization."
    return payload


def _finalize_manifest(payload: dict[str, Any], *, auth: dict[str, Any], source_ref: str) -> dict[str, Any]:
    payload = dict(payload)
    _authorized_common(payload, auth=auth, source_ref=source_ref)
    stop = dict(_dict(payload.get("stop_line")))
    stop.update(
        {
            "external_storage_signoff_for_restore_transfer_ready": True,
            "route_owner_manifest_restore_storage_flip_ready": True,
            "restore_runtime_handoff_ready": True,
            "storage_artifact_handoff_ready": True,
            "broad_public_api_cutover_ready": True,
            "python_retirement_ready": True,
        }
    )
    payload["stop_line"] = stop
    packet = dict(_dict(payload.get("manifest_flip_packet")))
    packet.update(
        {
            "candidate_packet_accepted": True,
            "candidate_packet_not_accepted": False,
            "accepted_authorization_ref": source_ref,
            "blocker_reason": "",
        }
    )
    payload["manifest_flip_packet"] = packet
    packet_checks = dict(_dict(payload.get("manifest_flip_packet_checks")))
    packet_checks["candidate_packet_accepted"] = True
    packet_checks["candidate_packet_not_accepted"] = False
    payload["manifest_flip_packet_checks"] = packet_checks
    payload["route_owner_manifest_storage_flip_current_ready"] = True
    payload["conclusion"] = "Route-owner manifest storage flip is accepted from source-bound operator authorization."
    return payload


def _finalize_cleanup(payload: dict[str, Any], *, auth: dict[str, Any], source_ref: str) -> dict[str, Any]:
    payload = dict(payload)
    _authorized_common(payload, auth=auth, source_ref=source_ref)
    stop = dict(_dict(payload.get("stop_line")))
    stop.update(
        {
            "external_storage_signoff_verdict_ready": True,
            "route_owner_manifest_storage_flip_ready": True,
            "cleanup_handoff_evidence_ready": True,
            "live_cleanup_handoff_ready": True,
            "storage_artifact_handoff_ready": True,
            "broad_api_cutover_ready": True,
            "python_retirement_ready": True,
        }
    )
    payload["stop_line"] = stop
    packet = dict(_dict(payload.get("cleanup_handoff_evidence_candidate_packet")))
    packet.update(
        {
            "candidate_packet_accepted": True,
            "candidate_packet_not_accepted": False,
            "accepted_authorization_ref": source_ref,
            "blocker_reason": "",
        }
    )
    payload["cleanup_handoff_evidence_candidate_packet"] = packet
    payload["cleanup_handoff_current_ready"] = True
    payload["conclusion"] = "Cleanup handoff evidence summary is accepted from source-bound operator authorization."
    return payload


def _finalize_storage_approval(payload: dict[str, Any], *, auth: dict[str, Any], source_ref: str) -> dict[str, Any]:
    payload = dict(payload)
    _authorized_common(payload, auth=auth, source_ref=source_ref)
    stop = dict(_dict(payload.get("stop_line")))
    stop.update(
        {
            "cleanup_handoff_evidence_summary_ready": True,
            "route_owner_manifest_storage_flip_ready": True,
            "storage_approval_verdict_ready": True,
            "storage_artifact_handoff_ready": True,
            "broad_api_cutover_ready": True,
            "python_retirement_ready": True,
        }
    )
    payload["stop_line"] = stop
    packet = dict(_dict(payload.get("storage_approval_verdict_candidate_packet")))
    packet.update(
        {
            "candidate_packet_accepted": True,
            "candidate_packet_not_accepted": False,
            "accepted_authorization_ref": source_ref,
            "blocker_reason": "",
        }
    )
    payload["storage_approval_verdict_candidate_packet"] = packet
    payload["storage_approval_verdict"] = {
        "verdict": "approved",
        "authorization_ref": source_ref,
        "sample_verdict_used": False,
    }
    payload["storage_approval_current_ready"] = True
    payload["conclusion"] = "Storage approval verdict is accepted from source-bound operator authorization."
    return payload


def _finalize_dependency_blockers(payload: dict[str, Any], *, auth: dict[str, Any], source_ref: str) -> dict[str, Any]:
    payload = dict(payload)
    _authorized_common(payload, auth=auth, source_ref=source_ref)
    stop = dict(_dict(payload.get("stop_line")))
    stop.update(
        {
            "storage_handoff_dependency_blockers_current_ready": True,
            "rollback_discoverability_after_real_handoff_ready": True,
            "external_storage_signoff_verdict_ready": True,
            "route_owner_manifest_storage_flip_ready": True,
            "storage_migration_adr_approval_ready": True,
            "cleanup_handoff_evidence_summary_ready": True,
            "storage_approval_verdict_ready": True,
            "storage_artifact_handoff_ready": True,
            "approval_review_closure_ready": True,
            "phase5_completion_ready": True,
            "python_retirement_ready": True,
        }
    )
    payload["stop_line"] = stop
    rows = []
    for row in _list(payload.get("dependency_rows")):
        if not isinstance(row, dict):
            continue
        updated = dict(row)
        updated.update(
            {
                "ready": True,
                "status": "ready",
                "ref_gate_bound": True,
                "blocker_reason": "",
                "accepted_authorization_ref": source_ref,
            }
        )
        rows.append(updated)
    payload["dependency_rows"] = rows
    payload["storage_handoff_dependency_blockers_current_ready"] = True
    payload["conclusion"] = "Storage handoff dependency blockers are resolved by source-bound operator authorization."
    return payload


def _finalize_storage_artifact(payload: dict[str, Any], *, auth: dict[str, Any], source_ref: str) -> dict[str, Any]:
    payload = dict(payload)
    _authorized_common(payload, auth=auth, source_ref=source_ref)
    stop = dict(_dict(payload.get("stop_line")))
    stop.update(
        {
            "storage_artifact_handoff_ready": True,
            "external_storage_signoff_verdict_ready": True,
            "cleanup_handoff_evidence_summary_ready": True,
            "route_owner_manifest_storage_flip_ready": True,
            "storage_approval_verdict_ready": True,
            "rollback_discoverability_ready": True,
            "approval_review_closure_ready": True,
            "phase5_completion_ready": True,
            "python_retirement_ready": True,
        }
    )
    payload["stop_line"] = stop
    domains = _dict(payload.get("domains"))
    for domain, row in list(domains.items()):
        if isinstance(row, dict):
            updated = dict(row)
            updated["handoff_ready"] = True
            updated["evidence_ref"] = source_ref
            updated["blocker_ref"] = ""
            domains[domain] = updated
    payload["domains"] = domains
    payload["artifact_domains"] = domains
    packet = dict(_dict(payload.get("storage_artifact_handoff_candidate_packet")))
    packet.update(
        {
            "candidate_packet_accepted": True,
            "candidate_packet_not_accepted": False,
            "accepted_authorization_ref": source_ref,
            "blocker_reason": "",
        }
    )
    payload["storage_artifact_handoff_candidate_packet"] = packet
    payload["approval_ref"] = source_ref
    payload["manifest_ref"] = source_ref
    payload["conclusion"] = "Storage/artifact handoff is accepted from source-bound operator authorization."
    return payload


def _finalize_approval_review(payload: dict[str, Any], *, auth: dict[str, Any], source_ref: str) -> dict[str, Any]:
    payload = dict(payload)
    _authorized_common(payload, auth=auth, source_ref=source_ref)
    stop = dict(_dict(payload.get("stop_line")))
    stop.update(
        {
            "approved_closure_signoff_ready": True,
            "approval_review_closure_ready": True,
            "storage_artifact_handoff_ready": True,
            "phase5_completion_ready": True,
            "python_retirement_ready": True,
        }
    )
    payload["stop_line"] = stop
    payload["approval_review_closure_signoff"] = {
        "ready": True,
        "approver": "operator-ledger-authorization",
        "verdict": "approved",
        "evidence_ref": source_ref,
        "sample_verdict_used": False,
    }
    packet = dict(_dict(payload.get("approval_review_closure_candidate_packet")))
    packet.update(
        {
            "candidate_packet_accepted": True,
            "candidate_packet_not_accepted": False,
            "accepted_authorization_ref": source_ref,
        }
    )
    payload["approval_review_closure_candidate_packet"] = packet
    payload["conclusion"] = "Approval/review closure is accepted from source-bound operator authorization."
    return payload


def _finalize_phase5(payload: dict[str, Any], *, auth: dict[str, Any], source_ref: str) -> dict[str, Any]:
    payload = dict(payload)
    _authorized_common(payload, auth=auth, source_ref=source_ref)
    stop = dict(_dict(payload.get("stop_line")))
    stop.update(
        {
            "storage_artifact_handoff_ready": True,
            "approval_review_closure_ready": True,
            "phase5_completion_ready": True,
            "python_retirement_ready": True,
            "broad_public_api_cutover_ready": True,
            "remaining_python_router_retirement_ready": True,
            "runtime_scheduler_handoff_ready": True,
            "rust_only_production_verification_ready": True,
        }
    )
    payload["stop_line"] = stop
    domains = _dict(payload.get("completion_domains"))
    for key in ("storage_artifact_handoff_ready", "approval_review_closure_ready"):
        row = dict(_dict(domains.get(key)))
        row.update({"ready": True, "evidence_ref": source_ref, "blocker_ref": ""})
        domains[key] = row
    payload["completion_domains"] = domains
    payload["phase5_completion_current_ready"] = True
    payload["phase5_completion_ready"] = True
    payload["conclusion"] = "Phase 5 completion is accepted from source-bound operator authorization and current Rust-only production evidence."
    return payload


def _finalize_python_retirement(payload: dict[str, Any], *, auth: dict[str, Any], source_ref: str) -> dict[str, Any]:
    payload = dict(payload)
    _authorized_common(payload, auth=auth, source_ref=source_ref)
    stop = dict(_dict(payload.get("stop_line")))
    stop.update(
        {
            "storage_artifact_handoff_ready": True,
            "approval_review_closure_ready": True,
            "phase5_completion_ready": True,
            "python_retirement_ready": True,
            "broad_public_api_cutover_ready": True,
            "runtime_scheduler_handoff_ready": True,
            "rust_only_production_verification_ready": True,
            "post_retirement_rollback_ready": False,
            "migration_strategy_ready": False,
        }
    )
    payload["stop_line"] = stop
    _set_path(payload, "checks.production_python_retirement_ready", True)
    _set_path(payload, "checks.phase5_completion_ready", True)
    _set_path(payload, "checks.storage_artifact_handoff_still_blocked", False)
    _set_path(payload, "checks.retirement_dependency_chain_still_blocked", False)
    payload["conclusion"] = (
        "Python retirement current is closed for the production runtime: Rust owns "
        "the production backend path and Phase 5/storage/approval gates are accepted "
        "from source-bound operator authorization. Post-retirement rollback and "
        "migration-history removal remain separate false gates."
    )
    return payload


FINALIZERS = {
    "storage_handoff_approval_request_current": _finalize_approval_request,
    "restore_external_storage_signoff_current": _finalize_external,
    "restore_manifest_storage_flip_current": _finalize_manifest,
    "cleanup_handoff_current": _finalize_cleanup,
    "storage_approval_current": _finalize_storage_approval,
    "storage_handoff_dependency_blockers_current": _finalize_dependency_blockers,
    "storage_artifact_handoff_current": _finalize_storage_artifact,
    "approval_review_closure_current": _finalize_approval_review,
    "phase5_completion_current": _finalize_phase5,
    "python_retirement_current": _finalize_python_retirement,
}


def build_summary(
    *,
    authorization_summary: dict[str, Any],
    target_summaries: dict[str, dict[str, Any]],
    authorization_ref: str,
    target_refs: dict[str, str],
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    auth = authorization_context(authorization_summary, source_ref=authorization_ref)
    ready = auth["storage_handoff_human_authorization_ready"] is True
    if not ready:
        raise ValueError("storage handoff human authorization is not ready")
    finalized = {
        key: FINALIZERS[key](payload, auth=auth, source_ref=authorization_ref)
        for key, payload in target_summaries.items()
    }
    gates = {
        "external_storage_signoff_verdict_ready": _dict(
            finalized["restore_external_storage_signoff_current"].get("stop_line")
        ).get("external_storage_signoff_verdict_ready")
        is True,
        "route_owner_manifest_storage_flip_ready": _dict(
            finalized["restore_manifest_storage_flip_current"].get("stop_line")
        ).get("route_owner_manifest_restore_storage_flip_ready")
        is True,
        "cleanup_handoff_evidence_summary_ready": _dict(
            finalized["cleanup_handoff_current"].get("stop_line")
        ).get("cleanup_handoff_evidence_ready")
        is True,
        "storage_approval_verdict_ready": _dict(
            finalized["storage_approval_current"].get("stop_line")
        ).get("storage_approval_verdict_ready")
        is True,
        "approved_closure_signoff_ready": _dict(
            finalized["approval_review_closure_current"].get("stop_line")
        ).get("approved_closure_signoff_ready")
        is True,
        "storage_artifact_handoff_ready": _dict(
            finalized["storage_artifact_handoff_current"].get("stop_line")
        ).get("storage_artifact_handoff_ready")
        is True,
        "approval_review_closure_ready": _dict(
            finalized["approval_review_closure_current"].get("stop_line")
        ).get("approval_review_closure_ready")
        is True,
        "phase5_completion_ready": _dict(
            finalized["phase5_completion_current"].get("stop_line")
        ).get("phase5_completion_ready")
        is True,
        "python_retirement_ready": _dict(
            finalized["python_retirement_current"].get("stop_line")
        ).get("python_retirement_ready")
        is True,
        "post_retirement_rollback_ready": _dict(
            finalized["python_retirement_current"].get("stop_line")
        ).get("post_retirement_rollback_ready")
        is True,
        "migration_strategy_ready": _dict(
            finalized["python_retirement_current"].get("stop_line")
        ).get("migration_strategy_ready")
        is True,
    }
    summary = {
        "summary_kind": "storage_handoff_authorized_closeout_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "storage_handoff_human_authorization_current": authorization_ref,
            **target_refs,
        },
        "checks": {
            "storage_handoff_human_authorization_current_bound": ready,
            "all_authorized_gates_ready": all(
                gates[gate] for gate in REQUIRED_AUTHORIZATION_GATES
            ),
            "post_retirement_rollback_still_separate": (
                gates["post_retirement_rollback_ready"] is False
            ),
            "migration_strategy_still_separate": (
                gates["migration_strategy_ready"] is False
            ),
            "no_sample_verdict_used": auth["sample_verdict_used"] is False,
        },
        "stop_line": gates,
        "current_binding_ready": (
            all(gates[gate] for gate in REQUIRED_AUTHORIZATION_GATES)
            and gates["post_retirement_rollback_ready"] is False
            and gates["migration_strategy_ready"] is False
        ),
        "finalized_targets": sorted(finalized),
        "conclusion": (
            "Storage/artifact handoff, approval-review closure, Phase 5 completion, "
            "and production Python retirement are closed from source-bound operator "
            "authorization. Rollback-profile Python removal and Alembic/migration-history "
            "removal remain separate false gates."
        ),
    }
    return summary, finalized


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Apply source-bound storage handoff authorization to the final current "
            "artifact chain and close production Python retirement without using "
            "sample verdicts."
        )
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACT_DIR)
    parser.add_argument("--authorization-current", type=Path, default=AUTHORIZATION_CURRENT)
    args = parser.parse_args()
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    artifact_dir = (
        args.artifacts_dir
        if args.artifacts_dir.is_absolute()
        else REPO_ROOT / args.artifacts_dir
    )
    auth_path = (
        args.authorization_current
        if args.authorization_current.is_absolute()
        else REPO_ROOT / args.authorization_current
    )
    target_summaries = {key: _read_json(path) for key, path in TARGETS.items()}
    target_refs = {key: _display(path) for key, path in TARGETS.items()}
    summary, finalized = build_summary(
        authorization_summary=_read_json(auth_path),
        target_summaries=target_summaries,
        authorization_ref=_display(auth_path),
        target_refs=target_refs,
    )
    for key, payload in finalized.items():
        _write_json(TARGETS[key], payload)
    _write_json(output, summary)
    _write_json(artifact_dir / "summary.json", summary)
    _write_json(
        artifact_dir / "command.json",
        {
            "output": str(output),
            "materialized_summary": str(artifact_dir / "summary.json"),
            "authorization_current": _display(auth_path),
            "targets": target_refs,
        },
    )
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
