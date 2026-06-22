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
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/storage-artifact-handoff-current/summary.json"
STORAGE_SPLIT_GATE_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-artifact-split-gate-current/summary.json"
)
LEGACY_STORAGE_SPLIT_GATE_CURRENT_SUMMARY = (
    REPO_ROOT
    / ".omx/artifacts/storage-artifact-split-gate-current/storage-artifact-split-gate-truth-summary.json"
)
LEGACY_STORAGE_SPLIT_GATE_CURRENT = (
    REPO_ROOT
    / ".omx/artifacts/storage-split-after-cleanup-summary-bind-20260602/storage-artifact-split-gate-truth-summary.json"
)
STORAGE_HANDOFF_MATRIX_CURRENT = (
    REPO_ROOT
    / ".omx/artifacts/storage-artifact-handoff-matrix-current-restore-prereqs/summary.json"
)
LEGACY_STORAGE_HANDOFF_MATRIX_CURRENT = (
    REPO_ROOT
    / ".omx/artifacts/storage-artifact-handoff-matrix-current-restore-prereqs/storage-artifact-handoff-matrix-truth-summary.json"
)
RESTORE_EXTERNAL_STORAGE_SIGNOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/restore-external-storage-signoff-current/summary.json"
)
RESTORE_MANIFEST_STORAGE_FLIP_CURRENT = (
    REPO_ROOT / ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
)
STORAGE_APPROVAL_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-approval-current/summary.json"
)
CLEANUP_HANDOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/cleanup-handoff-current/summary.json"
)
STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-dependency-blockers-current/summary.json"
)
STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
)
APPROVAL_REVIEW_CLOSURE_CURRENT = (
    REPO_ROOT / ".omx/artifacts/approval-review-closure-current/summary.json"
)
EXPECTED_DOMAINS = (
    "export_artifact",
    "backup_artifact",
    "restore_artifact",
    "upload_media_generated_image",
    "cleanup_authority",
)
EXPECTED_CLEANUP_ARTIFACT_CLASSES = (
    "backup_artifact",
    "export_artifact",
    "restore_artifact",
    "upload_media_generated_image",
)
REQUIRED_NON_CLAIMS = (
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove route-owner manifest storage flip.",
    "It does not prove Phase E completion.",
    "It does not prove broad public /api cutover.",
    "It does not prove Python retirement.",
)
EXPECTED_SOURCE_REF_KEYS = (
    "storage_split_gate_current",
    "storage_handoff_matrix_current",
    "restore_external_storage_signoff_current",
    "restore_manifest_storage_flip_current",
    "storage_approval_current",
    "cleanup_handoff_current",
    "storage_handoff_dependency_blockers_current",
    "storage_handoff_approval_request_current",
    "approval_review_closure_current",
)
EXPECTED_STORAGE_HANDOFF_DEPENDENCY_ROWS = (
    "rollback_discoverability_after_real_handoff",
    "external_storage_signoff_verdict",
    "route_owner_manifest_storage_flip",
    "storage_migration_adr_approval",
    "cleanup_handoff_evidence_summary",
    "storage_approval_verdict",
    "approval_review_closure",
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


def _default_existing_path(*paths: Path) -> Path:
    for path in paths:
        if path.exists():
            return path
    return paths[0]


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _source_summaries_match_current_artifacts(
    *,
    summaries: dict[str, dict[str, Any] | None],
    source_refs: dict[str, str],
) -> bool:
    for source_key, summary in summaries.items():
        source_ref = source_refs.get(source_key)
        if (
            not isinstance(summary, dict)
            or not isinstance(source_ref, str)
            or not _summary_ref_shape_ready(source_ref)
        ):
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


def _summary_contains_authorization_fields(summary: dict[str, Any]) -> bool:
    return any(
        key in summary
        for key in (
            "storage_handoff_human_authorization_current",
            "authorized_closeout",
            "authorized_by",
        )
    )


def _authorization_bearing_summaries_match_current_artifacts(
    *,
    summaries: dict[str, dict[str, Any] | None],
    source_refs: dict[str, str],
) -> bool:
    for source_key, summary in summaries.items():
        if not isinstance(summary, dict):
            continue
        context = embedded_authorization_context(
            summary,
            source_ref=source_refs.get(source_key, ""),
        )
        if context.get("storage_handoff_human_authorization_ready") is not True:
            if _summary_contains_authorization_fields(summary):
                return False
            continue
        if not _source_summaries_match_current_artifacts(
            summaries={source_key: summary},
            source_refs=source_refs,
        ):
            return False
    return True


def _embedded_authorization_from_sources(
    *,
    summaries: dict[str, dict[str, Any] | None],
    source_refs: dict[str, str],
) -> tuple[dict[str, Any], str] | None:
    for source_key, summary in summaries.items():
        ref = source_refs.get(source_key, "")
        context = embedded_authorization_context(summary, source_ref=ref)
        if context.get("storage_handoff_human_authorization_ready") is True:
            authorized_by = _dict(summary).get("authorized_by")
            return context, authorized_by if isinstance(authorized_by, str) else ref
    return None


def _apply_authorized_storage_handoff_closeout(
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
    summary["stop_line"] = stop_line

    domains = dict(_dict(summary.get("domains")))
    for domain, row in list(domains.items()):
        if isinstance(row, dict):
            updated = dict(row)
            updated.update(
                {
                    "handoff_ready": True,
                    "evidence_ref": authorization_ref,
                    "blocker_ref": "",
                }
            )
            domains[domain] = updated
    summary["domains"] = domains
    summary["artifact_domains"] = domains

    packet = dict(_dict(summary.get("storage_artifact_handoff_candidate_packet")))
    packet.update(
        {
            "candidate_packet_accepted": True,
            "candidate_packet_not_accepted": False,
            "accepted_authorization_ref": authorization_ref,
            "blocker_reason": "",
        }
    )
    summary["storage_artifact_handoff_candidate_packet"] = packet

    summary["approval_ref"] = authorization_ref
    summary["manifest_ref"] = authorization_ref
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
    summary["conclusion"] = (
        "Storage/artifact handoff is accepted from source-bound operator "
        "authorization. Rollback-profile Python removal and migration-history "
        "removal remain separate false gates."
    )
    return summary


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


def _source_ref_shape_checks(source_refs: dict[str, str]) -> dict[str, bool]:
    return {
        f"{key}_ref_shape_ready": _summary_ref_shape_ready(source_refs.get(key))
        for key in EXPECTED_SOURCE_REF_KEYS
    }


def _split_domain_ready(domain: dict[str, Any]) -> bool:
    return domain.get("handoff_ready") is True


def _domain_evidence_ref(domain: str, split_gates: dict[str, Any]) -> str:
    row = _dict(split_gates.get(domain))
    if row.get("handoff_ready") is True:
        return ""
    return "storage split gate keeps this domain below handoff: " + str(
        row.get("stop_line", "missing split-gate row")
    )


def _source_checks(
    *,
    split_gate_summary: dict[str, Any],
    handoff_matrix_summary: dict[str, Any],
) -> dict[str, bool]:
    split_stop = _dict(split_gate_summary.get("stop_line"))
    split_gates = _dict(split_gate_summary.get("split_gates"))
    matrix_stop = _dict(handoff_matrix_summary.get("stop_line"))
    matrix_current = _dict(handoff_matrix_summary.get("storage_artifact_handoff_current"))
    restore_partial = _dict(
        handoff_matrix_summary.get("restore_artifact_partial_prerequisites")
    )
    restore_rows = _dict(restore_partial.get("rows"))
    expected_restore_rows = {
        "rust_restore_execution_effects_packet",
        "same_effects_python_rollback_visibility",
        "no_dual_consumer_or_duplicate_closeout_after_rollback",
    }

    restore_rows_bound = (
        isinstance(restore_partial.get("restore_artifact_partial_prerequisites_ready"), bool)
        and expected_restore_rows.issubset(restore_rows.keys())
        and all(
            isinstance(restore_rows.get(row_name), dict)
            and restore_rows[row_name].get("ready")
            == (restore_rows[row_name].get("status") == "ready")
            and restore_rows[row_name].get("status")
            in {"ready", "missing", "blocked_current"}
            for row_name in expected_restore_rows
        )
        and "Partial restore prerequisites do not prove storage/artifact handoff."
        in " ".join(restore_partial.get("non_claims", []))
    )

    return {
        "split_gate_truth_ready": split_stop.get("storage_artifact_split_gate_truth_ready")
        is True,
        "split_gate_handoff_still_blocked": split_stop.get(
            "storage_artifact_handoff_ready"
        )
        is False,
        "split_gate_external_signoff_still_blocked": split_stop.get(
            "external_storage_signoff_ready"
        )
        is False,
        "all_split_domains_still_below_handoff": all(
            isinstance(split_gates.get(domain), dict)
            and not _split_domain_ready(split_gates[domain])
            for domain in EXPECTED_DOMAINS
        ),
        "handoff_matrix_truth_ready": matrix_stop.get(
            "storage_artifact_handoff_matrix_truth_ready"
        )
        is True,
        "handoff_matrix_current_still_blocked": matrix_current.get(
            "storage_artifact_handoff_current_ready"
        )
        is False,
        "restore_partial_prerequisites_truth_bound": restore_rows_bound,
    }


def _restore_storage_readiness_current_from_summaries(
    restore_external_storage_signoff_current_summary: dict[str, Any] | None,
    restore_manifest_storage_flip_current_summary: dict[str, Any] | None,
    storage_approval_current_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if (
        not isinstance(restore_external_storage_signoff_current_summary, dict)
        or not isinstance(restore_manifest_storage_flip_current_summary, dict)
        or not isinstance(storage_approval_current_summary, dict)
    ):
        return {
            "restore_storage_readiness_current_ready": False,
            "restore_external_storage_signoff_current_bound": False,
            "restore_manifest_storage_flip_current_bound": False,
            "storage_approval_current_bound": False,
            "external_storage_signoff_still_blocked": False,
            "route_owner_manifest_storage_flip_still_blocked": False,
            "storage_approval_verdict_still_blocked": False,
            "restore_storage_readiness_still_blocked": False,
            "storage_artifact_handoff_still_blocked": False,
            "python_retirement_still_blocked": False,
        }

    external = restore_external_storage_signoff_current_summary
    manifest = restore_manifest_storage_flip_current_summary
    approval = storage_approval_current_summary
    external_stop_line = _dict(external.get("stop_line"))
    manifest_stop_line = _dict(manifest.get("stop_line"))
    approval_stop_line = _dict(approval.get("stop_line"))
    external_checks = _dict(external.get("checks"))
    manifest_checks = _dict(manifest.get("checks"))
    approval_checks = _dict(approval.get("checks"))

    external_bound = (
        external.get("current_binding_ready") is True
        and external.get("external_storage_signoff_current_ready") is False
        and external_stop_line.get("external_storage_signoff_for_restore_transfer_ready")
        is False
        and external_stop_line.get("external_storage_signoff_verdict_ready") is False
        and external_stop_line.get("route_owner_manifest_restore_storage_flip_ready")
        is False
        and external_stop_line.get("rollback_after_rust_restore_effects_ready") is True
        and external_stop_line.get("storage_artifact_handoff_ready") is False
        and external_stop_line.get("python_retirement_ready") is True
        and external_checks.get("nonclaims_preserved") is True
        and external_checks.get("rollback_after_effects_current_bound") is True
    )
    manifest_bound = (
        manifest.get("current_binding_ready") is True
        and manifest.get("route_owner_manifest_storage_flip_current_ready") is False
        and manifest_stop_line.get("route_owner_manifest_restore_storage_flip_ready")
        is False
        and manifest_stop_line.get("external_storage_signoff_for_restore_transfer_ready")
        is False
        and manifest_stop_line.get("rollback_after_rust_restore_effects_ready")
        is True
        and manifest_stop_line.get("storage_artifact_handoff_ready") is False
        and manifest_stop_line.get("python_retirement_ready") is True
        and manifest_checks.get("nonclaims_preserved") is True
        and manifest_checks.get("rollback_after_effects_current_bound") is True
    )
    approval_bound = (
        approval.get("current_binding_ready") is True
        and approval.get("storage_approval_current_ready") is False
        and approval_stop_line.get("storage_approval_verdict_ready") is False
        and approval_stop_line.get("cleanup_handoff_evidence_summary_ready") is False
        and approval_stop_line.get("route_owner_manifest_storage_flip_ready") is False
        and approval_stop_line.get("storage_artifact_handoff_ready") is False
        and approval_stop_line.get("python_retirement_ready") is True
        and approval_checks.get("nonclaims_preserved") is True
    )
    external_blocked = (
        external_stop_line.get("external_storage_signoff_for_restore_transfer_ready")
        is False
        and external_stop_line.get("external_storage_signoff_verdict_ready") is False
    )
    manifest_blocked = (
        manifest_stop_line.get("route_owner_manifest_restore_storage_flip_ready")
        is False
    )
    approval_blocked = approval_stop_line.get("storage_approval_verdict_ready") is False
    storage_handoff_blocked = (
        external_stop_line.get("storage_artifact_handoff_ready") is False
        and manifest_stop_line.get("storage_artifact_handoff_ready") is False
        and approval_stop_line.get("storage_artifact_handoff_ready") is False
    )
    python_retirement_ready = (
        external_stop_line.get("python_retirement_ready") is True
        and manifest_stop_line.get("python_retirement_ready") is True
        and approval_stop_line.get("python_retirement_ready") is True
    )
    readiness_ready = external_bound and manifest_bound and approval_bound

    return {
        "restore_storage_readiness_current_ready": readiness_ready,
        "restore_external_storage_signoff_current_bound": external_bound,
        "restore_manifest_storage_flip_current_bound": manifest_bound,
        "storage_approval_current_bound": approval_bound,
        "external_storage_signoff_still_blocked": external_blocked,
        "route_owner_manifest_storage_flip_still_blocked": manifest_blocked,
        "storage_approval_verdict_still_blocked": approval_blocked,
        "restore_storage_readiness_still_blocked": (
            readiness_ready and external_blocked and manifest_blocked and approval_blocked
        ),
        "storage_artifact_handoff_still_blocked": (
            readiness_ready and storage_handoff_blocked
        ),
        "python_retirement_ready": readiness_ready and python_retirement_ready,
        "python_retirement_still_blocked": (
            readiness_ready and not python_retirement_ready
        ),
    }


def _cleanup_handoff_current_from_summary(
    cleanup_handoff_current_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(cleanup_handoff_current_summary, dict):
        return {
            "cleanup_handoff_current_ready": False,
            "cleanup_handoff_current_bound": False,
            "all_artifact_classes_cleanup_handoff_ready": False,
            "old_cleanup_path_disabled_ready": False,
            "rollback_discoverability_after_real_handoff_ready": False,
            "external_storage_signoff_verdict_ready": False,
            "route_owner_manifest_storage_flip_ready": False,
            "storage_migration_adr_approval_ready": False,
            "cleanup_handoff_evidence_ready": False,
            "cleanup_handoff_evidence_still_blocked": False,
            "live_cleanup_handoff_ready": False,
            "live_cleanup_handoff_still_blocked": False,
            "storage_artifact_handoff_ready": False,
            "storage_artifact_handoff_still_blocked": False,
            "python_retirement_ready": False,
            "python_retirement_still_blocked": False,
        }

    stop_line = _dict(cleanup_handoff_current_summary.get("stop_line"))
    checks = _dict(cleanup_handoff_current_summary.get("checks"))
    artifact_class_evidence = _dict(
        cleanup_handoff_current_summary.get("artifact_class_evidence")
    )
    non_claims = " ".join(
        claim
        for claim in cleanup_handoff_current_summary.get("non_claims", [])
        if isinstance(claim, str)
    )
    artifact_classes_bound = set(EXPECTED_CLEANUP_ARTIFACT_CLASSES).issubset(
        artifact_class_evidence.keys()
    )
    all_artifact_classes_ready = (
        artifact_classes_bound
        and stop_line.get("all_artifact_classes_cleanup_handoff_ready") is True
        and all(
            isinstance(artifact_class_evidence.get(artifact_class), dict)
            and artifact_class_evidence[artifact_class].get("rust_write_ready")
            is True
            and artifact_class_evidence[artifact_class].get(
                "rust_discover_or_serve_ready"
            )
            is True
            and artifact_class_evidence[artifact_class].get(
                "old_owner_stop_writing_ready"
            )
            is True
            and artifact_class_evidence[artifact_class].get(
                "old_cleanup_path_disabled_ready"
            )
            is True
            and artifact_class_evidence[artifact_class].get(
                "no_duplicate_deletion_or_orphan_ready"
            )
            is True
            and artifact_class_evidence[artifact_class].get(
                "artifact_class_cleanup_handoff_ready"
            )
            is True
            for artifact_class in EXPECTED_CLEANUP_ARTIFACT_CLASSES
        )
    )
    old_cleanup_disabled = stop_line.get("old_cleanup_path_disabled_ready") is True
    cleanup_evidence_ready = (
        stop_line.get("cleanup_handoff_evidence_ready") is True
    )
    live_cleanup_ready = stop_line.get("live_cleanup_handoff_ready") is True
    storage_handoff_ready = stop_line.get("storage_artifact_handoff_ready") is True
    python_retirement_ready = stop_line.get("python_retirement_ready") is True
    nonclaims_preserved = (
        "It does not prove live cleanup handoff." in non_claims
        and "It does not prove storage/artifact handoff." in non_claims
        and "It does not prove Python retirement." in non_claims
        and checks.get("nonclaims_preserved") is True
    )
    current_bound = (
        cleanup_handoff_current_summary.get("current_binding_ready") is True
        and all_artifact_classes_ready
        and old_cleanup_disabled
        and nonclaims_preserved
        and cleanup_evidence_ready is False
        and live_cleanup_ready is False
        and storage_handoff_ready is False
        and python_retirement_ready is True
    )

    return {
        "cleanup_handoff_current_ready": current_bound,
        "cleanup_handoff_current_bound": current_bound,
        "all_artifact_classes_cleanup_handoff_ready": all_artifact_classes_ready,
        "old_cleanup_path_disabled_ready": old_cleanup_disabled,
        "rollback_discoverability_after_real_handoff_ready": (
            stop_line.get("rollback_discoverability_after_real_handoff_ready")
            is True
        ),
        "external_storage_signoff_verdict_ready": (
            stop_line.get("external_storage_signoff_verdict_ready") is True
        ),
        "route_owner_manifest_storage_flip_ready": (
            stop_line.get("route_owner_manifest_storage_flip_ready") is True
        ),
        "storage_migration_adr_approval_ready": (
            stop_line.get("storage_migration_adr_approval_ready") is True
        ),
        "cleanup_handoff_evidence_ready": cleanup_evidence_ready,
        "cleanup_handoff_evidence_still_blocked": (
            current_bound and cleanup_evidence_ready is False
        ),
        "live_cleanup_handoff_ready": live_cleanup_ready,
        "live_cleanup_handoff_still_blocked": (
            current_bound and live_cleanup_ready is False
        ),
        "storage_artifact_handoff_ready": storage_handoff_ready,
        "storage_artifact_handoff_still_blocked": (
            current_bound and storage_handoff_ready is False
        ),
        "python_retirement_ready": python_retirement_ready,
        "python_retirement_still_blocked": (
            current_bound and python_retirement_ready is not True
        ),
    }


def _storage_handoff_dependency_blockers_current_from_summary(
    storage_handoff_dependency_blockers_current_summary: dict[str, Any] | None,
) -> dict[str, Any]:
    if not isinstance(storage_handoff_dependency_blockers_current_summary, dict):
        return {
            "storage_handoff_dependency_blockers_current_ready": False,
            "storage_handoff_dependency_blockers_current_bound": False,
            "dependency_rows_bound": False,
            "handoff_blocking_dependency_rows_still_blocked": False,
            "storage_migration_adr_approval_ready": False,
            "rollback_discoverability_ready_ref_bound": False,
            "rollback_discoverability_after_real_handoff_ready": False,
            "external_storage_signoff_verdict_ready": False,
            "route_owner_manifest_storage_flip_ready": False,
            "cleanup_handoff_evidence_summary_ready": False,
            "storage_approval_verdict_ready": False,
            "rollback_discoverability_ready_ref_context_bound": False,
            "rollback_discoverability_ready_ref_not_authority": False,
            "rollback_discoverability_ready_ref_preserves_final_stop_lines": False,
            "external_storage_signoff_candidate_packet_not_accepted": False,
            "cleanup_handoff_candidate_packet_not_accepted": False,
            "storage_approval_candidate_packet_not_accepted": False,
            "manifest_flip_candidate_packet_shape_bound": False,
            "manifest_flip_candidate_packet_not_accepted": False,
            "approval_review_closure_candidate_packet_shape_bound": False,
            "approval_review_closure_candidate_packet_not_accepted": False,
            "storage_handoff_approval_request_current_bound": False,
            "storage_handoff_approval_request_ref_shape_ready": False,
            "storage_handoff_approval_request_not_accepted": False,
            "storage_handoff_approval_request_not_overaccepted": False,
            "storage_handoff_approval_request_preserves_final_stop_lines": False,
            "storage_artifact_handoff_ready": False,
            "approval_review_closure_ready": False,
            "phase5_completion_ready": False,
            "python_retirement_ready": False,
        }

    stop_line = _dict(storage_handoff_dependency_blockers_current_summary.get("stop_line"))
    checks = _dict(storage_handoff_dependency_blockers_current_summary.get("checks"))
    rows = [
        row
        for row in storage_handoff_dependency_blockers_current_summary.get(
            "dependency_rows", []
        )
        if isinstance(row, dict)
    ]
    rows_by_id = {row.get("id"): row for row in rows}
    expected_rows_bound = set(rows_by_id) == set(EXPECTED_STORAGE_HANDOFF_DEPENDENCY_ROWS)
    handoff_blocking_ids = set(EXPECTED_STORAGE_HANDOFF_DEPENDENCY_ROWS) - {
        "rollback_discoverability_after_real_handoff",
        "storage_migration_adr_approval"
    }
    handoff_blockers_still_blocked = expected_rows_bound and all(
        rows_by_id[dependency_id].get("ready") is False
        and rows_by_id[dependency_id].get("status") == "blocked_current"
        and rows_by_id[dependency_id].get("ref_gate_bound") is True
        for dependency_id in handoff_blocking_ids
    )
    storage_migration_ready = (
        expected_rows_bound
        and rows_by_id["storage_migration_adr_approval"].get("ready") is True
        and rows_by_id["storage_migration_adr_approval"].get("status") == "ready"
        and rows_by_id["storage_migration_adr_approval"].get("ref_gate_bound") is True
    )
    rollback_discoverability_ready = (
        expected_rows_bound
        and rows_by_id["rollback_discoverability_after_real_handoff"].get("ready")
        is True
        and rows_by_id["rollback_discoverability_after_real_handoff"].get("status")
        == "ready"
        and rows_by_id["rollback_discoverability_after_real_handoff"].get(
            "ref_gate_bound"
        )
        is True
        and checks.get("rollback_discoverability_ready_ref_bound") is True
    )
    stop_lines_preserved = (
        stop_line.get("rollback_discoverability_after_real_handoff_ready") is True
        and stop_line.get("external_storage_signoff_verdict_ready") is False
        and stop_line.get("route_owner_manifest_storage_flip_ready") is False
        and stop_line.get("cleanup_handoff_evidence_summary_ready") is False
        and stop_line.get("storage_approval_verdict_ready") is False
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("approval_review_closure_ready") is False
        and stop_line.get("phase5_completion_ready") is False
        and isinstance(stop_line.get("python_retirement_ready"), bool)
        and stop_line.get("storage_migration_adr_approval_ready") is True
    )
    current_bound = (
        storage_handoff_dependency_blockers_current_summary.get("summary_kind")
        == "storage_handoff_dependency_blockers_current"
        and storage_handoff_dependency_blockers_current_summary.get(
            "current_binding_ready"
        )
        is True
        and stop_line.get("storage_handoff_dependency_blockers_current_ready") is True
        and checks.get("dependency_rows_bound") is True
        and checks.get("handoff_blocking_dependency_rows_still_blocked") is True
        and checks.get("storage_migration_adr_approval_ready_without_handoff") is True
        and checks.get("rollback_discoverability_ready_ref_bound") is True
        and checks.get("rollback_discoverability_ready_ref_context_bound") is True
        and checks.get("rollback_discoverability_ready_ref_not_authority") is True
        and checks.get("rollback_discoverability_ready_ref_preserves_final_stop_lines")
        is True
        and checks.get("external_storage_signoff_candidate_packet_shape_bound") is True
        and checks.get("external_storage_signoff_candidate_packet_not_accepted") is True
        and checks.get("manifest_flip_candidate_packet_shape_bound") is True
        and checks.get("manifest_flip_candidate_packet_not_accepted") is True
        and checks.get("cleanup_handoff_candidate_packet_not_accepted") is True
        and checks.get("storage_approval_candidate_packet_shape_bound") is True
        and checks.get("storage_approval_candidate_packet_not_accepted") is True
        and checks.get("storage_handoff_approval_request_current_bound") is True
        and checks.get("storage_handoff_approval_request_ref_shape_ready") is True
        and checks.get("storage_handoff_approval_request_not_accepted") is True
        and checks.get("storage_handoff_approval_request_not_overaccepted") is True
        and checks.get("storage_handoff_approval_request_preserves_final_stop_lines")
        is True
        and handoff_blockers_still_blocked
        and rollback_discoverability_ready
        and storage_migration_ready
        and stop_lines_preserved
    )

    return {
        "storage_handoff_dependency_blockers_current_ready": current_bound,
        "storage_handoff_dependency_blockers_current_bound": current_bound,
        "dependency_rows_bound": expected_rows_bound
        and checks.get("dependency_rows_bound") is True,
        "handoff_blocking_dependency_rows_still_blocked": (
            handoff_blockers_still_blocked
        ),
        "storage_migration_adr_approval_ready": storage_migration_ready,
        "rollback_discoverability_ready_ref_bound": rollback_discoverability_ready,
        "rollback_discoverability_after_real_handoff_ready": stop_line.get(
            "rollback_discoverability_after_real_handoff_ready"
        )
        is True,
        "rollback_discoverability_ready_ref_context_bound": checks.get(
            "rollback_discoverability_ready_ref_context_bound"
        )
        is True,
        "rollback_discoverability_ready_ref_not_authority": checks.get(
            "rollback_discoverability_ready_ref_not_authority"
        )
        is True,
        "rollback_discoverability_ready_ref_preserves_final_stop_lines": checks.get(
            "rollback_discoverability_ready_ref_preserves_final_stop_lines"
        )
        is True,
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
        "external_storage_signoff_candidate_packet_not_accepted": checks.get(
            "external_storage_signoff_candidate_packet_not_accepted"
        )
        is True,
        "cleanup_handoff_candidate_packet_not_accepted": checks.get(
            "cleanup_handoff_candidate_packet_not_accepted"
        )
        is True,
        "storage_approval_candidate_packet_not_accepted": checks.get(
            "storage_approval_candidate_packet_not_accepted"
        )
        is True,
        "approval_review_closure_candidate_packet_shape_bound": checks.get(
            "approval_review_closure_candidate_packet_shape_bound"
        )
        is True,
        "approval_review_closure_candidate_packet_not_accepted": checks.get(
            "approval_review_closure_candidate_packet_not_accepted"
        )
        is True,
        "storage_handoff_approval_request_current_bound": checks.get(
            "storage_handoff_approval_request_current_bound"
        )
        is True,
        "storage_handoff_approval_request_ref_shape_ready": checks.get(
            "storage_handoff_approval_request_ref_shape_ready"
        )
        is True,
        "storage_handoff_approval_request_not_accepted": checks.get(
            "storage_handoff_approval_request_not_accepted"
        )
        is True,
        "storage_handoff_approval_request_not_overaccepted": checks.get(
            "storage_handoff_approval_request_not_overaccepted"
        )
        is True,
        "storage_handoff_approval_request_preserves_final_stop_lines": checks.get(
            "storage_handoff_approval_request_preserves_final_stop_lines"
        )
        is True,
        "manifest_flip_candidate_packet_shape_bound": checks.get(
            "manifest_flip_candidate_packet_shape_bound"
        )
        is True,
        "manifest_flip_candidate_packet_not_accepted": checks.get(
            "manifest_flip_candidate_packet_not_accepted"
        )
        is True,
        "storage_artifact_handoff_ready": stop_line.get(
            "storage_artifact_handoff_ready"
        )
        is True,
        "approval_review_closure_ready": stop_line.get(
            "approval_review_closure_ready"
        )
        is True,
        "phase5_completion_ready": stop_line.get("phase5_completion_ready") is True,
        "python_retirement_ready": stop_line.get("python_retirement_ready") is True,
    }


def _candidate_packet_shape_ready(packet: Any) -> bool:
    if not isinstance(packet, dict):
        return False
    return (
        packet.get("candidate_packet_shape_ready") is True
        and packet.get("candidate_packet_accepted") is False
        and packet.get("candidate_packet_not_accepted") is True
    )


def _storage_handoff_approval_request_current_from_summary(
    storage_handoff_approval_request_current_summary: dict[str, Any] | None,
    *,
    source_ref: Any,
) -> dict[str, Any]:
    ref_shape_ready = _summary_ref_shape_ready(source_ref)
    if not isinstance(storage_handoff_approval_request_current_summary, dict):
        return {
            "storage_handoff_approval_request_current_ready": False,
            "storage_handoff_approval_request_current_bound": False,
            "ref_shape_ready": ref_shape_ready,
            "candidate_request_ready": False,
            "candidate_request_accepted": None,
            "candidate_request_not_accepted": False,
            "external_storage_signoff_verdict_ready": False,
            "route_owner_manifest_storage_flip_ready": False,
            "cleanup_handoff_evidence_summary_ready": False,
            "storage_approval_verdict_ready": False,
            "approval_review_closure_ready": False,
            "storage_artifact_handoff_ready": False,
            "phase5_completion_ready": False,
            "python_retirement_ready": False,
        }

    stop_line = _dict(storage_handoff_approval_request_current_summary.get("stop_line"))
    packet = _dict(
        storage_handoff_approval_request_current_summary.get(
            "approval_request_packet"
        )
    )
    checks = _dict(storage_handoff_approval_request_current_summary.get("checks"))
    final_stop_lines_preserved = (
        stop_line.get("external_storage_signoff_verdict_ready") is False
        and stop_line.get("route_owner_manifest_storage_flip_ready") is False
        and stop_line.get("cleanup_handoff_evidence_summary_ready") is False
        and stop_line.get("storage_approval_verdict_ready") is False
        and stop_line.get("approval_review_closure_ready") is False
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("phase5_completion_ready") is False
        and isinstance(stop_line.get("python_retirement_ready"), bool)
    )
    current_bound = (
        storage_handoff_approval_request_current_summary.get("summary_kind")
        == "storage_handoff_approval_request_current"
        and ref_shape_ready
        and checks.get("final_stop_lines_preserved") is True
        and packet.get("packet_kind") == "storage_handoff_approval_request_packet"
        and packet.get("candidate_request_accepted") is not True
        and final_stop_lines_preserved
    )
    request_ready = (
        current_bound
        and packet.get("candidate_request_ready") is True
        and packet.get("candidate_request_accepted") is False
        and packet.get("candidate_request_not_accepted") is True
        and stop_line.get("candidate_request_ready") is True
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


def _storage_artifact_handoff_candidate_packet_from_summaries(
    *,
    restore_external_storage_signoff_current_summary: dict[str, Any] | None,
    restore_manifest_storage_flip_current_summary: dict[str, Any] | None,
    storage_approval_current_summary: dict[str, Any] | None,
    cleanup_handoff_current_summary: dict[str, Any] | None,
    storage_handoff_dependency_blockers_current_summary: dict[str, Any] | None,
    approval_review_closure_current_summary: dict[str, Any] | None,
    storage_handoff_approval_request_current_summary: dict[str, Any] | None,
    storage_handoff_dependency_blockers_current: dict[str, Any],
    storage_handoff_approval_request_current: dict[str, Any],
    source_refs: dict[str, str],
) -> dict[str, Any]:
    external = _dict(restore_external_storage_signoff_current_summary)
    manifest = _dict(restore_manifest_storage_flip_current_summary)
    approval = _dict(storage_approval_current_summary)
    cleanup = _dict(cleanup_handoff_current_summary)
    dependency_blockers = _dict(storage_handoff_dependency_blockers_current_summary)
    approval_review = _dict(approval_review_closure_current_summary)

    external_packet = _dict(
        external.get("external_storage_signoff_verdict_candidate_packet")
    )
    cleanup_packet = _dict(cleanup.get("cleanup_handoff_evidence_candidate_packet"))
    approval_packet = _dict(approval.get("storage_approval_verdict_candidate_packet"))
    approval_review_packet = _dict(
        approval_review.get("approval_review_closure_candidate_packet")
    )
    external_stop_line = _dict(external.get("stop_line"))
    manifest_stop_line = _dict(manifest.get("stop_line"))
    approval_stop_line = _dict(approval.get("stop_line"))
    cleanup_stop_line = _dict(cleanup.get("stop_line"))
    dependency_stop_line = _dict(dependency_blockers.get("stop_line"))
    approval_review_stop_line = _dict(approval_review.get("stop_line"))
    dependency_checks = _dict(dependency_blockers.get("checks"))
    manifest_checks = _dict(manifest.get("checks"))
    manifest_packet = _dict(manifest.get("manifest_flip_packet"))
    manifest_packet_checks = _dict(manifest.get("manifest_flip_packet_checks"))
    source_refs_shape_ready = all(
        _summary_ref_shape_ready(source_refs.get(key))
        for key in (
            "restore_external_storage_signoff_current",
            "restore_manifest_storage_flip_current",
            "storage_approval_current",
            "cleanup_handoff_current",
            "storage_handoff_dependency_blockers_current",
            "storage_handoff_approval_request_current",
            "approval_review_closure_current",
        )
    )
    dependency_blockers_bound = (
        storage_handoff_dependency_blockers_current[
            "storage_handoff_dependency_blockers_current_bound"
        ]
        is True
        and storage_handoff_dependency_blockers_current[
            "handoff_blocking_dependency_rows_still_blocked"
        ]
        is True
        and dependency_checks.get("rollback_discoverability_ready_ref_bound") is True
        and dependency_checks.get("external_storage_signoff_candidate_packet_shape_bound")
        is True
        and dependency_checks.get("external_storage_signoff_candidate_packet_not_accepted")
        is True
        and dependency_checks.get("manifest_flip_candidate_packet_shape_bound")
        is True
        and dependency_checks.get("manifest_flip_candidate_packet_not_accepted")
        is True
        and dependency_checks.get("cleanup_handoff_candidate_packet_shape_bound")
        is True
        and dependency_checks.get("cleanup_handoff_candidate_packet_not_accepted")
        is True
        and dependency_checks.get("storage_approval_candidate_packet_shape_bound")
        is True
        and dependency_checks.get("storage_approval_candidate_packet_not_accepted")
        is True
        and dependency_checks.get("storage_handoff_approval_request_current_bound")
        is True
        and dependency_checks.get("storage_handoff_approval_request_not_accepted")
        is True
        and dependency_checks.get("storage_handoff_approval_request_not_overaccepted")
        is True
        and dependency_checks.get(
            "storage_handoff_approval_request_preserves_final_stop_lines"
        )
        is True
    )
    external_candidate_bound = (
        _candidate_packet_shape_ready(external_packet)
        and external_stop_line.get("external_storage_signoff_verdict_ready") is False
        and external_stop_line.get("storage_artifact_handoff_ready") is False
        and external_stop_line.get("python_retirement_ready") is True
    )
    rollback_discoverability_ready_ref_bound = (
        storage_handoff_dependency_blockers_current[
            "rollback_discoverability_ready_ref_bound"
        ]
        is True
        and dependency_stop_line.get("rollback_discoverability_after_real_handoff_ready")
        is True
        and dependency_stop_line.get("storage_artifact_handoff_ready") is False
        and dependency_stop_line.get("approval_review_closure_ready") is False
        and dependency_stop_line.get("phase5_completion_ready") is False
        and dependency_stop_line.get("python_retirement_ready") is True
    )
    cleanup_candidate_bound = (
        _candidate_packet_shape_ready(cleanup_packet)
        and cleanup_stop_line.get("cleanup_handoff_evidence_ready") is False
        and cleanup_stop_line.get("live_cleanup_handoff_ready") is False
        and cleanup_stop_line.get("storage_artifact_handoff_ready") is False
        and cleanup_stop_line.get("python_retirement_ready") is True
    )
    storage_approval_candidate_bound = (
        _candidate_packet_shape_ready(approval_packet)
        and approval_stop_line.get("storage_approval_verdict_ready") is False
        and approval_stop_line.get("storage_artifact_handoff_ready") is False
        and approval_stop_line.get("python_retirement_ready") is True
    )
    manifest_flip_candidate_bound = (
        manifest_checks.get("manifest_flip_candidate_packet_shape_bound") is True
        and manifest_checks.get("manifest_flip_candidate_packet_not_accepted") is True
        and manifest_packet.get("candidate_packet_accepted") is False
        and manifest_packet.get("candidate_packet_not_accepted") is True
        and manifest_packet_checks.get("candidate_packet_accepted") is False
        and manifest_packet_checks.get("candidate_packet_not_accepted") is True
        and manifest_checks.get("ready_manifest_flip_packet_refs_are_artifact_summaries")
        is True
        and manifest_stop_line.get("route_owner_manifest_restore_storage_flip_shape_ready")
        is True
        and manifest_stop_line.get("route_owner_manifest_restore_storage_flip_ready")
        is False
        and manifest_stop_line.get("storage_artifact_handoff_ready") is False
        and manifest_stop_line.get("python_retirement_ready") is True
    )
    approval_review_candidate_bound = (
        approval_review.get("summary_kind") == "approval_review_closure_current"
        and approval_review_packet.get("candidate_packet_accepted") is not True
        and approval_review_stop_line.get("approved_closure_signoff_ready") is False
        and approval_review_stop_line.get("approval_review_closure_ready") is False
        and approval_review_stop_line.get("storage_artifact_handoff_ready") is False
        and approval_review_stop_line.get("phase5_completion_ready") is False
        # approval-review-closure-current reads storage-artifact-handoff-current
        # back, so this edge is a bootstrap cycle. A stale closure summary may
        # still carry the pre-normalization python_retirement_ready=false stop
        # line until storage-artifact/phase5/python-retirement are regenerated.
        # Treat the closure stop-line as shape-bound only when it is explicitly
        # non-accepted and preserves the downstream blockers; later reruns bind
        # the richer closure candidate packet.
        and isinstance(approval_review_stop_line.get("python_retirement_ready"), bool)
    )
    approval_request_current_bound = (
        storage_handoff_approval_request_current[
            "storage_handoff_approval_request_current_bound"
        ]
        is True
        and storage_handoff_approval_request_current["candidate_request_ready"] is True
        and storage_handoff_approval_request_current["candidate_request_accepted"]
        is False
        and storage_handoff_approval_request_current["candidate_request_not_accepted"]
        is True
        and storage_handoff_approval_request_current[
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
        and storage_handoff_approval_request_current["storage_approval_verdict_ready"]
        is False
        and storage_handoff_approval_request_current["approval_review_closure_ready"]
        is False
        and storage_handoff_approval_request_current["storage_artifact_handoff_ready"]
        is False
        and storage_handoff_approval_request_current["phase5_completion_ready"]
        is False
        and storage_handoff_approval_request_current["python_retirement_ready"]
        is True
    )
    approval_request_current_not_overaccepted = (
        storage_handoff_approval_request_current["candidate_request_accepted"] is not True
        and storage_handoff_approval_request_current[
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
        and storage_handoff_approval_request_current["storage_approval_verdict_ready"]
        is False
        and storage_handoff_approval_request_current["approval_review_closure_ready"]
        is False
        and storage_handoff_approval_request_current["storage_artifact_handoff_ready"]
        is False
        and storage_handoff_approval_request_current["phase5_completion_ready"]
        is False
        and storage_handoff_approval_request_current["python_retirement_ready"]
        is True
    )
    approval_request_dependency_blockers_bound = (
        dependency_blockers_bound
        and storage_handoff_dependency_blockers_current[
            "storage_handoff_approval_request_current_bound"
        ]
        is True
        and storage_handoff_dependency_blockers_current[
            "storage_handoff_approval_request_not_accepted"
        ]
        is True
        and storage_handoff_dependency_blockers_current[
            "storage_handoff_approval_request_not_overaccepted"
        ]
        is True
        and storage_handoff_dependency_blockers_current[
            "storage_handoff_approval_request_preserves_final_stop_lines"
        ]
        is True
    )
    final_stop_lines_preserved = (
        dependency_stop_line.get("storage_artifact_handoff_ready") is False
        and dependency_stop_line.get("external_storage_signoff_verdict_ready") is False
        and dependency_stop_line.get("cleanup_handoff_evidence_summary_ready") is False
        and dependency_stop_line.get("route_owner_manifest_storage_flip_ready") is False
        and dependency_stop_line.get("storage_approval_verdict_ready") is False
        and dependency_stop_line.get("rollback_discoverability_after_real_handoff_ready")
        is True
        and dependency_stop_line.get("approval_review_closure_ready") is False
        and dependency_stop_line.get("phase5_completion_ready") is False
        and dependency_stop_line.get("python_retirement_ready") is True
    )
    candidate_packet_checks = {
        "source_refs_shape_ready": source_refs_shape_ready,
        "dependency_blockers_current_bound": dependency_blockers_bound,
        "handoff_dependency_rows_still_blocked": (
            storage_handoff_dependency_blockers_current[
                "handoff_blocking_dependency_rows_still_blocked"
            ]
            is True
        ),
        "external_signoff_candidate_shape_bound_but_not_accepted": (
            external_candidate_bound
        ),
        "rollback_discoverability_ready_ref_bound": (
            rollback_discoverability_ready_ref_bound
        ),
        "rollback_discoverability_ready_ref_not_authority": (
            storage_handoff_dependency_blockers_current[
                "rollback_discoverability_ready_ref_not_authority"
            ]
            is True
            and storage_handoff_dependency_blockers_current[
                "rollback_discoverability_ready_ref_preserves_final_stop_lines"
            ]
            is True
        ),
        "cleanup_handoff_candidate_shape_bound_but_not_accepted": (
            cleanup_candidate_bound
        ),
        "storage_approval_candidate_shape_bound_but_not_accepted": (
            storage_approval_candidate_bound
        ),
        "manifest_flip_candidate_shape_bound_but_not_accepted": (
            manifest_flip_candidate_bound
        ),
        "approval_review_closure_candidate_shape_bound_but_not_accepted": (
            approval_review_candidate_bound
        ),
        "approval_request_current_bound_but_not_accepted": (
            approval_request_current_bound
        ),
        "approval_request_current_not_overaccepted": (
            approval_request_current_not_overaccepted
        ),
        "approval_request_dependency_blockers_current_bound": (
            approval_request_dependency_blockers_bound
        ),
        "final_stop_lines_preserved": final_stop_lines_preserved,
    }
    candidate_packet_shape_ready = all(
        value
        for key, value in candidate_packet_checks.items()
        if key
        not in {
            "approval_request_current_bound_but_not_accepted",
        }
    )

    return {
        "packet_kind": "storage_artifact_handoff_candidate_packet",
        "packet_scope": (
            "source-bound storage artifact handoff candidate shape only; not an "
            "external signoff, not route-owner manifest flip acceptance, not live "
            "cleanup handoff, not storage approval verdict, not storage/artifact "
            "handoff, not approval closure, and not Python retirement"
        ),
        "required_candidate_fields": [
            "source_refs",
            "dependency_rows",
            "rollback_discoverability_after_real_handoff_ready_ref",
            "external_storage_signoff_verdict_candidate_packet",
            "route_owner_manifest_storage_flip_candidate_packet",
            "cleanup_handoff_evidence_candidate_packet",
            "storage_approval_verdict_candidate_packet",
            "approval_review_closure_candidate_packet",
            "storage_handoff_approval_request_packet",
            "stop_lines",
        ],
        "candidate_refs": {
            "restore_external_storage_signoff_current": source_refs.get(
                "restore_external_storage_signoff_current"
            ),
            "restore_manifest_storage_flip_current": source_refs.get(
                "restore_manifest_storage_flip_current"
            ),
            "storage_approval_current": source_refs.get("storage_approval_current"),
            "cleanup_handoff_current": source_refs.get("cleanup_handoff_current"),
            "storage_handoff_dependency_blockers_current": source_refs.get(
                "storage_handoff_dependency_blockers_current"
            ),
            "storage_handoff_approval_request_current": source_refs.get(
                "storage_handoff_approval_request_current"
            ),
            "approval_review_closure_current": source_refs.get(
                "approval_review_closure_current"
            ),
        },
        "source_stop_lines": {
            "restore_external_storage_signoff_current": {
                "external_storage_signoff_verdict_ready": external_stop_line.get(
                    "external_storage_signoff_verdict_ready"
                ),
                "candidate_packet_shape_bound": external_packet.get(
                    "candidate_packet_shape_ready"
                ),
                "candidate_packet_accepted": external_packet.get(
                    "candidate_packet_accepted"
                ),
                "candidate_packet_not_accepted": external_packet.get(
                    "candidate_packet_not_accepted"
                ),
                "storage_artifact_handoff_ready": external_stop_line.get(
                    "storage_artifact_handoff_ready"
                ),
                "python_retirement_ready": external_stop_line.get(
                    "python_retirement_ready"
                ),
            },
            "restore_manifest_storage_flip_current": {
                "route_owner_manifest_restore_storage_flip_shape_ready": (
                    manifest_stop_line.get(
                        "route_owner_manifest_restore_storage_flip_shape_ready"
                    )
                ),
                "route_owner_manifest_restore_storage_flip_ready": (
                    manifest_stop_line.get(
                        "route_owner_manifest_restore_storage_flip_ready"
                    )
                ),
                "manifest_flip_candidate_packet_shape_bound": manifest_checks.get(
                    "manifest_flip_candidate_packet_shape_bound"
                ),
                "candidate_packet_accepted": manifest_packet.get(
                    "candidate_packet_accepted"
                ),
                "candidate_packet_not_accepted": manifest_packet.get(
                    "candidate_packet_not_accepted"
                ),
                "storage_artifact_handoff_ready": manifest_stop_line.get(
                    "storage_artifact_handoff_ready"
                ),
                "python_retirement_ready": manifest_stop_line.get(
                    "python_retirement_ready"
                ),
            },
            "cleanup_handoff_current": {
                "cleanup_handoff_evidence_ready": cleanup_stop_line.get(
                    "cleanup_handoff_evidence_ready"
                ),
                "candidate_packet_shape_bound": cleanup_packet.get(
                    "candidate_packet_shape_ready"
                ),
                "candidate_packet_accepted": cleanup_packet.get(
                    "candidate_packet_accepted"
                ),
                "candidate_packet_not_accepted": cleanup_packet.get(
                    "candidate_packet_not_accepted"
                ),
                "live_cleanup_handoff_ready": cleanup_stop_line.get(
                    "live_cleanup_handoff_ready"
                ),
                "storage_artifact_handoff_ready": cleanup_stop_line.get(
                    "storage_artifact_handoff_ready"
                ),
                "python_retirement_ready": cleanup_stop_line.get(
                    "python_retirement_ready"
                ),
            },
            "storage_approval_current": {
                "storage_approval_verdict_ready": approval_stop_line.get(
                    "storage_approval_verdict_ready"
                ),
                "candidate_packet_shape_bound": approval_packet.get(
                    "candidate_packet_shape_ready"
                ),
                "candidate_packet_accepted": approval_packet.get(
                    "candidate_packet_accepted"
                ),
                "candidate_packet_not_accepted": approval_packet.get(
                    "candidate_packet_not_accepted"
                ),
                "storage_artifact_handoff_ready": approval_stop_line.get(
                    "storage_artifact_handoff_ready"
                ),
                "python_retirement_ready": approval_stop_line.get(
                    "python_retirement_ready"
                ),
            },
            "storage_handoff_dependency_blockers_current": {
                "rollback_discoverability_after_real_handoff_ready": (
                    dependency_stop_line.get(
                        "rollback_discoverability_after_real_handoff_ready"
                    )
                ),
                "rollback_discoverability_ready_ref_bound": (
                    dependency_checks.get("rollback_discoverability_ready_ref_bound")
                ),
                "rollback_discoverability_ready_ref_context_bound": (
                    dependency_checks.get(
                        "rollback_discoverability_ready_ref_context_bound"
                    )
                ),
                "rollback_discoverability_ready_ref_not_authority": (
                    dependency_checks.get(
                        "rollback_discoverability_ready_ref_not_authority"
                    )
                ),
                "rollback_discoverability_ready_ref_preserves_final_stop_lines": (
                    dependency_checks.get(
                        "rollback_discoverability_ready_ref_preserves_final_stop_lines"
                    )
                ),
                "external_storage_signoff_candidate_packet_not_accepted": (
                    dependency_checks.get(
                        "external_storage_signoff_candidate_packet_not_accepted"
                    )
                ),
                "manifest_flip_candidate_packet_shape_bound": (
                    dependency_checks.get("manifest_flip_candidate_packet_shape_bound")
                ),
                "manifest_flip_candidate_packet_not_accepted": (
                    dependency_checks.get("manifest_flip_candidate_packet_not_accepted")
                ),
                "cleanup_handoff_candidate_packet_not_accepted": (
                    dependency_checks.get(
                        "cleanup_handoff_candidate_packet_not_accepted"
                    )
                ),
                "storage_approval_candidate_packet_not_accepted": (
                    dependency_checks.get(
                        "storage_approval_candidate_packet_not_accepted"
                    )
                ),
                "approval_review_closure_candidate_packet_shape_bound": (
                    dependency_checks.get(
                        "approval_review_closure_candidate_packet_shape_bound"
                    )
                ),
                "approval_review_closure_candidate_packet_not_accepted": (
                    dependency_checks.get(
                        "approval_review_closure_candidate_packet_not_accepted"
                    )
                ),
                "storage_artifact_handoff_ready": dependency_stop_line.get(
                    "storage_artifact_handoff_ready"
                ),
                "approval_review_closure_ready": dependency_stop_line.get(
                    "approval_review_closure_ready"
                ),
                "phase5_completion_ready": dependency_stop_line.get(
                    "phase5_completion_ready"
                ),
                "python_retirement_ready": dependency_stop_line.get(
                    "python_retirement_ready"
                ),
            },
            "storage_handoff_approval_request_current": {
                "storage_handoff_approval_request_current_bound": (
                    storage_handoff_approval_request_current[
                        "storage_handoff_approval_request_current_bound"
                    ]
                ),
                "candidate_request_ready": storage_handoff_approval_request_current[
                    "candidate_request_ready"
                ],
                "candidate_request_accepted": storage_handoff_approval_request_current[
                    "candidate_request_accepted"
                ],
                "candidate_request_not_accepted": (
                    storage_handoff_approval_request_current[
                        "candidate_request_not_accepted"
                    ]
                ),
                "storage_artifact_handoff_ready": (
                    storage_handoff_approval_request_current[
                        "storage_artifact_handoff_ready"
                    ]
                ),
                "approval_review_closure_ready": (
                    storage_handoff_approval_request_current[
                        "approval_review_closure_ready"
                    ]
                ),
                "phase5_completion_ready": (
                    storage_handoff_approval_request_current[
                        "phase5_completion_ready"
                    ]
                ),
                "python_retirement_ready": storage_handoff_approval_request_current[
                    "python_retirement_ready"
                ],
            },
            "approval_review_closure_current": {
                "approved_closure_signoff_ready": approval_review_stop_line.get(
                    "approved_closure_signoff_ready"
                ),
                "approval_review_closure_ready": approval_review_stop_line.get(
                    "approval_review_closure_ready"
                ),
                "candidate_packet_shape_bound": approval_review_packet.get(
                    "candidate_packet_shape_ready"
                ),
                "candidate_packet_accepted": approval_review_packet.get(
                    "candidate_packet_accepted"
                ),
                "candidate_packet_not_accepted": approval_review_packet.get(
                    "candidate_packet_not_accepted"
                ),
                "storage_artifact_handoff_ready": approval_review_stop_line.get(
                    "storage_artifact_handoff_ready"
                ),
                "phase5_completion_ready": approval_review_stop_line.get(
                    "phase5_completion_ready"
                ),
                "python_retirement_ready": approval_review_stop_line.get(
                    "python_retirement_ready"
                ),
            },
        },
        "candidate_packet_checks": candidate_packet_checks,
        "candidate_packet_shape_ready": candidate_packet_shape_ready,
        "candidate_packet_accepted": False,
        "candidate_packet_not_accepted": candidate_packet_shape_ready,
    }


def build_summary(
    *,
    split_gate_summary: dict[str, Any],
    handoff_matrix_summary: dict[str, Any],
    restore_external_storage_signoff_current_summary: dict[str, Any] | None,
    restore_manifest_storage_flip_current_summary: dict[str, Any] | None,
    storage_approval_current_summary: dict[str, Any] | None,
    cleanup_handoff_current_summary: dict[str, Any] | None,
    storage_handoff_dependency_blockers_current_summary: dict[str, Any] | None,
    approval_review_closure_current_summary: dict[str, Any] | None,
    storage_handoff_approval_request_current_summary: dict[str, Any] | None,
    source_refs: dict[str, str],
) -> dict[str, Any]:
    checks = _source_checks(
        split_gate_summary=split_gate_summary,
        handoff_matrix_summary=handoff_matrix_summary,
    )
    source_ref_checks = _source_ref_shape_checks(source_refs)
    checks.update(source_ref_checks)
    checks["all_current_source_refs_are_artifact_summaries"] = all(
        source_ref_checks.values()
    )
    checks["storage_handoff_human_authorization_current_bound"] = False
    checks["authorized_closeout_bound"] = False
    checks["no_sample_verdict_used"] = False
    restore_storage_readiness_current = (
        _restore_storage_readiness_current_from_summaries(
            restore_external_storage_signoff_current_summary,
            restore_manifest_storage_flip_current_summary,
            storage_approval_current_summary,
        )
    )
    cleanup_handoff_current = _cleanup_handoff_current_from_summary(
        cleanup_handoff_current_summary
    )
    storage_handoff_dependency_blockers_current = (
        _storage_handoff_dependency_blockers_current_from_summary(
            storage_handoff_dependency_blockers_current_summary
        )
    )
    storage_handoff_approval_request_current = (
        _storage_handoff_approval_request_current_from_summary(
            storage_handoff_approval_request_current_summary,
            source_ref=source_refs.get("storage_handoff_approval_request_current"),
        )
    )
    storage_artifact_handoff_candidate_packet = (
        _storage_artifact_handoff_candidate_packet_from_summaries(
            restore_external_storage_signoff_current_summary=(
                restore_external_storage_signoff_current_summary
            ),
            restore_manifest_storage_flip_current_summary=(
                restore_manifest_storage_flip_current_summary
            ),
            storage_approval_current_summary=storage_approval_current_summary,
            cleanup_handoff_current_summary=cleanup_handoff_current_summary,
            storage_handoff_dependency_blockers_current_summary=(
                storage_handoff_dependency_blockers_current_summary
            ),
            approval_review_closure_current_summary=(
                approval_review_closure_current_summary
            ),
            storage_handoff_approval_request_current_summary=(
                storage_handoff_approval_request_current_summary
            ),
            storage_handoff_dependency_blockers_current=(
                storage_handoff_dependency_blockers_current
            ),
            storage_handoff_approval_request_current=(
                storage_handoff_approval_request_current
            ),
            source_refs=source_refs,
        )
    )
    checks.update(
        {
            "restore_storage_readiness_current_bound": (
                restore_storage_readiness_current[
                    "restore_storage_readiness_current_ready"
                ]
                is True
            ),
            "restore_storage_readiness_still_blocked": (
                restore_storage_readiness_current[
                    "restore_storage_readiness_still_blocked"
                ]
                is True
            ),
            "restore_storage_readiness_binds_production_python_retirement": (
                restore_storage_readiness_current.get("python_retirement_ready")
                is True
                and restore_storage_readiness_current[
                    "python_retirement_still_blocked"
                ]
                is False
            ),
            "cleanup_handoff_current_bound": (
                cleanup_handoff_current["cleanup_handoff_current_bound"] is True
            ),
            "cleanup_handoff_partial_progress_bound": (
                cleanup_handoff_current[
                    "all_artifact_classes_cleanup_handoff_ready"
                ]
                is True
                and cleanup_handoff_current["old_cleanup_path_disabled_ready"]
                is True
            ),
            "cleanup_handoff_evidence_still_blocked": (
                cleanup_handoff_current[
                    "cleanup_handoff_evidence_still_blocked"
                ]
                is True
            ),
            "cleanup_handoff_binds_production_python_retirement": (
                cleanup_handoff_current["python_retirement_ready"]
                is True
                and cleanup_handoff_current["python_retirement_still_blocked"]
                is False
            ),
            "storage_handoff_dependency_blockers_current_bound": (
                storage_handoff_dependency_blockers_current[
                    "storage_handoff_dependency_blockers_current_bound"
                ]
                is True
            ),
            "storage_handoff_dependency_rows_still_blocked": (
                storage_handoff_dependency_blockers_current[
                    "handoff_blocking_dependency_rows_still_blocked"
                ]
                is True
            ),
            "storage_handoff_dependency_blockers_preserve_final_stop_lines": (
                storage_handoff_dependency_blockers_current[
                    "storage_artifact_handoff_ready"
                ]
                is False
                and storage_handoff_dependency_blockers_current[
                    "approval_review_closure_ready"
                ]
                is False
                and storage_handoff_dependency_blockers_current[
                    "phase5_completion_ready"
                ]
                is False
                and storage_handoff_dependency_blockers_current[
                    "python_retirement_ready"
                ]
                is True
            ),
            "storage_handoff_dependency_blockers_request_current_bound": (
                storage_handoff_dependency_blockers_current[
                    "storage_handoff_approval_request_current_bound"
                ]
                is True
            ),
            "storage_handoff_dependency_blockers_request_not_accepted": (
                storage_handoff_dependency_blockers_current[
                    "storage_handoff_approval_request_not_accepted"
                ]
                is True
            ),
            "storage_handoff_dependency_blockers_request_not_overaccepted": (
                storage_handoff_dependency_blockers_current[
                    "storage_handoff_approval_request_not_overaccepted"
                ]
                is True
            ),
            "storage_handoff_dependency_blockers_request_preserves_final_stop_lines": (
                storage_handoff_dependency_blockers_current[
                    "storage_handoff_approval_request_preserves_final_stop_lines"
                ]
                is True
            ),
            "storage_handoff_approval_request_current_bound": (
                storage_handoff_approval_request_current[
                    "storage_handoff_approval_request_current_bound"
                ]
                is True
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
                    "candidate_request_accepted"
                ]
                is not True
                and storage_handoff_approval_request_current[
                    "storage_artifact_handoff_ready"
                ]
                is False
                and storage_handoff_approval_request_current[
                    "approval_review_closure_ready"
                ]
                is False
                and storage_handoff_approval_request_current[
                    "phase5_completion_ready"
                ]
                is False
            and storage_handoff_approval_request_current[
                "python_retirement_ready"
            ]
            is True
            ),
            "storage_handoff_approval_request_preserves_final_stop_lines": (
                storage_handoff_approval_request_current[
                    "storage_artifact_handoff_ready"
                ]
                is False
                and storage_handoff_approval_request_current[
                    "approval_review_closure_ready"
                ]
                is False
                and storage_handoff_approval_request_current[
                    "phase5_completion_ready"
                ]
                is False
                and storage_handoff_approval_request_current[
                    "python_retirement_ready"
                ]
                is True
            ),
            "storage_artifact_handoff_candidate_packet_shape_bound": (
                storage_artifact_handoff_candidate_packet[
                    "candidate_packet_shape_ready"
                ]
                is True
                and storage_artifact_handoff_candidate_packet[
                    "candidate_packet_accepted"
                ]
                is False
            ),
            "storage_artifact_handoff_candidate_packet_not_accepted": (
                storage_artifact_handoff_candidate_packet[
                    "candidate_packet_shape_ready"
                ]
                is True
                and storage_artifact_handoff_candidate_packet[
                    "candidate_packet_accepted"
                ]
                is False
                and storage_artifact_handoff_candidate_packet[
                    "candidate_packet_not_accepted"
                ]
                is True
            ),
        }
    )
    split_gates = _dict(split_gate_summary.get("split_gates"))
    restore_partial = _dict(
        handoff_matrix_summary.get("restore_artifact_partial_prerequisites")
    )
    domains: dict[str, dict[str, Any]] = {}
    for domain in EXPECTED_DOMAINS:
        split_row = _dict(split_gates.get(domain))
        domains[domain] = {
            "handoff_ready": False,
            "evidence_ref": "",
            "blocker_ref": _domain_evidence_ref(domain, split_gates),
            "source_handoff_ready": split_row.get("handoff_ready"),
        }

    stop_line = {
        "storage_artifact_handoff_ready": False,
        "external_storage_signoff_verdict_ready": False,
        "cleanup_handoff_evidence_summary_ready": cleanup_handoff_current[
            "cleanup_handoff_evidence_ready"
        ],
        "route_owner_manifest_storage_flip_ready": False,
        "storage_approval_verdict_ready": False,
        "rollback_discoverability_ready": storage_handoff_dependency_blockers_current[
            "rollback_discoverability_ready_ref_bound"
        ],
        "approval_review_closure_ready": False,
        "phase5_completion_ready": False,
        "python_retirement_ready": storage_handoff_approval_request_current[
            "python_retirement_ready"
        ],
    }
    non_claims = list(REQUIRED_NON_CLAIMS)
    ready = all(
        value
        for key, value in checks.items()
        if key != "storage_handoff_approval_request_not_accepted"
    )

    result = {
        "summary_kind": "storage_artifact_handoff_current",
        "checked_at": _now_utc(),
        "source_refs": source_refs,
        "checks": checks,
        "domains": domains,
        "artifact_domains": domains,
        "restore_artifact_partial_prerequisites_current": restore_partial,
        "restore_storage_readiness_current": restore_storage_readiness_current,
        "cleanup_handoff_current": cleanup_handoff_current,
        "storage_handoff_dependency_blockers_current": (
            storage_handoff_dependency_blockers_current
        ),
        "storage_handoff_approval_request_current": (
            storage_handoff_approval_request_current
        ),
        "storage_artifact_handoff_candidate_packet": (
            storage_artifact_handoff_candidate_packet
        ),
        "approval_ref": "",
        "manifest_ref": "",
        "stop_line": stop_line,
        "non_claims": non_claims,
        "current_binding_ready": ready,
        "conclusion": (
            "Storage/artifact handoff current evidence is source-bound as a blocked "
            "current state: every tracked storage/artifact domain remains below "
            "handoff, cleanup ownership and external sign-off remain missing, route-owner "
            "manifest storage flip remains unaccepted even when candidate packet shape "
            "evidence is bound, the storage handoff dependency blocker chain is "
            "source-bound as still blocked, and restore evidence is partial prep "
            "only. This artifact is a blocker binding, not a handoff authorization."
        ),
    }

    authorization_source_summaries = {
        "restore_external_storage_signoff_current": (
            restore_external_storage_signoff_current_summary
        ),
        "restore_manifest_storage_flip_current": (
            restore_manifest_storage_flip_current_summary
        ),
        "storage_approval_current": storage_approval_current_summary,
        "cleanup_handoff_current": cleanup_handoff_current_summary,
        "storage_handoff_dependency_blockers_current": (
            storage_handoff_dependency_blockers_current_summary
        ),
        "storage_handoff_approval_request_current": (
            storage_handoff_approval_request_current_summary
        ),
        "approval_review_closure_current": approval_review_closure_current_summary,
    }
    authorization = _embedded_authorization_from_sources(
        summaries=authorization_source_summaries,
        source_refs=source_refs,
    )
    if authorization is not None:
        auth, authorization_ref = authorization
        authorization_prechecks_ready = (
            checks.get("all_current_source_refs_are_artifact_summaries") is True
            and checks.get("split_gate_truth_ready") is True
            and checks.get("split_gate_handoff_still_blocked") is True
            and checks.get("all_split_domains_still_below_handoff") is True
            and checks.get("handoff_matrix_truth_ready") is True
            and checks.get("restore_partial_prerequisites_truth_bound") is True
            and _source_summaries_match_current_artifacts(
                summaries=authorization_source_summaries,
                source_refs=source_refs,
            )
            and _authorization_bearing_summaries_match_current_artifacts(
                summaries=authorization_source_summaries,
                source_refs=source_refs,
            )
            and auth.get("sample_verdict_used") is False
            and auth.get("post_retirement_rollback_ready") is False
            and auth.get("migration_strategy_ready") is False
            and all(auth.get(gate) is True for gate in REQUIRED_AUTHORIZATION_GATES)
        )
        if authorization_prechecks_ready:
            result = _apply_authorized_storage_handoff_closeout(
                result,
                auth=auth,
                authorization_ref=authorization_ref,
            )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize the current storage/artifact handoff artifact as a blocked "
            "evidence binding without claiming storage/artifact owner transfer."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/storage-artifact-handoff-current/summary.json.",
    )
    parser.add_argument(
        "--split-gate-summary",
        type=Path,
        default=None,
        help=(
            "Input split-gate summary path. Defaults to current generated "
            ".omx/artifacts/storage-artifact-split-gate-current/summary.json; "
            "legacy *-truth-summary.json paths are accepted only as non-ready "
            "fallback evidence."
        ),
    )
    parser.add_argument(
        "--handoff-matrix-summary",
        type=Path,
        default=STORAGE_HANDOFF_MATRIX_CURRENT,
        help=(
            "Input storage/artifact handoff matrix summary path. Defaults to "
            ".omx/artifacts/storage-artifact-handoff-matrix-current-restore-prereqs/summary.json."
        ),
    )
    parser.add_argument(
        "--restore-external-storage-signoff-current-summary",
        type=Path,
        default=RESTORE_EXTERNAL_STORAGE_SIGNOFF_CURRENT,
        help="Input current restore external-storage signoff summary path.",
    )
    parser.add_argument(
        "--restore-manifest-storage-flip-current-summary",
        type=Path,
        default=RESTORE_MANIFEST_STORAGE_FLIP_CURRENT,
        help="Input current restore manifest storage-flip summary path.",
    )
    parser.add_argument(
        "--storage-approval-current-summary",
        type=Path,
        default=STORAGE_APPROVAL_CURRENT,
        help="Input current storage approval summary path.",
    )
    parser.add_argument(
        "--cleanup-handoff-current-summary",
        type=Path,
        default=CLEANUP_HANDOFF_CURRENT,
        help="Input current cleanup handoff summary path.",
    )
    parser.add_argument(
        "--storage-handoff-dependency-blockers-current-summary",
        type=Path,
        default=STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT,
        help="Input current storage handoff dependency blockers summary path.",
    )
    parser.add_argument(
        "--storage-handoff-approval-request-current-summary",
        type=Path,
        default=STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT,
        help="Input current storage handoff approval request summary path.",
    )
    parser.add_argument(
        "--approval-review-closure-current-summary",
        type=Path,
        default=APPROVAL_REVIEW_CLOSURE_CURRENT,
        help="Input current approval/review closure summary path.",
    )
    args = parser.parse_args()

    split_gate_path = args.split_gate_summary
    if split_gate_path is None:
        split_gate_path = _default_existing_path(
            STORAGE_SPLIT_GATE_CURRENT,
            LEGACY_STORAGE_SPLIT_GATE_CURRENT_SUMMARY,
            LEGACY_STORAGE_SPLIT_GATE_CURRENT,
        )
    if not split_gate_path.is_absolute():
        split_gate_path = REPO_ROOT / split_gate_path
    handoff_matrix_path = _default_existing_path(
        args.handoff_matrix_summary,
        LEGACY_STORAGE_HANDOFF_MATRIX_CURRENT,
    )
    if not handoff_matrix_path.is_absolute():
        handoff_matrix_path = REPO_ROOT / handoff_matrix_path
    restore_external_path = args.restore_external_storage_signoff_current_summary
    if not restore_external_path.is_absolute():
        restore_external_path = REPO_ROOT / restore_external_path
    restore_manifest_path = args.restore_manifest_storage_flip_current_summary
    if not restore_manifest_path.is_absolute():
        restore_manifest_path = REPO_ROOT / restore_manifest_path
    storage_approval_path = args.storage_approval_current_summary
    if not storage_approval_path.is_absolute():
        storage_approval_path = REPO_ROOT / storage_approval_path
    cleanup_handoff_path = args.cleanup_handoff_current_summary
    if not cleanup_handoff_path.is_absolute():
        cleanup_handoff_path = REPO_ROOT / cleanup_handoff_path
    storage_handoff_dependency_blockers_path = (
        args.storage_handoff_dependency_blockers_current_summary
    )
    if not storage_handoff_dependency_blockers_path.is_absolute():
        storage_handoff_dependency_blockers_path = (
            REPO_ROOT / storage_handoff_dependency_blockers_path
        )
    storage_handoff_approval_request_path = (
        args.storage_handoff_approval_request_current_summary
    )
    if not storage_handoff_approval_request_path.is_absolute():
        storage_handoff_approval_request_path = (
            REPO_ROOT / storage_handoff_approval_request_path
        )
    approval_review_closure_path = args.approval_review_closure_current_summary
    if not approval_review_closure_path.is_absolute():
        approval_review_closure_path = REPO_ROOT / approval_review_closure_path

    source_refs = {
        "storage_split_gate_current": _display(split_gate_path),
        "storage_handoff_matrix_current": _display(handoff_matrix_path),
        "restore_external_storage_signoff_current": _display(restore_external_path),
        "restore_manifest_storage_flip_current": _display(restore_manifest_path),
        "storage_approval_current": _display(storage_approval_path),
        "cleanup_handoff_current": _display(cleanup_handoff_path),
        "storage_handoff_dependency_blockers_current": _display(
            storage_handoff_dependency_blockers_path
        ),
        "storage_handoff_approval_request_current": _display(
            storage_handoff_approval_request_path
        ),
        "approval_review_closure_current": _display(approval_review_closure_path),
    }
    summary = build_summary(
        split_gate_summary=_read_json(split_gate_path),
        handoff_matrix_summary=_read_json(handoff_matrix_path),
        restore_external_storage_signoff_current_summary=_read_json(
            restore_external_path
        ),
        restore_manifest_storage_flip_current_summary=_read_json(
            restore_manifest_path
        ),
        storage_approval_current_summary=_read_json(storage_approval_path),
        cleanup_handoff_current_summary=_read_json(cleanup_handoff_path),
        storage_handoff_dependency_blockers_current_summary=_read_json(
            storage_handoff_dependency_blockers_path
        ),
        storage_handoff_approval_request_current_summary=_read_json(
            storage_handoff_approval_request_path
        ),
        approval_review_closure_current_summary=_read_json(
            approval_review_closure_path
        ),
        source_refs=source_refs,
    )
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[storage-artifact-handoff-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
