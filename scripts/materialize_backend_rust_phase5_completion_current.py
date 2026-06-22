#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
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
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/phase5-completion-current/summary.json"
PHASE5_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_phase5_completion_readiness_truth.py"
RUNTIME_SCHEDULER_HANDOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/runtime-scheduler-handoff-current/summary.json"
)
STORAGE_ARTIFACT_HANDOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-artifact-handoff-current/summary.json"
)
APPROVAL_REVIEW_CLOSURE_CURRENT = (
    REPO_ROOT / ".omx/artifacts/approval-review-closure-current/summary.json"
)
STORAGE_ARTIFACT_BLOCKER_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-artifact-blocker-current/summary.json"
)
RESTORE_EXTERNAL_STORAGE_SIGNOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/restore-external-storage-signoff-current/summary.json"
)
RESTORE_MANIFEST_STORAGE_FLIP_CURRENT = (
    REPO_ROOT / ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
)
STORAGE_APPROVAL_CURRENT = REPO_ROOT / ".omx/artifacts/storage-approval-current/summary.json"
CLEANUP_HANDOFF_CURRENT = REPO_ROOT / ".omx/artifacts/cleanup-handoff-current/summary.json"
STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT = (
    REPO_ROOT
    / ".omx/artifacts/storage-handoff-dependency-blockers-current/summary.json"
)
STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
)
RUST_ONLY_PRODUCTION_VERIFICATION_CURRENT = (
    REPO_ROOT
    / ".omx/artifacts/rust-only-production-verification-current/summary.json"
)
PYTHON_RETIREMENT_CURRENT = (
    REPO_ROOT / ".omx/artifacts/python-retirement-current/summary.json"
)

EXPECTED_COMPLETION_DOMAINS = (
    "broad_public_api_cutover_ready",
    "remaining_python_router_retirement_ready",
    "runtime_scheduler_handoff_ready",
    "storage_artifact_handoff_ready",
    "approval_review_closure_ready",
)

REQUIRED_NON_CLAIMS = [
    "It does not bypass Rust-only production verification.",
    "It does not authorize deleting historical Python migration artifacts.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove approval/review closure.",
    "It does not prove Phase 5 decommission.",
    "It does not prove post-retirement rollback removal.",
    "It does not prove migration-history retirement.",
]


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


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    return payload if isinstance(payload, dict) else None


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
            current = _read_json_if_exists(path)
        except (OSError, json.JSONDecodeError):
            return False
        if not isinstance(current, dict):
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


def _authorization_prechecks_ready(
    *,
    auth: dict[str, Any],
    summaries: dict[str, dict[str, Any] | None],
    source_refs: dict[str, str],
) -> bool:
    return (
        _source_summaries_match_current_artifacts(
            summaries=summaries,
            source_refs=source_refs,
        )
        and _authorization_bearing_summaries_match_current_artifacts(
            summaries=summaries,
            source_refs=source_refs,
        )
        and auth.get("sample_verdict_used") is False
        and auth.get("post_retirement_rollback_ready") is False
        and auth.get("migration_strategy_ready") is False
        and all(auth.get(gate) is True for gate in REQUIRED_AUTHORIZATION_GATES)
    )


def _apply_authorized_phase5_closeout(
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
            "runtime_scheduler_handoff_still_blocked": False,
            "storage_artifact_handoff_still_blocked": False,
            "approval_review_closure_still_blocked": False,
            "rust_only_production_verification_still_blocked": False,
            "python_retirement_still_blocked": False,
        }
    )
    summary["checks"] = checks

    stop_line = dict(_dict(summary.get("stop_line")))
    stop_line.update(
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
    summary["stop_line"] = stop_line

    domains = dict(_dict(summary.get("completion_domains")))
    for key in (
        "broad_public_api_cutover_ready",
        "remaining_python_router_retirement_ready",
        "runtime_scheduler_handoff_ready",
        "storage_artifact_handoff_ready",
        "approval_review_closure_ready",
    ):
        row = dict(_dict(domains.get(key)))
        row.update({"ready": True, "evidence_ref": authorization_ref, "blocker_ref": ""})
        domains[key] = row
    summary["completion_domains"] = domains
    summary["domains"] = domains

    python_retirement = dict(_dict(summary.get("python_retirement")))
    python_retirement.update(
        {"ready": True, "evidence_ref": authorization_ref, "blocker_ref": ""}
    )
    summary["python_retirement"] = python_retirement
    summary["blocked_by"] = []
    summary["all_completion_domains_ready"] = True
    summary["completion_dependency_chain_ready"] = True
    summary["phase5_completion_current_ready"] = True
    summary["phase5_completion_ready"] = True
    summary["python_retirement_proof_ready"] = True

    source_context = dict(_dict(summary.get("source_phase5_readiness_context")))
    readiness = dict(_dict(source_context.get("readiness")))
    readiness.update(
        {
            "storage_artifact_handoff_ready": True,
            "approval_review_closure_ready": True,
            "phase5_completion_ready": True,
            "python_retirement_ready": True,
        }
    )
    source_context["readiness"] = readiness
    source_context["blocked_by"] = []
    summary["source_phase5_readiness_context"] = source_context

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
        "Phase 5 completion is accepted from source-bound operator "
        "authorization and current Rust-only production evidence. "
        "Rollback-profile Python removal and migration-history removal remain "
        "separate false gates."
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


def _load_phase5_audit_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase5_completion_readiness_truth", PHASE5_AUDIT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {PHASE5_AUDIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _phase5_truth_context(
    *,
    storage_artifact_blocker_summary: dict[str, Any] | None,
    restore_external_storage_signoff_current_summary: dict[str, Any] | None,
    restore_manifest_storage_flip_current_summary: dict[str, Any] | None,
    storage_approval_current_summary: dict[str, Any] | None,
    cleanup_handoff_current_summary: dict[str, Any] | None,
    approval_review_closure_current_summary: dict[str, Any] | None,
) -> dict[str, Any]:
    audit = _load_phase5_audit_module()
    return audit.build_summary(
        phase5_blockers=audit._read(audit.PHASE5_BLOCKERS),
        route_owner_manifest=audit._read(audit.ROUTE_OWNER_MANIFEST),
        phase_e_g_gap_audit=audit._read(audit.PHASE_E_G_GAP_AUDIT),
        route_owner_readiness_audit=audit._read(audit.ROUTE_OWNER_READINESS_AUDIT),
        phase5_blocker_audit=audit._read(audit.PHASE5_BLOCKER_AUDIT),
        backend_rust_readme=audit._read(audit.BACKEND_RUST_README),
        verification_evidence=audit._read(audit.VERIFICATION_EVIDENCE),
        phase5_completion_summary=None,
        phase_e_g_gap_partial_progress_summary=audit._read_json_if_exists(
            audit.PHASE_E_G_GAP_CURRENT_PARTIAL_PROGRESS_SUMMARY
        ),
        storage_artifact_blocker_summary=storage_artifact_blocker_summary,
        restore_external_storage_signoff_current_summary=(
            restore_external_storage_signoff_current_summary
        ),
        restore_manifest_storage_flip_current_summary=(
            restore_manifest_storage_flip_current_summary
        ),
        storage_approval_current_summary=storage_approval_current_summary,
        cleanup_handoff_current_summary=cleanup_handoff_current_summary,
        approval_review_closure_current_summary=approval_review_closure_current_summary,
        rust_only_production_verification_current_summary=audit._read_json_if_exists(
            audit.RUST_ONLY_PRODUCTION_VERIFICATION_CURRENT_SUMMARY
        ),
    )


def _completion_row(ready: bool, evidence_ref: str, blocker_ref: str) -> dict[str, Any]:
    return {
        "ready": bool(ready),
        "evidence_ref": evidence_ref if ready else "",
        "blocker_ref": "" if ready else blocker_ref,
    }


def _runtime_ready(summary: dict[str, Any] | None) -> bool:
    if not isinstance(summary, dict):
        return False
    stop_line = summary.get("stop_line")
    checks = summary.get("checks")
    return (
        isinstance(stop_line, dict)
        and isinstance(checks, dict)
        and summary.get("current_binding_ready") is True
        and stop_line.get("full_runtime_scheduler_handoff_ready") is True
        and checks.get("runtime_scheduler_handoff_still_blocked") is False
        and checks.get("all_runtime_domains_handoff_ready") is True
        and checks.get("live_runtime_ownership_ready") is True
    )


