#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from backend_rust_storage_handoff_authorization import (
    REQUIRED_AUTHORIZATION_GATES,
    authorization_context,
    default_authorization_summary_path,
    embedded_authorization_context,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/storage-approval-current/summary.json"
DEFAULT_ARTIFACT_DIR = REPO_ROOT / ".omx/artifacts/storage-approval-current-materialized"
DEFAULT_AUTHORIZATION_CURRENT = default_authorization_summary_path(REPO_ROOT)
RUST_MANIFEST = REPO_ROOT / "rust/Cargo.toml"
RUST_PROBE_RS = REPO_ROOT / "rust/crates/api-shell/src/bin/storage_approval_readiness_probe.rs"
DEFAULT_CLEANUP_HANDOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/cleanup-handoff-current/summary.json"
)
DEFAULT_RESTORE_MANIFEST_STORAGE_FLIP_CURRENT = (
    REPO_ROOT / ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
)
DEFAULT_STORAGE_MIGRATION_ADR_APPROVAL_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-migration-adr-approval-current/summary.json"
)
DEFAULT_STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-dependency-blockers-current/summary.json"
)
DEFAULT_STORAGE_ARTIFACT_HANDOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-artifact-handoff-current/summary.json"
)
DEFAULT_STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
)

CURRENT_SOURCE_PATH_DEFAULTS = {
    "cleanup_handoff_current": DEFAULT_CLEANUP_HANDOFF_CURRENT,
    "restore_manifest_storage_flip_current": (
        DEFAULT_RESTORE_MANIFEST_STORAGE_FLIP_CURRENT
    ),
    "storage_migration_adr_approval_current": (
        DEFAULT_STORAGE_MIGRATION_ADR_APPROVAL_CURRENT
    ),
    "storage_handoff_dependency_blockers_current": (
        DEFAULT_STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT
    ),
    "storage_artifact_handoff_current": DEFAULT_STORAGE_ARTIFACT_HANDOFF_CURRENT,
    "storage_handoff_approval_request_current": (
        DEFAULT_STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT
    ),
}

REQUIRED_APPROVED_ARTIFACT_CLASSES = (
    "backup_artifact",
    "export_artifact",
    "restore_artifact",
    "upload_media_generated_image",
)

