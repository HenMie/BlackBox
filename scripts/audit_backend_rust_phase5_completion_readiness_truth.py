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
APPROVAL_REVIEW_CLOSURE_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/approval-review-closure-current/summary.json"
)
PHASE_E_G_GAP_CURRENT_PARTIAL_PROGRESS_SUMMARY = (
    REPO_ROOT
    / ".omx/artifacts"
    / "phase-e-g-after-remaining-flow-blocker-fields-v3"
    / "summary.json"
)
STORAGE_ARTIFACT_BLOCKER_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/storage-artifact-blocker-current/summary.json"
)
STORAGE_ARTIFACT_BLOCKER_LEGACY_RESTORE_PREREQS_SUMMARY = (
    REPO_ROOT
    / ".omx/artifacts"
    / "storage-artifact-blocker-after-restore-prereqs-binding"
    / "summary.json"
)
RESTORE_EXTERNAL_STORAGE_SIGNOFF_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/restore-external-storage-signoff-current/summary.json"
)
RESTORE_MANIFEST_STORAGE_FLIP_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/restore-manifest-storage-flip-current/summary.json"
)
STORAGE_APPROVAL_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/storage-approval-current/summary.json"
)
CLEANUP_HANDOFF_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/cleanup-handoff-current/summary.json"
)
RUST_ONLY_PRODUCTION_VERIFICATION_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/rust-only-production-verification-current/summary.json"
)
EXPECTED_CLEANUP_ARTIFACT_CLASSES = (
    "backup_artifact",
    "export_artifact",
    "restore_artifact",
    "upload_media_generated_image",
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


def _read_first_json_if_exists(*paths: Path) -> dict[str, Any] | None:
    for path in paths:
        payload = _read_json_if_exists(path)
        if payload is not None:
            return payload
    return None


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
        if row["Blocker"] == "Broad public `/api` route ownership now defaults to Rust"
    )
    auth_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Auth route-family Python rollback dependency is retired"
    )
    runtime_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Runtime/scheduler ownership is source-bound Rust default"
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
        "keeps_broad_public_api_cutover_done": _has_all(
            broad_api_row["Current ownership truth"],
            "DEFAULT_API_UPSTREAM now defaults to Rust",
            "default public traffic owner for the shipped `/api` surface is Rust",
            "explicit DEFAULT_API_UPSTREAM override remains the rollback knob",
        )
        and _has_all(
            broad_api_row["Why Phase 5 is still blocked"],
            "Broad public `/api` ingress no longer blocks Phase 5",
            "does not prove Python retirement",
        ),
        "keeps_auth_retirement_retired_boundary": _has_all(
            auth_row["Why Phase 5 is still blocked"],
            "Auth no longer blocks Phase 5 via a Python auth rollback target",
            "Python retirement proof",
        ),
        "keeps_runtime_scheduler_ready_boundary": _has_all(
            runtime_row["Current ownership truth"],
            "Python TaskIQ worker and scheduler services are rollback-profile-only",
            "Python cron/worker/emitter gates default off",
            "persistent Rust scheduler/worker services default on",
            "scheduler_owner, and worker_owner to Rust default evidence",
        )
        and _has_all(
            runtime_row["Why Phase 5 is still blocked"],
            "Runtime/scheduler handoff no longer blocks Phase 5 readiness",
            "does not prove storage/artifact handoff",
            "approval/review closure",
            "Rust-only production verification",
            "completed Python retirement",
        ),
        "keeps_storage_artifact_blocked": _has_all(
            storage_row["Why Phase 5 is still blocked"],
            "Python still owns discoverability, archive layout, restore safety, cleanup, generated-image runtime/storage side effects, and broad storage/artifact authority for storage-backed artifacts",
            "exact import trigger routing plus Rust public media list/upload/file-serving/delete routing are route-scoped Rust exceptions only, not broad storage/runtime handoff",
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
            "Broad public `/api` ingress now defaults to Rust via DEFAULT_API_UPSTREAM",
            "Python retirement is still blocked by active Python ownership in storage/artifact surfaces plus production-path grep, rollback, migration-history, and Rust-only production verification gates.",
            "Python retirement is also still blocked by open approval/review gates",
            "- storage/artifact ownership handoff",
            "runtime/scheduler handoff is now a completed source-bound readiness dependency",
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
            "Rust-owned route-family (exact POST /export and download GET -> Rust; no mounted Python export public ingress rollback target)",
            "Python storage/archive residuals remain below ingress",
            "`/api/v1/data` backup trigger (`POST /backup`)",
            "Rust-owned route-family (exact backup trigger exception -> Rust; no mounted Python backup public ingress rollback target)",
            "backup_user_task and backup_cron_task remain residual runtime services",
            "`/api/v1/data` restore trigger (`POST /restore`)",
            "Rust-owned route-family (exact restore trigger exception -> Rust; no mounted Python restore public ingress rollback target)",
            "Python owns restore runtime/import closeout below ingress",
            "`/api/v1/data` import trigger (`POST /import`)",
            "Rust-owned route-family (exact import trigger exception -> Rust; no mounted Python import public ingress rollback target)",
            "Rust owns only the exact import upload temp archive consumption/staging side effects for this route",
            "`/api/v1/data` restore/import runtime closeout residuals",
            "Python for restore/import runtime closeout residuals below public ingress",
            "Storage / artifact owner | Rollback target",
        ),
        "keeps_media_pipeline_python_owned": _has_all(
            normalized,
            "`/api/v1/media` media/image pipeline",
            "| `/api/v1/media` media/image pipeline | Rust-owned route-family "
            "(gateway exact/UUID media list/upload/file-serving/delete "
            "exceptions → Rust; no mounted Python media rollback target) | "
            "production media list/upload/file-serving/delete route-family "
            "retirement with generated-image/runtime residuals | Rust public "
            "upload MediaAsset create and public delete MediaAsset delete; "
            "Rust public media metadata-list/file-serving handlers own "
            "route-scoped user MediaAsset reads and file-serving lookup; "
            "Python generated-image runtime, media auto-tag/Vision side "
            "effects, and residual broad storage-backed flows remain outside "
            "this slice | Python/generated-image pipeline and media "
            "auto-tag/Vision side effects | n/a | Rust route-scoped user media "
            "only; broad storage/artifact ownership handoff remains "
            "Python/pending | n/a |",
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
            "Phase G no longer treats broad public ingress or source-bound runtime/scheduler as the blocking gaps",
            "storage/artifact owner migration",
            "approval closure",
            "Rust-only production verification",
            "production-path cleanup",
            "post-retirement rollback/migration-history proof",
            "Python retirement proof",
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
            "`phase_f_broad_cutover_ready=true`",
            "`leader_only_f3_cutover_allowed_now=true`",
            "`phase_e_g_gap_closure_still_blocked=true`",
            "the repo can answer the simple “is Phase 5 actually complete?” question with executable blocker truth only: no",
            "Broad public `/api` ingress now defaults to Rust",
            "no mounted public Python router rollback target",
            "runtime/scheduler ownership is source-bound ready",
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
            "**not** restore/import runtime closeout",
            "**not** public Python router rollback restoration",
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
            "phase_f_broad_cutover_ready=true",
            "leader_only_f3_cutover_allowed_now=true",
            "phase_e_g_gap_closure_still_blocked=true",
            "audit_backend_rust_route_owner_artifact_readiness_truth.py",
            "audit_backend_rust_phase5_blocker_truth.py",
            "broad public `/api` ingress now defaults to Rust",
            "no mounted public Python router rollback target",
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
            "does **not** prove restore/import runtime closeout",
            "does **not** prove public Python router rollback restoration",
            "runtime/scheduler handoff is source-bound ready",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
            "does **not** prove Phase 5 blocker closure",
        ),
    }


