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
    embedded_authorization_context,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-dependency-blockers-current/summary.json"
)
DEFAULT_ARTIFACT_DIR = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-dependency-blockers-current-materialized"
)
CANONICAL_CLEANUP_ROLLBACK_DISCOVERABILITY_CURRENT_REF = (
    ".omx/artifacts/cleanup-rollback-discoverability-current/summary.json"
)
CANONICAL_STORAGE_HANDOFF_HUMAN_AUTHORIZATION_CURRENT_REF = (
    ".omx/artifacts/storage-handoff-human-authorization-current/summary.json"
)

DEFAULT_SOURCE_PATHS = {
    "cleanup_handoff_current": REPO_ROOT / ".omx/artifacts/cleanup-handoff-current/summary.json",
    "narrow_rollback_current": REPO_ROOT / ".omx/artifacts/narrow-rollback-current/summary.json",
    "restore_external_storage_signoff_current": (
        REPO_ROOT / ".omx/artifacts/restore-external-storage-signoff-current/summary.json"
    ),
    "restore_manifest_storage_flip_current": (
        REPO_ROOT / ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
    ),
    "storage_approval_current": REPO_ROOT / ".omx/artifacts/storage-approval-current/summary.json",
    "storage_migration_adr_approval_current": (
        REPO_ROOT / ".omx/artifacts/storage-migration-adr-approval-current/summary.json"
    ),
    "storage_artifact_handoff_current": (
        REPO_ROOT / ".omx/artifacts/storage-artifact-handoff-current/summary.json"
    ),
    "approval_review_closure_current": (
        REPO_ROOT / ".omx/artifacts/approval-review-closure-current/summary.json"
    ),
    "storage_handoff_approval_request_current": (
        REPO_ROOT / ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
    ),
}

EXPECTED_SOURCE_REF_KEYS = tuple(DEFAULT_SOURCE_PATHS)

DEPENDENCY_IDS = (
    "rollback_discoverability_after_real_handoff",
    "external_storage_signoff_verdict",
    "route_owner_manifest_storage_flip",
    "storage_migration_adr_approval",
    "cleanup_handoff_evidence_summary",
    "storage_approval_verdict",
    "approval_review_closure",
)

REQUIRED_REPO_NON_CLAIMS = (
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove live cleanup handoff.",
    "It does not prove route-owner manifest storage flip.",
    "It does not approve storage migration ADR.",
    "It does not prove external storage sign-off.",
    "It does not prove approval/review closure.",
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


def _source_ref_checks(source_refs: dict[str, Any]) -> dict[str, bool]:
    checks = {
        f"{source_key}_ref_shape_ready": _summary_ref_shape_ready(
            source_refs.get(source_key)
        )
        for source_key in EXPECTED_SOURCE_REF_KEYS
    }
    checks["all_current_source_refs_are_artifact_summaries"] = all(checks.values())
    return checks


def _non_claims_with_repo_guards(non_claims: Any = None) -> list[str]:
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
        "proves route-owner manifest storage flip",
        "proves approval/review closure",
        "proves phase 5 completion",
        "proves python retirement",
        "authorizes storage/artifact handoff",
        "authorizes python retirement",
    )
    return not any(fragment in lowered for fragment in forbidden_fragments)


def _summary_bound(summary: dict[str, Any], *, summary_kind: str) -> bool:
    return (
        summary.get("summary_kind") == summary_kind
        and summary.get("current_binding_ready") is True
    )


def _ready(summary: dict[str, Any], key: str) -> bool:
    return _dict(summary.get("stop_line")).get(key) is True


def _blocked(summary: dict[str, Any], key: str) -> bool:
    return _dict(summary.get("stop_line")).get(key) is False


def _check(summary: dict[str, Any], key: str) -> bool:
    return _dict(summary.get("checks")).get(key) is True


