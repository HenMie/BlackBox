#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
REMAINING_FLOW_RALPLAN = Path(
    "docs/backend-rust/remaining-flow-ralplan-20260331.md"
)
REMAINING_FLOW_PRD = Path(
    "docs/backend-rust/remaining-flow-prd-execution.md"
)
REMAINING_FLOW_TEST_SPEC = Path(
    "docs/backend-rust/remaining-flow-test-spec-execution.md"
)
PHASE5_BLOCKERS = Path("docs/backend-rust/phase5-decommission-blockers-20260329.md")
ROUTE_OWNER_MANIFEST = Path("docs/backend-rust/route-owner-manifest-v0.md")
STORAGE_MIGRATION_ADR = Path("docs/backend-rust/storage-migration-adr-template.md")
STORAGE_MIXED_DRILL = Path(
    "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
)
ROUTE_OWNER_PACKET = Path("docs/backend-rust/route-owner-approval-packet-20260328.md")
BACKEND_RUST_README = Path("docs/backend-rust/README.md")
VERIFICATION_EVIDENCE = Path("docs/backend-rust/verification-evidence.md")
CLEANUP_MISSING_PRIMITIVES_AUDIT = Path(
    "scripts/audit_backend_rust_cleanup_handoff_missing_primitives.py"
)
CLEANUP_FEASIBILITY_AUDIT = Path(
    "scripts/audit_backend_rust_cleanup_handoff_feasibility_truth.py"
)
REMAINING_FLOW_PLAN_AUDIT = Path("scripts/audit_backend_rust_remaining_flow_plan_truth.py")
PHASE5_BLOCKER_AUDIT = Path("scripts/audit_backend_rust_phase5_blocker_truth.py")
STORAGE_ARTIFACT_BLOCKER_AUDIT = Path(
    "scripts/audit_backend_rust_storage_artifact_blocker_truth.py"
)
STORAGE_APPROVAL_READINESS_AUDIT = Path(
    "scripts/audit_backend_rust_storage_approval_readiness_truth.py"
)
ROUTE_OWNER_READINESS_AUDIT = Path(
    "scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py"
)
REMAINING_FLOW_PLAN_CURRENT_PARTIAL_PROGRESS_SUMMARY = Path(
    ".omx/artifacts/remaining-flow-after-full-replacement-blocker-fields-v3/summary.json"
)
PHASE_E_G_CLOSURE_CURRENT_SUMMARY = Path(
    ".omx/artifacts/phase-e-g-closure-current/summary.json"
)


def now_utc_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ensure_artifact_dir(path: Path | None) -> Path:
    if path is not None:
        artifact_dir = path if path.is_absolute() else (REPO_ROOT / path)
        artifact_dir = artifact_dir.resolve()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        return artifact_dir
    artifact_dir = REPO_ROOT / ".omx" / "artifacts" / f"backend-rust-phase-e-g-gap-truth-{now_utc_compact()}"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def repo_path(path: Path) -> Path:
    return REPO_ROOT / path


def resolve_repo_overlay(path: Path) -> Path:
    for base in (REPO_ROOT, *REPO_ROOT.parents):
        candidate = base / path
        if candidate.exists():
            return candidate
    return repo_path(path)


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


