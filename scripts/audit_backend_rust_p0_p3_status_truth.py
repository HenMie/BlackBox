#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
ROUTE_OWNER_APPROVAL_PACKET = (
    REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
)
PUBLIC_AUTH_GATEWAY_VERIFICATION = (
    REPO_ROOT / "docs/backend-rust/public-auth-gateway-verification.md"
)
PUBLISHED_RELEASE_IMAGE_AUDIT = (
    REPO_ROOT / "docs/backend-rust/published-release-image-audit-20260401.md"
)
MEMORY_REBUILD_PHASE_C = (
    REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
)
ROUTE_OWNER_ARTIFACT_READINESS_AUDIT = (
    REPO_ROOT / "scripts" / "audit_backend_rust_route_owner_artifact_readiness_truth.py"
)
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
P0_P3_STATUS_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/p0-p3-status-current/summary.json"
)
PHASE5_BLOCKER_CURRENT_PARTIAL_PROGRESS_SUMMARY = (
    REPO_ROOT
    / ".omx/artifacts"
    / "phase5-blocker-after-python-retirement-blocker-fields-v3"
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
        REPO_ROOT / ".omx" / "artifacts" / f"backend-rust-p0-p3-status-truth-{now_utc_compact()}"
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


def audit_phase_a_packet(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_phase_a_as_approval_ready_not_signed_off": _has_all(
            normalized,
            "Status: approval-ready packet (external sign-off pending)",
            "This packet is **not** the approval itself.",
            "- [ ] route-owner / rollback-owner artifact approved",
            "- [ ] auth route-family Rust-owned/no-Python-rollback scope explicitly reviewed / approved",
            "- [ ] job semantics ADR approved",
            "- [ ] storage migration ADR approved",
            "- [ ] first live shadow sample set reviewed by approver",
        ),
        "keeps_external_approver_blocker_explicit": _has_all(
            normalized,
            "External approver (name not yet recorded in repo)",
            "Approval-ready; external verdict pending",
            "Until the sign-off fields above are filled with a real approver name, verdict, and date, this packet is only **approval-ready**. It must not be described as approved.",
        ),
    }


def audit_phase_b_auth(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_auth_as_rust_owned_no_python_rollback_not_python_retirement": _has_all(
            normalized,
            "This checklist verifies only the current Rust-owned auth route-family with no Python auth rollback target.",
            "The broad public `/api` default now reaches Rust through `DEFAULT_API_UPSTREAM`, but this checklist does **not** prove Python retirement or runtime/storage handoff beyond broad public `/api` default cutover.",
            "there is no Python auth rollback target mounted in the Python FastAPI app",
            "The Python auth router is no longer mounted.",
            "Rolling auth back by changing `AUTH_API_UPSTREAM` should leave the broader `DEFAULT_API_UPSTREAM` public `/api/` default unchanged.",
        ),
        "keeps_auth_as_repo_side_evidence_not_phase5_retirement": _has_all(
            normalized,
            "## Repo-backed truth-source audit",
            "audit_backend_rust_auth_hybrid_truth.py",
            "Rust-owned auth route-family and no Python auth rollback target",
        ),
    }


def audit_gate_b5_release_proof(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_gate_b5_as_release_shape_blocker_not_closed": _has_all(
            normalized,
            "Status: recorded Gate B.5 published release rollback proof audit",
            "published release tags and per-unit Docker manifests are both present for",
            "truthful split-runtime published baseline/rollback pair:",
            "Gate B.5 still does **not** have:",
        ),
        "keeps_nonclaims_explicit": _has_all(
            normalized,
            "This audit does **not** prove:",
            "a published-tag rollback drill across two distinct released versions",
            "broad public `/api` cutover readiness",
            "Python retirement",
        ),
    }


