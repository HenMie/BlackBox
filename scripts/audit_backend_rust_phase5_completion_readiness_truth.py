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
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE_E_G_GAP_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_phase_e_g_gap_truth.py"
ROUTE_OWNER_READINESS_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
PHASE5_BLOCKER_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_phase5_blocker_truth.py"
PHASE5_COMPLETION_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/phase5-completion-current/summary.json"
)
PHASE_E_G_GAP_CURRENT_PARTIAL_PROGRESS_SUMMARY = (
    REPO_ROOT
    / ".omx/artifacts"
    / "phase-e-g-after-remaining-flow-blocker-fields-v3"
    / "summary.json"
)
STORAGE_ARTIFACT_BLOCKER_RESTORE_PREREQS_SUMMARY = (
    REPO_ROOT
    / ".omx/artifacts"
    / "storage-artifact-blocker-after-restore-prereqs-binding"
    / "summary.json"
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
        / f"backend-rust-phase5-completion-readiness-truth-{now_utc_compact()}"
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
    truthful_statement = _normalize(_section(content, "## Truthful current statement"))
    matrix_rows = _table_rows(content, "## Current blocker matrix")
    broad_api_row = next(
        row
        for row in matrix_rows
        if row["Blocker"]
        == "Broad public `/api` route ownership still lands on Python"
    )
    auth_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Auth route-family is hybrid, not retired"
    )
    runtime_row = next(
        row
        for row in matrix_rows
        if row["Blocker"]
        == "Job runtime and scheduler ownership still remain partly Python"
    )
    storage_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Storage / artifact ownership still remains Python"
    )
    approval_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Approval and shadow-review gates remain open"
    )
    return {
        "keeps_broad_public_api_blocked": _has_all(
            broad_api_row["Why Phase 5 is still blocked"],
            "Rust has not taken broad public route ownership",
            "Python cannot be retired",
        ),
        "keeps_auth_retirement_blocked": _has_all(
            auth_row["Why Phase 5 is still blocked"],
            "not yet a fully retired Python surface",
            "this blocks truthful Phase 5 completion",
        ),
        "keeps_runtime_scheduler_blocked": _has_all(
            runtime_row["Why Phase 5 is still blocked"],
            "Python still owns real queue/runtime semantics",
            "non-migrated domains",
        ),
        "keeps_storage_artifact_blocked": _has_all(
            storage_row["Why Phase 5 is still blocked"],
            "Python still owns discoverability, archive layout, restore safety, cleanup, and public `/api/v1/data` route authority for storage-backed artifacts",
            "do not equal owner transfer",
        ),
        "keeps_approval_closure_blocked": _has_all(
            approval_row["Current ownership truth"],
            "Required route-owner, job/runtime, storage, and shadow sample review sign-offs are still unchecked",
        )
        and _has_all(
            approval_row["Why Phase 5 is still blocked"],
            "not yet fully approved for broader handoff decisions",
        )
        and _has_all(
            truthful_statement,
            "Python retirement is still blocked by active Python ownership in public route ingress, job runtime, scheduler, and storage/artifact surfaces.",
            "Python retirement is also still blocked by open approval/review gates",
            "- broad public `/api` cutover to Rust",
            "- storage/artifact ownership handoff",
            "- full scheduler/runtime ownership handoff",
            "- completed Phase 5 Python decommission",
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_default_owner_chain_python": _has_all(
            normalized,
            "Until a domain is explicitly approved for migration:",
            "- traffic owner = Python",
            "- storage/artifact owner = Python",
            "- rollback target = Python",
        ),
        "keeps_storage_write_surfaces_python_owned": _has_all(
            normalized,
            "`/api/v1/data` export trigger + download (`POST /export`, `GET /export/{job_id}/download`)",
            "| `/api/v1/data` export trigger + download (`POST /export`, `GET /export/{job_id}/download`) | hybrid (gateway exact-match → Rust) | production | hybrid (Rust public trigger/download handlers; Python router still mounted for rollback) | Rust | Rust | Python | Python |",
            "`/api/v1/data` backup trigger (`POST /backup`)",
            "| `/api/v1/data` backup trigger (`POST /backup`) | hybrid (gateway exact-match → Rust) | production | hybrid (Rust public trigger handler; Python router still mounted for rollback) | Rust | Rust | Python | Python |",
            "`/api/v1/data` restore trigger (`POST /restore`)",
            "| `/api/v1/data` restore trigger (`POST /restore`) | hybrid (gateway exact-match → Rust) | production | hybrid (Rust restore-start AsyncJob creation; Python restore worker still owns running/completed/failed closeout) | Rust | Python | Python | Python |",
            "`/api/v1/data` restore/import writes except trigger (`POST /import`; restore worker/closeout)",
            "| `/api/v1/data` restore/import writes except trigger (`POST /import`; restore worker/closeout) | Python | production | Python | Python | Python | Python | Python |",
            "Storage / artifact owner | Rollback target",
        ),
        "keeps_media_pipeline_python_owned": _has_all(
            normalized,
            "`/api/v1/media` media/image pipeline",
            "| `/api/v1/media` media/image pipeline | hybrid (gateway exact-match "
            "GET/OPTIONS → Rust) | production metadata-list exception with candidate_write "
            "internal helpers | hybrid (Rust metadata-list read plus direct upload/delete sidecars and candidate_write "
            "MediaAsset upload/delete helpers and list/lookup truth; Python production public "
            "writes/file-serving/generated-image runtime) | Python | n/a | Python "
            "(Rust direct upload/delete sidecars and candidate_write file write/delete/visibility prep only; no storage "
            "handoff) | Python |",
        ),
    }


