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
ROUTE_OWNER_ARTIFACT_READINESS_AUDIT = Path(
    "scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py"
)
BACKEND_RUST_README = Path("docs/backend-rust/README.md")
VERIFICATION_EVIDENCE = Path("docs/backend-rust/verification-evidence.md")
PHASE5_COMPLETION_READINESS_AUDIT = Path(
    "scripts/audit_backend_rust_phase5_completion_readiness_truth.py"
)
TEMPLATE_TREE_INDEX = Path(
    "docs/backend-rust/p5-storage-artifact-batch-a-template-tree-index-20260409.md"
)
TEMPLATE_USAGE_GUIDE = Path(
    "docs/backend-rust/p5-storage-artifact-batch-a-template-usage-20260409.md"
)
PACKET_EXAMPLES = Path(
    "docs/backend-rust/p5-storage-artifact-batch-a-packet-examples-20260409.md"
)
BATCH_A_PACKET_HELPER = Path(
    "scripts/prepare_backend_rust_batch_a_evidence_packet.py"
)
REMAINING_FLOW_PLAN_CURRENT_SUMMARY = Path(
    ".omx/artifacts/remaining-flow-plan-truth-current/summary.json"
)
FULL_REPLACEMENT_CURRENT_PLAN_PARTIAL_PROGRESS_SUMMARY = Path(
    ".omx/artifacts/full-replacement-after-broad-readiness-current-partial-progress/summary.json"
)

REMAINING_FLOW_STOP_LINE_KEYS = [
    "remaining_flow_ralplan_ready",
    "remaining_flow_prd_ready",
    "remaining_flow_test_spec_ready",
    "route_owner_readiness_audit_ready",
    "phase5_completion_readiness_audit_ready",
    "readme_ready",
    "verification_evidence_ready",
    "template_tree_index_ready",
    "template_usage_guide_ready",
    "packet_examples_ready",
    "batch_a_packet_helper_ready",
]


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
        / f"backend-rust-remaining-flow-plan-truth-{now_utc_compact()}"
    )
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


def audit_remaining_flow_ralplan(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    strategy = _normalize(_section(content, "## Recommended Strategy"))
    leader_team = _normalize(_section(content, "## What should be leader-driven vs team-splittable"))
    return {
        "keeps_remaining_flow_as_approval_first_planning_only": _has_all(
            normalized,
            "采用 **approval-first + auth-aware domain-batched replacement**。",
            "这份 remaining-flow 计划是执行顺序、owner 边界、team staffing 的真相源，不是已完成状态记录。",
            "它不是 Phase A approval/review closeout 已完成，不是 Phase B auth/session hybrid closeout 已完成，也不是 Gate B.5 remaining rollback/release proof 已闭合。",
            "它不证明 broad public `/api` cutover、storage/artifact ownership handoff、或 Python retirement 已发生。",
            "各阶段都只能被引用为 blocker-burn-down sequencing，而不能被叙述为已完成迁移进度。",
        )
        and _has_all(
            strategy,
            "approval-first + auth-aware domain-batched replacement",
            "auth 已 landed",
            "deploy split 基线已前进",
            "approval + remaining owners + broader rollback proof",
        ),
        "keeps_phase_order_and_leader_boundaries_explicit": _has_all(
            normalized,
            "**P0：Phase A approval / review closeout**",
            "**P1：Phase B auth/session hybrid closeout**",
            "**P2：Gate B.5 remaining rollback/release proof**",
            "**P3：Phase C remaining public read + control-plane internalization**",
            "**P4：Phase D Python job runtime replacement by domain**",
            "**P5：Phase E storage / artifact ownership handoff**",
            "**P6：Phase F remaining public route-family migration + broad `/api` cutover**",
            "**P7：Phase G Python retirement**",
        )
        and _has_all(
            leader_team,
            "approval packet 最终 scope freeze",
            "auth hybrid 的最终 owner-scope freeze",
            "broad public `/api` cutover",
            "cleanup authority handoff",
            "final Python retirement decision / removal sequence",
        ),
        "keeps_phase_e_bound_to_current_storage_blockers": _has_all(
            normalized,
            "### Phase E — Storage / artifact ownership handoff",
            "storage ADR 至少 approval-ready，最好已 sign-off",
            "mixed old/new artifact drill 已记录",
            "Python rollback 后仍能发现、读取、下载、恢复 Rust-produced artifacts。",
            "old cleaner disablement proof 完整。",
            "cleanup authority 单链明确。",
            "任何 storage cleanup handoff 都不得早于 mixed old/new artifact drill + old-cleaner disablement proof。",
        ),
    }


def audit_remaining_flow_prd(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_prd_as_goal_and_hard_stop_truth_only": _has_all(
            normalized,
            "这份 PRD 只定义 remaining-flow 的执行目标与顺序，不是阶段完成记录。",
            "它不是 Phase A approval/review closeout 已完成，不是 Phase B auth/session hybrid closeout 已完成，也不是 Gate B.5 remaining rollback/release proof 已闭合。",
            "它不证明 broad public `/api` cutover、storage / artifact ownership handoff、或 Python retirement 已经发生。",
            "从“narrow candidate-write + auth public-route hybrid + open approval/review gates”持续推进到 broad public `/api` cutover 与 Python retirement",
        )
        and _has_all(
            normalized,
            "不得把 auth hybrid 夸大为 broad public `/api` cutover 或 Python retirement",
            "Python 持有任一生产写路径时，Alembic 仍是唯一 schema migration author",
            "broad public `/api` cutover 前，必须先完成 approval closeout、auth hybrid closeout、Gate B.5 剩余 proof、route-family batch approval",
            "任何 domain owner flip 必须由 leader 串行控制",
            "approval-ready + state preserved",
        ),
    }


