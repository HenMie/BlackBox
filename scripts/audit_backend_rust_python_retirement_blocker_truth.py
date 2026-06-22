#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
BROAD_PUBLIC_API_BLOCKER_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_broad_public_api_blocker_truth.py"
)
AUTH_RETIREMENT_BLOCKER_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_auth_retirement_blocker_truth.py"
)
RUNTIME_SCHEDULER_BLOCKER_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py"
)
STORAGE_ARTIFACT_BLOCKER_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_storage_artifact_blocker_truth.py"
)
APPROVAL_REVIEW_BLOCKER_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_approval_review_blocker_truth.py"
)
PHASE5_COMPLETION_READINESS_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_phase5_completion_readiness_truth.py"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
PYTHON_RETIREMENT_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/python-retirement-current/summary.json"
)
PHASE5_COMPLETION_READINESS_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/phase5-completion-readiness-truth-audit/summary.json"
)


def now_utc_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ensure_artifact_dir(path: Path | None) -> Path:
    if path is not None:
        artifact_dir = path if path.is_absolute() else (REPO_ROOT / path)
        artifact_dir = artifact_dir.resolve()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        return artifact_dir
    artifact_dir = (
        REPO_ROOT
        / ".omx"
        / "artifacts"
        / f"backend-rust-python-retirement-blocker-truth-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _read(path: Path) -> str:
    return path.read_text()


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        return None
    return payload


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    start = lines.index(heading) + 1
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def _table_rows(markdown: str, heading: str) -> list[dict[str, str]]:
    lines = markdown.splitlines()
    start = lines.index(heading)
    table_start = start + 1
    while table_start < len(lines) and not lines[table_start].startswith("|"):
        table_start += 1
    headers = [cell.strip() for cell in lines[table_start].split("|")[1:-1]]
    rows: list[dict[str, str]] = []
    for line in lines[table_start + 2 :]:
        if not line.startswith("|"):
            break
        values = [cell.strip() for cell in line.split("|")[1:-1]]
        rows.append(dict(zip(headers, values, strict=True)))
    return rows


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    truthful_statement = _normalize(_section(content, "## Truthful current statement"))
    rows = _table_rows(content, "## Current blocker matrix")
    broad_row = next(
        row
        for row in rows
        if row["Blocker"] == "Broad public `/api` route ownership now defaults to Rust"
    )
    auth_row = next(
        row for row in rows if row["Blocker"] == "Auth route-family Python rollback dependency is retired"
    )
    runtime_row = next(
        row
        for row in rows
        if row["Blocker"] == "Runtime/scheduler ownership is source-bound Rust default"
    )
    storage_row = next(
        row
        for row in rows
        if row["Blocker"] == "Storage / artifact ownership still remains Python"
    )
    approval_row = next(
        row
        for row in rows
        if row["Blocker"] == "Approval and shadow-review gates remain open"
    )
    return {
        "indexes_python_retirement_blocker_subaudits": _has_all(
            truthful_statement,
            "`scripts/audit_backend_rust_python_retirement_blocker_truth.py`",
            "active Python ownership surfaces",
            "open approval/review gates",
            "Phase E/G exact remaining gaps",
            "Phase 5 completion-readiness answer",
            "Phase 5 decommission",
        ),
        "keeps_python_retirement_blocker_pending_only": _has_all(
            broad_row["Why Phase 5 is still blocked"],
            "Broad public `/api` ingress no longer blocks Phase 5",
            "does not prove Python retirement",
        )
        and _has_all(
            auth_row["Why Phase 5 is still blocked"],
            "Auth no longer blocks Phase 5 via a Python auth rollback target",
        )
        and _has_all(
            runtime_row["Why Phase 5 is still blocked"],
            "Runtime/scheduler handoff no longer blocks Phase 5 readiness",
            "completed Python retirement",
            "Python TaskIQ files remain rollback/reference and historical evidence",
        )
        and _has_all(
            storage_row["Why Phase 5 is still blocked"],
            "Python still owns discoverability, archive layout, restore safety, cleanup",
        )
        and _has_all(
            approval_row["Why Phase 5 is still blocked"],
            "not yet fully approved for broader handoff decisions",
        )
        and _has_all(
            truthful_statement,
            "The Python retirement blocker now also points back to executable `scripts/audit_backend_rust_python_retirement_blocker_truth.py` blocker truth only: it keeps the active Python ownership surfaces, open approval/review gates, Phase E/G exact remaining gaps, Phase 5 completion-readiness answer, README index, and verification map synchronized as Python retirement blocked by current repo truth rather than drifting into implied owner-handoff closure or Phase 5 decommission.",
            "Python retirement is still blocked by active Python ownership in storage/artifact surfaces plus production-path grep, rollback, migration-history, and Rust-only production verification gates.",
            "Python retirement is also still blocked by open approval/review gates",
        )
        and _has_all(
            normalized,
            "This artifact does **not** approve Phase 5 decommission.",
            "- Python retirement",
            "- completed Phase 5 Python decommission",
        ),
    }

def audit_broad_public_api_blocker(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_broad_public_api_cutover_python_retirement_boundary": _has_all(
            normalized,
            "default public `/api` gateway surface now lands on Rust via DEFAULT_API_UPSTREAM",
            "does **not** prove Python retirement",
        )
    }


