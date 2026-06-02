from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "audit_backend_rust_remaining_flow_plan_truth.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_remaining_flow_plan_truth",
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
        "route_owner_artifact_readiness_audit": (
            REPO_ROOT
            / "scripts"
            / "audit_backend_rust_route_owner_artifact_readiness_truth.py"
        ).read_text(),
        "phase5_completion_readiness_audit": (
            REPO_ROOT / "scripts" / "audit_backend_rust_phase5_completion_readiness_truth.py"
        ).read_text(),
        "backend_rust_readme": (REPO_ROOT / "docs/backend-rust/README.md").read_text(),
        "verification_evidence": (
            REPO_ROOT / "docs/backend-rust/verification-evidence.md"
        ).read_text(),
        "template_tree_index": (
            REPO_ROOT
            / "docs/backend-rust/p5-storage-artifact-batch-a-template-tree-index-20260409.md"
        ).read_text(),
        "template_usage_guide": (
            REPO_ROOT
            / "docs/backend-rust/p5-storage-artifact-batch-a-template-usage-20260409.md"
        ).read_text(),
        "packet_examples": (
            REPO_ROOT
            / "docs/backend-rust/p5-storage-artifact-batch-a-packet-examples-20260409.md"
        ).read_text(),
        "batch_a_packet_helper_script": (
            REPO_ROOT / "scripts" / "prepare_backend_rust_batch_a_evidence_packet.py"
        ).read_text(),
    }
    payload.update(overrides)
    return payload


def _summary(module, **overrides):
    payload = _payload(**overrides)
    return module.build_summary(**payload)


def _remaining_flow_current_summary(
    *,
    stop_line_overrides: dict | None = None,
    readme_nonclaims: bool = True,
    verification_nonclaims: bool = True,
    conclusion: str | None = None,
) -> dict:
    stop_line = {
        "remaining_flow_ralplan_ready": True,
        "remaining_flow_prd_ready": True,
        "remaining_flow_test_spec_ready": True,
        "route_owner_readiness_audit_ready": True,
        "phase5_completion_readiness_audit_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "template_tree_index_ready": True,
        "template_usage_guide_ready": True,
        "packet_examples_ready": True,
        "batch_a_packet_helper_ready": True,
        "remaining_flow_plan_truth_ready": True,
    }
    if stop_line_overrides:
        stop_line.update(stop_line_overrides)
    return {
        "checks": {
            "backend_rust_readme": {
                "keeps_remaining_flow_plan_nonclaims_explicit": readme_nonclaims,
            },
            "verification_evidence": {
                "keeps_remaining_flow_plan_stop_line_truthful": (
                    verification_nonclaims
                ),
            },
        },
        "stop_line": stop_line,
        "conclusion": conclusion
        or (
            "Remaining-flow plan truth is now explicit and executable across "
            "the ralplan, PRD, test spec, README index, and verification map. "
            "The repo keeps this lane grounded as approval-first planning truth "
            "only; completed Phase A/B gates, Gate B.5 closure, broad public "
            "route transfer, storage/artifact handoff, and Python retirement "
            "remain outside the current scope."
        ),
    }


def _full_replacement_current_plan_summary() -> dict:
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
            "full_replacement_current_plan_truth_ready": True,
        },
        "conclusion": (
            "Full replacement current-plan truth is explicit and executable. "
            "The safe current lane is Phase 0 truth freeze plus bounded "
            "runtime/storage/route-family prep, not broad /api cutover."
        ),
    }