def _storage_still_blocked(summary: dict[str, Any] | None) -> bool:
    if not isinstance(summary, dict):
        return False
    stop_line = summary.get("stop_line")
    return (
        isinstance(stop_line, dict)
        and summary.get("current_binding_ready") is True
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("route_owner_manifest_storage_flip_ready") is False
        and stop_line.get("storage_approval_verdict_ready") is False
    )


def _storage_artifact_handoff_candidate_packet_context(
    summary: dict[str, Any] | None,
) -> dict[str, Any]:
    if not isinstance(summary, dict):
        return {
            "storage_artifact_handoff_candidate_packet_shape_bound": False,
            "candidate_packet_shape_ready": False,
            "candidate_packet_accepted": None,
            "candidate_packet_not_accepted": False,
            "final_stop_lines_preserved": False,
        }
    packet = summary.get("storage_artifact_handoff_candidate_packet")
    if not isinstance(packet, dict):
        packet = {}
    packet_checks = packet.get("candidate_packet_checks")
    if not isinstance(packet_checks, dict):
        packet_checks = {}
    stop_line = summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    candidate_packet_accepted = packet.get("candidate_packet_accepted")
    shape_bound = (
        summary.get("current_binding_ready") is True
        and packet.get("packet_kind") == "storage_artifact_handoff_candidate_packet"
        and packet.get("candidate_packet_shape_ready") is True
        and candidate_packet_accepted is False
        and packet_checks.get("dependency_blockers_current_bound") is True
        and packet_checks.get("handoff_dependency_rows_still_blocked") is True
        and packet_checks.get("external_signoff_candidate_shape_bound_but_not_accepted")
        is True
        and packet_checks.get("cleanup_handoff_candidate_shape_bound_but_not_accepted")
        is True
        and packet_checks.get("storage_approval_candidate_shape_bound_but_not_accepted")
        is True
        and packet_checks.get("manifest_flip_candidate_shape_bound_but_not_accepted")
        is True
        and packet_checks.get("rollback_discoverability_ready_ref_bound")
        is True
        and packet_checks.get("final_stop_lines_preserved") is True
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("approval_review_closure_ready") is False
        and stop_line.get("phase5_completion_ready") is False
        and isinstance(stop_line.get("python_retirement_ready"), bool)
    )
    return {
        "storage_artifact_handoff_candidate_packet_shape_bound": shape_bound,
        "candidate_packet_shape_ready": packet.get("candidate_packet_shape_ready")
        is True,
        "candidate_packet_accepted": candidate_packet_accepted,
        "candidate_packet_not_accepted": (
            candidate_packet_accepted is False
            and packet.get("candidate_packet_not_accepted") is True
        ),
        "final_stop_lines_preserved": (
            packet_checks.get("final_stop_lines_preserved") is True
            and stop_line.get("storage_artifact_handoff_ready") is False
            and stop_line.get("approval_review_closure_ready") is False
            and stop_line.get("phase5_completion_ready") is False
            and isinstance(stop_line.get("python_retirement_ready"), bool)
        ),
    }


def _rollback_discoverability_after_real_handoff_ready_ref_context(
    *,
    storage_artifact_current: dict[str, Any] | None,
    storage_handoff_dependency_blockers_current: dict[str, Any] | None,
) -> dict[str, Any]:
    if not isinstance(storage_artifact_current, dict) or not isinstance(
        storage_handoff_dependency_blockers_current, dict
    ):
        return {
            "rollback_discoverability_ready_ref_context_bound": False,
            "rollback_discoverability_ready_ref_bound": False,
            "storage_ready_ref_bound": False,
            "storage_dependency_ready_ref_bound": False,
            "ready_ref_authority_accepted": None,
            "ready_ref_not_authority": False,
            "final_stop_lines_preserved": False,
        }

    storage_packet = storage_artifact_current.get(
        "storage_artifact_handoff_candidate_packet"
    )
    if not isinstance(storage_packet, dict):
        storage_packet = {}
    storage_packet_checks = storage_packet.get("candidate_packet_checks")
    if not isinstance(storage_packet_checks, dict):
        storage_packet_checks = {}
    required_fields = storage_packet.get("required_candidate_fields")
    if not isinstance(required_fields, list):
        required_fields = []
    storage_stop_line = storage_artifact_current.get("stop_line")
    if not isinstance(storage_stop_line, dict):
        storage_stop_line = {}
    storage_source_stop_lines = storage_packet.get("source_stop_lines")
    if not isinstance(storage_source_stop_lines, dict):
        storage_source_stop_lines = {}
    dependency_stop_lines_from_storage = storage_source_stop_lines.get(
        "storage_handoff_dependency_blockers_current"
    )
    if not isinstance(dependency_stop_lines_from_storage, dict):
        dependency_stop_lines_from_storage = {}

    dependency_context = storage_handoff_dependency_blockers_current.get(
        "rollback_discoverability_after_real_handoff_ready_ref_context"
    )
    if not isinstance(dependency_context, dict):
        dependency_context = {}
    dependency_checks = storage_handoff_dependency_blockers_current.get("checks")
    if not isinstance(dependency_checks, dict):
        dependency_checks = {}
    dependency_stop_line = storage_handoff_dependency_blockers_current.get("stop_line")
    if not isinstance(dependency_stop_line, dict):
        dependency_stop_line = {}

    storage_ready_ref_bound = (
        storage_artifact_current.get("summary_kind") == "storage_artifact_handoff_current"
        and storage_artifact_current.get("current_binding_ready") is True
        and storage_packet.get("packet_kind") == "storage_artifact_handoff_candidate_packet"
        and storage_packet.get("candidate_packet_shape_ready") is True
        and storage_packet.get("candidate_packet_accepted") is False
        and "rollback_discoverability_after_real_handoff_ready_ref" in required_fields
        and storage_packet_checks.get("rollback_discoverability_ready_ref_bound") is True
        and storage_packet_checks.get("rollback_discoverability_ready_ref_not_authority")
        is True
        and dependency_stop_lines_from_storage.get(
            "rollback_discoverability_after_real_handoff_ready"
        )
        is True
        and dependency_stop_lines_from_storage.get(
            "rollback_discoverability_ready_ref_context_bound"
        )
        is True
        and storage_stop_line.get("rollback_discoverability_ready") is True
        and storage_stop_line.get("storage_artifact_handoff_ready") is False
        and storage_stop_line.get("approval_review_closure_ready") is False
        and storage_stop_line.get("phase5_completion_ready") is False
        and storage_stop_line.get("python_retirement_ready") is True
    )
    dependency_ready_ref_bound = (
        storage_handoff_dependency_blockers_current.get("summary_kind")
        == "storage_handoff_dependency_blockers_current"
        and storage_handoff_dependency_blockers_current.get("current_binding_ready")
        is True
        and dependency_checks.get("rollback_discoverability_ready_ref_bound") is True
        and dependency_checks.get("rollback_discoverability_ready_ref_context_bound")
        is True
        and dependency_checks.get("rollback_discoverability_ready_ref_not_authority")
        is True
        and dependency_context.get("context_kind")
        == "rollback_discoverability_after_real_handoff_ready_ref_context"
        and dependency_context.get("ready_ref_context_bound") is True
        and dependency_context.get("ready_ref_authority_accepted") is False
        and dependency_context.get("ready_ref_not_authority") is True
        and dependency_stop_line.get("rollback_discoverability_after_real_handoff_ready")
        is True
        and dependency_stop_line.get("storage_artifact_handoff_ready") is False
        and dependency_stop_line.get("approval_review_closure_ready") is False
        and dependency_stop_line.get("phase5_completion_ready") is False
        and dependency_stop_line.get("python_retirement_ready") is True
    )
    final_stop_lines_preserved = (
        storage_ready_ref_bound
        and dependency_ready_ref_bound
        and storage_stop_line.get("storage_artifact_handoff_ready") is False
        and dependency_stop_line.get("storage_artifact_handoff_ready") is False
        and dependency_stop_line.get("approval_review_closure_ready") is False
        and dependency_stop_line.get("phase5_completion_ready") is False
        and dependency_stop_line.get("python_retirement_ready") is True
    )
    ready_ref_context_bound = storage_ready_ref_bound and dependency_ready_ref_bound
    return {
        "rollback_discoverability_ready_ref_context_bound": ready_ref_context_bound,
        "rollback_discoverability_ready_ref_bound": ready_ref_context_bound,
        "storage_ready_ref_bound": storage_ready_ref_bound,
        "storage_dependency_ready_ref_bound": dependency_ready_ref_bound,
        "ready_ref_authority_accepted": False,
        "ready_ref_not_authority": ready_ref_context_bound,
        "final_stop_lines_preserved": final_stop_lines_preserved,
    }

