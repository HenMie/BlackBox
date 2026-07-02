from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_phase_e_g_gap_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_phase_e_g_gap_truth",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _read_repo_overlay(path: Path) -> str:
    candidate = REPO_ROOT / path
    if candidate.exists():
        return candidate.read_text()
    for parent in REPO_ROOT.parents:
        fallback = parent / path
        if fallback.exists():
            return fallback.read_text()
    return candidate.read_text()


def _payload(**overrides):
    payload = {
        "remaining_flow_ralplan": _read_repo_overlay(
            Path(
                "docs/backend-rust/remaining-flow-ralplan-20260331.md"
            )
        ),
        "remaining_flow_prd": _read_repo_overlay(
            Path(
                "docs/backend-rust/remaining-flow-prd-execution.md"
            )
        ),
        "remaining_flow_test_spec": _read_repo_overlay(
            Path(
                "docs/backend-rust/remaining-flow-test-spec-execution.md"
            )
        ),
        "phase5_blockers": (
            REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
        ).read_text(),
        "route_owner_manifest": (
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        "storage_migration_adr": (
            REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
        ).read_text(),
        "storage_mixed_drill": (
            REPO_ROOT
            / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
        ).read_text(),
        "route_owner_packet": (
            REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "cleanup_missing_primitives_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_cleanup_handoff_missing_primitives.py"
        ).read_text(),
        "cleanup_feasibility_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_cleanup_handoff_feasibility_truth.py"
        ).read_text(),
        "remaining_flow_plan_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_remaining_flow_plan_truth.py"
        ).read_text(),
        "phase5_blocker_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_phase5_blocker_truth.py"
        ).read_text(),
        "storage_artifact_blocker_audit": (
            REPO_ROOT / "scripts/audit_backend_rust_storage_artifact_blocker_truth.py"
        ).read_text(),
        "storage_approval_readiness_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_storage_approval_readiness_truth.py"
        ).read_text(),
        "route_owner_readiness_audit": (
            REPO_ROOT
            / "scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py"
        ).read_text(),
    }
    payload.update(overrides)
    return payload


def _summary(module, **overrides):
    payload = _payload(**overrides)
    return module.build_summary(**payload)