def audit_phase_e_g_gap_audit(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_phase_e_gap_blocked": _has_all(
            normalized,
            "Phase E still lacks old-cleaner disablement, rollback discoverability after a real handoff, cleanup authority single-chain transfer, and external storage sign-off",
        ),
        "keeps_phase_g_gap_blocked": _has_all(
            normalized,
            "Phase G still lacks broad public `/api` cutover, full runtime/storage owner migration, approval closure, and Python retirement proof.",
        ),
    }


def audit_route_owner_readiness_audit(content: str) -> dict[str, bool]:
    normalized = _normalize(content).replace('" "', "")
    return {
        "keeps_route_owner_signoff_pending": _has_all(
            normalized,
            "approval-ready with external verdict pending only",
            "sign-off row stays pending-state repo truth rather than implied handoff readiness",
            "approved sign-off",
            "broad public cutover",
            "storage/artifact handoff",
            "Phase 5 decommission",
            "Python retirement remain outside the",
        )
    }


def audit_phase5_blocker_audit(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_phase5_blocker_truth_audit_ready": _has_all(
            normalized,
            '"Phase 5 blocker truth is now explicit and executable across the "',
            '"blocker matrix, route-owner manifest, README index, and verification map: auth hybrid, "',
            "storage/artifact ownership handoff",
            "Python retirement",
        )
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_phase5_completion_readiness_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_phase5_completion_readiness_truth.py`",
            "`audit_backend_rust_phase5_blocker_truth.py`",
            "`audit_backend_rust_phase_e_g_gap_truth.py`",
            "`phase_e_g_current_partial_progress`",
            "`remaining_flow_plan_current_partial_progress`",
            "`phase5_completion_truth_ready=true`",
            "`phase_e_g_current_partial_progress_ready=true`",
            "`remaining_flow_plan_truth_ready=true`",
            "`full_replacement_current_plan_partial_progress_ready=true`",
            "`full_replacement_current_plan_truth_ready=true`",
            "`broad_api_readiness_current_partial_progress_ready=true`",
            "`broad_api_readiness_gate_truth_ready=true`",
            "`phase_f_broad_cutover_still_blocked=true`",
            "`leader_only_f3_cutover_still_blocked=true`",
            "`phase_e_g_gap_closure_still_blocked=true`",
            "the repo can answer the simple “is Phase 5 actually complete?” question with executable blocker truth only: no",
            "Broad public `/api`",
            "auth retirement",
            "runtime/scheduler ownership",
            "storage/artifact ownership",
            "storage_artifact_partial_progress",
            "restore_artifact_partial_prerequisites_ready=true",
            "approval-first planning truth only",
            "bounded runtime/storage/route-family prep context only",
            "approval/review closure",
            "Python retirement still blocked",
        ),
        "keeps_phase5_completion_nonclaims_explicit": _has_all(
            normalized,
            "The Phase 5 completion readiness truth audit is **not** Phase 5 decommission",
            "**not** broad public `/api` cutover",
            "**not** auth retirement",
            "**not** storage/artifact ownership handoff",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Phase 5 completion readiness truth audit")
    normalized = _normalize(section)
    return {
        "indexes_phase5_completion_readiness_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_phase5_completion_readiness_truth.py --artifacts-dir .omx/artifacts/phase5-completion-readiness-truth-audit",
            "phase5-decommission-blockers-20260329.md",
            "route-owner-manifest-v0.md",
            "audit_backend_rust_phase_e_g_gap_truth.py",
            "phase_e_g_current_partial_progress",
            "remaining_flow_plan_current_partial_progress",
            "phase5_completion_truth_ready=true",
            "phase_e_g_current_partial_progress_ready=true",
            "remaining_flow_plan_truth_ready=true",
            "full_replacement_current_plan_partial_progress_ready=true",
            "full_replacement_current_plan_truth_ready=true",
            "broad_api_readiness_current_partial_progress_ready=true",
            "broad_api_readiness_gate_truth_ready=true",
            "phase_f_broad_cutover_still_blocked=true",
            "leader_only_f3_cutover_still_blocked=true",
            "phase_e_g_gap_closure_still_blocked=true",
            "audit_backend_rust_route_owner_artifact_readiness_truth.py",
            "audit_backend_rust_phase5_blocker_truth.py",
            "broad public `/api`",
            "auth retirement",
            "runtime/scheduler ownership",
            "storage/artifact ownership",
            "storage_artifact_partial_progress",
            "restore_artifact_partial_prerequisites_ready=true",
            "approval-first planning truth only",
            "bounded runtime/storage/route-family prep context only",
            "approval/review closure",
            "Python retirement",
        ),
        "keeps_phase5_completion_verification_nonclaims_explicit": _has_all(
            section,
            "does **not** prove broad public `/api` cutover",
            "does **not** prove auth retirement",
            "does **not** prove full runtime/scheduler handoff",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
            "does **not** prove Phase 5 blocker closure",
        ),
    }


EXPECTED_COMPLETION_DOMAINS = (
    "broad_public_api_cutover_ready",
    "auth_retirement_ready",
    "runtime_scheduler_handoff_ready",
    "storage_artifact_handoff_ready",
    "approval_review_closure_ready",
)


def _completion_domain_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def phase5_completion_summary_gates(
    phase5_completion_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not phase5_completion_summary:
        return {
            "phase5_completion_current_ready": False,
            "all_completion_domains_ready": False,
            "completion_dependency_chain_ready": False,
            "python_retirement_proof_ready": False,
            "phase5_completion_nonclaims_preserved": False,
        }

    domains = phase5_completion_summary.get("completion_domains")
    if not isinstance(domains, dict):
        domains = phase5_completion_summary.get("domains")
    if not isinstance(domains, dict):
        domains = {}

    all_domains_ready = all(
        _completion_domain_ready(domains.get(domain))
        for domain in EXPECTED_COMPLETION_DOMAINS
    )
    python_retirement = phase5_completion_summary.get("python_retirement")
    python_retirement_ready = _completion_domain_ready(python_retirement)

    stop_line = phase5_completion_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("broad_public_api_cutover_ready") is True
        and stop_line.get("auth_retirement_ready") is True
        and stop_line.get("runtime_scheduler_handoff_ready") is True
        and stop_line.get("storage_artifact_handoff_ready") is True
        and stop_line.get("approval_review_closure_ready") is True
        and stop_line.get("python_retirement_ready") is True
        and stop_line.get("rust_only_production_verification_ready") is True
    )

    non_claims = " ".join(phase5_completion_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not bypass Rust-only production verification." in non_claims
        and "It does not authorize deleting historical Python migration artifacts."
        in non_claims
    )
    current_ready = (
        all_domains_ready
        and python_retirement_ready
        and dependency_ready
        and nonclaims_preserved
    )
    return {
        "phase5_completion_current_ready": current_ready,
        "all_completion_domains_ready": all_domains_ready,
        "completion_dependency_chain_ready": dependency_ready,
        "python_retirement_proof_ready": python_retirement_ready,
        "phase5_completion_nonclaims_preserved": nonclaims_preserved,
    }


def storage_artifact_partial_progress_from_blocker(
    storage_artifact_blocker_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(storage_artifact_blocker_summary, dict):
        return {
            "storage_artifact_partial_progress_ready": False,
            "restore_artifact_partial_prerequisites_ready": False,
            "rust_restore_execution_effects_packet_ready": False,
            "same_effects_python_rollback_visibility_ready": False,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False,
            "storage_artifact_handoff_still_blocked": False,
        }

    restore = storage_artifact_blocker_summary.get(
        "restore_artifact_partial_prerequisites_current"
    )
    if not isinstance(restore, dict):
        restore = {}
    handoff = storage_artifact_blocker_summary.get("storage_artifact_handoff_current")
    if not isinstance(handoff, dict):
        handoff = {}

    restore_partial_ready = (
        restore.get("restore_artifact_partial_prerequisites_ready") is True
        and restore.get("rust_restore_execution_effects_packet_ready") is True
        and restore.get("same_effects_python_rollback_visibility_ready") is True
        and restore.get("no_dual_consumer_or_duplicate_closeout_after_rollback_ready")
        is True
        and restore.get("restore_partial_prereq_nonclaims_preserved") is True
    )
    storage_handoff_blocked = (
        restore.get("storage_artifact_handoff_still_blocked") is True
        and handoff.get("storage_artifact_handoff_current_ready") is False
    )
    return {
        "storage_artifact_partial_progress_ready": (
            restore_partial_ready and storage_handoff_blocked
        ),
        "restore_artifact_partial_prerequisites_ready": restore_partial_ready,
        "rust_restore_execution_effects_packet_ready": (
            restore.get("rust_restore_execution_effects_packet_ready") is True
        ),
        "same_effects_python_rollback_visibility_ready": (
            restore.get("same_effects_python_rollback_visibility_ready") is True
        ),
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": (
            restore.get(
                "no_dual_consumer_or_duplicate_closeout_after_rollback_ready"
            )
            is True
        ),
        "storage_artifact_handoff_still_blocked": storage_handoff_blocked,
    }


def phase_e_g_current_partial_progress_from_summary(
    phase_e_g_gap_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(phase_e_g_gap_summary, dict):
        return {
            "phase_e_g_current_partial_progress_ready": False,
            "phase_e_g_gap_truth_ready": False,
            "remaining_flow_plan_current_partial_progress_ready": False,
            "remaining_flow_plan_truth_ready": False,
            "full_replacement_current_plan_partial_progress_ready": False,
            "full_replacement_current_plan_truth_ready": False,
            "phase5_completion_truth_ready": False,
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

    stop_line = phase_e_g_gap_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    progress = phase_e_g_gap_summary.get("remaining_flow_plan_current_partial_progress")
    if not isinstance(progress, dict):
        progress = {}
    closure = phase_e_g_gap_summary.get("phase_e_g_gap_closure_current")
    if not isinstance(closure, dict):
        closure = {}

    phase_e_g_truth_ready = stop_line.get("phase_e_g_gap_truth_ready") is True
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
    phase5_completion_truth_ready = (
        progress.get("phase5_completion_truth_ready") is True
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
    closure_still_blocked = (
        progress.get("phase_e_g_gap_closure_still_blocked") is True
        or (
            closure.get("phase_e_g_gap_closure_current_ready") is False
            and closure.get("phase_e_gap_closure_ready") is False
            and closure.get("phase_g_gap_closure_ready") is False
        )
    )

    partial_progress_ready = (
        phase_e_g_truth_ready
        and remaining_flow_partial_ready
        and remaining_flow_truth_ready
        and current_plan_partial_ready
        and current_plan_truth_ready
        and phase5_completion_truth_ready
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
        and closure_still_blocked
    )
    return {
        "phase_e_g_current_partial_progress_ready": partial_progress_ready,
        "phase_e_g_gap_truth_ready": phase_e_g_truth_ready,
        "remaining_flow_plan_current_partial_progress_ready": (
            remaining_flow_partial_ready
        ),
        "remaining_flow_plan_truth_ready": remaining_flow_truth_ready,
        "full_replacement_current_plan_partial_progress_ready": (
            current_plan_partial_ready
        ),
        "full_replacement_current_plan_truth_ready": current_plan_truth_ready,
        "phase5_completion_truth_ready": phase5_completion_truth_ready,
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
        "phase_e_g_gap_closure_still_blocked": closure_still_blocked,
    }


def build_summary(
    *,
    phase5_blockers: str,
    route_owner_manifest: str,
    phase_e_g_gap_audit: str,
    route_owner_readiness_audit: str,
    phase5_blocker_audit: str,
    backend_rust_readme: str,
    verification_evidence: str,
    phase5_completion_summary: dict[str, Any] | None = None,
    phase_e_g_gap_partial_progress_summary: dict[str, Any] | None = None,
    storage_artifact_blocker_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    blockers = audit_phase5_blockers(phase5_blockers)
    manifest = audit_route_owner_manifest(route_owner_manifest)
    phase_e_g = audit_phase_e_g_gap_audit(phase_e_g_gap_audit)
    route_owner = audit_route_owner_readiness_audit(route_owner_readiness_audit)
    blocker_audit = audit_phase5_blocker_audit(phase5_blocker_audit)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    phase5_completion_current = phase5_completion_summary_gates(
        phase5_completion_summary
    )
    phase_e_g_current_partial_progress = (
        phase_e_g_current_partial_progress_from_summary(
            phase_e_g_gap_partial_progress_summary
        )
    )
    storage_artifact_partial_progress = (
        storage_artifact_partial_progress_from_blocker(
            storage_artifact_blocker_summary
        )
    )

    stop_line = {
        "phase5_blockers_ready": all(blockers.values()),
        "route_owner_manifest_ready": all(manifest.values()),
        "phase_e_g_gap_audit_ready": all(phase_e_g.values()),
        "route_owner_readiness_audit_ready": all(route_owner.values()),
        "phase5_blocker_audit_ready": all(blocker_audit.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["phase5_completion_truth_ready"] = all(stop_line.values())

    blocked_by: list[str] = []
    if blockers["keeps_broad_public_api_blocked"]:
        blocked_by.append("broad_public_api_cutover_ready")
    if blockers["keeps_auth_retirement_blocked"]:
        blocked_by.append("auth_retirement_ready")
    if blockers["keeps_runtime_scheduler_blocked"]:
        blocked_by.append("runtime_scheduler_handoff_ready")
    if (
        blockers["keeps_storage_artifact_blocked"]
        or manifest["keeps_storage_write_surfaces_python_owned"]
        or manifest["keeps_media_pipeline_python_owned"]
        or phase_e_g["keeps_phase_e_gap_blocked"]
    ):
        blocked_by.append("storage_artifact_handoff_ready")
    if (
        blockers["keeps_approval_closure_blocked"]
        or route_owner["keeps_route_owner_signoff_pending"]
    ):
        blocked_by.append("approval_review_closure_ready")
    if (
        blockers["keeps_broad_public_api_blocked"]
        or blockers["keeps_auth_retirement_blocked"]
        or blockers["keeps_runtime_scheduler_blocked"]
        or blockers["keeps_storage_artifact_blocked"]
        or blockers["keeps_approval_closure_blocked"]
        or phase_e_g["keeps_phase_g_gap_blocked"]
    ):
        blocked_by.append("python_retirement_ready")

    readiness = {
        "broad_public_api_cutover_ready": "broad_public_api_cutover_ready"
        not in blocked_by,
        "auth_retirement_ready": "auth_retirement_ready" not in blocked_by,
        "runtime_scheduler_handoff_ready": "runtime_scheduler_handoff_ready"
        not in blocked_by,
        "storage_artifact_handoff_ready": "storage_artifact_handoff_ready"
        not in blocked_by,
        "approval_review_closure_ready": "approval_review_closure_ready"
        not in blocked_by,
        "python_retirement_ready": "python_retirement_ready" not in blocked_by,
    }

    if stop_line["phase5_completion_truth_ready"]:
        conclusion = (
            "Phase 5 completion readiness truth is now explicit and executable: "
            "the repo can answer 'is P5 complete?' with a truthful no. Broad "
            "public `/api`, auth retirement, full runtime/scheduler handoff, "
            "storage/artifact handoff, approval/review closure, and Python "
            "retirement all remain blocked."
        )
    else:
        failing_checks = [
            name
            for name, ok in stop_line.items()
            if name != "phase5_completion_truth_ready" and not ok
        ]
        conclusion = (
            "Phase 5 completion readiness truth still drifts across repo-facing "
            "artifacts: " + ", ".join(failing_checks) + "."
        )

    return {
        "files": {
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase_e_g_gap_audit": display_path(PHASE_E_G_GAP_AUDIT),
            "route_owner_readiness_audit": display_path(ROUTE_OWNER_READINESS_AUDIT),
            "phase5_blocker_audit": display_path(PHASE5_BLOCKER_AUDIT),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "phase5_completion_current_summary": display_path(
                PHASE5_COMPLETION_CURRENT_SUMMARY
            ),
            "phase_e_g_gap_current_partial_progress_summary": display_path(
                PHASE_E_G_GAP_CURRENT_PARTIAL_PROGRESS_SUMMARY
            ),
            "storage_artifact_blocker_restore_prereqs_summary": display_path(
                STORAGE_ARTIFACT_BLOCKER_RESTORE_PREREQS_SUMMARY
            ),
        },
        "checks": {
            "phase5_blockers": blockers,
            "route_owner_manifest": manifest,
            "phase_e_g_gap_audit": phase_e_g,
            "route_owner_readiness_audit": route_owner,
            "phase5_blocker_audit": blocker_audit,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "phase5_completion_current": phase5_completion_current,
            "phase_e_g_current_partial_progress": (
                phase_e_g_current_partial_progress
            ),
            "storage_artifact_partial_progress": storage_artifact_partial_progress,
        },
        "phase5_completion_ready": all(readiness.values()),
        "phase5_completion_current": phase5_completion_current,
        "phase_e_g_current_partial_progress": phase_e_g_current_partial_progress,
        "storage_artifact_partial_progress": storage_artifact_partial_progress,
        "readiness": readiness,
        "blocked_by": blocked_by,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether the repo keeps the Phase 5 completion readiness answer "
            "truthful and executable."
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
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase_e_g_gap_audit=_read(PHASE_E_G_GAP_AUDIT),
        route_owner_readiness_audit=_read(ROUTE_OWNER_READINESS_AUDIT),
        phase5_blocker_audit=_read(PHASE5_BLOCKER_AUDIT),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        phase5_completion_summary=_read_json_if_exists(
            PHASE5_COMPLETION_CURRENT_SUMMARY
        ),
        phase_e_g_gap_partial_progress_summary=_read_json_if_exists(
            PHASE_E_G_GAP_CURRENT_PARTIAL_PROGRESS_SUMMARY
        ),
        storage_artifact_blocker_summary=_read_json_if_exists(
            STORAGE_ARTIFACT_BLOCKER_RESTORE_PREREQS_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[phase5-completion-readiness-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(json.dumps(summary["readiness"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["phase5_completion_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