def audit_auth_retirement_blocker(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_auth_blocker_distinct_from_python_retirement": _has_all(
            normalized,
            "old auth-specific Python rollback blocker is retired",
            "without drifting into broad public `/api` cutover",
            "non-auth Python router retirement",
            "Phase 5 decommission",
            "or Python retirement",
            "does **not** prove Python retirement",
        )
    }


def audit_runtime_scheduler_blocker(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_runtime_scheduler_blocker_distinct_from_python_retirement": _has_all(
            normalized,
            "runtime/scheduler handoff is source-bound ready for the runtime lane only",
            "does **not** prove Python retirement",
        )
    }


def audit_storage_artifact_blocker(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_storage_blocker_distinct_from_python_retirement": _has_all(
            normalized,
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Python retirement",
        )
    }


def audit_approval_review_blocker(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_approval_review_blocker_distinct_from_python_retirement": _has_all(
            normalized,
            "does **not** prove external approver sign-off",
            "does **not** prove Python retirement",
        )
    }


def audit_phase5_completion_readiness(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_phase5_completion_answer_blocking_python_retirement": _has_all(
            normalized,
            '"python_retirement_ready": "python_retirement_ready" not in blocked_by,',
            "blocked_by.append(\"python_retirement_ready\")",
            "Python retirement still blocked",
            "phase_e_g_current_partial_progress",
            "remaining_flow_plan_current_partial_progress",
            "phase5_completion_truth_ready",
            "phase_e_g_current_partial_progress_ready",
            "full_replacement_current_plan_partial_progress_ready",
            "full_replacement_current_plan_truth_ready",
            "broad_api_readiness_current_partial_progress_ready",
            "broad_api_readiness_gate_truth_ready",
            "phase_f_broad_cutover_still_blocked",
            "leader_only_f3_cutover_still_blocked",
            "phase_e_g_gap_closure_still_blocked",
            "approval-first planning truth only",
            "bounded runtime/storage/route-family prep context only",
        )
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_python_retirement_blocker_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_python_retirement_blocker_truth.py`",
            "broad public `/api` ingress now defaults to Rust",
            "no mounted public Python router rollback target",
            "runtime/scheduler",
            "storage/artifact",
            "approval/review",
            "Phase 5 completion-readiness",
            "phase_e_g_current_partial_progress",
            "remaining_flow_plan_current_partial_progress",
            "phase5_completion_truth_ready=true",
            "phase_e_g_current_partial_progress_ready=true",
            "remaining_flow_plan_truth_ready=true",
            "full_replacement_current_plan_partial_progress_ready=true",
            "full_replacement_current_plan_truth_ready=true",
            "broad_api_readiness_current_partial_progress_ready=true",
            "broad_api_readiness_gate_truth_ready=true",
            "phase_f_broad_cutover_ready=true",
            "leader_only_f3_cutover_allowed_now=true",
            "phase_e_g_gap_closure_still_blocked=true",
            "storage_artifact_partial_progress",
            "restore_artifact_partial_prerequisites_ready=true",
            "approval-first planning truth only",
            "bounded runtime/storage/route-family prep context only",
            "Python retirement stays executable as blocked-by-current-repo-truth",
        ),
        "keeps_python_retirement_nonclaims_explicit": _has_all(
            normalized,
            "The Python-retirement blocker truth audit is **not** broad public `/api` ingress cutover proof",
            "**not** public Python router rollback restoration",
            "**not** full runtime/scheduler handoff",
            "**not** storage/artifact ownership handoff",
            "**not** approval/review closure",
            "**not** Phase 5 decommission",
            "**not** completed Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Python-retirement blocker truth audit")
    normalized = _normalize(section)
    return {
        "indexes_python_retirement_blocker_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_python_retirement_blocker_truth.py --artifacts-dir .omx/artifacts/python-retirement-blocker-truth-audit",
            "phase5-decommission-blockers-20260329.md",
            "audit_backend_rust_broad_public_api_blocker_truth.py",
            "audit_backend_rust_auth_retirement_blocker_truth.py",
            "audit_backend_rust_runtime_scheduler_blocker_truth.py",
            "audit_backend_rust_storage_artifact_blocker_truth.py",
            "audit_backend_rust_approval_review_blocker_truth.py",
            "audit_backend_rust_phase5_completion_readiness_truth.py",
            "phase_e_g_current_partial_progress",
            "remaining_flow_plan_current_partial_progress",
            "phase5_completion_truth_ready=true",
            "phase_e_g_current_partial_progress_ready=true",
            "remaining_flow_plan_truth_ready=true",
            "full_replacement_current_plan_partial_progress_ready=true",
            "full_replacement_current_plan_truth_ready=true",
            "broad_api_readiness_current_partial_progress_ready=true",
            "broad_api_readiness_gate_truth_ready=true",
            "phase_f_broad_cutover_ready=true",
            "leader_only_f3_cutover_allowed_now=true",
            "phase_e_g_gap_closure_still_blocked=true",
            "storage_artifact_partial_progress",
            "restore_artifact_partial_prerequisites_ready=true",
            "approval-first planning truth only",
            "bounded runtime/storage/route-family prep context only",
            "Python retirement blocked by current repo truth",
        ),
        "keeps_python_retirement_verification_nonclaims_explicit": _has_all(
            section,
            "does **not** prove broad public `/api` ingress cutover is enough for retirement",
            "does **not** prove public Python router rollback restoration",
            "runtime/scheduler handoff is source-bound ready for the runtime lane only",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove approval/review closure",
            "does **not** prove Phase 5 decommission",
            "does **not** prove completed Python retirement",
            "does **not** prove Phase 5 blocker closure",
        ),
    }


EXPECTED_RETIREMENT_DOMAINS = (
    "rust_only_production_profile_ready",
    "no_python_production_runtime_refs",
    "python_fastapi_not_production_ingress",
    "python_taskiq_not_production_runtime",
    "post_retirement_rollback_ready",
    "migration_strategy_ready",
)


def _retirement_domain_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def python_retirement_summary_gates(
    python_retirement_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not python_retirement_summary:
        return {
            "python_retirement_current_ready": False,
            "all_retirement_domains_ready": False,
            "retirement_dependency_chain_ready": False,
            "production_path_grep_ready": False,
            "python_retirement_nonclaims_preserved": False,
        }

    domains = python_retirement_summary.get("retirement_domains")
    if not isinstance(domains, dict):
        domains = python_retirement_summary.get("domains")
    if not isinstance(domains, dict):
        domains = {}

    all_domains_ready = all(
        _retirement_domain_ready(domains.get(domain))
        for domain in EXPECTED_RETIREMENT_DOMAINS
    )
    production_path_grep = python_retirement_summary.get("production_path_grep")
    production_path_grep_ready = _retirement_domain_ready(production_path_grep)

    stop_line = python_retirement_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("phase5_completion_ready") is True
        and stop_line.get("broad_public_api_cutover_ready") is True
        and stop_line.get("runtime_scheduler_handoff_ready") is True
        and stop_line.get("storage_artifact_handoff_ready") is True
        and stop_line.get("approval_review_closure_ready") is True
        and stop_line.get("python_retirement_ready") is True
        and stop_line.get("post_retirement_rollback_ready") is True
        and stop_line.get("rust_only_production_verification_ready") is True
    )

    non_claims = " ".join(python_retirement_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not authorize deleting historical Python docs or tests."
        in non_claims
        and "It does not authorize removing offline migration history." in non_claims
    )
    current_ready = (
        all_domains_ready
        and production_path_grep_ready
        and dependency_ready
        and nonclaims_preserved
    )
    return {
        "python_retirement_current_ready": current_ready,
        "all_retirement_domains_ready": all_domains_ready,
        "retirement_dependency_chain_ready": dependency_ready,
        "production_path_grep_ready": production_path_grep_ready,
        "python_retirement_nonclaims_preserved": nonclaims_preserved,
    }


def storage_artifact_partial_progress_from_phase5(
    phase5_completion_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(phase5_completion_summary, dict):
        return {
            "storage_artifact_partial_progress_ready": False,
            "restore_artifact_partial_prerequisites_ready": False,
            "storage_artifact_handoff_still_blocked": False,
            "phase5_storage_readiness_still_blocked": False,
            "python_retirement_still_blocked": False,
        }

    progress = phase5_completion_summary.get("storage_artifact_partial_progress")
    if not isinstance(progress, dict):
        progress = {}
    readiness = phase5_completion_summary.get("readiness")
    if not isinstance(readiness, dict):
        readiness = {}

    partial_ready = (
        progress.get("storage_artifact_partial_progress_ready") is True
        and progress.get("restore_artifact_partial_prerequisites_ready") is True
        and progress.get("storage_artifact_handoff_still_blocked") is True
    )
    phase5_storage_blocked = (
        readiness.get("storage_artifact_handoff_ready") is False
    )
    python_retirement_blocked = readiness.get("python_retirement_ready") is False

    return {
        "storage_artifact_partial_progress_ready": partial_ready,
        "restore_artifact_partial_prerequisites_ready": (
            progress.get("restore_artifact_partial_prerequisites_ready") is True
        ),
        "storage_artifact_handoff_still_blocked": (
            progress.get("storage_artifact_handoff_still_blocked") is True
        ),
        "phase5_storage_readiness_still_blocked": phase5_storage_blocked,
        "python_retirement_still_blocked": python_retirement_blocked,
    }


def restore_storage_readiness_current_from_phase5(
    phase5_completion_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(phase5_completion_summary, dict):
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

    progress = phase5_completion_summary.get("restore_storage_readiness_current")
    if not isinstance(progress, dict):
        progress = {}

    return {
        "restore_storage_readiness_current_ready": (
            progress.get("restore_storage_readiness_current_ready") is True
        ),
        "restore_external_storage_signoff_current_bound": (
            progress.get("restore_external_storage_signoff_current_bound") is True
        ),
        "restore_manifest_storage_flip_current_bound": (
            progress.get("restore_manifest_storage_flip_current_bound") is True
        ),
        "storage_approval_current_bound": (
            progress.get("storage_approval_current_bound") is True
        ),
        "external_storage_signoff_still_blocked": (
            progress.get("external_storage_signoff_still_blocked") is True
        ),
        "route_owner_manifest_storage_flip_still_blocked": (
            progress.get("route_owner_manifest_storage_flip_still_blocked") is True
        ),
        "storage_approval_verdict_still_blocked": (
            progress.get("storage_approval_verdict_still_blocked") is True
        ),
        "restore_storage_readiness_still_blocked": (
            progress.get("restore_storage_readiness_still_blocked") is True
        ),
        "storage_artifact_handoff_still_blocked": (
            progress.get("storage_artifact_handoff_still_blocked") is True
        ),
        "python_retirement_still_blocked": (
            progress.get("python_retirement_still_blocked") is True
        ),
    }


def phase5_current_partial_progress_from_summary(
    phase5_completion_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(phase5_completion_summary, dict):
        return {
            "phase5_current_partial_progress_ready": False,
            "phase5_completion_truth_ready": False,
            "phase5_completion_still_blocked": False,
            "phase_e_g_current_partial_progress_ready": False,
            "phase_e_g_gap_truth_ready": False,
            "remaining_flow_plan_current_partial_progress_ready": False,
            "remaining_flow_plan_truth_ready": False,
            "full_replacement_current_plan_partial_progress_ready": False,
            "full_replacement_current_plan_truth_ready": False,
            "broad_api_readiness_current_partial_progress_ready": False,
            "broad_api_readiness_gate_truth_ready": False,
            "phase_f_broad_cutover_still_blocked": False,
            "leader_only_f3_cutover_still_blocked": False,
            "storage_artifact_partial_progress_ready": False,
            "storage_artifact_handoff_still_blocked": False,
            "broad_public_api_cutover_still_blocked": False,
            "python_retirement_still_blocked": False,
            "safe_current_lane_still_bounded_prep": False,
            "remaining_flow_plan_still_approval_first_only": False,
            "phase_e_g_gap_closure_still_blocked": False,
        }

    stop_line = phase5_completion_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    readiness = phase5_completion_summary.get("readiness")
    if not isinstance(readiness, dict):
        readiness = {}
    progress = phase5_completion_summary.get("phase_e_g_current_partial_progress")
    if not isinstance(progress, dict):
        progress = {}

    phase5_completion_truth_ready = (
        stop_line.get("phase5_completion_truth_ready") is True
    )
    phase5_completion_still_blocked = (
        phase5_completion_summary.get("phase5_completion_ready") is False
        and readiness.get("python_retirement_ready") is False
    )
    phase_e_g_partial_ready = (
        progress.get("phase_e_g_current_partial_progress_ready") is True
    )
    phase_e_g_truth_ready = progress.get("phase_e_g_gap_truth_ready") is True
    remaining_flow_partial_ready = (
        progress.get("remaining_flow_plan_current_partial_progress_ready") is True
    )
    remaining_flow_truth_ready = (
        progress.get("remaining_flow_plan_truth_ready") is True
    )
    current_plan_partial_ready = (
        progress.get("full_replacement_current_plan_partial_progress_ready") is True
    )
    current_plan_truth_ready = (
        progress.get("full_replacement_current_plan_truth_ready") is True
    )
    broad_api_readiness_current_partial_progress_ready = (
        progress.get("broad_api_readiness_current_partial_progress_ready") is True
    )
    broad_api_readiness_gate_truth_ready = (
        progress.get("broad_api_readiness_gate_truth_ready") is True
    )
    phase_f_broad_cutover_still_blocked = (
        progress.get("phase_f_broad_cutover_still_blocked") is True
    )
    leader_only_f3_cutover_still_blocked = (
        progress.get("leader_only_f3_cutover_still_blocked") is True
    )
    storage_partial_ready = (
        progress.get("storage_artifact_partial_progress_ready") is True
    )
    storage_still_blocked = (
        progress.get("storage_artifact_handoff_still_blocked") is True
    )
    broad_api_still_blocked = (
        progress.get("broad_public_api_cutover_still_blocked") is True
    )
    python_retirement_still_blocked = (
        progress.get("python_retirement_still_blocked") is True
    )
    safe_current_lane = progress.get("safe_current_lane_still_bounded_prep") is True
    approval_first_only = (
        progress.get("remaining_flow_plan_still_approval_first_only") is True
    )
    phase_e_g_gap_closure_still_blocked = (
        progress.get("phase_e_g_gap_closure_still_blocked") is True
    )

    partial_progress_ready = (
        phase5_completion_truth_ready
        and phase5_completion_still_blocked
        and phase_e_g_partial_ready
        and phase_e_g_truth_ready
        and remaining_flow_partial_ready
        and remaining_flow_truth_ready
        and current_plan_partial_ready
        and current_plan_truth_ready
        and broad_api_readiness_current_partial_progress_ready
        and broad_api_readiness_gate_truth_ready
        and phase_f_broad_cutover_still_blocked
        and leader_only_f3_cutover_still_blocked
        and storage_partial_ready
        and storage_still_blocked
        and broad_api_still_blocked
        and python_retirement_still_blocked
        and safe_current_lane
        and approval_first_only
        and phase_e_g_gap_closure_still_blocked
    )
    return {
        "phase5_current_partial_progress_ready": partial_progress_ready,
        "phase5_completion_truth_ready": phase5_completion_truth_ready,
        "phase5_completion_still_blocked": phase5_completion_still_blocked,
        "phase_e_g_current_partial_progress_ready": phase_e_g_partial_ready,
        "phase_e_g_gap_truth_ready": phase_e_g_truth_ready,
        "remaining_flow_plan_current_partial_progress_ready": (
            remaining_flow_partial_ready
        ),
        "remaining_flow_plan_truth_ready": remaining_flow_truth_ready,
        "full_replacement_current_plan_partial_progress_ready": (
            current_plan_partial_ready
        ),
        "full_replacement_current_plan_truth_ready": current_plan_truth_ready,
        "broad_api_readiness_current_partial_progress_ready": (
            broad_api_readiness_current_partial_progress_ready
        ),
        "broad_api_readiness_gate_truth_ready": broad_api_readiness_gate_truth_ready,
        "phase_f_broad_cutover_still_blocked": phase_f_broad_cutover_still_blocked,
        "leader_only_f3_cutover_still_blocked": leader_only_f3_cutover_still_blocked,
        "storage_artifact_partial_progress_ready": storage_partial_ready,
        "storage_artifact_handoff_still_blocked": storage_still_blocked,
        "broad_public_api_cutover_still_blocked": broad_api_still_blocked,
        "python_retirement_still_blocked": python_retirement_still_blocked,
        "safe_current_lane_still_bounded_prep": safe_current_lane,
        "remaining_flow_plan_still_approval_first_only": approval_first_only,
        "phase_e_g_gap_closure_still_blocked": (
            phase_e_g_gap_closure_still_blocked
        ),
    }


def build_summary(
    *,
    phase5_blockers: str,
    broad_public_api_blocker_audit: str,
    auth_retirement_blocker_audit: str,
    runtime_scheduler_blocker_audit: str,
    storage_artifact_blocker_audit: str,
    approval_review_blocker_audit: str,
    phase5_completion_readiness_audit: str,
    backend_rust_readme: str,
    verification_evidence: str,
    python_retirement_summary: dict[str, Any] | None = None,
    phase5_completion_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    blockers = audit_phase5_blockers(phase5_blockers)
    broad_public = audit_broad_public_api_blocker(broad_public_api_blocker_audit)
    auth = audit_auth_retirement_blocker(auth_retirement_blocker_audit)
    runtime = audit_runtime_scheduler_blocker(runtime_scheduler_blocker_audit)
    storage = audit_storage_artifact_blocker(storage_artifact_blocker_audit)
    approval = audit_approval_review_blocker(approval_review_blocker_audit)
    completion = audit_phase5_completion_readiness(phase5_completion_readiness_audit)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    python_retirement_current = python_retirement_summary_gates(
        python_retirement_summary
    )
    phase5_current_partial_progress = phase5_current_partial_progress_from_summary(
        phase5_completion_summary
    )
    storage_artifact_partial_progress = (
        storage_artifact_partial_progress_from_phase5(phase5_completion_summary)
    )
    restore_storage_readiness_current = (
        restore_storage_readiness_current_from_phase5(phase5_completion_summary)
    )

    stop_line = {
        "phase5_blockers_ready": all(blockers.values()),
        "broad_public_api_blocker_audit_ready": all(broad_public.values()),
        "auth_retirement_blocker_audit_ready": all(auth.values()),
        "runtime_scheduler_blocker_audit_ready": all(runtime.values()),
        "storage_artifact_blocker_audit_ready": all(storage.values()),
        "approval_review_blocker_audit_ready": all(approval.values()),
        "phase5_completion_readiness_audit_ready": all(completion.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["python_retirement_blocker_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "python_retirement_blocker_truth_ready" and not ok
    ]
    if stop_line["python_retirement_blocker_truth_ready"]:
        conclusion = (
            "Python-retirement blocker truth is now explicit and executable across "
            "the Phase 5 blocker matrix, broad public `/api`, auth-retirement, "
            "runtime/scheduler, storage/artifact, approval/review, and Phase 5 "
            "completion-readiness truth audits, plus the README index and "
            "verification map. This keeps Python retirement blocked by current "
            "repo truth without drifting into decommission or completed retirement claims."
        )
    else:
        conclusion = (
            "Python-retirement blocker truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "broad_public_api_blocker_audit": display_path(BROAD_PUBLIC_API_BLOCKER_AUDIT),
            "auth_retirement_blocker_audit": display_path(AUTH_RETIREMENT_BLOCKER_AUDIT),
            "runtime_scheduler_blocker_audit": display_path(RUNTIME_SCHEDULER_BLOCKER_AUDIT),
            "storage_artifact_blocker_audit": display_path(STORAGE_ARTIFACT_BLOCKER_AUDIT),
            "approval_review_blocker_audit": display_path(APPROVAL_REVIEW_BLOCKER_AUDIT),
            "phase5_completion_readiness_audit": display_path(PHASE5_COMPLETION_READINESS_AUDIT),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "python_retirement_current_summary": display_path(
                PYTHON_RETIREMENT_CURRENT_SUMMARY
            ),
            "phase5_completion_readiness_current_summary": display_path(
                PHASE5_COMPLETION_READINESS_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "phase5_blockers": blockers,
            "broad_public_api_blocker_audit": broad_public,
            "auth_retirement_blocker_audit": auth,
            "runtime_scheduler_blocker_audit": runtime,
            "storage_artifact_blocker_audit": storage,
            "approval_review_blocker_audit": approval,
            "phase5_completion_readiness_audit": completion,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "python_retirement_current": python_retirement_current,
            "phase5_current_partial_progress": phase5_current_partial_progress,
            "storage_artifact_partial_progress": storage_artifact_partial_progress,
            "restore_storage_readiness_current": restore_storage_readiness_current,
        },
        "python_retirement_current": python_retirement_current,
        "phase5_current_partial_progress": phase5_current_partial_progress,
        "storage_artifact_partial_progress": storage_artifact_partial_progress,
        "restore_storage_readiness_current": restore_storage_readiness_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether the top-level Python-retirement blocker stays explicit "
            "and non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        help="Optional artifact directory path.",
    )
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        phase5_blockers=_read(PHASE5_BLOCKERS),
        broad_public_api_blocker_audit=_read(BROAD_PUBLIC_API_BLOCKER_AUDIT),
        auth_retirement_blocker_audit=_read(AUTH_RETIREMENT_BLOCKER_AUDIT),
        runtime_scheduler_blocker_audit=_read(RUNTIME_SCHEDULER_BLOCKER_AUDIT),
        storage_artifact_blocker_audit=_read(STORAGE_ARTIFACT_BLOCKER_AUDIT),
        approval_review_blocker_audit=_read(APPROVAL_REVIEW_BLOCKER_AUDIT),
        phase5_completion_readiness_audit=_read(PHASE5_COMPLETION_READINESS_AUDIT),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        python_retirement_summary=_read_json_if_exists(
            PYTHON_RETIREMENT_CURRENT_SUMMARY
        ),
        phase5_completion_summary=_read_json_if_exists(
            PHASE5_COMPLETION_READINESS_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[python-retirement-blocker-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["python_retirement_blocker_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