def test_repo_phase_e_g_gap_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)
    assert summary["stop_line"] == {
        "phase_e_gap_ready": True,
        "phase_g_gap_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "phase_e_g_gap_truth_ready": True,
    }
    assert summary["phase_e_missing_gaps"][0] == "python_storage_owner_still_active"
    assert summary["phase_g_missing_gaps"][-1] == "python_retirement_truth_not_ready"
    assert "phase e/g gap truth is now explicit and executable" in summary["conclusion"].lower()
    assert summary["phase_e_g_gap_closure_current"] == {
        "phase_e_g_gap_closure_current_ready": False,
        "phase_e_gap_closure_ready": False,
        "phase_g_gap_closure_ready": False,
        "phase_e_g_dependency_chain_ready": False,
        "phase_e_g_nonclaims_preserved": False,
    }
    assert summary["remaining_flow_plan_current_partial_progress"] == {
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


def test_remaining_flow_partial_progress_artifact_tracks_blocker_fields():
    module = _load_module()

    assert str(module.REMAINING_FLOW_PLAN_CURRENT_PARTIAL_PROGRESS_SUMMARY) == (
        ".omx/artifacts/"
        "remaining-flow-after-full-replacement-blocker-fields-v3/summary.json"
    )


def _remaining_flow_plan_partial_progress_summary() -> dict:
    return {
        "full_replacement_current_plan_partial_progress": {
            "full_replacement_current_plan_partial_progress_ready": True,
            "full_replacement_current_plan_truth_ready": True,
            "broad_api_readiness_current_partial_progress_ready": True,
            "broad_api_readiness_gate_truth_ready": True,
            "phase5_completion_truth_ready": True,
            "phase_e_g_current_partial_progress_ready": True,
            "phase_e_g_gap_truth_ready": True,
            "remaining_flow_plan_current_partial_progress_ready": True,
            "remaining_flow_plan_truth_ready": True,
            "storage_artifact_partial_progress_ready": True,
            "storage_artifact_handoff_still_blocked": True,
            "broad_public_api_cutover_still_blocked": True,
            "python_retirement_still_blocked": True,
            "safe_current_lane_still_bounded_prep": True,
            "remaining_flow_plan_still_approval_first_only": True,
            "phase_e_g_gap_closure_still_blocked": True,
            "phase_f_broad_cutover_still_blocked": True,
            "leader_only_f3_cutover_still_blocked": True,
        },
        "stop_line": {
            "remaining_flow_plan_truth_ready": True,
        },
        "conclusion": (
            "Remaining-flow plan truth is now explicit and executable across "
            "the ralplan, PRD, test spec, README index, and verification map. "
            "The repo keeps this lane grounded as approval-first planning truth "
            "only; completed Phase A/B gates, Gate B.5 closure, broad public "
            "route transfer, storage/artifact handoff, and Python retirement "
            "remain outside the current scope."
        ),
    }


def _phase_e_g_closure_summary(
    *,
    phase_e_gap_closure: dict | None = None,
    phase_g_gap_closure: dict | None = None,
    stop_line: dict | None = None,
    non_claims: list[str] | None = None,
):
    return {
        "phase_e_gap_closure": phase_e_gap_closure
        or {
            "ready": True,
            "evidence_ref": "phase-e-g/phase-e-gap-closure.json",
        },
        "phase_g_gap_closure": phase_g_gap_closure
        or {
            "ready": True,
            "evidence_ref": "phase-e-g/phase-g-gap-closure.json",
        },
        "stop_line": stop_line
        or {
            "phase_e_storage_handoff_ready": True,
            "phase_e_cleanup_authority_ready": True,
            "phase_e_rollback_discoverability_ready": True,
            "external_storage_signoff_ready": True,
            "phase_g_broad_api_cutover_ready": True,
            "phase_g_runtime_scheduler_handoff_ready": True,
            "phase_g_python_retirement_ready": True,
            "approval_review_closure_ready": True,
        },
        "non_claims": non_claims
        or [
            "It does not bypass Phase 5 final readiness.",
            "It does not erase rollback evidence requirements.",
        ],
    }


def test_phase_e_g_closure_summary_can_satisfy_future_closure_only():
    module = _load_module()
    summary = _summary(
        module,
        phase_e_g_closure_summary=_phase_e_g_closure_summary(),
    )

    assert summary["phase_e_g_gap_closure_current"] == {
        "phase_e_g_gap_closure_current_ready": True,
        "phase_e_gap_closure_ready": True,
        "phase_g_gap_closure_ready": True,
        "phase_e_g_dependency_chain_ready": True,
        "phase_e_g_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["phase_e_g_gap_truth_ready"] is True
    assert summary["phase_e_missing_gaps"][0] == "python_storage_owner_still_active"
    assert summary["phase_g_missing_gaps"][-1] == "python_retirement_truth_not_ready"


def test_remaining_flow_plan_partial_progress_is_phase_e_g_context_only():
    module = _load_module()
    ralplan = _read_repo_overlay(
        Path("docs/backend-rust/remaining-flow-ralplan-20260331.md")
    )
    summary = _summary(
        module,
        remaining_flow_ralplan=ralplan.replace(
            "移除 Python backend、TaskIQ runtime、bridge envs、hybrid docs、fallback paths",
            "decommission later",
            1,
        ),
        remaining_flow_plan_partial_progress_summary=(
            _remaining_flow_plan_partial_progress_summary()
        ),
    )

    assert summary["remaining_flow_plan_current_partial_progress"] == {
        "remaining_flow_plan_current_partial_progress_ready": True,
        "remaining_flow_plan_truth_ready": True,
        "full_replacement_current_plan_partial_progress_ready": True,
        "full_replacement_current_plan_truth_ready": True,
        "broad_api_readiness_current_partial_progress_ready": True,
        "broad_api_readiness_gate_truth_ready": True,
        "phase5_completion_truth_ready": True,
        "phase_e_g_current_partial_progress_ready": True,
        "phase_e_g_gap_truth_ready": True,
        "storage_artifact_partial_progress_ready": True,
        "storage_artifact_handoff_still_blocked": True,
        "broad_public_api_cutover_still_blocked": True,
        "python_retirement_still_blocked": True,
        "safe_current_lane_still_bounded_prep": True,
        "remaining_flow_plan_still_approval_first_only": True,
        "phase_e_g_gap_closure_still_blocked": True,
        "phase_f_broad_cutover_still_blocked": True,
        "leader_only_f3_cutover_still_blocked": True,
    }
    assert summary["stop_line"]["phase_g_gap_ready"] is False
    assert summary["stop_line"]["phase_e_g_gap_truth_ready"] is False


def test_remaining_flow_plan_partial_progress_rejects_storage_handoff_overclaim():
    module = _load_module()
    current_summary = _remaining_flow_plan_partial_progress_summary()
    current_summary["full_replacement_current_plan_partial_progress"][
        "storage_artifact_handoff_still_blocked"
    ] = False
    summary = _summary(
        module,
        remaining_flow_plan_partial_progress_summary=current_summary,
    )

    assert summary["remaining_flow_plan_current_partial_progress"][
        "storage_artifact_handoff_still_blocked"
    ] is False
    assert summary["remaining_flow_plan_current_partial_progress"][
        "remaining_flow_plan_current_partial_progress_ready"
    ] is False


def test_remaining_flow_plan_partial_progress_rejects_f3_overclaim():
    module = _load_module()
    current_summary = _remaining_flow_plan_partial_progress_summary()
    current_summary["full_replacement_current_plan_partial_progress"][
        "phase_f_broad_cutover_still_blocked"
    ] = False
    summary = _summary(
        module,
        remaining_flow_plan_partial_progress_summary=current_summary,
    )

    assert summary["remaining_flow_plan_current_partial_progress"][
        "phase_f_broad_cutover_still_blocked"
    ] is False
    assert summary["remaining_flow_plan_current_partial_progress"][
        "remaining_flow_plan_current_partial_progress_ready"
    ] is False


def test_phase_e_g_closure_summary_rejects_missing_phase_e_evidence():
    module = _load_module()
    summary = _summary(
        module,
        phase_e_g_closure_summary=_phase_e_g_closure_summary(
            phase_e_gap_closure={"ready": True, "evidence_ref": ""}
        ),
    )

    assert summary["phase_e_g_gap_closure_current"][
        "phase_e_gap_closure_ready"
    ] is False
    assert summary["phase_e_g_gap_closure_current"][
        "phase_e_g_gap_closure_current_ready"
    ] is False
    assert summary["stop_line"]["phase_e_g_gap_truth_ready"] is True


def test_phase_e_g_closure_summary_rejects_missing_runtime_dependency():
    module = _load_module()
    summary = _summary(
        module,
        phase_e_g_closure_summary=_phase_e_g_closure_summary(
            stop_line={
                "phase_e_storage_handoff_ready": True,
                "phase_e_cleanup_authority_ready": True,
                "phase_e_rollback_discoverability_ready": True,
                "external_storage_signoff_ready": True,
                "phase_g_broad_api_cutover_ready": True,
                "phase_g_runtime_scheduler_handoff_ready": False,
                "phase_g_python_retirement_ready": True,
                "approval_review_closure_ready": True,
            },
        ),
    )

    assert summary["phase_e_g_gap_closure_current"][
        "phase_e_g_dependency_chain_ready"
    ] is False
    assert summary["phase_e_g_gap_closure_current"][
        "phase_e_g_gap_closure_current_ready"
    ] is False
    assert summary["stop_line"]["phase_e_g_gap_truth_ready"] is True


def test_phase_e_g_closure_summary_rejects_phase5_bypass_overclaim():
    module = _load_module()
    summary = _summary(
        module,
        phase_e_g_closure_summary=_phase_e_g_closure_summary(
            non_claims=["Phase E/G closure bypasses Phase 5 final readiness."]
        ),
    )

    assert summary["phase_e_g_gap_closure_current"][
        "phase_e_g_nonclaims_preserved"
    ] is False
    assert summary["phase_e_g_gap_closure_current"][
        "phase_e_g_gap_closure_current_ready"
    ] is False
    assert summary["stop_line"]["phase_e_g_gap_truth_ready"] is True


def test_verification_missing_tracked_remaining_flow_ralplan_reference_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    section_start = verification.index("## Phase E/G gap truth audit")
    section_end = verification.index("## Phase 5 completion readiness truth audit")
    section = verification[section_start:section_end]
    summary = _summary(
        module,
        verification_evidence=(
            verification[:section_start]
            + section.replace(
                "`remaining-flow-ralplan-20260331.md`",
                "`removed-remaining-flow-ralplan.md`",
                1,
            )
            + verification[section_end:]
        ),
    )
    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["phase_e_g_gap_truth_ready"] is False


def test_phase_e_missing_old_cleaner_disablement_phrase_fails_audit():
    module = _load_module()
    adr = (REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md").read_text()
    target = (
        "keep cleanup authority excluded from any current sign-off until old-cleaner\n"
        "  disablement and rollback discoverability proof are both recorded"
    )
    summary = _summary(
        module,
        storage_migration_adr=adr.replace(
            target,
            "keep cleanup authority excluded until later cleanup evidence arrives",
            1,
        ),
    )
    assert summary["stop_line"]["phase_e_gap_ready"] is False
    assert summary["stop_line"]["phase_e_g_gap_truth_ready"] is False


def test_phase_e_missing_real_handoff_rollback_discoverability_phrase_fails_audit():
    module = _load_module()
    drill = (
        REPO_ROOT
        / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
    ).read_text()
    summary = _summary(
        module,
        storage_mixed_drill=drill.replace(
            "Cleanup ownership remains\nPython-only",
            "Cleanup ownership now appears shared",
            1,
        ),
    )
    assert summary["stop_line"]["phase_e_gap_ready"] is False
    assert summary["stop_line"]["phase_e_g_gap_truth_ready"] is False


def test_phase_g_missing_python_retirement_blocker_phrase_fails_audit():
    module = _load_module()
    blockers = (
        REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
    ).read_text()
    summary = _summary(
        module,
        phase5_blockers=blockers.replace(
            "Python retirement is still blocked by active Python ownership in storage/artifact surfaces plus production-path grep, rollback, migration-history, and Rust-only production verification gates.",
            "Python retirement status is tracked elsewhere",
            1,
        ),
    )
    assert summary["stop_line"]["phase_g_gap_ready"] is False
    assert summary["stop_line"]["phase_e_g_gap_truth_ready"] is False


def test_phase_g_missing_route_owner_pending_nonclaim_fails_audit():
    module = _load_module()
    route_owner = (
        REPO_ROOT / "scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py"
    ).read_text()
    summary = _summary(
        module,
        route_owner_readiness_audit=route_owner.replace(
            "approved sign-off, broad ",
            "later route-owner state, broad ",
            1,
        ),
    )
    assert summary["stop_line"]["phase_g_gap_ready"] is False
    assert summary["stop_line"]["phase_e_g_gap_truth_ready"] is False


def test_phase_e_missing_batch_b_storage_blocker_phrase_fails_audit():
    module = _load_module()
    storage_blocker = (
        REPO_ROOT / "scripts/audit_backend_rust_storage_artifact_blocker_truth.py"
    ).read_text()
    summary = _summary(
        module,
        storage_artifact_blocker_audit=storage_blocker.replace(
            "The Phase E Batch B restore/upload prep truth audit now freezes restore as",
            "The Batch B stop-line is summarized elsewhere",
            1,
        ),
    )
    assert summary["stop_line"]["phase_e_gap_ready"] is False
    assert summary["stop_line"]["phase_e_g_gap_truth_ready"] is False


def test_phase_e_gap_rejects_export_storage_owner_manifest_flip_before_signoff():
    module = _load_module()
    manifest = (
        REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
    ).read_text()
    summary = _summary(
        module,
        route_owner_manifest=manifest.replace(
            "| `/api/v1/data` export trigger + download (`POST /export`, "
            "`GET /export/{job_id}/download`) | Rust-owned route-family "
            "(exact POST /export and download GET -> Rust; no mounted Python "
            "export public ingress rollback target) | production | Rust "
            "AsyncJob/export closeout for narrow runtime lane; Python export route "
            "is compatibility/reference only and not mounted; Python storage/archive "
            "residuals remain below ingress | Rust for export job emission | "
            "Rust worker lane only; no broad scheduler handoff | Python | No mounted "
            "Python POST /api/v1/data/export or export download rollback target; "
            "restore reviewed Python route mount or approved export service before "
            "rollback |",
            "| `/api/v1/data` export trigger + download (`POST /export`, "
            "`GET /export/{job_id}/download`) | Rust-owned route-family "
            "(exact POST /export and download GET -> Rust; no mounted Python "
            "export public ingress rollback target) | production | Rust "
            "AsyncJob/export closeout for narrow runtime lane; Python export route "
            "is compatibility/reference only and not mounted; Python storage/archive "
            "residuals remain below ingress | Rust for export job emission | "
            "Rust worker lane only; no broad scheduler handoff | Rust | No mounted "
            "Python POST /api/v1/data/export or export download rollback target; "
            "restore reviewed Python route mount or approved export service before "
            "rollback |",
            1,
        ),
    )

    assert summary["stop_line"]["phase_e_gap_ready"] is False
    assert summary["stop_line"]["phase_e_g_gap_truth_ready"] is False


def test_phase_e_g_overlay_fallback_resolves_parent_repo_plan(tmp_path, monkeypatch):
    module = _load_module()
    parent_repo = tmp_path / "repo-root"
    fallback = (
        parent_repo
        / "docs/backend-rust/remaining-flow-ralplan-20260331.md"
    )
    fallback.parent.mkdir(parents=True, exist_ok=True)
    fallback.write_text("parent repo plan")
    worktree_root = parent_repo / ".omx/team/demo/worktrees/worker-1"
    worktree_root.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(module, "REPO_ROOT", worktree_root)

    assert module.resolve_repo_overlay(module.REMAINING_FLOW_RALPLAN) == fallback


def test_phase_e_g_summary_reports_overlay_plan_path(tmp_path, monkeypatch):
    module = _load_module()
    parent_repo = tmp_path / "repo-root"
    fallback = (
        parent_repo
        / "docs/backend-rust/remaining-flow-ralplan-20260331.md"
    )
    fallback.parent.mkdir(parents=True, exist_ok=True)
    fallback.write_text("parent repo plan")
    worktree_root = parent_repo / ".omx/team/demo/worktrees/worker-1"
    worktree_root.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(module, "REPO_ROOT", worktree_root)
    summary = module.build_summary(**_payload())

    assert summary["files"]["remaining_flow_ralplan"] == str(fallback)