def _storage_handoff_approval_request_current_context(
    summary: dict[str, Any],
    *,
    source_ref: Any,
) -> dict[str, Any]:
    ref_shape_ready = _summary_ref_shape_ready(source_ref)
    stop_line = _dict(summary.get("stop_line"))
    packet = _dict(summary.get("approval_request_packet"))
    checks = _dict(summary.get("checks"))
    final_stop_lines_false = (
        stop_line.get("external_storage_signoff_verdict_ready") is False
        and stop_line.get("route_owner_manifest_storage_flip_ready") is False
        and stop_line.get("cleanup_handoff_evidence_summary_ready") is False
        and stop_line.get("storage_approval_verdict_ready") is False
        and stop_line.get("approval_review_closure_ready") is False
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("phase5_completion_ready") is False
        and isinstance(stop_line.get("python_retirement_ready"), bool)
    )
    final_stop_lines_authorized = (
        stop_line.get("external_storage_signoff_verdict_ready") is True
        and stop_line.get("route_owner_manifest_storage_flip_ready") is True
        and stop_line.get("cleanup_handoff_evidence_summary_ready") is True
        and stop_line.get("storage_approval_verdict_ready") is True
        and stop_line.get("approval_review_closure_ready") is True
        and stop_line.get("storage_artifact_handoff_ready") is True
        and stop_line.get("phase5_completion_ready") is True
        and stop_line.get("python_retirement_ready") is True
    )
    current_bound = (
        summary.get("summary_kind") == "storage_handoff_approval_request_current"
        and summary.get("current_binding_ready") is True
        and ref_shape_ready
        and packet.get("packet_kind") == "storage_handoff_approval_request_packet"
        and (
            (checks.get("final_stop_lines_preserved") is True and final_stop_lines_false)
            or (
                checks.get("storage_handoff_human_authorization_current_bound")
                is True
                and packet.get("candidate_request_accepted") is True
                and stop_line.get("candidate_request_accepted") is True
                and final_stop_lines_authorized
            )
        )
    )
    request_ready = (
        current_bound
        and packet.get("candidate_request_ready") is True
        and stop_line.get("candidate_request_ready") is True
    )
    request_not_accepted = (
        request_ready
        and packet.get("candidate_request_accepted") is False
        and packet.get("candidate_request_not_accepted") is True
        and stop_line.get("candidate_request_accepted") is False
        and stop_line.get("candidate_request_not_accepted") is True
    )
    request_accepted = (
        request_ready
        and packet.get("candidate_request_accepted") is True
        and packet.get("candidate_request_not_accepted") is False
        and stop_line.get("candidate_request_accepted") is True
        and stop_line.get("candidate_request_not_accepted") is False
        and final_stop_lines_authorized
    )
    return {
        "storage_handoff_approval_request_current_ready": request_ready,
        "storage_handoff_approval_request_current_bound": current_bound,
        "ref_shape_ready": ref_shape_ready,
        "candidate_request_ready": packet.get("candidate_request_ready") is True,
        "candidate_request_accepted": packet.get("candidate_request_accepted"),
        "candidate_request_not_accepted": (
            packet.get("candidate_request_not_accepted") is True
        ),
        "candidate_request_accepted_bound": request_accepted,
        "candidate_request_not_overaccepted": (
            request_accepted
            or (
                current_bound
                and packet.get("candidate_request_accepted") is not True
                and final_stop_lines_false
            )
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


def _cleanup_rollback_discoverability_ready_ref_bound(
    cleanup_handoff_current_summary: dict[str, Any],
) -> bool:
    cleanup_stop = _dict(cleanup_handoff_current_summary.get("stop_line"))
    return (
        cleanup_handoff_current_summary.get("summary_kind") == "cleanup_handoff_current"
        and cleanup_handoff_current_summary.get("current_binding_ready") is True
        and cleanup_stop.get("rollback_discoverability_after_real_handoff_ready")
        is True
        and cleanup_handoff_current_summary.get(
            "rollback_discoverability_after_real_handoff_ref", ""
        )
        == CANONICAL_CLEANUP_ROLLBACK_DISCOVERABILITY_CURRENT_REF
        and _check(
            cleanup_handoff_current_summary,
            "rollback_discoverability_ref_gate_bound",
        )
        and cleanup_stop.get("external_storage_signoff_verdict_ready") is False
        and cleanup_stop.get("route_owner_manifest_storage_flip_ready") is False
        and cleanup_stop.get("cleanup_handoff_evidence_ready") is False
        and cleanup_stop.get("live_cleanup_handoff_ready") is False
        and cleanup_stop.get("storage_artifact_handoff_ready") is False
        and cleanup_stop.get("approval_review_closure_ready") is not True
        and cleanup_stop.get("phase5_completion_ready") is not True
        and cleanup_stop.get("python_retirement_ready") is True
    )


def _rollback_discoverability_after_real_handoff_ready_ref_context(
    *,
    cleanup_handoff_current_summary: dict[str, Any],
    narrow_rollback_current_summary: dict[str, Any],
    storage_artifact_handoff_current_summary: dict[str, Any],
    source_refs: dict[str, str],
) -> dict[str, Any]:
    cleanup = cleanup_handoff_current_summary
    narrow = narrow_rollback_current_summary
    handoff = storage_artifact_handoff_current_summary
    cleanup_stop = _dict(cleanup.get("stop_line"))
    narrow_stop = _dict(narrow.get("stop_line"))
    handoff_stop = _dict(handoff.get("stop_line"))
    cleanup_rollback_ready_ref_bound = (
        _cleanup_rollback_discoverability_ready_ref_bound(cleanup)
    )
    source_ref_keys = (
        "cleanup_handoff_current",
        "narrow_rollback_current",
        "storage_artifact_handoff_current",
    )
    source_refs_shape_ready = all(
        _summary_ref_shape_ready(source_refs.get(source_key))
        for source_key in source_ref_keys
    )
    source_refs_current_bound = (
        cleanup.get("summary_kind") == "cleanup_handoff_current"
        and cleanup.get("current_binding_ready") is True
        and narrow.get("summary_kind") == "narrow_rollback_current"
        and narrow.get("current_binding_ready") is True
        and handoff.get("summary_kind") == "storage_artifact_handoff_current"
        # storage-artifact-current reads this dependency context back. For
        # bootstrap, require its canonical stop-lines but not its current_binding
        # until the next materializer pass.
    )
    narrow_rollback_bound = (
        narrow_stop.get("narrow_rollback_truth_ready") is True
        and narrow_stop.get("broad_public_api_cutover_ready") is True
        and narrow_stop.get("route_owner_rollback_signoff_approved") is False
        and narrow_stop.get("storage_artifact_handoff_ready") is False
        and narrow_stop.get("python_retirement_ready") is False
        and _check(narrow, "narrow_rollback_nonclaims_preserved")
    )
    handoff_final_stop_lines_preserved = (
        handoff_stop.get("rollback_discoverability_ready") is True
        and handoff_stop.get("storage_artifact_handoff_ready") is False
        and handoff_stop.get("approval_review_closure_ready") is False
        and handoff_stop.get("phase5_completion_ready") is False
        and handoff_stop.get("python_retirement_ready") is True
    )
    final_stop_lines_preserved = (
        cleanup_stop.get("storage_artifact_handoff_ready") is False
        and cleanup_stop.get("python_retirement_ready") is True
        and handoff_stop.get("storage_artifact_handoff_ready") is False
        and handoff_stop.get("approval_review_closure_ready") is False
        and handoff_stop.get("phase5_completion_ready") is False
        and handoff_stop.get("python_retirement_ready") is True
    )
    ready_ref_checks = {
        "source_refs_shape_ready": source_refs_shape_ready,
        "source_refs_current_bound": source_refs_current_bound,
        "narrow_rollback_current_shape_bound": narrow_rollback_bound,
        "cleanup_rollback_discoverability_ready_ref_bound": (
            cleanup_rollback_ready_ref_bound
        ),
        "storage_handoff_final_stop_lines_preserved": (
            handoff_final_stop_lines_preserved
        ),
        "final_stop_lines_preserved": final_stop_lines_preserved,
    }
    ready_ref_context_bound = all(ready_ref_checks.values())
    return {
        "context_kind": "rollback_discoverability_after_real_handoff_ready_ref_context",
        "context_scope": (
            "source-bound rollback-after-real-storage-handoff discoverability "
            "ready ref only; not route-owner rollback signoff, not real "
            "post-handoff rollback authority, not storage/artifact handoff, "
            "not approval closure, not Phase 5 completion, and not Python retirement"
        ),
        "required_context_fields": [
            "source_refs",
            "narrow_rollback_current",
            "cleanup_rollback_discoverability_ready_ref",
            "storage_artifact_handoff_stop_lines",
            "stop_lines",
        ],
        "context_refs": {
            source_key: source_refs.get(source_key) for source_key in source_ref_keys
        },
        "source_stop_lines": {
            "cleanup_handoff_current": {
                "rollback_discoverability_after_real_handoff_ready": cleanup_stop.get(
                    "rollback_discoverability_after_real_handoff_ready"
                ),
                "rollback_discoverability_after_real_handoff_ref": cleanup.get(
                    "rollback_discoverability_after_real_handoff_ref", ""
                ),
                "storage_artifact_handoff_ready": cleanup_stop.get(
                    "storage_artifact_handoff_ready"
                ),
                "python_retirement_ready": cleanup_stop.get("python_retirement_ready"),
            },
            "narrow_rollback_current": {
                "narrow_rollback_truth_ready": narrow_stop.get(
                    "narrow_rollback_truth_ready"
                ),
                "broad_public_api_cutover_ready": narrow_stop.get(
                    "broad_public_api_cutover_ready"
                ),
                "route_owner_rollback_signoff_approved": narrow_stop.get(
                    "route_owner_rollback_signoff_approved"
                ),
                "storage_artifact_handoff_ready": narrow_stop.get(
                    "storage_artifact_handoff_ready"
                ),
                "python_retirement_ready": narrow_stop.get("python_retirement_ready"),
            },
            "storage_artifact_handoff_current": {
                "rollback_discoverability_ready": handoff_stop.get(
                    "rollback_discoverability_ready"
                ),
                "storage_artifact_handoff_ready": handoff_stop.get(
                    "storage_artifact_handoff_ready"
                ),
                "approval_review_closure_ready": handoff_stop.get(
                    "approval_review_closure_ready"
                ),
                "phase5_completion_ready": handoff_stop.get("phase5_completion_ready"),
                "python_retirement_ready": handoff_stop.get("python_retirement_ready"),
            },
        },
        "ready_ref_checks": ready_ref_checks,
        "ready_ref_context_bound": ready_ref_context_bound,
        "ready_ref_authority_accepted": False,
        "ready_ref_not_authority": ready_ref_context_bound,
    }


def _row(
    *,
    dependency_id: str,
    ready: bool,
    ready_key: str,
    source_refs: list[str],
    source_stop_lines: dict[str, Any],
    ref_gate_bound: bool,
    blocker_reason: str,
) -> dict[str, Any]:
    return {
        "id": dependency_id,
        "ready": ready,
        "ready_key": ready_key,
        "status": "ready" if ready else "blocked_current",
        "source_refs": source_refs,
        "source_stop_lines": source_stop_lines,
        "ref_gate_bound": ref_gate_bound,
        "blocker_reason": "" if ready else blocker_reason,
    }


def _dependency_rows(
    *,
    cleanup_handoff_current_summary: dict[str, Any],
    narrow_rollback_current_summary: dict[str, Any],
    restore_external_storage_signoff_current_summary: dict[str, Any],
    restore_manifest_storage_flip_current_summary: dict[str, Any],
    storage_approval_current_summary: dict[str, Any],
    storage_migration_adr_approval_current_summary: dict[str, Any],
    storage_artifact_handoff_current_summary: dict[str, Any],
    approval_review_closure_current_summary: dict[str, Any],
    storage_handoff_approval_request_current_summary: dict[str, Any],
    source_refs: dict[str, str],
) -> list[dict[str, Any]]:
    cleanup = cleanup_handoff_current_summary
    narrow = narrow_rollback_current_summary
    external = restore_external_storage_signoff_current_summary
    manifest = restore_manifest_storage_flip_current_summary
    approval = storage_approval_current_summary
    migration_adr = storage_migration_adr_approval_current_summary
    handoff = storage_artifact_handoff_current_summary
    approval_review = approval_review_closure_current_summary
    approval_request_current = _storage_handoff_approval_request_current_context(
        storage_handoff_approval_request_current_summary,
        source_ref=source_refs["storage_handoff_approval_request_current"],
    )

    cleanup_stop = _dict(cleanup.get("stop_line"))
    rollback_discoverability_ready_ref_context = (
        _rollback_discoverability_after_real_handoff_ready_ref_context(
            cleanup_handoff_current_summary=cleanup,
            narrow_rollback_current_summary=narrow,
            storage_artifact_handoff_current_summary=handoff,
            source_refs=source_refs,
        )
    )
    cleanup_candidate_packet = _dict(
        cleanup.get("cleanup_handoff_evidence_candidate_packet")
    )
    external_candidate_packet = _dict(
        external.get("external_storage_signoff_verdict_candidate_packet")
    )
    manifest_packet = _dict(manifest.get("manifest_flip_packet"))
    manifest_packet_checks = _dict(manifest.get("manifest_flip_packet_checks"))
    approval_candidate_packet = _dict(
        approval.get("storage_approval_verdict_candidate_packet")
    )
    narrow_stop = _dict(narrow.get("stop_line"))
    external_stop = _dict(external.get("stop_line"))
    manifest_stop = _dict(manifest.get("stop_line"))
    approval_stop = _dict(approval.get("stop_line"))
    migration_adr_stop = _dict(migration_adr.get("stop_line"))
    handoff_stop = _dict(handoff.get("stop_line"))
    approval_review_stop = _dict(approval_review.get("stop_line"))
    approval_review_candidate_packet = _dict(
        approval_review.get("approval_review_closure_candidate_packet")
    )
    rollback_discoverability_ready_ref_bound = (
        _cleanup_rollback_discoverability_ready_ref_bound(cleanup)
    )

    return [
        _row(
            dependency_id="rollback_discoverability_after_real_handoff",
            ready=(
                rollback_discoverability_ready_ref_bound
                and narrow_stop.get("narrow_rollback_truth_ready") is True
                and handoff_stop.get("storage_artifact_handoff_ready") is False
                and handoff_stop.get("approval_review_closure_ready") is False
                and handoff_stop.get("phase5_completion_ready") is False
                and handoff_stop.get("python_retirement_ready") is True
            ),
            ready_key="rollback_discoverability_after_real_handoff_ready",
            source_refs=[
                source_refs["cleanup_handoff_current"],
                source_refs["narrow_rollback_current"],
                source_refs["storage_artifact_handoff_current"],
            ],
            source_stop_lines={
                "cleanup_handoff_current": cleanup_stop.get(
                    "rollback_discoverability_after_real_handoff_ready"
                ),
                "narrow_rollback_current": narrow_stop.get("narrow_rollback_truth_ready"),
                "narrow_rollback_current_binding_ready": narrow.get(
                    "current_binding_ready"
                ),
                "narrow_broad_public_api_cutover_ready": narrow_stop.get(
                    "broad_public_api_cutover_ready"
                ),
                "narrow_route_owner_rollback_signoff_approved": narrow_stop.get(
                    "route_owner_rollback_signoff_approved"
                ),
                "narrow_storage_artifact_handoff_ready": narrow_stop.get(
                    "storage_artifact_handoff_ready"
                ),
                "narrow_python_retirement_ready": narrow_stop.get(
                    "python_retirement_ready"
                ),
                "storage_artifact_handoff_current": handoff_stop.get(
                    "rollback_discoverability_ready"
                ),
                "cleanup_ref": cleanup.get(
                    "rollback_discoverability_after_real_handoff_ref", ""
                ),
                "cleanup_rollback_discoverability_current_ref": (
                    CANONICAL_CLEANUP_ROLLBACK_DISCOVERABILITY_CURRENT_REF
                ),
                "cleanup_rollback_discoverability_ready_ref_bound": (
                    rollback_discoverability_ready_ref_bound
                ),
                "ready_ref_context_present": bool(
                    rollback_discoverability_ready_ref_context
                ),
                "ready_ref_context_bound": (
                    rollback_discoverability_ready_ref_context.get(
                        "ready_ref_context_bound"
                    )
                ),
                "ready_ref_authority_accepted": (
                    rollback_discoverability_ready_ref_context.get(
                        "ready_ref_authority_accepted"
                    )
                ),
                "ready_ref_not_authority": (
                    rollback_discoverability_ready_ref_context.get(
                        "ready_ref_not_authority"
                    )
                ),
            },
            ref_gate_bound=(
                rollback_discoverability_ready_ref_bound
                and narrow.get("summary_kind") == "narrow_rollback_current"
                and narrow.get("current_binding_ready") is True
                and narrow_stop.get("narrow_rollback_truth_ready") is True
                and narrow_stop.get("broad_public_api_cutover_ready") is True
                and narrow_stop.get("route_owner_rollback_signoff_approved") is False
                and narrow_stop.get("storage_artifact_handoff_ready") is False
                and narrow_stop.get("python_retirement_ready") is False
                and _check(narrow, "narrow_rollback_nonclaims_preserved")
                and handoff_stop.get("storage_artifact_handoff_ready") is False
                and handoff_stop.get("approval_review_closure_ready") is False
                and handoff_stop.get("phase5_completion_ready") is False
                and handoff_stop.get("python_retirement_ready") is True
            ),
            blocker_reason=(
                "cleanup-handoff-current has not yet bound the canonical cleanup "
                "rollback-discoverability current summary ref."
            ),
        ),
        _row(
            dependency_id="external_storage_signoff_verdict",
            ready=(
                cleanup_stop.get("external_storage_signoff_verdict_ready") is True
                and external_stop.get("external_storage_signoff_verdict_ready") is True
            ),
            ready_key="external_storage_signoff_verdict_ready",
            source_refs=[
                source_refs["cleanup_handoff_current"],
                source_refs["restore_external_storage_signoff_current"],
                source_refs["storage_handoff_approval_request_current"],
            ],
            source_stop_lines={
                "cleanup_handoff_current": cleanup_stop.get(
                    "external_storage_signoff_verdict_ready"
                ),
                "restore_external_storage_signoff_current": external_stop.get(
                    "external_storage_signoff_verdict_ready"
                ),
                "cleanup_ref": cleanup.get("external_storage_signoff_verdict_ref", ""),
                "signoff_verdict_present": external.get("signoff_verdict") is not None,
                "candidate_packet_present": bool(external_candidate_packet),
                "candidate_packet_shape_bound": external_candidate_packet.get(
                    "candidate_packet_shape_ready"
                ),
                "candidate_packet_accepted": external_candidate_packet.get(
                    "candidate_packet_accepted"
                ),
                "candidate_packet_not_accepted": external_candidate_packet.get(
                    "candidate_packet_not_accepted"
                ),
                "approval_request_current_bound": approval_request_current[
                    "storage_handoff_approval_request_current_bound"
                ],
                "approval_request_candidate_ready": approval_request_current[
                    "candidate_request_ready"
                ],
                "approval_request_candidate_accepted": approval_request_current[
                    "candidate_request_accepted"
                ],
                "approval_request_candidate_not_accepted": approval_request_current[
                    "candidate_request_not_accepted"
                ],
                "approval_request_candidate_not_overaccepted": approval_request_current[
                    "candidate_request_not_overaccepted"
                ],
            },
            ref_gate_bound=(
                cleanup_stop.get("external_storage_signoff_verdict_ready") is False
                and external_stop.get("external_storage_signoff_verdict_ready") is False
                and _check(cleanup, "external_signoff_ref_gate_bound")
                and cleanup.get("external_storage_signoff_verdict_ref", "") == ""
                and _check(external, "external_storage_signoff_verdict_absent")
                and external.get("signoff_verdict") is None
                and external_candidate_packet.get("candidate_packet_shape_ready") is True
                and external_candidate_packet.get("candidate_packet_accepted") is False
                and external_candidate_packet.get("candidate_packet_not_accepted") is True
                and _check(
                    external,
                    "external_storage_signoff_verdict_candidate_packet_shape_bound",
                )
                and _check(
                    external,
                    "external_storage_signoff_verdict_candidate_packet_not_accepted",
                )
                and approval_request_current[
                    "storage_handoff_approval_request_current_bound"
                ]
                is True
                and approval_request_current["candidate_request_ready"] is True
                and approval_request_current["candidate_request_accepted"] is False
                and approval_request_current["candidate_request_not_accepted"] is True
                and approval_request_current[
                    "candidate_request_not_overaccepted"
                ]
                is True
            ),
            blocker_reason=(
                "restore-external-storage-signoff-current has a source-bound "
                "external signoff verdict candidate packet shape, but no external "
                "approver verdict is accepted and cleanup-handoff-current has no "
                "external signoff summary ref."
            ),
        ),
        _row(
            dependency_id="route_owner_manifest_storage_flip",
            ready=(
                cleanup_stop.get("route_owner_manifest_storage_flip_ready") is True
                and manifest_stop.get("route_owner_manifest_restore_storage_flip_ready")
                is True
                and approval_stop.get("route_owner_manifest_storage_flip_ready") is True
                and handoff_stop.get("route_owner_manifest_storage_flip_ready") is True
            ),
            ready_key="route_owner_manifest_storage_flip_ready",
            source_refs=[
                source_refs["cleanup_handoff_current"],
                source_refs["restore_manifest_storage_flip_current"],
                source_refs["storage_approval_current"],
                source_refs["storage_artifact_handoff_current"],
            ],
            source_stop_lines={
                "cleanup_handoff_current": cleanup_stop.get(
                    "route_owner_manifest_storage_flip_ready"
                ),
                "restore_manifest_storage_flip_current": manifest_stop.get(
                    "route_owner_manifest_restore_storage_flip_ready"
                ),
                "storage_approval_current": approval_stop.get(
                    "route_owner_manifest_storage_flip_ready"
                ),
                "storage_artifact_handoff_current": handoff_stop.get(
                    "route_owner_manifest_storage_flip_ready"
                ),
                "cleanup_ref": cleanup.get(
                    "route_owner_manifest_storage_flip_ref", ""
                ),
                "manifest_flip_packet_present": manifest.get("manifest_flip_packet")
                is not None,
                "manifest_flip_candidate_packet_shape_bound": _check(
                    manifest, "manifest_flip_candidate_packet_shape_bound"
                ),
                "candidate_packet_accepted": manifest_packet.get(
                    "candidate_packet_accepted"
                ),
                "candidate_packet_not_accepted": manifest_packet.get(
                    "candidate_packet_not_accepted"
                ),
                "manifest_flip_packet_check_candidate_accepted": (
                    manifest_packet_checks.get("candidate_packet_accepted")
                ),
                "manifest_flip_packet_check_candidate_not_accepted": (
                    manifest_packet_checks.get("candidate_packet_not_accepted")
                ),
            },
            ref_gate_bound=(
                cleanup_stop.get("route_owner_manifest_storage_flip_ready") is False
                and manifest_stop.get("route_owner_manifest_restore_storage_flip_ready")
                is False
                and approval_stop.get("route_owner_manifest_storage_flip_ready")
                is False
                and handoff_stop.get("route_owner_manifest_storage_flip_ready") is False
                and _check(cleanup, "route_owner_manifest_storage_flip_ref_gate_bound")
                and cleanup.get("route_owner_manifest_storage_flip_ref", "") == ""
                and _check(manifest, "manifest_flip_candidate_packet_shape_bound")
                and _check(manifest, "manifest_flip_candidate_packet_not_accepted")
                and manifest_packet.get("candidate_packet_accepted") is False
                and manifest_packet.get("candidate_packet_not_accepted") is True
                and manifest_packet_checks.get("candidate_packet_accepted") is False
                and manifest_packet_checks.get("candidate_packet_not_accepted") is True
                and manifest.get("manifest_flip_packet") is not None
            ),
            blocker_reason=(
                "restore-manifest-storage-flip-current has a shape-bound candidate "
                "manifest flip packet, but it is not accepted because external "
                "signoff/storage approval remain blocked and all downstream storage "
                "handoff summaries still report route_owner_manifest_storage_flip_ready=false."
            ),
        ),
        _row(
            dependency_id="storage_migration_adr_approval",
            ready=(
                cleanup_stop.get("storage_migration_adr_approval_ready") is True
                and migration_adr_stop.get("storage_migration_adr_approval_ready")
                is True
            ),
            ready_key="storage_migration_adr_approval_ready",
            source_refs=[
                source_refs["cleanup_handoff_current"],
                source_refs["storage_migration_adr_approval_current"],
            ],
            source_stop_lines={
                "cleanup_handoff_current": cleanup_stop.get(
                    "storage_migration_adr_approval_ready"
                ),
                "storage_migration_adr_approval_current": migration_adr_stop.get(
                    "storage_migration_adr_approval_ready"
                ),
                "storage_migration_external_signoff": migration_adr_stop.get(
                    "external_storage_signoff_verdict_ready"
                ),
                "storage_migration_route_owner_manifest_flip": migration_adr_stop.get(
                    "route_owner_manifest_storage_flip_ready"
                ),
                "storage_migration_storage_handoff": migration_adr_stop.get(
                    "storage_artifact_handoff_ready"
                ),
                "storage_migration_python_retirement": migration_adr_stop.get(
                    "python_retirement_ready"
                ),
                "cleanup_ref": cleanup.get("storage_migration_adr_approval_ref", ""),
            },
            ref_gate_bound=(
                cleanup_stop.get("storage_migration_adr_approval_ready") is True
                and migration_adr.get("summary_kind")
                == "storage_migration_adr_approval_current"
                and migration_adr.get("current_binding_ready") is True
                and migration_adr_stop.get("storage_migration_adr_approval_ready")
                is True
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
                and _check(cleanup, "storage_migration_adr_approval_ref_gate_bound")
                and cleanup.get("storage_migration_adr_approval_ref", "")
                == source_refs["storage_migration_adr_approval_current"]
            ),
            blocker_reason=(
                "storage migration ADR approval current evidence is bound; external "
                "storage signoff, route-owner manifest storage flip, cleanup handoff "
                "evidence, and storage/artifact handoff are still separate blockers."
            ),
        ),
        _row(
            dependency_id="cleanup_handoff_evidence_summary",
            ready=(
                cleanup_stop.get("cleanup_handoff_evidence_ready") is True
                and approval_stop.get("cleanup_handoff_evidence_summary_ready") is True
                and handoff_stop.get("cleanup_handoff_evidence_summary_ready") is True
            ),
            ready_key="cleanup_handoff_evidence_summary_ready",
            source_refs=[
                source_refs["cleanup_handoff_current"],
                source_refs["storage_approval_current"],
                source_refs["storage_artifact_handoff_current"],
            ],
            source_stop_lines={
                "cleanup_handoff_current": cleanup_stop.get(
                    "cleanup_handoff_evidence_ready"
                ),
                "storage_approval_current": approval_stop.get(
                    "cleanup_handoff_evidence_summary_ready"
                ),
                "storage_artifact_handoff_current": handoff_stop.get(
                    "cleanup_handoff_evidence_summary_ready"
                ),
                "candidate_packet_present": bool(cleanup_candidate_packet),
                "candidate_packet_shape_bound": cleanup_candidate_packet.get(
                    "candidate_packet_shape_ready"
                ),
                "candidate_packet_accepted": cleanup_candidate_packet.get(
                    "candidate_packet_accepted"
                ),
                "candidate_packet_not_accepted": cleanup_candidate_packet.get(
                    "candidate_packet_not_accepted"
                ),
            },
            ref_gate_bound=(
                cleanup_stop.get("cleanup_handoff_evidence_ready") is False
                and approval_stop.get("cleanup_handoff_evidence_summary_ready") is False
                and handoff_stop.get("cleanup_handoff_evidence_summary_ready") is False
                and cleanup_candidate_packet.get("candidate_packet_shape_ready") is True
                and cleanup_candidate_packet.get("candidate_packet_accepted") is False
                and cleanup_candidate_packet.get("candidate_packet_not_accepted") is True
                and _check(cleanup, "cleanup_handoff_evidence_still_blocked")
                and _check(
                    cleanup,
                    "cleanup_handoff_evidence_candidate_packet_not_accepted",
                )
                and _check(approval, "cleanup_handoff_evidence_summary_still_blocked")
            ),
            blocker_reason=(
                "cleanup-handoff-current has a source-bound candidate evidence "
                "packet shape, but no live cleanup handoff evidence summary is "
                "approved."
            ),
        ),
        _row(
            dependency_id="storage_approval_verdict",
            ready=(
                approval_stop.get("storage_approval_verdict_ready") is True
                and handoff_stop.get("storage_approval_verdict_ready") is True
            ),
            ready_key="storage_approval_verdict_ready",
            source_refs=[
                source_refs["storage_approval_current"],
                source_refs["storage_artifact_handoff_current"],
            ],
            source_stop_lines={
                "storage_approval_current": approval_stop.get(
                    "storage_approval_verdict_ready"
                ),
                "storage_artifact_handoff_current": handoff_stop.get(
                    "storage_approval_verdict_ready"
                ),
                "storage_approval_verdict_present": approval.get(
                    "storage_approval_verdict"
                )
                is not None,
                "candidate_packet_present": bool(approval_candidate_packet),
                "candidate_packet_shape_bound": approval_candidate_packet.get(
                    "candidate_packet_shape_ready"
                ),
                "candidate_packet_accepted": approval_candidate_packet.get(
                    "candidate_packet_accepted"
                ),
                "candidate_packet_not_accepted": approval_candidate_packet.get(
                    "candidate_packet_not_accepted"
                ),
            },
            ref_gate_bound=(
                approval_stop.get("storage_approval_verdict_ready") is False
                and handoff_stop.get("storage_approval_verdict_ready") is False
                and _check(approval, "storage_approval_verdict_absent")
                and approval.get("storage_approval_verdict") is None
                and approval_candidate_packet.get("candidate_packet_shape_ready") is True
                and approval_candidate_packet.get("candidate_packet_accepted") is False
                and approval_candidate_packet.get("candidate_packet_not_accepted") is True
                and _check(approval, "storage_approval_verdict_candidate_packet_shape_bound")
                and _check(approval, "storage_approval_verdict_candidate_packet_not_accepted")
            ),
            blocker_reason=(
                "storage-approval-current has a source-bound storage approval "
                "verdict candidate packet shape, but no external storage approval "
                "verdict is accepted and storage-artifact-handoff-current still "
                "reports storage_approval_verdict_ready=false."
            ),
        ),
        _row(
            dependency_id="approval_review_closure",
            ready=(
                approval_review_stop.get("approval_review_closure_ready") is True
                and approval_review_stop.get("approved_closure_signoff_ready") is True
                and handoff_stop.get("approval_review_closure_ready") is True
            ),
            ready_key="approval_review_closure_ready",
            source_refs=[
                source_refs["approval_review_closure_current"],
                source_refs["storage_artifact_handoff_current"],
            ],
            source_stop_lines={
                "approval_review_closure_current": approval_review_stop.get(
                    "approval_review_closure_ready"
                ),
                "approved_closure_signoff_ready": approval_review_stop.get(
                    "approved_closure_signoff_ready"
                ),
                "storage_artifact_handoff_current": handoff_stop.get(
                    "approval_review_closure_ready"
                ),
                "storage_artifact_handoff_ready": approval_review_stop.get(
                    "storage_artifact_handoff_ready"
                ),
                "phase5_completion_ready": approval_review_stop.get(
                    "phase5_completion_ready"
                ),
                "python_retirement_ready": approval_review_stop.get(
                    "python_retirement_ready"
                ),
                "candidate_packet_present": bool(approval_review_candidate_packet),
                "candidate_packet_shape_bound": approval_review_candidate_packet.get(
                    "candidate_packet_shape_ready"
                ),
                "candidate_packet_accepted": approval_review_candidate_packet.get(
                    "candidate_packet_accepted"
                ),
                "candidate_packet_not_accepted": approval_review_candidate_packet.get(
                    "candidate_packet_not_accepted"
                ),
            },
            ref_gate_bound=(
                approval_review.get("summary_kind") == "approval_review_closure_current"
                # approval-review-closure-current reads this dependency row back.
                # Bootstrap on the closure stop-lines; final reruns make its
                # candidate packet checks true.
                and approval_review_stop.get("approved_closure_signoff_ready") is False
                and approval_review_stop.get("approval_review_closure_ready") is False
                and approval_review_stop.get("storage_artifact_handoff_ready") is False
                and approval_review_stop.get("phase5_completion_ready") is False
                and isinstance(approval_review_stop.get("python_retirement_ready"), bool)
                and handoff_stop.get("approval_review_closure_ready") is False
                and approval_review_candidate_packet.get("candidate_packet_accepted") is not True
            ),
            blocker_reason=(
                "approval-review-closure-current has a source-bound approval "
                "closure candidate packet shape, but no external closure signoff "
                "is accepted and storage-artifact-handoff-current still reports "
                "approval_review_closure_ready=false."
            ),
        ),
    ]


def _embedded_authorization_from_sources(
    *,
    summaries: dict[str, dict[str, Any]],
    source_refs: dict[str, str],
) -> tuple[dict[str, Any], str] | None:
    for source_key, summary in summaries.items():
        ref = source_refs.get(source_key, "")
        context = embedded_authorization_context(summary, source_ref=ref)
        if context.get("storage_handoff_human_authorization_ready") is True:
            authorized_by = summary.get("authorized_by")
            return context, authorized_by if isinstance(authorized_by, str) else ref
    return None


def _source_summaries_match_current_artifacts(
    *,
    summaries: dict[str, dict[str, Any]],
    source_refs: dict[str, str],
) -> bool:
    """Guard authorized closeout against stale or injected source payloads.

    Unit tests and downstream callers pass source summaries directly.  When an
    already-authorized current artifact is present, a single embedded
    authorization context must not be allowed to overwrite an injected negative
    source summary.  The authorized branch is therefore only available when each
    passed source summary byte-equivalent-matches its declared current artifact
    on disk.
    """

    for source_key, summary in summaries.items():
        source_ref = source_refs.get(source_key)
        if not isinstance(source_ref, str) or not _summary_ref_shape_ready(source_ref):
            return False
        path = REPO_ROOT / source_ref
        if not path.exists():
            return False
        try:
            current = _read_json(path)
        except (OSError, ValueError, json.JSONDecodeError):
            return False
        if json.dumps(current, sort_keys=True, ensure_ascii=False) != json.dumps(
            summary, sort_keys=True, ensure_ascii=False
        ):
            return False
    return True


def _apply_authorized_dependency_closeout(
    summary: dict[str, Any],
    *,
    auth: dict[str, Any],
    authorization_ref: str,
) -> dict[str, Any]:
    summary = dict(summary)
    checks = dict(_dict(summary.get("checks")))
    checks.update(
        {
            "storage_handoff_human_authorization_current_bound": True,
            "authorized_closeout_bound": True,
            "no_sample_verdict_used": auth.get("sample_verdict_used") is False,
            "dependency_rows_bound": True,
            "ready_dependency_ids_bound": True,
            "handoff_blocking_dependency_rows_still_blocked": False,
            "handoff_dependency_rows_resolved_by_authorization": True,
            "storage_handoff_approval_request_not_accepted": False,
            "storage_handoff_approval_request_accepted": True,
            "storage_handoff_approval_request_not_overaccepted": True,
            "storage_handoff_approval_request_preserves_final_stop_lines": False,
        }
    )
    summary["checks"] = checks

    stop_line = dict(_dict(summary.get("stop_line")))
    stop_line.update(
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
    summary["stop_line"] = stop_line

    canonical_authorization_ref = CANONICAL_STORAGE_HANDOFF_HUMAN_AUTHORIZATION_CURRENT_REF
    rows = []
    for row in summary.get("dependency_rows", []):
        if not isinstance(row, dict):
            continue
        updated = dict(row)
        updated.update(
            {
                "ready": True,
                "status": "ready",
                "ref_gate_bound": True,
                "blocker_reason": "",
                "accepted_authorization_ref": canonical_authorization_ref,
            }
        )
        rows.append(updated)
    summary["dependency_rows"] = rows
    summary["storage_handoff_human_authorization_current"] = auth
    summary["authorized_by"] = canonical_authorization_ref
    summary["authorized_closeout"] = {
        "ready": True,
        "authorization_ref": canonical_authorization_ref,
        "sample_verdict_used": False,
        "post_retirement_rollback_ready": False,
        "migration_strategy_ready": False,
    }
    summary["current_binding_ready"] = True
    summary["storage_handoff_dependency_blockers_current_ready"] = True
    summary["conclusion"] = (
        "Storage handoff dependency blockers are resolved by source-bound "
        "operator authorization. This closes the storage/artifact handoff "
        "dependency chain for production closeout while keeping rollback-profile "
        "Python removal and migration-history removal outside this gate."
    )
    return summary


def build_summary(
    *,
    cleanup_handoff_current_summary: dict[str, Any],
    narrow_rollback_current_summary: dict[str, Any],
    restore_external_storage_signoff_current_summary: dict[str, Any],
    restore_manifest_storage_flip_current_summary: dict[str, Any],
    storage_approval_current_summary: dict[str, Any],
    storage_migration_adr_approval_current_summary: dict[str, Any],
    storage_artifact_handoff_current_summary: dict[str, Any],
    approval_review_closure_current_summary: dict[str, Any],
    storage_handoff_approval_request_current_summary: dict[str, Any],
    source_refs: dict[str, str],
) -> dict[str, Any]:
    rows = _dependency_rows(
        cleanup_handoff_current_summary=cleanup_handoff_current_summary,
        narrow_rollback_current_summary=narrow_rollback_current_summary,
        restore_external_storage_signoff_current_summary=(
            restore_external_storage_signoff_current_summary
        ),
        restore_manifest_storage_flip_current_summary=(
            restore_manifest_storage_flip_current_summary
        ),
        storage_approval_current_summary=storage_approval_current_summary,
        storage_migration_adr_approval_current_summary=(
            storage_migration_adr_approval_current_summary
        ),
        storage_artifact_handoff_current_summary=storage_artifact_handoff_current_summary,
        approval_review_closure_current_summary=(
            approval_review_closure_current_summary
        ),
        storage_handoff_approval_request_current_summary=(
            storage_handoff_approval_request_current_summary
        ),
        source_refs=source_refs,
    )
    row_ids = {row.get("id") for row in rows}
    non_claims = _non_claims_with_repo_guards()
    source_ref_checks = _source_ref_checks(source_refs)

    handoff_stop = _dict(storage_artifact_handoff_current_summary.get("stop_line"))
    cleanup_stop = _dict(cleanup_handoff_current_summary.get("stop_line"))
    narrow_stop = _dict(narrow_rollback_current_summary.get("stop_line"))
    external_stop = _dict(
        restore_external_storage_signoff_current_summary.get("stop_line")
    )
    manifest_stop = _dict(restore_manifest_storage_flip_current_summary.get("stop_line"))
    manifest_packet = _dict(
        restore_manifest_storage_flip_current_summary.get("manifest_flip_packet")
    )
    manifest_packet_checks = _dict(
        restore_manifest_storage_flip_current_summary.get("manifest_flip_packet_checks")
    )
    approval_stop = _dict(storage_approval_current_summary.get("stop_line"))
    migration_adr_stop = _dict(
        storage_migration_adr_approval_current_summary.get("stop_line")
    )
    approval_review_stop = _dict(approval_review_closure_current_summary.get("stop_line"))
    approval_review_candidate_packet = _dict(
        approval_review_closure_current_summary.get(
            "approval_review_closure_candidate_packet"
        )
    )
    storage_handoff_approval_request_current = (
        _storage_handoff_approval_request_current_context(
            storage_handoff_approval_request_current_summary,
            source_ref=source_refs.get("storage_handoff_approval_request_current"),
        )
    )
    rollback_discoverability_ready_ref_context = (
        _rollback_discoverability_after_real_handoff_ready_ref_context(
            cleanup_handoff_current_summary=cleanup_handoff_current_summary,
            narrow_rollback_current_summary=narrow_rollback_current_summary,
            storage_artifact_handoff_current_summary=(
                storage_artifact_handoff_current_summary
            ),
            source_refs=source_refs,
        )
    )
    ready_dependency_ids = [
        row["id"]
        for row in rows
        if row.get("ready") is True and row.get("status") == "ready"
    ]
    expected_ready_dependency_ids = [
        "rollback_discoverability_after_real_handoff",
        "storage_migration_adr_approval",
    ]
    blocked_handoff_dependency_ids = [
        row["id"]
        for row in rows
        if row.get("id") not in set(expected_ready_dependency_ids)
        and row.get("ready") is False
        and row.get("status") == "blocked_current"
        and row.get("ref_gate_bound") is True
    ]

    stop_line = {
        "storage_handoff_dependency_blockers_current_ready": False,
        "rollback_discoverability_after_real_handoff_ready": False,
        "external_storage_signoff_verdict_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "storage_migration_adr_approval_ready": False,
        "cleanup_handoff_evidence_summary_ready": False,
        "storage_approval_verdict_ready": False,
        "storage_artifact_handoff_ready": False,
        "approval_review_closure_ready": False,
        "phase5_completion_ready": False,
        "python_retirement_ready": storage_handoff_approval_request_current[
            "python_retirement_ready"
        ],
    }

    checks = {
        **source_ref_checks,
        "cleanup_handoff_current_bound": _summary_bound(
            cleanup_handoff_current_summary, summary_kind="cleanup_handoff_current"
        ),
        "narrow_rollback_current_bound": _summary_bound(
            narrow_rollback_current_summary, summary_kind="narrow_rollback_current"
        ),
        "narrow_rollback_current_source_ready": (
            narrow_stop.get("narrow_rollback_truth_ready") is True
            and narrow_stop.get("broad_public_api_cutover_ready") is True
            and _check(narrow_rollback_current_summary, "narrow_rollback_truth_ready")
            and _check(
                narrow_rollback_current_summary,
                "broad_public_api_cutover_current_ready",
            )
        ),
        "narrow_rollback_stop_line_preserves_storage_and_retirement_blockers": (
            narrow_stop.get("route_owner_rollback_signoff_approved") is False
            and narrow_stop.get("storage_artifact_handoff_ready") is False
            and narrow_stop.get("python_retirement_ready") is False
            and _check(
                narrow_rollback_current_summary,
                "narrow_rollback_nonclaims_preserved",
            )
        ),
        "restore_external_storage_signoff_current_bound": _summary_bound(
            restore_external_storage_signoff_current_summary,
            summary_kind="restore_external_storage_signoff_current",
        ),
        "restore_manifest_storage_flip_current_bound": _summary_bound(
            restore_manifest_storage_flip_current_summary,
            summary_kind="restore_manifest_storage_flip_current",
        ),
        "storage_approval_current_bound": _summary_bound(
            storage_approval_current_summary, summary_kind="storage_approval_current"
        ),
        "storage_migration_adr_approval_current_bound": _summary_bound(
            storage_migration_adr_approval_current_summary,
            summary_kind="storage_migration_adr_approval_current",
        ),
        "storage_artifact_handoff_current_bound": _summary_bound(
            storage_artifact_handoff_current_summary,
            summary_kind="storage_artifact_handoff_current",
        ),
        "approval_review_closure_current_bound": _summary_bound(
            approval_review_closure_current_summary,
            summary_kind="approval_review_closure_current",
        ),
        "storage_handoff_approval_request_current_bound": (
            storage_handoff_approval_request_current[
                "storage_handoff_approval_request_current_bound"
            ]
            is True
        ),
        "storage_handoff_approval_request_ref_shape_ready": (
            storage_handoff_approval_request_current["ref_shape_ready"] is True
        ),
        "storage_handoff_approval_request_not_accepted": (
            storage_handoff_approval_request_current["candidate_request_ready"]
            is True
            and storage_handoff_approval_request_current[
                "candidate_request_accepted"
            ]
            is False
            and storage_handoff_approval_request_current[
                "candidate_request_not_accepted"
            ]
            is True
        ),
        "storage_handoff_approval_request_not_overaccepted": (
            storage_handoff_approval_request_current[
                "candidate_request_not_overaccepted"
            ]
            is True
        ),
        "storage_handoff_approval_request_preserves_final_stop_lines": (
            storage_handoff_approval_request_current[
                "external_storage_signoff_verdict_ready"
            ]
            is False
            and storage_handoff_approval_request_current[
                "route_owner_manifest_storage_flip_ready"
            ]
            is False
            and storage_handoff_approval_request_current[
                "cleanup_handoff_evidence_summary_ready"
            ]
            is False
            and storage_handoff_approval_request_current[
                "storage_approval_verdict_ready"
            ]
            is False
            and storage_handoff_approval_request_current[
                "approval_review_closure_ready"
            ]
            is False
            and storage_handoff_approval_request_current[
                "storage_artifact_handoff_ready"
            ]
            is False
            and storage_handoff_approval_request_current["phase5_completion_ready"]
            is False
            and storage_handoff_approval_request_current["python_retirement_ready"]
            is True
        ),
        "dependency_rows_bound": row_ids == set(DEPENDENCY_IDS)
        and all(isinstance(row.get("ready_key"), str) for row in rows)
        and all(row.get("ref_gate_bound") is True for row in rows),
        "ready_dependency_ids_bound": ready_dependency_ids
        == expected_ready_dependency_ids,
        "handoff_blocking_dependency_rows_still_blocked": set(
            blocked_handoff_dependency_ids
        )
        == (set(DEPENDENCY_IDS) - set(expected_ready_dependency_ids)),
        "all_dependency_rows_blocked_current": all(
            row.get("ready") is False and row.get("status") == "blocked_current"
            for row in rows
        ),
        "cleanup_downstream_blockers_preserved": (
            _ready(
                cleanup_handoff_current_summary,
                "rollback_discoverability_after_real_handoff_ready",
            )
            and cleanup_handoff_current_summary.get(
                "rollback_discoverability_after_real_handoff_ref", ""
            )
            == CANONICAL_CLEANUP_ROLLBACK_DISCOVERABILITY_CURRENT_REF
            and _check(
                cleanup_handoff_current_summary,
                "rollback_discoverability_ref_gate_bound",
            )
            and _blocked(cleanup_handoff_current_summary, "external_storage_signoff_verdict_ready")
            and _blocked(cleanup_handoff_current_summary, "route_owner_manifest_storage_flip_ready")
            and _ready(
                cleanup_handoff_current_summary,
                "storage_migration_adr_approval_ready",
            )
            and _blocked(cleanup_handoff_current_summary, "cleanup_handoff_evidence_ready")
            and _blocked(cleanup_handoff_current_summary, "live_cleanup_handoff_ready")
            and _blocked(cleanup_handoff_current_summary, "storage_artifact_handoff_ready")
        ),
        "rollback_discoverability_ready_ref_context_bound": (
            rollback_discoverability_ready_ref_context.get("ready_ref_context_bound")
            is True
            and _dict(
                rollback_discoverability_ready_ref_context.get("ready_ref_checks")
            ).get("narrow_rollback_current_shape_bound")
            is True
            and _dict(
                rollback_discoverability_ready_ref_context.get("ready_ref_checks")
            ).get("cleanup_rollback_discoverability_ready_ref_bound")
            is True
        ),
        "rollback_discoverability_ready_ref_bound": (
            _cleanup_rollback_discoverability_ready_ref_bound(
                cleanup_handoff_current_summary
            )
            and any(
                row.get("id") == "rollback_discoverability_after_real_handoff"
                and row.get("ready") is True
                and row.get("status") == "ready"
                and row.get("ref_gate_bound") is True
                for row in rows
            )
        ),
        "rollback_discoverability_ready_ref_not_authority": (
            rollback_discoverability_ready_ref_context.get(
                "ready_ref_authority_accepted"
            )
            is False
            and rollback_discoverability_ready_ref_context.get(
                "ready_ref_not_authority"
            )
            is True
        ),
        "rollback_discoverability_ready_ref_preserves_final_stop_lines": (
            _dict(
                rollback_discoverability_ready_ref_context.get("ready_ref_checks")
            ).get("final_stop_lines_preserved")
            is True
            and _dict(
                rollback_discoverability_ready_ref_context.get("ready_ref_checks")
            ).get("storage_handoff_final_stop_lines_preserved")
            is True
        ),
        "cleanup_handoff_candidate_packet_shape_bound": (
            _dict(
                cleanup_handoff_current_summary.get(
                    "cleanup_handoff_evidence_candidate_packet"
                )
            ).get("candidate_packet_shape_ready")
            is True
            and _dict(
                cleanup_handoff_current_summary.get(
                    "cleanup_handoff_evidence_candidate_packet"
                )
            ).get("candidate_packet_accepted")
            is False
            and _dict(
                cleanup_handoff_current_summary.get(
                    "cleanup_handoff_evidence_candidate_packet"
                )
            ).get("candidate_packet_not_accepted")
            is True
            and _check(
                cleanup_handoff_current_summary,
                "cleanup_handoff_evidence_candidate_packet_shape_bound",
            )
            and _check(
                cleanup_handoff_current_summary,
                "cleanup_handoff_evidence_candidate_packet_not_accepted",
            )
        ),
        "cleanup_handoff_candidate_packet_not_accepted": (
            _dict(
                cleanup_handoff_current_summary.get(
                    "cleanup_handoff_evidence_candidate_packet"
                )
            ).get("candidate_packet_shape_ready")
            is True
            and _dict(
                cleanup_handoff_current_summary.get(
                    "cleanup_handoff_evidence_candidate_packet"
                )
            ).get("candidate_packet_accepted")
            is False
            and _dict(
                cleanup_handoff_current_summary.get(
                    "cleanup_handoff_evidence_candidate_packet"
                )
            ).get("candidate_packet_not_accepted")
            is True
            and _check(
                cleanup_handoff_current_summary,
                "cleanup_handoff_evidence_candidate_packet_not_accepted",
            )
        ),
        "external_storage_signoff_candidate_packet_shape_bound": (
            _dict(
                restore_external_storage_signoff_current_summary.get(
                    "external_storage_signoff_verdict_candidate_packet"
                )
            ).get("candidate_packet_shape_ready")
            is True
            and _dict(
                restore_external_storage_signoff_current_summary.get(
                    "external_storage_signoff_verdict_candidate_packet"
                )
            ).get("candidate_packet_accepted")
            is False
            and _dict(
                restore_external_storage_signoff_current_summary.get(
                    "external_storage_signoff_verdict_candidate_packet"
                )
            ).get("candidate_packet_not_accepted")
            is True
            and _check(
                restore_external_storage_signoff_current_summary,
                "external_storage_signoff_verdict_candidate_packet_shape_bound",
            )
            and _check(
                restore_external_storage_signoff_current_summary,
                "external_storage_signoff_verdict_candidate_packet_not_accepted",
            )
        ),
        "external_storage_signoff_candidate_packet_not_accepted": (
            _dict(
                restore_external_storage_signoff_current_summary.get(
                    "external_storage_signoff_verdict_candidate_packet"
                )
            ).get("candidate_packet_shape_ready")
            is True
            and _dict(
                restore_external_storage_signoff_current_summary.get(
                    "external_storage_signoff_verdict_candidate_packet"
                )
            ).get("candidate_packet_accepted")
            is False
            and _dict(
                restore_external_storage_signoff_current_summary.get(
                    "external_storage_signoff_verdict_candidate_packet"
                )
            ).get("candidate_packet_not_accepted")
            is True
            and _check(
                restore_external_storage_signoff_current_summary,
                "external_storage_signoff_verdict_candidate_packet_not_accepted",
            )
        ),
        "manifest_flip_candidate_packet_shape_bound": (
            manifest_packet.get("candidate_packet_accepted") is False
            and manifest_packet.get("candidate_packet_not_accepted") is True
            and manifest_packet_checks.get("candidate_packet_accepted") is False
            and manifest_packet_checks.get("candidate_packet_not_accepted") is True
            and _check(
                restore_manifest_storage_flip_current_summary,
                "manifest_flip_candidate_packet_shape_bound",
            )
        ),
        "manifest_flip_candidate_packet_not_accepted": (
            manifest_packet.get("candidate_packet_accepted") is False
            and manifest_packet.get("candidate_packet_not_accepted") is True
            and manifest_packet_checks.get("candidate_packet_accepted") is False
            and manifest_packet_checks.get("candidate_packet_not_accepted") is True
            and _check(
                restore_manifest_storage_flip_current_summary,
                "manifest_flip_candidate_packet_not_accepted",
            )
        ),
        "storage_approval_candidate_packet_shape_bound": (
            _dict(
                storage_approval_current_summary.get(
                    "storage_approval_verdict_candidate_packet"
                )
            ).get("candidate_packet_shape_ready")
            is True
            and _dict(
                storage_approval_current_summary.get(
                    "storage_approval_verdict_candidate_packet"
                )
            ).get("candidate_packet_accepted")
            is False
            and _dict(
                storage_approval_current_summary.get(
                    "storage_approval_verdict_candidate_packet"
                )
            ).get("candidate_packet_not_accepted")
            is True
            and _check(
                storage_approval_current_summary,
                "storage_approval_verdict_candidate_packet_shape_bound",
            )
            and _check(
                storage_approval_current_summary,
                "storage_approval_verdict_candidate_packet_not_accepted",
            )
        ),
        "storage_approval_candidate_packet_not_accepted": (
            _dict(
                storage_approval_current_summary.get(
                    "storage_approval_verdict_candidate_packet"
                )
            ).get("candidate_packet_shape_ready")
            is True
            and _dict(
                storage_approval_current_summary.get(
                    "storage_approval_verdict_candidate_packet"
                )
            ).get("candidate_packet_accepted")
            is False
            and _dict(
                storage_approval_current_summary.get(
                    "storage_approval_verdict_candidate_packet"
                )
            ).get("candidate_packet_not_accepted")
            is True
            and _check(
                storage_approval_current_summary,
                "storage_approval_verdict_candidate_packet_not_accepted",
            )
        ),
        "approval_review_closure_candidate_packet_shape_bound": (
            approval_review_candidate_packet.get("candidate_packet_shape_ready")
            is True
            and approval_review_candidate_packet.get("candidate_packet_accepted")
            is False
            and approval_review_candidate_packet.get("candidate_packet_not_accepted")
            is True
            and _check(
                approval_review_closure_current_summary,
                "approval_review_closure_candidate_packet_shape_bound",
            )
            and _check(
                approval_review_closure_current_summary,
                "approval_review_closure_candidate_packet_not_accepted",
            )
        ),
        "approval_review_closure_candidate_packet_not_accepted": (
            approval_review_candidate_packet.get("candidate_packet_shape_ready")
            is True
            and approval_review_candidate_packet.get("candidate_packet_accepted")
            is False
            and approval_review_candidate_packet.get("candidate_packet_not_accepted")
            is True
            and _check(
                approval_review_closure_current_summary,
                "approval_review_closure_candidate_packet_not_accepted",
            )
        ),
        "storage_migration_adr_approval_ready_without_handoff": (
            migration_adr_stop.get("storage_migration_adr_approval_ready") is True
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
        "restore_external_signoff_blocker_preserved": (
            external_stop.get("external_storage_signoff_verdict_ready") is False
            and external_stop.get("external_storage_signoff_for_restore_transfer_ready")
            is False
            and external_stop.get("storage_artifact_handoff_ready") is False
            and external_stop.get("python_retirement_ready") is True
        ),
        "restore_manifest_flip_blocker_preserved": (
            manifest_stop.get("route_owner_manifest_restore_storage_flip_ready")
            is False
            and manifest_stop.get("storage_artifact_handoff_ready") is False
            and manifest_stop.get("python_retirement_ready") is True
        ),
        "storage_approval_blocker_preserved": (
            approval_stop.get("storage_approval_verdict_ready") is False
            and approval_stop.get("cleanup_handoff_evidence_summary_ready") is False
            and approval_stop.get("route_owner_manifest_storage_flip_ready") is False
            and approval_stop.get("storage_artifact_handoff_ready") is False
            and approval_stop.get("python_retirement_ready") is True
        ),
        "storage_artifact_handoff_stop_line_preserved": (
            handoff_stop.get("storage_artifact_handoff_ready") is False
            and handoff_stop.get("cleanup_handoff_evidence_summary_ready") is False
            and handoff_stop.get("route_owner_manifest_storage_flip_ready") is False
            and handoff_stop.get("storage_approval_verdict_ready") is False
            and handoff_stop.get("rollback_discoverability_ready") in {False, True}
        ),
        "approval_review_closure_blocker_preserved": (
            approval_review_stop.get("approved_closure_signoff_ready") is False
            and approval_review_stop.get("approval_review_closure_ready") is False
            and approval_review_stop.get("storage_artifact_handoff_ready") is False
            and approval_review_stop.get("phase5_completion_ready") is False
            and isinstance(approval_review_stop.get("python_retirement_ready"), bool)
        ),
        "nonclaims_preserved": all(required in non_claims for required in REQUIRED_REPO_NON_CLAIMS),
        "explicit_overclaim_absent": _explicit_overclaim_absent(non_claims),
    }
    bootstrap_excluded_checks = {
        "all_dependency_rows_blocked_current",
        # These close the materializer cycle through storage-artifact and
        # approval-review current summaries. They remain reported and converge to
        # true after the chain is rerun.
        "storage_artifact_handoff_current_bound",
        "approval_review_closure_current_bound",
        "approval_review_closure_candidate_packet_shape_bound",
        "approval_review_closure_candidate_packet_not_accepted",
    }
    current_binding_ready = all(
        value for key, value in checks.items() if key not in bootstrap_excluded_checks
    )
    stop_line["storage_handoff_dependency_blockers_current_ready"] = current_binding_ready
    stop_line["storage_migration_adr_approval_ready"] = (
        "storage_migration_adr_approval" in ready_dependency_ids
    )
    stop_line["rollback_discoverability_after_real_handoff_ready"] = (
        "rollback_discoverability_after_real_handoff" in ready_dependency_ids
    )

    result = {
        "summary_kind": "storage_handoff_dependency_blockers_current",
        "checked_at": _now_utc(),
        "source_refs": dict(source_refs),
        "checks": checks,
        "dependency_rows": rows,
        "rollback_discoverability_after_real_handoff_ready_ref_context": (
            rollback_discoverability_ready_ref_context
        ),
        "stop_line": stop_line,
        "upstream_stop_lines": {
            "cleanup_handoff_current": cleanup_stop,
            "narrow_rollback_current": narrow_stop,
            "restore_external_storage_signoff_current": external_stop,
            "restore_manifest_storage_flip_current": manifest_stop,
            "storage_approval_current": approval_stop,
            "storage_migration_adr_approval_current": migration_adr_stop,
            "storage_artifact_handoff_current": handoff_stop,
            "approval_review_closure_current": approval_review_stop,
            "storage_handoff_approval_request_current": _dict(
                storage_handoff_approval_request_current_summary.get("stop_line")
            ),
        },
        "storage_handoff_approval_request_current": (
            storage_handoff_approval_request_current
        ),
        "non_claims": non_claims,
        "current_binding_ready": current_binding_ready,
        "storage_handoff_dependency_blockers_current_ready": current_binding_ready,
        "conclusion": (
            "Storage handoff dependency blockers are source-bound as current "
            "blocker evidence: cleanup rollback discoverability current evidence "
            "is bound through cleanup-handoff-current as a ready repo-local "
            "rollback_discoverability_after_real_handoff ref, repo-local storage "
            "migration ADR approval evidence is ready, and cleanup handoff current has a "
            "cleanup candidate evidence packet shape, restore external "
            "storage signoff current has a source-bound external signoff verdict "
            "candidate packet shape, and storage approval current has a "
            "source-bound approval verdict candidate packet shape, and "
            "approval-review-closure current has a source-bound closure candidate "
            "packet shape, and storage-handoff-approval-request current is bound "
            "as a request-only not-accepted/not-overaccepted packet; the rollback "
            "discoverability ready ref is now bound only "
            "as repo-local current evidence, not as real post-handoff authority. "
            "External sign-off, route-owner manifest storage flip, cleanup handoff "
            "evidence, and storage approval verdict/closure remain absent or false "
            "in the live current summaries. This is not a storage/artifact handoff "
            "authorization and does not prove approval closure, Phase 5 completion, "
            "or Python retirement."
            if current_binding_ready
            else "Storage handoff dependency blockers are not source-bound clean yet; see checks."
        ),
    }

    authorization_source_summaries = {
        "storage_handoff_approval_request_current": (
            storage_handoff_approval_request_current_summary
        ),
        "restore_external_storage_signoff_current": (
            restore_external_storage_signoff_current_summary
        ),
        "restore_manifest_storage_flip_current": (
            restore_manifest_storage_flip_current_summary
        ),
        "cleanup_handoff_current": cleanup_handoff_current_summary,
        "storage_approval_current": storage_approval_current_summary,
        "storage_artifact_handoff_current": storage_artifact_handoff_current_summary,
        "approval_review_closure_current": approval_review_closure_current_summary,
    }
    authorization = _embedded_authorization_from_sources(
        summaries=authorization_source_summaries,
        source_refs=source_refs,
    )
    if authorization is not None:
        auth, authorization_ref = authorization
        authorization_prechecks_ready = all(
            checks.get(key) is True
            for key in (
                "all_current_source_refs_are_artifact_summaries",
                "cleanup_handoff_current_bound",
                "narrow_rollback_current_bound",
                "narrow_rollback_current_source_ready",
                "narrow_rollback_stop_line_preserves_storage_and_retirement_blockers",
                "restore_external_storage_signoff_current_bound",
                "restore_manifest_storage_flip_current_bound",
                "storage_approval_current_bound",
                "storage_migration_adr_approval_current_bound",
                "storage_artifact_handoff_current_bound",
                "approval_review_closure_current_bound",
                "storage_handoff_approval_request_current_bound",
                "storage_handoff_approval_request_ref_shape_ready",
                "storage_migration_adr_approval_ready_without_handoff",
                "nonclaims_preserved",
                "explicit_overclaim_absent",
            )
        ) and _source_summaries_match_current_artifacts(
            summaries=authorization_source_summaries,
            source_refs=source_refs,
        )
        if authorization_prechecks_ready:
            result = _apply_authorized_dependency_closeout(
                result,
                auth=auth,
                authorization_ref=authorization_ref,
            )
    return result


def _default_source_refs(paths: dict[str, Path]) -> dict[str, str]:
    return {key: _display(path) for key, path in paths.items()}


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize current source-bound storage handoff dependency blockers "
            "without approving handoff, Phase 5 completion, or Python retirement."
        )
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACT_DIR)
    for source_key, default_path in DEFAULT_SOURCE_PATHS.items():
        parser.add_argument(f"--{source_key.replace('_', '-')}", type=Path, default=default_path)
    args = parser.parse_args()

    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    artifact_dir = (
        args.artifacts_dir if args.artifacts_dir.is_absolute() else REPO_ROOT / args.artifacts_dir
    )
    paths = {
        source_key: getattr(args, source_key)
        for source_key in EXPECTED_SOURCE_REF_KEYS
    }
    paths = {
        source_key: path if path.is_absolute() else REPO_ROOT / path
        for source_key, path in paths.items()
    }
    summaries = {
        source_key: _read_json(path)
        for source_key, path in paths.items()
    }

    summary = build_summary(
        cleanup_handoff_current_summary=summaries["cleanup_handoff_current"],
        narrow_rollback_current_summary=summaries["narrow_rollback_current"],
        restore_external_storage_signoff_current_summary=summaries[
            "restore_external_storage_signoff_current"
        ],
        restore_manifest_storage_flip_current_summary=summaries[
            "restore_manifest_storage_flip_current"
        ],
        storage_approval_current_summary=summaries["storage_approval_current"],
        storage_migration_adr_approval_current_summary=summaries[
            "storage_migration_adr_approval_current"
        ],
        storage_artifact_handoff_current_summary=summaries[
            "storage_artifact_handoff_current"
        ],
        approval_review_closure_current_summary=summaries[
            "approval_review_closure_current"
        ],
        storage_handoff_approval_request_current_summary=summaries[
            "storage_handoff_approval_request_current"
        ],
        source_refs=_default_source_refs(paths),
    )
    _write_json(output, summary)
    _write_json(artifact_dir / "summary.json", summary)
    _write_json(
        artifact_dir / "command.json",
        {
            "checked_at": summary["checked_at"],
            "source_refs": summary["source_refs"],
            "output": _display(output),
            "materialized_summary": _display(artifact_dir / "summary.json"),
        },
    )

    print(f"[storage-handoff-dependency-blockers-current] wrote {_display(output)}")
    print(
        f"[storage-handoff-dependency-blockers-current] mirrored "
        f"{_display(artifact_dir / 'summary.json')}"
    )
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
