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
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/python-retirement-current/summary.json"
PYTHON_RETIREMENT_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_python_retirement_blocker_truth.py"
PHASE5_COMPLETION_CURRENT = (
    REPO_ROOT / ".omx/artifacts/phase5-completion-current/summary.json"
)
PHASE5_COMPLETION_READINESS_AUDIT_CURRENT = (
    REPO_ROOT / ".omx/artifacts/phase5-completion-readiness-truth-audit/summary.json"
)
LEGACY_PHASE5_COMPLETION_CURRENT = (
    REPO_ROOT / ".omx/artifacts/phase5-readiness-after-runtime-standard-current/summary.json"
)

PHASE5_BLOCKERS = REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
BROAD_PUBLIC_API_BLOCKER_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_broad_public_api_blocker_truth.py"
AUTH_RETIREMENT_BLOCKER_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_auth_retirement_blocker_truth.py"
RUNTIME_SCHEDULER_BLOCKER_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py"
STORAGE_ARTIFACT_BLOCKER_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_storage_artifact_blocker_truth.py"
APPROVAL_REVIEW_BLOCKER_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_approval_review_blocker_truth.py"
PHASE5_COMPLETION_READINESS_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_phase5_completion_readiness_truth.py"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
APPROVAL_REVIEW_CLOSURE_CURRENT = (
    REPO_ROOT / ".omx/artifacts/approval-review-closure-current/summary.json"
)
PRODUCTION_PROFILE_CURRENT = (
    REPO_ROOT / ".omx/artifacts/rust-only-production-profile-current/summary.json"
)
RUST_ONLY_PRODUCTION_VERIFICATION_CURRENT = (
    REPO_ROOT / ".omx/artifacts/rust-only-production-verification-current/summary.json"
)
POST_RETIREMENT_STRATEGY_CURRENT = (
    REPO_ROOT / ".omx/artifacts/post-retirement-strategy-current/summary.json"
)
PYTHON_ROLLBACK_RUNTIME_REMOVAL_CURRENT = (
    REPO_ROOT / ".omx/artifacts/python-rollback-runtime-removal-current/summary.json"
)
STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT = (
    REPO_ROOT
    / ".omx/artifacts/storage-handoff-dependency-blockers-current/summary.json"
)
STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-handoff-approval-request-current/summary.json"
)

EXPECTED_RETIREMENT_DOMAINS = (
    "rust_only_production_profile_ready",
    "no_python_production_runtime_refs",
    "python_fastapi_not_production_ingress",
    "python_taskiq_not_production_runtime",
    "post_retirement_rollback_ready",
    "migration_strategy_ready",
)

PRODUCTION_RETIREMENT_DOMAINS = (
    "rust_only_production_profile_ready",
    "no_python_production_runtime_refs",
    "python_fastapi_not_production_ingress",
    "python_taskiq_not_production_runtime",
)

REQUIRED_NON_CLAIMS = [
    "It does not authorize deleting historical Python docs or tests.",
    "It does not authorize removing offline migration history.",
    "It does not authorize removing the python-rollback runtime profile.",
    "It does not treat broad public /api cutover as sufficient for completed Python retirement.",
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


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        return None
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


def _apply_authorized_python_retirement(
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
            "phase5_completion_ready": True,
            "production_python_retirement_ready": True,
            "python_retirement_still_blocked": False,
            "post_retirement_rollback_still_blocked": True,
            "migration_strategy_still_blocked": True,
            "storage_artifact_handoff_still_blocked": False,
            "approval_review_closure_still_blocked": False,
            "production_path_grep_still_blocked": False,
            "all_retirement_domains_still_blocked": False,
            "retirement_dependency_chain_still_blocked": False,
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
            "runtime_scheduler_handoff_ready": True,
            "rust_only_production_verification_ready": True,
            "post_retirement_rollback_ready": False,
            "migration_strategy_ready": False,
        }
    )
    summary["stop_line"] = stop_line

    domains = dict(_dict(summary.get("retirement_domains")))
    for domain, row in list(domains.items()):
        if isinstance(row, dict):
            updated = dict(row)
            if domain in PRODUCTION_RETIREMENT_DOMAINS:
                updated.update(
                    {
                        "ready": True,
                        "evidence_ref": authorization_ref,
                        "blocker_ref": "",
                    }
                )
            domains[domain] = updated
    if "post_retirement_rollback_ready" in domains:
        domains["post_retirement_rollback_ready"]["ready"] = False
    if "migration_strategy_ready" in domains:
        domains["migration_strategy_ready"]["ready"] = False
    summary["retirement_domains"] = domains

    production_path_grep = dict(_dict(summary.get("production_path_grep")))
    production_path_grep.update(
        {"ready": True, "evidence_ref": authorization_ref, "blocker_ref": ""}
    )
    summary["production_path_grep"] = production_path_grep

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
    summary["production_python_retirement_ready"] = True
    summary["python_retirement_still_blocked"] = False
    summary["post_retirement_rollback_still_blocked"] = True
    summary["migration_strategy_still_blocked"] = True
    summary["storage_artifact_handoff_still_blocked"] = False
    summary["source_chain_ready"] = True
    summary["retirement_dependency_chain_still_blocked"] = False
    summary["conclusion"] = (
        "Python retirement current is closed for the production runtime from "
        "source-bound operator authorization. Rust owns the production backend "
        "path; rollback-profile Python removal and migration-history removal "
        "remain separate false gates."
    )
    return summary


def _latest_phase5_completion_readiness_summary() -> Path | None:
    artifact_root = REPO_ROOT / ".omx/artifacts"
    candidates: list[tuple[int, Path]] = []
    for path in artifact_root.glob(
        "phase5-completion-readiness-truth-audit-g*/summary.json"
    ):
        goal_suffix = path.parent.name.rsplit("-g", 1)[-1]
        if not goal_suffix.isdigit():
            continue
        candidates.append((int(goal_suffix), path))
    if not candidates:
        return None
    candidates.sort()
    return candidates[-1][1]


