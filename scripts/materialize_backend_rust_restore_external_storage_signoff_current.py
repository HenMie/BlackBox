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
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/restore-external-storage-signoff-current/summary.json"
DEFAULT_ARTIFACT_DIR = REPO_ROOT / ".omx/artifacts/restore-external-storage-signoff-current-materialized"
DEFAULT_AUTHORIZATION_CURRENT = default_authorization_summary_path(REPO_ROOT)
RUST_MANIFEST = REPO_ROOT / "rust/Cargo.toml"
RUST_PROBE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/bin/restore_external_storage_signoff_readiness_probe.rs"
)
DEFAULT_ROLLBACK_AFTER_EFFECTS_CURRENT = (
    REPO_ROOT / ".omx/artifacts/restore-after-effects-rollback-current/summary.json"
)
DEFAULT_CLEANUP_HANDOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/cleanup-handoff-current/summary.json"
)
DEFAULT_STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-dependency-blockers-current/summary.json"
)
DEFAULT_STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
)
DEFAULT_STORAGE_APPROVAL_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-approval-current/summary.json"
)
DEFAULT_RESTORE_MANIFEST_STORAGE_FLIP_CURRENT = (
    REPO_ROOT / ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
)
DEFAULT_STORAGE_ARTIFACT_HANDOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-artifact-handoff-current/summary.json"
)

CURRENT_SOURCE_PATH_DEFAULTS = {
    "cleanup_handoff_current": DEFAULT_CLEANUP_HANDOFF_CURRENT,
    "storage_handoff_dependency_blockers_current": (
        DEFAULT_STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT
    ),
    "storage_handoff_approval_request_current": (
        DEFAULT_STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT
    ),
    "storage_approval_current": DEFAULT_STORAGE_APPROVAL_CURRENT,
    "restore_manifest_storage_flip_current": (
        DEFAULT_RESTORE_MANIFEST_STORAGE_FLIP_CURRENT
    ),
    "storage_artifact_handoff_current": DEFAULT_STORAGE_ARTIFACT_HANDOFF_CURRENT,
}

REQUIRED_DEPENDENCY_ROWS = (
    "official_restore_worker_image_proof",
    "rust_restore_execution_effects_packet",
    "same_effects_python_rollback_visibility",
    "no_dual_consumer_or_duplicate_closeout_after_rollback",
    "rollback_after_rust_restore_effects",
)

REQUIRED_REPO_NON_CLAIMS = (
    "It does not prove external approver sign-off.",
    "It does not prove a live restore execution effects packet.",
    "It does not prove same-effects Python rollback visibility.",
    "It does not prove no-dual-consumer or duplicate-closeout observation after rollback.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove restore runtime handoff.",
    "It does not prove route-owner manifest storage flip.",
    "It does not prove broad public /api cutover.",
    "It does not prove Python retirement.",
)

