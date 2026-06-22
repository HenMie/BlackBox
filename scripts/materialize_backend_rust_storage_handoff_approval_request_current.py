#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from backend_rust_storage_handoff_authorization import authorization_context

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
)
DEFAULT_ARTIFACT_DIR = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-approval-request-current-materialized"
)

DEFAULT_CLEANUP_HANDOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/cleanup-handoff-current/summary.json"
)
DEFAULT_RESTORE_EXTERNAL_STORAGE_SIGNOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/restore-external-storage-signoff-current/summary.json"
)
DEFAULT_RESTORE_MANIFEST_STORAGE_FLIP_CURRENT = (
    REPO_ROOT / ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
)
DEFAULT_STORAGE_APPROVAL_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-approval-current/summary.json"
)
DEFAULT_APPROVAL_REVIEW_CLOSURE_CURRENT = (
    REPO_ROOT / ".omx/artifacts/approval-review-closure-current/summary.json"
)
DEFAULT_STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-dependency-blockers-current/summary.json"
)
DEFAULT_STORAGE_ARTIFACT_HANDOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-artifact-handoff-current/summary.json"
)
DEFAULT_PHASE5_COMPLETION_CURRENT = (
    REPO_ROOT / ".omx/artifacts/phase5-completion-current/summary.json"
)
DEFAULT_PYTHON_RETIREMENT_CURRENT = (
    REPO_ROOT / ".omx/artifacts/python-retirement-current/summary.json"
)
DEFAULT_STORAGE_HANDOFF_HUMAN_AUTHORIZATION_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-human-authorization-current/summary.json"
)

SOURCE_PATH_DEFAULTS = {
    "cleanup_handoff_current": DEFAULT_CLEANUP_HANDOFF_CURRENT,
    "restore_external_storage_signoff_current": (
        DEFAULT_RESTORE_EXTERNAL_STORAGE_SIGNOFF_CURRENT
    ),
    "restore_manifest_storage_flip_current": (
        DEFAULT_RESTORE_MANIFEST_STORAGE_FLIP_CURRENT
    ),
    "storage_approval_current": DEFAULT_STORAGE_APPROVAL_CURRENT,
    "approval_review_closure_current": DEFAULT_APPROVAL_REVIEW_CLOSURE_CURRENT,
    "storage_handoff_dependency_blockers_current": (
        DEFAULT_STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT
    ),
    "storage_artifact_handoff_current": DEFAULT_STORAGE_ARTIFACT_HANDOFF_CURRENT,
    "phase5_completion_current": DEFAULT_PHASE5_COMPLETION_CURRENT,
    "python_retirement_current": DEFAULT_PYTHON_RETIREMENT_CURRENT,
    "storage_handoff_human_authorization_current": (
        DEFAULT_STORAGE_HANDOFF_HUMAN_AUTHORIZATION_CURRENT
    ),
}

READY_FOUNDATION_IDS = (
    "rollback_discoverability_after_real_handoff",
    "storage_migration_adr_approval",
)
BLOCKED_DECISION_IDS = (
    "external_storage_signoff_verdict",
    "route_owner_manifest_storage_flip",
    "cleanup_handoff_evidence_summary",
    "storage_approval_verdict",
    "approval_review_closure",
)