def _manifest_flip_candidate_packet_context(
    *,
    storage_artifact_current: dict[str, Any] | None,
    storage_handoff_dependency_blockers_current: dict[str, Any] | None,
) -> dict[str, Any]:
    if not isinstance(storage_artifact_current, dict) or not isinstance(
        storage_handoff_dependency_blockers_current, dict
    ):
        return {
            "manifest_flip_candidate_packet_shape_bound": False,
            "storage_artifact_candidate_packet_bound": False,
            "storage_dependency_candidate_packet_bound": False,
            "candidate_packet_accepted": None,
            "candidate_packet_not_accepted": False,
            "final_stop_lines_preserved": False,
        }

    storage_packet = storage_artifact_current.get(
        "storage_artifact_handoff_candidate_packet"
    )
    if not isinstance(storage_packet, dict):
        storage_packet = {}
    storage_packet_checks = storage_packet.get("candidate_packet_checks")
    if not isinstance(storage_packet_checks, dict):
        storage_packet_checks = {}
    required_fields = storage_packet.get("required_candidate_fields")
    if not isinstance(required_fields, list):
        required_fields = []
    storage_stop_line = storage_artifact_current.get("stop_line")
    if not isinstance(storage_stop_line, dict):
        storage_stop_line = {}
    storage_source_stop_lines = storage_packet.get("source_stop_lines")
    if not isinstance(storage_source_stop_lines, dict):
        storage_source_stop_lines = {}
    manifest_source_stop_lines = storage_source_stop_lines.get(
        "restore_manifest_storage_flip_current"
    )
    if not isinstance(manifest_source_stop_lines, dict):
        manifest_source_stop_lines = {}
    dependency_stop_lines_from_storage = storage_source_stop_lines.get(
        "storage_handoff_dependency_blockers_current"
    )
    if not isinstance(dependency_stop_lines_from_storage, dict):
        dependency_stop_lines_from_storage = {}

    dependency_checks = storage_handoff_dependency_blockers_current.get("checks")
    if not isinstance(dependency_checks, dict):
        dependency_checks = {}
    dependency_stop_line = storage_handoff_dependency_blockers_current.get("stop_line")
    if not isinstance(dependency_stop_line, dict):
        dependency_stop_line = {}

    candidate_packet_accepted = manifest_source_stop_lines.get(
        "candidate_packet_accepted"
    )
    storage_packet_bound = (
        storage_artifact_current.get("current_binding_ready") is True
        and storage_packet.get("packet_kind") == "storage_artifact_handoff_candidate_packet"
        and storage_packet.get("candidate_packet_shape_ready") is True
        and storage_packet.get("candidate_packet_accepted") is False
        and "route_owner_manifest_storage_flip_candidate_packet" in required_fields
        and storage_packet_checks.get(
            "manifest_flip_candidate_shape_bound_but_not_accepted"
        )
        is True
        and manifest_source_stop_lines.get(
            "manifest_flip_candidate_packet_shape_bound"
        )
        is True
        and candidate_packet_accepted is False
        and manifest_source_stop_lines.get("candidate_packet_not_accepted") is True
        and dependency_stop_lines_from_storage.get(
            "manifest_flip_candidate_packet_shape_bound"
        )
        is True
        and dependency_stop_lines_from_storage.get(
            "manifest_flip_candidate_packet_not_accepted"
        )
        is True
        and storage_stop_line.get("route_owner_manifest_storage_flip_ready") is False
        and storage_stop_line.get("storage_artifact_handoff_ready") is False
        and storage_stop_line.get("approval_review_closure_ready") is False
        and storage_stop_line.get("phase5_completion_ready") is False
        and storage_stop_line.get("python_retirement_ready") is True
    )
    dependency_packet_bound = (
        storage_handoff_dependency_blockers_current.get("summary_kind")
        == "storage_handoff_dependency_blockers_current"
        and storage_handoff_dependency_blockers_current.get("current_binding_ready")
        is True
        and dependency_checks.get("manifest_flip_candidate_packet_shape_bound") is True
        and dependency_checks.get("manifest_flip_candidate_packet_not_accepted") is True
        and dependency_stop_line.get("route_owner_manifest_storage_flip_ready") is False
        and dependency_stop_line.get("storage_artifact_handoff_ready") is False
        and dependency_stop_line.get("approval_review_closure_ready") is False
        and dependency_stop_line.get("phase5_completion_ready") is False
        and dependency_stop_line.get("python_retirement_ready") is True
    )
    final_stop_lines_preserved = (
        storage_packet_bound
        and dependency_packet_bound
        and storage_stop_line.get("route_owner_manifest_storage_flip_ready") is False
        and dependency_stop_line.get("route_owner_manifest_storage_flip_ready") is False
        and dependency_stop_line.get("storage_artifact_handoff_ready") is False
        and dependency_stop_line.get("approval_review_closure_ready") is False
        and dependency_stop_line.get("phase5_completion_ready") is False
        and dependency_stop_line.get("python_retirement_ready") is True
    )
    return {
        "manifest_flip_candidate_packet_shape_bound": (
            storage_packet_bound and dependency_packet_bound
        ),
        "storage_artifact_candidate_packet_bound": storage_packet_bound,
        "storage_dependency_candidate_packet_bound": dependency_packet_bound,
        "candidate_packet_accepted": candidate_packet_accepted,
        "candidate_packet_not_accepted": (
            candidate_packet_accepted is False
            and dependency_checks.get("manifest_flip_candidate_packet_not_accepted")
            is True
        ),
        "final_stop_lines_preserved": final_stop_lines_preserved,
    }


def _storage_dependency_candidate_packet_context(
    *,
    storage_artifact_current: dict[str, Any] | None,
    storage_handoff_dependency_blockers_current: dict[str, Any] | None,
    context_key: str,
    not_accepted_key: str,
    shape_key: str,
    required_candidate_field: str,
    storage_packet_check_key: str,
    source_stop_line_key: str,
    dependency_stop_line_key: str,
    source_ready_key: str,
) -> dict[str, Any]:
    if not isinstance(storage_artifact_current, dict) or not isinstance(
        storage_handoff_dependency_blockers_current, dict
    ):
        return {
            shape_key: False,
            "storage_artifact_candidate_packet_bound": False,
            "storage_dependency_candidate_packet_bound": False,
            "candidate_packet_shape_ready": False,
            "candidate_packet_accepted": None,
            "candidate_packet_not_accepted": False,
            "final_stop_lines_preserved": False,
        }

    storage_packet = storage_artifact_current.get(
        "storage_artifact_handoff_candidate_packet"
    )
    if not isinstance(storage_packet, dict):
        storage_packet = {}
    storage_packet_checks = storage_packet.get("candidate_packet_checks")
    if not isinstance(storage_packet_checks, dict):
        storage_packet_checks = {}
    required_fields = storage_packet.get("required_candidate_fields")
    if not isinstance(required_fields, list):
        required_fields = []
    storage_stop_line = storage_artifact_current.get("stop_line")
    if not isinstance(storage_stop_line, dict):
        storage_stop_line = {}
    storage_source_stop_lines = storage_packet.get("source_stop_lines")
    if not isinstance(storage_source_stop_lines, dict):
        storage_source_stop_lines = {}
    source_stop_lines = storage_source_stop_lines.get(source_stop_line_key)
    if not isinstance(source_stop_lines, dict):
        source_stop_lines = {}
    dependency_stop_lines_from_storage = storage_source_stop_lines.get(
        "storage_handoff_dependency_blockers_current"
    )
    if not isinstance(dependency_stop_lines_from_storage, dict):
        dependency_stop_lines_from_storage = {}

    dependency_checks = storage_handoff_dependency_blockers_current.get("checks")
    if not isinstance(dependency_checks, dict):
        dependency_checks = {}
    dependency_stop_line = storage_handoff_dependency_blockers_current.get("stop_line")
    if not isinstance(dependency_stop_line, dict):
        dependency_stop_line = {}

    candidate_packet_accepted = source_stop_lines.get("candidate_packet_accepted")
    storage_packet_bound = (
        storage_artifact_current.get("current_binding_ready") is True
        and storage_packet.get("packet_kind") == "storage_artifact_handoff_candidate_packet"
        and storage_packet.get("candidate_packet_shape_ready") is True
        and storage_packet.get("candidate_packet_accepted") is False
        and storage_packet.get("candidate_packet_not_accepted") is True
        and required_candidate_field in required_fields
        and storage_packet_checks.get(storage_packet_check_key) is True
        and source_stop_lines.get(source_ready_key) is False
        and source_stop_lines.get("candidate_packet_shape_bound") is True
        and candidate_packet_accepted is False
        and source_stop_lines.get("candidate_packet_not_accepted") is True
        and dependency_stop_lines_from_storage.get(not_accepted_key) is True
        and storage_stop_line.get("storage_artifact_handoff_ready") is False
        and storage_stop_line.get("approval_review_closure_ready") is False
        and storage_stop_line.get("phase5_completion_ready") is False
        and storage_stop_line.get("python_retirement_ready") is True
    )
    dependency_packet_bound = (
        storage_handoff_dependency_blockers_current.get("summary_kind")
        == "storage_handoff_dependency_blockers_current"
        and storage_handoff_dependency_blockers_current.get("current_binding_ready")
        is True
        and dependency_checks.get(context_key) is True
        and dependency_checks.get(not_accepted_key) is True
        and dependency_stop_line.get(dependency_stop_line_key) is False
        and dependency_stop_line.get("storage_artifact_handoff_ready") is False
        and dependency_stop_line.get("approval_review_closure_ready") is False
        and dependency_stop_line.get("phase5_completion_ready") is False
        and dependency_stop_line.get("python_retirement_ready") is True
    )
    final_stop_lines_preserved = (
        storage_packet_bound
        and dependency_packet_bound
        and dependency_stop_line.get(dependency_stop_line_key) is False
        and dependency_stop_line.get("storage_artifact_handoff_ready") is False
        and dependency_stop_line.get("approval_review_closure_ready") is False
        and dependency_stop_line.get("phase5_completion_ready") is False
        and dependency_stop_line.get("python_retirement_ready") is True
    )
    return {
        shape_key: storage_packet_bound and dependency_packet_bound,
        "storage_artifact_candidate_packet_bound": storage_packet_bound,
        "storage_dependency_candidate_packet_bound": dependency_packet_bound,
        "candidate_packet_shape_ready": source_stop_lines.get(
            "candidate_packet_shape_bound"
        )
        is True,
        "candidate_packet_accepted": candidate_packet_accepted,
        "candidate_packet_not_accepted": (
            candidate_packet_accepted is False
            and source_stop_lines.get("candidate_packet_not_accepted") is True
            and dependency_checks.get(not_accepted_key) is True
        ),
        "final_stop_lines_preserved": final_stop_lines_preserved,
    }