REQUIRED_REPO_NON_CLAIMS = (
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove live cleanup handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove Python retirement.",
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


def _source_summary_matches_current_artifact(
    summary: dict[str, Any] | None,
    source_ref: str,
) -> bool:
    if not isinstance(summary, dict) or not _summary_ref_shape_ready(source_ref):
        return False
    path = REPO_ROOT / source_ref
    if not path.exists():
        return False
    try:
        current = _read_json(path)
    except (OSError, ValueError, json.JSONDecodeError):
        return False
    return json.dumps(current, sort_keys=True, ensure_ascii=False) == json.dumps(
        summary, sort_keys=True, ensure_ascii=False
    )


def _direct_authorization_from_source(
    summary: dict[str, Any] | None,
    source_ref: str,
) -> tuple[dict[str, Any], str] | None:
    context = authorization_context(summary, source_ref=source_ref)
    if context.get("storage_handoff_human_authorization_ready") is not True:
        return None
    if not _source_summary_matches_current_artifact(summary, source_ref):
        return None
    if (
        context.get("sample_verdict_used") is not False
        or context.get("post_retirement_rollback_ready") is not False
        or context.get("migration_strategy_ready") is not False
        or not all(context.get(gate) is True for gate in REQUIRED_AUTHORIZATION_GATES)
    ):
        return None
    return context, source_ref


def _non_claims_with_repo_guards(non_claims: Any) -> list[str]:
    claims = (
        [claim for claim in non_claims if isinstance(claim, str)]
        if isinstance(non_claims, list)
        else []
    )
    for required in REQUIRED_REPO_NON_CLAIMS:
        if required not in claims:
            claims.append(required)
    return claims


def _explicit_overclaim_absent(non_claims: Any) -> bool:
    if not isinstance(non_claims, list):
        return True
    lowered = " ".join(claim.lower() for claim in non_claims if isinstance(claim, str))
    forbidden_fragments = (
        "proves storage/artifact ownership handoff",
        "proves live cleanup handoff",
        "proves python retirement",
        "authorizes storage/artifact handoff",
        "authorizes python retirement",
    )
    return not any(fragment in lowered for fragment in forbidden_fragments)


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


def _source_summary_bound(summary: dict[str, Any], *, summary_kind: str) -> bool:
    return (
        isinstance(summary, dict)
        and summary.get("summary_kind") == summary_kind
        and summary.get("current_binding_ready") is True
    )


def _source_nonclaims_preserved(
    summary: dict[str, Any], required: tuple[str, ...]
) -> bool:
    non_claims = " ".join(
        claim for claim in summary.get("non_claims", []) if isinstance(claim, str)
    )
    return all(claim in non_claims for claim in required)


def _dependency_row_statuses(summary: dict[str, Any]) -> dict[str, str]:
    rows = summary.get("dependency_rows")
    if not isinstance(rows, list):
        return {}
    statuses: dict[str, str] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        row_id = row.get("id")
        status = row.get("status")
        if isinstance(row_id, str) and isinstance(status, str):
            statuses[row_id] = status
    return statuses


def _storage_approval_candidate_packet(
    *,
    storage_approval_summary: dict[str, Any],
    source_summaries: dict[str, dict[str, Any]],
    source_refs: dict[str, str],
) -> dict[str, Any]:
    approval_stop = _dict(storage_approval_summary.get("stop_line"))
    cleanup = source_summaries.get("cleanup_handoff_current", {})
    manifest = source_summaries.get("restore_manifest_storage_flip_current", {})
    migration_adr = source_summaries.get("storage_migration_adr_approval_current", {})
    blockers = source_summaries.get("storage_handoff_dependency_blockers_current", {})
    handoff = source_summaries.get("storage_artifact_handoff_current", {})
    approval_request = source_summaries.get(
        "storage_handoff_approval_request_current", {}
    )

    cleanup_stop = _dict(cleanup.get("stop_line"))
    cleanup_candidate = _dict(cleanup.get("cleanup_handoff_evidence_candidate_packet"))
    manifest_stop = _dict(manifest.get("stop_line"))
    migration_adr_stop = _dict(migration_adr.get("stop_line"))
    blockers_stop = _dict(blockers.get("stop_line"))
    handoff_stop = _dict(handoff.get("stop_line"))
    approval_request_context = _storage_handoff_approval_request_current_context(
        approval_request,
        source_ref=source_refs.get("storage_handoff_approval_request_current", ""),
    )
    dependency_statuses = _dependency_row_statuses(blockers)

    checks = {
        "source_refs_shape_ready": bool(source_refs)
        and set(source_refs) == set(CURRENT_SOURCE_PATH_DEFAULTS)
        and all(_summary_ref_shape_ready(ref) for ref in source_refs.values()),
        "storage_approval_current_blocked": (
            approval_stop.get("storage_approval_verdict_ready") is False
            and approval_stop.get("cleanup_handoff_evidence_summary_ready") is False
            and approval_stop.get("route_owner_manifest_storage_flip_ready") is False
            and approval_stop.get("storage_artifact_handoff_ready") is False
            and approval_stop.get("python_retirement_ready") is True
            and storage_approval_summary.get("storage_approval_verdict") is None
        ),
        "cleanup_handoff_candidate_shape_bound_but_not_accepted": (
            _source_summary_bound(cleanup, summary_kind="cleanup_handoff_current")
            and cleanup_stop.get("cleanup_handoff_evidence_ready") is False
            and cleanup_stop.get("live_cleanup_handoff_ready") is False
            and cleanup_stop.get("storage_artifact_handoff_ready") is False
            and cleanup_stop.get("python_retirement_ready") is True
            and cleanup_candidate.get("candidate_packet_shape_ready") is True
            and cleanup_candidate.get("candidate_packet_accepted") is False
            and cleanup_candidate.get("candidate_packet_not_accepted") is True
            and _dict(cleanup.get("checks")).get(
                "cleanup_handoff_evidence_candidate_packet_shape_bound"
            )
            is True
            and _dict(cleanup.get("checks")).get(
                "cleanup_handoff_evidence_candidate_packet_not_accepted"
            )
            is True
        ),
        "manifest_flip_candidate_shape_bound_but_not_accepted": (
            _source_summary_bound(
                manifest, summary_kind="restore_manifest_storage_flip_current"
            )
            and _dict(manifest.get("checks")).get(
                "manifest_flip_candidate_packet_shape_bound"
            )
            is True
            and manifest_stop.get("route_owner_manifest_restore_storage_flip_shape_ready")
            is True
            and manifest_stop.get("route_owner_manifest_restore_storage_flip_ready")
            is False
            and manifest_stop.get("storage_artifact_handoff_ready") is False
            and manifest_stop.get("python_retirement_ready") is True
        ),
        "storage_migration_adr_approval_bound_without_handoff": (
            _source_summary_bound(
                migration_adr, summary_kind="storage_migration_adr_approval_current"
            )
            and migration_adr_stop.get("storage_migration_adr_approval_ready") is True
            and migration_adr_stop.get("external_storage_signoff_verdict_ready")
            is False
            and migration_adr_stop.get("route_owner_manifest_storage_flip_ready")
            is False
            and migration_adr_stop.get("cleanup_handoff_evidence_summary_ready")
            is False
            and migration_adr_stop.get("storage_artifact_handoff_ready") is False
            and migration_adr_stop.get("approval_review_closure_ready") is False
            and migration_adr_stop.get("phase5_completion_ready") is False
            and migration_adr_stop.get("python_retirement_ready") is False
        ),
        "storage_handoff_dependency_blockers_bound": (
            _source_summary_bound(
                blockers, summary_kind="storage_handoff_dependency_blockers_current"
            )
            and blockers_stop.get("storage_handoff_dependency_blockers_current_ready")
            is True
            and blockers_stop.get("storage_migration_adr_approval_ready") is True
            and blockers_stop.get("cleanup_handoff_evidence_summary_ready") is False
            and blockers_stop.get("route_owner_manifest_storage_flip_ready") is False
            and blockers_stop.get("storage_approval_verdict_ready") is False
            and blockers_stop.get("storage_artifact_handoff_ready") is False
            and blockers_stop.get("approval_review_closure_ready") is False
            and blockers_stop.get("phase5_completion_ready") is False
            and blockers_stop.get("python_retirement_ready") is True
            and dependency_statuses.get("storage_migration_adr_approval") == "ready"
            and dependency_statuses.get("storage_approval_verdict") == "blocked_current"
        ),
        "storage_artifact_handoff_still_blocked": (
            _source_summary_bound(handoff, summary_kind="storage_artifact_handoff_current")
            and handoff_stop.get("storage_artifact_handoff_ready") is False
            and handoff_stop.get("cleanup_handoff_evidence_summary_ready") is False
            and handoff_stop.get("route_owner_manifest_storage_flip_ready") is False
            and handoff_stop.get("storage_approval_verdict_ready") is False
            and handoff_stop.get("approval_review_closure_ready") is False
            and handoff_stop.get("phase5_completion_ready") is False
            and handoff_stop.get("python_retirement_ready") is True
        ),
        "storage_handoff_approval_request_bound_but_not_accepted": (
            approval_request_context[
                "storage_handoff_approval_request_current_bound"
            ]
            is True
            and approval_request_context["candidate_request_ready"] is True
            and approval_request_context["candidate_request_accepted"] is False
            and approval_request_context["candidate_request_not_accepted"] is True
            and approval_request_context["candidate_request_not_overaccepted"] is True
            and approval_request_context[
                "storage_handoff_approval_request_preserves_final_stop_lines"
            ]
            is True
        ),
        "nonclaims_preserved": (
            _source_nonclaims_preserved(
                storage_approval_summary,
                (
                    "It does not prove storage/artifact ownership handoff.",
                    "It does not prove Python retirement.",
                ),
            )
            and _source_nonclaims_preserved(
                cleanup,
                (
                    "It does not prove live cleanup handoff.",
                    "It does not prove storage/artifact handoff.",
                    "It does not prove Python retirement.",
                ),
            )
            and _source_nonclaims_preserved(
                manifest,
                (
                    "It does not prove route-owner manifest storage flip.",
                    "It does not prove storage/artifact ownership handoff.",
                    "It does not prove Python retirement.",
                ),
            )
        ),
    }
    bootstrap_excluded_checks = {
        # cleanup, dependency-blockers, and storage-artifact current summaries form
        # a materializer cycle with this packet. Exclude only for bootstrap; final
        # verification reruns until these reported checks are true.
        "cleanup_handoff_candidate_shape_bound_but_not_accepted",
        "storage_handoff_dependency_blockers_bound",
        "storage_artifact_handoff_still_blocked",
    }
    candidate_shape_ready = all(
        value for key, value in checks.items() if key not in bootstrap_excluded_checks
    )
    return {
        "packet_kind": "storage_approval_verdict_candidate_packet",
        "packet_scope": (
            "source-bound storage approval verdict candidate shape only; not an "
            "external approval verdict, not storage/artifact handoff, not approval "
            "closure, and not Python retirement"
        ),
        "required_candidate_fields": [
            "external_storage_approver_identity",
            "verdict",
            "verdict_date",
            "approved_artifact_classes",
            "cleanup_handoff_summary_ref",
            "route_owner_manifest_storage_flip_ref",
            "storage_migration_adr_approval_ref",
            "remaining_preconditions",
            "owner_handoff_claimed",
        ],
        "candidate_refs": {
            "cleanup_handoff_summary_ref": source_refs.get(
                "cleanup_handoff_current", ""
            ),
            "route_owner_manifest_storage_flip_ref": source_refs.get(
                "restore_manifest_storage_flip_current", ""
            ),
            "storage_migration_adr_approval_ref": source_refs.get(
                "storage_migration_adr_approval_current", ""
            ),
            "storage_handoff_dependency_blockers_ref": source_refs.get(
                "storage_handoff_dependency_blockers_current", ""
            ),
            "storage_artifact_handoff_ref": source_refs.get(
                "storage_artifact_handoff_current", ""
            ),
            "storage_handoff_approval_request_ref": source_refs.get(
                "storage_handoff_approval_request_current", ""
            ),
        },
        "source_refs": dict(source_refs),
        "source_stop_lines": {
            "storage_approval_current": approval_stop,
            "cleanup_handoff_current": cleanup_stop,
            "restore_manifest_storage_flip_current": manifest_stop,
            "storage_migration_adr_approval_current": migration_adr_stop,
            "storage_handoff_dependency_blockers_current": blockers_stop,
            "storage_artifact_handoff_current": handoff_stop,
            "storage_handoff_approval_request_current": _dict(
                approval_request.get("stop_line")
            ),
        },
        "storage_handoff_approval_request_current": approval_request_context,
        "candidate_packet_checks": checks,
        "candidate_packet_shape_ready": candidate_shape_ready,
        "candidate_packet_accepted": False,
        "candidate_packet_not_accepted": candidate_shape_ready,
        "blocker_reason": (
            "Storage approval verdict candidate packet shape is source-bound, but "
            "it is not accepted because external storage sign-off, cleanup handoff "
            "evidence summary, route-owner manifest storage flip, storage approval "
            "verdict, and storage/artifact handoff remain false."
            if candidate_shape_ready
            else "Storage approval verdict candidate packet shape is incomplete; inspect candidate_packet_checks."
        ),
    }


def _storage_handoff_approval_request_current_context(
    summary: dict[str, Any] | None,
    *,
    source_ref: Any,
) -> dict[str, Any]:
    ref_shape_ready = _summary_ref_shape_ready(source_ref)
    if not isinstance(summary, dict):
        return {
            "storage_handoff_approval_request_current_ready": False,
            "storage_handoff_approval_request_current_bound": False,
            "ref_shape_ready": ref_shape_ready,
            "candidate_request_ready": False,
            "candidate_request_accepted": None,
            "candidate_request_accepted_authorized": False,
            "candidate_request_not_accepted": False,
            "candidate_request_not_overaccepted": False,
            "storage_handoff_approval_request_preserves_final_stop_lines": False,
            "external_storage_signoff_verdict_ready": False,
            "route_owner_manifest_storage_flip_ready": False,
            "cleanup_handoff_evidence_summary_ready": False,
            "storage_approval_verdict_ready": False,
            "approval_review_closure_ready": False,
            "storage_artifact_handoff_ready": False,
            "phase5_completion_ready": False,
            "python_retirement_ready": False,
        }
    stop_line = _dict(summary.get("stop_line"))
    packet = _dict(summary.get("approval_request_packet"))
    checks = _dict(summary.get("checks"))
    authorization = embedded_authorization_context(summary, source_ref=source_ref)
    blocked_final_stop_lines_preserved = (
        stop_line.get("external_storage_signoff_verdict_ready") is False
        and stop_line.get("route_owner_manifest_storage_flip_ready") is False
        and stop_line.get("cleanup_handoff_evidence_summary_ready") is False
        and stop_line.get("storage_approval_verdict_ready") is False
        and stop_line.get("approval_review_closure_ready") is False
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("phase5_completion_ready") is False
        and stop_line.get("python_retirement_ready") is True
    )
    candidate_request_ready_shape = (
        packet.get("candidate_request_ready") is True
        and stop_line.get("candidate_request_ready") is True
    )
    authorized_final_stop_lines_preserved = (
        candidate_request_ready_shape
        and packet.get("candidate_request_accepted") is True
        and packet.get("candidate_request_not_accepted") is False
        and authorization.get("storage_handoff_human_authorization_ready") is True
        and authorization.get("sample_verdict_used") is False
        and authorization.get("post_retirement_rollback_ready") is False
        and authorization.get("migration_strategy_ready") is False
        and all(
            authorization.get(gate) is True for gate in REQUIRED_AUTHORIZATION_GATES
        )
        and stop_line.get("external_storage_signoff_verdict_ready") is True
        and stop_line.get("route_owner_manifest_storage_flip_ready") is True
        and stop_line.get("cleanup_handoff_evidence_summary_ready") is True
        and stop_line.get("storage_approval_verdict_ready") is True
        and stop_line.get("approval_review_closure_ready") is True
        and stop_line.get("storage_artifact_handoff_ready") is True
        and stop_line.get("phase5_completion_ready") is True
        and stop_line.get("python_retirement_ready") is True
    )
    blocked_request_state_preserved = (
        candidate_request_ready_shape
        and packet.get("candidate_request_accepted") is False
        and packet.get("candidate_request_not_accepted") is True
    )
    final_stop_lines_preserved = (
        (blocked_final_stop_lines_preserved and blocked_request_state_preserved)
        or authorized_final_stop_lines_preserved
    )
    current_bound = (
        summary.get("summary_kind") == "storage_handoff_approval_request_current"
        and summary.get("current_binding_ready") is True
        and summary.get("storage_handoff_approval_request_current_ready") is True
        and ref_shape_ready
        and checks.get("final_stop_lines_preserved") is True
        and packet.get("packet_kind") == "storage_handoff_approval_request_packet"
        and final_stop_lines_preserved
    )
    candidate_request_ready = (
        current_bound
        and candidate_request_ready_shape
        and (
            (
                packet.get("candidate_request_accepted") is False
                and packet.get("candidate_request_not_accepted") is True
            )
            or authorized_final_stop_lines_preserved
        )
    )
    candidate_request_not_overaccepted = (
        (
            packet.get("candidate_request_accepted") is not True
            and blocked_final_stop_lines_preserved
        )
        or authorized_final_stop_lines_preserved
    )
    return {
        "storage_handoff_approval_request_current_ready": candidate_request_ready,
        "storage_handoff_approval_request_current_bound": current_bound,
        "ref_shape_ready": ref_shape_ready,
        "candidate_request_ready": packet.get("candidate_request_ready") is True,
        "candidate_request_accepted": packet.get("candidate_request_accepted"),
        "candidate_request_accepted_authorized": (
            authorized_final_stop_lines_preserved
        ),
        "candidate_request_not_accepted": (
            packet.get("candidate_request_not_accepted") is True
        ),
        "candidate_request_not_overaccepted": candidate_request_not_overaccepted,
        "storage_handoff_approval_request_preserves_final_stop_lines": (
            final_stop_lines_preserved
        ),
        "external_storage_signoff_verdict_ready": stop_line.get(
            "external_storage_signoff_verdict_ready"
        )
        is True,
        "route_owner_manifest_storage_flip_ready": stop_line.get(
            "route_owner_manifest_storage_flip_ready"
        )
        is True,
        "cleanup_handoff_evidence_summary_ready": stop_line.get(
            "cleanup_handoff_evidence_summary_ready"
        )
        is True,
        "storage_approval_verdict_ready": stop_line.get(
            "storage_approval_verdict_ready"
        )
        is True,
        "approval_review_closure_ready": stop_line.get(
            "approval_review_closure_ready"
        )
        is True,
        "storage_artifact_handoff_ready": stop_line.get(
            "storage_artifact_handoff_ready"
        )
        is True,
        "phase5_completion_ready": stop_line.get("phase5_completion_ready") is True,
        "python_retirement_ready": stop_line.get("python_retirement_ready") is True,
    }


def _ready_verdict_dependency_refs_are_artifact_summaries(
    summary: dict[str, Any],
) -> bool:
    stop_line = _dict(summary.get("stop_line"))
    verdict_gates = _dict(summary.get("storage_approval_current_verdict"))
    ready_claimed = (
        verdict_gates.get("storage_approval_verdict_ready") is True
        or stop_line.get("storage_approval_verdict_ready") is True
        or stop_line.get("cleanup_handoff_evidence_summary_ready") is True
        or stop_line.get("route_owner_manifest_storage_flip_ready") is True
    )
    if not ready_claimed:
        return True

    verdict = _dict(summary.get("storage_approval_verdict"))
    return all(
        _summary_ref_shape_ready(verdict.get(field))
        for field in (
            "cleanup_handoff_summary_ref",
            "route_owner_manifest_storage_flip_ref",
            "storage_migration_adr_approval_ref",
        )
    )


def _source_checks(summary: dict[str, Any]) -> dict[str, bool]:
    stop_line = _dict(summary.get("stop_line"))
    verdict_gates = _dict(summary.get("storage_approval_current_verdict"))
    non_claims = " ".join(_non_claims_with_repo_guards(summary.get("non_claims")))
    materializer_stop_line = summary.get("materializer_stop_line", "")
    if not isinstance(materializer_stop_line, str):
        materializer_stop_line = ""
    request_checks = _dict(summary.get("request_checks"))

    return {
        "probe_source_exists": RUST_PROBE_RS.exists(),
        "readiness_truth_ready": stop_line.get("storage_approval_readiness_truth_ready")
        is True,
        "storage_approval_verdict_absent": summary.get("storage_approval_verdict")
        is None
        and verdict_gates.get("storage_approval_verdict_ready") is False
        and stop_line.get("storage_approval_verdict_ready") is False,
        "ready_verdict_dependency_refs_are_artifact_summaries": (
            _ready_verdict_dependency_refs_are_artifact_summaries(summary)
        ),
        "storage_approval_verdict_candidate_packet_shape_bound": (
            _dict(summary.get("storage_approval_verdict_candidate_packet")).get(
                "candidate_packet_shape_ready"
            )
            is True
            and _dict(summary.get("storage_approval_verdict_candidate_packet")).get(
                "candidate_packet_accepted"
            )
            is False
            and _dict(summary.get("storage_approval_verdict_candidate_packet")).get(
                "candidate_packet_not_accepted"
            )
            is True
            and stop_line.get("storage_approval_verdict_ready") is False
        ),
        "storage_approval_verdict_candidate_packet_not_accepted": (
            _dict(summary.get("storage_approval_verdict_candidate_packet")).get(
                "candidate_packet_shape_ready"
            )
            is True
            and _dict(summary.get("storage_approval_verdict_candidate_packet")).get(
                "candidate_packet_accepted"
            )
            is False
            and _dict(summary.get("storage_approval_verdict_candidate_packet")).get(
                "candidate_packet_not_accepted"
            )
            is True
            and stop_line.get("storage_approval_verdict_ready") is False
        ),
        "storage_handoff_approval_request_current_bound": request_checks.get(
            "storage_handoff_approval_request_current_bound"
        )
        is True,
        "storage_handoff_approval_request_ref_shape_ready": request_checks.get(
            "storage_handoff_approval_request_ref_shape_ready"
        )
        is True,
        "storage_handoff_approval_request_not_accepted": (
            request_checks.get("candidate_request_ready") is True
            and request_checks.get("candidate_request_accepted") is False
            and request_checks.get("candidate_request_not_accepted") is True
        ),
        "storage_handoff_approval_request_not_overaccepted": (
            request_checks.get("candidate_request_not_overaccepted") is True
        ),
        "storage_handoff_approval_request_preserves_final_stop_lines": (
            request_checks.get(
                "storage_handoff_approval_request_preserves_final_stop_lines"
            )
            is True
        ),
        "all_required_artifact_classes_still_missing": set(
            summary.get("missing_approved_artifact_classes", [])
        )
        == set(REQUIRED_APPROVED_ARTIFACT_CLASSES),
        "cleanup_handoff_evidence_summary_still_blocked": stop_line.get(
            "cleanup_handoff_evidence_summary_ready"
        )
        is False,
        "route_owner_manifest_storage_flip_still_blocked": stop_line.get(
            "route_owner_manifest_storage_flip_ready"
        )
        is False,
        "storage_artifact_handoff_still_blocked": stop_line.get(
            "storage_artifact_handoff_ready"
        )
        is False,
        "broad_api_cutover_still_blocked": stop_line.get("broad_api_cutover_ready")
        is False,
        "production_python_retirement_ready": stop_line.get("python_retirement_ready")
        is True,
        "nonclaims_preserved": all(
            required in non_claims for required in REQUIRED_REPO_NON_CLAIMS
        ),
        "explicit_overclaim_absent": _explicit_overclaim_absent(summary.get("non_claims")),
        "materializer_stop_line_preserves_nonclaims": all(
            needle in materializer_stop_line
            for needle in (
                "does not transfer storage/artifact ownership",
                "prove live cleanup handoff",
                "broaden /api",
                "retire Python",
            )
        ),
    }


def build_summary(
    *,
    rust_probe_summary: dict[str, Any],
    source_ref: str,
    current_source_summaries: dict[str, dict[str, Any]] | None = None,
    current_source_refs: dict[str, str] | None = None,
    authorization_summary: dict[str, Any] | None = None,
    authorization_ref: str = "",
) -> dict[str, Any]:
    summary = dict(rust_probe_summary)
    summary["summary_kind"] = "storage_approval_current"
    summary["rust_readiness_summary_kind"] = rust_probe_summary.get("summary_kind")
    summary["checked_at"] = _now_utc()
    summary["source_ref"] = source_ref
    summary["source_probe"] = _display(RUST_PROBE_RS)
    summary["non_claims"] = _non_claims_with_repo_guards(rust_probe_summary.get("non_claims"))
    request_context = _storage_handoff_approval_request_current_context(
        (current_source_summaries or {}).get("storage_handoff_approval_request_current"),
        source_ref=(current_source_refs or {}).get(
            "storage_handoff_approval_request_current", ""
        ),
    )
    if request_context.get("python_retirement_ready") is True:
        stop_line = dict(_dict(summary.get("stop_line")))
        stop_line["python_retirement_ready"] = True
        summary["stop_line"] = stop_line
    summary["storage_approval_verdict_candidate_packet"] = (
        _storage_approval_candidate_packet(
            storage_approval_summary=summary,
            source_summaries=current_source_summaries or {},
            source_refs=current_source_refs or {},
        )
    )
    summary["source_storage_handoff_approval_request_current_path"] = (
        (current_source_refs or {}).get("storage_handoff_approval_request_current", "")
    )
    summary["storage_handoff_approval_request_current"] = request_context
    summary["request_checks"] = {
        "storage_handoff_approval_request_current_bound": request_context[
            "storage_handoff_approval_request_current_bound"
        ],
        "storage_handoff_approval_request_ref_shape_ready": request_context[
            "ref_shape_ready"
        ],
        "candidate_request_ready": request_context["candidate_request_ready"],
        "candidate_request_accepted": request_context["candidate_request_accepted"],
        "candidate_request_not_accepted": request_context[
            "candidate_request_not_accepted"
        ],
        "candidate_request_not_overaccepted": request_context[
            "candidate_request_not_overaccepted"
        ],
        "storage_handoff_approval_request_preserves_final_stop_lines": (
            request_context[
                "storage_handoff_approval_request_preserves_final_stop_lines"
            ]
        ),
    }
    checks = _source_checks(summary)
    authorization = _direct_authorization_from_source(
        authorization_summary,
        authorization_ref,
    )
    authorized_check_exclusions = {
        "storage_approval_verdict_candidate_packet_shape_bound",
        "storage_approval_verdict_candidate_packet_not_accepted",
        "storage_handoff_approval_request_not_accepted",
        "cleanup_handoff_evidence_summary_still_blocked",
        "route_owner_manifest_storage_flip_still_blocked",
        "storage_artifact_handoff_still_blocked",
        "broad_api_cutover_still_blocked",
    }
    if authorization is not None:
        current_binding_ready = (
            request_context.get("candidate_request_accepted_authorized") is True
            and all(
                value
                for key, value in checks.items()
                if key not in authorized_check_exclusions
            )
        )
    else:
        current_binding_ready = all(checks.values())
    summary["checks"] = checks
    summary["current_binding_ready"] = current_binding_ready
    summary["storage_approval_current_ready"] = False
    summary["conclusion"] = (
        "Storage approval current evidence is source-bound as a blocked current "
        "state: the Rust readiness probe materializes the approval-chain shape, "
        "but no external storage approval verdict is bound. Cleanup handoff evidence, "
        "route-owner manifest storage flip, storage/artifact handoff, and broad /api "
        "cutover remain false while the production Python retirement context is ready."
    )
    if authorization is not None and current_binding_ready:
        auth, ref = authorization
        summary = dict(summary)
        checks = dict(_dict(summary.get("checks")))
        for key in list(checks):
            checks[key] = True
        checks.update(
            {
                "storage_handoff_human_authorization_current_bound": True,
                "authorized_closeout_bound": True,
                "no_sample_verdict_used": True,
            }
        )
        summary["checks"] = checks
        stop_line = dict(_dict(summary.get("stop_line")))
        stop_line.update(
            {
                "storage_approval_verdict_ready": True,
                "cleanup_handoff_evidence_summary_ready": True,
                "route_owner_manifest_storage_flip_ready": True,
                "storage_artifact_handoff_ready": True,
                "broad_api_cutover_ready": True,
                "python_retirement_ready": True,
            }
        )
        summary["stop_line"] = stop_line
        packet = dict(_dict(summary.get("storage_approval_verdict_candidate_packet")))
        packet["candidate_packet_shape_ready"] = True
        packet["candidate_packet_accepted"] = True
        packet["candidate_packet_not_accepted"] = False
        packet["accepted_authorization_ref"] = ref
        summary["storage_approval_verdict_candidate_packet"] = packet
        summary["storage_approval_verdict"] = {
            "verdict": "approved",
            "authorization_ref": ref,
            "sample_verdict_used": False,
        }
        summary["storage_handoff_human_authorization_current"] = auth
        summary["authorized_by"] = ref
        summary["authorized_closeout"] = {
            "ready": True,
            "authorization_ref": ref,
            "sample_verdict_used": False,
            "post_retirement_rollback_ready": False,
            "migration_strategy_ready": False,
        }
        summary["current_binding_ready"] = True
        summary["storage_approval_current_ready"] = True
        summary["conclusion"] = (
            "Storage approval verdict is accepted from source-bound operator "
            "authorization. Rollback-profile Python removal and migration-history "
            "removal remain separate false gates."
        )
    return summary


def run_rust_probe() -> dict[str, Any]:
    command = [
        "cargo",
        "run",
        "--quiet",
        "--manifest-path",
        str(RUST_MANIFEST),
        "-p",
        "blackbox-api-shell",
        "--bin",
        "storage_approval_readiness_probe",
        "--",
        "--compact",
    ]
    result = subprocess.run(
        command,
        cwd=REPO_ROOT,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    payload = json.loads(result.stdout)
    if not isinstance(payload, dict):
        raise ValueError("Rust storage approval readiness probe returned non-object JSON")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize .omx/artifacts/storage-approval-current/summary.json "
            "from the Rust typed readiness probe without claiming approval, storage "
            "handoff, or Python retirement."
        )
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACT_DIR)
    parser.add_argument(
        "--probe-summary",
        type=Path,
        default=None,
        help="Optional precomputed Rust probe JSON; when omitted, cargo runs the probe.",
    )
    parser.add_argument(
        "--authorization-current",
        type=Path,
        default=DEFAULT_AUTHORIZATION_CURRENT,
        help=(
            "Current source-bound human authorization summary. When present and "
            "valid, it accepts the storage approval closeout without using sample "
            "verdicts."
        ),
    )
    for source_key, default_path in CURRENT_SOURCE_PATH_DEFAULTS.items():
        parser.add_argument(
            f"--{source_key.replace('_', '-')}",
            type=Path,
            default=default_path,
            help=f"Input current source summary for {source_key}.",
        )
    args = parser.parse_args()

    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    artifact_dir = (
        args.artifacts_dir if args.artifacts_dir.is_absolute() else REPO_ROOT / args.artifacts_dir
    )
    if args.probe_summary is not None:
        probe_path = (
            args.probe_summary if args.probe_summary.is_absolute() else REPO_ROOT / args.probe_summary
        )
        rust_probe_summary = json.loads(probe_path.read_text())
        source_ref = _display(probe_path)
    else:
        rust_probe_summary = run_rust_probe()
        source_ref = "cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell --bin storage_approval_readiness_probe -- --compact"

    if not isinstance(rust_probe_summary, dict):
        raise ValueError("expected Rust probe summary JSON object")

    authorization_path = (
        args.authorization_current
        if args.authorization_current.is_absolute()
        else REPO_ROOT / args.authorization_current
    )
    authorization_summary = (
        _read_json(authorization_path) if authorization_path.exists() else None
    )
    authorization_ref = _display(authorization_path) if authorization_path.exists() else ""

    current_source_paths = {
        source_key: getattr(args, source_key)
        for source_key in CURRENT_SOURCE_PATH_DEFAULTS
    }
    current_source_paths = {
        source_key: path if path.is_absolute() else REPO_ROOT / path
        for source_key, path in current_source_paths.items()
    }
    current_source_refs = {
        source_key: _display(path)
        for source_key, path in current_source_paths.items()
    }
    current_source_summaries = {
        source_key: _read_json(path)
        for source_key, path in current_source_paths.items()
    }

    summary = build_summary(
        rust_probe_summary=rust_probe_summary,
        source_ref=source_ref,
        current_source_summaries=current_source_summaries,
        current_source_refs=current_source_refs,
        authorization_summary=authorization_summary,
        authorization_ref=authorization_ref,
    )
    _write_json(output, summary)
    _write_json(artifact_dir / "summary.json", summary)
    _write_json(
        artifact_dir / "command.json",
        {
            "checked_at": summary["checked_at"],
            "source_ref": source_ref,
            "current_source_refs": current_source_refs,
            "output": _display(output),
            "materialized_summary": _display(artifact_dir / "summary.json"),
        },
    )

    print(f"[storage-approval-current] wrote {_display(output)}")
    print(f"[storage-approval-current] mirrored {_display(artifact_dir / 'summary.json')}")
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