EXPECTED_COMPLETION_DOMAINS = (
    "broad_public_api_cutover_ready",
    "remaining_python_router_retirement_ready",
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
        and stop_line.get("remaining_python_router_retirement_ready") is True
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


def rust_only_production_verification_current_gates(
    rust_only_production_verification_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(rust_only_production_verification_summary, dict):
        return {
            "rust_only_production_verification_current_ready": False,
            "production_profile_current_bound": False,
            "default_compose_excludes_python_api_worker_scheduler": False,
            "rollback_profile_exposes_python_api_worker_scheduler": False,
            "python_retirement_nonclaims_preserved": False,
        }

    checks = rust_only_production_verification_summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    stop_line = rust_only_production_verification_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}

    production_profile_bound = (
        checks.get("production_profile_current_bound") is True
    )
    default_excludes_python = (
        checks.get("default_compose_excludes_python_api_worker_scheduler") is True
    )
    rollback_profile_exposes_python = (
        checks.get("rollback_profile_exposes_python_api_worker_scheduler") is True
    )
    nonclaims_preserved = (
        checks.get("python_retirement_nonclaims_preserved") is True
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("approval_review_closure_ready") is False
        and stop_line.get("phase5_completion_ready") is False
        and stop_line.get("python_retirement_ready") is False
    )
    ready = (
        rust_only_production_verification_summary.get("summary_kind")
        == "rust_only_production_verification_current"
        and rust_only_production_verification_summary.get("current_binding_ready")
        is True
        and stop_line.get("rust_only_production_verification_ready") is True
        and production_profile_bound
        and default_excludes_python
        and rollback_profile_exposes_python
        and nonclaims_preserved
    )

    return {
        "rust_only_production_verification_current_ready": ready,
        "production_profile_current_bound": production_profile_bound,
        "default_compose_excludes_python_api_worker_scheduler": (
            default_excludes_python
        ),
        "rollback_profile_exposes_python_api_worker_scheduler": (
            rollback_profile_exposes_python
        ),
        "python_retirement_nonclaims_preserved": nonclaims_preserved,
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
            "restore_after_effects_current_partial_progress_ready": False,
            "restore_after_effects_current_bound": False,
            "external_storage_signoff_for_restore_transfer_ready": False,
            "route_owner_manifest_restore_storage_flip_ready": False,
            "rollback_after_rust_restore_effects_ready": False,
            "rollback_after_rust_restore_effects_still_blocked": False,
            "restore_after_effects_rollback_current_ready": False,
            "uploads_extraction_owner_transfer_ready": False,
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
    after_effects = storage_artifact_blocker_summary.get("restore_after_effects_current")
    if not isinstance(after_effects, dict):
        after_effects = {}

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
    rollback_after_effects_ready = (
        after_effects.get("rollback_after_rust_restore_effects_ready") is True
    )
    rollback_after_effects_state_valid = (
        (
            rollback_after_effects_ready
            and after_effects.get("restore_after_effects_rollback_current_ready")
            is True
            and after_effects.get("rollback_after_rust_restore_effects_still_blocked")
            is False
        )
        or (
            not rollback_after_effects_ready
            and after_effects.get("rollback_after_rust_restore_effects_still_blocked")
            is True
        )
    )
    after_effects_partial_ready = (
        after_effects.get("restore_after_effects_current_partial_progress_ready")
        is True
        and after_effects.get("restore_after_effects_current_bound") is True
        and after_effects.get("official_restore_worker_image_proof_ready") is True
        and after_effects.get("rust_restore_execution_effects_packet_ready") is True
        and after_effects.get("same_effects_python_rollback_visibility_ready") is True
        and after_effects.get(
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready"
        )
        is True
        and after_effects.get("external_storage_signoff_for_restore_transfer_ready")
        is False
        and after_effects.get("route_owner_manifest_restore_storage_flip_ready")
        is False
        and rollback_after_effects_state_valid
        and after_effects.get("uploads_extraction_owner_transfer_ready") is False
        and after_effects.get("storage_artifact_handoff_still_blocked") is True
        and after_effects.get("python_retirement_still_blocked") is True
        and after_effects.get("restore_after_effects_nonclaims_preserved") is True
    )
    return {
        "storage_artifact_partial_progress_ready": (
            restore_partial_ready and after_effects_partial_ready and storage_handoff_blocked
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
        "restore_after_effects_current_partial_progress_ready": (
            after_effects_partial_ready
        ),
        "restore_after_effects_current_bound": (
            after_effects.get("restore_after_effects_current_bound") is True
        ),
        "external_storage_signoff_for_restore_transfer_ready": (
            after_effects.get("external_storage_signoff_for_restore_transfer_ready")
            is True
        ),
        "route_owner_manifest_restore_storage_flip_ready": (
            after_effects.get("route_owner_manifest_restore_storage_flip_ready")
            is True
        ),
        "rollback_after_rust_restore_effects_ready": (
            after_effects.get("rollback_after_rust_restore_effects_ready") is True
        ),
        "rollback_after_rust_restore_effects_still_blocked": (
            after_effects.get("rollback_after_rust_restore_effects_still_blocked")
            is True
        ),
        "restore_after_effects_rollback_current_ready": (
            after_effects.get("restore_after_effects_rollback_current_ready")
            is True
        ),
        "uploads_extraction_owner_transfer_ready": (
            after_effects.get("uploads_extraction_owner_transfer_ready") is True
        ),
        "storage_artifact_handoff_still_blocked": storage_handoff_blocked,
    }


def restore_storage_readiness_current_from_summaries(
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
    external_stop_line = external.get("stop_line")
    if not isinstance(external_stop_line, dict):
        external_stop_line = {}
    manifest_stop_line = manifest.get("stop_line")
    if not isinstance(manifest_stop_line, dict):
        manifest_stop_line = {}
    approval_stop_line = approval.get("stop_line")
    if not isinstance(approval_stop_line, dict):
        approval_stop_line = {}
    external_checks = external.get("checks")
    if not isinstance(external_checks, dict):
        external_checks = {}
    manifest_checks = manifest.get("checks")
    if not isinstance(manifest_checks, dict):
        manifest_checks = {}
    approval_checks = approval.get("checks")
    if not isinstance(approval_checks, dict):
        approval_checks = {}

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
        and external_stop_line.get("python_retirement_ready") is False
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
        and manifest_stop_line.get("python_retirement_ready") is False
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
        and approval_stop_line.get("python_retirement_ready") is False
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
    python_retirement_blocked = (
        external_stop_line.get("python_retirement_ready") is False
        and manifest_stop_line.get("python_retirement_ready") is False
        and approval_stop_line.get("python_retirement_ready") is False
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
        "python_retirement_still_blocked": (
            readiness_ready and python_retirement_blocked
        ),
    }


def cleanup_handoff_partial_progress_from_summary(
    cleanup_handoff_current_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(cleanup_handoff_current_summary, dict):
        return {
            "cleanup_handoff_partial_progress_ready": False,
            "cleanup_handoff_current_bound": False,
            "all_artifact_classes_cleanup_handoff_ready": False,
            "old_cleanup_path_disabled_ready": False,
            "cleanup_handoff_evidence_ready": False,
            "cleanup_handoff_evidence_still_blocked": False,
            "live_cleanup_handoff_ready": False,
            "live_cleanup_handoff_still_blocked": False,
            "storage_artifact_handoff_ready": False,
            "storage_artifact_handoff_still_blocked": False,
            "python_retirement_still_blocked": False,
        }

    stop_line = cleanup_handoff_current_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    checks = cleanup_handoff_current_summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    artifact_class_evidence = cleanup_handoff_current_summary.get(
        "artifact_class_evidence"
    )
    if not isinstance(artifact_class_evidence, dict):
        artifact_class_evidence = {}
    artifact_classes_bound = set(EXPECTED_CLEANUP_ARTIFACT_CLASSES).issubset(
        artifact_class_evidence.keys()
    )
    all_classes_ready = (
        artifact_classes_bound
        and stop_line.get("all_artifact_classes_cleanup_handoff_ready") is True
        and all(
            isinstance(artifact_class_evidence.get(artifact_class), dict)
            and artifact_class_evidence[artifact_class].get(
                "artifact_class_cleanup_handoff_ready"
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
    current_bound = (
        cleanup_handoff_current_summary.get("current_binding_ready") is True
        and checks.get("nonclaims_preserved") is True
        and all_classes_ready
        and old_cleanup_disabled
        and cleanup_evidence_ready is False
        and live_cleanup_ready is False
        and storage_handoff_ready is False
        and python_retirement_ready is False
    )

    return {
        "cleanup_handoff_partial_progress_ready": current_bound,
        "cleanup_handoff_current_bound": current_bound,
        "all_artifact_classes_cleanup_handoff_ready": all_classes_ready,
        "old_cleanup_path_disabled_ready": old_cleanup_disabled,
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
        "python_retirement_still_blocked": (
            current_bound and python_retirement_ready is False
        ),
    }


def approval_review_partial_progress_from_summary(
    approval_review_closure_current_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(approval_review_closure_current_summary, dict):
        return {
            "approval_review_partial_progress_ready": False,
            "approval_review_current_binding_ready": False,
            "approval_review_dependency_chain_ready": False,
            "phase_a_signoff_current_ready": False,
            "route_owner_approval_current_ready": False,
            "storage_approval_current_ready": False,
            "shadow_review_current_ready": False,
            "approved_closure_signoff_still_pending": False,
            "approval_review_nonclaims_preserved": False,
            "approval_review_closure_still_blocked": False,
        }

    checks = approval_review_closure_current_summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    stop_line = approval_review_closure_current_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    signoff = approval_review_closure_current_summary.get(
        "approval_review_closure_signoff"
    )
    if not isinstance(signoff, dict):
        signoff = {}

    current_binding_ready = (
        approval_review_closure_current_summary.get("current_binding_ready") is True
    )
    dependency_ready = checks.get("approval_review_dependency_chain_ready") is True
    phase_a_ready = stop_line.get("phase_a_signoff_current_ready") is True
    route_owner_ready = stop_line.get("route_owner_approval_current_ready") is True
    storage_ready = stop_line.get("storage_approval_current_ready") is True
    shadow_ready = stop_line.get("shadow_review_current_ready") is True
    signoff_pending = (
        checks.get("approved_closure_signoff_still_pending") is True
        and signoff.get("ready") is False
        and signoff.get("verdict") == "pending"
    )
    nonclaims_preserved = checks.get("approval_review_nonclaims_preserved") is True
    partial_ready = (
        current_binding_ready
        and dependency_ready
        and phase_a_ready
        and route_owner_ready
        and storage_ready
        and shadow_ready
        and signoff_pending
        and nonclaims_preserved
    )

    return {
        "approval_review_partial_progress_ready": partial_ready,
        "approval_review_current_binding_ready": current_binding_ready,
        "approval_review_dependency_chain_ready": dependency_ready,
        "phase_a_signoff_current_ready": phase_a_ready,
        "route_owner_approval_current_ready": route_owner_ready,
        "storage_approval_current_ready": storage_ready,
        "shadow_review_current_ready": shadow_ready,
        "approved_closure_signoff_still_pending": signoff_pending,
        "approval_review_nonclaims_preserved": nonclaims_preserved,
        "approval_review_closure_still_blocked": partial_ready,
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
    restore_external_storage_signoff_current_summary: dict[str, Any] | None = None,
    restore_manifest_storage_flip_current_summary: dict[str, Any] | None = None,
    storage_approval_current_summary: dict[str, Any] | None = None,
    cleanup_handoff_current_summary: dict[str, Any] | None = None,
    approval_review_closure_current_summary: dict[str, Any] | None = None,
    rust_only_production_verification_current_summary: dict[str, Any] | None = None,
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
    rust_only_production_verification_current = (
        rust_only_production_verification_current_gates(
            rust_only_production_verification_current_summary
        )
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
    restore_storage_readiness_current = (
        restore_storage_readiness_current_from_summaries(
            restore_external_storage_signoff_current_summary,
            restore_manifest_storage_flip_current_summary,
            storage_approval_current_summary,
        )
    )
    cleanup_handoff_partial_progress = (
        cleanup_handoff_partial_progress_from_summary(
            cleanup_handoff_current_summary
        )
    )
    approval_review_partial_progress = (
        approval_review_partial_progress_from_summary(
            approval_review_closure_current_summary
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
    if not blockers["keeps_broad_public_api_cutover_done"]:
        blocked_by.append("broad_public_api_cutover_ready")
    # G048 proves broad public ingress and mounted public Python rollback targets
    # are no longer Phase 5 blockers; remaining Python retirement gates are
    # runtime/storage/approval, not public ingress.
    runtime_scheduler_ready = blockers["keeps_runtime_scheduler_ready_boundary"]
    if not runtime_scheduler_ready:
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
    if not rust_only_production_verification_current[
        "rust_only_production_verification_current_ready"
    ]:
        blocked_by.append("rust_only_production_verification_ready")
    if (
        blockers["keeps_storage_artifact_blocked"]
        or blockers["keeps_approval_closure_blocked"]
        or phase_e_g["keeps_phase_g_gap_blocked"]
    ):
        blocked_by.append("python_retirement_ready")

    readiness = {
        "broad_public_api_cutover_ready": "broad_public_api_cutover_ready"
        not in blocked_by,
        "remaining_python_router_retirement_ready": (
            "remaining_python_router_retirement_ready" not in blocked_by
        ),
        "runtime_scheduler_handoff_ready": "runtime_scheduler_handoff_ready"
        not in blocked_by,
        "storage_artifact_handoff_ready": "storage_artifact_handoff_ready"
        not in blocked_by,
        "approval_review_closure_ready": "approval_review_closure_ready"
        not in blocked_by,
        "rust_only_production_verification_ready": (
            "rust_only_production_verification_ready" not in blocked_by
        ),
        "python_retirement_ready": "python_retirement_ready" not in blocked_by,
    }

    if stop_line["phase5_completion_truth_ready"]:
        if rust_only_production_verification_current[
            "rust_only_production_verification_current_ready"
        ]:
            conclusion = (
                "Phase 5 completion readiness truth is now explicit and executable: "
                "the repo can answer 'is P5 complete?' with a truthful no. Broad "
                "public `/api` ingress now defaults to Rust, runtime/scheduler "
                "handoff is source-bound ready, and Rust-only production "
                "verification is source-bound ready, but storage/artifact handoff, "
                "approval/review closure, and Python retirement remain blocked."
            )
        else:
            conclusion = (
                "Phase 5 completion readiness truth is now explicit and executable: "
                "the repo can answer 'is P5 complete?' with a truthful no. Broad "
                "public `/api` ingress now defaults to Rust and runtime/scheduler "
                "handoff is source-bound ready, but storage/artifact handoff, "
                "approval/review closure, Rust-only production verification, and "
                "Python retirement remain blocked."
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
            "storage_artifact_blocker_current_summary": display_path(
                STORAGE_ARTIFACT_BLOCKER_CURRENT_SUMMARY
            ),
            "storage_artifact_blocker_legacy_restore_prereqs_summary": display_path(
                STORAGE_ARTIFACT_BLOCKER_LEGACY_RESTORE_PREREQS_SUMMARY
            ),
            "restore_external_storage_signoff_current_summary": display_path(
                RESTORE_EXTERNAL_STORAGE_SIGNOFF_CURRENT_SUMMARY
            ),
            "restore_manifest_storage_flip_current_summary": display_path(
                RESTORE_MANIFEST_STORAGE_FLIP_CURRENT_SUMMARY
            ),
            "storage_approval_current_summary": display_path(
                STORAGE_APPROVAL_CURRENT_SUMMARY
            ),
            "cleanup_handoff_current_summary": display_path(
                CLEANUP_HANDOFF_CURRENT_SUMMARY
            ),
            "approval_review_closure_current_summary": display_path(
                APPROVAL_REVIEW_CLOSURE_CURRENT_SUMMARY
            ),
            "rust_only_production_verification_current_summary": display_path(
                RUST_ONLY_PRODUCTION_VERIFICATION_CURRENT_SUMMARY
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
            "restore_storage_readiness_current": restore_storage_readiness_current,
            "cleanup_handoff_partial_progress": cleanup_handoff_partial_progress,
            "approval_review_partial_progress": approval_review_partial_progress,
            "rust_only_production_verification_current": (
                rust_only_production_verification_current
            ),
        },
        "phase5_completion_ready": all(readiness.values()),
        "phase5_completion_current": phase5_completion_current,
        "phase_e_g_current_partial_progress": phase_e_g_current_partial_progress,
        "storage_artifact_partial_progress": storage_artifact_partial_progress,
        "restore_storage_readiness_current": restore_storage_readiness_current,
        "cleanup_handoff_partial_progress": cleanup_handoff_partial_progress,
        "approval_review_partial_progress": approval_review_partial_progress,
        "rust_only_production_verification_current": (
            rust_only_production_verification_current
        ),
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
        storage_artifact_blocker_summary=_read_first_json_if_exists(
            STORAGE_ARTIFACT_BLOCKER_CURRENT_SUMMARY,
            STORAGE_ARTIFACT_BLOCKER_LEGACY_RESTORE_PREREQS_SUMMARY,
        ),
        restore_external_storage_signoff_current_summary=_read_json_if_exists(
            RESTORE_EXTERNAL_STORAGE_SIGNOFF_CURRENT_SUMMARY
        ),
        restore_manifest_storage_flip_current_summary=_read_json_if_exists(
            RESTORE_MANIFEST_STORAGE_FLIP_CURRENT_SUMMARY
        ),
        storage_approval_current_summary=_read_json_if_exists(
            STORAGE_APPROVAL_CURRENT_SUMMARY
        ),
        cleanup_handoff_current_summary=_read_json_if_exists(
            CLEANUP_HANDOFF_CURRENT_SUMMARY
        ),
        approval_review_closure_current_summary=_read_json_if_exists(
            APPROVAL_REVIEW_CLOSURE_CURRENT_SUMMARY
        ),
        rust_only_production_verification_current_summary=_read_json_if_exists(
            RUST_ONLY_PRODUCTION_VERIFICATION_CURRENT_SUMMARY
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
