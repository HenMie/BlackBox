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
BROAD_PUBLIC_API_BLOCKER_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_broad_public_api_blocker_truth.py"
)
AUTH_RETIREMENT_BLOCKER_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_auth_retirement_blocker_truth.py"
)
PYTHON_RETIREMENT_BLOCKER_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_python_retirement_blocker_truth.py"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
PHASE5_BLOCKER_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/phase5-blocker-current/summary.json"
)
PYTHON_RETIREMENT_CURRENT_PARTIAL_PROGRESS_SUMMARY = (
    REPO_ROOT
    / ".omx/artifacts"
    / "python-retirement-after-phase5-blocker-fields-v3"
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
        / f"backend-rust-phase5-blocker-truth-audit-{now_utc_compact()}"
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
    matrix_rows = _table_rows(content, "## Current blocker matrix")
    broad_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Broad public `/api` route ownership now defaults to Rust"
    )
    auth_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Auth route-family Python rollback dependency is retired"
    )
    approval_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Approval and shadow-review gates remain open"
    )
    runtime_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Runtime/scheduler ownership is source-bound Rust default"
    )
    broader_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Broader expansion beyond the reviewed narrow lanes is still unapproved"
    )
    return {
        "indexes_broad_public_api_blocker_evidence": _has_all(
            broad_row["Exact repo evidence"],
            "backend/app/main.py",
            "nginx.conf",
            "docker-entrypoint.sh",
            "docker-compose.yml",
            ".env.example",
            ".env.dev.example",
            "docs/backend-rust/route-owner-manifest-v0.md",
            "docs/backend-rust/public-auth-gateway-verification.md",
            "docs/backend-rust/public-backup-read-gateway-verification.md",
            "scripts/audit_backend_rust_broad_public_api_blocker_truth.py",
        )
        and _has_all(
            broad_row["Current ownership truth"],
            "DEFAULT_API_UPSTREAM now defaults to Rust",
            "default public traffic owner for the shipped `/api` surface is Rust",
            "explicit DEFAULT_API_UPSTREAM override remains the rollback knob",
            "This is public ingress only",
            "runtime/scheduler ownership is tracked by the G100 source-bound Rust-default handoff packet",
            "route-family-specific exceptions remain executable beneath the Rust default",
        )
        and _has_all(
            broad_row["Why Phase 5 is still blocked"],
            "Broad public `/api` ingress no longer blocks Phase 5",
            "does not prove restore/import runtime closeout",
            "does not prove storage/artifact handoff",
            "does not prove scheduler/runtime handoff",
            "does not prove approval/review closure",
            "does not prove Rust-only production verification",
            "does not prove Python retirement",
        )
        and _has_all(
            truthful_statement,
            "The broad public `/api` blocker now also points back to executable",
            "scripts/audit_backend_rust_broad_public_api_blocker_truth.py",
            "the default public `/api` gateway surface now lands on Rust via DEFAULT_API_UPSTREAM",
            "Broad public `/api` ingress now defaults to Rust via DEFAULT_API_UPSTREAM",
            "explicit DEFAULT_API_UPSTREAM override remains the rollback knob",
            "route-family-specific exceptions remain executable beneath the Rust default",
            "This is broad public ingress ownership only",
            "not restore/import runtime closeout",
            "not storage/artifact ownership handoff",
            "not scheduler/runtime handoff",
            "not approval/review closure",
            "not Phase 5 decommission",
            "not Python retirement",
        ),
        "indexes_auth_review_evidence": _has_all(
            auth_row["Exact repo evidence"],
            "scripts/audit_backend_rust_auth_hybrid_truth.py",
            "scripts/audit_backend_rust_auth_review_evidence.py",
            "scripts/audit_backend_rust_auth_retirement_blocker_truth.py",
            "docs/backend-rust/public-auth-gateway-verification.md",
            "docs/backend-rust/control-plane-rollback-runbook.md",
        ),
        "indexes_auth_retirement_blocker_evidence": _has_all(
            truthful_statement,
            "The auth retirement audit now also points back to executable `scripts/audit_backend_rust_auth_retirement_blocker_truth.py` truth only",
            "retired Python auth rollback target",
            "broad public `/api`, non-auth Python routers",
            "approval/review closure",
            "Rust-only production verification",
            "Python retirement",
        ),
        "indexes_phase_a_signoff_evidence": _has_all(
            approval_row["Exact repo evidence"],
            "docs/backend-rust/route-owner-approval-packet-20260328.md",
            "docs/backend-rust/shadow-mirror-policy.md",
            "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md",
            "scripts/audit_backend_rust_phase_a_signoff_scaffolds.py",
        ),
        "indexes_approval_review_blocker_evidence": _has_all(
            approval_row["Exact repo evidence"],
            "scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py",
            "scripts/audit_backend_rust_shadow_review_truth.py",
            "scripts/audit_backend_rust_storage_approval_readiness_truth.py",
            "scripts/audit_backend_rust_approval_review_blocker_truth.py",
        )
        and _has_all(
            truthful_statement,
            "The approval/review blocker now also points back to executable `scripts/audit_backend_rust_approval_review_blocker_truth.py` blocker truth only",
            "Phase A scaffold, route-owner readiness, storage approval-readiness, and shadow review lanes all remain pending-state repo truth",
            "implied sign-off closure",
            "live shadow enablement",
            "handoff readiness",
            "The shadow review lane now also points back to executable `scripts/audit_backend_rust_shadow_review_truth.py` review truth only",
            "review-ready + approver-pending only",
        ),
        "indexes_route_owner_readiness_evidence": _has_all(
            normalized,
            "scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py",
            "approval-ready with external verdict pending only",
            "route-owner / storage sign-off row remains pending-state repo truth",
            "storage/artifact blocker decomposition",
        ),
        "indexes_storage_artifact_blocker_evidence": _has_all(
            normalized,
            "scripts/audit_backend_rust_storage_artifact_blocker_truth.py",
            "scripts/audit_backend_rust_storage_compatibility_truth.py",
            "scripts/audit_backend_rust_cleanup_authority_truth.py",
            "scripts/audit_backend_rust_cleanup_authority_live_evidence.py",
            "scripts/audit_backend_rust_media_owner_truth.py",
            "scripts/audit_backend_rust_export_restore_owner_truth.py",
            "scripts/audit_backend_rust_backup_restore_followup_truth.py",
            "scripts/audit_backend_rust_backup_public_helper_truth.py",
            "scripts/audit_backend_rust_backup_public_read_review_evidence.py",
            "scripts/audit_backend_rust_storage_approval_readiness_truth.py",
            "storage/artifact blocker now points back to executable compatibility, cleanup-authority, media/image, export/restore, and approval-readiness audits",
            "cleanup-authority live field evidence now records current Python worker-backed cleanup execution against live storage mounts",
            ".omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/",
            "`Running database migrations...` and `/health` 200",
            ".omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/",
            "were both `running` with docker inspect health `healthy`",
            "the current Python storage-visible services",
            "the current Rust services",
            "had no `/app/backend/storage` bind mount in `docker inspect`",
            "same-stack Python cleanup probe as present-state operational context only",
            "rollback discoverability after a real handoff",
            "rollback-capable control plane",
        ),
        "indexes_phase_e_storage_gap_truth_chain": _has_all(
            normalized,
            "scripts/audit_backend_rust_phase_e_batch_a_plan_truth.py",
            "scripts/audit_backend_rust_remaining_flow_plan_truth.py",
            "scripts/audit_backend_rust_phase_e_g_gap_truth.py",
            "scripts/audit_backend_rust_cleanup_handoff_feasibility_truth.py",
        )
        and _has_all(
            truthful_statement,
            "Batch A scaffold-only truth",
            "remaining-flow planning truth",
            "Phase E/G exact remaining-gap truth",
            "cleanup-handoff feasibility truth",
            "no-proof-runner state",
            "implied handoff/readiness claims",
        ),
        "indexes_phase5_completion_answer_truth": _has_all(
            normalized,
            "scripts/audit_backend_rust_phase5_completion_readiness_truth.py",
            "scripts/audit_backend_rust_python_retirement_blocker_truth.py",
        )
        and _has_all(
            truthful_statement,
            "simple “is Phase 5 actually complete?” answer",
            "blocker truth only: no",
            "Broad public `/api` ingress and source-bound runtime/scheduler ownership no longer block Phase 5 readiness",
            "storage/artifact ownership, approval/review closure, Rust-only production verification, and Python retirement remain blocked by current repo truth.",
        ),
        "indexes_python_retirement_blocker_evidence": _has_all(
            truthful_statement,
            "The Python retirement blocker now also points back to executable `scripts/audit_backend_rust_python_retirement_blocker_truth.py` blocker truth only",
            "Python retirement blocked by current repo truth",
            "active Python ownership surfaces",
            "approval/review gates",
            "Phase E/G exact remaining gaps",
            "Phase 5 decommission",
        ),
        "indexes_runtime_scheduler_blocker_evidence": _has_all(
            runtime_row["Exact repo evidence"],
            "docker-compose.yml",
            ".env.example",
            ".env.dev.example",
            "docker-entrypoint.sh",
            "backend/app/config.py",
            "scripts/materialize_backend_rust_scheduler_handoff_current.py",
            "scripts/materialize_backend_rust_worker_handoff_current.py",
            "scripts/materialize_backend_rust_runtime_scheduler_handoff_current.py",
            ".omx/artifacts/scheduler-handoff-current/summary.json",
            ".omx/artifacts/worker-handoff-current/summary.json",
            ".omx/artifacts/runtime-scheduler-handoff-current/summary.json",
        )
        and _has_all(
            runtime_row["Current ownership truth"],
            "Python TaskIQ worker and scheduler services are rollback-profile-only",
            "Python cron/worker/emitter gates default off",
            "persistent Rust scheduler/worker services default on",
            "backup cron, moments/diary cron, and moments/diary worker execution",
            "scheduler_owner, and worker_owner to Rust default evidence",
        )
        and _has_all(
            runtime_row["Why Phase 5 is still blocked"],
            "Runtime/scheduler handoff no longer blocks Phase 5 readiness",
            "does not prove storage/artifact handoff",
            "approval/review closure",
            "Rust-only production verification",
            "production-path grep cleanup",
            "post-retirement rollback readiness",
            "migration-history retirement",
            "completed Python retirement",
            "Python TaskIQ files remain rollback/reference and historical evidence",
        )
        and _has_all(
            normalized,
            "The runtime/scheduler handoff now points back to executable G100 current packets for scheduler_owner and worker_owner source-bound Rust defaults instead of a prose-only runtime blocker summary.",
            "The runtime/scheduler handoff now also points back to executable `scripts/materialize_backend_rust_runtime_scheduler_handoff_current.py` truth",
            "scheduler_owner and worker_owner bound to rollback-profile Python services plus Rust default scheduler/worker services",
            "runtime/scheduler handoff is now a completed source-bound readiness dependency for the runtime/scheduler lane only",
            "**not** storage/artifact handoff",
            "**not** approval/review closure",
            "**not** Rust-only production verification",
            "**not** completed Python retirement",
        ),
        "indexes_gate_b5_release_proof": _has_all(
            broader_row["Exact repo evidence"],
            "docs/backend-rust/deploy-split-review.md",
            "docs/backend-rust/published-release-image-audit-20260401.md",
            "scripts/audit_backend_rust_gate_b5_release_proof.py",
        ),
        "keeps_phase5_blocker_truth_narrow": _has_all(
            auth_row["Why Phase 5 is still blocked"],
            "Auth no longer blocks Phase 5 via a Python auth rollback target",
            "Python retirement proof",
        )
        and _has_all(
            approval_row["Why Phase 5 is still blocked"],
            "current narrow candidate-write evidence",
            "not yet fully approved",
            "broader handoff decisions",
        )
        and _has_all(
            broader_row["Why Phase 5 is still blocked"],
            "still not route-owner approval, storage/artifact handoff, or Python shutdown proof",
            "published auth-lane rollback proof is now closed for the reviewed trio",
            "broader expansion remains unapproved because storage/artifact ownership, shipped-path write/stop-writing/real-handoff rollback proof, and approval/review gates remain open",
        )
        and _has_all(
            truthful_statement,
            "route-family-specific confidence only",
            "runtime/scheduler handoff is now a completed source-bound readiness dependency",
            "`backup_restore_vector_rebuild_followup` anchor plus candidate_write restore-start job-emitter prep helper",
            "storage/artifact rollback handoff",
            "storage migration ADR still remains approval-ready plus approver-pending only",
            "cleanup authority stays Python-owned",
            "cleaner-handoff proof is still missing",
            "Python retirement is still blocked",
            "open approval/review gates",
        )
        and _has_all(
            normalized,
            "This artifact does **not** approve Phase 5 decommission.",
            "completed Phase 5 Python decommission",
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_phase5_storage_routes_python_owned": _has_all(
            normalized,
            "| `/api/v1/data` export trigger + download (`POST /export`, "
            "`GET /export/{job_id}/download`) | Rust-owned route-family "
            "(exact POST /export and download GET -> Rust; no mounted Python "
            "export public ingress rollback target)",
            "Python storage/archive residuals remain below ingress",
            "| `/api/v1/data` backup trigger (`POST /backup`) | "
            "Rust-owned route-family (exact backup trigger exception -> Rust; "
            "no mounted Python backup public ingress rollback target)",
            "live shipped-worker archive/storage/cleanup owner chain and rollback target remain Python-owned until a later handoff",
            "| `/api/v1/data` restore trigger (`POST /restore`) | "
            "Rust-owned route-family (exact restore trigger exception -> Rust; "
            "no mounted Python restore public ingress rollback target)",
            "Python still owns restore worker/runtime, import closeout, and broader storage-backed restore semantics",
            "| `/api/v1/data` import trigger (`POST /import`) | Rust-owned route-family",
            "no broad /api fallback or storage/runtime handoff implied",
            "| `/api/v1/data` restore/import runtime closeout residuals | Python for restore/import runtime closeout residuals below public ingress",
            "Status: restore runtime/status closeout, broad archive/import follow-up, and storage/artifact cleanup remain unmigrated below exact Rust public ingress exceptions",
            "Residual restore/import runtime closeout, archive/import follow-up, and storage/artifact cleanup remain Python-owned below exact Rust public ingress exceptions",
            "| `/api/v1/media` media/image pipeline | Rust-owned route-family",
            "Python generated-image/runtime residuals remain",
            "storage/artifact ownership remains Python until storage ADR approval",
        )
    }