def audit_remaining_flow_test_spec(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    verification_policy = _normalize(_section(content, "## Verification policy"))
    return {
        "keeps_test_spec_as_future_acceptance_only": _has_all(
            normalized,
            "这份 test spec 只定义 remaining-flow 后续执行必须满足的验收条件，不是阶段完成证明。",
            "它不是 Phase A approval/review closeout 已完成，不是 Phase B auth/session hybrid closeout 已完成，也不是 Gate B.5 remaining rollback/release proof 已闭合。",
            "它不证明 broad public `/api` cutover、storage/artifact ownership handoff、或 Python retirement 已发生。",
            "最终 Phase G 完成时：Python backend / TaskIQ runtime / auth fallback / cleanup authority 全部退役",
        ),
        "keeps_verification_and_external_blocker_rules_explicit": _has_all(
            verification_policy,
            "docs-only phase：markdown truth alignment + checklist state + cross-doc consistency",
            "auth closeout phase：Rust auth unit tests + opt-in integration smoke + optional gateway E2E + rollback runbook consistency",
            "code/runtime phase：targeted pytest + cargo test/check/clippy + relevant e2e/rollback drills",
            "team phase：每 lane 必须提交 exact changed files + exact verification commands + PASS evidence",
            "leader 收口前必须再次确认：无 overclaim、no pending blocker hidden by docs-only movement",
        )
        and _has_all(
            normalized,
            "若某阶段的完成定义明确依赖外部 approver review/sign-off，且当前 session 无法代办，则该阶段在仓库侧收口到“approval-ready + state preserved”，并将该外部依赖显式报告为 blocker。",
        ),
        "keeps_phase_e_as_future_acceptance_not_current_state": _has_all(
            normalized,
            "每个 runtime/storage/public route handoff 都有：owner chain、rollback target、verification evidence",
            "最终 Phase G 完成时：Python backend / TaskIQ runtime / auth fallback / cleanup authority 全部退役",
            "它不证明 broad public `/api` cutover、storage/artifact ownership handoff、或 Python retirement 已发生。",
        ),
    }


def audit_route_owner_readiness_audit(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_route_owner_repaired_storage_context_pending_only": _has_all(
            normalized,
            "approval-ready with external verdict pending only",
            "same-stack repaired cleanup live boot/repair operational context",
            "route-owner / storage sign-off row remains pending-state repo truth",
            "approved sign-off",
            "broad public",
            "public cutover",
            "storage/artifact handoff",
            "Phase 5 decommission",
            "Python retirement remain outside the",
            "current scope",
        ),
    }