def _resolve_phase5_summary_path(path: Path) -> Path:
    """Resolve the default Phase 5 context to the current audited truth.

    Older materializer runs pointed at the Phase 5 completion-readiness audit
    and then to ``phase5-readiness-after-runtime-standard-current``. G100 now
    emits the live current truth through ``phase5-completion-current`` because
    runtime/scheduler readiness is derived from refreshed source-bound current
    packets. Keep explicit non-default CLI paths strict, but let the old audit
    default still follow the latest numbered audit artifact for compatibility.
    """

    if path == PHASE5_COMPLETION_CURRENT:
        if path.exists():
            return path
        latest = _latest_phase5_completion_readiness_summary()
        if latest is not None:
            return latest
        if PHASE5_COMPLETION_READINESS_AUDIT_CURRENT.exists():
            return PHASE5_COMPLETION_READINESS_AUDIT_CURRENT
        if LEGACY_PHASE5_COMPLETION_CURRENT.exists():
            return LEGACY_PHASE5_COMPLETION_CURRENT
        return path
    if path != PHASE5_COMPLETION_READINESS_AUDIT_CURRENT:
        return path
    latest = _latest_phase5_completion_readiness_summary()
    if latest is not None:
        return latest
    if path.exists():
        return path
    if LEGACY_PHASE5_COMPLETION_CURRENT.exists():
        return LEGACY_PHASE5_COMPLETION_CURRENT
    return path


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _load_audit_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_python_retirement_blocker_truth", PYTHON_RETIREMENT_AUDIT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {PYTHON_RETIREMENT_AUDIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_truth_summary(
    phase5_completion_summary: dict[str, Any] | None = None,
    *,
    phase5_completion_source: Path | None = None,
) -> dict[str, Any]:
    audit = _load_audit_module()
    summary = audit.build_summary(
        phase5_blockers=PHASE5_BLOCKERS.read_text(),
        broad_public_api_blocker_audit=BROAD_PUBLIC_API_BLOCKER_AUDIT.read_text(),
        auth_retirement_blocker_audit=AUTH_RETIREMENT_BLOCKER_AUDIT.read_text(),
        runtime_scheduler_blocker_audit=RUNTIME_SCHEDULER_BLOCKER_AUDIT.read_text(),
        storage_artifact_blocker_audit=STORAGE_ARTIFACT_BLOCKER_AUDIT.read_text(),
        approval_review_blocker_audit=APPROVAL_REVIEW_BLOCKER_AUDIT.read_text(),
        phase5_completion_readiness_audit=PHASE5_COMPLETION_READINESS_AUDIT.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        python_retirement_summary=None,
        phase5_completion_summary=phase5_completion_summary,
    )
    if phase5_completion_summary is not None:
        summary["source_phase5_completion_summary"] = phase5_completion_summary
    if phase5_completion_source is not None:
        summary["source_phase5_completion_context_path"] = _display(
            phase5_completion_source
        )
    production_profile_current = _read_json_if_exists(PRODUCTION_PROFILE_CURRENT)
    if production_profile_current is not None:
        summary["production_profile_current"] = production_profile_current
        summary["source_production_profile_context_path"] = _display(
            PRODUCTION_PROFILE_CURRENT
        )
    rust_only_production_verification_current = _read_json_if_exists(
        RUST_ONLY_PRODUCTION_VERIFICATION_CURRENT
    )
    if rust_only_production_verification_current is not None:
        summary["rust_only_production_verification_current"] = (
            rust_only_production_verification_current
        )
        summary["source_rust_only_production_verification_context_path"] = _display(
            RUST_ONLY_PRODUCTION_VERIFICATION_CURRENT
        )
    post_retirement_strategy_current = _read_json_if_exists(
        POST_RETIREMENT_STRATEGY_CURRENT
    )
    if post_retirement_strategy_current is not None:
        summary["post_retirement_strategy_current"] = (
            post_retirement_strategy_current
        )
        summary["source_post_retirement_strategy_context_path"] = _display(
            POST_RETIREMENT_STRATEGY_CURRENT
        )
    python_rollback_runtime_removal_current = _read_json_if_exists(
        PYTHON_ROLLBACK_RUNTIME_REMOVAL_CURRENT
    )
    if python_rollback_runtime_removal_current is not None:
        summary["python_rollback_runtime_removal_current"] = (
            python_rollback_runtime_removal_current
        )
        summary["source_python_rollback_runtime_removal_context_path"] = _display(
            PYTHON_ROLLBACK_RUNTIME_REMOVAL_CURRENT
        )
    storage_handoff_dependency_blockers_current = _read_json_if_exists(
        STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT
    )
    if storage_handoff_dependency_blockers_current is not None:
        summary["storage_handoff_dependency_blockers_current"] = (
            storage_handoff_dependency_blockers_current
        )
        summary["source_storage_handoff_dependency_blockers_context_path"] = _display(
            STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT
        )
    storage_handoff_approval_request_current = _read_json_if_exists(
        STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT
    )
    if storage_handoff_approval_request_current is not None:
        summary["storage_handoff_approval_request_current"] = (
            storage_handoff_approval_request_current
        )
        summary["source_storage_handoff_approval_request_context_path"] = _display(
            STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT
        )
    return summary


def _phase5_readiness_context_from_source(
    source: dict[str, Any] | None,
) -> dict[str, Any]:
    if not isinstance(source, dict):
        return {}

    readiness = source.get("readiness")
    if not isinstance(readiness, dict):
        readiness = {}
    stop_line = source.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    checks = source.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    if not readiness:
        readiness = {
            key: stop_line.get(key)
            for key in (
                "broad_public_api_cutover_ready",
                "remaining_python_router_retirement_ready",
                "runtime_scheduler_handoff_ready",
                "storage_artifact_handoff_ready",
                "approval_review_closure_ready",
                "rust_only_production_verification_ready",
                "python_retirement_ready",
            )
            if key in stop_line
        }
    blocked_by = source.get("blocked_by")
    if not isinstance(blocked_by, list):
        blocked_by = []
    approval_review_partial_progress = source.get("approval_review_partial_progress")
    if not isinstance(approval_review_partial_progress, dict):
        approval_review_partial_progress = {}

    phase5_truth_ready = (
        stop_line.get("phase5_completion_truth_ready") is True
        or checks.get("phase5_completion_truth_ready") is True
    )
    phase5_still_blocked = (
        source.get("phase5_completion_ready") is False
        or source.get("phase5_completion_current_ready") is False
    )
    broad_cutover_ready = readiness.get("broad_public_api_cutover_ready") is True
    remaining_router_retirement_ready = (
        readiness.get("remaining_python_router_retirement_ready") is True
    )
    runtime_scheduler_handoff_ready = (
        readiness.get("runtime_scheduler_handoff_ready") is True
        and "runtime_scheduler_handoff_ready" not in blocked_by
    )
    storage_artifact_still_blocked = (
        readiness.get("storage_artifact_handoff_ready") is False
        and "storage_artifact_handoff_ready" in blocked_by
    )
    approval_review_still_blocked = (
        readiness.get("approval_review_closure_ready") is False
        and "approval_review_closure_ready" in blocked_by
    )
    rust_only_production_verification_ready = (
        readiness.get("rust_only_production_verification_ready") is True
        and "rust_only_production_verification_ready" not in blocked_by
    )
    production_python_retirement_ready = (
        readiness.get("python_retirement_ready") is True
        and "python_retirement_ready" not in blocked_by
    )
    python_retirement_still_blocked = (
        readiness.get("python_retirement_ready") is False
        and "python_retirement_ready" in blocked_by
    )
    python_retirement_phase5_context_ready = (
        production_python_retirement_ready or python_retirement_still_blocked
    )
    approval_review_partial_progress_ready = (
        approval_review_partial_progress.get("approval_review_partial_progress_ready")
        is True
    )
    current_context_ready = (
        phase5_truth_ready
        and phase5_still_blocked
        and broad_cutover_ready
        and remaining_router_retirement_ready
        and runtime_scheduler_handoff_ready
        and storage_artifact_still_blocked
        and approval_review_still_blocked
        and rust_only_production_verification_ready
        and approval_review_partial_progress_ready
        and python_retirement_phase5_context_ready
    )

    result = {
        "phase5_current_partial_progress_ready": current_context_ready,
        "phase5_completion_truth_ready": phase5_truth_ready,
        "phase5_completion_still_blocked": phase5_still_blocked,
        "broad_public_api_cutover_ready": broad_cutover_ready,
        "remaining_python_router_retirement_ready": remaining_router_retirement_ready,
        "runtime_scheduler_handoff_ready": runtime_scheduler_handoff_ready,
        "runtime_scheduler_handoff_still_blocked": not runtime_scheduler_handoff_ready,
        "storage_artifact_handoff_still_blocked": storage_artifact_still_blocked,
        "approval_review_closure_still_blocked": approval_review_still_blocked,
        "rust_only_production_verification_ready": (
            rust_only_production_verification_ready
        ),
        "production_python_retirement_ready": production_python_retirement_ready,
        "approval_review_partial_progress_ready": (
            approval_review_partial_progress_ready
        ),
        "approval_review_current_binding_ready": (
            approval_review_partial_progress.get(
                "approval_review_current_binding_ready"
            )
            is True
        ),
        "approval_review_dependency_chain_ready": (
            approval_review_partial_progress.get(
                "approval_review_dependency_chain_ready"
            )
            is True
        ),
        "approved_closure_signoff_still_pending": (
            approval_review_partial_progress.get(
                "approved_closure_signoff_still_pending"
            )
            is True
        ),
        "python_retirement_still_blocked": python_retirement_still_blocked,
        "python_retirement_phase5_context_ready": (
            python_retirement_phase5_context_ready
        ),
        "blocked_by": blocked_by,
        "source": "phase5_completion_readiness_truth_audit",
    }
    return result