def test_repo_remaining_flow_plan_truth_audit_is_ready():
    module = _load_module()
    summary = _summary(module)

    assert summary["stop_line"] == {
        "remaining_flow_ralplan_ready": True,
        "remaining_flow_prd_ready": True,
        "remaining_flow_test_spec_ready": True,
        "route_owner_readiness_audit_ready": True,
        "phase5_completion_readiness_audit_ready": True,
        "readme_ready": True,
        "verification_evidence_ready": True,
        "template_tree_index_ready": True,
        "template_usage_guide_ready": True,
        "packet_examples_ready": True,
        "batch_a_packet_helper_ready": True,
        "remaining_flow_plan_truth_ready": True,
    }
    assert "remaining-flow plan truth is now explicit and executable" in summary[
        "conclusion"
    ].lower()
    assert summary["remaining_flow_current"] == {
        "remaining_flow_current_summary_ready": False,
        "current_stop_line_ready": False,
        "current_source_gates_preserved": False,
        "current_nonclaims_preserved": False,
    }
    assert summary["full_replacement_current_plan_partial_progress"] == {
        "full_replacement_current_plan_partial_progress_ready": False,
        "full_replacement_current_plan_truth_ready": False,
        "broad_api_readiness_current_partial_progress_ready": False,
        "broad_api_readiness_gate_truth_ready": False,
        "phase5_completion_truth_ready": False,
        "phase_e_g_current_partial_progress_ready": False,
        "phase_e_g_gap_truth_ready": False,
        "remaining_flow_plan_current_partial_progress_ready": False,
        "remaining_flow_plan_truth_ready": False,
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


def test_full_replacement_partial_progress_artifact_tracks_broad_readiness_guards():
    module = _load_module()

    assert str(module.FULL_REPLACEMENT_CURRENT_PLAN_PARTIAL_PROGRESS_SUMMARY) == (
        ".omx/artifacts/"
        "full-replacement-after-broad-readiness-blocker-fields-v2/summary.json"
    )


def test_full_replacement_current_plan_partial_progress_is_evidence_only():
    module = _load_module()
    ralplan = _read_repo_overlay(
        Path("docs/backend-rust/remaining-flow-ralplan-20260331.md")
    )
    summary = _summary(
        module,
        remaining_flow_ralplan=ralplan.replace(
            "采用 **approval-first + auth-aware domain-batched replacement**。",
            "domain batching",
            1,
        ),
        full_replacement_current_plan_summary=(
            _full_replacement_current_plan_summary()
        ),
    )

    assert summary["full_replacement_current_plan_partial_progress"] == {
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
    }
    assert summary["stop_line"]["remaining_flow_ralplan_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_full_replacement_current_plan_partial_progress_rejects_broad_cutover_overclaim():
    module = _load_module()
    current_plan_summary = _full_replacement_current_plan_summary()
    current_plan_summary["full_replacement_current_plan_partial_progress"][
        "broad_public_api_cutover_still_blocked"
    ] = False
    summary = _summary(
        module,
        full_replacement_current_plan_summary=current_plan_summary,
    )

    assert summary["full_replacement_current_plan_partial_progress"][
        "broad_public_api_cutover_still_blocked"
    ] is False
    assert summary["full_replacement_current_plan_partial_progress"][
        "full_replacement_current_plan_partial_progress_ready"
    ] is False


def test_full_replacement_current_plan_partial_progress_rejects_f3_overclaim():
    module = _load_module()
    current_plan_summary = _full_replacement_current_plan_summary()
    current_plan_summary["full_replacement_current_plan_partial_progress"][
        "phase_f_broad_cutover_still_blocked"
    ] = False
    summary = _summary(
        module,
        full_replacement_current_plan_summary=current_plan_summary,
    )

    assert summary["full_replacement_current_plan_partial_progress"][
        "phase_f_broad_cutover_still_blocked"
    ] is False
    assert summary["full_replacement_current_plan_partial_progress"][
        "full_replacement_current_plan_partial_progress_ready"
    ] is False


def test_remaining_flow_current_summary_is_evidence_only_not_base_stop_line():
    module = _load_module()
    ralplan = _read_repo_overlay(
        Path("docs/backend-rust/remaining-flow-ralplan-20260331.md")
    )
    summary = _summary(
        module,
        remaining_flow_ralplan=ralplan.replace(
            "采用 **approval-first + auth-aware domain-batched replacement**。",
            "domain batching",
            1,
        ),
        remaining_flow_summary=_remaining_flow_current_summary(),
    )

    assert summary["remaining_flow_current"] == {
        "remaining_flow_current_summary_ready": True,
        "current_stop_line_ready": True,
        "current_source_gates_preserved": True,
        "current_nonclaims_preserved": True,
    }
    assert summary["stop_line"]["remaining_flow_ralplan_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_remaining_flow_current_summary_rejects_missing_source_gate():
    module = _load_module()
    summary = _summary(
        module,
        remaining_flow_summary=_remaining_flow_current_summary(
            stop_line_overrides={"route_owner_readiness_audit_ready": False}
        ),
    )

    assert summary["remaining_flow_current"]["current_source_gates_preserved"] is False
    assert summary["remaining_flow_current"][
        "remaining_flow_current_summary_ready"
    ] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is True


def test_remaining_flow_current_summary_rejects_missing_nonclaim_gate():
    module = _load_module()
    summary = _summary(
        module,
        remaining_flow_summary=_remaining_flow_current_summary(
            readme_nonclaims=False,
        ),
    )

    assert summary["remaining_flow_current"]["current_nonclaims_preserved"] is False
    assert summary["remaining_flow_current"][
        "remaining_flow_current_summary_ready"
    ] is False


def test_remaining_flow_current_summary_rejects_overclaiming_conclusion():
    module = _load_module()
    summary = _summary(
        module,
        remaining_flow_summary=_remaining_flow_current_summary(
            conclusion="Remaining-flow migration is complete.",
        ),
    )

    assert summary["remaining_flow_current"]["current_nonclaims_preserved"] is False
    assert summary["remaining_flow_current"][
        "remaining_flow_current_summary_ready"
    ] is False


def test_readme_missing_tracked_remaining_flow_ralplan_reference_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    section_start = readme.index(
        "37. `audit_backend_rust_remaining_flow_plan_truth.py` now audits"
    )
    section_end = readme.index(
        "37b. `docs/backend-rust/p5-storage-artifact-handoff-implementation-plan-20260409.md`"
    )
    section = readme[section_start:section_end]
    summary = _summary(
        module,
        backend_rust_readme=(
            readme[:section_start]
            + section.replace(
                "37. `audit_backend_rust_remaining_flow_plan_truth.py` now audits\n"
                "   `remaining-flow-ralplan-20260331.md`,\n",
                "37. `audit_backend_rust_remaining_flow_plan_truth.py` now audits\n",
                1,
            )
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_verification_missing_tracked_remaining_flow_ralplan_reference_fails_audit():
    module = _load_module()
    verification = (REPO_ROOT / "docs/backend-rust/verification-evidence.md").read_text()
    section_start = verification.index("## Remaining-flow plan truth audit")
    section_end = verification.index("## Phase E / Batch A plan truth audit")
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
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_ralplan_missing_planning_only_guardrail_fails_audit():
    module = _load_module()
    ralplan = _read_repo_overlay(
        Path(
            "docs/backend-rust/remaining-flow-ralplan-20260331.md"
        )
    )
    summary = _summary(
        module,
        remaining_flow_ralplan=ralplan.replace(
            "这份 remaining-flow 计划是执行顺序、owner 边界、team staffing 的真相源，不是已完成状态记录。",
            "这份 remaining-flow 计划记录当前已完成迁移状态。",
        ),
    )

    assert summary["stop_line"]["remaining_flow_ralplan_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_prd_missing_gate_b5_nonclaim_fails_audit():
    module = _load_module()
    prd = _read_repo_overlay(
        Path(
            "docs/backend-rust/remaining-flow-prd-execution.md"
        )
    )
    summary = _summary(
        module,
        remaining_flow_prd=prd.replace(
            "也不是 Gate B.5 remaining rollback/release proof 已闭合。",
            "并且 Gate B.5 已经闭合。",
        ),
    )

    assert summary["stop_line"]["remaining_flow_prd_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_ralplan_missing_phase_e_blocker_exit_condition_fails_audit():
    module = _load_module()
    ralplan = _read_repo_overlay(
        Path(
            "docs/backend-rust/remaining-flow-ralplan-20260331.md"
        )
    )
    summary = _summary(
        module,
        remaining_flow_ralplan=ralplan.replace(
            "old cleaner disablement proof 完整。",
            "cleanup handoff can proceed after compatibility-only review。",
        ),
    )

    assert summary["stop_line"]["remaining_flow_ralplan_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_ralplan_missing_phase_e_hard_stop_line_fails_audit():
    module = _load_module()
    ralplan = _read_repo_overlay(
        Path(
            "docs/backend-rust/remaining-flow-ralplan-20260331.md"
        )
    )
    summary = _summary(
        module,
        remaining_flow_ralplan=ralplan.replace(
            "任何 storage cleanup handoff 都不得早于 mixed old/new artifact drill + old-cleaner disablement proof。",
            "storage cleanup handoff 由 leader 视情况决定。",
        ),
    )

    assert summary["stop_line"]["remaining_flow_ralplan_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_test_spec_missing_overclaim_guard_fails_audit():
    module = _load_module()
    test_spec = _read_repo_overlay(
        Path(
            "docs/backend-rust/remaining-flow-test-spec-execution.md"
        )
    )
    summary = _summary(
        module,
        remaining_flow_test_spec=test_spec.replace(
            "leader 收口前必须再次确认：无 overclaim、no pending blocker hidden by docs-only movement",
            "leader 收口前确认 docs 已更新",
        ),
    )

    assert summary["stop_line"]["remaining_flow_test_spec_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_route_owner_readiness_audit_missing_pending_storage_context_fails_audit():
    module = _load_module()
    audit_script = (
        REPO_ROOT / "scripts" / "audit_backend_rust_route_owner_artifact_readiness_truth.py"
    ).read_text()
    summary = _summary(
        module,
        route_owner_artifact_readiness_audit=audit_script.replace(
            "sign-off row stays pending-state repo truth rather than implied handoff readiness",
            "later runtime context",
            1,
        ).replace(
            "route-owner / storage sign-off row remains pending-state repo truth",
            "later runtime context",
        ),
    )

    assert summary["stop_line"]["route_owner_readiness_audit_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_readme_missing_remaining_flow_truth_audit_index_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "`audit_backend_rust_remaining_flow_plan_truth.py`",
            "`removed_remaining_flow_plan_truth.py`",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_readme_missing_phase_e_gap_pending_truth_fails_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "old-cleaner disablement remains unrecorded, cleanup authority single-chain\n   transfer stays pending, and external storage sign-off is still missing,",
            "cleanup ownership details stay pending while external storage review continues",
            1,
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_verification_missing_phase_b_nonclaim_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "does **not** prove completed Phase B auth/session hybrid closeout",
            "does **not** prove auth state",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_verification_missing_pending_route_owner_storage_truth_fails_audit():
    module = _load_module()
    verification = (
        REPO_ROOT / "docs/backend-rust/verification-evidence.md"
    ).read_text()
    summary = _summary(
        module,
        verification_evidence=verification.replace(
            "route-owner / storage sign-off row remains pending-state repo truth",
            "route-owner storage state handled elsewhere",
        ),
    )

    assert summary["stop_line"]["verification_evidence_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False




def test_readme_missing_storage_blocker_nonclaim_fails_remaining_flow_audit():
    module = _load_module()
    readme = (REPO_ROOT / "docs/backend-rust/README.md").read_text()
    summary = _summary(
        module,
        backend_rust_readme=readme.replace(
            "The storage/artifact blocker truth audit is **not** storage/artifact",
            "The storage blocker audit is not artifact",
        ),
    )

    assert summary["stop_line"]["readme_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_template_tree_missing_published_baseline_stub_index_fails_audit():
    module = _load_module()
    template_tree = (
        REPO_ROOT
        / "docs/backend-rust/p5-storage-artifact-batch-a-template-tree-index-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        template_tree_index=template_tree.replace(
            "p5-batch-a-export-leaf-stubs-20260409/exports/rust-write-proof/published-baseline-status.template.md",
            "removed-published-baseline-status.template.md",
        ),
    )

    assert summary["stop_line"]["template_tree_index_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_template_tree_missing_backup_instance_stub_index_fails_audit():
    module = _load_module()
    template_tree = (
        REPO_ROOT
        / "docs/backend-rust/p5-storage-artifact-batch-a-template-tree-index-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        template_tree_index=template_tree.replace(
            "p5-batch-a-backup-instance-stubs-20260409/run-metadata.template.json",
            "removed-backup-instance-stub.json",
        ),
    )

    assert summary["stop_line"]["template_tree_index_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_template_tree_missing_nonclaim_fails_audit():
    module = _load_module()
    template_tree = (
        REPO_ROOT
        / "docs/backend-rust/p5-storage-artifact-batch-a-template-tree-index-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        template_tree_index=template_tree.replace(
            "- **not** cleanup-handoff completion",
            "- cleanup follow-up note",
            2,
        ),
    )

    assert summary["stop_line"]["template_tree_index_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_template_usage_missing_published_baseline_rule_fails_audit():
    module = _load_module()
    usage = (
        REPO_ROOT
        / "docs/backend-rust/p5-storage-artifact-batch-a-template-usage-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        template_usage_guide=usage.replace(
            "do not flip `published_baseline_ready` to `true` until the selected artifact worker has a truthful published baseline/rollback pair",
            "published baseline handled elsewhere",
            1,
        ),
    )

    assert summary["stop_line"]["template_usage_guide_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_template_usage_missing_per_class_mode_fails_audit():
    module = _load_module()
    usage = (
        REPO_ROOT
        / "docs/backend-rust/p5-storage-artifact-batch-a-template-usage-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        template_usage_guide=usage.replace(
            "Mode B — Per-class packet",
            "Mode B removed",
        ),
    )

    assert summary["stop_line"]["template_usage_guide_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_template_usage_missing_export_contract_stopline_fails_audit():
    module = _load_module()
    usage = (
        REPO_ROOT
        / "docs/backend-rust/p5-storage-artifact-batch-a-template-usage-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        template_usage_guide=usage.replace(
            "do not treat repo-side public export trigger/download contract presence by itself as live owner-flip proof",
            "treat repo-side public export contract presence as enough",
            1,
        ),
    )

    assert summary["stop_line"]["template_usage_guide_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_template_usage_missing_nonclaim_fails_audit():
    module = _load_module()
    usage = (
        REPO_ROOT
        / "docs/backend-rust/p5-storage-artifact-batch-a-template-usage-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        template_usage_guide=usage.replace(
            "- **not** cleanup-handoff completion",
            "- cleanup follow-up note",
        ),
    )

    assert summary["stop_line"]["template_usage_guide_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_packet_examples_missing_published_baseline_rule_fails_audit():
    module = _load_module()
    packet_examples = (
        REPO_ROOT
        / "docs/backend-rust/p5-storage-artifact-batch-a-packet-examples-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        packet_examples=packet_examples.replace(
            "never mark `published_baseline_ready = true` while the selected artifact worker still lacks a truthful published baseline/rollback pair",
            "published baseline handled elsewhere",
            1,
        ),
    )

    assert summary["stop_line"]["packet_examples_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_packet_examples_missing_backup_packet_shape_fails_audit():
    module = _load_module()
    packet_examples = (
        REPO_ROOT
        / "docs/backend-rust/p5-storage-artifact-batch-a-packet-examples-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        packet_examples=packet_examples.replace(
            "Backup-only packet example",
            "Backup packet removed",
        ),
    )

    assert summary["stop_line"]["packet_examples_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_packet_examples_missing_nonclaim_fails_audit():
    module = _load_module()
    packet_examples = (
        REPO_ROOT
        / "docs/backend-rust/p5-storage-artifact-batch-a-packet-examples-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        packet_examples=packet_examples.replace(
            "- **not** cleanup-handoff completion",
            "- cleanup follow-up note",
        ),
    )

    assert summary["stop_line"]["packet_examples_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_packet_examples_missing_export_contract_stopline_fails_audit():
    module = _load_module()
    examples = (
        REPO_ROOT / "docs/backend-rust/p5-storage-artifact-batch-a-packet-examples-20260409.md"
    ).read_text()
    summary = _summary(
        module,
        packet_examples=examples.replace(
            "never treat repo-side public export trigger/download contract presence alone as shipped owner-flip proof",
            "public export contract presence is enough",
            1,
        ),
    )

    assert summary["stop_line"]["packet_examples_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_batch_a_packet_helper_missing_published_baseline_stopline_fails_audit():
    module = _load_module()
    helper = (
        REPO_ROOT / "scripts" / "prepare_backend_rust_batch_a_evidence_packet.py"
    ).read_text()
    summary = _summary(
        module,
        batch_a_packet_helper_script=helper.replace(
            '"published_baseline_rollback_target": False',
            '"published_baseline_rollback_target": True',
            1,
        ),
    )

    assert summary["stop_line"]["batch_a_packet_helper_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_batch_a_packet_helper_missing_mode_fails_audit():
    module = _load_module()
    helper = (
        REPO_ROOT / "scripts" / "prepare_backend_rust_batch_a_evidence_packet.py"
    ).read_text()
    summary = _summary(
        module,
        batch_a_packet_helper_script=helper.replace(
            '"backup-only": ModeConfig(',
            '"backup-disabled": ModeConfig(',
            1,
        ),
    )

    assert summary["stop_line"]["batch_a_packet_helper_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_batch_a_packet_helper_missing_nonclaim_stopline_fails_audit():
    module = _load_module()
    helper = (
        REPO_ROOT / "scripts" / "prepare_backend_rust_batch_a_evidence_packet.py"
    ).read_text()
    summary = _summary(
        module,
        batch_a_packet_helper_script=helper.replace(
            '"live_batch_a_evidence": False',
            '"live_batch_a_evidence": True',
            1,
        ),
    )

    assert summary["stop_line"]["batch_a_packet_helper_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_phase5_completion_readiness_audit_missing_truthful_no_phrase_fails_audit():
    module = _load_module()
    completion = (
        REPO_ROOT / "scripts" / "audit_backend_rust_phase5_completion_readiness_truth.py"
    ).read_text()
    summary = _summary(
        module,
        phase5_completion_readiness_audit=completion.replace(
            "truthful no",
            "later answer",
            1,
        ),
    )

    assert summary["stop_line"]["phase5_completion_readiness_audit_ready"] is False
    assert summary["stop_line"]["remaining_flow_plan_truth_ready"] is False


def test_remaining_flow_overlay_fallback_resolves_parent_repo_plan(tmp_path, monkeypatch):
    module = _load_module()
    parent_repo = tmp_path / "repo-root"
    fallback = (
        parent_repo
        / "docs/backend-rust/remaining-flow-test-spec-execution.md"
    )
    fallback.parent.mkdir(parents=True, exist_ok=True)
    fallback.write_text("parent repo test spec")
    worktree_root = parent_repo / ".omx/team/demo/worktrees/worker-2"
    worktree_root.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(module, "REPO_ROOT", worktree_root)

    assert module.resolve_repo_overlay(module.REMAINING_FLOW_TEST_SPEC) == fallback


def test_remaining_flow_summary_reports_overlay_plan_path(tmp_path, monkeypatch):
    module = _load_module()
    parent_repo = tmp_path / "repo-root"
    fallback = (
        parent_repo
        / "docs/backend-rust/remaining-flow-test-spec-execution.md"
    )
    fallback.parent.mkdir(parents=True, exist_ok=True)
    fallback.write_text("parent repo test spec")
    worktree_root = parent_repo / ".omx/team/demo/worktrees/worker-2"
    worktree_root.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(module, "REPO_ROOT", worktree_root)
    summary = module.build_summary(**_payload())

    assert summary["files"]["remaining_flow_test_spec"] == str(fallback)