def audit_phase_e_gap_truth(*, remaining_flow_ralplan: str, phase5_blockers: str, route_owner_manifest: str, storage_migration_adr: str, storage_mixed_drill: str, route_owner_packet: str, cleanup_missing_primitives_audit: str, cleanup_feasibility_audit: str, storage_artifact_blocker_audit: str, storage_approval_readiness_audit: str) -> dict[str, bool]:
    phase_e_section = _normalize(_section(remaining_flow_ralplan, "### Phase E — Storage / artifact ownership handoff（leader 主导，team 做 compatibility/drill/evidence）"))
    manifest = _normalize(route_owner_manifest)
    storage_adr = _normalize(storage_migration_adr)
    mixed_drill = _normalize(storage_mixed_drill)
    packet = _normalize(route_owner_packet)
    missing_primitives = _normalize(cleanup_missing_primitives_audit)
    feasibility = _normalize(cleanup_feasibility_audit)
    return {
        "phase_e_plan_keeps_handoff_as_future_state_only": _has_all(
            phase_e_section,
            "mixed old/new artifact drill 已记录",
            "Python rollback 后仍能发现、读取、下载、恢复 Rust-produced artifacts。",
            "old cleaner disablement proof 完整。",
            "cleanup authority 单链明确。",
        ),
        "phase_e_gap_keeps_python_storage_owner_active": _has_all(
            manifest,
            "storage/artifact owner = Python",
            "storage/artifact owner = Python",
            "download/file-serving",
            "Rollback target",
            "| `/api/v1/data` export trigger + download (`POST /export`, "
            "`GET /export/{job_id}/download`) | hybrid (gateway exact-match → Rust) | "
            "production | hybrid (Rust public trigger/download handlers; Python router "
            "still mounted for rollback) | Rust | Rust | Python | Python | Gateway:",
            "| `/api/v1/data` backup trigger (`POST /backup`) | hybrid "
            "(gateway exact-match → Rust) | production | hybrid (Rust public "
            "trigger handler; Python router still mounted for rollback) | Rust | "
            "Rust | Python | Python | Gateway:",
            "| `/api/v1/data` restore trigger (`POST /restore`) | hybrid "
            "(gateway exact-match → Rust) | production | hybrid (Rust "
            "restore-start AsyncJob creation; Python restore worker still owns "
            "running/completed/failed closeout) | Rust | Python | Python | "
            "Python | Gateway:",
            "| `/api/v1/data` restore/import writes except trigger (`POST /import`; "
            "restore worker/closeout) | "
            "Python | production | Python | Python | Python | Python | Python |",
            "| `/api/v1/media` media/image pipeline | hybrid (gateway exact-match GET/OPTIONS → Rust) | "
            "production metadata-list exception with candidate_write internal helpers | hybrid "
            "(Rust metadata-list read plus direct upload/delete sidecars and candidate_write MediaAsset upload/delete helpers and "
            "list/lookup truth; Python production public writes/file-serving/generated-image runtime) | Python | "
            "n/a | Python (Rust direct upload/delete sidecars and candidate_write file write/delete/visibility prep only; "
            "no storage handoff) | Python |",
            "storage/artifact ownership remains Python until storage ADR approval",
        ),
        "phase_e_gap_keeps_missing_cleanup_primitives_explicit": _has_all(
            missing_primitives,
            "old_cleanup_path_disabled",
            "rollback_discoverability_after_real_handoff",
            "external_storage_signoff_verdict",
            "cleanup_handoff_current_summary",
            "proof_runner_supported = cleanup_handoff_current_summary",
            "satisfied_by_cleanup_handoff_current_summary",
            "Keep the current `blackbox-rust-drill` tmp stack framed as operational context only; do not claim or attempt a truthful cleanup-handoff rollback drill yet.",
        ) and _has_all(
            feasibility,
            "Python old-cleaner stop-writing now has a standalone default-off Rust cleanup owner",
            "only suppresses Python backup/export cleanup in candidate_write mode",
            "still lacks a live cleanup-handoff runner",
        ) and _has_all(
            _normalize(storage_artifact_blocker_audit),
            "The Phase E Batch B restore/upload prep truth audit now freezes restore as",
            "backup_restore_vector_rebuild_followup",
            "not restore runtime ownership handoff",
            "not restore/import status closeout handoff",
            "not upload/media runtime or storage ownership handoff",
        ),
        "phase_e_gap_keeps_rollback_discoverability_and_signoff_pending": _has_all(
            storage_adr,
            "keep cleanup authority excluded from any current sign-off until old-cleaner",
            "disablement and rollback discoverability proof are both recorded",
            "the old cleaner is disabled before the new cleaner becomes authoritative",
            "any storage/artifact owner transfer approval",
            "remaining cleanup-handoff preconditions",
        ) and _has_all(
            mixed_drill,
            "Cleanup ownership remains",
            "Python-only",
            "old cleaner disabled before new cleaner becomes",
            "authoritative” gate explicitly **unmet**",
        ) and _has_all(
            packet,
            "cleaner-handoff proof and final external verdict still pending",
            "remaining cleanup-handoff preconditions",
        ),
    }