def audit_phase5_completion_readiness_audit(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_phase5_completion_readiness_chain_ready": _has_all(
            normalized,
            "Phase 5 completion readiness truth is now explicit and executable",
            "the repo can answer 'is P5 complete?' with a truthful no.",
            "full runtime/scheduler handoff",
            "approval/review closure",
            "retirement all remain blocked.",
        )
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_remaining_flow_plan_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_remaining_flow_plan_truth.py`",
            "`audit_backend_rust_phase5_completion_readiness_truth.py`",
            "`remaining-flow-ralplan-20260331.md`",
            "`remaining-flow-prd-execution.md`",
            "`remaining-flow-test-spec-execution.md`",
            "`audit_backend_rust_route_owner_artifact_readiness_truth.py`",
            "`audit_backend_rust_full_replacement_current_plan_truth.py`",
            "approval-first planning truth only",
            "pending route-owner / storage sign-off row",
            "full_replacement_current_plan_partial_progress",
            "full_replacement_current_plan_partial_progress_ready=true",
            "broad_api_readiness_current_partial_progress_ready=true",
            "phase_f_broad_cutover_still_blocked=true",
            "leader_only_f3_cutover_still_blocked=true",
            "bounded runtime/storage/route-family prep",
            "completed Phase A/B gates",
            "Gate B.5 closure",
            "Python-retirement claims",
            "rollback discoverability after a real handoff remains unproven",
            "prepare_backend_rust_batch_a_evidence_packet.py",
            "combined/export-only/backup-only Batch A packet scaffold",
            "old-cleaner disablement remains unrecorded",
            "cleanup authority single-chain transfer stays pending",
            "external storage sign-off is still missing",
        )
        and _has_all(
            normalized,
            "**not** live Batch A evidence",
            "**not** live Rust write proof",
            "**not** storage/artifact ownership handoff",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
        "keeps_remaining_flow_plan_nonclaims_explicit": _has_all(
            normalized,
            "The remaining-flow plan truth audit is **not** completed Phase A approval/review closeout",
            "**not** completed Phase B auth/session hybrid closeout",
            "**not** Gate B.5 remaining rollback/release-proof closure",
            "**not** broad public `/api` cutover",
            "**not** storage/artifact ownership handoff",
            "**not** Python retirement",
            "The storage/artifact blocker truth audit is **not** storage/artifact",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Remaining-flow plan truth audit")
    normalized = _normalize(section)
    content_normalized = _normalize(content)
    return {
        "indexes_remaining_flow_plan_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_remaining_flow_plan_truth.py --artifacts-dir .omx/artifacts/remaining-flow-plan-truth-audit",
            "audit_backend_rust_phase5_completion_readiness_truth.py",
            "remaining-flow-ralplan-20260331.md",
            "remaining-flow-prd-execution.md",
            "remaining-flow-test-spec-execution.md",
            "audit_backend_rust_route_owner_artifact_readiness_truth.py",
            "audit_backend_rust_full_replacement_current_plan_truth.py",
            "approval-first planning truth only",
            "route-owner / storage sign-off row remains pending-state repo truth",
            "full_replacement_current_plan_partial_progress",
            "full_replacement_current_plan_partial_progress_ready=true",
            "broad_api_readiness_current_partial_progress_ready=true",
            "phase_f_broad_cutover_still_blocked=true",
            "leader_only_f3_cutover_still_blocked=true",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Python retirement",
        )
        and _has_all(
            content_normalized,
            "prepare_backend_rust_batch_a_evidence_packet.py --mode combined",
            "does **not** prove live Batch A evidence",
            "does **not** prove live Rust write proof",
            "does **not** prove Python stop-writing proof",
            "does **not** prove rollback discoverability after a real handoff",
        ),
        "keeps_remaining_flow_plan_stop_line_truthful": _has_all(
            section,
            "does **not** prove completed Phase A approval/review closeout",
            "does **not** prove completed Phase B auth/session hybrid closeout",
            "does **not** prove Gate B.5 remaining rollback/release-proof closure",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Python retirement",
        )
        and _has_all(
            content,
            "does **not** prove live Batch A evidence",
            "does **not** prove live Rust write proof",
            "does **not** prove Python stop-writing proof",
            "does **not** prove rollback discoverability after a real handoff",
        ),
        "keeps_phase_e_planning_bound_to_blocker_suite": _has_all(
            normalized,
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Python retirement",
            "approval-first planning truth only",
        ),
    }


def audit_template_tree_index(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    nonclaims = _normalize(_section(content, "## Non-claims"))
    return {
        "indexes_current_batch_a_template_roots": _has_all(
            normalized,
            "p5-batch-a-live-evidence-bundle-template-20260409.md",
            "p5-batch-a-live-evidence-bundle-stubs-20260409/shared/run-metadata.template.json",
            "p5-batch-a-export-leaf-stubs-20260409/exports/rust-write-proof/",
            "p5-batch-a-export-leaf-stubs-20260409/exports/rust-write-proof/published-baseline-status.template.md",
            "p5-batch-a-backup-leaf-stubs-20260409/backups/rust-write-proof/",
            "p5-batch-a-backup-leaf-stubs-20260409/backups/rust-write-proof/published-baseline-status.template.md",
            "p5-batch-a-export-instance-stubs-20260409/run-metadata.template.json",
            "p5-batch-a-backup-instance-stubs-20260409/run-metadata.template.json",
        ),
        "keeps_instantiation_order_and_fill_rules_explicit": _has_all(
            normalized,
            "Suggested instantiation order",
            "choose bundle root from the bundle template",
            "copy shared bundle stubs",
            "copy export leaf stubs if export evidence is in scope",
            "copy backup leaf stubs if backup evidence is in scope",
            "populate files with exact observations only",
            "keep `candidate_ready = false` until live evidence proves otherwise",
            "keep `ownership_handoff_claimable = false` until the handoff is truthfully claimable",
        ),
        "keeps_template_tree_nonclaims_explicit": _has_all(
            normalized,
            "It does **not** claim that any live Batch A evidence exists yet.",
            "This index is:",
            "keep repo-side public export trigger/download contract presence below shipped owner-flip claims",
        )
        and _has_all(
            nonclaims,
            "**not** live Batch A evidence",
            "**not** storage/artifact ownership handoff",
            "**not** cleanup-handoff completion",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_template_usage_guide(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    nonclaims = _normalize(_section(content, "## Non-claims"))
    return {
        "keeps_usage_inputs_and_modes_explicit": _has_all(
            normalized,
            "Bundle root + global stop-lines",
            "Shared bundle stubs",
            "Export leaf stubs",
            "Backup leaf stubs",
            "Per-class instance metadata stubs",
            "Mode A — Combined Batch A packet",
            "Mode B — Per-class packet",
        ),
        "keeps_assembly_order_and_fill_rules_explicit": _has_all(
            normalized,
            "Suggested assembly sequence",
            "choose whether the packet is combined or per-class",
            "copy shared stubs if the packet is combined",
            "copy the relevant export/backup leaf stubs",
            "copy the relevant per-class metadata stubs if the packet is per-class",
            "write exact observations only",
            "do not flip `candidate_ready` to `true` until the required live evidence exists",
            "do not flip `published_baseline_ready` to `true` until the selected artifact worker has a truthful published baseline/rollback pair",
            "do not flip `ownership_handoff_claimable` to `true` until the handoff is truthfully claimable",
        ),
        "keeps_usage_nonclaims_explicit": _has_all(
            normalized,
            "It does **not** claim that any live Batch A evidence exists yet.",
            "Copying files is preparation only",
            "repo-side Rust public export trigger/download contracts may already exist",
            "published-baseline-status.md",
            "shipped exact-match export trigger + download ownership is now Rust while storage/artifact ownership still remains Python",
            "do not treat repo-side public export trigger/download contract presence by itself as live owner-flip proof",
        )
        and _has_all(
            nonclaims,
            "**not** live Batch A evidence",
            "**not** storage/artifact ownership handoff",
            "**not** cleanup-handoff completion",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_packet_examples(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    nonclaims = _normalize(_section(content, "## Non-claims"))
    return {
        "keeps_three_packet_shapes_explicit": _has_all(
            normalized,
            "Combined Batch A packet example",
            "Export-only packet example",
            "Backup-only packet example",
            ".omx/artifacts/p5-batch-a-exports-backups-first-live-evidence-<timestamp>/",
            ".omx/artifacts/p5-batch-a-export-first-live-evidence-<timestamp>/",
            ".omx/artifacts/p5-batch-a-backup-first-live-evidence-<timestamp>/",
        ),
        "keeps_template_feeds_and_fill_rules_explicit": _has_all(
            normalized,
            "Which templates feed each example",
            "bundle template:",
            "shared bundle stubs",
            "export leaf stubs",
            "backup leaf stubs",
            "export-only instance metadata stubs",
            "backup-only instance metadata stubs",
            "copy templates first",
            "fill with exact observations only",
            "never mark `candidate_ready = true` without real evidence",
            "never mark `published_baseline_ready = true` while the selected artifact worker still lacks a truthful published baseline/rollback pair",
            "never mark `ownership_handoff_claimable = true` without truthful handoff proof",
        ),
        "keeps_packet_example_nonclaims_explicit": _has_all(
            normalized,
            "These examples exist to make the existing template tree easier to use. They do **not** claim that any live Batch A evidence exists yet.",
            "These examples are:",
            "not runtime evidence",
            "not storage/artifact ownership handoff",
            "not cleanup-handoff completion",
            "not artifact-worker published baseline/rollback proof",
            "never treat repo-side public export trigger/download contract presence alone as shipped owner-flip proof",
        )
        and _has_all(
            nonclaims,
            "**not** live Batch A evidence",
            "**not** storage/artifact ownership handoff",
            "**not** cleanup-handoff completion",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }




def audit_batch_a_packet_helper(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_helper_modes_and_template_roots_explicit": _has_all(
            normalized,
            '"combined": ModeConfig(',
            '"export-only": ModeConfig(',
            '"backup-only": ModeConfig(',
            'p5-batch-a-live-evidence-bundle-stubs-20260409',
            'p5-batch-a-export-leaf-stubs-20260409',
            'p5-batch-a-backup-leaf-stubs-20260409',
            'p5-batch-a-export-instance-stubs-20260409',
            'p5-batch-a-backup-instance-stubs-20260409',
            'published-baseline-status.md',
            'repo_side_batch_a_packet_scaffold_materialized',
        ),
        "keeps_helper_nonclaim_stop_lines_explicit": _has_all(
            normalized,
            'no live evidence or ownership-handoff claim was created',
            '"live_batch_a_evidence": False',
            '"rust_write_proof": False',
            '"published_baseline_rollback_target": False',
            '"python_stop_writing_proof": False',
            '"rollback_discoverability_after_real_handoff": False',
            '"storage_artifact_handoff": False',
            '"cleanup_handoff_completion": False',
            '"phase5_decommission": False',
            '"python_retirement": False',
        ),
    }


def remaining_flow_current_summary_gates(
    remaining_flow_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not remaining_flow_summary:
        return {
            "remaining_flow_current_summary_ready": False,
            "current_stop_line_ready": False,
            "current_source_gates_preserved": False,
            "current_nonclaims_preserved": False,
        }

    stop_line = remaining_flow_summary.get("stop_line", {})
    checks = remaining_flow_summary.get("checks", {})
    readme_checks = (
        checks.get("backend_rust_readme", {}) if isinstance(checks, dict) else {}
    )
    verification_checks = (
        checks.get("verification_evidence", {}) if isinstance(checks, dict) else {}
    )
    conclusion = remaining_flow_summary.get("conclusion", "")

    current_stop_line_ready = (
        isinstance(stop_line, dict)
        and stop_line.get("remaining_flow_plan_truth_ready") is True
    )
    current_source_gates_preserved = (
        isinstance(stop_line, dict)
        and all(stop_line.get(key) is True for key in REMAINING_FLOW_STOP_LINE_KEYS)
    )
    current_nonclaims_preserved = (
        isinstance(readme_checks, dict)
        and readme_checks.get("keeps_remaining_flow_plan_nonclaims_explicit") is True
        and isinstance(verification_checks, dict)
        and verification_checks.get("keeps_remaining_flow_plan_stop_line_truthful")
        is True
        and isinstance(conclusion, str)
        and "approval-first planning truth only" in conclusion
        and "outside the current scope" in conclusion
    )
    current_ready = (
        current_stop_line_ready
        and current_source_gates_preserved
        and current_nonclaims_preserved
    )
    return {
        "remaining_flow_current_summary_ready": current_ready,
        "current_stop_line_ready": current_stop_line_ready,
        "current_source_gates_preserved": current_source_gates_preserved,
        "current_nonclaims_preserved": current_nonclaims_preserved,
    }


def full_replacement_current_plan_partial_progress_from_summary(
    full_replacement_current_plan_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(full_replacement_current_plan_summary, dict):
        return {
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

    stop_line = full_replacement_current_plan_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    progress = full_replacement_current_plan_summary.get(
        "full_replacement_current_plan_partial_progress"
    )
    if not isinstance(progress, dict):
        progress = full_replacement_current_plan_summary.get(
            "storage_artifact_partial_progress"
        )
    if not isinstance(progress, dict):
        progress = {}
    conclusion = full_replacement_current_plan_summary.get("conclusion", "")
    if not isinstance(conclusion, str):
        conclusion = ""

    current_plan_truth_ready = (
        progress.get("full_replacement_current_plan_truth_ready") is True
        or stop_line.get("full_replacement_current_plan_truth_ready") is True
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
    remaining_flow_plan_current_partial_progress_ready = (
        progress.get("remaining_flow_plan_current_partial_progress_ready") is True
    )
    remaining_flow_plan_truth_ready = (
        progress.get("remaining_flow_plan_truth_ready") is True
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
    safe_current_lane = (
        progress.get("safe_current_lane_still_bounded_prep") is True
        or (
            "Phase 0 truth freeze plus bounded runtime/storage/route-family prep"
            in conclusion
            and "not broad /api cutover" in conclusion
        )
    )
    remaining_flow_plan_still_approval_first_only = (
        progress.get("remaining_flow_plan_still_approval_first_only") is True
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

    partial_progress_ready = (
        current_plan_truth_ready
        and broad_api_readiness_current_partial_progress_ready
        and broad_api_readiness_gate_truth_ready
        and phase5_completion_truth_ready
        and phase_e_g_current_partial_progress_ready
        and phase_e_g_gap_truth_ready
        and remaining_flow_plan_current_partial_progress_ready
        and remaining_flow_plan_truth_ready
        and storage_partial_ready
        and storage_still_blocked
        and broad_api_still_blocked
        and python_retirement_still_blocked
        and safe_current_lane
        and remaining_flow_plan_still_approval_first_only
        and phase_e_g_gap_closure_still_blocked
        and phase_f_broad_cutover_still_blocked
        and leader_only_f3_cutover_still_blocked
    )
    return {
        "full_replacement_current_plan_partial_progress_ready": (
            partial_progress_ready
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
        "remaining_flow_plan_current_partial_progress_ready": (
            remaining_flow_plan_current_partial_progress_ready
        ),
        "remaining_flow_plan_truth_ready": remaining_flow_plan_truth_ready,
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


def build_summary(
    *,
    remaining_flow_ralplan: str,
    remaining_flow_prd: str,
    remaining_flow_test_spec: str,
    route_owner_artifact_readiness_audit: str,
    phase5_completion_readiness_audit: str,
    backend_rust_readme: str,
    verification_evidence: str,
    template_tree_index: str,
    template_usage_guide: str,
    packet_examples: str,
    batch_a_packet_helper_script: str,
    remaining_flow_summary: dict[str, Any] | None = None,
    full_replacement_current_plan_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ralplan = audit_remaining_flow_ralplan(remaining_flow_ralplan)
    prd = audit_remaining_flow_prd(remaining_flow_prd)
    test_spec = audit_remaining_flow_test_spec(remaining_flow_test_spec)
    route_owner_readiness = audit_route_owner_readiness_audit(
        route_owner_artifact_readiness_audit
    )
    phase5_completion = audit_phase5_completion_readiness_audit(
        phase5_completion_readiness_audit
    )
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    template_tree = audit_template_tree_index(template_tree_index)
    template_usage = audit_template_usage_guide(template_usage_guide)
    packet_examples_checks = audit_packet_examples(packet_examples)
    batch_a_packet_helper = audit_batch_a_packet_helper(batch_a_packet_helper_script)
    remaining_flow_current = remaining_flow_current_summary_gates(
        remaining_flow_summary
    )
    full_replacement_current_plan_partial_progress = (
        full_replacement_current_plan_partial_progress_from_summary(
            full_replacement_current_plan_summary
        )
    )

    stop_line = {
        "remaining_flow_ralplan_ready": all(ralplan.values()),
        "remaining_flow_prd_ready": all(prd.values()),
        "remaining_flow_test_spec_ready": all(test_spec.values()),
        "route_owner_readiness_audit_ready": all(route_owner_readiness.values()),
        "phase5_completion_readiness_audit_ready": all(phase5_completion.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
        "template_tree_index_ready": all(template_tree.values()),
        "template_usage_guide_ready": all(template_usage.values()),
        "packet_examples_ready": all(packet_examples_checks.values()),
        "batch_a_packet_helper_ready": all(batch_a_packet_helper.values()),
    }
    stop_line["remaining_flow_plan_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "remaining_flow_plan_truth_ready" and not ok
    ]
    if stop_line["remaining_flow_plan_truth_ready"]:
        conclusion = (
            "Remaining-flow plan truth is now explicit and executable across the ralplan, PRD, "
            "test spec, README index, and verification map. The repo keeps this lane grounded as "
            "approval-first planning truth only; completed Phase A/B gates, Gate B.5 closure, "
            "broad public route transfer, storage/artifact handoff, and Python retirement remain "
            "outside the current scope."
        )
    else:
        conclusion = (
            "Remaining-flow plan truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "remaining_flow_ralplan": display_path(
                resolve_repo_overlay(REMAINING_FLOW_RALPLAN)
            ),
            "remaining_flow_prd": display_path(resolve_repo_overlay(REMAINING_FLOW_PRD)),
            "remaining_flow_test_spec": display_path(
                resolve_repo_overlay(REMAINING_FLOW_TEST_SPEC)
            ),
            "route_owner_artifact_readiness_audit": display_path(
                repo_path(ROUTE_OWNER_ARTIFACT_READINESS_AUDIT)
            ),
            "phase5_completion_readiness_audit": display_path(
                repo_path(PHASE5_COMPLETION_READINESS_AUDIT)
            ),
            "backend_rust_readme": display_path(repo_path(BACKEND_RUST_README)),
            "verification_evidence": display_path(repo_path(VERIFICATION_EVIDENCE)),
            "template_tree_index": display_path(repo_path(TEMPLATE_TREE_INDEX)),
            "template_usage_guide": display_path(repo_path(TEMPLATE_USAGE_GUIDE)),
            "packet_examples": display_path(repo_path(PACKET_EXAMPLES)),
            "batch_a_packet_helper": display_path(repo_path(BATCH_A_PACKET_HELPER)),
            "remaining_flow_plan_current_summary": display_path(
                repo_path(REMAINING_FLOW_PLAN_CURRENT_SUMMARY)
            ),
            "full_replacement_current_plan_partial_progress_summary": display_path(
                repo_path(FULL_REPLACEMENT_CURRENT_PLAN_PARTIAL_PROGRESS_SUMMARY)
            ),
        },
        "checks": {
            "remaining_flow_ralplan": ralplan,
            "remaining_flow_prd": prd,
            "remaining_flow_test_spec": test_spec,
            "route_owner_artifact_readiness_audit": route_owner_readiness,
            "phase5_completion_readiness_audit": phase5_completion,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "template_tree_index": template_tree,
            "template_usage_guide": template_usage,
            "packet_examples": packet_examples_checks,
            "batch_a_packet_helper": batch_a_packet_helper,
            "remaining_flow_current": remaining_flow_current,
            "full_replacement_current_plan_partial_progress": (
                full_replacement_current_plan_partial_progress
            ),
        },
        "remaining_flow_current": remaining_flow_current,
        "full_replacement_current_plan_partial_progress": (
            full_replacement_current_plan_partial_progress
        ),
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether the backend-rust remaining-flow plan stays explicit and "
            "non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        remaining_flow_ralplan=_read(resolve_repo_overlay(REMAINING_FLOW_RALPLAN)),
        remaining_flow_prd=_read(resolve_repo_overlay(REMAINING_FLOW_PRD)),
        remaining_flow_test_spec=_read(resolve_repo_overlay(REMAINING_FLOW_TEST_SPEC)),
        route_owner_artifact_readiness_audit=_read(
            repo_path(ROUTE_OWNER_ARTIFACT_READINESS_AUDIT)
        ),
        phase5_completion_readiness_audit=_read(
            repo_path(PHASE5_COMPLETION_READINESS_AUDIT)
        ),
        backend_rust_readme=_read(repo_path(BACKEND_RUST_README)),
        verification_evidence=_read(repo_path(VERIFICATION_EVIDENCE)),
        template_tree_index=_read(repo_path(TEMPLATE_TREE_INDEX)),
        template_usage_guide=_read(repo_path(TEMPLATE_USAGE_GUIDE)),
        packet_examples=_read(repo_path(PACKET_EXAMPLES)),
        batch_a_packet_helper_script=_read(repo_path(BATCH_A_PACKET_HELPER)),
        remaining_flow_summary=_read_json_if_exists(
            repo_path(REMAINING_FLOW_PLAN_CURRENT_SUMMARY)
        ),
        full_replacement_current_plan_summary=_read_json_if_exists(
            repo_path(FULL_REPLACEMENT_CURRENT_PLAN_PARTIAL_PROGRESS_SUMMARY)
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[remaining-flow-plan-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["remaining_flow_plan_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
