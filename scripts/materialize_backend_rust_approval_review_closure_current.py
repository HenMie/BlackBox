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
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/approval-review-closure-current/summary.json"
APPROVAL_REVIEW_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_approval_review_blocker_truth.py"
PHASE5_BLOCKERS = REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
PHASE_A_SIGNOFF_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_phase_a_signoff_scaffolds.py"
ROUTE_OWNER_READINESS_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py"
SHADOW_REVIEW_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_shadow_review_truth.py"
STORAGE_APPROVAL_READINESS_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_storage_approval_readiness_truth.py"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
STORAGE_ARTIFACT_HANDOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-artifact-handoff-current/summary.json"
)
PHASE5_COMPLETION_CURRENT = (
    REPO_ROOT / ".omx/artifacts/phase5-completion-current/summary.json"
)
PYTHON_RETIREMENT_CURRENT = (
    REPO_ROOT / ".omx/artifacts/python-retirement-current/summary.json"
)
STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-dependency-blockers-current/summary.json"
)

REQUIRED_NON_CLAIMS = [
    "It does not prove live shadow enablement.",
    "It does not prove broad public /api cutover.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove Phase 5 decommission.",
    "It does not prove post-retirement rollback removal.",
    "It does not prove migration-history retirement.",
    "It does not prove all Phase 5 blockers are closed.",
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
    if not isinstance(payload, dict):
        return None
    return payload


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
        _current_source_refs_are_artifact_summaries(source_refs)
        and _current_source_refs_are_canonical_current_artifacts(source_refs)
        and _source_summaries_match_current_artifacts(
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


def _apply_authorized_approval_review_closeout(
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
            "approved_closure_signoff_still_pending": False,
            "runtime_scheduler_handoff_still_blocked": False,
            "storage_artifact_handoff_still_blocked": False,
            "approval_review_closure_still_blocked": False,
            "phase5_completion_still_blocked": False,
            "python_retirement_still_blocked": False,
        }
    )
    summary["checks"] = checks

    stop_line = dict(_dict(summary.get("stop_line")))
    stop_line.update(
        {
            "approved_closure_signoff_ready": True,
            "approval_review_closure_ready": True,
            "runtime_scheduler_handoff_ready": True,
            "storage_artifact_handoff_ready": True,
            "phase5_completion_ready": True,
            "python_retirement_ready": True,
        }
    )
    summary["stop_line"] = stop_line
    summary["approval_review_closure_signoff"] = {
        "ready": True,
        "approver": "operator-ledger-authorization",
        "verdict": "approved",
        "evidence_ref": authorization_ref,
        "sample_verdict_used": False,
    }
    packet = dict(_dict(summary.get("approval_review_closure_candidate_packet")))
    packet.update(
        {
            "candidate_packet_accepted": True,
            "candidate_packet_not_accepted": False,
            "accepted_authorization_ref": authorization_ref,
        }
    )
    summary["approval_review_closure_candidate_packet"] = packet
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
        "Approval/review closure is accepted from source-bound operator "
        "authorization. Storage/artifact, Phase 5, and production Python "
        "retirement closeout are authorized while rollback-profile Python "
        "removal and migration-history removal remain separate false gates."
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


def _current_source_refs_are_artifact_summaries(
    source_refs: dict[str, str],
) -> bool:
    return all(
        _summary_ref_shape_ready(source_refs.get(key))
        for key in (
            "storage_artifact_handoff_current",
            "phase5_completion_current",
            "python_retirement_current",
            "storage_handoff_dependency_blockers_current",
        )
    )


def _canonical_current_source_refs() -> dict[str, str]:
    return {
        "storage_artifact_handoff_current": _display(STORAGE_ARTIFACT_HANDOFF_CURRENT),
        "phase5_completion_current": _display(PHASE5_COMPLETION_CURRENT),
        "python_retirement_current": _display(PYTHON_RETIREMENT_CURRENT),
        "storage_handoff_dependency_blockers_current": _display(
            STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT
        ),
    }


def _current_source_refs_are_canonical_current_artifacts(
    source_refs: dict[str, str],
) -> bool:
    expected = _canonical_current_source_refs()
    return all(source_refs.get(key) == expected[key] for key in expected)


def _phase5_current_ready_flag_is_false(phase5: dict[str, Any]) -> bool:
    return (
        phase5.get("phase5_completion_current_ready") is False
        or phase5.get("phase5_completion_ready") is False
    )


def _phase5_readiness_value(
    phase5: dict[str, Any],
    readiness: dict[str, Any],
    stop_line: dict[str, Any],
    key: str,
) -> Any:
    if key in readiness:
        return readiness.get(key)
    if key in stop_line:
        return stop_line.get(key)
    completion_domains = _dict(phase5.get("completion_domains"))
    row = _dict(completion_domains.get(key))
    return row.get("ready")


def _storage_handoff_dependency_blockers_context(
    summary: dict[str, Any] | None,
) -> dict[str, Any]:
    ready_dependency_ids_expected = {
        "rollback_discoverability_after_real_handoff",
        "storage_migration_adr_approval",
    }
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
            "storage_handoff_dependency_rows_still_blocked": False,
            "storage_migration_adr_approval_ready_without_handoff": False,
            "dependency_rows_bound": False,
            "blocked_dependency_ids": [],
            "ready_dependency_ids": [],
            "rollback_discoverability_ready_ref_bound": False,
            "storage_artifact_handoff_ready": False,
            "approval_review_closure_ready": False,
            "phase5_completion_ready": False,
            "python_retirement_ready": False,
            "storage_handoff_approval_request_current_bound": False,
            "storage_handoff_approval_request_not_accepted": False,
            "storage_handoff_approval_request_not_overaccepted": False,
            "storage_handoff_approval_request_preserves_final_stop_lines": False,
        }
    checks = _dict(summary.get("checks"))
    stop_line = _dict(summary.get("stop_line"))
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
    rows_still_blocked = set(blocked_rows) == handoff_blocking_dependency_ids
    ready_dependency_ids_bound = set(ready_rows) == ready_dependency_ids_expected
    storage_migration_adr_approval_ready = "storage_migration_adr_approval" in set(
        ready_rows
    )
    rollback_discoverability_ready_ref_bound = (
        "rollback_discoverability_after_real_handoff" in set(ready_rows)
        and checks.get("rollback_discoverability_ready_ref_bound") is True
        and stop_line.get("rollback_discoverability_after_real_handoff_ready") is True
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("approval_review_closure_ready") is False
        and stop_line.get("phase5_completion_ready") is False
        and stop_line.get("python_retirement_ready") is True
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
        and checks.get("storage_handoff_approval_request_preserves_final_stop_lines")
        is True
        and checks.get("nonclaims_preserved") is True
        and stop_line.get("storage_handoff_dependency_blockers_current_ready") is True
        and rows_still_blocked
        and ready_dependency_ids_bound
        and storage_migration_adr_approval_ready
        and rollback_discoverability_ready_ref_bound
        and stop_line.get("external_storage_signoff_verdict_ready") is False
        and stop_line.get("route_owner_manifest_storage_flip_ready") is False
        and stop_line.get("storage_migration_adr_approval_ready") is True
        and stop_line.get("cleanup_handoff_evidence_summary_ready") is False
        and stop_line.get("storage_approval_verdict_ready") is False
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("approval_review_closure_ready") is False
        and stop_line.get("phase5_completion_ready") is False
        and stop_line.get("python_retirement_ready") is True
    )
    return {
        "storage_handoff_dependency_blockers_current_ready": current_ready,
        "storage_handoff_dependency_blockers_current_bound": current_ready,
        "storage_handoff_dependency_rows_still_blocked": rows_still_blocked,
        "storage_migration_adr_approval_ready_without_handoff": (
            storage_migration_adr_approval_ready
            and stop_line.get("storage_migration_adr_approval_ready") is True
            and stop_line.get("storage_artifact_handoff_ready") is False
        ),
        "dependency_rows_bound": checks.get("dependency_rows_bound") is True,
        "blocked_dependency_ids": blocked_rows,
        "ready_dependency_ids": ready_rows,
        "rollback_discoverability_ready_ref_bound": (
            rollback_discoverability_ready_ref_bound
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
    }


def _load_audit_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_approval_review_blocker_truth", APPROVAL_REVIEW_AUDIT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {APPROVAL_REVIEW_AUDIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_truth_summary() -> dict[str, Any]:
    audit = _load_audit_module()
    return audit.build_summary(
        phase5_blockers=PHASE5_BLOCKERS.read_text(),
        phase_a_signoff_audit=PHASE_A_SIGNOFF_AUDIT.read_text(),
        route_owner_readiness_audit=ROUTE_OWNER_READINESS_AUDIT.read_text(),
        shadow_review_audit=SHADOW_REVIEW_AUDIT.read_text(),
        storage_approval_readiness_audit=STORAGE_APPROVAL_READINESS_AUDIT.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        approval_review_closure_summary=None,
    )


def _storage_artifact_handoff_candidate_packet_context(
    storage: dict[str, Any],
    phase5: dict[str, Any],
    retirement: dict[str, Any],
) -> dict[str, Any]:
    storage_packet = storage.get("storage_artifact_handoff_candidate_packet")
    if not isinstance(storage_packet, dict):
        storage_packet = {}
    storage_packet_checks = storage_packet.get("candidate_packet_checks")
    if not isinstance(storage_packet_checks, dict):
        storage_packet_checks = {}
    storage_checks = _dict(storage.get("checks"))
    storage_stop_line = _dict(storage.get("stop_line"))
    phase5_context = phase5.get("storage_artifact_handoff_candidate_packet")
    if not isinstance(phase5_context, dict):
        phase5_context = {}
    phase5_checks = _dict(phase5.get("checks"))
    phase5_stop_line = _dict(phase5.get("stop_line"))
    retirement_context = retirement.get("storage_artifact_handoff_candidate_packet")
    if not isinstance(retirement_context, dict):
        retirement_context = {}
    retirement_checks = _dict(retirement.get("checks"))
    retirement_stop_line = _dict(retirement.get("stop_line"))

    storage_packet_bound = (
        storage.get("current_binding_ready") is True
        and storage_checks.get("storage_artifact_handoff_candidate_packet_shape_bound")
        is True
        and storage_packet.get("packet_kind")
        == "storage_artifact_handoff_candidate_packet"
        and storage_packet.get("candidate_packet_shape_ready") is True
        and storage_packet.get("candidate_packet_accepted") is False
        and storage_packet_checks.get("final_stop_lines_preserved") is True
        and storage_stop_line.get("storage_artifact_handoff_ready") is False
        and storage_stop_line.get("approval_review_closure_ready") is False
        and storage_stop_line.get("phase5_completion_ready") is False
        and storage_stop_line.get("python_retirement_ready") is True
    )
    phase5_packet_bound = (
        phase5_checks.get("storage_artifact_handoff_candidate_packet_shape_bound")
        is True
        and phase5_checks.get("storage_artifact_handoff_candidate_packet_not_accepted")
        is True
        and phase5_context.get("storage_artifact_handoff_candidate_packet_shape_bound")
        is True
        and phase5_context.get("candidate_packet_accepted") is False
        and phase5_context.get("final_stop_lines_preserved") is True
        and phase5_stop_line.get("storage_artifact_handoff_ready") is False
        and phase5_stop_line.get("approval_review_closure_ready") is False
        and isinstance(phase5_stop_line.get("python_retirement_ready"), bool)
    )
    retirement_packet_bound = (
        retirement_checks.get("storage_artifact_handoff_candidate_packet_shape_bound")
        is True
        and retirement_checks.get(
            "storage_artifact_handoff_candidate_packet_not_accepted"
        )
        is True
        and retirement_context.get(
            "storage_artifact_handoff_candidate_packet_shape_bound"
        )
        is True
        and retirement_context.get("candidate_packet_accepted") is False
        and retirement_context.get("final_stop_lines_preserved") is True
        and retirement_stop_line.get("storage_artifact_handoff_ready") is False
        and retirement_stop_line.get("approval_review_closure_ready") is False
        and retirement_stop_line.get("phase5_completion_ready") is False
        and isinstance(retirement_stop_line.get("python_retirement_ready"), bool)
    )
    return {
        "storage_artifact_handoff_candidate_packet_shape_bound": (
            storage_packet_bound and phase5_packet_bound and retirement_packet_bound
        ),
        "storage_candidate_packet_bound": storage_packet_bound,
        "phase5_candidate_packet_bound": phase5_packet_bound,
        "python_retirement_candidate_packet_bound": retirement_packet_bound,
        "candidate_packet_accepted": storage_packet.get("candidate_packet_accepted"),
        "candidate_packet_not_accepted": (
            storage_packet.get("candidate_packet_accepted") is False
            and phase5_context.get("candidate_packet_accepted") is False
            and retirement_context.get("candidate_packet_accepted") is False
        ),
    }


def _rollback_discoverability_after_real_handoff_ready_ref_context(
    storage: dict[str, Any],
    phase5: dict[str, Any],
    retirement: dict[str, Any],
    storage_handoff_dependency_blockers: dict[str, Any],
) -> dict[str, Any]:
    storage_packet = _dict(storage.get("storage_artifact_handoff_candidate_packet"))
    storage_packet_checks = _dict(storage_packet.get("candidate_packet_checks"))
    storage_stop_line = _dict(storage.get("stop_line"))
    storage_source_stop_lines = _dict(storage_packet.get("source_stop_lines"))
    storage_dependency_stop_lines = _dict(
        storage_source_stop_lines.get("storage_handoff_dependency_blockers_current")
    )
    required_fields = storage_packet.get("required_candidate_fields")
    if not isinstance(required_fields, list):
        required_fields = []

    dependency_context = _dict(
        storage_handoff_dependency_blockers.get(
            "rollback_discoverability_after_real_handoff_ready_ref_context"
        )
    )
    dependency_checks = _dict(storage_handoff_dependency_blockers.get("checks"))
    dependency_stop_line = _dict(storage_handoff_dependency_blockers.get("stop_line"))
    dependency_ready_ref_checks = _dict(dependency_context.get("ready_ref_checks"))

    phase5_context = _dict(
        phase5.get("rollback_discoverability_after_real_handoff_ready_ref_context")
    )
    phase5_checks = _dict(phase5.get("checks"))
    phase5_stop_line = _dict(phase5.get("stop_line"))
    retirement_context = _dict(
        retirement.get("rollback_discoverability_after_real_handoff_ready_ref_context")
    )
    retirement_checks = _dict(retirement.get("checks"))
    retirement_stop_line = _dict(retirement.get("stop_line"))

    storage_ready_ref_bound = (
        storage.get("current_binding_ready") is True
        and storage_packet.get("packet_kind") == "storage_artifact_handoff_candidate_packet"
        and storage_packet.get("candidate_packet_shape_ready") is True
        and storage_packet.get("candidate_packet_accepted") is False
        and "rollback_discoverability_after_real_handoff_ready_ref" in required_fields
        and storage_packet_checks.get("rollback_discoverability_ready_ref_bound")
        is True
        and storage_packet_checks.get("rollback_discoverability_ready_ref_not_authority")
        is True
        and storage_dependency_stop_lines.get(
            "rollback_discoverability_after_real_handoff_ready"
        )
        is True
        and storage_dependency_stop_lines.get(
            "rollback_discoverability_ready_ref_bound"
        )
        is True
        and storage_dependency_stop_lines.get(
            "rollback_discoverability_ready_ref_context_bound"
        )
        is True
        and storage_dependency_stop_lines.get(
            "rollback_discoverability_ready_ref_not_authority"
        )
        is True
        and storage_stop_line.get("storage_artifact_handoff_ready") is False
        and storage_stop_line.get("approval_review_closure_ready") is False
        and storage_stop_line.get("phase5_completion_ready") is False
        and storage_stop_line.get("python_retirement_ready") is True
    )
    storage_dependency_ready_ref_bound = (
        storage_handoff_dependency_blockers.get("summary_kind")
        == "storage_handoff_dependency_blockers_current"
        and storage_handoff_dependency_blockers.get("current_binding_ready") is True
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
        and dependency_ready_ref_checks.get("source_refs_shape_ready") is True
        and dependency_ready_ref_checks.get("source_refs_current_bound") is True
        and dependency_ready_ref_checks.get("narrow_rollback_current_shape_bound") is True
        and dependency_ready_ref_checks.get(
            "cleanup_rollback_discoverability_ready_ref_bound"
        )
        is True
        and dependency_ready_ref_checks.get("final_stop_lines_preserved") is True
        and dependency_stop_line.get("rollback_discoverability_after_real_handoff_ready")
        is True
        and dependency_stop_line.get("storage_artifact_handoff_ready") is False
        and dependency_stop_line.get("approval_review_closure_ready") is False
        and dependency_stop_line.get("phase5_completion_ready") is False
        and dependency_stop_line.get("python_retirement_ready") is True
    )
    phase5_ready_ref_bound = (
        phase5_checks.get("rollback_discoverability_ready_ref_bound") is True
        and phase5_checks.get("rollback_discoverability_ready_ref_context_bound") is True
        and phase5_checks.get("rollback_discoverability_ready_ref_not_authority") is True
        and phase5_context.get("rollback_discoverability_ready_ref_bound") is True
        and phase5_context.get("rollback_discoverability_ready_ref_context_bound")
        is True
        and phase5_context.get("ready_ref_not_authority") is True
        and phase5_context.get("final_stop_lines_preserved") is True
        and phase5_stop_line.get("storage_artifact_handoff_ready") is False
        and phase5_stop_line.get("approval_review_closure_ready") is False
        and isinstance(phase5_stop_line.get("python_retirement_ready"), bool)
    )
    retirement_ready_ref_bound = (
        retirement_checks.get("rollback_discoverability_ready_ref_bound") is True
        and retirement_checks.get("rollback_discoverability_ready_ref_context_bound")
        is True
        and retirement_checks.get("rollback_discoverability_ready_ref_not_authority")
        is True
        and retirement_context.get("rollback_discoverability_ready_ref_bound") is True
        and retirement_context.get("rollback_discoverability_ready_ref_context_bound")
        is True
        and retirement_context.get("ready_ref_not_authority") is True
        and retirement_context.get("final_stop_lines_preserved") is True
        and retirement_stop_line.get("storage_artifact_handoff_ready") is False
        and retirement_stop_line.get("approval_review_closure_ready") is False
        and retirement_stop_line.get("phase5_completion_ready") is False
        and isinstance(retirement_stop_line.get("python_retirement_ready"), bool)
    )
    ready_ref_context_bound = (
        storage_ready_ref_bound
        and storage_dependency_ready_ref_bound
        and phase5_ready_ref_bound
        and retirement_ready_ref_bound
    )
    return {
        "rollback_discoverability_ready_ref_context_bound": ready_ref_context_bound,
        "rollback_discoverability_ready_ref_bound": ready_ref_context_bound,
        "storage_ready_ref_bound": storage_ready_ref_bound,
        "storage_dependency_ready_ref_bound": storage_dependency_ready_ref_bound,
        "phase5_ready_ref_bound": phase5_ready_ref_bound,
        "python_retirement_ready_ref_bound": retirement_ready_ref_bound,
        "ready_ref_authority_accepted": False,
        "ready_ref_not_authority": ready_ref_context_bound,
        "final_stop_lines_preserved": ready_ref_context_bound,
    }

def _manifest_flip_candidate_packet_context(
    storage: dict[str, Any],
    phase5: dict[str, Any],
    retirement: dict[str, Any],
    storage_handoff_dependency_blockers: dict[str, Any],
) -> dict[str, Any]:
    storage_packet = _dict(storage.get("storage_artifact_handoff_candidate_packet"))
    storage_packet_checks = _dict(storage_packet.get("candidate_packet_checks"))
    storage_stop_line = _dict(storage.get("stop_line"))
    storage_source_stop_lines = _dict(storage_packet.get("source_stop_lines"))
    manifest_source_stop_lines = _dict(
        storage_source_stop_lines.get("restore_manifest_storage_flip_current")
    )
    storage_dependency_stop_lines = _dict(
        storage_source_stop_lines.get("storage_handoff_dependency_blockers_current")
    )
    required_fields = storage_packet.get("required_candidate_fields")
    if not isinstance(required_fields, list):
        required_fields = []

    dependency_checks = _dict(storage_handoff_dependency_blockers.get("checks"))
    dependency_stop_line = _dict(storage_handoff_dependency_blockers.get("stop_line"))

    phase5_context = _dict(
        phase5.get("route_owner_manifest_storage_flip_candidate_packet")
    )
    phase5_checks = _dict(phase5.get("checks"))
    phase5_stop_line = _dict(phase5.get("stop_line"))
    retirement_context = _dict(
        retirement.get("route_owner_manifest_storage_flip_candidate_packet")
    )
    retirement_checks = _dict(retirement.get("checks"))
    retirement_stop_line = _dict(retirement.get("stop_line"))

    candidate_packet_accepted = manifest_source_stop_lines.get(
        "candidate_packet_accepted"
    )
    storage_candidate_packet_bound = (
        storage.get("current_binding_ready") is True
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
        and storage_dependency_stop_lines.get(
            "manifest_flip_candidate_packet_shape_bound"
        )
        is True
        and storage_dependency_stop_lines.get(
            "manifest_flip_candidate_packet_not_accepted"
        )
        is True
        and storage_stop_line.get("route_owner_manifest_storage_flip_ready") is False
        and storage_stop_line.get("storage_artifact_handoff_ready") is False
        and storage_stop_line.get("approval_review_closure_ready") is False
        and storage_stop_line.get("phase5_completion_ready") is False
        and storage_stop_line.get("python_retirement_ready") is True
    )
    storage_dependency_candidate_packet_bound = (
        storage_handoff_dependency_blockers.get("summary_kind")
        == "storage_handoff_dependency_blockers_current"
        and storage_handoff_dependency_blockers.get("current_binding_ready") is True
        and dependency_checks.get("manifest_flip_candidate_packet_shape_bound") is True
        and dependency_checks.get("manifest_flip_candidate_packet_not_accepted") is True
        and dependency_stop_line.get("route_owner_manifest_storage_flip_ready") is False
        and dependency_stop_line.get("storage_artifact_handoff_ready") is False
        and dependency_stop_line.get("approval_review_closure_ready") is False
        and dependency_stop_line.get("phase5_completion_ready") is False
        and dependency_stop_line.get("python_retirement_ready") is True
    )
    phase5_candidate_packet_bound = (
        phase5_checks.get("manifest_flip_candidate_packet_shape_bound") is True
        and phase5_checks.get("manifest_flip_candidate_packet_not_accepted") is True
        and phase5_context.get("manifest_flip_candidate_packet_shape_bound") is True
        and phase5_context.get("candidate_packet_accepted") is False
        and phase5_context.get("candidate_packet_not_accepted") is True
        and phase5_context.get("final_stop_lines_preserved") is True
        and phase5_stop_line.get("storage_artifact_handoff_ready") is False
        and phase5_stop_line.get("approval_review_closure_ready") is False
        and isinstance(phase5_stop_line.get("python_retirement_ready"), bool)
    )
    retirement_candidate_packet_bound = (
        retirement_checks.get("manifest_flip_candidate_packet_shape_bound") is True
        and retirement_checks.get("manifest_flip_candidate_packet_not_accepted") is True
        and retirement_context.get("manifest_flip_candidate_packet_shape_bound") is True
        and retirement_context.get("candidate_packet_accepted") is False
        and retirement_context.get("candidate_packet_not_accepted") is True
        and retirement_context.get("final_stop_lines_preserved") is True
        and retirement_stop_line.get("storage_artifact_handoff_ready") is False
        and retirement_stop_line.get("approval_review_closure_ready") is False
        and retirement_stop_line.get("phase5_completion_ready") is False
        and isinstance(retirement_stop_line.get("python_retirement_ready"), bool)
    )

    return {
        "manifest_flip_candidate_packet_shape_bound": (
            storage_candidate_packet_bound
            and storage_dependency_candidate_packet_bound
            and phase5_candidate_packet_bound
            and retirement_candidate_packet_bound
        ),
        "storage_candidate_packet_bound": storage_candidate_packet_bound,
        "storage_dependency_candidate_packet_bound": (
            storage_dependency_candidate_packet_bound
        ),
        "phase5_candidate_packet_bound": phase5_candidate_packet_bound,
        "python_retirement_candidate_packet_bound": retirement_candidate_packet_bound,
        "candidate_packet_accepted": candidate_packet_accepted,
        "candidate_packet_not_accepted": (
            candidate_packet_accepted is False
            and phase5_context.get("candidate_packet_accepted") is False
            and retirement_context.get("candidate_packet_accepted") is False
            and phase5_context.get("candidate_packet_not_accepted") is True
            and retirement_context.get("candidate_packet_not_accepted") is True
        ),
    }


def _current_blocker_chain_from_summaries(
    storage_artifact_handoff_current_summary: dict[str, Any] | None,
    phase5_completion_current_summary: dict[str, Any] | None,
    python_retirement_current_summary: dict[str, Any] | None,
    storage_handoff_dependency_blockers_current_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    storage = _dict(storage_artifact_handoff_current_summary)
    phase5 = _dict(phase5_completion_current_summary)
    retirement = _dict(python_retirement_current_summary)
    storage_stop_line = _dict(storage.get("stop_line"))
    storage_checks = _dict(storage.get("checks"))
    restore_storage = _dict(storage.get("restore_storage_readiness_current"))
    phase5_readiness = _dict(phase5.get("readiness"))
    phase5_checks = _dict(phase5.get("checks"))
    phase5_stop_line = _dict(phase5.get("stop_line"))
    phase5_restore_storage = _dict(phase5.get("restore_storage_readiness_current"))
    retirement_stop_line = _dict(retirement.get("stop_line"))
    retirement_checks = _dict(retirement.get("checks"))
    production_python_retirement_ready = (
        _phase5_readiness_value(
            phase5, phase5_readiness, phase5_stop_line, "python_retirement_ready"
        )
        is True
        and retirement_checks.get("production_python_retirement_ready") is True
        and retirement_stop_line.get("python_retirement_ready") is True
        and retirement_stop_line.get("post_retirement_rollback_ready") is False
        and retirement_stop_line.get("migration_strategy_ready") is False
    )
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
    storage_candidate_packet_context = (
        _storage_artifact_handoff_candidate_packet_context(
            storage, phase5, retirement
        )
    )
    storage_candidate_packet_bound = storage_candidate_packet_context[
        "storage_artifact_handoff_candidate_packet_shape_bound"
    ]
    rollback_ready_ref_context = (
        _rollback_discoverability_after_real_handoff_ready_ref_context(
            storage,
            phase5,
            retirement,
            _dict(storage_handoff_dependency_blockers_current_summary),
        )
    )
    rollback_ready_ref_context_bound = rollback_ready_ref_context[
        "rollback_discoverability_ready_ref_context_bound"
    ]
    rollback_ready_ref_bound = rollback_ready_ref_context[
        "rollback_discoverability_ready_ref_bound"
    ]
    manifest_candidate_packet_context = _manifest_flip_candidate_packet_context(
        storage,
        phase5,
        retirement,
        _dict(storage_handoff_dependency_blockers_current_summary),
    )
    manifest_candidate_packet_bound = manifest_candidate_packet_context[
        "manifest_flip_candidate_packet_shape_bound"
    ]

    storage_bound = (
        storage.get("current_binding_ready") is True
        and storage_checks.get("restore_storage_readiness_current_bound") is True
        and restore_storage.get("restore_storage_readiness_current_ready") is True
        and restore_storage.get("storage_artifact_handoff_still_blocked") is True
        and restore_storage.get("python_retirement_still_blocked") is False
        and storage_stop_line.get("storage_artifact_handoff_ready") is False
        and storage_stop_line.get("route_owner_manifest_storage_flip_ready") is False
        and storage_stop_line.get("storage_approval_verdict_ready") is False
    )
    phase5_bound = (
        phase5.get("summary_kind") == "phase5_completion_current"
        and _phase5_current_ready_flag_is_false(phase5)
        and phase5_checks.get("phase5_completion_truth_ready") is True
        and phase5_checks.get("storage_artifact_handoff_current_bound") is True
        and _phase5_readiness_value(
            phase5, phase5_readiness, phase5_stop_line, "runtime_scheduler_handoff_ready"
        )
        is True
        and _phase5_readiness_value(
            phase5, phase5_readiness, phase5_stop_line, "storage_artifact_handoff_ready"
        )
        is False
        and _phase5_readiness_value(
            phase5, phase5_readiness, phase5_stop_line, "approval_review_closure_ready"
        )
        is False
        and _phase5_readiness_value(
            phase5, phase5_readiness, phase5_stop_line, "python_retirement_ready"
        )
        is True
        and phase5_restore_storage.get("restore_storage_readiness_current_ready")
        is True
    )
    retirement_bound = (
        retirement.get("summary_kind") == "python_retirement_current"
        and retirement_checks.get("python_retirement_blocker_truth_ready") is True
        and retirement_checks.get("restore_storage_readiness_current_ready") is True
        and retirement_checks.get("production_python_retirement_ready") is True
        and retirement_checks.get("post_retirement_rollback_still_blocked") is True
        and retirement_checks.get("migration_strategy_still_blocked") is True
        and retirement_checks.get("storage_artifact_handoff_still_blocked") is True
        and retirement_stop_line.get("phase5_completion_ready") is False
        and retirement_stop_line.get("runtime_scheduler_handoff_ready") is True
        and retirement_stop_line.get("storage_artifact_handoff_ready") is False
        and retirement_stop_line.get("approval_review_closure_ready") is False
        and retirement_stop_line.get("python_retirement_ready") is True
        and retirement_stop_line.get("post_retirement_rollback_ready") is False
        and retirement_stop_line.get("migration_strategy_ready") is False
    )

    return {
        "storage_artifact_handoff_current_bound": storage_bound,
        "phase5_completion_current_bound": phase5_bound,
        "python_retirement_current_bound": retirement_bound,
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
                "storage_handoff_dependency_rows_still_blocked"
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
        "storage_artifact_handoff_candidate_packet_shape_bound": (
            storage_candidate_packet_bound
        ),
        "storage_artifact_handoff_candidate_packet_not_accepted": (
            storage_candidate_packet_context["candidate_packet_not_accepted"]
        ),
        "rollback_discoverability_ready_ref_context_bound": (
            rollback_ready_ref_context_bound
        ),
        "rollback_discoverability_ready_ref_bound": rollback_ready_ref_bound,
        "rollback_discoverability_ready_ref_not_authority": (
            rollback_ready_ref_context["ready_ref_not_authority"]
        ),
        "manifest_flip_candidate_packet_shape_bound": (
            manifest_candidate_packet_bound
        ),
        "manifest_flip_candidate_packet_not_accepted": (
            manifest_candidate_packet_context["candidate_packet_not_accepted"]
        ),
        "storage_migration_adr_approval_ready": (
            storage_dependency_blockers_context[
                "storage_migration_adr_approval_ready_without_handoff"
            ]
        ),
        "production_python_retirement_ready": production_python_retirement_ready,
        "approval_review_closure_still_blocked": (
            phase5_bound
            and retirement_bound
            and storage_dependency_blockers_bound
            and storage_candidate_packet_bound
            and rollback_ready_ref_bound
            and manifest_candidate_packet_bound
            and _phase5_readiness_value(
                phase5,
                phase5_readiness,
                phase5_stop_line,
                "approval_review_closure_ready",
            )
            is False
            and retirement_stop_line.get("approval_review_closure_ready") is False
        ),
        "runtime_scheduler_handoff_current_ready": (
            phase5_bound
            and retirement_bound
            and _phase5_readiness_value(
                phase5,
                phase5_readiness,
                phase5_stop_line,
                "runtime_scheduler_handoff_ready",
            )
            is True
            and retirement_stop_line.get("runtime_scheduler_handoff_ready") is True
        ),
        "runtime_scheduler_handoff_still_blocked": False,
        "storage_artifact_handoff_still_blocked": (
            storage_bound
            and phase5_bound
            and retirement_bound
            and storage_dependency_blockers_bound
            and storage_candidate_packet_bound
            and rollback_ready_ref_bound
            and manifest_candidate_packet_bound
            and _phase5_readiness_value(
                phase5,
                phase5_readiness,
                phase5_stop_line,
                "storage_artifact_handoff_ready",
            )
            is False
            and retirement_stop_line.get("storage_artifact_handoff_ready") is False
        ),
        "phase5_completion_still_blocked": (
            phase5_bound
            and retirement_bound
            and storage_dependency_blockers_bound
            and storage_candidate_packet_bound
            and rollback_ready_ref_bound
            and manifest_candidate_packet_bound
            and _phase5_current_ready_flag_is_false(phase5)
            and retirement_stop_line.get("phase5_completion_ready") is False
        ),
        "python_retirement_still_blocked": not production_python_retirement_ready,
        "current_blocker_chain_ready": storage_bound
        and phase5_bound
        and retirement_bound
        and storage_dependency_blockers_bound
        and storage_candidate_packet_bound
        and rollback_ready_ref_bound
        and manifest_candidate_packet_bound,
        "storage_artifact_handoff_candidate_packet": storage_candidate_packet_context,
        "rollback_discoverability_after_real_handoff_ready_ref_context": (
            rollback_ready_ref_context
        ),
        "route_owner_manifest_storage_flip_candidate_packet": (
            manifest_candidate_packet_context
        ),
    }


def _approval_review_closure_candidate_packet(
    *,
    source_refs: dict[str, str],
    current_blocker_chain: dict[str, Any],
    current_binding_ready: bool,
) -> dict[str, Any]:
    source_refs_shape_ready = _current_source_refs_are_artifact_summaries(source_refs)
    source_refs_canonical_current = _current_source_refs_are_canonical_current_artifacts(
        source_refs
    )
    storage_candidate_packet = _dict(
        current_blocker_chain.get("storage_artifact_handoff_candidate_packet")
    )
    rollback_ready_ref_context = _dict(
        current_blocker_chain.get(
            "rollback_discoverability_after_real_handoff_ready_ref_context"
        )
    )
    manifest_candidate_packet = _dict(
        current_blocker_chain.get("route_owner_manifest_storage_flip_candidate_packet")
    )
    final_stop_lines_preserved = (
        current_blocker_chain.get("storage_artifact_handoff_still_blocked") is True
        and current_blocker_chain.get("phase5_completion_still_blocked") is True
        and current_blocker_chain.get("production_python_retirement_ready") is True
        and current_blocker_chain.get("approval_review_closure_still_blocked") is True
    )
    shape_ready = (
        current_binding_ready
        and source_refs_shape_ready
        and source_refs_canonical_current
        and current_blocker_chain.get("current_blocker_chain_ready") is True
        and current_blocker_chain.get(
            "storage_artifact_handoff_candidate_packet_shape_bound"
        )
        is True
        and current_blocker_chain.get(
            "storage_artifact_handoff_candidate_packet_not_accepted"
        )
        is True
        and storage_candidate_packet.get("candidate_packet_not_accepted") is True
        and current_blocker_chain.get("rollback_discoverability_ready_ref_bound")
        is True
        and current_blocker_chain.get(
            "rollback_discoverability_ready_ref_context_bound"
        )
        is True
        and current_blocker_chain.get("rollback_discoverability_ready_ref_not_authority")
        is True
        and rollback_ready_ref_context.get("ready_ref_not_authority") is True
        and current_blocker_chain.get("manifest_flip_candidate_packet_shape_bound")
        is True
        and current_blocker_chain.get("manifest_flip_candidate_packet_not_accepted")
        is True
        and manifest_candidate_packet.get("candidate_packet_not_accepted") is True
        and final_stop_lines_preserved
    )
    return {
        "packet_kind": "approval_review_closure_candidate_packet",
        "packet_scope": (
            "source-bound approval/review closure candidate shape only; not an "
            "external approval signoff, not approval/review closure, not "
            "storage/artifact handoff, not Phase 5 completion, and not "
            "post-retirement rollback or migration cleanup"
        ),
        "required_candidate_fields": [
            "source_refs",
            "current_blocker_chain",
            "approval_review_closure_signoff",
            "storage_artifact_handoff_candidate_packet",
            "rollback_discoverability_after_real_handoff_ready_ref_context",
            "route_owner_manifest_storage_flip_candidate_packet",
            "stop_lines",
        ],
        "candidate_refs": {key: source_refs.get(key, "") for key in sorted(source_refs)},
        "source_stop_lines": {
            "approval_review_closure_signoff": {
                "ready": False,
                "verdict": "pending",
            },
            "approved_closure_signoff_ready": False,
            "approval_review_closure_ready": False,
            "storage_artifact_handoff_ready": False,
            "phase5_completion_ready": False,
            "python_retirement_ready": (
                current_blocker_chain.get("production_python_retirement_ready") is True
            ),
        },
        "candidate_packet_checks": {
            "source_refs_shape_ready": source_refs_shape_ready,
            "source_refs_canonical_current": source_refs_canonical_current,
            "current_blocker_chain_ready": current_blocker_chain.get(
                "current_blocker_chain_ready"
            )
            is True,
            "storage_handoff_candidate_packet_shape_bound_but_not_accepted": (
                current_blocker_chain.get(
                    "storage_artifact_handoff_candidate_packet_shape_bound"
                )
                is True
                and current_blocker_chain.get(
                    "storage_artifact_handoff_candidate_packet_not_accepted"
                )
                is True
                and storage_candidate_packet.get("candidate_packet_not_accepted")
                is True
            ),
            "rollback_discoverability_ready_ref_bound_not_authority": (
                current_blocker_chain.get("rollback_discoverability_ready_ref_bound")
                is True
                and current_blocker_chain.get(
                    "rollback_discoverability_ready_ref_context_bound"
                )
                is True
                and current_blocker_chain.get(
                    "rollback_discoverability_ready_ref_not_authority"
                )
                is True
                and rollback_ready_ref_context.get("ready_ref_not_authority") is True
            ),
            "manifest_flip_candidate_shape_bound_but_not_accepted": (
                current_blocker_chain.get("manifest_flip_candidate_packet_shape_bound")
                is True
                and current_blocker_chain.get(
                    "manifest_flip_candidate_packet_not_accepted"
                )
                is True
                and manifest_candidate_packet.get("candidate_packet_not_accepted")
                is True
            ),
            "approved_closure_signoff_pending": True,
            "final_stop_lines_preserved": final_stop_lines_preserved,
        },
        "candidate_packet_shape_ready": shape_ready,
        "candidate_packet_accepted": False,
        "candidate_packet_not_accepted": shape_ready,
    }


def _truth_summary_current_checks(
    *,
    current_binding_ready: bool,
    dependency_ready: bool,
    truth_ready: bool,
    approval_candidate_packet_shape_bound: bool,
) -> dict[str, bool]:
    dependency_chain_ready = (
        current_binding_ready
        and dependency_ready
        and approval_candidate_packet_shape_bound
    )
    nonclaims_preserved = (
        current_binding_ready
        and truth_ready
        and approval_candidate_packet_shape_bound
    )
    return {
        "approval_review_closure_current_ready": False,
        "approved_closure_signoff_ready": False,
        "approval_review_dependency_chain_ready": dependency_chain_ready,
        "approval_review_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    truth_summary: dict[str, Any],
    storage_artifact_handoff_current_summary: dict[str, Any] | None,
    phase5_completion_current_summary: dict[str, Any] | None,
    python_retirement_current_summary: dict[str, Any] | None,
    storage_handoff_dependency_blockers_current_summary: dict[str, Any] | None,
    source_refs: dict[str, str],
) -> dict[str, Any]:
    stop_line = truth_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    checks = truth_summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}

    phase_a_ready = stop_line.get("phase_a_signoff_audit_ready") is True
    route_owner_ready = stop_line.get("route_owner_readiness_audit_ready") is True
    storage_ready = stop_line.get("storage_approval_readiness_audit_ready") is True
    shadow_ready = stop_line.get("shadow_review_audit_ready") is True
    truth_ready = stop_line.get("approval_review_blocker_truth_ready") is True
    dependency_ready = phase_a_ready and route_owner_ready and storage_ready and shadow_ready
    current_blocker_chain = _current_blocker_chain_from_summaries(
        storage_artifact_handoff_current_summary,
        phase5_completion_current_summary,
        python_retirement_current_summary,
        storage_handoff_dependency_blockers_current_summary,
    )
    current_binding_ready = (
        truth_ready
        and dependency_ready
        and _current_source_refs_are_artifact_summaries(source_refs)
        and _current_source_refs_are_canonical_current_artifacts(source_refs)
        and current_blocker_chain["current_blocker_chain_ready"]
    )
    approval_candidate_packet = _approval_review_closure_candidate_packet(
        source_refs=source_refs,
        current_blocker_chain=current_blocker_chain,
        current_binding_ready=current_binding_ready,
    )
    approval_candidate_packet_shape_bound = (
        approval_candidate_packet["candidate_packet_shape_ready"] is True
        and approval_candidate_packet["candidate_packet_accepted"] is False
        and approval_candidate_packet["candidate_packet_not_accepted"] is True
    )
    truth_summary_checks = {
        **checks,
        "approval_review_closure_current": _truth_summary_current_checks(
            current_binding_ready=current_binding_ready,
            dependency_ready=dependency_ready,
            truth_ready=truth_ready,
            approval_candidate_packet_shape_bound=(
                approval_candidate_packet_shape_bound
            ),
        ),
    }

    result = {
        "summary_kind": "approval_review_closure_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "approval_review_blocker_audit": _display(APPROVAL_REVIEW_AUDIT),
            "phase5_blockers": _display(PHASE5_BLOCKERS),
            "phase_a_signoff_audit": _display(PHASE_A_SIGNOFF_AUDIT),
            "route_owner_readiness_audit": _display(ROUTE_OWNER_READINESS_AUDIT),
            "shadow_review_audit": _display(SHADOW_REVIEW_AUDIT),
            "storage_approval_readiness_audit": _display(STORAGE_APPROVAL_READINESS_AUDIT),
            "backend_rust_readme": _display(BACKEND_RUST_README),
            "verification_evidence": _display(VERIFICATION_EVIDENCE),
            **source_refs,
        },
        "checks": {
            "approval_review_blocker_truth_ready": truth_ready,
            "phase_a_signoff_current_ready": phase_a_ready,
            "route_owner_approval_current_ready": route_owner_ready,
            "storage_approval_current_ready": storage_ready,
            "shadow_review_current_ready": shadow_ready,
            "approval_review_dependency_chain_ready": dependency_ready,
            "current_source_refs_are_artifact_summaries": (
                _current_source_refs_are_artifact_summaries(source_refs)
            ),
            "current_source_refs_are_canonical_current_artifacts": (
                _current_source_refs_are_canonical_current_artifacts(source_refs)
            ),
            "current_blocker_chain_ready": current_blocker_chain[
                "current_blocker_chain_ready"
            ],
            **{
                key: value
                for key, value in current_blocker_chain.items()
                if key
                not in {
                    "current_blocker_chain_ready",
                    "storage_artifact_handoff_candidate_packet",
                    "rollback_discoverability_after_real_handoff_ready_ref_context",
                    "route_owner_manifest_storage_flip_candidate_packet",
                }
            },
            "approval_review_closure_candidate_packet_shape_bound": (
                approval_candidate_packet_shape_bound
            ),
            "approval_review_closure_candidate_packet_not_accepted": (
                approval_candidate_packet["candidate_packet_accepted"] is False
                and approval_candidate_packet["candidate_packet_not_accepted"] is True
            ),
            "approval_review_nonclaims_preserved": truth_ready,
            "approved_closure_signoff_still_pending": True,
        },
        "approval_review_closure_signoff": {
            "ready": False,
            "approver": "",
            "verdict": "pending",
            "evidence_ref": "",
            "stop_line": "External approval/review closure sign-off is not present; dependencies are current-bound only.",
        },
        "stop_line": {
            "phase_a_signoff_current_ready": phase_a_ready,
            "route_owner_approval_current_ready": route_owner_ready,
            "storage_approval_current_ready": storage_ready,
            "shadow_review_current_ready": shadow_ready,
            "approved_closure_signoff_ready": False,
            "approval_review_closure_ready": False,
            "runtime_scheduler_handoff_ready": current_blocker_chain[
                "runtime_scheduler_handoff_current_ready"
            ],
            "storage_artifact_handoff_ready": False,
            "phase5_completion_ready": False,
            "python_retirement_ready": current_blocker_chain[
                "production_python_retirement_ready"
            ],
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_binding_ready,
        "current_blocker_chain": current_blocker_chain,
        "storage_artifact_handoff_candidate_packet": current_blocker_chain[
            "storage_artifact_handoff_candidate_packet"
        ],
        "rollback_discoverability_after_real_handoff_ready_ref_context": (
            current_blocker_chain[
                "rollback_discoverability_after_real_handoff_ready_ref_context"
            ]
        ),
        "route_owner_manifest_storage_flip_candidate_packet": (
            current_blocker_chain[
                "route_owner_manifest_storage_flip_candidate_packet"
            ]
        ),
        "approval_review_closure_candidate_packet": approval_candidate_packet,
        "storage_handoff_dependency_blockers_current": (
            _storage_handoff_dependency_blockers_context(
                storage_handoff_dependency_blockers_current_summary
            )
        ),
        "truth_summary_checks": truth_summary_checks,
        "conclusion": (
            "Approval/review closure current evidence is source-bound as pending-state "
            "truth: Phase A sign-off scaffolds, route-owner readiness, storage "
            "approval readiness, shadow review readiness, storage handoff current "
            "truth, latest Phase 5 current truth, and Python-retirement current "
            "truth are source-bound, but external closure sign-off remains pending. "
            "This is not live shadow enablement, broad /api cutover, storage/artifact "
            "handoff, Phase 5 decommission, post-retirement rollback/migration "
            "cleanup, or full Phase 5 blocker closure."
        ),
    }
    authorization_source_summaries = {
        "storage_artifact_handoff_current": storage_artifact_handoff_current_summary,
        "phase5_completion_current": phase5_completion_current_summary,
        "python_retirement_current": python_retirement_current_summary,
        "storage_handoff_dependency_blockers_current": (
            storage_handoff_dependency_blockers_current_summary
        ),
    }
    authorization = _embedded_authorization_from_sources(
        summaries=authorization_source_summaries,
        source_refs=source_refs,
    )
    if authorization is not None:
        auth, authorization_ref = authorization
        if _authorization_prechecks_ready(
            auth=auth,
            summaries=authorization_source_summaries,
            source_refs=source_refs,
        ):
            result = _apply_authorized_approval_review_closeout(
                result,
                auth=auth,
                authorization_ref=authorization_ref,
            )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize approval/review closure current evidence as pending-state "
            "truth without claiming external sign-off closure."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/approval-review-closure-current/summary.json.",
    )
    parser.add_argument(
        "--storage-artifact-handoff-current-summary",
        type=Path,
        default=STORAGE_ARTIFACT_HANDOFF_CURRENT,
        help="Input current storage/artifact handoff summary path.",
    )
    parser.add_argument(
        "--phase5-completion-current-summary",
        type=Path,
        default=PHASE5_COMPLETION_CURRENT,
        help=(
            "Input live current Phase 5 completion summary path. Defaults to "
            ".omx/artifacts/phase5-completion-current/summary.json."
        ),
    )
    parser.add_argument(
        "--python-retirement-current-summary",
        type=Path,
        default=PYTHON_RETIREMENT_CURRENT,
        help="Input current Python-retirement summary path.",
    )
    parser.add_argument(
        "--storage-handoff-dependency-blockers-current-summary",
        type=Path,
        default=STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT,
        help=(
            "Input current storage handoff dependency blockers summary path. "
            "Defaults to .omx/artifacts/storage-handoff-dependency-blockers-current/summary.json."
        ),
    )
    args = parser.parse_args()

    storage_path = args.storage_artifact_handoff_current_summary
    if not storage_path.is_absolute():
        storage_path = REPO_ROOT / storage_path
    phase5_path = args.phase5_completion_current_summary
    if not phase5_path.is_absolute():
        phase5_path = REPO_ROOT / phase5_path
    retirement_path = args.python_retirement_current_summary
    if not retirement_path.is_absolute():
        retirement_path = REPO_ROOT / retirement_path
    storage_dependency_blockers_path = (
        args.storage_handoff_dependency_blockers_current_summary
    )
    if not storage_dependency_blockers_path.is_absolute():
        storage_dependency_blockers_path = REPO_ROOT / storage_dependency_blockers_path

    summary = build_summary(
        truth_summary=_build_truth_summary(),
        storage_artifact_handoff_current_summary=_read_json_if_exists(storage_path),
        phase5_completion_current_summary=_read_json_if_exists(phase5_path),
        python_retirement_current_summary=_read_json_if_exists(retirement_path),
        storage_handoff_dependency_blockers_current_summary=_read_json_if_exists(
            storage_dependency_blockers_path
        ),
        source_refs={
            "storage_artifact_handoff_current": _display(storage_path),
            "phase5_completion_current": _display(phase5_path),
            "python_retirement_current": _display(retirement_path),
            "storage_handoff_dependency_blockers_current": _display(
                storage_dependency_blockers_path
            ),
        },
    )
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[approval-review-closure-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