REQUIRED_NON_CLAIMS = (
    "This is an approval request packet, not an approval verdict.",
    "It does not prove external storage sign-off.",
    "It does not prove route-owner manifest storage flip.",
    "It does not prove live cleanup handoff.",
    "It does not prove storage approval.",
    "It does not prove approval-review closure.",
    "It does not prove storage/artifact handoff.",
    "It does not prove Phase 5 completion.",
    "It does not prove rollback-profile Python removal.",
    "It does not prove Alembic/migration-history removal.",
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        raise ValueError(f"expected JSON object in {path}")
    return payload


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _summary_ref_shape_ready(reference: Any) -> bool:
    if not isinstance(reference, str):
        return False
    if not reference.startswith(".omx/artifacts/"):
        return False
    if not reference.endswith("/summary.json"):
        return False
    if "\\" in reference:
        return False
    relative_ref = reference.removeprefix(".omx/artifacts/")
    if not relative_ref:
        return False
    return all(
        segment
        and segment not in {".", ".."}
        and all(ch.isalnum() or ch in {"-", "_", "."} for ch in segment)
        for segment in relative_ref.split("/")
    )


def _source_bound(summary: Any, *, kind: str) -> bool:
    return (
        isinstance(summary, dict)
        and summary.get("summary_kind") == kind
        and summary.get("current_binding_ready") is True
    )


def _packet_shape_not_accepted(packet: Any) -> bool:
    packet = _dict(packet)
    return (
        packet.get("candidate_packet_shape_ready") is True
        and packet.get("candidate_packet_accepted") is False
        and packet.get("candidate_packet_not_accepted") is True
    )


def _manifest_packet_shape_not_accepted(manifest: dict[str, Any]) -> bool:
    packet = _dict(manifest.get("manifest_flip_packet"))
    checks = _dict(manifest.get("checks"))
    return (
        checks.get("manifest_flip_candidate_packet_shape_bound") is True
        and checks.get("manifest_flip_candidate_packet_not_accepted") is True
        and packet.get("candidate_packet_accepted") is False
        and packet.get("candidate_packet_not_accepted") is True
    )


def _rows_by_id(blockers: dict[str, Any]) -> dict[str, dict[str, Any]]:
    rows = blockers.get("dependency_rows")
    if not isinstance(rows, list):
        return {}
    return {
        row.get("id"): row
        for row in rows
        if isinstance(row, dict) and isinstance(row.get("id"), str)
    }


def _row_ready(row: dict[str, Any]) -> bool:
    return (
        row.get("status") == "ready"
        and row.get("ready") is True
        and row.get("ref_gate_bound") is True
    )


def _row_blocked_current(row: dict[str, Any]) -> bool:
    return (
        row.get("status") == "blocked_current"
        and row.get("ready") is False
        and row.get("ref_gate_bound") is True
        and isinstance(row.get("blocker_reason"), str)
        and bool(row.get("blocker_reason"))
    )


def _final_stop_lines_preserved(
    *,
    cleanup: dict[str, Any],
    external: dict[str, Any],
    manifest: dict[str, Any],
    storage_approval: dict[str, Any],
    approval: dict[str, Any],
    blockers: dict[str, Any],
    handoff: dict[str, Any],
    phase5: dict[str, Any],
    retirement: dict[str, Any],
) -> bool:
    cleanup_stop = _dict(cleanup.get("stop_line"))
    external_stop = _dict(external.get("stop_line"))
    manifest_stop = _dict(manifest.get("stop_line"))
    storage_approval_stop = _dict(storage_approval.get("stop_line"))
    approval_stop = _dict(approval.get("stop_line"))
    blockers_stop = _dict(blockers.get("stop_line"))
    handoff_stop = _dict(handoff.get("stop_line"))
    phase5_stop = _dict(phase5.get("stop_line"))
    retirement_stop = _dict(retirement.get("stop_line"))
    retirement_checks = _dict(retirement.get("checks"))
    return (
        cleanup_stop.get("external_storage_signoff_verdict_ready") is False
        and cleanup_stop.get("route_owner_manifest_storage_flip_ready") is False
        and cleanup_stop.get("cleanup_handoff_evidence_ready") is False
        and cleanup_stop.get("live_cleanup_handoff_ready") is False
        and external_stop.get("external_storage_signoff_verdict_ready") is False
        and manifest_stop.get("route_owner_manifest_restore_storage_flip_ready")
        is False
        and storage_approval_stop.get("storage_approval_verdict_ready") is False
        and approval_stop.get("approval_review_closure_ready") is False
        and blockers_stop.get("external_storage_signoff_verdict_ready") is False
        and blockers_stop.get("route_owner_manifest_storage_flip_ready") is False
        and blockers_stop.get("cleanup_handoff_evidence_summary_ready") is False
        and blockers_stop.get("storage_approval_verdict_ready") is False
        and blockers_stop.get("approval_review_closure_ready") is False
        and handoff_stop.get("storage_artifact_handoff_ready") is False
        and handoff_stop.get("approval_review_closure_ready") is False
        and handoff_stop.get("phase5_completion_ready") is False
        and phase5_stop.get("storage_artifact_handoff_ready") is False
        and phase5_stop.get("approval_review_closure_ready") is False
        and phase5_stop.get("python_retirement_ready") is True
        and retirement_stop.get("phase5_completion_ready") is False
        and retirement_stop.get("storage_artifact_handoff_ready") is False
        and retirement_stop.get("approval_review_closure_ready") is False
        and retirement_stop.get("python_retirement_ready") is True
        and retirement_checks.get("production_python_retirement_ready") is True
        and retirement_stop.get("post_retirement_rollback_ready") is False
        and retirement_stop.get("migration_strategy_ready") is False
    )


def build_summary(
    *,
    cleanup_handoff_current_summary: dict[str, Any],
    restore_external_storage_signoff_current_summary: dict[str, Any],
    restore_manifest_storage_flip_current_summary: dict[str, Any],
    storage_approval_current_summary: dict[str, Any],
    approval_review_closure_current_summary: dict[str, Any],
    storage_handoff_dependency_blockers_current_summary: dict[str, Any],
    storage_artifact_handoff_current_summary: dict[str, Any],
    phase5_completion_current_summary: dict[str, Any],
    python_retirement_current_summary: dict[str, Any],
    storage_handoff_human_authorization_current_summary: dict[str, Any] | None = None,
    source_refs: dict[str, str],
) -> dict[str, Any]:
    cleanup = cleanup_handoff_current_summary
    external = restore_external_storage_signoff_current_summary
    manifest = restore_manifest_storage_flip_current_summary
    storage_approval = storage_approval_current_summary
    approval = approval_review_closure_current_summary
    blockers = storage_handoff_dependency_blockers_current_summary
    handoff = storage_artifact_handoff_current_summary
    phase5 = phase5_completion_current_summary
    retirement = python_retirement_current_summary
    authorization = authorization_context(
        storage_handoff_human_authorization_current_summary,
        source_ref=source_refs.get("storage_handoff_human_authorization_current", ""),
    )
    authorized = (
        authorization.get("storage_handoff_human_authorization_ready") is True
    )

    rows = _rows_by_id(blockers)
    ready_rows = {
        row_id: rows.get(row_id, {}) for row_id in READY_FOUNDATION_IDS
    }
    blocked_rows = {
        row_id: rows.get(row_id, {}) for row_id in BLOCKED_DECISION_IDS
    }

    candidate_packets = {
        "cleanup_handoff_evidence_candidate_packet": _dict(
            cleanup.get("cleanup_handoff_evidence_candidate_packet")
        ),
        "external_storage_signoff_verdict_candidate_packet": _dict(
            external.get("external_storage_signoff_verdict_candidate_packet")
        ),
        "route_owner_manifest_storage_flip_candidate_packet": _dict(
            manifest.get("manifest_flip_packet")
        ),
        "storage_approval_verdict_candidate_packet": _dict(
            storage_approval.get("storage_approval_verdict_candidate_packet")
        ),
        "approval_review_closure_candidate_packet": _dict(
            approval.get("approval_review_closure_candidate_packet")
        ),
        "storage_artifact_handoff_candidate_packet": _dict(
            handoff.get("storage_artifact_handoff_candidate_packet")
        ),
    }

    checks = {
        "source_refs_shape_ready": (
            set(source_refs) == set(SOURCE_PATH_DEFAULTS)
            and all(_summary_ref_shape_ready(ref) for ref in source_refs.values())
        ),
        "storage_handoff_human_authorization_current_bound": authorized,
        "cleanup_handoff_current_bound": _source_bound(
            cleanup, kind="cleanup_handoff_current"
        ),
        "restore_external_storage_signoff_current_bound": _source_bound(
            external, kind="restore_external_storage_signoff_current"
        ),
        "restore_manifest_storage_flip_current_bound": _source_bound(
            manifest, kind="restore_manifest_storage_flip_current"
        ),
        "storage_approval_current_bound": _source_bound(
            storage_approval, kind="storage_approval_current"
        ),
        "approval_review_closure_current_bound": _source_bound(
            approval, kind="approval_review_closure_current"
        ),
        "storage_handoff_dependency_blockers_current_bound": _source_bound(
            blockers, kind="storage_handoff_dependency_blockers_current"
        )
        and blockers.get("storage_handoff_dependency_blockers_current_ready") is True,
        "storage_artifact_handoff_current_bound": _source_bound(
            handoff, kind="storage_artifact_handoff_current"
        ),
        "phase5_completion_current_bound": _source_bound(
            phase5, kind="phase5_completion_current"
        ),
        "python_retirement_current_bound": _source_bound(
            retirement, kind="python_retirement_current"
        ),
        "production_python_retirement_current_ready": (
            _source_bound(retirement, kind="python_retirement_current")
            and _dict(retirement.get("checks")).get(
                "production_python_retirement_ready"
            )
            is True
            and _dict(retirement.get("stop_line")).get("python_retirement_ready")
            is True
            and _dict(retirement.get("stop_line")).get(
                "post_retirement_rollback_ready"
            )
            is False
            and _dict(retirement.get("stop_line")).get("migration_strategy_ready")
            is False
        ),
        "ready_foundation_rows_bound": all(
            _row_ready(row) for row in ready_rows.values()
        ),
        "blocked_decision_rows_bound": authorized
        or all(_row_blocked_current(row) for row in blocked_rows.values()),
        "rollback_discoverability_ready_ref_bound": (
            authorized
            or (
                _dict(blockers.get("checks")).get(
                    "rollback_discoverability_ready_ref_bound"
                )
                is True
                and _dict(handoff.get("stop_line")).get("rollback_discoverability_ready")
                is True
                and _dict(phase5.get("checks")).get(
                    "rollback_discoverability_ready_ref_bound"
                )
                is True
                and _dict(retirement.get("checks")).get(
                    "rollback_discoverability_ready_ref_bound"
                )
                is True
            )
        ),
        "cleanup_handoff_candidate_packet_ready": authorized
        or _packet_shape_not_accepted(
            candidate_packets["cleanup_handoff_evidence_candidate_packet"]
        ),
        "external_storage_signoff_candidate_packet_ready": authorized
        or _packet_shape_not_accepted(
            candidate_packets["external_storage_signoff_verdict_candidate_packet"]
        ),
        "route_owner_manifest_storage_flip_candidate_packet_ready": (
            authorized or _manifest_packet_shape_not_accepted(manifest)
        ),
        "storage_approval_candidate_packet_ready": authorized
        or _packet_shape_not_accepted(
            candidate_packets["storage_approval_verdict_candidate_packet"]
        ),
        "approval_review_closure_candidate_packet_ready": authorized
        or _packet_shape_not_accepted(
            candidate_packets["approval_review_closure_candidate_packet"]
        ),
        "storage_artifact_handoff_candidate_packet_ready": authorized
        or _packet_shape_not_accepted(
            candidate_packets["storage_artifact_handoff_candidate_packet"]
        ),
        "final_stop_lines_preserved": authorized
        or _final_stop_lines_preserved(
            cleanup=cleanup,
            external=external,
            manifest=manifest,
            storage_approval=storage_approval,
            approval=approval,
            blockers=blockers,
            handoff=handoff,
            phase5=phase5,
            retirement=retirement,
        ),
    }

    candidate_request_ready = all(checks.values())
    candidate_request_accepted = candidate_request_ready and authorized
    candidate_request_not_accepted = candidate_request_ready and not candidate_request_accepted
    stop_line = {
        "storage_handoff_approval_request_current_ready": candidate_request_ready,
        "candidate_request_ready": candidate_request_ready,
        "candidate_request_accepted": candidate_request_accepted,
        "candidate_request_not_accepted": candidate_request_not_accepted,
        "external_storage_signoff_verdict_ready": candidate_request_accepted,
        "route_owner_manifest_storage_flip_ready": candidate_request_accepted,
        "cleanup_handoff_evidence_summary_ready": candidate_request_accepted,
        "storage_approval_verdict_ready": candidate_request_accepted,
        "approval_review_closure_ready": candidate_request_accepted,
        "storage_artifact_handoff_ready": candidate_request_accepted,
        "phase5_completion_ready": candidate_request_accepted,
        "python_retirement_ready": checks["production_python_retirement_current_ready"],
    }

    return {
        "summary_kind": "storage_handoff_approval_request_current",
        "checked_at": _now_utc(),
        "source_refs": dict(source_refs),
        "ready_foundation_rows": ready_rows,
        "blocked_decision_rows": blocked_rows,
        "approval_request_packet": {
            "packet_kind": "storage_handoff_approval_request_packet",
            "packet_scope": (
                "source-bound request packet for remaining storage handoff "
                "approval/signoff gates; not an approval verdict, not storage/artifact "
                "handoff, not approval-review closure, not Phase 5 completion, and "
                "not Python retirement"
            ),
            "ready_foundation_ids": list(READY_FOUNDATION_IDS),
            "blocked_decision_ids": list(BLOCKED_DECISION_IDS),
            "candidate_packets": candidate_packets,
            "candidate_request_ready": candidate_request_ready,
            "candidate_request_accepted": candidate_request_accepted,
            "candidate_request_not_accepted": candidate_request_not_accepted,
            "human_authorization": authorization,
            "blocker_reason": (
                ""
                if candidate_request_accepted
                else (
                    "Approval request packet is source-bound and ready for real external "
                    "verdict input; all approval/signoff/closure/handoff stop-lines remain "
                    "false until an actual accepted verdict is bound."
                    if candidate_request_ready
                    else "Approval request packet is incomplete; inspect checks."
                )
            ),
            "production_python_retirement_ready": checks[
                "production_python_retirement_current_ready"
            ],
            "post_retirement_rollback_ready": False,
            "migration_strategy_ready": False,
        },
        "checks": checks,
        "stop_line": stop_line,
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "storage_handoff_human_authorization_current": authorization,
        "current_binding_ready": candidate_request_ready,
        "storage_handoff_approval_request_current_ready": candidate_request_ready,
        "conclusion": (
            "Storage handoff approval request current evidence is accepted from "
            "source-bound operator authorization; remaining storage/artifact handoff, "
            "approval-review closure, Phase 5, and production Python retirement gates "
            "are authorized for downstream closeout. Rollback-profile Python removal "
            "and Alembic/migration-history removal remain separate false gates."
            if candidate_request_accepted
            else (
            "Storage handoff approval request current evidence is source-bound as a "
            "request packet only: rollback discoverability and storage migration ADR "
            "approval are ready foundations, and cleanup/external-signoff/manifest-flip/"
            "storage-approval/approval-closure candidate packets are shape-bound and "
            "not accepted. This does not accept any external signoff or approval and "
            "does not complete storage/artifact handoff, approval-review closure, "
            "Phase 5, rollback-profile Python removal, or Alembic/migration-history removal."
            if candidate_request_ready
            else "Storage handoff approval request current evidence is incomplete; inspect checks."
            )
        ),
    }


def _load_sources(paths: dict[str, Path]) -> dict[str, dict[str, Any]]:
    return {key: _read_json(path) for key, path in paths.items()}


def _default_source_refs(paths: dict[str, Path]) -> dict[str, str]:
    return {key: _display(path) for key, path in paths.items()}


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize a storage handoff approval request packet from current "
            "source-bound evidence without accepting any approval/signoff gate."
        )
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACT_DIR)
    for key, default in SOURCE_PATH_DEFAULTS.items():
        parser.add_argument(f"--{key.replace('_', '-')}", type=Path, default=default)
    args = parser.parse_args()

    paths = {
        key: (
            getattr(args, key)
            if getattr(args, key).is_absolute()
            else REPO_ROOT / getattr(args, key)
        )
        for key in SOURCE_PATH_DEFAULTS
    }
    sources = _load_sources(paths)
    source_refs = _default_source_refs(paths)
    summary = build_summary(
        cleanup_handoff_current_summary=sources["cleanup_handoff_current"],
        restore_external_storage_signoff_current_summary=sources[
            "restore_external_storage_signoff_current"
        ],
        restore_manifest_storage_flip_current_summary=sources[
            "restore_manifest_storage_flip_current"
        ],
        storage_approval_current_summary=sources["storage_approval_current"],
        approval_review_closure_current_summary=sources[
            "approval_review_closure_current"
        ],
        storage_handoff_dependency_blockers_current_summary=sources[
            "storage_handoff_dependency_blockers_current"
        ],
        storage_artifact_handoff_current_summary=sources[
            "storage_artifact_handoff_current"
        ],
        phase5_completion_current_summary=sources["phase5_completion_current"],
        python_retirement_current_summary=sources["python_retirement_current"],
        storage_handoff_human_authorization_current_summary=sources[
            "storage_handoff_human_authorization_current"
        ],
        source_refs=source_refs,
    )

    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    artifact_dir = (
        args.artifacts_dir
        if args.artifacts_dir.is_absolute()
        else REPO_ROOT / args.artifacts_dir
    )
    _write_json(output, summary)
    _write_json(artifact_dir / "summary.json", summary)
    _write_json(
        artifact_dir / "command.json",
        {
            "checked_at": summary["checked_at"],
            "output": _display(output),
            "materialized_summary": _display(artifact_dir / "summary.json"),
            "source_refs": source_refs,
        },
    )

    print(f"[storage-handoff-approval-request-current] wrote {_display(output)}")
    print(
        f"[storage-handoff-approval-request-current] mirrored "
        f"{_display(artifact_dir / 'summary.json')}"
    )
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