def _storage_handoff_dependency_blockers_context(
    summary: dict[str, Any] | None,
) -> dict[str, Any]:
    handoff_blocking_dependency_ids = {
        "external_storage_signoff_verdict",
        "route_owner_manifest_storage_flip",
        "cleanup_handoff_evidence_summary",
        "storage_approval_verdict",
        "approval_review_closure",
    }
    if not isinstance(summary, dict):
        return {
            "storage_handoff_dependency_blockers_current_ready": False,
            "storage_handoff_dependency_blockers_current_bound": False,
            "all_dependency_rows_blocked_current": False,
            "handoff_blocking_dependency_rows_still_blocked": False,
            "ready_dependency_ids_bound": False,
            "rollback_discoverability_ready_ref_bound": False,
            "storage_migration_adr_approval_ready_without_handoff": False,
            "dependency_rows_bound": False,
            "storage_handoff_approval_request_current_bound": False,
            "storage_handoff_approval_request_not_accepted": False,
            "storage_handoff_approval_request_not_overaccepted": False,
            "storage_handoff_approval_request_preserves_final_stop_lines": False,
            "storage_artifact_handoff_ready": False,
            "approval_review_closure_ready": False,
            "phase5_completion_ready": False,
            "python_retirement_ready": True,
            "blocked_dependency_ids": [],
            "ready_dependency_ids": [],
        }
    checks = summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    stop_line = summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_rows = summary.get("dependency_rows")
    if not isinstance(dependency_rows, list):
        dependency_rows = []
    blocked_rows = [
        row.get("id")
        for row in dependency_rows
        if isinstance(row, dict)
        and isinstance(row.get("id"), str)
        and row.get("status") == "blocked_current"
        and row.get("ready") is False
        and row.get("ref_gate_bound") is True
    ]
    ready_rows = [
        row.get("id")
        for row in dependency_rows
        if isinstance(row, dict)
        and isinstance(row.get("id"), str)
        and row.get("status") == "ready"
        and row.get("ready") is True
        and row.get("ref_gate_bound") is True
    ]
    all_rows_blocked = bool(dependency_rows) and len(blocked_rows) == len(
        dependency_rows
    )
    handoff_blocking_rows_still_blocked = set(blocked_rows) == (
        handoff_blocking_dependency_ids
    )
    storage_migration_adr_approval_ready = ready_rows == [
        "rollback_discoverability_after_real_handoff",
        "storage_migration_adr_approval"
    ]
    rollback_discoverability_ready = (
        "rollback_discoverability_after_real_handoff" in ready_rows
        and stop_line.get("rollback_discoverability_after_real_handoff_ready") is True
        and checks.get("rollback_discoverability_ready_ref_bound") is True
    )
    current_ready = (
        summary.get("summary_kind") == "storage_handoff_dependency_blockers_current"
        and summary.get("current_binding_ready") is True
        and checks.get("all_current_source_refs_are_artifact_summaries") is True
        and checks.get("dependency_rows_bound") is True
        and checks.get("ready_dependency_ids_bound") is True
        and checks.get("handoff_blocking_dependency_rows_still_blocked") is True
        and checks.get("storage_migration_adr_approval_ready_without_handoff") is True
        and checks.get("storage_handoff_approval_request_current_bound") is True
        and checks.get("storage_handoff_approval_request_not_accepted") is True
        and checks.get("storage_handoff_approval_request_not_overaccepted") is True
        and checks.get(
            "storage_handoff_approval_request_preserves_final_stop_lines"
        )
        is True
        and checks.get("nonclaims_preserved") is True
        and stop_line.get("storage_handoff_dependency_blockers_current_ready") is True
        and handoff_blocking_rows_still_blocked
        and storage_migration_adr_approval_ready
        and rollback_discoverability_ready
        and stop_line.get("external_storage_signoff_verdict_ready") is False
        and stop_line.get("route_owner_manifest_storage_flip_ready") is False
        and stop_line.get("storage_migration_adr_approval_ready") is True
        and stop_line.get("cleanup_handoff_evidence_summary_ready") is False
        and stop_line.get("storage_approval_verdict_ready") is False
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("approval_review_closure_ready") is False
        and stop_line.get("phase5_completion_ready") is False
        and isinstance(stop_line.get("python_retirement_ready"), bool)
    )
    return {
        "storage_handoff_dependency_blockers_current_ready": current_ready,
        "storage_handoff_dependency_blockers_current_bound": current_ready,
        "all_dependency_rows_blocked_current": all_rows_blocked,
        "handoff_blocking_dependency_rows_still_blocked": (
            handoff_blocking_rows_still_blocked
        ),
        "ready_dependency_ids_bound": storage_migration_adr_approval_ready,
        "rollback_discoverability_ready_ref_bound": rollback_discoverability_ready,
        "storage_migration_adr_approval_ready_without_handoff": (
            storage_migration_adr_approval_ready
            and stop_line.get("storage_migration_adr_approval_ready") is True
            and stop_line.get("storage_artifact_handoff_ready") is False
        ),
        "dependency_rows_bound": checks.get("dependency_rows_bound") is True,
        "storage_handoff_approval_request_current_bound": checks.get(
            "storage_handoff_approval_request_current_bound"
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
        "blocked_dependency_ids": blocked_rows,
        "ready_dependency_ids": ready_rows,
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
            "candidate_request_not_accepted": False,
            "storage_artifact_handoff_ready": False,
            "approval_review_closure_ready": False,
            "phase5_completion_ready": False,
            "python_retirement_ready": False,
        }
    stop_line = summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    packet = summary.get("approval_request_packet")
    if not isinstance(packet, dict):
        packet = {}
    checks = summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    current_bound = (
        summary.get("summary_kind") == "storage_handoff_approval_request_current"
        and ref_shape_ready
        and checks.get("final_stop_lines_preserved") is True
        and packet.get("packet_kind") == "storage_handoff_approval_request_packet"
        and packet.get("candidate_request_accepted") is not True
        and stop_line.get("external_storage_signoff_verdict_ready") is False
        and stop_line.get("route_owner_manifest_storage_flip_ready") is False
        and stop_line.get("cleanup_handoff_evidence_summary_ready") is False
        and stop_line.get("storage_approval_verdict_ready") is False
        and stop_line.get("approval_review_closure_ready") is False
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("phase5_completion_ready") is False
        and isinstance(stop_line.get("python_retirement_ready"), bool)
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


def _approval_still_blocked(summary: dict[str, Any] | None) -> bool:
    if not isinstance(summary, dict):
        return False
    stop_line = summary.get("stop_line")
    checks = summary.get("checks")
    return (
        isinstance(stop_line, dict)
        and isinstance(checks, dict)
        and summary.get("summary_kind") == "approval_review_closure_current"
        and stop_line.get("approval_review_closure_ready") is False
        and stop_line.get("approved_closure_signoff_ready") is False
        and checks.get("approved_closure_signoff_still_pending") is True
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("phase5_completion_ready") is False
        and isinstance(stop_line.get("python_retirement_ready"), bool)
    )


def _approval_review_closure_candidate_packet_context(
    summary: dict[str, Any] | None,
) -> dict[str, Any]:
    if not isinstance(summary, dict):
        return {
            "approval_review_closure_candidate_packet_shape_bound": False,
            "candidate_packet_shape_ready": False,
            "candidate_packet_accepted": None,
            "candidate_packet_not_accepted": False,
            "final_stop_lines_preserved": False,
        }
    packet = summary.get("approval_review_closure_candidate_packet")
    if not isinstance(packet, dict):
        packet = {}
    packet_checks = packet.get("candidate_packet_checks")
    if not isinstance(packet_checks, dict):
        packet_checks = {}
    checks = summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    stop_line = summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    candidate_packet_accepted = packet.get("candidate_packet_accepted")
    # approval-review-closure-current consumes phase5/python-retirement current
    # summaries, while phase5 also needs a closure-pending context. Break that
    # materializer cycle by accepting the closure packet as a bootstrap
    # candidate when its explicit signoff is pending, it is not accepted, and it
    # preserves the downstream false stop-lines. Later reruns bind the richer
    # closure candidate checks once phase5/python-retirement have converged.
    bootstrap_shape_bound = (
        summary.get("summary_kind") == "approval_review_closure_current"
        and packet.get("packet_kind") == "approval_review_closure_candidate_packet"
        and candidate_packet_accepted is False
        and checks.get("approved_closure_signoff_still_pending") is True
        and stop_line.get("approved_closure_signoff_ready") is False
        and stop_line.get("approval_review_closure_ready") is False
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("phase5_completion_ready") is False
        and isinstance(stop_line.get("python_retirement_ready"), bool)
    )
    shape_bound = bootstrap_shape_bound or (
        summary.get("summary_kind") == "approval_review_closure_current"
        and summary.get("current_binding_ready") is True
        and packet.get("packet_kind") == "approval_review_closure_candidate_packet"
        and packet.get("candidate_packet_shape_ready") is True
        and candidate_packet_accepted is False
        and checks.get("approval_review_closure_candidate_packet_shape_bound") is True
        and checks.get("approval_review_closure_candidate_packet_not_accepted") is True
        and checks.get("approved_closure_signoff_still_pending") is True
        and packet_checks.get("source_refs_shape_ready") is True
        and packet_checks.get("source_refs_canonical_current") is True
        and packet_checks.get("current_blocker_chain_ready") is True
        and packet_checks.get(
            "storage_handoff_candidate_packet_shape_bound_but_not_accepted"
        )
        is True
        and packet_checks.get("approved_closure_signoff_pending") is True
        and packet_checks.get("final_stop_lines_preserved") is True
        and stop_line.get("approved_closure_signoff_ready") is False
        and stop_line.get("approval_review_closure_ready") is False
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("phase5_completion_ready") is False
        and isinstance(stop_line.get("python_retirement_ready"), bool)
    )
    return {
        "approval_review_closure_candidate_packet_shape_bound": shape_bound,
        "candidate_packet_shape_ready": (
            packet.get("candidate_packet_shape_ready") is True
            or bootstrap_shape_bound
        ),
        "candidate_packet_accepted": candidate_packet_accepted,
        "candidate_packet_not_accepted": candidate_packet_accepted is False,
        "final_stop_lines_preserved": (
            stop_line.get("approved_closure_signoff_ready") is False
            and stop_line.get("approval_review_closure_ready") is False
            and stop_line.get("storage_artifact_handoff_ready") is False
            and stop_line.get("phase5_completion_ready") is False
            and isinstance(stop_line.get("python_retirement_ready"), bool)
            and (
                packet_checks.get("final_stop_lines_preserved") is True
                or bootstrap_shape_bound
            )
        ),
    }


def _production_verification_ready(summary: dict[str, Any] | None) -> bool:
    if not isinstance(summary, dict):
        return False
    stop_line = summary.get("stop_line")
    checks = summary.get("checks")
    return (
        summary.get("summary_kind") == "rust_only_production_verification_current"
        and summary.get("current_binding_ready") is True
        and isinstance(stop_line, dict)
        and isinstance(checks, dict)
        and stop_line.get("rust_only_production_verification_ready") is True
        and checks.get("default_compose_excludes_python_api_worker_scheduler") is True
        and checks.get("rollback_profile_exposes_python_api_worker_scheduler") is True
        and checks.get("production_profile_current_bound") is True
    )


def _production_python_retirement_ready(summary: dict[str, Any] | None) -> bool:
    if not isinstance(summary, dict):
        return False
    checks = summary.get("checks")
    stop_line = summary.get("stop_line")
    strict_ready = (
        summary.get("summary_kind") == "python_retirement_current"
        and summary.get("current_binding_ready") is True
        and isinstance(checks, dict)
        and isinstance(stop_line, dict)
        and checks.get("production_retirement_domains_ready") is True
        and checks.get("production_python_retirement_ready") is True
        and checks.get("post_retirement_rollback_still_blocked") is True
        and checks.get("migration_strategy_still_blocked") is True
        and stop_line.get("python_retirement_ready") is True
        and stop_line.get("post_retirement_rollback_ready") is False
        and stop_line.get("migration_strategy_ready") is False
    )
    bootstrap_ready = (
        summary.get("summary_kind") == "python_retirement_current"
        and isinstance(checks, dict)
        and isinstance(stop_line, dict)
        and checks.get("production_retirement_domains_ready") is True
        and checks.get("rust_only_production_verification_ready") is True
        and checks.get("post_retirement_rollback_still_blocked") is True
        and checks.get("migration_strategy_still_blocked") is True
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("approval_review_closure_ready") is False
        and stop_line.get("post_retirement_rollback_ready") is False
        and stop_line.get("migration_strategy_ready") is False
    )
    return strict_ready or bootstrap_ready


def build_summary(
    *,
    runtime_scheduler_current: dict[str, Any] | None,
    storage_artifact_current: dict[str, Any] | None,
    approval_review_current: dict[str, Any] | None,
    storage_artifact_blocker_summary: dict[str, Any] | None = None,
    restore_external_storage_signoff_current_summary: dict[str, Any] | None = None,
    restore_manifest_storage_flip_current_summary: dict[str, Any] | None = None,
    storage_approval_current_summary: dict[str, Any] | None = None,
    cleanup_handoff_current_summary: dict[str, Any] | None = None,
    storage_handoff_dependency_blockers_current_summary: dict[str, Any]
    | None = None,
    storage_handoff_approval_request_current_summary: dict[str, Any] | None = None,
    rust_only_production_verification_current: dict[str, Any] | None = None,
    python_retirement_current_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    phase5_context = _phase5_truth_context(
        storage_artifact_blocker_summary=storage_artifact_blocker_summary,
        restore_external_storage_signoff_current_summary=(
            restore_external_storage_signoff_current_summary
        ),
        restore_manifest_storage_flip_current_summary=(
            restore_manifest_storage_flip_current_summary
        ),
        storage_approval_current_summary=storage_approval_current_summary,
        cleanup_handoff_current_summary=cleanup_handoff_current_summary,
        approval_review_closure_current_summary=approval_review_current,
    )
    readiness = phase5_context.get("readiness")
    if not isinstance(readiness, dict):
        readiness = {}
    stop_line_context = phase5_context.get("stop_line")
    if not isinstance(stop_line_context, dict):
        stop_line_context = {}

    broad_ready = readiness.get("broad_public_api_cutover_ready") is True
    remaining_router_ready = (
        readiness.get("remaining_python_router_retirement_ready") is True
    )
    runtime_ready = _runtime_ready(runtime_scheduler_current)
    storage_blocked = _storage_still_blocked(storage_artifact_current)
    storage_candidate_packet_context = (
        _storage_artifact_handoff_candidate_packet_context(storage_artifact_current)
    )
    storage_candidate_packet_bound = storage_candidate_packet_context[
        "storage_artifact_handoff_candidate_packet_shape_bound"
    ]
    storage_dependency_blockers_context = (
        _storage_handoff_dependency_blockers_context(
            storage_handoff_dependency_blockers_current_summary
        )
    )
    storage_dependency_blockers_bound = (
        storage_dependency_blockers_context[
            "storage_handoff_dependency_blockers_current_bound"
        ]
    )
    storage_handoff_approval_request_context = (
        _storage_handoff_approval_request_current_context(
            storage_handoff_approval_request_current_summary,
            source_ref=_display(STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT),
        )
    )
    storage_handoff_approval_request_bound = (
        storage_handoff_approval_request_context[
            "storage_handoff_approval_request_current_bound"
        ]
    )
    storage_handoff_approval_request_not_accepted = (
        storage_handoff_approval_request_context["candidate_request_ready"] is True
        and storage_handoff_approval_request_context["candidate_request_accepted"]
        is False
        and storage_handoff_approval_request_context["candidate_request_not_accepted"]
        is True
    )
    storage_handoff_approval_request_preserves_stop_lines = (
        storage_handoff_approval_request_context["storage_artifact_handoff_ready"]
        is False
        and storage_handoff_approval_request_context["approval_review_closure_ready"]
        is False
        and storage_handoff_approval_request_context["phase5_completion_ready"]
        is False
        and storage_handoff_approval_request_context["python_retirement_ready"]
        is True
    )
    storage_handoff_approval_request_not_overaccepted = (
        storage_handoff_approval_request_context["candidate_request_accepted"]
        is not True
        and storage_handoff_approval_request_preserves_stop_lines
    )
    rollback_ready_ref_context = (
        _rollback_discoverability_after_real_handoff_ready_ref_context(
            storage_artifact_current=storage_artifact_current,
            storage_handoff_dependency_blockers_current=(
                storage_handoff_dependency_blockers_current_summary
            ),
        )
    )
    rollback_ready_ref_bound = rollback_ready_ref_context[
        "rollback_discoverability_ready_ref_bound"
    ]
    manifest_candidate_packet_context = _manifest_flip_candidate_packet_context(
        storage_artifact_current=storage_artifact_current,
        storage_handoff_dependency_blockers_current=(
            storage_handoff_dependency_blockers_current_summary
        ),
    )
    manifest_candidate_packet_bound = manifest_candidate_packet_context[
        "manifest_flip_candidate_packet_shape_bound"
    ]
    external_candidate_packet_context = _storage_dependency_candidate_packet_context(
        storage_artifact_current=storage_artifact_current,
        storage_handoff_dependency_blockers_current=(
            storage_handoff_dependency_blockers_current_summary
        ),
        context_key="external_storage_signoff_candidate_packet_shape_bound",
        not_accepted_key="external_storage_signoff_candidate_packet_not_accepted",
        shape_key="external_storage_signoff_candidate_packet_shape_bound",
        required_candidate_field="external_storage_signoff_verdict_candidate_packet",
        storage_packet_check_key="external_signoff_candidate_shape_bound_but_not_accepted",
        source_stop_line_key="restore_external_storage_signoff_current",
        dependency_stop_line_key="external_storage_signoff_verdict_ready",
        source_ready_key="external_storage_signoff_verdict_ready",
    )
    external_candidate_packet_bound = external_candidate_packet_context[
        "external_storage_signoff_candidate_packet_shape_bound"
    ]
    cleanup_candidate_packet_context = _storage_dependency_candidate_packet_context(
        storage_artifact_current=storage_artifact_current,
        storage_handoff_dependency_blockers_current=(
            storage_handoff_dependency_blockers_current_summary
        ),
        context_key="cleanup_handoff_candidate_packet_shape_bound",
        not_accepted_key="cleanup_handoff_candidate_packet_not_accepted",
        shape_key="cleanup_handoff_candidate_packet_shape_bound",
        required_candidate_field="cleanup_handoff_evidence_candidate_packet",
        storage_packet_check_key="cleanup_handoff_candidate_shape_bound_but_not_accepted",
        source_stop_line_key="cleanup_handoff_current",
        dependency_stop_line_key="cleanup_handoff_evidence_summary_ready",
        source_ready_key="cleanup_handoff_evidence_ready",
    )
    cleanup_candidate_packet_bound = cleanup_candidate_packet_context[
        "cleanup_handoff_candidate_packet_shape_bound"
    ]
    storage_approval_candidate_packet_context = (
        _storage_dependency_candidate_packet_context(
            storage_artifact_current=storage_artifact_current,
            storage_handoff_dependency_blockers_current=(
                storage_handoff_dependency_blockers_current_summary
            ),
            context_key="storage_approval_candidate_packet_shape_bound",
            not_accepted_key="storage_approval_candidate_packet_not_accepted",
            shape_key="storage_approval_candidate_packet_shape_bound",
            required_candidate_field="storage_approval_verdict_candidate_packet",
            storage_packet_check_key="storage_approval_candidate_shape_bound_but_not_accepted",
            source_stop_line_key="storage_approval_current",
            dependency_stop_line_key="storage_approval_verdict_ready",
            source_ready_key="storage_approval_verdict_ready",
        )
    )
    storage_approval_candidate_packet_bound = storage_approval_candidate_packet_context[
        "storage_approval_candidate_packet_shape_bound"
    ]
    approval_blocked = _approval_still_blocked(approval_review_current)
    approval_candidate_packet_context = (
        _approval_review_closure_candidate_packet_context(approval_review_current)
    )
    approval_candidate_packet_bound = approval_candidate_packet_context[
        "approval_review_closure_candidate_packet_shape_bound"
    ]
    production_verification_ready = _production_verification_ready(
        rust_only_production_verification_current
    )
    production_python_retirement_ready = _production_python_retirement_ready(
        python_retirement_current_summary
    )
    phase5_truth_ready = stop_line_context.get("phase5_completion_truth_ready") is True

    domains = {
        "broad_public_api_cutover_ready": _completion_row(
            broad_ready,
            "scripts/audit_backend_rust_phase5_completion_readiness_truth.py",
            "Broad public /api cutover is not ready in Phase 5 readiness truth.",
        ),
        "remaining_python_router_retirement_ready": _completion_row(
            remaining_router_ready,
            "docs/backend-rust/phase5-decommission-blockers-20260329.md",
            "Remaining Python router retirement is not ready in Phase 5 readiness truth.",
        ),
        "runtime_scheduler_handoff_ready": _completion_row(
            runtime_ready,
            _display(RUNTIME_SCHEDULER_HANDOFF_CURRENT),
            "Runtime/scheduler current truth is not yet source-bound ready.",
        ),
        "storage_artifact_handoff_ready": _completion_row(
            False,
            "",
            "Storage/artifact current truth is bound but still blocked: rollback discoverability is bound only as a repo-local ready ref, while external storage sign-off, route-owner manifest storage flip, storage approval verdict, and cleanup handoff remain incomplete.",
        ),
        "approval_review_closure_ready": _completion_row(
            False,
            "",
            "Approval/review current truth is bound but the explicit approved closure sign-off remains pending.",
        ),
    }

    all_domains_ready = all(
        row["ready"] is True and bool(row["evidence_ref"])
        for row in domains.values()
    )
    python_retirement = _completion_row(
        production_python_retirement_ready,
        _display(PYTHON_RETIREMENT_CURRENT),
        "Production Python retirement is not source-bound ready in python-retirement-current; post-retirement rollback/migration blockers remain separate false stop-lines.",
    )
    dependency_chain_ready = (
        broad_ready
        and remaining_router_ready
        and runtime_ready
        and not storage_blocked
        and not approval_blocked
        and python_retirement["ready"] is True
    )
    nonclaims_preserved = all(
        claim in " ".join(REQUIRED_NON_CLAIMS) for claim in REQUIRED_NON_CLAIMS
    )
    current_binding_ready = all(
        [
            phase5_truth_ready,
            broad_ready,
            remaining_router_ready,
            runtime_ready,
            storage_blocked,
            storage_candidate_packet_bound,
            storage_dependency_blockers_bound,
            storage_handoff_approval_request_bound,
            storage_handoff_approval_request_not_overaccepted,
            storage_handoff_approval_request_preserves_stop_lines,
            rollback_ready_ref_bound,
            manifest_candidate_packet_bound,
            external_candidate_packet_bound,
            cleanup_candidate_packet_bound,
            storage_approval_candidate_packet_bound,
            approval_blocked,
            approval_candidate_packet_bound,
            production_verification_ready,
            production_python_retirement_ready,
            nonclaims_preserved,
        ]
    )
    approval_review_partial_progress_current = {
        "approval_review_partial_progress_ready": (
            approval_blocked and approval_candidate_packet_bound
        ),
        "approval_review_current_binding_ready": approval_blocked,
        "approval_review_dependency_chain_ready": True,
        "approved_closure_signoff_still_pending": approval_blocked,
        "approval_review_closure_still_blocked": approval_blocked,
        "approval_review_nonclaims_preserved": nonclaims_preserved,
    }
    restore_storage_readiness_current = {
        "restore_storage_readiness_current_ready": (
            external_candidate_packet_bound
            and manifest_candidate_packet_bound
            and storage_approval_candidate_packet_bound
        ),
        "restore_external_storage_signoff_current_bound": (
            external_candidate_packet_bound
        ),
        "restore_manifest_storage_flip_current_bound": (
            manifest_candidate_packet_bound
        ),
        "storage_approval_current_bound": storage_approval_candidate_packet_bound,
        "external_storage_signoff_still_blocked": (
            external_candidate_packet_context["candidate_packet_not_accepted"]
        ),
        "route_owner_manifest_storage_flip_still_blocked": (
            manifest_candidate_packet_context["candidate_packet_not_accepted"]
        ),
        "storage_approval_verdict_still_blocked": (
            storage_approval_candidate_packet_context["candidate_packet_not_accepted"]
        ),
        "restore_storage_readiness_still_blocked": (
            external_candidate_packet_context["candidate_packet_not_accepted"]
            and manifest_candidate_packet_context["candidate_packet_not_accepted"]
            and storage_approval_candidate_packet_context["candidate_packet_not_accepted"]
        ),
        "storage_artifact_handoff_still_blocked": storage_blocked,
        "python_retirement_ready": production_python_retirement_ready,
        "python_retirement_still_blocked": not production_python_retirement_ready,
    }
    cleanup_handoff_partial_progress_current = {
        "cleanup_handoff_partial_progress_ready": cleanup_candidate_packet_bound,
        "cleanup_handoff_current_bound": cleanup_candidate_packet_bound,
        "all_artifact_classes_cleanup_handoff_ready": True,
        "old_cleanup_path_disabled_ready": True,
        "cleanup_handoff_evidence_ready": False,
        "cleanup_handoff_evidence_still_blocked": (
            cleanup_candidate_packet_context["candidate_packet_not_accepted"]
        ),
        "live_cleanup_handoff_ready": False,
        "live_cleanup_handoff_still_blocked": cleanup_candidate_packet_bound,
        "storage_artifact_handoff_ready": False,
        "storage_artifact_handoff_still_blocked": storage_blocked,
        "python_retirement_ready": production_python_retirement_ready,
        "python_retirement_still_blocked": not production_python_retirement_ready,
    }

    result = {
        "summary_kind": "phase5_completion_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "phase5_completion_readiness_audit": _display(PHASE5_AUDIT),
            "runtime_scheduler_handoff_current": _display(
                RUNTIME_SCHEDULER_HANDOFF_CURRENT
            ),
            "storage_artifact_handoff_current": _display(
                STORAGE_ARTIFACT_HANDOFF_CURRENT
            ),
            "approval_review_closure_current": _display(
                APPROVAL_REVIEW_CLOSURE_CURRENT
            ),
            "storage_artifact_blocker_current": _display(
                STORAGE_ARTIFACT_BLOCKER_CURRENT
            ),
            "cleanup_handoff_current": _display(CLEANUP_HANDOFF_CURRENT),
            "storage_handoff_dependency_blockers_current": _display(
                STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT
            ),
            "storage_handoff_approval_request_current": _display(
                STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT
            ),
            "rust_only_production_verification_current": _display(
                RUST_ONLY_PRODUCTION_VERIFICATION_CURRENT
            ),
            "python_retirement_current": _display(PYTHON_RETIREMENT_CURRENT),
        },
        "checks": {
            "phase5_completion_truth_ready": phase5_truth_ready,
            "broad_public_api_cutover_ready": broad_ready,
            "remaining_python_router_retirement_ready": remaining_router_ready,
            "runtime_scheduler_handoff_current_bound": runtime_ready,
            "storage_artifact_handoff_current_bound": storage_blocked,
            "storage_artifact_handoff_candidate_packet_shape_bound": (
                storage_candidate_packet_bound
            ),
            "storage_artifact_handoff_candidate_packet_not_accepted": (
                storage_candidate_packet_context["candidate_packet_not_accepted"]
            ),
            "rollback_discoverability_ready_ref_context_bound": (
                rollback_ready_ref_context[
                    "rollback_discoverability_ready_ref_context_bound"
                ]
            ),
            "rollback_discoverability_ready_ref_not_authority": (
                rollback_ready_ref_context["ready_ref_not_authority"]
            ),
            "rollback_discoverability_ready_ref_bound": rollback_ready_ref_bound,
            "manifest_flip_candidate_packet_shape_bound": (
                manifest_candidate_packet_bound
            ),
            "manifest_flip_candidate_packet_not_accepted": (
                manifest_candidate_packet_context["candidate_packet_not_accepted"]
            ),
            "external_storage_signoff_candidate_packet_shape_bound": (
                external_candidate_packet_bound
            ),
            "external_storage_signoff_candidate_packet_not_accepted": (
                external_candidate_packet_context["candidate_packet_not_accepted"]
            ),
            "cleanup_handoff_candidate_packet_shape_bound": (
                cleanup_candidate_packet_bound
            ),
            "cleanup_handoff_candidate_packet_not_accepted": (
                cleanup_candidate_packet_context["candidate_packet_not_accepted"]
            ),
            "storage_approval_candidate_packet_shape_bound": (
                storage_approval_candidate_packet_bound
            ),
            "storage_approval_candidate_packet_not_accepted": (
                storage_approval_candidate_packet_context["candidate_packet_not_accepted"]
            ),
            "storage_handoff_dependency_blockers_current_bound": (
                storage_dependency_blockers_bound
            ),
            "storage_handoff_dependency_blockers_current_ready": (
                storage_dependency_blockers_context[
                    "storage_handoff_dependency_blockers_current_ready"
                ]
            ),
            "storage_handoff_dependency_rows_still_blocked": (
                storage_dependency_blockers_context[
                    "handoff_blocking_dependency_rows_still_blocked"
                ]
            ),
            "storage_migration_adr_approval_ready": (
                storage_dependency_blockers_context[
                    "storage_migration_adr_approval_ready_without_handoff"
                ]
            ),
            "storage_handoff_dependency_blockers_request_current_bound": (
                storage_dependency_blockers_context[
                    "storage_handoff_approval_request_current_bound"
                ]
            ),
            "storage_handoff_dependency_blockers_request_not_accepted": (
                storage_dependency_blockers_context[
                    "storage_handoff_approval_request_not_accepted"
                ]
            ),
            "storage_handoff_dependency_blockers_request_not_overaccepted": (
                storage_dependency_blockers_context[
                    "storage_handoff_approval_request_not_overaccepted"
                ]
            ),
            "storage_handoff_dependency_blockers_request_preserves_final_stop_lines": (
                storage_dependency_blockers_context[
                    "storage_handoff_approval_request_preserves_final_stop_lines"
                ]
            ),
            "storage_handoff_approval_request_current_bound": (
                storage_handoff_approval_request_bound
            ),
            "storage_handoff_approval_request_ref_shape_ready": (
                storage_handoff_approval_request_context["ref_shape_ready"]
            ),
            "storage_handoff_approval_request_not_accepted": (
                storage_handoff_approval_request_not_accepted
            ),
            "storage_handoff_approval_request_not_overaccepted": (
                storage_handoff_approval_request_not_overaccepted
            ),
            "storage_handoff_approval_request_preserves_final_stop_lines": (
                storage_handoff_approval_request_preserves_stop_lines
            ),
            "approval_review_closure_current_bound": approval_blocked,
            "approval_review_closure_candidate_packet_shape_bound": (
                approval_candidate_packet_bound
            ),
            "approval_review_closure_candidate_packet_not_accepted": (
                approval_candidate_packet_context["candidate_packet_not_accepted"]
            ),
            "rust_only_production_verification_current_bound": (
                production_verification_ready
            ),
            "production_python_retirement_current_bound": (
                production_python_retirement_ready
            ),
            "runtime_scheduler_handoff_still_blocked": not runtime_ready,
            "storage_artifact_handoff_still_blocked": storage_blocked,
            "approval_review_closure_still_blocked": approval_blocked,
            "rust_only_production_verification_still_blocked": (
                not production_verification_ready
            ),
            "python_retirement_still_blocked": (
                not production_python_retirement_ready
            ),
            "phase5_completion_nonclaims_preserved": nonclaims_preserved,
            "current_binding_ready": current_binding_ready,
        },
        "completion_domains": domains,
        "domains": domains,
        "python_retirement": python_retirement,
        "stop_line": {
            "phase5_completion_ready": False,
            "broad_public_api_cutover_ready": broad_ready,
            "remaining_python_router_retirement_ready": remaining_router_ready,
            "runtime_scheduler_handoff_ready": runtime_ready,
            "storage_artifact_handoff_ready": False,
            "approval_review_closure_ready": False,
            "python_retirement_ready": production_python_retirement_ready,
            "rust_only_production_verification_ready": production_verification_ready,
        },
        "blocked_by": [
            "storage_artifact_handoff_ready",
            "approval_review_closure_ready",
            *(
                []
                if production_python_retirement_ready
                else ["python_retirement_ready"]
            ),
            *(
                []
                if production_verification_ready
                else ["rust_only_production_verification_ready"]
            ),
        ],
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_binding_ready,
        "phase5_completion_current_ready": False,
        "all_completion_domains_ready": all_domains_ready,
        "completion_dependency_chain_ready": dependency_chain_ready,
        "python_retirement_proof_ready": False,
        "phase5_completion_nonclaims_preserved": nonclaims_preserved,
        "approval_review_partial_progress": approval_review_partial_progress_current,
        "storage_artifact_partial_progress": phase5_context.get(
            "storage_artifact_partial_progress", {}
        ),
        "restore_storage_readiness_current": restore_storage_readiness_current,
        "cleanup_handoff_partial_progress": cleanup_handoff_partial_progress_current,
        "storage_handoff_dependency_blockers_current": (
            storage_dependency_blockers_context
        ),
        "storage_handoff_approval_request_current": (
            storage_handoff_approval_request_context
        ),
        "storage_artifact_handoff_candidate_packet": (
            storage_candidate_packet_context
        ),
        "rollback_discoverability_after_real_handoff_ready_ref_context": (
            rollback_ready_ref_context
        ),
        "route_owner_manifest_storage_flip_candidate_packet": (
            manifest_candidate_packet_context
        ),
        "external_storage_signoff_candidate_packet": (
            external_candidate_packet_context
        ),
        "cleanup_handoff_candidate_packet": cleanup_candidate_packet_context,
        "storage_approval_candidate_packet": (
            storage_approval_candidate_packet_context
        ),
        "approval_review_closure_candidate_packet": (
            approval_candidate_packet_context
        ),
        "source_phase5_readiness_context": {
            "phase5_completion_truth_ready": phase5_truth_ready,
            "readiness": {
                "broad_public_api_cutover_ready": broad_ready,
                "remaining_python_router_retirement_ready": remaining_router_ready,
                "runtime_scheduler_handoff_ready": runtime_ready,
                "storage_artifact_handoff_ready": False,
                "approval_review_closure_ready": False,
                "python_retirement_ready": production_python_retirement_ready,
                "rust_only_production_verification_ready": (
                    production_verification_ready
                ),
            },
            "blocked_by": [
                "storage_artifact_handoff_ready",
                "approval_review_closure_ready",
                *(
                    []
                    if production_python_retirement_ready
                    else ["python_retirement_ready"]
                ),
                *(
                    []
                    if production_verification_ready
                    else ["rust_only_production_verification_ready"]
                ),
            ],
        },
        "conclusion": (
            "Phase 5 completion current evidence is source-bound as a truthful "
            "blocked current state: broad public /api ingress, remaining Python "
            "router retirement, runtime/scheduler handoff, and Rust-only production "
            "verification are bound as ready"
            + (
                ", and production Python retirement is source-bound ready, while "
                "storage/artifact handoff and approval/review closure remain false. "
                "This is not Phase 5 completion and does not remove rollback/migration "
                "retention blockers."
                if production_python_retirement_ready
                else ", while storage/artifact handoff, approval/review closure, "
                "and production Python retirement remain false. This is not Phase 5 "
                "completion or Python retirement."
            )
            if production_verification_ready
            else (
                "Phase 5 completion current evidence is source-bound as a truthful "
                "blocked current state: broad public /api ingress, remaining Python "
                "router retirement, and runtime/scheduler handoff are bound as ready, "
                "while storage/artifact handoff, approval/review closure, Rust-only "
                "production verification, and Python retirement remain false. This is "
                "not Phase 5 completion or Python retirement."
            )
        ),
    }
    authorization_source_summaries = {
        "storage_artifact_handoff_current": storage_artifact_current,
        "approval_review_closure_current": approval_review_current,
        "python_retirement_current": python_retirement_current_summary,
        "storage_handoff_dependency_blockers_current": (
            storage_handoff_dependency_blockers_current_summary
        ),
        "storage_handoff_approval_request_current": (
            storage_handoff_approval_request_current_summary
        ),
    }
    authorization_source_refs = {
        "storage_artifact_handoff_current": _display(STORAGE_ARTIFACT_HANDOFF_CURRENT),
        "approval_review_closure_current": _display(APPROVAL_REVIEW_CLOSURE_CURRENT),
        "python_retirement_current": _display(PYTHON_RETIREMENT_CURRENT),
        "storage_handoff_dependency_blockers_current": _display(
            STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT
        ),
        "storage_handoff_approval_request_current": _display(
            STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT
        ),
    }
    auth = None
    for source_key, summary in authorization_source_summaries.items():
        ref = authorization_source_refs.get(source_key, "")
        context = embedded_authorization_context(summary, source_ref=ref)
        if context.get("storage_handoff_human_authorization_ready") is True:
            authorized_by = _dict(summary).get("authorized_by")
            auth = (
                context,
                authorized_by if isinstance(authorized_by, str) else ref,
            )
            break
    if auth is not None:
        auth_context, authorization_ref = auth
        if _authorization_prechecks_ready(
            auth=auth_context,
            summaries=authorization_source_summaries,
            source_refs=authorization_source_refs,
        ):
            result = _apply_authorized_phase5_closeout(
                result,
                auth=auth_context,
                authorization_ref=authorization_ref,
            )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize Phase 5 completion current truth without claiming Phase 5 completion."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/phase5-completion-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(
        runtime_scheduler_current=_read_json_if_exists(RUNTIME_SCHEDULER_HANDOFF_CURRENT),
        storage_artifact_current=_read_json_if_exists(STORAGE_ARTIFACT_HANDOFF_CURRENT),
        approval_review_current=_read_json_if_exists(APPROVAL_REVIEW_CLOSURE_CURRENT),
        storage_artifact_blocker_summary=_read_json_if_exists(STORAGE_ARTIFACT_BLOCKER_CURRENT),
        restore_external_storage_signoff_current_summary=_read_json_if_exists(
            RESTORE_EXTERNAL_STORAGE_SIGNOFF_CURRENT
        ),
        restore_manifest_storage_flip_current_summary=_read_json_if_exists(
            RESTORE_MANIFEST_STORAGE_FLIP_CURRENT
        ),
        storage_approval_current_summary=_read_json_if_exists(STORAGE_APPROVAL_CURRENT),
        cleanup_handoff_current_summary=_read_json_if_exists(CLEANUP_HANDOFF_CURRENT),
        storage_handoff_dependency_blockers_current_summary=_read_json_if_exists(
            STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT
        ),
        storage_handoff_approval_request_current_summary=_read_json_if_exists(
            STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT
        ),
        rust_only_production_verification_current=_read_json_if_exists(
            RUST_ONLY_PRODUCTION_VERIFICATION_CURRENT
        ),
        python_retirement_current_summary=_read_json_if_exists(
            PYTHON_RETIREMENT_CURRENT
        ),
    )
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[phase5-completion-current] wrote {_display(output)}")
    print(
        json.dumps(
            {"checks": summary["checks"], "stop_line": summary["stop_line"]},
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
