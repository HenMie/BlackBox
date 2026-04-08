#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
PHASE5_BLOCKERS = REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
REMAINING_FLOW_RALPLAN = (
    REPO_ROOT / ".omx/plans/ralplan-backend-rust-full-replacement-remaining-flow-20260331.md"
)
REMAINING_FLOW_PRD = (
    REPO_ROOT / ".omx/plans/prd-backend-rust-full-replacement-remaining-flow-execution.md"
)
REMAINING_FLOW_TEST_SPEC = (
    REPO_ROOT / ".omx/plans/test-spec-backend-rust-full-replacement-remaining-flow-execution.md"
)
REMAINING_FLOW_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_remaining_flow_plan_truth.py"


def now_utc_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ensure_artifact_dir(path: Path | None) -> Path:
    if path is not None:
        artifact_dir = path if path.is_absolute() else (REPO_ROOT / path)
        artifact_dir = artifact_dir.resolve()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        return artifact_dir
    artifact_dir = (
        REPO_ROOT / ".omx" / "artifacts" / f"backend-rust-phase-e-g-gap-truth-{now_utc_compact()}"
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


def audit_phase_e_gap_sources(blockers: str, ralplan: str, verification: str) -> dict[str, bool]:
    blockers_rows = _table_rows(blockers, "## Current blocker matrix")
    storage_row = next(
        row for row in blockers_rows if row["Blocker"] == "Storage / artifact ownership still remains Python"
    )
    normalized_ralplan = _normalize(ralplan)
    cleanup_truth = _normalize(_section(verification, "## Cleanup-authority truth audit"))
    storage_approval = _normalize(_section(verification, "## Storage approval-readiness truth audit"))
    return {
        "phase_e_still_blocked_by_python_storage_owner": _has_all(
            storage_row["Current ownership truth"],
            "Uploads, backups, exports, restore side effects, and cleanup authority are still Python-owned even though mixed old/new compatibility evidence now exists",
        ) and _has_all(
            storage_row["Why Phase 5 is still blocked"],
            "Python still owns discoverability, archive layout, restore safety, cleanup, and public `/api/v1/data` route authority for storage-backed artifacts",
        ),
        "phase_e_exit_conditions_still_unmet": _has_all(
            normalized_ralplan,
            "### Phase E — Storage / artifact ownership handoff",
            "Python rollback 后仍能发现、读取、下载、恢复 Rust-produced artifacts。",
            "old cleaner disablement proof 完整。",
            "cleanup authority 单链明确。",
        ) and _has_all(
            cleanup_truth,
            "old-cleaner disablement remains a missing future proof",
            "does **not** prove cleanup-handoff / old-cleaner-disablement proof completion",
        ) and _has_all(
            storage_approval,
            "approval-ready plus approver-pending state",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove external approver sign-off",
        ),
    }


def audit_phase_g_gap_sources(blockers: str, ralplan: str, prd: str, test_spec: str) -> dict[str, bool]:
    blocker_matrix = _normalize(_section(blockers, "## Current blocker matrix"))
    normalized_ralplan = _normalize(ralplan)
    normalized_prd = _normalize(prd)
    normalized_test_spec = _normalize(test_spec)
    return {
        "phase_g_still_blocked_by_open_phase5_blockers": _has_all(
            blocker_matrix,
            "Broad public `/api` route ownership still lands on Python",
            "Job runtime and scheduler ownership still remain partly Python",
            "Storage / artifact ownership still remains Python",
            "Approval and shadow-review gates remain open",
        ) and _has_all(
            normalized_ralplan,
            "### Phase G — Python retirement / Phase 5 decommission（最后单 owner 收尾）",
            "`phase5-decommission-blockers-20260329.md` 中 blocker 全部关闭",
            "public `/api` 已切到 Rust",
            "job runtime / scheduler 已迁完",
            "storage / artifact owner 已迁完",
            "approval/review gates 已关闭",
        ),
        "phase_g_remains_future_acceptance_only": _has_all(
            normalized_prd,
            "它不证明 broad public `/api` cutover、storage / artifact ownership handoff、或 Python retirement 已经发生。",
        ) and _has_all(
            normalized_test_spec,
            "这份 test spec 只定义 remaining-flow 后续执行必须满足的验收条件，不是阶段完成证明。",
            "最终 Phase G 完成时：Python backend / TaskIQ runtime / auth fallback / cleanup authority 全部退役",
            "它不证明 broad public `/api` cutover、storage/artifact ownership handoff、或 Python retirement 已发生。",
        ),
    }


def build_phase_e_missing_primitives() -> list[dict[str, str]]:
    return [
        {
            "id": "python_storage_owner_still_active",
            "current_repo_truth": "Uploads, backups, exports, restore side effects, and cleanup authority are still Python-owned.",
        },
        {
            "id": "rollback_discoverability_after_real_handoff_not_proven",
            "current_repo_truth": "Repo only proves compatibility support and Python-owned cleanup truth; it does not prove a post-handoff rollback without duplicate deletion.",
        },
        {
            "id": "old_cleaner_disablement_proof_missing",
            "current_repo_truth": "Verification evidence still calls old-cleaner disablement a missing future proof.",
        },
        {
            "id": "cleanup_authority_single_chain_not_transferred",
            "current_repo_truth": "Cleanup authority remains a Python-owned stop line rather than a Rust-owned handoff.",
        },
        {
            "id": "external_storage_signoff_missing",
            "current_repo_truth": "Storage migration remains approval-ready plus approver-pending, not signed off.",
        },
    ]


def build_phase_g_missing_primitives() -> list[dict[str, str]]:
    return [
        {
            "id": "broad_public_api_still_python_default",
            "current_repo_truth": "Broad public `/api` route ownership still lands on Python.",
        },
        {
            "id": "job_runtime_scheduler_still_partly_python",
            "current_repo_truth": "TaskIQ broker discovery, scheduler execution, and multiple worker domains still remain Python-owned.",
        },
        {
            "id": "storage_artifact_owner_not_migrated",
            "current_repo_truth": "Storage / artifact ownership still remains Python.",
        },
        {
            "id": "approval_review_gates_still_open",
            "current_repo_truth": "Required route-owner, job/runtime, storage, and shadow sample review sign-offs are still unchecked.",
        },
        {
            "id": "python_retirement_is_future_acceptance_only",
            "current_repo_truth": "Remaining-flow PRD/test spec describe Python retirement as a future terminal acceptance state, not a current fact.",
        },
    ]


def build_summary(
    *,
    phase5_blockers: str,
    verification_evidence: str,
    remaining_flow_ralplan: str,
    remaining_flow_prd: str,
    remaining_flow_test_spec: str,
    remaining_flow_audit: str,
) -> dict[str, Any]:
    phase_e = audit_phase_e_gap_sources(phase5_blockers, remaining_flow_ralplan, verification_evidence)
    phase_g = audit_phase_g_gap_sources(phase5_blockers, remaining_flow_ralplan, remaining_flow_prd, remaining_flow_test_spec)
    remaining_flow_audit_ready = _has_all(
        _normalize(remaining_flow_audit),
        "does **not** prove storage/artifact ownership handoff",
        "does **not** prove Python retirement",
        "approval-first planning truth only",
    )

    stop_line = {
        "phase_e_gap_sources_ready": all(phase_e.values()),
        "phase_g_gap_sources_ready": all(phase_g.values()),
        "remaining_flow_audit_ready": remaining_flow_audit_ready,
    }
    stop_line["phase_e_g_gap_truth_ready"] = all(stop_line.values())

    summary = {
        "files": {
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "remaining_flow_ralplan": display_path(REMAINING_FLOW_RALPLAN),
            "remaining_flow_prd": display_path(REMAINING_FLOW_PRD),
            "remaining_flow_test_spec": display_path(REMAINING_FLOW_TEST_SPEC),
            "remaining_flow_audit": display_path(REMAINING_FLOW_AUDIT),
        },
        "checks": {
            "phase_e": phase_e,
            "phase_g": phase_g,
            "remaining_flow_audit_ready": remaining_flow_audit_ready,
        },
        "stop_line": stop_line,
        "phase_e_missing_primitives": build_phase_e_missing_primitives(),
        "phase_g_missing_primitives": build_phase_g_missing_primitives(),
        "conclusion": (
            "Phase E and Phase G remain blocked by explicit repo-backed prerequisites only; this audit reports exact missing primitives and does not claim storage handoff, broad public cutover, or Python retirement."
            if stop_line["phase_e_g_gap_truth_ready"]
            else "Phase E/G gap truth drifted across the current repo-backed sources."
        ),
    }
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit exact still-missing Phase E / Phase G prerequisites from current repo truth."
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        phase5_blockers=_read(PHASE5_BLOCKERS),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        remaining_flow_ralplan=_read(REMAINING_FLOW_RALPLAN),
        remaining_flow_prd=_read(REMAINING_FLOW_PRD),
        remaining_flow_test_spec=_read(REMAINING_FLOW_TEST_SPEC),
        remaining_flow_audit=_read(REMAINING_FLOW_AUDIT),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(f"[phase-e-g-gap-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(json.dumps(summary["phase_e_missing_primitives"], indent=2, ensure_ascii=False))
    print(json.dumps(summary["phase_g_missing_primitives"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["phase_e_g_gap_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