def _rust_only_production_verification_ready(summary: dict[str, Any] | None) -> bool:
    if not isinstance(summary, dict):
        return False
    checks = summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    stop_line = summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    return (
        summary.get("summary_kind") == "rust_only_production_verification_current"
        and summary.get("current_binding_ready") is True
        and stop_line.get("rust_only_production_verification_ready") is True
        and checks.get("production_profile_current_bound") is True
        and checks.get("python_rollback_runtime_removal_current_bound") is True
        and checks.get("default_compose_excludes_python_api_worker_scheduler") is True
        and checks.get("rollback_profile_exposes_python_api_worker_scheduler") is True
        and checks.get("python_retirement_nonclaims_preserved") is True
    )


def _post_retirement_strategy_bound(
    summary: dict[str, Any] | None, *, source_ref: Any
) -> bool:
    if not isinstance(summary, dict):
        return False
    checks = summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    stop_line = summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    source_refs = summary.get("source_refs")
    if not isinstance(source_refs, dict):
        source_refs = {}
    return (
        summary.get("summary_kind") == "post_retirement_strategy_current"
        and summary.get("current_binding_ready") is True
        and _summary_ref_shape_ready(source_ref)
        and _summary_ref_shape_ready(source_refs.get("output"))
        and stop_line.get("post_retirement_strategy_current_ready") is True
        and checks.get("default_compose_excludes_python_api_worker_scheduler") is True
        and checks.get("rollback_profile_exposes_python_api_worker_scheduler") is True
        and checks.get("alembic_migration_history_retained") is True
        and checks.get("output_ref_shape_ready") is True
        and checks.get("python_rollback_runtime_removal_current_bound") is True
        and checks.get("python_rollback_runtime_removal_ref_shape_ready") is True
        and stop_line.get("rollback_profile_removal_approved") is False
        and stop_line.get("migration_history_removal_approved") is False
        and stop_line.get("post_retirement_rollback_ready") is False
        and stop_line.get("migration_strategy_ready") is False
    )


def _rollback_runtime_removal_bound(
    summary: dict[str, Any] | None, *, source_ref: Any
) -> bool:
    if not isinstance(summary, dict):
        return False
    checks = summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    stop_line = summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    source_refs = summary.get("source_refs")
    if not isinstance(source_refs, dict):
        source_refs = {}
    return (
        summary.get("summary_kind") == "python_rollback_runtime_removal_current"
        and summary.get("current_binding_ready") is True
        and _summary_ref_shape_ready(source_ref)
        and _summary_ref_shape_ready(source_refs.get("output"))
        and checks.get("default_compose_excludes_python_api_worker_scheduler") is True
        and checks.get("rollback_profile_exposes_python_api_worker_scheduler") is True
        and checks.get("rollback_profile_removal_still_blocked") is True
        and checks.get("alembic_migration_history_retained") is True
        and checks.get("migration_history_removal_still_blocked") is True
        and checks.get("output_ref_shape_ready") is True
        and stop_line.get("python_rollback_runtime_removal_current_ready") is True
        and stop_line.get("rollback_profile_removal_approved") is False
        and stop_line.get("migration_history_removal_approved") is False
        and stop_line.get("python_rollback_runtime_removal_ready") is False
        and stop_line.get("post_retirement_rollback_ready") is False
        and stop_line.get("migration_strategy_ready") is False
        and stop_line.get("python_retirement_ready") is False
    )


