#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
PHASE_E_EXECUTION_BOARD = (
    REPO_ROOT / "docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md"
)
IMPLEMENTATION_PLAN = (
    REPO_ROOT / "docs/backend-rust/p5-storage-artifact-handoff-implementation-plan-20260409.md"
)
INVENTORY_BOARD = (
    REPO_ROOT / "docs/backend-rust/p5-storage-artifact-inventory-board-20260409.md"
)
BATCH_A_APPENDIX = (
    REPO_ROOT / "docs/backend-rust/p5-storage-artifact-batch-a-exports-backups-20260409.md"
)
BATCH_A_COMMAND_BOARD = (
    REPO_ROOT / "docs/backend-rust/p5-storage-artifact-batch-a-evidence-command-board-20260409.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
PHASE_E_BATCH_A_PLAN_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/phase-e-batch-a-plan-truth-current/summary.json"
)

PHASE_E_BATCH_A_STOP_LINE_KEYS = [
    "phase_e_execution_board_ready",
    "implementation_plan_ready",
    "inventory_board_ready",
    "batch_a_appendix_ready",
    "batch_a_command_board_ready",
    "readme_ready",
    "verification_evidence_ready",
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
        / f"backend-rust-phase-e-batch-a-plan-truth-{now_utc_compact()}"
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


def _numbered_item_containing(markdown: str, item_id: str, needle: str) -> str:
    lines = markdown.splitlines()
    marker = f"{item_id}."
    starts = [idx for idx, line in enumerate(lines) if line.startswith(marker)]
    for start in starts:
        end = len(lines)
        for idx in range(start + 1, len(lines)):
            line = lines[idx]
            if line and line[0].isdigit() and "." in line.split(maxsplit=1)[0]:
                end = idx
                break
        item = "\n".join(lines[start:end])
        if needle in item:
            return item
    return ""


def audit_implementation_plan(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    nonclaims = _normalize(_section(content, "## Non-claims"))
    return {
        "keeps_phase_e_scope_and_five_primitives_explicit": _has_all(
            normalized,
            "Turn the current Phase E / P5 blocker truth into an executable implementation board.",
            "new_owner_writes_every_artifact_class",
            "old_owner_stops_creating_new_artifacts",
            "old_cleanup_path_disabled",
            "rollback_discoverability_after_real_handoff",
            "external_storage_signoff_verdict",
            "This plan covers Phase E only:",
            "uploads",
            "exports",
            "backups",
            "restores",
            "cleanup authority",
            "truthful artifact-worker published baseline/rollback pair `v0.2.12` / `v0.2.13` now covers `blackbox-rust-export-worker` / `blackbox-rust-backup-worker`",
            "published release tags and per-unit Docker manifests are both present for the audited set",
            "published-tag restart drill now proves image-tag rollback across `blackbox-rust-export-worker` / `blackbox-rust-backup-worker` on that released pair",
        ),
        "keeps_workstream_order_and_batching_explicit": _has_all(
            normalized,
            "Workstream 1 — Artifact inventory freeze",
            "Workstream 2 — Rust write proof by artifact class",
            "Workstream 3 — Old owner stop-writing proof",
            "Workstream 4 — Cleanup disablement proof",
            "Workstream 5 — Real rollback discoverability drill",
            "Workstream 6 — External storage sign-off closeout",
            "Batch A — Lowest-risk artifact classes first",
            "exports",
            "backups",
            "Batch B — Read / restore sensitive flows",
            "restores",
            "uploads / media",
            "Batch C — Cleanup authority last",
            "must not move before mixed old/new artifact drill truth",
        ),
        "keeps_plan_nonclaims_explicit": _has_all(
            nonclaims,
            "**not** storage / artifact ownership handoff",
            "**not** cleanup-handoff completion",
            "**not** broad public `/api` cutover",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_phase_e_execution_board(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_export_current_truth_below_shipped_owner_flip_claims": _has_all(
            normalized,
            "Export write (trigger/archive)",
            "已有 internal/runtime + public trigger/download contract，POST shipped owner 已切，download/file-serving 已切到 Rust；storage/artifact owner 仍未切",
            "`rust/crates/api-shell/src/public_api/mod.rs` 已有 public `POST /api/v1/data/export` + `GET /api/v1/data/export/{job_id}/download` contract，且 gateway exact-match public `POST /api/v1/data/export` 已切到 Rust",
            "`rust/crates/api-shell/src/public_api/backup.rs` 已有 trigger + download handler，且 gateway download/file-serving handoff 已切到 Rust，但 storage/artifact handoff 仍未完成",
            "Python 独占完整链：`trigger_export -> export_user_task -> _export_user_data -> _write_archive -> _uploads_dir`",
        ),
        "keeps_e1_repo_side_done_vs_live_remaining_split_explicit": _has_all(
            normalized,
            "#### E1: Export writer Rust live-proof progression",
            "**当前 repo-side 已有**：",
            "Rust export write domain / runtime primitive 已在 `candidate_write.rs` + `app.rs` 落地",
            "Rust public `POST /api/v1/data/export` + `GET /api/v1/data/export/{job_id}/download` contract 已落地",
            "export list / job-status / download-ready public-read shape 已有 repo-side parity proof",
            "separate rollback-supplement Rust-produced export job/list/download 均返回 200",
            "separate rollback-supplement Rust-produced backup job/list/restore trigger 均返回 200",
            "**仍必须完成**：",
            "gateway exact-match public `POST /api/v1/data/export` traffic owner flip（shipped path）已记录，仍需保持 rollback target explicit",
            "`GET /api/v1/data/export/{job_id}/download` owner-flip 已记录；继续把 storage/artifact handoff、Python stop-writing proof、rollback discoverability 保持为显式 non-claim stop-line",
            "complete Rust replacement for `trigger_export -> export_user_task -> _export_user_data -> _write_archive -> _uploads_dir` on the shipped public path",
            "该 proof 本身仍 **不等于** full storage/artifact handoff；后两者仍需 rollback discoverability 证据",
        ),
    }


def audit_inventory_board(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    nonclaims = _normalize(_section(content, "## Non-claims"))
    return {
        "keeps_per_artifact_owner_rows_explicit": _has_all(
            normalized,
            "current owner",
            "target owner",
            "rollback target",
            "Required evidence before handoff claim",
            "Current blocker state",
            "Exports (`storage/exports/<user_id>/`, export jobs, public-read listing)",
            "truthful artifact-worker published baseline/rollback target for `blackbox-rust-export-worker`",
            "truthful artifact-worker published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-export-worker`",
            "Backups (`storage/backups/<user_id>/`, archive creation/listing)",
            "truthful artifact-worker published baseline/rollback target for `blackbox-rust-backup-worker`",
            "truthful artifact-worker published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-backup-worker`",
            "Restores (stage-and-swap, upload extraction, restore side effects)",
            "Uploads / media (`storage/uploads/<user_id>/...`, media path semantics)",
            "Cleanup authority (`cleanup_old_backups_if_enabled`, `cleanup_old_exports_if_enabled`, old cleaner path)",
            "blocked by all 5 blocker primitives",
        ),
        "keeps_batch_sequence_and_checklist_explicit": _has_all(
            normalized,
            "Batch A — exports + backups",
            "Batch B — restores + uploads/media",
            "Batch C — cleanup authority",
            "Rust write proof exists",
            "Python stop-writing proof exists",
            "rollback target remains explicit",
            "rollback discoverability evidence exists for that class",
            "external storage verdict does not contradict the handoff",
            "keep cleanup authority out of the first live owner flip attempt",
        ),
        "keeps_inventory_nonclaims_explicit": _has_all(
            nonclaims,
            "**not** storage / artifact ownership handoff",
            "**not** cleanup-handoff completion",
            "**not** broad public `/api` cutover",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_batch_a_appendix(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    nonclaims = _normalize(_section(content, "## Non-claims"))
    return {
        "keeps_exports_backups_freeze_and_existing_evidence_boundaries": _has_all(
            normalized,
            "This appendix covers only:",
            "exports",
            "backups",
            "acceptable Rust write proof",
            "acceptable Python stop-writing proof",
            "acceptable rollback discoverability proof",
            "mixed old/new compatibility drill",
            "does **not** prove Rust is the live write owner",
            "narrow backup public-read live rollback drill",
            "repo-side public Rust trigger + download contract exists for `POST /api/v1/data/export` and `GET /api/v1/data/export/{job_id}/download`, and shipped exact-match trigger + download ownership is now Rust while storage/artifact ownership still remains Python",
            "does **not** prove Python stop-writing proof, full storage/artifact handoff, or rollback discoverability after a real handoff",
            "does **not** prove export/backup write handoff",
        ),
        "keeps_batch_a_requirements_and_stop_lines_explicit": _has_all(
            normalized,
            "Rust write proof",
            "Python stop-writing proof",
            "rollback target explicit",
            "rollback discoverability proof",
            "external sign-off",
            "truthful published baseline/rollback pair for `blackbox-rust-export-worker`",
            "truthful published baseline/rollback pair for `blackbox-rust-backup-worker`",
            "Batch A must still stop if any of these are true:",
            "Rust proof remains repo-local probe parity only and does not include live shipped-worker production artifacts",
            "artifact-worker published baseline/rollback pair `v0.2.12` / `v0.2.13` is now closed for `blackbox-rust-export-worker` / `blackbox-rust-backup-worker`, but live shipped-worker Rust write proof remains required",
            "external storage verdict is still pending",
            "cleanup authority would need to move early to make Batch A look complete",
            "Until then, Batch A remains planning + evidence-prep truth only.",
        ),
        "keeps_batch_a_nonclaims_explicit": _has_all(
            nonclaims,
            "**not** export ownership handoff",
            "**not** backup ownership handoff",
            "**not** full storage/artifact handoff",
            "**not** cleanup authority handoff",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_command_board(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    nonclaims = _normalize(_section(content, "## Non-claims"))
    return {
        "keeps_command_categories_and_artifact_shapes_explicit": _has_all(
            normalized,
            "Rust write proof — exports",
            "Rust write proof — backups",
            "Python stop-writing proof",
            "Rollback target proof",
            "Rollback discoverability proof after real handoff",
            "trigger a Rust-side export artifact creation path",
            "capture produced artifact path under `storage/exports/<user_id>/...`",
            "trigger a Rust-side backup archive creation path",
            "capture produced artifact path under `storage/backups/<user_id>/...`",
            "capture pre-switch Python producer state for exports/backups",
            "perform rollback to Python target",
            "verify Python can still discover/list/read the Rust-produced export/backups",
            "repo-side public trigger/download contract presence only",
        ),
        "keeps_batch_a_acceptance_and_missing_primitives_explicit": _has_all(
            normalized,
            "Batch A evidence collection is only candidate-ready when all checks below are true for both exports and backups:",
            "Rust write proof exists",
            "export/backup shipped-path claim is backed by a truthful artifact-worker published baseline/rollback pair",
            "Python stop-writing proof exists",
            "rollback target is explicit and operator-runnable",
            "rollback discoverability proof exists after real handoff",
            "external storage sign-off does not remain pending for the claimed transfer",
            "`new_owner_writes_every_artifact_class` = missing",
            "`artifact_worker_published_baseline_rollback_target` = closed for export/backup shipped-path claims via `v0.2.12` / `v0.2.13` published releases plus the published-tag restart drill",
            "`old_owner_stops_creating_new_artifacts` = missing",
            "`rollback_discoverability_after_real_handoff` = missing",
            "`external_storage_signoff_verdict` = missing",
            "`old_cleanup_path_disabled`",
        ),
        "keeps_command_board_nonclaims_explicit": _has_all(
            nonclaims,
            "**not** Rust write proof itself",
            "**not** Python stop-writing proof itself",
            "**not** rollback discoverability proof itself",
            "**not** storage/artifact ownership handoff",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    direct_index_entry = _normalize(
        _numbered_item_containing(
            content,
            "37ea",
            "`audit_backend_rust_phase_e_batch_a_plan_truth.py`",
        )
    )
    return {
        "indexes_phase_e_batch_a_plan_truth_audit": _has_all(
            direct_index_entry,
            "`audit_backend_rust_phase_e_batch_a_plan_truth.py`",
            "`phase-e-storage-artifact-handoff-execution-board-20260411.md`",
            "`p5-storage-artifact-handoff-implementation-plan-20260409.md`",
            "`p5-storage-artifact-inventory-board-20260409.md`",
            "`p5-storage-artifact-batch-a-exports-backups-20260409.md`",
            "`p5-storage-artifact-batch-a-evidence-command-board-20260409.md`",
            "Phase E planning / evidence-prep truth only",
            "per-artifact owner freeze",
            "exports + backups first batch",
            "already-landed exact-match public Rust export trigger/download ingress split",
            "archive/storage handoff claims",
            "truthful artifact-worker published baseline/rollback pair `v0.2.12` / `v0.2.13` now covers",
            "`blackbox-rust-export-worker` / `blackbox-rust-backup-worker`",
            "published release tags and per-unit Docker manifests are both present for the audited set",
            "published-tag restart drill now proves image-tag rollback across those artifact-worker services",
            "real Rust write proof",
            "Python stop-writing proof",
            "rollback discoverability after real handoff",
            "external storage sign-off",
        ),
        "keeps_phase_e_batch_a_nonclaims_explicit": _has_all(
            normalized,
            "The Phase E / Batch A plan truth audit is **not** storage/artifact ownership handoff",
            "**not** cleanup-handoff completion",
            "**not** broad public `/api` cutover",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Phase E / Batch A plan truth audit")
    normalized = _normalize(section)
    return {
        "indexes_phase_e_batch_a_plan_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_phase_e_batch_a_plan_truth.py --artifacts-dir .omx/artifacts/phase-e-batch-a-plan-truth-audit",
            "phase-e-storage-artifact-handoff-execution-board-20260411.md",
            "p5-storage-artifact-handoff-implementation-plan-20260409.md",
            "p5-storage-artifact-inventory-board-20260409.md",
            "p5-storage-artifact-batch-a-exports-backups-20260409.md",
            "p5-storage-artifact-batch-a-evidence-command-board-20260409.md",
            "Phase E planning / evidence-prep truth only",
            "per-artifact owner freeze",
            "exports + backups first batch",
            "truthful artifact-worker published baseline/rollback pair `v0.2.12` / `v0.2.13` now covers `blackbox-rust-export-worker`",
            "`blackbox-rust-backup-worker`",
            "published-tag restart drill now proves image-tag rollback across `rust-export-worker-runtime` / `rust-backup-worker-runtime` release targets",
            "real Rust write proof",
            "Python stop-writing proof",
            "rollback discoverability after real handoff",
            "external storage sign-off",
            "separate rollback-supplement artifacts rather than the same artifacts as the local live proof bundles",
        ),
        "keeps_phase_e_batch_a_verification_nonclaims_explicit": _has_all(
            section,
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove cleanup-handoff completion",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }


def phase_e_batch_a_current_summary_gates(
    batch_a_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not batch_a_summary:
        return {
            "phase_e_batch_a_current_summary_ready": False,
            "current_stop_line_ready": False,
            "current_source_gates_preserved": False,
            "current_nonclaims_preserved": False,
        }

    stop_line = batch_a_summary.get("stop_line", {})
    checks = batch_a_summary.get("checks", {})
    readme_checks = (
        checks.get("backend_rust_readme", {}) if isinstance(checks, dict) else {}
    )
    verification_checks = (
        checks.get("verification_evidence", {}) if isinstance(checks, dict) else {}
    )
    conclusion = batch_a_summary.get("conclusion", "")

    current_stop_line_ready = (
        isinstance(stop_line, dict)
        and stop_line.get("phase_e_batch_a_plan_truth_ready") is True
    )
    current_source_gates_preserved = (
        isinstance(stop_line, dict)
        and all(stop_line.get(key) is True for key in PHASE_E_BATCH_A_STOP_LINE_KEYS)
    )
    current_nonclaims_preserved = (
        isinstance(readme_checks, dict)
        and readme_checks.get("keeps_phase_e_batch_a_nonclaims_explicit") is True
        and isinstance(verification_checks, dict)
        and verification_checks.get(
            "keeps_phase_e_batch_a_verification_nonclaims_explicit"
        )
        is True
        and isinstance(conclusion, str)
        and "planning / evidence-prep truth only" in conclusion
        and "future closure work rather than completed handoff" in conclusion
    )
    current_ready = (
        current_stop_line_ready
        and current_source_gates_preserved
        and current_nonclaims_preserved
    )
    return {
        "phase_e_batch_a_current_summary_ready": current_ready,
        "current_stop_line_ready": current_stop_line_ready,
        "current_source_gates_preserved": current_source_gates_preserved,
        "current_nonclaims_preserved": current_nonclaims_preserved,
    }


def build_summary(
    *,
    phase_e_execution_board: str,
    implementation_plan: str,
    inventory_board: str,
    batch_a_appendix: str,
    batch_a_command_board: str,
    backend_rust_readme: str,
    verification_evidence: str,
    phase_e_batch_a_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    execution_board = audit_phase_e_execution_board(phase_e_execution_board)
    plan = audit_implementation_plan(implementation_plan)
    inventory = audit_inventory_board(inventory_board)
    appendix = audit_batch_a_appendix(batch_a_appendix)
    command_board = audit_command_board(batch_a_command_board)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    phase_e_batch_a_current = phase_e_batch_a_current_summary_gates(
        phase_e_batch_a_summary
    )

    stop_line = {
        "phase_e_execution_board_ready": all(execution_board.values()),
        "implementation_plan_ready": all(plan.values()),
        "inventory_board_ready": all(inventory.values()),
        "batch_a_appendix_ready": all(appendix.values()),
        "batch_a_command_board_ready": all(command_board.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["phase_e_batch_a_plan_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name for name, ok in stop_line.items() if name != "phase_e_batch_a_plan_truth_ready" and not ok
    ]
    if stop_line["phase_e_batch_a_plan_truth_ready"]:
        conclusion = (
            "Phase E / Batch A plan truth is now explicit and executable across the implementation plan, "
            "inventory board, Batch A appendix, command board, README index, and verification map. "
            "The repo keeps this lane grounded as planning / evidence-prep truth only: per-artifact owner freeze, "
            "exports + backups first batch, real Rust write proof, Python stop-writing proof, rollback discoverability "
            "after real handoff, and external storage sign-off all remain future closure work rather than completed handoff."
        )
    else:
        conclusion = (
            "Phase E / Batch A plan truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "phase_e_execution_board": display_path(PHASE_E_EXECUTION_BOARD),
            "implementation_plan": display_path(IMPLEMENTATION_PLAN),
            "inventory_board": display_path(INVENTORY_BOARD),
            "batch_a_appendix": display_path(BATCH_A_APPENDIX),
            "batch_a_command_board": display_path(BATCH_A_COMMAND_BOARD),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "phase_e_batch_a_plan_current_summary": display_path(
                PHASE_E_BATCH_A_PLAN_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "phase_e_execution_board": execution_board,
            "implementation_plan": plan,
            "inventory_board": inventory,
            "batch_a_appendix": appendix,
            "batch_a_command_board": command_board,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "phase_e_batch_a_current": phase_e_batch_a_current,
        },
        "phase_e_batch_a_current": phase_e_batch_a_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether the Phase E / Batch A storage handoff planning artifacts stay explicit and non-overclaiming."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        phase_e_execution_board=_read(PHASE_E_EXECUTION_BOARD),
        implementation_plan=_read(IMPLEMENTATION_PLAN),
        inventory_board=_read(INVENTORY_BOARD),
        batch_a_appendix=_read(BATCH_A_APPENDIX),
        batch_a_command_board=_read(BATCH_A_COMMAND_BOARD),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        phase_e_batch_a_summary=_read_json_if_exists(
            PHASE_E_BATCH_A_PLAN_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[phase-e-batch-a-plan-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["phase_e_batch_a_plan_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