def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_phase5_blocker_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_broad_public_api_blocker_truth.py`",
            "`docker-entrypoint.sh`",
            "`backend/app/main.py`",
            "`audit_backend_rust_phase5_blocker_truth.py`",
            "`phase5-decommission-blockers-20260329.md`",
            "`audit_backend_rust_auth_review_evidence.py`",
            "`audit_backend_rust_auth_retirement_blocker_truth.py`",
            "`audit_backend_rust_backup_public_read_review_evidence.py`",
            "`audit_backend_rust_memory_rebuild_phase_c_truth.py`",
            "`audit_backend_rust_backup_creation_cron_owner_truth.py`",
            "`audit_backend_rust_moments_diary_cron_owner_truth.py`",
            "`audit_backend_rust_table_fill_auto_fill_owner_truth.py`",
            "`audit_backend_rust_runtime_scheduler_blocker_truth.py`",
            "`audit_backend_rust_phase_a_signoff_scaffolds.py`",
            "`audit_backend_rust_approval_review_blocker_truth.py`",
            "`audit_backend_rust_storage_artifact_blocker_truth.py`",
            "`audit_backend_rust_gate_b5_release_proof.py`",
            "G048 Python retirement index: `audit_backend_rust_python_retirement_blocker_truth.py`",
            "`phase5_current_partial_progress`",
            "`phase5_completion_truth_ready=true`",
            "`phase_e_g_current_partial_progress_ready=true`",
            "`remaining_flow_plan_current_partial_progress_ready=true`",
            "`full_replacement_current_plan_partial_progress_ready=true`",
            "`full_replacement_current_plan_truth_ready=true`",
            "`broad_api_readiness_current_partial_progress_ready=true`",
            "`broad_api_readiness_gate_truth_ready=true`",
            "`phase_f_broad_cutover_ready=true`",
            "`leader_only_f3_cutover_allowed_now=true`",
            "`phase_e_g_gap_closure_still_blocked=true`",
            "approval-first planning truth only",
            "bounded runtime/storage/route-family prep context only",
            "including the same-stack repaired cleanup live boot/repair operational context plus the fresh healthy-at-probe refresh and the current shared-storage visibility evidence that still sit beneath the storage/artifact blocker chain as operational context only rather than handoff proof",
        ),
        "keeps_phase5_index_truthful": _has_all(
            normalized,
            "Phase 5 decommission is still blocked.",
            "route-family-specific confidence only",
            "The auth-retirement blocker truth audit now records that the old auth-specific",
            "blocker is retired; it is **not** broad public `/api` cutover",
            "The Python-retirement blocker truth audit is **not** broad public `/api` ingress cutover proof",
            "The Phase A sign-off scaffold audit is **not** external approver sign-off",
            "The reviewer-facing backup public-read evidence audit is **not** broad public `/api` cutover",
            "The storage/artifact blocker truth audit is **not** storage/artifact",
            "This Gate B.5 release-proof audit is **not** a published-tag rollback rehearsal",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    phase5_section = _section(content, "## Phase 5 blocker truth audit")
    normalized = _normalize(phase5_section)
    return {
        "tracks_phase5_blocker_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_phase5_blocker_truth.py --artifacts-dir .omx/artifacts/phase5-blocker-truth-audit",
            "phase5-decommission-blockers-20260329.md",
            "audit_backend_rust_broad_public_api_blocker_truth.py",
            "audit_backend_rust_auth_retirement_blocker_truth.py",
            "audit_backend_rust_auth_review_evidence.py",
            "audit_backend_rust_backup_public_read_review_evidence.py",
            "audit_backend_rust_memory_rebuild_phase_c_truth.py",
            "audit_backend_rust_backup_creation_cron_owner_truth.py",
            "audit_backend_rust_moments_diary_cron_owner_truth.py",
            "audit_backend_rust_table_fill_auto_fill_owner_truth.py",
            "audit_backend_rust_runtime_scheduler_blocker_truth.py",
            "audit_backend_rust_phase_a_signoff_scaffolds.py",
            "audit_backend_rust_approval_review_blocker_truth.py",
            "audit_backend_rust_storage_artifact_blocker_truth.py",
            "audit_backend_rust_gate_b5_release_proof.py",
            "audit_backend_rust_python_retirement_blocker_truth.py",
            "phase5_current_partial_progress",
            "phase5_completion_truth_ready=true",
            "phase_e_g_current_partial_progress_ready=true",
            "remaining_flow_plan_current_partial_progress_ready=true",
            "full_replacement_current_plan_partial_progress_ready=true",
            "full_replacement_current_plan_truth_ready=true",
            "broad_api_readiness_current_partial_progress_ready=true",
            "broad_api_readiness_gate_truth_ready=true",
            "phase_f_broad_cutover_ready=true",
            "leader_only_f3_cutover_allowed_now=true",
            "phase_e_g_gap_closure_still_blocked=true",
            "approval-first planning truth only",
            "bounded runtime/storage/route-family prep context only",
            "same-stack repaired cleanup live boot/repair operational context",
            "fresh healthy-at-probe refresh",
            "shared-storage visibility evidence",
            "operational context only beneath the storage/artifact blocker chain",
            "runtime/scheduler handoff explicit as source-bound Rust-default readiness",
            "G100 scheduler_owner / worker_owner current packets",
        ),
        "keeps_phase5_verification_stop_line_truthful": _has_all(
            phase5_section,
            "does **not** prove Phase 5 decommission",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove external approver sign-off",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Python retirement",
        ),
    }


def _evidence_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def phase5_blocker_current_gates(
    phase5_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not phase5_summary:
        return {
            "phase5_blocker_current_evidence_ready": False,
            "broad_api_blocker_evidence_ready": False,
            "runtime_scheduler_blocker_evidence_ready": False,
            "storage_artifact_blocker_evidence_ready": False,
            "approval_review_blocker_evidence_ready": False,
            "python_retirement_blocker_evidence_ready": False,
            "phase5_blocker_dependency_chain_ready": False,
            "phase5_blocker_nonclaims_preserved": False,
        }

    broad_api_ready = _evidence_ref_ready(
        phase5_summary.get("broad_api_blocker_evidence")
    )
    runtime_ready = _evidence_ref_ready(
        phase5_summary.get("runtime_scheduler_blocker_evidence")
    )
    storage_ready = _evidence_ref_ready(
        phase5_summary.get("storage_artifact_blocker_evidence")
    )
    approval_ready = _evidence_ref_ready(
        phase5_summary.get("approval_review_blocker_evidence")
    )
    python_retirement_ready = _evidence_ref_ready(
        phase5_summary.get("python_retirement_blocker_evidence")
    )

    stop_line = phase5_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("phase5_blocker_truth_ready") is True
        and stop_line.get("public_route_family_matrix_truth_ready") is True
        and stop_line.get("storage_artifact_blocker_truth_ready") is True
        and stop_line.get("phase5_completion_truth_ready") is True
        and stop_line.get("broad_public_api_cutover_ready") is True
        and stop_line.get("runtime_scheduler_handoff_ready") is True
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("approval_review_closure_ready") is False
        and stop_line.get("rust_only_production_verification_ready") is False
        and stop_line.get("python_retirement_ready") is False
    )

    non_claims = " ".join(phase5_summary.get("non_claims", []))
    nonclaims_preserved = (
        "not Phase 5 decommission" in non_claims
        and "not broad public `/api` completion beyond ingress default" in non_claims
        and "not runtime/scheduler handoff" in non_claims
        and "not external approver sign-off" in non_claims
        and "not storage/artifact ownership handoff" in non_claims
        and "not Rust-only production verification" in non_claims
        and "not Python retirement" in non_claims
    )
    current_ready = (
        broad_api_ready
        and runtime_ready
        and storage_ready
        and approval_ready
        and python_retirement_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "phase5_blocker_current_evidence_ready": current_ready,
        "broad_api_blocker_evidence_ready": broad_api_ready,
        "runtime_scheduler_blocker_evidence_ready": runtime_ready,
        "storage_artifact_blocker_evidence_ready": storage_ready,
        "approval_review_blocker_evidence_ready": approval_ready,
        "python_retirement_blocker_evidence_ready": python_retirement_ready,
        "phase5_blocker_dependency_chain_ready": dependency_ready,
        "phase5_blocker_nonclaims_preserved": nonclaims_preserved,
    }


def python_retirement_current_partial_progress_from_summary(
    python_retirement_blocker_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(python_retirement_blocker_summary, dict):
        return {
            "python_retirement_current_partial_progress_ready": False,
            "python_retirement_blocker_truth_ready": False,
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
            "phase_f_broad_cutover_ready": False,
            "leader_only_f3_cutover_allowed_now": False,
            "storage_artifact_partial_progress_ready": False,
            "storage_artifact_handoff_still_blocked": False,
            "broad_public_api_completion_beyond_ingress_still_blocked": False,
            "python_retirement_still_blocked": False,
            "safe_current_lane_still_bounded_prep": False,
            "remaining_flow_plan_still_approval_first_only": False,
            "phase_e_g_gap_closure_still_blocked": False,
        }

    stop_line = python_retirement_blocker_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    progress = python_retirement_blocker_summary.get("phase5_current_partial_progress")
    if not isinstance(progress, dict):
        progress = {}

    blocker_truth_ready = (
        stop_line.get("python_retirement_blocker_truth_ready") is True
    )
    phase5_current_ready = (
        progress.get("phase5_current_partial_progress_ready") is True
    )
    phase5_completion_truth_ready = (
        progress.get("phase5_completion_truth_ready") is True
    )
    phase5_completion_still_blocked = (
        progress.get("phase5_completion_still_blocked") is True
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
    phase_f_broad_cutover_ready = (
        progress.get("phase_f_broad_cutover_ready") is True
    )
    leader_only_f3_cutover_allowed_now = (
        progress.get("leader_only_f3_cutover_allowed_now") is True
    )
    storage_partial_ready = (
        progress.get("storage_artifact_partial_progress_ready") is True
    )
    storage_still_blocked = (
        progress.get("storage_artifact_handoff_still_blocked") is True
    )
    broad_api_completion_still_blocked = (
        progress.get("broad_public_api_completion_beyond_ingress_still_blocked")
        is True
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
        blocker_truth_ready
        and phase5_current_ready
        and phase5_completion_truth_ready
        and phase5_completion_still_blocked
        and phase_e_g_partial_ready
        and phase_e_g_truth_ready
        and remaining_flow_partial_ready
        and remaining_flow_truth_ready
        and current_plan_partial_ready
        and current_plan_truth_ready
        and broad_api_readiness_current_partial_progress_ready
        and broad_api_readiness_gate_truth_ready
        and phase_f_broad_cutover_ready
        and leader_only_f3_cutover_allowed_now
        and storage_partial_ready
        and storage_still_blocked
        and broad_api_completion_still_blocked
        and python_retirement_still_blocked
        and safe_current_lane
        and approval_first_only
        and phase_e_g_gap_closure_still_blocked
    )
    return {
        "python_retirement_current_partial_progress_ready": partial_progress_ready,
        "python_retirement_blocker_truth_ready": blocker_truth_ready,
        "phase5_current_partial_progress_ready": phase5_current_ready,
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
        "phase_f_broad_cutover_ready": phase_f_broad_cutover_ready,
        "leader_only_f3_cutover_allowed_now": leader_only_f3_cutover_allowed_now,
        "storage_artifact_partial_progress_ready": storage_partial_ready,
        "storage_artifact_handoff_still_blocked": storage_still_blocked,
        "broad_public_api_completion_beyond_ingress_still_blocked": (
            broad_api_completion_still_blocked
        ),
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
    route_owner_manifest: str,
    backend_rust_readme: str,
    verification_evidence: str,
    phase5_summary: dict[str, Any] | None = None,
    python_retirement_blocker_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    blockers = audit_phase5_blockers(phase5_blockers)
    manifest = audit_route_owner_manifest(route_owner_manifest)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    phase5_current = phase5_blocker_current_gates(phase5_summary)
    python_retirement_current_partial_progress = (
        python_retirement_current_partial_progress_from_summary(
            python_retirement_blocker_summary
        )
    )
    stop_line = {
        "phase5_blockers_ready": all(blockers.values()),
        "route_owner_manifest_ready": all(manifest.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["phase5_blocker_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "phase5_blocker_truth_ready" and not ok
    ]
    if stop_line["phase5_blocker_truth_ready"]:
        conclusion = (
            "Phase 5 blocker truth is now explicit and executable across the "
            "blocker matrix, route-owner manifest, README index, and verification map: auth hybrid, "
            "the auth-retirement blocker, Phase A approval scaffolds, "
            "storage/artifact blocker decomposition, and Gate B.5 release-proof "
            "remain grounded without overstating decommission, broad public "
            "`/api` cutover, storage/artifact ownership handoff, external "
            "approver sign-off, or Python retirement."
        )
    else:
        conclusion = (
            "Phase 5 blocker truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "phase5_blocker_current_summary": display_path(
                PHASE5_BLOCKER_CURRENT_SUMMARY
            ),
            "python_retirement_current_partial_progress_summary": display_path(
                PYTHON_RETIREMENT_CURRENT_PARTIAL_PROGRESS_SUMMARY
            ),
        },
        "checks": {
            "phase5_blockers": blockers,
            "route_owner_manifest": manifest,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "phase5_blocker_current": phase5_current,
            "python_retirement_current_partial_progress": (
                python_retirement_current_partial_progress
            ),
        },
        "phase5_blocker_current": phase5_current,
        "python_retirement_current_partial_progress": (
            python_retirement_current_partial_progress
        ),
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether the Phase 5 blocker matrix stays grounded in the "
            "current executable auth, Phase A, and Gate B.5 stop-lines."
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
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        phase5_summary=_read_json_if_exists(PHASE5_BLOCKER_CURRENT_SUMMARY),
        python_retirement_blocker_summary=_read_json_if_exists(
            PYTHON_RETIREMENT_CURRENT_PARTIAL_PROGRESS_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[phase5-blocker-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["phase5_blocker_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