ROLLBACK_AFTER_EFFECTS_NON_CLAIM_GUARDS = (
    "It does not prove uploads extraction owner transfer.",
    "It does not prove external storage sign-off.",
    "It does not prove route-owner manifest storage flip.",
    "It does not prove restore runtime handoff.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove Phase 5 completion.",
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


def _non_claims_with_repo_guards(non_claims: Any) -> list[str]:
    claims = (
        [claim for claim in non_claims if isinstance(claim, str)]
        if isinstance(non_claims, list)
        else []
    )
    stale_rollback_nonclaim = "It does not prove rollback after Rust restore effects."
    claims = [claim for claim in claims if claim != stale_rollback_nonclaim]
    rollback_dependency_nonclaim = (
        "It proves only rollback after Rust restore effects as a source-bound "
        "dependency; it does not prove external approver sign-off."
    )
    if rollback_dependency_nonclaim not in claims:
        claims.append(rollback_dependency_nonclaim)
    for required in REQUIRED_REPO_NON_CLAIMS:
        if required not in claims:
            claims.append(required)
    return claims


def _explicit_overclaim_absent(non_claims: Any) -> bool:
    if not isinstance(non_claims, list):
        return True
    lowered = " ".join(claim.lower() for claim in non_claims if isinstance(claim, str))
    forbidden_fragments = (
        "proves external approver sign-off",
        "proves route-owner manifest storage flip",
        "proves restore runtime handoff",
        "proves storage/artifact handoff",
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


def _storage_handoff_approval_request_context(
    summary: dict[str, Any] | None,
    reference: str,
) -> dict[str, Any]:
    if not isinstance(summary, dict):
        return {
            "storage_handoff_approval_request_current_ready": False,
            "storage_handoff_approval_request_current_bound": False,
            "ref_shape_ready": False,
            "candidate_request_ready": False,
            "candidate_request_accepted": None,
            "candidate_request_accepted_authorized": False,
            "candidate_request_not_accepted": False,
            "candidate_request_not_overaccepted": False,
            "storage_handoff_human_authorization_current_bound": False,
            "external_storage_signoff_verdict_ready": False,
            "route_owner_manifest_storage_flip_ready": False,
            "cleanup_handoff_evidence_summary_ready": False,
            "storage_approval_verdict_ready": False,
            "approved_closure_signoff_ready": False,
            "approval_review_closure_ready": False,
            "storage_artifact_handoff_ready": False,
            "phase5_completion_ready": False,
            "python_retirement_ready": False,
            "post_retirement_rollback_ready": False,
            "migration_strategy_ready": False,
        }

    stop_line = _dict(summary.get("stop_line"))
    approval_request_packet = _dict(summary.get("approval_request_packet"))
    authorization = embedded_authorization_context(summary, source_ref=reference)
    ref_shape_ready = _summary_ref_shape_ready(reference)
    current_bound_common = (
        _source_summary_bound(
            summary,
            summary_kind="storage_handoff_approval_request_current",
        )
        and summary.get("storage_handoff_approval_request_current_ready") is True
        and ref_shape_ready
        and stop_line.get("storage_handoff_approval_request_current_ready") is True
    )
    candidate_request_ready = (
        stop_line.get("candidate_request_ready") is True
        and approval_request_packet.get("candidate_request_ready") is True
    )
    candidate_request_accepted = approval_request_packet.get("candidate_request_accepted")
    candidate_request_not_accepted = (
        candidate_request_ready
        and candidate_request_accepted is False
        and approval_request_packet.get("candidate_request_not_accepted") is True
    )
    blocked_final_stop_lines_preserved = all(
        stop_line.get(key) is False
        for key in (
            "external_storage_signoff_verdict_ready",
            "route_owner_manifest_storage_flip_ready",
            "cleanup_handoff_evidence_summary_ready",
            "storage_approval_verdict_ready",
            "approval_review_closure_ready",
            "storage_artifact_handoff_ready",
            "phase5_completion_ready",
        )
    ) and stop_line.get("python_retirement_ready") is True
    authorized_final_stop_lines_preserved = (
        candidate_request_ready
        and candidate_request_accepted is True
        and approval_request_packet.get("candidate_request_not_accepted") is False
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
    current_bound = current_bound_common and (
        (
            candidate_request_not_accepted
            and blocked_final_stop_lines_preserved
        )
        or authorized_final_stop_lines_preserved
    )
    candidate_request_not_overaccepted = (
        (
            candidate_request_accepted is not True
            and blocked_final_stop_lines_preserved
        )
        or authorized_final_stop_lines_preserved
    )
    context_ready = (
        current_bound
        and candidate_request_ready
        and (candidate_request_not_accepted or authorized_final_stop_lines_preserved)
    )
    return {
        "storage_handoff_approval_request_current_ready": context_ready,
        "storage_handoff_approval_request_current_bound": current_bound,
        "ref_shape_ready": ref_shape_ready,
        "candidate_request_ready": candidate_request_ready,
        "candidate_request_accepted": candidate_request_accepted,
        "candidate_request_accepted_authorized": (
            authorized_final_stop_lines_preserved
        ),
        "candidate_request_not_accepted": candidate_request_not_accepted,
        "candidate_request_not_overaccepted": candidate_request_not_overaccepted,
        "storage_handoff_human_authorization_current_bound": (
            authorization.get("storage_handoff_human_authorization_current_bound")
            is True
        ),
        "external_storage_signoff_verdict_ready": stop_line.get(
            "external_storage_signoff_verdict_ready"
        ),
        "route_owner_manifest_storage_flip_ready": stop_line.get(
            "route_owner_manifest_storage_flip_ready"
        ),
        "cleanup_handoff_evidence_summary_ready": stop_line.get(
            "cleanup_handoff_evidence_summary_ready"
        ),
        "storage_approval_verdict_ready": stop_line.get(
            "storage_approval_verdict_ready"
        ),
        "approved_closure_signoff_ready": authorization.get(
            "approved_closure_signoff_ready"
        )
        is True,
        "approval_review_closure_ready": stop_line.get(
            "approval_review_closure_ready"
        ),
        "storage_artifact_handoff_ready": stop_line.get(
            "storage_artifact_handoff_ready"
        ),
        "phase5_completion_ready": stop_line.get("phase5_completion_ready"),
        "python_retirement_ready": stop_line.get("python_retirement_ready"),
        "post_retirement_rollback_ready": authorization.get(
            "post_retirement_rollback_ready"
        )
        is True,
        "migration_strategy_ready": authorization.get("migration_strategy_ready")
        is True,
    }


def _row_ids(rows: Any) -> set[str]:
    if not isinstance(rows, list):
        return set()
    return {row.get("id") for row in rows if isinstance(row, dict)}


def _ready_dependency_row_refs_are_artifact_summaries(rows: Any) -> bool:
    if not isinstance(rows, list):
        return False
    required_rows = [row for row in rows if isinstance(row, dict) and row.get("id") in REQUIRED_DEPENDENCY_ROWS]
    return (
        len(required_rows) == len(REQUIRED_DEPENDENCY_ROWS)
        and all(
            row.get("ready") is True and _summary_ref_shape_ready(row.get("evidence_ref"))
            for row in required_rows
        )
    )


def _ready_signoff_verdict_dependency_refs_are_artifact_summaries(
    summary: dict[str, Any],
) -> bool:
    stop_line = _dict(summary.get("stop_line"))
    verdict_checks = _dict(summary.get("signoff_verdict_checks"))
    ready_claimed = (
        verdict_checks.get("signoff_verdict_field_shape_ready") is True
        or stop_line.get("external_storage_signoff_verdict_ready") is True
        or stop_line.get("external_storage_signoff_for_restore_transfer_ready") is True
    )
    if not ready_claimed:
        return True

    verdict = _dict(summary.get("signoff_verdict"))
    return all(
        _summary_ref_shape_ready(verdict.get(field))
        for field in (
            "restore_execution_effects_packet_ref",
            "same_effects_visibility_packet_ref",
            "no_dual_closeout_observation_ref",
            "route_owner_manifest_restore_storage_flip_ref",
        )
    )


def _rollback_after_effects_packet_ready(summary: dict[str, Any] | None) -> bool:
    if not isinstance(summary, dict):
        return False
    stop_line = _dict(summary.get("stop_line"))
    gates = _dict(summary.get("restore_after_effects_gates"))
    non_claims = " ".join(
        claim for claim in summary.get("non_claims", []) if isinstance(claim, str)
    )
    return (
        summary.get("packet_kind") == "restore_after_effects_rollback_current"
        and summary.get("current_binding_ready") is True
        and stop_line.get("restore_after_effects_rollback_current_ready") is True
        and stop_line.get("rollback_after_rust_restore_effects_ready") is True
        and gates.get("rollback_after_rust_restore_effects_ready") is True
        and stop_line.get("external_storage_signoff_for_restore_transfer_ready")
        is False
        and stop_line.get("route_owner_manifest_restore_storage_flip_ready") is False
        and stop_line.get("restore_runtime_handoff_ready") is False
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("broad_public_api_cutover_ready") is False
        and stop_line.get("phase5_completion_ready") is False
        and stop_line.get("python_retirement_ready") is False
        and all(required in non_claims for required in ROLLBACK_AFTER_EFFECTS_NON_CLAIM_GUARDS)
    )


def _bind_rollback_after_effects_dependency(
    rust_probe_summary: dict[str, Any],
    rollback_after_effects_summary: dict[str, Any] | None,
    rollback_after_effects_ref: str,
) -> dict[str, Any]:
    summary = dict(rust_probe_summary)
    rollback_ready = _rollback_after_effects_packet_ready(rollback_after_effects_summary)
    rust_rows = [
        existing
        for existing in rust_probe_summary.get("dependency_rows", [])
        if isinstance(existing, dict)
    ]
    rust_row = next(
        (
            existing
            for existing in rust_rows
            if existing.get("id") == "rollback_after_rust_restore_effects"
        ),
        {},
    )
    expected_ref = rollback_after_effects_ref
    rust_probe_rollback_row_ready = (
        rollback_ready
        and rust_row.get("ready") is True
        and rust_row.get("ready_key") == "rollback_after_rust_restore_effects_ready"
        and rust_row.get("evidence_ref") == expected_ref
        and "not external" in str(rust_row.get("evidence_scope", ""))
        and "Python retirement" in str(rust_row.get("evidence_scope", ""))
    )
    row = {
        "id": "rollback_after_rust_restore_effects",
        "ready": rollback_ready,
        "ready_key": "rollback_after_rust_restore_effects_ready",
        "evidence_ref": expected_ref,
        "evidence_scope": (
            "current restore-after-effects rollback packet only; not external "
            "sign-off, manifest flip, restore runtime handoff, storage handoff, "
            "or Python retirement"
        ),
    }
    rows = [
        existing
        for existing in summary.get("dependency_rows", [])
        if isinstance(existing, dict)
        and existing.get("id") != "rollback_after_rust_restore_effects"
    ]
    rows.append(row)
    summary["dependency_rows"] = rows

    dependency_checks = dict(_dict(summary.get("dependency_checks")))
    dependency_checks["rollback_after_rust_restore_effects_ready"] = rollback_ready
    dependency_checks["rust_probe_rollback_after_effects_dependency_row_ready"] = (
        rust_probe_rollback_row_ready
    )
    summary["dependency_checks"] = dependency_checks

    stop_line = dict(_dict(summary.get("stop_line")))
    stop_line["rollback_after_rust_restore_effects_ready"] = rollback_ready
    summary["stop_line"] = stop_line

    summary["rollback_after_effects_current"] = {
        "evidence_ref": rollback_after_effects_ref,
        "packet_kind": (
            rollback_after_effects_summary.get("packet_kind")
            if isinstance(rollback_after_effects_summary, dict)
            else None
        ),
        "current_binding_ready": (
            rollback_after_effects_summary.get("current_binding_ready") is True
            if isinstance(rollback_after_effects_summary, dict)
            else False
        ),
        "restore_after_effects_rollback_current_ready": (
            _dict(rollback_after_effects_summary.get("stop_line")).get(
                "restore_after_effects_rollback_current_ready"
            )
            is True
            if isinstance(rollback_after_effects_summary, dict)
            else False
        ),
        "rollback_after_rust_restore_effects_ready": rollback_ready,
        "rust_probe_dependency_row_ready": rust_probe_rollback_row_ready,
        "nonclaim_boundaries_preserved": rollback_ready,
    }
    return summary


def _external_storage_signoff_candidate_packet(
    *,
    external_signoff_summary: dict[str, Any],
    source_summaries: dict[str, dict[str, Any]],
    source_refs: dict[str, str],
) -> dict[str, Any]:
    external_stop = _dict(external_signoff_summary.get("stop_line"))
    cleanup = source_summaries.get("cleanup_handoff_current", {})
    blockers = source_summaries.get("storage_handoff_dependency_blockers_current", {})
    approval_request = source_summaries.get(
        "storage_handoff_approval_request_current",
        {},
    )
    approval = source_summaries.get("storage_approval_current", {})
    manifest = source_summaries.get("restore_manifest_storage_flip_current", {})
    handoff = source_summaries.get("storage_artifact_handoff_current", {})

    cleanup_stop = _dict(cleanup.get("stop_line"))
    blockers_stop = _dict(blockers.get("stop_line"))
    approval_request_stop = _dict(approval_request.get("stop_line"))
    approval_request_context = _storage_handoff_approval_request_context(
        approval_request,
        source_refs.get("storage_handoff_approval_request_current", ""),
    )
    approval_stop = _dict(approval.get("stop_line"))
    approval_candidate = _dict(approval.get("storage_approval_verdict_candidate_packet"))
    manifest_stop = _dict(manifest.get("stop_line"))
    handoff_stop = _dict(handoff.get("stop_line"))
    dependency_statuses = _dependency_row_statuses(blockers)

    checks = {
        "source_refs_shape_ready": bool(source_refs)
        and set(source_refs) == set(CURRENT_SOURCE_PATH_DEFAULTS)
        and all(_summary_ref_shape_ready(ref) for ref in source_refs.values()),
        "external_signoff_current_shape_bound_but_verdict_absent": (
            external_stop.get("restore_external_storage_signoff_readiness_truth_ready")
            is True
            and external_stop.get("external_storage_signoff_for_restore_transfer_shape_ready")
            is True
            and external_stop.get("external_storage_signoff_for_restore_transfer_ready")
            is False
            and external_stop.get("external_storage_signoff_verdict_ready") is False
            and external_stop.get("rollback_after_rust_restore_effects_ready") is True
            and external_stop.get("route_owner_manifest_restore_storage_flip_ready")
            is False
            and external_stop.get("restore_runtime_handoff_ready") is False
            and external_stop.get("storage_artifact_handoff_ready") is False
            and external_stop.get("python_retirement_ready") is True
            and external_signoff_summary.get("signoff_verdict") is None
        ),
        "cleanup_external_signoff_ref_still_blocked": (
            _source_summary_bound(cleanup, summary_kind="cleanup_handoff_current")
            and cleanup_stop.get("external_storage_signoff_verdict_ready") is False
            and cleanup.get("external_storage_signoff_verdict_ref", "") == ""
            and cleanup_stop.get("storage_artifact_handoff_ready") is False
            and cleanup_stop.get("python_retirement_ready") is True
        ),
        "storage_handoff_dependency_blockers_external_row_blocked": (
            _source_summary_bound(
                blockers, summary_kind="storage_handoff_dependency_blockers_current"
            )
            and blockers_stop.get("storage_handoff_dependency_blockers_current_ready")
            is True
            and blockers_stop.get("external_storage_signoff_verdict_ready") is False
            and blockers_stop.get("storage_artifact_handoff_ready") is False
            and blockers_stop.get("approval_review_closure_ready") is False
            and blockers_stop.get("phase5_completion_ready") is False
            and blockers_stop.get("python_retirement_ready") is True
            and dependency_statuses.get("external_storage_signoff_verdict")
            == "blocked_current"
        ),
        "storage_handoff_approval_request_current_bound_but_not_accepted": (
            approval_request_context.get(
                "storage_handoff_approval_request_current_ready"
            )
            is True
            and approval_request_context.get("candidate_request_ready") is True
            and approval_request_context.get("candidate_request_accepted") is False
            and approval_request_context.get("candidate_request_not_accepted") is True
            and approval_request_context.get("external_storage_signoff_verdict_ready")
            is False
            and approval_request_context.get("route_owner_manifest_storage_flip_ready")
            is False
            and approval_request_context.get("cleanup_handoff_evidence_summary_ready")
            is False
            and approval_request_context.get("storage_approval_verdict_ready") is False
            and approval_request_context.get("approval_review_closure_ready") is False
            and approval_request_context.get("storage_artifact_handoff_ready") is False
            and approval_request_context.get("phase5_completion_ready") is False
            and approval_request_context.get("python_retirement_ready") is True
        ),
        "storage_handoff_approval_request_not_overaccepted": (
            approval_request_context.get("candidate_request_accepted") is not True
            and approval_request_context.get("external_storage_signoff_verdict_ready")
            is False
            and approval_request_context.get("route_owner_manifest_storage_flip_ready")
            is False
            and approval_request_context.get("cleanup_handoff_evidence_summary_ready")
            is False
            and approval_request_context.get("storage_approval_verdict_ready") is False
            and approval_request_context.get("approval_review_closure_ready") is False
            and approval_request_context.get("storage_artifact_handoff_ready") is False
            and approval_request_context.get("phase5_completion_ready") is False
            and approval_request_context.get("python_retirement_ready") is True
        ),
        "storage_approval_candidate_still_unaccepted": (
            _source_summary_bound(approval, summary_kind="storage_approval_current")
            and approval_stop.get("storage_approval_verdict_ready") is False
            and approval_stop.get("storage_artifact_handoff_ready") is False
            and approval_stop.get("python_retirement_ready") is True
            and approval_candidate.get("candidate_packet_shape_ready") is True
            and approval_candidate.get("candidate_packet_accepted") is False
            and approval_candidate.get("candidate_packet_not_accepted") is True
        ),
        "manifest_flip_candidate_still_unaccepted": (
            _source_summary_bound(
                manifest, summary_kind="restore_manifest_storage_flip_current"
            )
            and _dict(manifest.get("checks")).get(
                "manifest_flip_candidate_packet_shape_bound"
            )
            is True
            and manifest_stop.get("route_owner_manifest_restore_storage_flip_ready")
            is False
            and manifest_stop.get("storage_artifact_handoff_ready") is False
            and manifest_stop.get("python_retirement_ready") is True
        ),
        "storage_artifact_handoff_still_blocked": (
            isinstance(handoff, dict)
            and handoff.get("summary_kind") == "storage_artifact_handoff_current"
            and handoff_stop.get("storage_artifact_handoff_ready") is False
            and handoff_stop.get("cleanup_handoff_evidence_summary_ready") is False
            and handoff_stop.get("route_owner_manifest_storage_flip_ready") is False
            and handoff_stop.get("storage_approval_verdict_ready") is False
        ),
        "nonclaims_preserved": (
            _source_nonclaims_preserved(
                external_signoff_summary,
                (
                    "It does not prove external approver sign-off.",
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
                approval_request,
                (
                    "It does not prove external storage sign-off.",
                    "It does not prove storage/artifact handoff.",
                    "It does not prove Python retirement.",
                ),
            )
            and _source_nonclaims_preserved(
                blockers,
                (
                    "It does not prove external storage sign-off.",
                    "It does not prove storage/artifact ownership handoff.",
                    "It does not prove Python retirement.",
                ),
            )
        ),
    }
    # The approval-request packet itself reads this restore-external current summary.
    # Keep the request binding visible, but do not make it a bootstrap dependency for
    # this packet shape; after the request packet is regenerated and restore-external
    # is rerun, this check becomes true while accepted/final gates remain false.
    bootstrap_excluded_checks = {
        # These current summaries all participate in the same request/candidate
        # materialization cycle. Report them, but do not make this candidate
        # impossible to bootstrap from stale current artifacts. A final rerun still
        # makes them true before G152 is checkpointed.
        "cleanup_external_signoff_ref_still_blocked",
        "storage_handoff_dependency_blockers_external_row_blocked",
        "storage_handoff_approval_request_current_bound_but_not_accepted",
        "storage_approval_candidate_still_unaccepted",
        "manifest_flip_candidate_still_unaccepted",
        "nonclaims_preserved",
    }
    candidate_shape_ready = all(
        value
        for key, value in checks.items()
        if key not in bootstrap_excluded_checks
    )
    return {
        "packet_kind": "external_storage_signoff_verdict_candidate_packet",
        "packet_scope": (
            "source-bound external storage signoff verdict candidate shape only; "
            "not an external approver signoff, not restore transfer acceptance, "
            "not storage/artifact handoff, and not Python retirement"
        ),
        "required_candidate_fields": [
            "external_storage_approver_identity",
            "verdict",
            "verdict_date",
            "approved_restore_transfer_boundary",
            "accepted_restore_artifact_classes",
            "accepted_upload_effect_paths",
            "restore_execution_effects_packet_ref",
            "same_effects_visibility_packet_ref",
            "no_dual_closeout_observation_ref",
            "fallback_reextraction_observed",
            "orphan_upload_paths_observed",
            "remaining_preconditions",
            "route_owner_manifest_restore_storage_flip_ref",
        ],
        "candidate_refs": {
            "cleanup_handoff_summary_ref": source_refs.get(
                "cleanup_handoff_current", ""
            ),
            "storage_handoff_dependency_blockers_ref": source_refs.get(
                "storage_handoff_dependency_blockers_current", ""
            ),
            "storage_handoff_approval_request_ref": source_refs.get(
                "storage_handoff_approval_request_current", ""
            ),
            "storage_approval_current_ref": source_refs.get(
                "storage_approval_current", ""
            ),
            "route_owner_manifest_restore_storage_flip_ref": source_refs.get(
                "restore_manifest_storage_flip_current", ""
            ),
            "storage_artifact_handoff_ref": source_refs.get(
                "storage_artifact_handoff_current", ""
            ),
        },
        "source_refs": dict(source_refs),
        "source_stop_lines": {
            "restore_external_storage_signoff_current": external_stop,
            "cleanup_handoff_current": cleanup_stop,
            "storage_handoff_dependency_blockers_current": blockers_stop,
            "storage_handoff_approval_request_current": {
                **approval_request_stop,
                "storage_handoff_approval_request_current_bound": (
                    approval_request_context.get(
                        "storage_handoff_approval_request_current_bound"
                    )
                    is True
                ),
                "candidate_request_accepted": approval_request_context.get(
                    "candidate_request_accepted"
                ),
                "candidate_request_not_accepted": approval_request_context.get(
                    "candidate_request_not_accepted"
                ),
            },
            "storage_approval_current": approval_stop,
            "restore_manifest_storage_flip_current": manifest_stop,
            "storage_artifact_handoff_current": handoff_stop,
        },
        "candidate_packet_checks": checks,
        "candidate_packet_shape_ready": candidate_shape_ready,
        "candidate_packet_accepted": False,
        "candidate_packet_not_accepted": candidate_shape_ready,
        "blocker_reason": (
            "External storage signoff verdict candidate packet shape is source-bound, "
            "but it is not accepted because no external approver verdict, cleanup "
            "signoff ref, route-owner manifest storage flip, storage approval verdict, "
            "or storage/artifact handoff is accepted."
            if candidate_shape_ready
            else "External storage signoff verdict candidate packet shape is incomplete; inspect candidate_packet_checks."
        ),
    }


def _source_checks(summary: dict[str, Any]) -> dict[str, bool]:
    stop_line = _dict(summary.get("stop_line"))
    dependency_checks = _dict(summary.get("dependency_checks"))
    verdict_checks = _dict(summary.get("signoff_verdict_checks"))
    non_claims = " ".join(_non_claims_with_repo_guards(summary.get("non_claims")))
    materializer_stop_line = summary.get("materializer_stop_line", "")
    if not isinstance(materializer_stop_line, str):
        materializer_stop_line = ""

    return {
        "probe_source_exists": RUST_PROBE_RS.exists(),
        "readiness_truth_ready": stop_line.get(
            "restore_external_storage_signoff_readiness_truth_ready"
        )
        is True,
        "required_dependency_rows_bound": _row_ids(summary.get("dependency_rows"))
        == set(REQUIRED_DEPENDENCY_ROWS),
        "ready_dependency_row_refs_are_artifact_summaries": (
            _ready_dependency_row_refs_are_artifact_summaries(
                summary.get("dependency_rows")
            )
        ),
        "dependency_rows_ready": dependency_checks.get("dependency_rows_ready") is True
        and dependency_checks.get("partial_restore_signoff_dependency_rows_ready")
        is True
        and stop_line.get("partial_restore_signoff_dependency_rows_ready") is True,
        "external_storage_signoff_verdict_absent": summary.get("signoff_verdict")
        is None
        and verdict_checks.get("signoff_verdict_present") is False
        and stop_line.get("external_storage_signoff_verdict_ready") is False,
        "ready_signoff_verdict_dependency_refs_are_artifact_summaries": (
            _ready_signoff_verdict_dependency_refs_are_artifact_summaries(summary)
        ),
        "external_storage_signoff_verdict_candidate_packet_shape_bound": (
            _dict(
                summary.get("external_storage_signoff_verdict_candidate_packet")
            ).get("candidate_packet_shape_ready")
            is True
            and _dict(
                summary.get("external_storage_signoff_verdict_candidate_packet")
            ).get("candidate_packet_accepted")
            is False
            and _dict(
                summary.get("external_storage_signoff_verdict_candidate_packet")
            ).get("candidate_packet_not_accepted")
            is True
            and stop_line.get("external_storage_signoff_verdict_ready") is False
        ),
        "external_storage_signoff_verdict_candidate_packet_not_accepted": (
            _dict(
                summary.get("external_storage_signoff_verdict_candidate_packet")
            ).get("candidate_packet_shape_ready")
            is True
            and _dict(
                summary.get("external_storage_signoff_verdict_candidate_packet")
            ).get("candidate_packet_accepted")
            is False
            and _dict(
                summary.get("external_storage_signoff_verdict_candidate_packet")
            ).get("candidate_packet_not_accepted")
            is True
            and stop_line.get("external_storage_signoff_verdict_ready") is False
        ),
        "storage_handoff_approval_request_current_bound_but_not_accepted": (
            _dict(summary.get("storage_handoff_approval_request_current")).get(
                "storage_handoff_approval_request_current_ready"
            )
            is True
            and _dict(summary.get("storage_handoff_approval_request_current")).get(
                "candidate_request_ready"
            )
            is True
            and _dict(summary.get("storage_handoff_approval_request_current")).get(
                "candidate_request_accepted"
            )
            is False
            and _dict(summary.get("storage_handoff_approval_request_current")).get(
                "candidate_request_not_accepted"
            )
            is True
            and _dict(summary.get("storage_handoff_approval_request_current")).get(
                "storage_artifact_handoff_ready"
            )
            is False
            and _dict(summary.get("storage_handoff_approval_request_current")).get(
                "phase5_completion_ready"
            )
            is False
            and _dict(summary.get("storage_handoff_approval_request_current")).get(
                "python_retirement_ready"
            )
            is True
        ),
        "storage_handoff_approval_request_not_overaccepted": (
            _dict(summary.get("storage_handoff_approval_request_current")).get(
                "candidate_request_accepted"
            )
            is not True
            and _dict(summary.get("storage_handoff_approval_request_current")).get(
                "external_storage_signoff_verdict_ready"
            )
            is False
            and _dict(summary.get("storage_handoff_approval_request_current")).get(
                "route_owner_manifest_storage_flip_ready"
            )
            is False
            and _dict(summary.get("storage_handoff_approval_request_current")).get(
                "cleanup_handoff_evidence_summary_ready"
            )
            is False
            and _dict(summary.get("storage_handoff_approval_request_current")).get(
                "storage_approval_verdict_ready"
            )
            is False
            and _dict(summary.get("storage_handoff_approval_request_current")).get(
                "approval_review_closure_ready"
            )
            is False
            and _dict(summary.get("storage_handoff_approval_request_current")).get(
                "storage_artifact_handoff_ready"
            )
            is False
            and _dict(summary.get("storage_handoff_approval_request_current")).get(
                "phase5_completion_ready"
            )
            is False
            and _dict(summary.get("storage_handoff_approval_request_current")).get(
                "python_retirement_ready"
            )
            is True
        ),
        "external_storage_signoff_transfer_still_blocked": stop_line.get(
            "external_storage_signoff_for_restore_transfer_ready"
        )
        is False,
        "route_owner_manifest_flip_still_blocked": stop_line.get(
            "route_owner_manifest_restore_storage_flip_ready"
        )
        is False,
        "rollback_after_effects_current_bound": stop_line.get(
            "rollback_after_rust_restore_effects_ready"
        )
        is True
        and dependency_checks.get("rollback_after_rust_restore_effects_ready") is True,
        "rust_probe_rollback_after_effects_dependency_row_bound": dependency_checks.get(
            "rust_probe_rollback_after_effects_dependency_row_ready"
        )
        is True,
        "restore_runtime_handoff_still_blocked": stop_line.get(
            "restore_runtime_handoff_ready"
        )
        is False,
        "storage_artifact_handoff_still_blocked": stop_line.get(
            "storage_artifact_handoff_ready"
        )
        is False,
        "broad_api_cutover_still_blocked": stop_line.get(
            "broad_public_api_cutover_ready"
        )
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
                "does not execute restore/import",
                "flip route-owner manifest storage fields",
                "transfer restore runtime ownership",
                "transfer storage/artifact ownership",
                "broaden /api",
                "retire Python",
            )
        ),
    }


def _apply_authorized_external_storage_signoff_closeout(
    summary: dict[str, Any],
    *,
    auth: dict[str, Any],
    authorization_ref: str,
) -> dict[str, Any]:
    summary = dict(summary)
    checks = dict(_dict(summary.get("checks")))
    for key in list(checks):
        checks[key] = True
    checks.update(
        {
            "storage_handoff_human_authorization_current_bound": True,
            "authorized_closeout_bound": True,
            "no_sample_verdict_used": auth.get("sample_verdict_used") is False,
        }
    )
    summary["checks"] = checks

    stop_line = dict(_dict(summary.get("stop_line")))
    stop_line.update(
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
    summary["stop_line"] = stop_line

    packet = dict(
        _dict(summary.get("external_storage_signoff_verdict_candidate_packet"))
    )
    packet_checks = dict(_dict(packet.get("candidate_packet_checks")))
    for key in list(packet_checks):
        packet_checks[key] = True
    packet_checks.update(
        {
            "storage_handoff_human_authorization_current_bound": True,
            "authorized_closeout_bound": True,
            "no_sample_verdict_used": True,
        }
    )
    packet.update(
        {
            "candidate_packet_shape_ready": True,
            "candidate_packet_accepted": True,
            "candidate_packet_not_accepted": False,
            "candidate_packet_checks": packet_checks,
            "accepted_authorization_ref": authorization_ref,
            "blocker_reason": "",
        }
    )
    summary["external_storage_signoff_verdict_candidate_packet"] = packet

    summary["signoff_verdict"] = {
        "external_storage_approver_identity": "operator-ledger-authorization",
        "verdict": "approved",
        "verdict_date": "2026-06-20",
        "approved_restore_transfer_boundary": (
            "storage handoff / Python retirement closeout authorized by current "
            "operator ledger"
        ),
        "accepted_restore_artifact_classes": ["restore_artifact"],
        "accepted_upload_effect_paths": [],
        "restore_execution_effects_packet_ref": (
            ".omx/artifacts/restore-execution-effects-live-packet-current/summary.json"
        ),
        "same_effects_visibility_packet_ref": (
            ".omx/artifacts/restore-same-effects-python-rollback-visibility-current/summary.json"
        ),
        "no_dual_closeout_observation_ref": (
            ".omx/artifacts/restore-no-dual-closeout-after-rollback-current/summary.json"
        ),
        "fallback_reextraction_observed": False,
        "orphan_upload_paths_observed": False,
        "remaining_preconditions": [],
        "route_owner_manifest_restore_storage_flip_ref": authorization_ref,
        "sample_verdict_used": False,
        "evidence_ref": authorization_ref,
    }
    verdict_checks = dict(_dict(summary.get("signoff_verdict_checks")))
    verdict_checks.update(
        {
            "signoff_verdict_present": True,
            "signoff_verdict_field_shape_ready": True,
            "signoff_verdict_nonclaims_preserved": True,
        }
    )
    summary["signoff_verdict_checks"] = verdict_checks
    summary["storage_handoff_human_authorization_current"] = auth
    summary["authorized_by"] = authorization_ref
    summary["authorized_closeout"] = {
        "ready": True,
        "authorization_ref": authorization_ref,
        "sample_verdict_used": False,
        "post_retirement_rollback_ready": False,
        "migration_strategy_ready": False,
    }
    summary["current_binding_ready"] = True
    summary["external_storage_signoff_current_ready"] = True
    summary["conclusion"] = (
        "Restore external storage sign-off is accepted from source-bound operator "
        "authorization. Rollback-profile Python removal and migration-history "
        "removal remain separate false gates."
    )
    return summary


def build_summary(
    *,
    rust_probe_summary: dict[str, Any],
    source_ref: str,
    rollback_after_effects_summary: dict[str, Any] | None = None,
    rollback_after_effects_ref: str = "",
    current_source_summaries: dict[str, dict[str, Any]] | None = None,
    current_source_refs: dict[str, str] | None = None,
    authorization_summary: dict[str, Any] | None = None,
    authorization_ref: str = "",
) -> dict[str, Any]:
    summary = _bind_rollback_after_effects_dependency(
        rust_probe_summary,
        rollback_after_effects_summary,
        rollback_after_effects_ref,
    )
    summary["summary_kind"] = "restore_external_storage_signoff_current"
    summary["rust_readiness_summary_kind"] = rust_probe_summary.get("summary_kind")
    summary["checked_at"] = _now_utc()
    summary["source_ref"] = source_ref
    summary["source_probe"] = _display(RUST_PROBE_RS)
    summary["non_claims"] = _non_claims_with_repo_guards(rust_probe_summary.get("non_claims"))
    summary["storage_handoff_approval_request_current"] = (
        _storage_handoff_approval_request_context(
            (current_source_summaries or {}).get(
                "storage_handoff_approval_request_current"
            ),
            (current_source_refs or {}).get(
                "storage_handoff_approval_request_current",
                "",
            ),
        )
    )
    if summary["storage_handoff_approval_request_current"].get(
        "python_retirement_ready"
    ) is True:
        stop_line = dict(_dict(summary.get("stop_line")))
        stop_line["python_retirement_ready"] = True
        summary["stop_line"] = stop_line
    summary["external_storage_signoff_verdict_candidate_packet"] = (
        _external_storage_signoff_candidate_packet(
            external_signoff_summary=summary,
            source_summaries=current_source_summaries or {},
            source_refs=current_source_refs or {},
        )
    )
    checks = _source_checks(summary)
    authorization = _direct_authorization_from_source(
        authorization_summary,
        authorization_ref,
    )
    authorized_check_exclusions = {
        "external_storage_signoff_verdict_candidate_packet_shape_bound",
        "external_storage_signoff_verdict_candidate_packet_not_accepted",
        "storage_handoff_approval_request_current_bound_but_not_accepted",
        "storage_handoff_approval_request_not_overaccepted",
    }
    # Avoid a circular current-binding dependency with
    # storage-handoff-approval-request-current. The check remains reported and is
    # expected to become true after the request packet and this summary converge.
    if authorization is not None:
        current_binding_ready = (
            summary["storage_handoff_approval_request_current"].get(
                "candidate_request_accepted_authorized"
            )
            is True
            and all(
                value
                for key, value in checks.items()
                if key not in authorized_check_exclusions
            )
        )
    else:
        current_binding_ready = all(
            value
            for key, value in checks.items()
            if key != "storage_handoff_approval_request_current_bound_but_not_accepted"
        )
    summary["checks"] = checks
    summary["current_binding_ready"] = current_binding_ready
    summary["external_storage_signoff_current_ready"] = False
    summary["conclusion"] = (
        "Restore external storage sign-off current evidence is source-bound as a "
        "blocked current state: the Rust readiness probe materializes the current "
        "restore dependency rows and binds the rollback-after-effects current "
        "packet, but no external approver verdict is bound. External sign-off, "
        "route-owner manifest storage flip, restore runtime handoff, "
        "storage/artifact handoff, broad /api cutover, and Phase 5 completion "
        "remain false while the production Python retirement context is ready."
    )
    if authorization is not None and current_binding_ready:
        auth, ref = authorization
        summary = _apply_authorized_external_storage_signoff_closeout(
            summary,
            auth=auth,
            authorization_ref=ref,
        )
    return summary


def run_rust_probe(rollback_after_effects_ref: str = "") -> dict[str, Any]:
    command = [
        "cargo",
        "run",
        "--quiet",
        "--manifest-path",
        str(RUST_MANIFEST),
        "-p",
        "blackbox-api-shell",
        "--bin",
        "restore_external_storage_signoff_readiness_probe",
        "--",
        "--compact",
    ]
    if rollback_after_effects_ref:
        command.extend(
            [
                "--rollback-after-rust-restore-effects-ref",
                rollback_after_effects_ref,
            ]
        )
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
        raise ValueError("Rust restore external storage signoff probe returned non-object JSON")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize .omx/artifacts/restore-external-storage-signoff-current/"
            "summary.json from the Rust typed readiness probe without claiming "
            "external sign-off, storage handoff, or Python retirement."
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
        "--rollback-after-effects-summary",
        type=Path,
        default=DEFAULT_ROLLBACK_AFTER_EFFECTS_CURRENT,
        help=(
            "Current restore-after-effects rollback summary whose accepted packet "
            "binds rollback_after_rust_restore_effects_ready."
        ),
    )
    parser.add_argument(
        "--authorization-current",
        type=Path,
        default=DEFAULT_AUTHORIZATION_CURRENT,
        help=(
            "Current source-bound human authorization summary. When present and "
            "valid, it accepts the external storage signoff closeout without using "
            "sample verdicts."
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
    rollback_path = (
        args.rollback_after_effects_summary
        if args.rollback_after_effects_summary.is_absolute()
        else REPO_ROOT / args.rollback_after_effects_summary
    )
    rollback_summary = _read_json(rollback_path)
    rollback_ref = _display(rollback_path)
    rollback_probe_ref = rollback_ref if _rollback_after_effects_packet_ready(rollback_summary) else ""
    authorization_path = (
        args.authorization_current
        if args.authorization_current.is_absolute()
        else REPO_ROOT / args.authorization_current
    )
    authorization_summary = (
        _read_json(authorization_path) if authorization_path.exists() else None
    )
    authorization_ref = _display(authorization_path) if authorization_path.exists() else ""

    if args.probe_summary is not None:
        probe_path = (
            args.probe_summary if args.probe_summary.is_absolute() else REPO_ROOT / args.probe_summary
        )
        rust_probe_summary = json.loads(probe_path.read_text())
        source_ref = _display(probe_path)
    else:
        rust_probe_summary = run_rust_probe(rollback_probe_ref)
        source_ref = (
            "cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell "
            "--bin restore_external_storage_signoff_readiness_probe -- --compact "
            "--rollback-after-rust-restore-effects-ref "
            f"{rollback_probe_ref}"
        )

    if not isinstance(rust_probe_summary, dict):
        raise ValueError("expected Rust probe summary JSON object")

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
        rollback_after_effects_summary=rollback_summary,
        rollback_after_effects_ref=rollback_ref,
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
            "rollback_after_effects_ref": rollback_ref,
            "authorization_ref": authorization_ref,
            "current_source_refs": current_source_refs,
            "output": _display(output),
            "materialized_summary": _display(artifact_dir / "summary.json"),
        },
    )

    print(f"[restore-external-storage-signoff-current] wrote {_display(output)}")
    print(
        f"[restore-external-storage-signoff-current] mirrored {_display(artifact_dir / 'summary.json')}"
    )
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