def audit_phase_c_vectors(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_phase_c_as_vectors_only_landed": _has_all(
            normalized,
            "Status: repo-backed vectors-only cutover record",
            "This artifact **does** claim Rust runtime ownership for the **vectors-only** memory rebuild lane.",
            "It does **not** claim full memory-domain migration, `table_fill` / `all` migration, broad public `/api/v1/memory` cutover, or Phase 5 Python retirement.",
            "- The `vectors` mode of `memory_rebuild_runtime` is now Rust-owned.",
        ),
        "keeps_remaining_stop_lines_explicit": _has_all(
            normalized,
            "The following remain explicitly outside this cutover:",
            "1. `table_fill` runtime ownership",
            "2. `all` runtime ownership",
            "3. broad public `/api/v1/memory` route ownership",
            "6. Phase 5 Python retirement",
        ),
    }


def audit_route_owner_readiness_audit(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_route_owner_readiness_as_pending_only": _has_all(
            normalized,
            "route-owner-approval-packet-20260328.md",
            "approval-ready with external verdict pending only",
            "same-stack repaired cleanup live boot/repair operational context",
            "pending storage sign-off row",
            "approved sign-off, broad public cutover, storage/artifact handoff, Phase 5 decommission,",
            "and Python retirement remain outside the current scope.",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_repo_side_p0_p3_blocker_truth_explicit": _has_all(
            normalized,
            "| Broad public `/api` route ownership now defaults to Rust |",
            "| Auth route-family Python rollback dependency is retired |",
            "| Candidate-write routing is still narrow and hybrid |",
            "| Runtime/scheduler ownership is source-bound Rust default |",
            "| Storage / artifact ownership still remains Python |",
            "| Broader expansion beyond the reviewed narrow lanes is still unapproved |",
            "Python retirement is still blocked by active Python ownership in storage/artifact surfaces plus production-path grep, rollback, migration-history, and Rust-only production verification gates.",
        ),
        "keeps_storage_artifact_blocker_decomposed": _has_all(
            normalized,
            "The storage/artifact blocker now points back to executable compatibility,",
            "cleanup-authority, media/image, export/restore, and approval-readiness audits",
            "instead of a single prose-only handoff summary.",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_p0_p3_status_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_p0_p3_status_truth.py`",
            "`phase5-decommission-blockers-20260329.md`",
            "approval-ready / approver-pending",
            "Rust-owned auth route-family with no Python auth rollback target",
            "published auth-lane rollback proof closed",
            "Phase C read/control-plane internalization landed",
            "broad public `/api` ingress Rust-default only",
            "runtime/scheduler source-bound ready",
            "`audit_backend_rust_route_owner_artifact_readiness_truth.py`",
            "the repaired storage context still nested under the pending route-owner / storage sign-off row rather than approved-state narration,",
            "the Phase 5 storage/artifact blocker still grounded beneath the executable storage/artifact blocker decomposition rather than broad cutover, implied handoff readiness, or Python-retirement progress.",
            "`phase5_blocker_current_partial_progress`",
            "`phase5_blocker_truth_ready=true`",
            "`python_retirement_blocker_truth_ready=true`",
            "`phase5_completion_truth_ready=true`",
            "`phase_e_g_current_partial_progress_ready=true`",
            "`remaining_flow_plan_current_partial_progress_ready=true`",
            "`full_replacement_current_plan_partial_progress_ready=true`",
            "`full_replacement_current_plan_truth_ready=true`",
            "`broad_api_readiness_current_partial_progress_ready=true`",
            "`broad_api_readiness_gate_truth_ready=true`",
            "`phase_f_broad_cutover_still_blocked=true`",
            "`leader_only_f3_cutover_still_blocked=true`",
            "`phase_e_g_gap_closure_still_blocked=true`",
            "approval-first planning truth only",
            "bounded runtime/storage/route-family prep context only",
        ),
        "indexes_tmp_drill_entrypoint_as_setup_only": _has_all(
            execution_addendum,
            "`prepare_backend_rust_tmp_drill_stack.py` now materializes",
            "compose-safe env output, bind-mount override, and the exact "
            "`docker compose` start command",
            "That tmp drill helper remains repo-side tmp drill env/override "
            "entrypoint only for repo-local recovery setup attempts, not "
            "same-stack recovery, not cleanup-handoff proof, not "
            "storage/artifact handoff, not Phase 5 decommission, and not "
            "Python retirement.",
        ),
        "keeps_nonclaims_explicit": _has_all(
            normalized,
            "The P0-P3 repo-side status truth audit is **not** completed "
            "Phase A external sign-off, **not** completed Phase B auth "
            "retirement, **not** Gate B.5 published-tag rollback closure, "
            "**not** broad public `/api` completion beyond ingress default, "
            "**not** storage/artifact ownership handoff, **not** Phase 5 decommission, and **not** "
            "Python retirement.",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## P0-P3 repo-side status truth audit")
    normalized = _normalize(section)
    return {
        "indexes_truth_audit_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_p0_p3_status_truth.py --artifacts-dir .omx/artifacts/p0-p3-status-truth-audit",
            "route-owner-approval-packet-20260328.md",
            "public-auth-gateway-verification.md",
            "published-release-image-audit-20260401.md",
            "memory-rebuild-runtime-phase-c-blockers-20260331.md",
            "phase5-decommission-blockers-20260329.md",
            "audit_backend_rust_route_owner_artifact_readiness_truth.py",
            "keep the current P0-P3 repo-side status grounded beneath the executable storage/artifact blocker decomposition",
            "repaired storage context stays confined to the still-pending route-owner / storage sign-off row",
            "broad public `/api` status is ingress-default only",
            "prepare_backend_rust_tmp_drill_stack.py",
            "phase5_blocker_current_partial_progress",
            "phase5_blocker_truth_ready=true",
            "python_retirement_blocker_truth_ready=true",
            "phase5_completion_truth_ready=true",
            "phase_e_g_current_partial_progress_ready=true",
            "remaining_flow_plan_current_partial_progress_ready=true",
            "full_replacement_current_plan_partial_progress_ready=true",
            "full_replacement_current_plan_truth_ready=true",
            "broad_api_readiness_current_partial_progress_ready=true",
            "broad_api_readiness_gate_truth_ready=true",
            "phase_f_broad_cutover_still_blocked=true",
            "leader_only_f3_cutover_still_blocked=true",
            "phase_e_g_gap_closure_still_blocked=true",
            "approval-first planning truth only",
            "bounded runtime/storage/route-family prep context only",
        ),
        "indexes_tmp_drill_entrypoint_as_setup_only": _has_all(
            normalized,
            "prepare_backend_rust_tmp_drill_stack.py",
            "repo-side tmp drill entrypoint materialization",
            "recovery setup reproducibility",
            "does **not** prove same-stack postgres/bootstrap recovery",
            "does **not** prove same-stack API recovery",
        ),
        "keeps_stop_line_truthful": _has_all(
            section,
            "does **not** prove completed Phase A external sign-off",
            "does **not** prove completed Phase B auth retirement",
            "does **not** prove Gate B.5 published-tag rollback closure",
            "does **not** prove broad public `/api` completion beyond ingress default",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Phase 5 decommission",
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


def p0_p3_status_current_gates(
    status_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not status_summary:
        return {
            "p0_p3_current_evidence_ready": False,
            "phase_a_status_evidence_ready": False,
            "phase_b_auth_hybrid_evidence_ready": False,
            "gate_b5_release_evidence_ready": False,
            "phase_c_status_evidence_ready": False,
            "phase5_blocker_evidence_ready": False,
            "p0_p3_dependency_chain_ready": False,
            "p0_p3_nonclaims_preserved": False,
        }

    phase_a_ready = _evidence_ref_ready(
        status_summary.get("phase_a_status_evidence")
    )
    phase_b_ready = _evidence_ref_ready(
        status_summary.get("phase_b_auth_hybrid_evidence")
    )
    gate_b5_ready = _evidence_ref_ready(
        status_summary.get("gate_b5_release_evidence")
    )
    phase_c_ready = _evidence_ref_ready(
        status_summary.get("phase_c_status_evidence")
    )
    phase5_ready = _evidence_ref_ready(
        status_summary.get("phase5_blocker_evidence")
    )

    stop_line = status_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("p0_p3_status_truth_ready") is True
        and stop_line.get("phase5_blocker_truth_ready") is True
        and stop_line.get("phase5_completion_truth_ready") is True
        and stop_line.get("broad_public_api_completion_beyond_ingress_ready") is False
        and stop_line.get("python_retirement_ready") is False
    )

    non_claims = " ".join(status_summary.get("non_claims", []))
    nonclaims_preserved = (
        "not completed Phase A external sign-off" in non_claims
        and "not completed Phase B auth retirement" in non_claims
        and "not Gate B.5 published-tag rollback closure" in non_claims
        and "not broad public `/api` completion beyond ingress default" in non_claims
        and "not storage/artifact ownership handoff" in non_claims
        and "not Phase 5 decommission" in non_claims
        and "not Python retirement" in non_claims
    )
    current_ready = (
        phase_a_ready
        and phase_b_ready
        and gate_b5_ready
        and phase_c_ready
        and phase5_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "p0_p3_current_evidence_ready": current_ready,
        "phase_a_status_evidence_ready": phase_a_ready,
        "phase_b_auth_hybrid_evidence_ready": phase_b_ready,
        "gate_b5_release_evidence_ready": gate_b5_ready,
        "phase_c_status_evidence_ready": phase_c_ready,
        "phase5_blocker_evidence_ready": phase5_ready,
        "p0_p3_dependency_chain_ready": dependency_ready,
        "p0_p3_nonclaims_preserved": nonclaims_preserved,
    }


def phase5_blocker_current_partial_progress_from_summary(
    phase5_blocker_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(phase5_blocker_summary, dict):
        return {
            "phase5_blocker_current_partial_progress_ready": False,
            "phase5_blocker_truth_ready": False,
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

    stop_line = phase5_blocker_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    progress = phase5_blocker_summary.get("python_retirement_current_partial_progress")
    if not isinstance(progress, dict):
        progress = {}

    phase5_blocker_truth_ready = stop_line.get("phase5_blocker_truth_ready") is True
    python_retirement_current_partial_progress_ready = (
        progress.get("python_retirement_current_partial_progress_ready") is True
    )
    python_retirement_blocker_truth_ready = (
        progress.get("python_retirement_blocker_truth_ready") is True
    )
    phase5_current_partial_progress_ready = (
        progress.get("phase5_current_partial_progress_ready") is True
    )
    phase5_completion_truth_ready = (
        progress.get("phase5_completion_truth_ready") is True
    )
    phase5_completion_still_blocked = (
        progress.get("phase5_completion_still_blocked") is True
    )
    phase_e_g_current_partial_progress_ready = (
        progress.get("phase_e_g_current_partial_progress_ready") is True
    )
    phase_e_g_gap_truth_ready = progress.get("phase_e_g_gap_truth_ready") is True
    remaining_flow_plan_current_partial_progress_ready = (
        progress.get("remaining_flow_plan_current_partial_progress_ready") is True
    )
    remaining_flow_plan_truth_ready = (
        progress.get("remaining_flow_plan_truth_ready") is True
    )
    full_replacement_current_plan_partial_progress_ready = (
        progress.get("full_replacement_current_plan_partial_progress_ready") is True
    )
    full_replacement_current_plan_truth_ready = (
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
    storage_artifact_partial_progress_ready = (
        progress.get("storage_artifact_partial_progress_ready") is True
    )
    storage_artifact_handoff_still_blocked = (
        progress.get("storage_artifact_handoff_still_blocked") is True
    )
    broad_public_api_cutover_still_blocked = (
        progress.get("broad_public_api_cutover_still_blocked") is True
    )
    python_retirement_still_blocked = (
        progress.get("python_retirement_still_blocked") is True
    )
    safe_current_lane_still_bounded_prep = (
        progress.get("safe_current_lane_still_bounded_prep") is True
    )
    remaining_flow_plan_still_approval_first_only = (
        progress.get("remaining_flow_plan_still_approval_first_only") is True
    )
    phase_e_g_gap_closure_still_blocked = (
        progress.get("phase_e_g_gap_closure_still_blocked") is True
    )

    partial_progress_ready = (
        phase5_blocker_truth_ready
        and python_retirement_current_partial_progress_ready
        and python_retirement_blocker_truth_ready
        and phase5_current_partial_progress_ready
        and phase5_completion_truth_ready
        and phase5_completion_still_blocked
        and phase_e_g_current_partial_progress_ready
        and phase_e_g_gap_truth_ready
        and remaining_flow_plan_current_partial_progress_ready
        and remaining_flow_plan_truth_ready
        and full_replacement_current_plan_partial_progress_ready
        and full_replacement_current_plan_truth_ready
        and broad_api_readiness_current_partial_progress_ready
        and broad_api_readiness_gate_truth_ready
        and phase_f_broad_cutover_still_blocked
        and leader_only_f3_cutover_still_blocked
        and storage_artifact_partial_progress_ready
        and storage_artifact_handoff_still_blocked
        and broad_public_api_cutover_still_blocked
        and python_retirement_still_blocked
        and safe_current_lane_still_bounded_prep
        and remaining_flow_plan_still_approval_first_only
        and phase_e_g_gap_closure_still_blocked
    )
    return {
        "phase5_blocker_current_partial_progress_ready": partial_progress_ready,
        "phase5_blocker_truth_ready": phase5_blocker_truth_ready,
        "python_retirement_current_partial_progress_ready": (
            python_retirement_current_partial_progress_ready
        ),
        "python_retirement_blocker_truth_ready": (
            python_retirement_blocker_truth_ready
        ),
        "phase5_current_partial_progress_ready": phase5_current_partial_progress_ready,
        "phase5_completion_truth_ready": phase5_completion_truth_ready,
        "phase5_completion_still_blocked": phase5_completion_still_blocked,
        "phase_e_g_current_partial_progress_ready": (
            phase_e_g_current_partial_progress_ready
        ),
        "phase_e_g_gap_truth_ready": phase_e_g_gap_truth_ready,
        "remaining_flow_plan_current_partial_progress_ready": (
            remaining_flow_plan_current_partial_progress_ready
        ),
        "remaining_flow_plan_truth_ready": remaining_flow_plan_truth_ready,
        "full_replacement_current_plan_partial_progress_ready": (
            full_replacement_current_plan_partial_progress_ready
        ),
        "full_replacement_current_plan_truth_ready": (
            full_replacement_current_plan_truth_ready
        ),
        "broad_api_readiness_current_partial_progress_ready": (
            broad_api_readiness_current_partial_progress_ready
        ),
        "broad_api_readiness_gate_truth_ready": broad_api_readiness_gate_truth_ready,
        "phase_f_broad_cutover_still_blocked": phase_f_broad_cutover_still_blocked,
        "leader_only_f3_cutover_still_blocked": leader_only_f3_cutover_still_blocked,
        "storage_artifact_partial_progress_ready": (
            storage_artifact_partial_progress_ready
        ),
        "storage_artifact_handoff_still_blocked": (
            storage_artifact_handoff_still_blocked
        ),
        "broad_public_api_cutover_still_blocked": (
            broad_public_api_cutover_still_blocked
        ),
        "python_retirement_still_blocked": python_retirement_still_blocked,
        "safe_current_lane_still_bounded_prep": safe_current_lane_still_bounded_prep,
        "remaining_flow_plan_still_approval_first_only": (
            remaining_flow_plan_still_approval_first_only
        ),
        "phase_e_g_gap_closure_still_blocked": (
            phase_e_g_gap_closure_still_blocked
        ),
    }


def build_summary(
    *,
    route_owner_approval_packet: str,
    public_auth_gateway_verification: str,
    published_release_image_audit: str,
    memory_rebuild_phase_c: str,
    route_owner_artifact_readiness_audit: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
    status_summary: dict[str, Any] | None = None,
    phase5_blocker_partial_progress_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    phase_a = audit_phase_a_packet(route_owner_approval_packet)
    phase_b = audit_phase_b_auth(public_auth_gateway_verification)
    gate_b5 = audit_gate_b5_release_proof(published_release_image_audit)
    phase_c = audit_phase_c_vectors(memory_rebuild_phase_c)
    route_owner_readiness = audit_route_owner_readiness_audit(
        route_owner_artifact_readiness_audit
    )
    phase5 = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    p0_p3_current = p0_p3_status_current_gates(status_summary)
    phase5_blocker_current_partial_progress = (
        phase5_blocker_current_partial_progress_from_summary(
            phase5_blocker_partial_progress_summary
        )
    )

    stop_line = {
        "phase_a_ready": all(phase_a.values()),
        "phase_b_ready": all(phase_b.values()),
        "gate_b5_ready": all(gate_b5.values()),
        "phase_c_ready": all(phase_c.values()),
        "route_owner_readiness_audit_ready": all(route_owner_readiness.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["p0_p3_status_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name for name, ok in stop_line.items() if name != "p0_p3_status_truth_ready" and not ok
    ]
    if stop_line["p0_p3_status_truth_ready"]:
        conclusion = (
            "P0-P3 repo-side status truth is now explicit and executable: Phase A stays approval-ready with external sign-off pending, Phase B records Rust-owned auth with no mounted Python auth rollback target while auth retirement is still not Python retirement, Gate B.5 published auth-lane rollback proof is closed via the truthful `v0.2.9` → `v0.2.11` release pair plus recorded trio rollback artifact, Phase C read/control-plane internalization is landed, broad public `/api` ingress now defaults to Rust as ingress-only truth, runtime/scheduler ownership is source-bound ready for the runtime lane, and the Phase 5 storage/artifact blocker remains decomposed into executable blocker truth rather than implied handoff readiness. Storage/artifact ownership handoff, approval/review closure, Rust-only production verification, broad `/api` completion beyond ingress default, and Python retirement remain outside the current scope."
        )
    else:
        conclusion = (
            "P0-P3 repo-side status truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "route_owner_approval_packet": display_path(ROUTE_OWNER_APPROVAL_PACKET),
            "public_auth_gateway_verification": display_path(PUBLIC_AUTH_GATEWAY_VERIFICATION),
            "published_release_image_audit": display_path(PUBLISHED_RELEASE_IMAGE_AUDIT),
            "memory_rebuild_phase_c": display_path(MEMORY_REBUILD_PHASE_C),
            "route_owner_artifact_readiness_audit": display_path(
                ROUTE_OWNER_ARTIFACT_READINESS_AUDIT
            ),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "p0_p3_status_current_summary": display_path(
                P0_P3_STATUS_CURRENT_SUMMARY
            ),
            "phase5_blocker_current_partial_progress_summary": display_path(
                PHASE5_BLOCKER_CURRENT_PARTIAL_PROGRESS_SUMMARY
            ),
        },
        "phase_a": phase_a,
        "phase_b": phase_b,
        "gate_b5": gate_b5,
        "phase_c": phase_c,
        "route_owner_readiness_audit": route_owner_readiness,
        "phase5_blockers": phase5,
        "readme": readme,
        "verification_evidence": verification,
        "p0_p3_status_current": p0_p3_current,
        "phase5_blocker_current_partial_progress": (
            phase5_blocker_current_partial_progress
        ),
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit whether P0-P3 repo-side status stays truthful without overclaiming closure."
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        route_owner_approval_packet=_read(ROUTE_OWNER_APPROVAL_PACKET),
        public_auth_gateway_verification=_read(PUBLIC_AUTH_GATEWAY_VERIFICATION),
        published_release_image_audit=_read(PUBLISHED_RELEASE_IMAGE_AUDIT),
        memory_rebuild_phase_c=_read(MEMORY_REBUILD_PHASE_C),
        route_owner_artifact_readiness_audit=_read(
            ROUTE_OWNER_ARTIFACT_READINESS_AUDIT
        ),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        status_summary=_read_json_if_exists(P0_P3_STATUS_CURRENT_SUMMARY),
        phase5_blocker_partial_progress_summary=_read_json_if_exists(
            PHASE5_BLOCKER_CURRENT_PARTIAL_PROGRESS_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[p0-p3-status-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["p0_p3_status_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