def _storage_handoff_dependency_blockers_context(
    summary: dict[str, Any] | None, *, source_ref: Any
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
            "ref_shape_ready": _summary_ref_shape_ready(source_ref),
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
            "python_retirement_ready": False,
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
    ref_shape_ready = _summary_ref_shape_ready(source_ref)
    current_ready = (
        summary.get("summary_kind") == "storage_handoff_dependency_blockers_current"
        and summary.get("current_binding_ready") is True
        and ref_shape_ready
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
        and stop_line.get("python_retirement_ready") is True
    )
    return {
        "storage_handoff_dependency_blockers_current_ready": current_ready,
        "storage_handoff_dependency_blockers_current_bound": current_ready,
        "ref_shape_ready": ref_shape_ready,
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
    source_phase5_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ref_shape_ready = _summary_ref_shape_ready(source_ref)
    if not isinstance(source_phase5_context, dict):
        source_phase5_context = {}
    phase5_context_bound = (
        source_phase5_context.get("storage_handoff_approval_request_current_bound")
        is True
        and source_phase5_context.get("candidate_request_accepted") is not True
        and source_phase5_context.get("storage_artifact_handoff_ready") is False
        and source_phase5_context.get("approval_review_closure_ready") is False
        and source_phase5_context.get("phase5_completion_ready") is False
        and source_phase5_context.get("python_retirement_ready") is True
    )
    if not isinstance(summary, dict):
        return {
            "storage_handoff_approval_request_current_ready": False,
            "storage_handoff_approval_request_current_bound": False,
            "phase5_context_bound": phase5_context_bound,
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
        and phase5_context_bound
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
        "phase5_context_bound": phase5_context_bound,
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


def _storage_artifact_handoff_candidate_packet_context(
    source_phase5_summary: dict[str, Any] | None,
) -> dict[str, Any]:
    if not isinstance(source_phase5_summary, dict):
        return {
            "storage_artifact_handoff_candidate_packet_shape_bound": False,
            "candidate_packet_shape_ready": False,
            "candidate_packet_accepted": None,
            "candidate_packet_not_accepted": False,
            "final_stop_lines_preserved": False,
        }
    context = source_phase5_summary.get("storage_artifact_handoff_candidate_packet")
    if not isinstance(context, dict):
        context = {}
    shape_bound = (
        context.get("storage_artifact_handoff_candidate_packet_shape_bound") is True
        and context.get("candidate_packet_shape_ready") is True
        and context.get("candidate_packet_accepted") is False
        and context.get("candidate_packet_not_accepted") is True
        and context.get("final_stop_lines_preserved") is True
    )
    return {
        "storage_artifact_handoff_candidate_packet_shape_bound": shape_bound,
        "candidate_packet_shape_ready": context.get("candidate_packet_shape_ready")
        is True,
        "candidate_packet_accepted": context.get("candidate_packet_accepted"),
        "candidate_packet_not_accepted": context.get("candidate_packet_not_accepted")
        is True,
        "final_stop_lines_preserved": context.get("final_stop_lines_preserved")
        is True,
    }


def _approval_review_closure_candidate_packet_context(
    source_phase5_summary: dict[str, Any] | None,
) -> dict[str, Any]:
    if not isinstance(source_phase5_summary, dict):
        return {
            "approval_review_closure_candidate_packet_shape_bound": False,
            "candidate_packet_shape_ready": False,
            "candidate_packet_accepted": None,
            "candidate_packet_not_accepted": False,
            "final_stop_lines_preserved": False,
        }
    context = source_phase5_summary.get("approval_review_closure_candidate_packet")
    if not isinstance(context, dict):
        context = {}
    shape_bound = (
        context.get("approval_review_closure_candidate_packet_shape_bound") is True
        and context.get("candidate_packet_shape_ready") is True
        and context.get("candidate_packet_accepted") is False
        and context.get("candidate_packet_not_accepted") is True
        and context.get("final_stop_lines_preserved") is True
    )
    return {
        "approval_review_closure_candidate_packet_shape_bound": shape_bound,
        "candidate_packet_shape_ready": context.get("candidate_packet_shape_ready")
        is True,
        "candidate_packet_accepted": context.get("candidate_packet_accepted"),
        "candidate_packet_not_accepted": context.get("candidate_packet_not_accepted")
        is True,
        "final_stop_lines_preserved": context.get("final_stop_lines_preserved")
        is True,
    }


def _rollback_discoverability_after_real_handoff_ready_ref_context(
    source_phase5_summary: dict[str, Any] | None,
) -> dict[str, Any]:
    if not isinstance(source_phase5_summary, dict):
        return {
            "rollback_discoverability_ready_ref_context_bound": False,
            "rollback_discoverability_ready_ref_bound": False,
            "storage_ready_ref_bound": False,
            "storage_dependency_ready_ref_bound": False,
            "ready_ref_authority_accepted": None,
            "ready_ref_not_authority": False,
            "final_stop_lines_preserved": False,
        }
    context = source_phase5_summary.get(
        "rollback_discoverability_after_real_handoff_ready_ref_context"
    )
    if not isinstance(context, dict):
        context = {}
    ready_ref_bound = (
        context.get("rollback_discoverability_ready_ref_bound") is True
        and context.get("rollback_discoverability_ready_ref_context_bound") is True
        and context.get("ready_ref_not_authority") is True
        and context.get("final_stop_lines_preserved") is True
    )
    return {
        "rollback_discoverability_ready_ref_context_bound": ready_ref_bound,
        "rollback_discoverability_ready_ref_bound": ready_ref_bound,
        "storage_ready_ref_bound": context.get("storage_ready_ref_bound") is True,
        "storage_dependency_ready_ref_bound": context.get(
            "storage_dependency_ready_ref_bound"
        )
        is True,
        "ready_ref_authority_accepted": context.get("ready_ref_authority_accepted"),
        "ready_ref_not_authority": context.get("ready_ref_not_authority") is True,
        "final_stop_lines_preserved": context.get("final_stop_lines_preserved") is True,
    }

def _manifest_flip_candidate_packet_context(
    source_phase5_summary: dict[str, Any] | None,
) -> dict[str, Any]:
    if not isinstance(source_phase5_summary, dict):
        return {
            "manifest_flip_candidate_packet_shape_bound": False,
            "storage_artifact_candidate_packet_bound": False,
            "storage_dependency_candidate_packet_bound": False,
            "candidate_packet_accepted": None,
            "candidate_packet_not_accepted": False,
            "final_stop_lines_preserved": False,
        }
    context = source_phase5_summary.get(
        "route_owner_manifest_storage_flip_candidate_packet"
    )
    if not isinstance(context, dict):
        context = {}
    shape_bound = (
        context.get("manifest_flip_candidate_packet_shape_bound") is True
        and context.get("storage_artifact_candidate_packet_bound") is True
        and context.get("storage_dependency_candidate_packet_bound") is True
        and context.get("candidate_packet_accepted") is False
        and context.get("candidate_packet_not_accepted") is True
        and context.get("final_stop_lines_preserved") is True
    )
    return {
        "manifest_flip_candidate_packet_shape_bound": shape_bound,
        "storage_artifact_candidate_packet_bound": context.get(
            "storage_artifact_candidate_packet_bound"
        )
        is True,
        "storage_dependency_candidate_packet_bound": context.get(
            "storage_dependency_candidate_packet_bound"
        )
        is True,
        "candidate_packet_accepted": context.get("candidate_packet_accepted"),
        "candidate_packet_not_accepted": context.get("candidate_packet_not_accepted")
        is True,
        "final_stop_lines_preserved": context.get("final_stop_lines_preserved")
        is True,
    }


def _phase5_storage_dependency_candidate_packet_context(
    source_phase5_summary: dict[str, Any] | None,
    *,
    source_key: str,
    shape_key: str,
) -> dict[str, Any]:
    if not isinstance(source_phase5_summary, dict):
        return {
            shape_key: False,
            "storage_artifact_candidate_packet_bound": False,
            "storage_dependency_candidate_packet_bound": False,
            "candidate_packet_shape_ready": False,
            "candidate_packet_accepted": None,
            "candidate_packet_not_accepted": False,
            "final_stop_lines_preserved": False,
        }
    context = source_phase5_summary.get(source_key)
    if not isinstance(context, dict):
        context = {}
    shape_bound = (
        context.get(shape_key) is True
        and context.get("storage_artifact_candidate_packet_bound") is True
        and context.get("storage_dependency_candidate_packet_bound") is True
        and context.get("candidate_packet_shape_ready") is True
        and context.get("candidate_packet_accepted") is False
        and context.get("candidate_packet_not_accepted") is True
        and context.get("final_stop_lines_preserved") is True
    )
    return {
        shape_key: shape_bound,
        "storage_artifact_candidate_packet_bound": context.get(
            "storage_artifact_candidate_packet_bound"
        )
        is True,
        "storage_dependency_candidate_packet_bound": context.get(
            "storage_dependency_candidate_packet_bound"
        )
        is True,
        "candidate_packet_shape_ready": context.get("candidate_packet_shape_ready")
        is True,
        "candidate_packet_accepted": context.get("candidate_packet_accepted"),
        "candidate_packet_not_accepted": context.get("candidate_packet_not_accepted")
        is True,
        "final_stop_lines_preserved": context.get("final_stop_lines_preserved")
        is True,
    }


def build_summary(*, truth_summary: dict[str, Any]) -> dict[str, Any]:
    stop_line = truth_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    readiness_context = truth_summary.get("phase5_current_partial_progress")
    if not isinstance(readiness_context, dict):
        readiness_context = {}
    source_readiness_context = _phase5_readiness_context_from_source(
        truth_summary.get("source_phase5_completion_summary")
    )
    if source_readiness_context:
        readiness_context = source_readiness_context
    approval_review_context = truth_summary.get("approval_review_partial_progress")
    if not isinstance(approval_review_context, dict):
        approval_review_context = {}
    if source_readiness_context:
        approval_review_context = {
            key: source_readiness_context[key]
            for key in (
                "approval_review_partial_progress_ready",
                "approval_review_current_binding_ready",
                "approval_review_dependency_chain_ready",
                "approved_closure_signoff_still_pending",
                "approval_review_closure_still_blocked",
            )
        }
    storage_context = truth_summary.get("storage_artifact_partial_progress")
    if not isinstance(storage_context, dict):
        storage_context = {}
    source_phase5_summary = truth_summary.get("source_phase5_completion_summary")
    if isinstance(source_phase5_summary, dict):
        source_storage_context = source_phase5_summary.get(
            "storage_artifact_partial_progress"
        )
        if isinstance(source_storage_context, dict):
            storage_context = source_storage_context
    cleanup_context = truth_summary.get("cleanup_handoff_partial_progress")
    if not isinstance(cleanup_context, dict):
        cleanup_context = {}
    if isinstance(source_phase5_summary, dict):
        source_cleanup_context = source_phase5_summary.get(
            "cleanup_handoff_partial_progress"
        )
        if isinstance(source_cleanup_context, dict):
            cleanup_context = source_cleanup_context
    restore_storage_context = truth_summary.get("restore_storage_readiness_current")
    if not isinstance(restore_storage_context, dict):
        restore_storage_context = {}
    production_profile_context = truth_summary.get("production_profile_current")
    if not isinstance(production_profile_context, dict):
        production_profile_context = {}
    production_verification_context = truth_summary.get(
        "rust_only_production_verification_current"
    )
    if not isinstance(production_verification_context, dict):
        production_verification_context = {}
    post_retirement_strategy_context = truth_summary.get(
        "post_retirement_strategy_current"
    )
    if not isinstance(post_retirement_strategy_context, dict):
        post_retirement_strategy_context = {}
    python_rollback_runtime_removal_context = truth_summary.get(
        "python_rollback_runtime_removal_current"
    )
    if not isinstance(python_rollback_runtime_removal_context, dict):
        python_rollback_runtime_removal_context = {}
    storage_handoff_dependency_blockers_ref = truth_summary.get(
        "source_storage_handoff_dependency_blockers_context_path",
        _display(STORAGE_HANDOFF_DEPENDENCY_BLOCKERS_CURRENT),
    )
    storage_handoff_dependency_blockers_context = (
        _storage_handoff_dependency_blockers_context(
            truth_summary.get("storage_handoff_dependency_blockers_current"),
            source_ref=storage_handoff_dependency_blockers_ref,
        )
    )
    storage_handoff_dependency_blockers_bound = (
        storage_handoff_dependency_blockers_context[
            "storage_handoff_dependency_blockers_current_bound"
        ]
    )
    storage_handoff_approval_request_ref = truth_summary.get(
        "source_storage_handoff_approval_request_context_path",
        _display(STORAGE_HANDOFF_APPROVAL_REQUEST_CURRENT),
    )
    phase5_approval_request_context = {}
    if isinstance(source_phase5_summary, dict):
        source_context = source_phase5_summary.get(
            "storage_handoff_approval_request_current"
        )
        if isinstance(source_context, dict):
            phase5_approval_request_context = source_context
    storage_handoff_approval_request_context = (
        _storage_handoff_approval_request_current_context(
            truth_summary.get("storage_handoff_approval_request_current"),
            source_ref=storage_handoff_approval_request_ref,
            source_phase5_context=phase5_approval_request_context,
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
    storage_handoff_approval_request_not_overaccepted = (
        storage_handoff_approval_request_context["candidate_request_accepted"]
        is not True
        and storage_handoff_approval_request_context["phase5_context_bound"] is True
        and storage_handoff_approval_request_context["storage_artifact_handoff_ready"]
        is False
        and storage_handoff_approval_request_context["approval_review_closure_ready"]
        is False
        and storage_handoff_approval_request_context["phase5_completion_ready"]
        is False
        and storage_handoff_approval_request_context["python_retirement_ready"]
        is True
    )
    storage_artifact_handoff_candidate_packet_context = (
        _storage_artifact_handoff_candidate_packet_context(source_phase5_summary)
    )
    storage_artifact_handoff_candidate_packet_bound = (
        storage_artifact_handoff_candidate_packet_context[
            "storage_artifact_handoff_candidate_packet_shape_bound"
        ]
    )
    approval_review_closure_candidate_packet_context = (
        _approval_review_closure_candidate_packet_context(source_phase5_summary)
    )
    approval_review_closure_candidate_packet_bound = (
        approval_review_closure_candidate_packet_context[
            "approval_review_closure_candidate_packet_shape_bound"
        ]
    )
    rollback_discoverability_ready_ref_context = (
        _rollback_discoverability_after_real_handoff_ready_ref_context(
            source_phase5_summary
        )
    )
    rollback_discoverability_ready_ref_bound = (
        rollback_discoverability_ready_ref_context[
            "rollback_discoverability_ready_ref_bound"
        ]
    )
    manifest_flip_candidate_packet_context = _manifest_flip_candidate_packet_context(
        source_phase5_summary
    )
    manifest_flip_candidate_packet_bound = manifest_flip_candidate_packet_context[
        "manifest_flip_candidate_packet_shape_bound"
    ]
    external_storage_signoff_candidate_packet_context = (
        _phase5_storage_dependency_candidate_packet_context(
            source_phase5_summary,
            source_key="external_storage_signoff_candidate_packet",
            shape_key="external_storage_signoff_candidate_packet_shape_bound",
        )
    )
    external_storage_signoff_candidate_packet_bound = (
        external_storage_signoff_candidate_packet_context[
            "external_storage_signoff_candidate_packet_shape_bound"
        ]
    )
    cleanup_handoff_candidate_packet_context = (
        _phase5_storage_dependency_candidate_packet_context(
            source_phase5_summary,
            source_key="cleanup_handoff_candidate_packet",
            shape_key="cleanup_handoff_candidate_packet_shape_bound",
        )
    )
    cleanup_handoff_candidate_packet_bound = cleanup_handoff_candidate_packet_context[
        "cleanup_handoff_candidate_packet_shape_bound"
    ]
    storage_approval_candidate_packet_context = (
        _phase5_storage_dependency_candidate_packet_context(
            source_phase5_summary,
            source_key="storage_approval_candidate_packet",
            shape_key="storage_approval_candidate_packet_shape_bound",
        )
    )
    storage_approval_candidate_packet_bound = storage_approval_candidate_packet_context[
        "storage_approval_candidate_packet_shape_bound"
    ]
    post_retirement_strategy_ref = truth_summary.get(
        "source_post_retirement_strategy_context_path",
        _display(POST_RETIREMENT_STRATEGY_CURRENT),
    )
    post_retirement_strategy_ref_shape_ready = _summary_ref_shape_ready(
        post_retirement_strategy_ref
    )
    python_rollback_runtime_removal_ref = truth_summary.get(
        "source_python_rollback_runtime_removal_context_path",
        _display(PYTHON_ROLLBACK_RUNTIME_REMOVAL_CURRENT),
    )
    python_rollback_runtime_removal_ref_shape_ready = _summary_ref_shape_ready(
        python_rollback_runtime_removal_ref
    )

    truth_ready = stop_line.get("python_retirement_blocker_truth_ready") is True
    phase5_partial_ready = readiness_context.get("phase5_current_partial_progress_ready") is True
    approval_review_partial_ready = (
        approval_review_context.get("approval_review_partial_progress_ready") is True
    )
    broad_public_api_cutover_ready = (
        readiness_context.get("broad_public_api_cutover_ready") is True
        and readiness_context.get("remaining_python_router_retirement_ready") is True
    )
    runtime_scheduler_handoff_ready = (
        readiness_context.get("runtime_scheduler_handoff_ready") is True
    )
    phase5_retirement_context_ready = (
        readiness_context.get("python_retirement_phase5_context_ready") is True
    )
    python_retirement_still_blocked = (
        readiness_context.get("python_retirement_still_blocked") is True
    )
    phase5_production_python_retirement_ready = (
        readiness_context.get("production_python_retirement_ready") is True
    )
    rust_only_production_verification_ready = (
        readiness_context.get("rust_only_production_verification_ready") is True
        and _rust_only_production_verification_ready(production_verification_context)
    )
    post_retirement_strategy_bound = _post_retirement_strategy_bound(
        post_retirement_strategy_context,
        source_ref=post_retirement_strategy_ref,
    )
    python_rollback_runtime_removal_bound = _rollback_runtime_removal_bound(
        python_rollback_runtime_removal_context,
        source_ref=python_rollback_runtime_removal_ref,
    )
    storage_still_blocked = (
        storage_context.get("storage_artifact_handoff_still_blocked") is True
        or readiness_context.get("storage_artifact_handoff_still_blocked") is True
        or restore_storage_context.get("storage_artifact_handoff_still_blocked") is True
    )
    restore_storage_readiness_ready = (
        restore_storage_context.get("restore_storage_readiness_current_ready") is True
        and restore_storage_context.get("restore_storage_readiness_still_blocked") is True
    )
    cleanup_handoff_partial_ready = (
        cleanup_context.get("cleanup_handoff_partial_progress_ready") is True
        and cleanup_context.get("cleanup_handoff_current_bound") is True
        and cleanup_context.get("cleanup_handoff_evidence_still_blocked") is True
        and cleanup_context.get("live_cleanup_handoff_still_blocked") is True
        and cleanup_context.get("storage_artifact_handoff_still_blocked") is True
    )
    source_chain_ready = (
        truth_ready
        and phase5_partial_ready
        and approval_review_partial_ready
        and phase5_retirement_context_ready
        and rust_only_production_verification_ready
        and post_retirement_strategy_bound
        and python_rollback_runtime_removal_bound
        and storage_handoff_dependency_blockers_bound
        and storage_handoff_approval_request_bound
        and storage_handoff_approval_request_not_overaccepted
        and storage_artifact_handoff_candidate_packet_bound
        and approval_review_closure_candidate_packet_bound
        and rollback_discoverability_ready_ref_bound
        and manifest_flip_candidate_packet_bound
        and external_storage_signoff_candidate_packet_bound
        and cleanup_handoff_candidate_packet_bound
        and storage_approval_candidate_packet_bound
        and restore_storage_readiness_ready
        and cleanup_handoff_partial_ready
    )

    phase5_context_ref = truth_summary.get(
        "source_phase5_completion_context_path", _display(PHASE5_COMPLETION_CURRENT)
    )
    domains: dict[str, dict[str, Any]] = {}
    blocker_refs = {
        "rust_only_production_profile_ready": "Rust-only production profile is not proven; Python backend/worker/scheduler remain active production surfaces.",
        "no_python_production_runtime_refs": "Production-path grep is not clean; Python runtime references remain expected until Phase 6.",
        "python_fastapi_not_production_ingress": "Public ingress is not yet source-bound to Rust-owned broad /api plus no mounted public Python router rollback target.",
        "python_taskiq_not_production_runtime": "Python TaskIQ broker/scheduler surfaces remain active before runtime/scheduler handoff.",
        "post_retirement_rollback_ready": "Post-retirement rollback ADR/drill is not approved; Python remains rollback target through Phases 0-5.",
        "migration_strategy_ready": "Rust-only migration ownership strategy is not approved; Alembic/Python migration history remains active/offline truth.",
    }
    for domain in EXPECTED_RETIREMENT_DOMAINS:
        domains[domain] = {
            "ready": False,
            "evidence_ref": "",
            "blocker_ref": blocker_refs[domain],
        }
    if broad_public_api_cutover_ready:
        domains["python_fastapi_not_production_ingress"] = {
            "ready": True,
            "evidence_ref": phase5_context_ref,
            "blocker_ref": "",
        }
    if runtime_scheduler_handoff_ready:
        domains["python_taskiq_not_production_runtime"] = {
            "ready": True,
            "evidence_ref": phase5_context_ref,
            "blocker_ref": "",
        }
    production_profile_bound = (
        production_profile_context.get("current_binding_ready") is True
        and production_profile_context.get("summary_kind")
        == "rust_only_production_profile_current"
    )
    production_profile_ref = truth_summary.get(
        "source_production_profile_context_path",
        _display(PRODUCTION_PROFILE_CURRENT),
    )
    production_profile_domains = production_profile_context.get("retirement_domains")
    if isinstance(production_profile_domains, dict):
        for domain in (
            "rust_only_production_profile_ready",
            "no_python_production_runtime_refs",
        ):
            source_domain = production_profile_domains.get(domain)
            if isinstance(source_domain, dict):
                domains[domain] = {
                    "ready": source_domain.get("ready") is True,
                    "evidence_ref": source_domain.get(
                        "evidence_ref", production_profile_ref
                    ),
                    "blocker_ref": source_domain.get("blocker_ref", ""),
                }
    production_path_grep = production_profile_context.get("production_path_grep")
    if not isinstance(production_path_grep, dict):
        production_path_grep = {
            "ready": False,
            "evidence_ref": production_profile_ref if production_profile_bound else "",
            "blocker_ref": "Production-path grep is intentionally not clean until Phase 6 retirement removes production Python runtime references.",
        }
    if production_path_grep.get("ready") is True:
        remaining_gate_prefix = (
            "Storage/artifact, approval/review, Phase 5, post-retirement rollback, "
            "and migration-history"
        )
        if not rust_only_production_verification_ready:
            remaining_gate_prefix = (
                "Storage/artifact, approval/review, Phase 5, post-retirement "
                "rollback, migration-history, and Rust-only production verification"
            )
        remaining_gate_sentence = (
            f"{remaining_gate_prefix} gates remain incomplete. Production path grep is clean for "
            "the default production runtime; production Python retirement is ready "
            "only when the production runtime domains and Rust-only production "
            "verification are both source-bound."
        )
    else:
        remaining_gate_prefix = "Storage/artifact, post-retirement rollback"
        if not rust_only_production_verification_ready:
            remaining_gate_prefix = (
                "Storage/artifact, post-retirement rollback, Rust-only production "
                "verification"
            )
        remaining_gate_sentence = (
            f"{remaining_gate_prefix}, and production path grep gates remain incomplete."
        )

    production_retirement_domains_ready = all(
        domains[domain].get("ready") is True and bool(domains[domain].get("evidence_ref"))
        for domain in PRODUCTION_RETIREMENT_DOMAINS
    )
    production_python_retirement_ready = (
        source_chain_ready
        and production_retirement_domains_ready
        and rust_only_production_verification_ready
    )
    post_retirement_rollback_still_blocked = (
        post_retirement_strategy_bound
        and python_rollback_runtime_removal_bound
        and domains["post_retirement_rollback_ready"].get("ready") is False
    )
    migration_strategy_still_blocked = (
        post_retirement_strategy_bound
        and python_rollback_runtime_removal_bound
        and domains["migration_strategy_ready"].get("ready") is False
    )

    result = {
        "summary_kind": "python_retirement_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "python_retirement_blocker_audit": _display(PYTHON_RETIREMENT_AUDIT),
            "phase5_completion_context": truth_summary.get(
                "source_phase5_completion_context_path", _display(PHASE5_COMPLETION_CURRENT)
            ),
            "phase5_blockers": _display(PHASE5_BLOCKERS),
            "broad_public_api_blocker_audit": _display(BROAD_PUBLIC_API_BLOCKER_AUDIT),
            "auth_retirement_blocker_audit": _display(AUTH_RETIREMENT_BLOCKER_AUDIT),
            "runtime_scheduler_blocker_audit": _display(RUNTIME_SCHEDULER_BLOCKER_AUDIT),
            "storage_artifact_blocker_audit": _display(STORAGE_ARTIFACT_BLOCKER_AUDIT),
            "approval_review_blocker_audit": _display(APPROVAL_REVIEW_BLOCKER_AUDIT),
            "phase5_completion_readiness_audit": _display(PHASE5_COMPLETION_READINESS_AUDIT),
            "approval_review_current_context": _display(
                APPROVAL_REVIEW_CLOSURE_CURRENT
            ),
            "production_profile_current_context": truth_summary.get(
                "source_production_profile_context_path",
                _display(PRODUCTION_PROFILE_CURRENT),
            ),
            "rust_only_production_verification_current_context": truth_summary.get(
                "source_rust_only_production_verification_context_path",
                _display(RUST_ONLY_PRODUCTION_VERIFICATION_CURRENT),
            ),
            "post_retirement_strategy_current_context": truth_summary.get(
                "source_post_retirement_strategy_context_path",
                _display(POST_RETIREMENT_STRATEGY_CURRENT),
            ),
            "python_rollback_runtime_removal_current_context": truth_summary.get(
                "source_python_rollback_runtime_removal_context_path",
                _display(PYTHON_ROLLBACK_RUNTIME_REMOVAL_CURRENT),
            ),
            "storage_handoff_dependency_blockers_current_context": (
                storage_handoff_dependency_blockers_ref
            ),
            "storage_handoff_approval_request_current_context": (
                storage_handoff_approval_request_ref
            ),
            "backend_rust_readme": _display(BACKEND_RUST_README),
            "verification_evidence": _display(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "python_retirement_blocker_truth_ready": truth_ready,
            "phase5_current_partial_progress_ready": phase5_partial_ready,
            "approval_review_partial_progress_ready": approval_review_partial_ready,
            "restore_storage_readiness_current_ready": (
                restore_storage_readiness_ready
            ),
            "cleanup_handoff_partial_progress_ready": (
                cleanup_handoff_partial_ready
            ),
            "production_profile_current_bound": production_profile_bound,
            "rust_only_production_verification_current_bound": (
                _rust_only_production_verification_ready(
                    production_verification_context
                )
            ),
            "post_retirement_strategy_current_bound": (
                post_retirement_strategy_bound
            ),
            "post_retirement_strategy_ref_shape_ready": (
                post_retirement_strategy_ref_shape_ready
            ),
            "python_rollback_runtime_removal_current_bound": (
                python_rollback_runtime_removal_bound
            ),
            "python_rollback_runtime_removal_ref_shape_ready": (
                python_rollback_runtime_removal_ref_shape_ready
            ),
            "storage_handoff_dependency_blockers_current_bound": (
                storage_handoff_dependency_blockers_bound
            ),
            "storage_handoff_dependency_blockers_ref_shape_ready": (
                storage_handoff_dependency_blockers_context["ref_shape_ready"]
            ),
            "storage_handoff_dependency_blockers_current_ready": (
                storage_handoff_dependency_blockers_context[
                    "storage_handoff_dependency_blockers_current_ready"
                ]
            ),
            "storage_handoff_dependency_rows_still_blocked": (
                storage_handoff_dependency_blockers_context[
                    "handoff_blocking_dependency_rows_still_blocked"
                ]
            ),
            "storage_migration_adr_approval_ready": (
                storage_handoff_dependency_blockers_context[
                    "storage_migration_adr_approval_ready_without_handoff"
                ]
            ),
            "storage_handoff_dependency_blockers_request_current_bound": (
                storage_handoff_dependency_blockers_context[
                    "storage_handoff_approval_request_current_bound"
                ]
            ),
            "storage_handoff_dependency_blockers_request_not_accepted": (
                storage_handoff_dependency_blockers_context[
                    "storage_handoff_approval_request_not_accepted"
                ]
            ),
            "storage_handoff_dependency_blockers_request_not_overaccepted": (
                storage_handoff_dependency_blockers_context[
                    "storage_handoff_approval_request_not_overaccepted"
                ]
            ),
            "storage_handoff_dependency_blockers_request_preserves_final_stop_lines": (
                storage_handoff_dependency_blockers_context[
                    "storage_handoff_approval_request_preserves_final_stop_lines"
                ]
            ),
            "storage_handoff_approval_request_current_bound": (
                storage_handoff_approval_request_bound
            ),
            "storage_handoff_approval_request_phase5_context_bound": (
                storage_handoff_approval_request_context["phase5_context_bound"]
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
            "storage_artifact_handoff_candidate_packet_shape_bound": (
                storage_artifact_handoff_candidate_packet_bound
            ),
            "storage_artifact_handoff_candidate_packet_not_accepted": (
                storage_artifact_handoff_candidate_packet_context[
                    "candidate_packet_not_accepted"
                ]
            ),
            "approval_review_closure_candidate_packet_shape_bound": (
                approval_review_closure_candidate_packet_bound
            ),
            "approval_review_closure_candidate_packet_not_accepted": (
                approval_review_closure_candidate_packet_context[
                    "candidate_packet_not_accepted"
                ]
            ),
            "rollback_discoverability_ready_ref_context_bound": (
                rollback_discoverability_ready_ref_context[
                    "rollback_discoverability_ready_ref_context_bound"
                ]
            ),
            "rollback_discoverability_ready_ref_not_authority": (
                rollback_discoverability_ready_ref_context["ready_ref_not_authority"]
            ),
            "rollback_discoverability_ready_ref_bound": (
                rollback_discoverability_ready_ref_bound
            ),
            "manifest_flip_candidate_packet_shape_bound": (
                manifest_flip_candidate_packet_bound
            ),
            "manifest_flip_candidate_packet_not_accepted": (
                manifest_flip_candidate_packet_context[
                    "candidate_packet_not_accepted"
                ]
            ),
            "external_storage_signoff_candidate_packet_shape_bound": (
                external_storage_signoff_candidate_packet_bound
            ),
            "external_storage_signoff_candidate_packet_not_accepted": (
                external_storage_signoff_candidate_packet_context[
                    "candidate_packet_not_accepted"
                ]
            ),
            "cleanup_handoff_candidate_packet_shape_bound": (
                cleanup_handoff_candidate_packet_bound
            ),
            "cleanup_handoff_candidate_packet_not_accepted": (
                cleanup_handoff_candidate_packet_context[
                    "candidate_packet_not_accepted"
                ]
            ),
            "storage_approval_candidate_packet_shape_bound": (
                storage_approval_candidate_packet_bound
            ),
            "storage_approval_candidate_packet_not_accepted": (
                storage_approval_candidate_packet_context[
                    "candidate_packet_not_accepted"
                ]
            ),
            "rust_only_production_verification_ready": (
                rust_only_production_verification_ready
            ),
            "production_retirement_domains_ready": (
                production_retirement_domains_ready
            ),
            "production_python_retirement_ready": (
                production_python_retirement_ready
            ),
            "phase5_production_python_retirement_ready": (
                phase5_production_python_retirement_ready
            ),
            "python_retirement_still_blocked": python_retirement_still_blocked,
            "post_retirement_rollback_still_blocked": (
                post_retirement_rollback_still_blocked
            ),
            "migration_strategy_still_blocked": migration_strategy_still_blocked,
            "storage_artifact_handoff_still_blocked": storage_still_blocked,
            "source_chain_ready": source_chain_ready,
            "all_retirement_domains_still_blocked": all(
                not domain.get("ready") for domain in domains.values()
            ),
            "production_path_grep_still_blocked": (
                production_path_grep.get("ready") is not True
            ),
            "retirement_dependency_chain_still_blocked": True,
            "python_retirement_nonclaims_preserved": truth_ready,
        },
        "retirement_domains": domains,
        "domains": domains,
        "production_path_grep": production_path_grep,
        "stop_line": {
            "phase5_completion_ready": False,
            "broad_public_api_cutover_ready": broad_public_api_cutover_ready,
            "runtime_scheduler_handoff_ready": runtime_scheduler_handoff_ready,
            "storage_artifact_handoff_ready": False,
            "approval_review_closure_ready": False,
            "python_retirement_ready": production_python_retirement_ready,
            "post_retirement_strategy_current_ready": (
                post_retirement_strategy_bound
            ),
            "python_rollback_runtime_removal_current_ready": (
                python_rollback_runtime_removal_bound
            ),
            "post_retirement_rollback_ready": False,
            "migration_strategy_ready": False,
            "rust_only_production_verification_ready": (
                rust_only_production_verification_ready
            ),
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": source_chain_ready,
        "phase5_current_partial_progress": readiness_context,
        "approval_review_partial_progress": approval_review_context,
        "storage_artifact_partial_progress": storage_context,
        "restore_storage_readiness_current": restore_storage_context,
        "cleanup_handoff_partial_progress": cleanup_context,
        "storage_handoff_dependency_blockers_current": (
            storage_handoff_dependency_blockers_context
        ),
        "storage_handoff_approval_request_current": (
            storage_handoff_approval_request_context
        ),
        "storage_artifact_handoff_candidate_packet": (
            storage_artifact_handoff_candidate_packet_context
        ),
        "approval_review_closure_candidate_packet": (
            approval_review_closure_candidate_packet_context
        ),
        "rollback_discoverability_after_real_handoff_ready_ref_context": (
            rollback_discoverability_ready_ref_context
        ),
        "route_owner_manifest_storage_flip_candidate_packet": (
            manifest_flip_candidate_packet_context
        ),
        "external_storage_signoff_candidate_packet": (
            external_storage_signoff_candidate_packet_context
        ),
        "cleanup_handoff_candidate_packet": cleanup_handoff_candidate_packet_context,
        "storage_approval_candidate_packet": storage_approval_candidate_packet_context,
        "production_profile_current": production_profile_context,
        "rust_only_production_verification_current": production_verification_context,
        "post_retirement_strategy_current": post_retirement_strategy_context,
        "python_rollback_runtime_removal_current": (
            python_rollback_runtime_removal_context
        ),
        "conclusion": (
            "Python retirement current evidence is source-bound as production "
            "runtime retirement truth: broad public /api ingress is bound to "
            "current Phase 5 truth as Rust-owned, Python TaskIQ scheduler/worker "
            "runtime is bound out of the default production path when the source "
            "audit says so, and production profile grep is clean only for the "
            "default production runtime. "
            "Post-retirement rollback and migration-history gates remain explicit "
            "false stop-lines. "
            if production_python_retirement_ready
            else
            "Python retirement current evidence is source-bound as blocked current "
            "truth: broad public /api ingress is bound to current Phase 5 truth as "
            "Rust-owned and Python TaskIQ scheduler/worker runtime is bound out of "
            "the default production path when the source audit says so, while "
            "approval/review closure is explicitly current-bound as pending-signoff-only, "
            "and restore/storage readiness is bound as blocked current evidence only. "
        )
        + f"{remaining_gate_sentence} "
        + (
            "This artifact does not authorize Phase 5 decommission, post-retirement "
            "rollback removal, migration-history retirement, or deletion of historical "
            "Python docs/tests/offline migration history."
        ),
    }
    authorization_source_summaries = {
        "phase5_completion_current": truth_summary.get(
            "source_phase5_completion_summary"
        ),
    }
    authorization_source_refs = {
        "phase5_completion_current": truth_summary.get(
            "source_phase5_completion_context_path",
            _display(PHASE5_COMPLETION_CURRENT),
        ),
    }
    authorization = _embedded_authorization_from_sources(
        summaries=authorization_source_summaries,
        source_refs=authorization_source_refs,
    )
    if authorization is not None:
        auth, authorization_ref = authorization
        if _authorization_prechecks_ready(
            auth=auth,
            summaries=authorization_source_summaries,
            source_refs=authorization_source_refs,
        ):
            result = _apply_authorized_python_retirement(
                result,
                auth=auth,
                authorization_ref=authorization_ref,
            )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize Python retirement current evidence as blocked truth without "
            "claiming Phase 5 decommission or completed retirement."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/python-retirement-current/summary.json.",
    )
    parser.add_argument(
        "--phase5-summary",
        type=Path,
        default=PHASE5_COMPLETION_CURRENT,
        help=(
            "Optional Phase 5 completion-readiness summary. The default auto-selects "
            "the current numbered phase5-completion-readiness-truth-audit-g*/summary.json "
            "when the canonical current path is absent."
        ),
    )
    args = parser.parse_args()

    phase5_path = args.phase5_summary if args.phase5_summary.is_absolute() else REPO_ROOT / args.phase5_summary
    phase5_path = _resolve_phase5_summary_path(phase5_path)
    truth_summary = _build_truth_summary(
        _read_json_if_exists(phase5_path),
        phase5_completion_source=phase5_path,
    )
    summary = build_summary(truth_summary=truth_summary)
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[python-retirement-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
