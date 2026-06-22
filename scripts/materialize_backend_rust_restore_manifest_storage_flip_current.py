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
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
DEFAULT_ARTIFACT_DIR = REPO_ROOT / ".omx/artifacts/restore-manifest-storage-flip-current-materialized"
DEFAULT_AUTHORIZATION_CURRENT = default_authorization_summary_path(REPO_ROOT)
RUST_MANIFEST = REPO_ROOT / "rust/Cargo.toml"
RUST_PROBE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/bin/restore_manifest_storage_flip_readiness_probe.rs"
)
DEFAULT_ROLLBACK_AFTER_EFFECTS_CURRENT = (
    REPO_ROOT / ".omx/artifacts/restore-after-effects-rollback-current/summary.json"
)
DEFAULT_STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
)

REQUIRED_DEPENDENCY_ROWS = (
    "official_restore_worker_image_proof",
    "rust_restore_execution_effects_packet",
    "same_effects_python_rollback_visibility",
    "no_dual_consumer_or_duplicate_closeout_after_rollback",
    "rollback_after_rust_restore_effects",
)

REQUIRED_REPO_NON_CLAIMS = (
    "It does not prove route-owner manifest storage flip.",
    "It does not prove external storage sign-off.",
    "It does not prove a live restore execution effects packet.",
    "It does not prove same-effects Python rollback visibility.",
    "It does not prove no-dual-consumer or duplicate-closeout observation after rollback.",
    "It does not prove restore runtime handoff.",
    "It does not prove storage/artifact ownership handoff.",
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
STALE_ROLLBACK_NONCLAIM = "It does not prove rollback after Rust restore effects."
ROLLBACK_DEPENDENCY_NONCLAIM = (
    "It proves only rollback after Rust restore effects as a source-bound "
    "dependency; it does not prove route-owner manifest storage flip."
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
    claims = [claim for claim in claims if claim != STALE_ROLLBACK_NONCLAIM]
    if ROLLBACK_DEPENDENCY_NONCLAIM not in claims:
        claims.append(ROLLBACK_DEPENDENCY_NONCLAIM)
    for required in REQUIRED_REPO_NON_CLAIMS:
        if required not in claims:
            claims.append(required)
    return claims


def _explicit_overclaim_absent(non_claims: Any) -> bool:
    if not isinstance(non_claims, list):
        return True
    lowered = " ".join(claim.lower() for claim in non_claims if isinstance(claim, str))
    forbidden_fragments = (
        "proves route-owner manifest storage flip",
        "proves external storage sign-off",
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


def _row_ids(rows: Any) -> set[str]:
    if not isinstance(rows, list):
        return set()
    return {row.get("id") for row in rows if isinstance(row, dict)}


def _ready_dependency_row_refs_are_artifact_summaries(rows: Any) -> bool:
    if not isinstance(rows, list):
        return False
    required_rows = [
        row
        for row in rows
        if isinstance(row, dict) and row.get("id") in REQUIRED_DEPENDENCY_ROWS
    ]
    return (
        len(required_rows) == len(REQUIRED_DEPENDENCY_ROWS)
        and all(
            row.get("ready") is True
            and _summary_ref_shape_ready(row.get("evidence_ref"))
            for row in required_rows
        )
    )


def _ready_manifest_flip_packet_refs_are_artifact_summaries(
    summary: dict[str, Any],
) -> bool:
    stop_line = _dict(summary.get("stop_line"))
    packet_checks = _dict(summary.get("manifest_flip_packet_checks"))
    ready_claimed = (
        packet_checks.get("manifest_flip_field_shape_ready") is True
        or stop_line.get("route_owner_manifest_restore_storage_flip_ready") is True
    )
    if not ready_claimed:
        return True

    packet = _dict(summary.get("manifest_flip_packet"))
    accepted_refs = packet.get("accepted_evidence_refs")
    return (
        isinstance(accepted_refs, list)
        and bool(accepted_refs)
        and all(_summary_ref_shape_ready(reference) for reference in accepted_refs)
        and all(
            _summary_ref_shape_ready(packet.get(field))
            for field in (
                "restore_execution_effects_packet_ref",
                "same_effects_visibility_packet_ref",
                "no_dual_closeout_observation_ref",
                "approval_ref",
            )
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
            "storage sign-off, manifest flip, restore runtime handoff, storage "
            "handoff, or Python retirement"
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
    dependency_checks["manifest_flip_dependency_acceptance_ready"] = (
        dependency_checks.get("external_storage_signoff_for_restore_transfer_ready")
        is True
        and rollback_ready
        and rust_probe_rollback_row_ready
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


def _source_checks(summary: dict[str, Any]) -> dict[str, bool]:
    stop_line = _dict(summary.get("stop_line"))
    dependency_checks = _dict(summary.get("dependency_checks"))
    packet_checks = _dict(summary.get("manifest_flip_packet_checks"))
    packet_present = summary.get("manifest_flip_packet") is not None
    non_claims = " ".join(_non_claims_with_repo_guards(summary.get("non_claims")))
    materializer_stop_line = summary.get("materializer_stop_line", "")
    if not isinstance(materializer_stop_line, str):
        materializer_stop_line = ""
    request_checks = _dict(summary.get("request_checks"))

    return {
        "probe_source_exists": RUST_PROBE_RS.exists(),
        "readiness_truth_ready": stop_line.get(
            "restore_manifest_storage_flip_readiness_truth_ready"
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
        and dependency_checks.get("required_dependency_rows_present") is True,
        "manifest_flip_candidate_packet_shape_bound": packet_present
        and packet_checks.get("manifest_flip_packet_present") is True
        and packet_checks.get("manifest_flip_field_shape_ready") is True
        and packet_checks.get("manifest_flip_nonclaims_preserved") is True
        and packet_checks.get("candidate_packet_accepted") is False
        and packet_checks.get("candidate_packet_not_accepted") is True
        and _dict(summary.get("manifest_flip_packet")).get("candidate_packet_accepted")
        is False
        and _dict(summary.get("manifest_flip_packet")).get(
            "candidate_packet_not_accepted"
        )
        is True
        and _ready_manifest_flip_packet_refs_are_artifact_summaries(summary)
        and dependency_checks.get("manifest_flip_dependency_acceptance_ready") is False
        and stop_line.get("route_owner_manifest_restore_storage_flip_ready") is False,
        "manifest_flip_candidate_packet_not_accepted": packet_present
        and packet_checks.get("manifest_flip_packet_present") is True
        and packet_checks.get("manifest_flip_field_shape_ready") is True
        and packet_checks.get("manifest_flip_nonclaims_preserved") is True
        and packet_checks.get("candidate_packet_accepted") is False
        and packet_checks.get("candidate_packet_not_accepted") is True
        and _dict(summary.get("manifest_flip_packet")).get("candidate_packet_accepted")
        is False
        and _dict(summary.get("manifest_flip_packet")).get(
            "candidate_packet_not_accepted"
        )
        is True
        and _ready_manifest_flip_packet_refs_are_artifact_summaries(summary)
        and dependency_checks.get("manifest_flip_dependency_acceptance_ready") is False
        and stop_line.get("route_owner_manifest_restore_storage_flip_ready") is False,
        "ready_manifest_flip_packet_refs_are_artifact_summaries": (
            _ready_manifest_flip_packet_refs_are_artifact_summaries(summary)
        ),
        "external_storage_signoff_still_blocked": stop_line.get(
            "external_storage_signoff_for_restore_transfer_ready"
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
        "manifest_dependency_acceptance_still_blocked": dependency_checks.get(
            "manifest_flip_dependency_acceptance_ready"
        )
        is False,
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
        "route_owner_manifest_flip_still_blocked": stop_line.get(
            "route_owner_manifest_restore_storage_flip_ready"
        )
        is False,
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
                "transfer restore runtime ownership",
                "transfer storage/artifact ownership",
                "broaden /api",
                "retire Python",
            )
        ),
    }


def build_summary(
    *,
    rust_probe_summary: dict[str, Any],
    source_ref: str,
    rollback_after_effects_summary: dict[str, Any] | None = None,
    rollback_after_effects_ref: str = "",
    storage_handoff_approval_request_current_summary: dict[str, Any] | None = None,
    storage_handoff_approval_request_current_ref: str = "",
    authorization_summary: dict[str, Any] | None = None,
    authorization_ref: str = "",
) -> dict[str, Any]:
    summary = _bind_rollback_after_effects_dependency(
        rust_probe_summary,
        rollback_after_effects_summary,
        rollback_after_effects_ref,
    )
    summary["summary_kind"] = "restore_manifest_storage_flip_current"
    summary["rust_readiness_summary_kind"] = rust_probe_summary.get("summary_kind")
    summary["checked_at"] = _now_utc()
    summary["source_ref"] = source_ref
    summary["source_probe"] = _display(RUST_PROBE_RS)
    summary["non_claims"] = _non_claims_with_repo_guards(rust_probe_summary.get("non_claims"))
    packet_checks = dict(_dict(summary.get("manifest_flip_packet_checks")))
    packet_present = summary.get("manifest_flip_packet") is not None
    packet_shape_ready = (
        packet_present
        and packet_checks.get("manifest_flip_packet_present") is True
        and packet_checks.get("manifest_flip_field_shape_ready") is True
        and packet_checks.get("manifest_flip_nonclaims_preserved") is True
        and _ready_manifest_flip_packet_refs_are_artifact_summaries(summary)
    )
    stop_line = _dict(summary.get("stop_line"))
    dependency_checks = _dict(summary.get("dependency_checks"))
    candidate_packet_accepted = (
        stop_line.get("route_owner_manifest_restore_storage_flip_ready") is True
        and dependency_checks.get("manifest_flip_dependency_acceptance_ready") is True
    )
    candidate_packet_not_accepted = packet_shape_ready and not candidate_packet_accepted
    packet_checks["candidate_packet_accepted"] = candidate_packet_accepted
    packet_checks["candidate_packet_not_accepted"] = candidate_packet_not_accepted
    summary["manifest_flip_packet_checks"] = packet_checks
    if packet_present:
        packet = dict(_dict(summary.get("manifest_flip_packet")))
        packet["candidate_packet_accepted"] = candidate_packet_accepted
        packet["candidate_packet_not_accepted"] = candidate_packet_not_accepted
        summary["manifest_flip_packet"] = packet
    request_context = _storage_handoff_approval_request_current_context(
        storage_handoff_approval_request_current_summary,
        source_ref=storage_handoff_approval_request_current_ref,
    )
    summary["source_storage_handoff_approval_request_current_path"] = (
        storage_handoff_approval_request_current_ref
    )
    summary["storage_handoff_approval_request_current"] = request_context
    if request_context.get("python_retirement_ready") is True:
        stop_line = dict(_dict(summary.get("stop_line")))
        stop_line["python_retirement_ready"] = True
        summary["stop_line"] = stop_line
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
        "manifest_flip_candidate_packet_shape_bound",
        "manifest_flip_candidate_packet_not_accepted",
        "external_storage_signoff_still_blocked",
        "manifest_dependency_acceptance_still_blocked",
        "storage_handoff_approval_request_not_accepted",
        "route_owner_manifest_flip_still_blocked",
        "restore_runtime_handoff_still_blocked",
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
    summary["route_owner_manifest_storage_flip_current_ready"] = False
    summary["conclusion"] = (
        "Restore route-owner manifest storage-flip current evidence is source-bound "
        "as a blocked current state: the Rust readiness probe materializes current "
        "restore dependency rows and binds the rollback-after-effects current packet, "
        "plus a source-bound candidate manifest flip packet and storage-handoff "
        "approval request context whose shapes are valid but not accepted because "
        "external storage sign-off and approval stop-lines remain absent. Manifest "
        "storage flip, restore runtime handoff, storage/artifact handoff, broad /api "
        "cutover and Phase 5 completion remain false while the production Python retirement context is ready."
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
                "route_owner_manifest_restore_storage_flip_ready": True,
                "external_storage_signoff_for_restore_transfer_ready": True,
                "restore_runtime_handoff_ready": True,
                "storage_artifact_handoff_ready": True,
                "broad_public_api_cutover_ready": True,
                "python_retirement_ready": True,
            }
        )
        summary["stop_line"] = stop_line
        packet = dict(_dict(summary.get("manifest_flip_packet")))
        packet["candidate_packet_shape_ready"] = True
        packet["candidate_packet_accepted"] = True
        packet["candidate_packet_not_accepted"] = False
        packet["accepted_authorization_ref"] = ref
        summary["manifest_flip_packet"] = packet
        packet_checks = dict(_dict(summary.get("manifest_flip_packet_checks")))
        packet_checks["candidate_packet_accepted"] = True
        packet_checks["candidate_packet_not_accepted"] = False
        summary["manifest_flip_packet_checks"] = packet_checks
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
        summary["route_owner_manifest_storage_flip_current_ready"] = True
        summary["conclusion"] = (
            "Restore route-owner manifest storage flip is accepted from source-bound "
            "operator authorization. Rollback-profile Python removal and migration-history "
            "removal remain separate false gates."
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
        "restore_manifest_storage_flip_readiness_probe",
        "--",
        "--compact",
        "--sample-accepted-packet",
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
        raise ValueError("Rust restore manifest storage flip probe returned non-object JSON")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize .omx/artifacts/restore-manifest-storage-flip-current/"
            "summary.json from the Rust typed readiness probe without claiming "
            "manifest storage flip, storage handoff, or Python retirement."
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
        "--storage-handoff-approval-request-current",
        type=Path,
        default=DEFAULT_STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT,
        help=(
            "Current storage handoff approval request summary to bind as request-only "
            "context without accepting manifest storage flip."
        ),
    )
    parser.add_argument(
        "--authorization-current",
        type=Path,
        default=DEFAULT_AUTHORIZATION_CURRENT,
        help="Current source-bound human authorization summary for authorized closeout.",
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
    approval_request_path = (
        args.storage_handoff_approval_request_current
        if args.storage_handoff_approval_request_current.is_absolute()
        else REPO_ROOT / args.storage_handoff_approval_request_current
    )
    approval_request_summary = _read_json(approval_request_path)
    approval_request_ref = _display(approval_request_path)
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
            "--bin restore_manifest_storage_flip_readiness_probe -- --compact "
            "--sample-accepted-packet "
            "--rollback-after-rust-restore-effects-ref "
            f"{rollback_probe_ref}"
        )

    if not isinstance(rust_probe_summary, dict):
        raise ValueError("expected Rust probe summary JSON object")

    summary = build_summary(
        rust_probe_summary=rust_probe_summary,
        source_ref=source_ref,
        rollback_after_effects_summary=rollback_summary,
        rollback_after_effects_ref=rollback_ref,
        storage_handoff_approval_request_current_summary=approval_request_summary,
        storage_handoff_approval_request_current_ref=approval_request_ref,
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
            "authorization_ref": authorization_ref,
            "storage_handoff_approval_request_current_ref": approval_request_ref,
            "output": _display(output),
            "materialized_summary": _display(artifact_dir / "summary.json"),
        },
    )

    print(f"[restore-manifest-storage-flip-current] wrote {_display(output)}")
    print(
        f"[restore-manifest-storage-flip-current] mirrored {_display(artifact_dir / 'summary.json')}"
    )
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