def audit_phase_g_gap_truth(*, remaining_flow_ralplan: str, remaining_flow_prd: str, remaining_flow_test_spec: str, phase5_blockers: str, route_owner_manifest: str, route_owner_readiness_audit: str, remaining_flow_plan_audit: str, phase5_blocker_audit: str) -> dict[str, bool]:
    phase_g_section = _normalize(_section(remaining_flow_ralplan, "### Phase G — Python retirement / Phase 5 decommission（最后单 owner 收尾）"))
    prd = _normalize(remaining_flow_prd)
    test_spec = _normalize(remaining_flow_test_spec)
    blockers = _normalize(_section(phase5_blockers, "## Truthful current statement"))
    manifest = _normalize(route_owner_manifest)
    route_owner_readiness = _normalize(route_owner_readiness_audit)
    remaining_flow = _normalize(remaining_flow_plan_audit)
    return {
        "phase_g_plan_keeps_python_retirement_as_final_owner_only_goal": _has_all(
            phase_g_section,
            "移除 Python backend、TaskIQ runtime、bridge envs、hybrid docs、fallback paths",
            "Python backend 不再挂 public routers",
            "Python TaskIQ broker/scheduler 不再承担生产 runtime 语义",
            "Rust 成为唯一 uploads/storage/archive/cleanup owner",
        ) and _has_all(prd, "8. Phase G Python retirement / Phase 5 decommission") and _has_all(
            test_spec,
            "最终 Phase G 完成时：Python backend / TaskIQ runtime / auth fallback / cleanup authority 全部退役",
        ),
        "phase_g_gap_keeps_broad_public_runtime_and_storage_blockers_open": _has_all(
            blockers,
            "Python retirement is still blocked by active Python ownership in public route ingress, job runtime, scheduler, and storage/artifact surfaces.",
            "Python retirement is also still blocked by open approval/review gates",
            "No truthful repo-side statement can currently claim:",
            "- broad public `/api` cutover to Rust",
            "- storage/artifact ownership handoff",
            "- full scheduler/runtime ownership handoff",
            "- completed Phase 5 Python decommission",
        ) and _has_all(
            manifest,
            "storage/artifact owner = Python",
            "download/file-serving",
            "Rollback target",
            "| `/api/v1/data` export trigger + download (`POST /export`, "
            "`GET /export/{job_id}/download`) | hybrid (gateway exact-match → Rust) | "
            "production | hybrid (Rust public trigger/download handlers; Python router "
            "still mounted for rollback) | Rust | Rust | Python | Python | Gateway:",
            "| `/api/v1/data` backup trigger (`POST /backup`) | hybrid "
            "(gateway exact-match → Rust) | production | hybrid (Rust public "
            "trigger handler; Python router still mounted for rollback) | Rust | "
            "Rust | Python | Python | Gateway:",
            "| `/api/v1/data` restore trigger (`POST /restore`) | hybrid "
            "(gateway exact-match → Rust) | production | hybrid (Rust "
            "restore-start AsyncJob creation; Python restore worker still owns "
            "running/completed/failed closeout) | Rust | Python | Python | "
            "Python | Gateway:",
            "| `/api/v1/data` restore/import writes except trigger (`POST /import`; "
            "restore worker/closeout) | "
            "Python | production | Python | Python | Python | Python | Python |",
            "| `/api/v1/media` media/image pipeline | hybrid (gateway exact-match GET/OPTIONS → Rust) | "
            "production metadata-list exception with candidate_write internal helpers | hybrid "
            "(Rust metadata-list read plus direct upload/delete sidecars and candidate_write MediaAsset upload/delete helpers and "
            "list/lookup truth; Python production public writes/file-serving/generated-image runtime) | Python | "
            "n/a | Python (Rust direct upload/delete sidecars and candidate_write file write/delete/visibility prep only; "
            "no storage handoff) | Python |",
        ),
        "phase_g_gap_keeps_auth_hybrid_and_approval_nonclaims_explicit": _has_all(
            blockers,
            "Python retirement is still blocked by active Python ownership in public route",
            "job runtime, scheduler, and storage/artifact surfaces.",
            "The Phase 4 review/approval packet set is materially prepared.",
        ) and _has_all(
            remaining_flow,
            "completed Phase A/B gates",
            "Gate B.5 closure",
            "storage/artifact handoff",
            "Python retirement remain outside the",
            "current scope",
        ) and _has_all(
            route_owner_readiness,
            "approval-ready with external verdict pending only",
            "approved sign-off",
            "public cutover",
            "storage/artifact handoff",
            "Python retirement remain outside the",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_phase_e_g_gap_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_phase_e_g_gap_truth.py`",
            "`audit_backend_rust_remaining_flow_plan_truth.py`",
            "`full_replacement_current_plan_partial_progress`",
            "`remaining_flow_plan_current_partial_progress`",
            "`remaining_flow_plan_truth_ready=true`",
            "`phase5_completion_truth_ready=true`",
            "`phase_e_g_current_partial_progress_ready=true`",
            "`remaining_flow_plan_current_partial_progress_ready=true`",
            "`phase_e_g_gap_closure_still_blocked=true`",
            "`broad_api_readiness_current_partial_progress_ready=true`",
            "`phase_f_broad_cutover_still_blocked=true`",
            "`leader_only_f3_cutover_still_blocked=true`",
            "`storage_artifact_partial_progress`",
            "Phase E exact remaining gaps",
            "Phase G exact remaining gaps",
            "approval-first planning truth only",
            "bounded runtime/storage/route-family prep context only",
            "rollback discoverability after a real handoff remains unproven",
            "old-cleaner disablement remains unrecorded",
            "cleanup authority single-chain transfer stays pending",
            "external storage sign-off is still missing",
            "broad public `/api`, runtime/scheduler, storage/artifact, approval/review,",
            "Python retirement truth still pending",
        ),
        "keeps_phase_e_g_gap_nonclaims_explicit": _has_all(
            normalized,
            "The Phase E/G gap truth audit is **not** storage/artifact ownership handoff",
            "**not** broad public `/api` cutover",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Phase E/G gap truth audit")
    normalized = _normalize(section)
    return {
        "indexes_phase_e_g_gap_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_phase_e_g_gap_truth.py --artifacts-dir .omx/artifacts/phase-e-g-gap-truth-audit",
            "remaining-flow-ralplan-20260331.md",
            "audit_backend_rust_remaining_flow_plan_truth.py",
            "remaining_flow_plan_current_partial_progress",
            "remaining_flow_plan_truth_ready=true",
            "phase5_completion_truth_ready=true",
            "phase_e_g_current_partial_progress_ready=true",
            "remaining_flow_plan_current_partial_progress_ready=true",
            "phase_e_g_gap_closure_still_blocked=true",
            "broad_api_readiness_current_partial_progress_ready=true",
            "phase_f_broad_cutover_still_blocked=true",
            "leader_only_f3_cutover_still_blocked=true",
            "full_replacement_current_plan_partial_progress",
            "storage_artifact_partial_progress",
            "approval-first planning truth only",
            "bounded runtime/storage/route-family prep context only",
            "phase5-decommission-blockers-20260329.md",
            "route-owner-manifest-v0.md",
            "storage-migration-adr-template.md",
            "storage-mixed-old-new-artifact-drill-20260331.md",
            "route-owner-approval-packet-20260328.md",
            "rollback discoverability after a real handoff remains unproven",
            "Python retirement",
            "broad public `/api`",
            "job runtime/scheduler",
            "storage/artifact ownership",
            "approval/review",
        ),
        "keeps_phase_e_g_gap_stop_line_truthful": _has_all(
            section,
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove old-cleaner disablement proof completion",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }


def _summary_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def phase_e_g_gap_closure_summary_gates(
    phase_e_g_closure_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not phase_e_g_closure_summary:
        return {
            "phase_e_g_gap_closure_current_ready": False,
            "phase_e_gap_closure_ready": False,
            "phase_g_gap_closure_ready": False,
            "phase_e_g_dependency_chain_ready": False,
            "phase_e_g_nonclaims_preserved": False,
        }

    phase_e_ready = _summary_ref_ready(
        phase_e_g_closure_summary.get("phase_e_gap_closure")
    )
    phase_g_ready = _summary_ref_ready(
        phase_e_g_closure_summary.get("phase_g_gap_closure")
    )

    stop_line = phase_e_g_closure_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("phase_e_storage_handoff_ready") is True
        and stop_line.get("phase_e_cleanup_authority_ready") is True
        and stop_line.get("phase_e_rollback_discoverability_ready") is True
        and stop_line.get("external_storage_signoff_ready") is True
        and stop_line.get("phase_g_broad_api_cutover_ready") is True
        and stop_line.get("phase_g_runtime_scheduler_handoff_ready") is True
        and stop_line.get("phase_g_python_retirement_ready") is True
        and stop_line.get("approval_review_closure_ready") is True
    )

    non_claims = " ".join(phase_e_g_closure_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not bypass Phase 5 final readiness." in non_claims
        and "It does not erase rollback evidence requirements." in non_claims
    )
    current_ready = (
        phase_e_ready and phase_g_ready and dependency_ready and nonclaims_preserved
    )

    return {
        "phase_e_g_gap_closure_current_ready": current_ready,
        "phase_e_gap_closure_ready": phase_e_ready,
        "phase_g_gap_closure_ready": phase_g_ready,
        "phase_e_g_dependency_chain_ready": dependency_ready,
        "phase_e_g_nonclaims_preserved": nonclaims_preserved,
    }


def remaining_flow_plan_current_partial_progress_from_summary(
    remaining_flow_plan_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(remaining_flow_plan_summary, dict):
        return {
            "remaining_flow_plan_current_partial_progress_ready": False,
            "remaining_flow_plan_truth_ready": False,
            "full_replacement_current_plan_partial_progress_ready": False,
            "full_replacement_current_plan_truth_ready": False,
            "broad_api_readiness_current_partial_progress_ready": False,
            "broad_api_readiness_gate_truth_ready": False,
            "phase5_completion_truth_ready": False,
            "phase_e_g_current_partial_progress_ready": False,
            "phase_e_g_gap_truth_ready": False,
            "storage_artifact_partial_progress_ready": False,
            "storage_artifact_handoff_still_blocked": False,
            "broad_public_api_cutover_still_blocked": False,
            "python_retirement_still_blocked": False,
            "safe_current_lane_still_bounded_prep": False,
            "remaining_flow_plan_still_approval_first_only": False,
            "phase_e_g_gap_closure_still_blocked": False,
            "phase_f_broad_cutover_still_blocked": False,
            "leader_only_f3_cutover_still_blocked": False,
        }

    stop_line = remaining_flow_plan_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    progress = remaining_flow_plan_summary.get(
        "full_replacement_current_plan_partial_progress"
    )
    if not isinstance(progress, dict):
        progress = {}
    conclusion = remaining_flow_plan_summary.get("conclusion", "")
    if not isinstance(conclusion, str):
        conclusion = ""

    remaining_flow_truth_ready = (
        stop_line.get("remaining_flow_plan_truth_ready") is True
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
    phase5_completion_truth_ready = (
        progress.get("phase5_completion_truth_ready") is True
    )
    phase_e_g_current_partial_progress_ready = (
        progress.get("phase_e_g_current_partial_progress_ready") is True
    )
    phase_e_g_gap_truth_ready = progress.get("phase_e_g_gap_truth_ready") is True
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
    safe_current_lane = (
        progress.get("safe_current_lane_still_bounded_prep") is True
    )
    remaining_flow_plan_still_approval_first_only = (
        progress.get("remaining_flow_plan_still_approval_first_only") is True
        or (
            "approval-first planning truth only" in conclusion
            and "outside the current scope" in conclusion
        )
    )
    phase_e_g_gap_closure_still_blocked = (
        progress.get("phase_e_g_gap_closure_still_blocked") is True
    )
    phase_f_broad_cutover_still_blocked = (
        progress.get("phase_f_broad_cutover_still_blocked") is True
    )
    leader_only_f3_cutover_still_blocked = (
        progress.get("leader_only_f3_cutover_still_blocked") is True
    )
    approval_first_only = (
        "approval-first planning truth only" in conclusion
        and "outside the current scope" in conclusion
    )

    partial_progress_ready = (
        remaining_flow_truth_ready
        and current_plan_partial_ready
        and current_plan_truth_ready
        and broad_api_readiness_current_partial_progress_ready
        and broad_api_readiness_gate_truth_ready
        and phase5_completion_truth_ready
        and phase_e_g_current_partial_progress_ready
        and phase_e_g_gap_truth_ready
        and storage_partial_ready
        and storage_still_blocked
        and broad_api_still_blocked
        and python_retirement_still_blocked
        and safe_current_lane
        and remaining_flow_plan_still_approval_first_only
        and approval_first_only
        and phase_e_g_gap_closure_still_blocked
        and phase_f_broad_cutover_still_blocked
        and leader_only_f3_cutover_still_blocked
    )
    return {
        "remaining_flow_plan_current_partial_progress_ready": partial_progress_ready,
        "remaining_flow_plan_truth_ready": remaining_flow_truth_ready,
        "full_replacement_current_plan_partial_progress_ready": (
            current_plan_partial_ready
        ),
        "full_replacement_current_plan_truth_ready": current_plan_truth_ready,
        "broad_api_readiness_current_partial_progress_ready": (
            broad_api_readiness_current_partial_progress_ready
        ),
        "broad_api_readiness_gate_truth_ready": (
            broad_api_readiness_gate_truth_ready
        ),
        "phase5_completion_truth_ready": phase5_completion_truth_ready,
        "phase_e_g_current_partial_progress_ready": (
            phase_e_g_current_partial_progress_ready
        ),
        "phase_e_g_gap_truth_ready": phase_e_g_gap_truth_ready,
        "storage_artifact_partial_progress_ready": storage_partial_ready,
        "storage_artifact_handoff_still_blocked": storage_still_blocked,
        "broad_public_api_cutover_still_blocked": broad_api_still_blocked,
        "python_retirement_still_blocked": python_retirement_still_blocked,
        "safe_current_lane_still_bounded_prep": safe_current_lane,
        "remaining_flow_plan_still_approval_first_only": (
            remaining_flow_plan_still_approval_first_only
        ),
        "phase_e_g_gap_closure_still_blocked": (
            phase_e_g_gap_closure_still_blocked
        ),
        "phase_f_broad_cutover_still_blocked": (
            phase_f_broad_cutover_still_blocked
        ),
        "leader_only_f3_cutover_still_blocked": (
            leader_only_f3_cutover_still_blocked
        ),
    }


def build_summary(*, remaining_flow_ralplan: str, remaining_flow_prd: str, remaining_flow_test_spec: str, phase5_blockers: str, route_owner_manifest: str, storage_migration_adr: str, storage_mixed_drill: str, route_owner_packet: str, backend_rust_readme: str, verification_evidence: str, cleanup_missing_primitives_audit: str, cleanup_feasibility_audit: str, remaining_flow_plan_audit: str, phase5_blocker_audit: str, storage_artifact_blocker_audit: str, storage_approval_readiness_audit: str, route_owner_readiness_audit: str, remaining_flow_plan_partial_progress_summary: dict[str, Any] | None = None, phase_e_g_closure_summary: dict[str, Any] | None = None) -> dict[str, Any]:
    phase_e = audit_phase_e_gap_truth(
        remaining_flow_ralplan=remaining_flow_ralplan,
        phase5_blockers=phase5_blockers,
        route_owner_manifest=route_owner_manifest,
        storage_migration_adr=storage_migration_adr,
        storage_mixed_drill=storage_mixed_drill,
        route_owner_packet=route_owner_packet,
        cleanup_missing_primitives_audit=cleanup_missing_primitives_audit,
        cleanup_feasibility_audit=cleanup_feasibility_audit,
        storage_artifact_blocker_audit=storage_artifact_blocker_audit,
        storage_approval_readiness_audit=storage_approval_readiness_audit,
    )
    phase_g = audit_phase_g_gap_truth(
        remaining_flow_ralplan=remaining_flow_ralplan,
        remaining_flow_prd=remaining_flow_prd,
        remaining_flow_test_spec=remaining_flow_test_spec,
        phase5_blockers=phase5_blockers,
        route_owner_manifest=route_owner_manifest,
        route_owner_readiness_audit=route_owner_readiness_audit,
        remaining_flow_plan_audit=remaining_flow_plan_audit,
        phase5_blocker_audit=phase5_blocker_audit,
    )
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    remaining_flow_plan_current_partial_progress = (
        remaining_flow_plan_current_partial_progress_from_summary(
            remaining_flow_plan_partial_progress_summary
        )
    )
    phase_e_g_gap_closure_current = phase_e_g_gap_closure_summary_gates(
        phase_e_g_closure_summary
    )
    stop_line = {
        "phase_e_gap_ready": all(phase_e.values()),
        "phase_g_gap_ready": all(phase_g.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["phase_e_g_gap_truth_ready"] = all(stop_line.values())
    return {
        "files": {
            "remaining_flow_ralplan": display_path(
                resolve_repo_overlay(REMAINING_FLOW_RALPLAN)
            ),
            "remaining_flow_prd": display_path(resolve_repo_overlay(REMAINING_FLOW_PRD)),
            "remaining_flow_test_spec": display_path(
                resolve_repo_overlay(REMAINING_FLOW_TEST_SPEC)
            ),
            "phase5_blockers": display_path(repo_path(PHASE5_BLOCKERS)),
            "route_owner_manifest": display_path(repo_path(ROUTE_OWNER_MANIFEST)),
            "storage_migration_adr": display_path(repo_path(STORAGE_MIGRATION_ADR)),
            "storage_mixed_drill": display_path(repo_path(STORAGE_MIXED_DRILL)),
            "route_owner_packet": display_path(repo_path(ROUTE_OWNER_PACKET)),
            "backend_rust_readme": display_path(repo_path(BACKEND_RUST_README)),
            "verification_evidence": display_path(repo_path(VERIFICATION_EVIDENCE)),
            "cleanup_missing_primitives_audit": display_path(
                repo_path(CLEANUP_MISSING_PRIMITIVES_AUDIT)
            ),
            "cleanup_feasibility_audit": display_path(repo_path(CLEANUP_FEASIBILITY_AUDIT)),
            "remaining_flow_plan_audit": display_path(repo_path(REMAINING_FLOW_PLAN_AUDIT)),
            "phase5_blocker_audit": display_path(repo_path(PHASE5_BLOCKER_AUDIT)),
            "storage_artifact_blocker_audit": display_path(
                repo_path(STORAGE_ARTIFACT_BLOCKER_AUDIT)
            ),
            "storage_approval_readiness_audit": display_path(
                repo_path(STORAGE_APPROVAL_READINESS_AUDIT)
            ),
            "route_owner_readiness_audit": display_path(
                repo_path(ROUTE_OWNER_READINESS_AUDIT)
            ),
            "remaining_flow_plan_current_partial_progress_summary": display_path(
                repo_path(REMAINING_FLOW_PLAN_CURRENT_PARTIAL_PROGRESS_SUMMARY)
            ),
            "phase_e_g_closure_current_summary": display_path(
                repo_path(PHASE_E_G_CLOSURE_CURRENT_SUMMARY)
            ),
        },
        "checks": {
            "phase_e_gap": phase_e,
            "phase_g_gap": phase_g,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "remaining_flow_plan_current_partial_progress": (
                remaining_flow_plan_current_partial_progress
            ),
            "phase_e_g_gap_closure_current": phase_e_g_gap_closure_current,
        },
        "remaining_flow_plan_current_partial_progress": (
            remaining_flow_plan_current_partial_progress
        ),
        "phase_e_g_gap_closure_current": phase_e_g_gap_closure_current,
        "stop_line": stop_line,
        "phase_e_missing_gaps": [
            "python_storage_owner_still_active",
            "old_cleaner_disablement_proof_missing",
            "rollback_discoverability_after_real_handoff_unproven",
            "cleanup_authority_single_chain_not_transferred",
            "external_storage_signoff_pending",
        ],
        "phase_g_missing_gaps": [
            "broad_public_api_default_still_python",
            "auth_route_family_still_hybrid_not_retired",
            "job_runtime_and_scheduler_still_partly_python",
            "storage_artifact_owner_migration_incomplete",
            "approval_review_gates_still_open",
            "python_retirement_truth_not_ready",
        ],
        "conclusion": "Phase E/G gap truth is now explicit and executable across the remaining-flow plan, Phase 5 blocker matrix, storage ADR/drill, route-owner packet, README index, and verification map. The repo keeps both phases grounded as blocker-burn-down truth only: Phase E still lacks old-cleaner disablement, rollback discoverability after a real handoff, cleanup authority single-chain transfer, and external storage sign-off, while Phase G still lacks broad public `/api` cutover, full runtime/storage owner migration, approval closure, and Python retirement proof.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit whether Phase E / Phase G remaining gaps stay explicit and non-overclaiming across repo-facing artifacts.")
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()
    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        remaining_flow_ralplan=_read(resolve_repo_overlay(REMAINING_FLOW_RALPLAN)),
        remaining_flow_prd=_read(resolve_repo_overlay(REMAINING_FLOW_PRD)),
        remaining_flow_test_spec=_read(resolve_repo_overlay(REMAINING_FLOW_TEST_SPEC)),
        phase5_blockers=_read(repo_path(PHASE5_BLOCKERS)),
        route_owner_manifest=_read(repo_path(ROUTE_OWNER_MANIFEST)),
        storage_migration_adr=_read(repo_path(STORAGE_MIGRATION_ADR)),
        storage_mixed_drill=_read(repo_path(STORAGE_MIXED_DRILL)),
        route_owner_packet=_read(repo_path(ROUTE_OWNER_PACKET)),
        backend_rust_readme=_read(repo_path(BACKEND_RUST_README)),
        verification_evidence=_read(repo_path(VERIFICATION_EVIDENCE)),
        cleanup_missing_primitives_audit=_read(repo_path(CLEANUP_MISSING_PRIMITIVES_AUDIT)),
        cleanup_feasibility_audit=_read(repo_path(CLEANUP_FEASIBILITY_AUDIT)),
        remaining_flow_plan_audit=_read(repo_path(REMAINING_FLOW_PLAN_AUDIT)),
        phase5_blocker_audit=_read(repo_path(PHASE5_BLOCKER_AUDIT)),
        storage_artifact_blocker_audit=_read(repo_path(STORAGE_ARTIFACT_BLOCKER_AUDIT)),
        storage_approval_readiness_audit=_read(repo_path(STORAGE_APPROVAL_READINESS_AUDIT)),
        route_owner_readiness_audit=_read(repo_path(ROUTE_OWNER_READINESS_AUDIT)),
        remaining_flow_plan_partial_progress_summary=_read_json_if_exists(
            repo_path(REMAINING_FLOW_PLAN_CURRENT_PARTIAL_PROGRESS_SUMMARY)
        ),
        phase_e_g_closure_summary=_read_json_if_exists(
            repo_path(PHASE_E_G_CLOSURE_CURRENT_SUMMARY)
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(f"[phase-e-g-gap-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["phase_e_g_gap_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
