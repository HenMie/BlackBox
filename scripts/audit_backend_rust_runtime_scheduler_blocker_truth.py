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
MEMORY_REBUILD_PHASE_C_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_memory_rebuild_phase_c_truth.py"
)
BACKUP_CREATION_CRON_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_backup_creation_cron_owner_truth.py"
)
MOMENTS_DIARY_CRON_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_moments_diary_cron_owner_truth.py"
)
TABLE_FILL_AUTO_FILL_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_table_fill_auto_fill_owner_truth.py"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"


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
        / f"backend-rust-runtime-scheduler-blocker-truth-{now_utc_compact()}"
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


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    truthful_statement = _normalize(_section(content, "## Truthful current statement"))
    matrix_rows = _table_rows(content, "## Current blocker matrix")
    runtime_row = next(
        row
        for row in matrix_rows
        if row["Blocker"]
        == "Job runtime and scheduler ownership still remain partly Python"
    )
    return {
        "indexes_runtime_scheduler_blocker_subaudits": _has_all(
            runtime_row["Exact repo evidence"],
            "backend/app/taskiq_broker.py",
            "backend/app/taskiq_scheduler.py",
            "backend/app/routers/memory.py",
            "backend/app/services/memory_rebuild.py",
            "rust/crates/api-shell/src/candidate_write.rs",
            "docs/backend-rust/job-semantics-adr-template.md",
            "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md",
            "scripts/audit_backend_rust_memory_rebuild_phase_c_truth.py",
            "scripts/audit_backend_rust_backup_creation_cron_owner_truth.py",
            "scripts/audit_backend_rust_moments_diary_cron_owner_truth.py",
            "scripts/audit_backend_rust_table_fill_auto_fill_owner_truth.py",
            "scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py",
        ),
        "keeps_runtime_scheduler_blocker_pending_only": _has_all(
            runtime_row["Current ownership truth"],
            "TaskIQ broker discovery, scheduler execution, and multiple worker task domains still run through Python",
            "Phase C now records that `memory_rebuild_runtime` now has a Rust-owned vectors lane plus Rust internal read/control-plane parity for provider/model/prompt/conversation domains",
            "backup creation / cron",
            "moments/diary scheduled execution",
            "`table_fill` / `all`",
            "scheduler ownership",
            "broad public memory route ownership still remain Python-owned",
        )
        and _has_all(
            runtime_row["Why Phase 5 is still blocked"],
            "Python still owns real queue/runtime semantics for non-migrated domains, so removing it would orphan active job domains",
            "landed Phase C read/control-plane slices do not change public runtime ownership",
            "backup creation / cron, moments/diary scheduled execution, `table_fill` / auto-fill orchestration, scheduler ownership, and broader job-runtime/scheduler ownership remain on Python",
        )
        and _has_all(
            truthful_statement,
            "The job-runtime/scheduler blocker now points back to executable Phase C memory-runtime / internal-read parity truth plus backup creation / cron, moments/diary cron, and table-fill / auto-fill owner-boundary audits instead of a single prose-only runtime blocker summary.",
            "The job-runtime/scheduler blocker now also points back to executable `scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py` consistency audit only: it keeps the landed Phase C memory-runtime / internal-read parity, backup creation / cron, moments/diary cron, and table-fill / auto-fill blocker wording synchronized across the blocker matrix, sub-audits, README, and verification map, and does not by itself directly prove live runtime ownership in broker, scheduler, or worker implementation files.",
            "The landed Phase C slices still stay boundary-limited; backup creation runtime, moments/diary scheduled execution, table-fill / auto-fill orchestration, and broader scheduler/runtime ownership remain Python-owned.",
        )
        and _has_all(
            normalized,
            "This artifact does **not** approve Phase 5 decommission.",
            "completed Phase 5 Python decommission",
        ),
    }


def audit_memory_rebuild_phase_c_audit(content: str) -> dict[str, bool]:
    return {
        "keeps_memory_rebuild_lane_narrow": _has_all(
            content,
            '"Memory rebuild Phase C truth is now explicit and executable across "',
            "Full `memory_rebuild_runtime` ",
            '"handoff, broad public `/api/v1/memory` cutover, storage/artifact "',
            '"handoff, and Python retirement remain outside the current scope."',
        )
    }


def audit_backup_creation_cron_audit(content: str) -> dict[str, bool]:
    return {
        "keeps_backup_creation_cron_lane_python_owned": _has_all(
            content,
            '"Backup creation / cron owner-boundary truth is explicit and executable "',
            '"exact-match public backup trigger plus candidate_write cron producer "',
            '"delegation can land on Rust, backup_cron_schedule.rs can materialize "',
            '"the lease-gated dispatch helper only allows candidate dispatch after "',
            '"an acquired scheduler lease decision, the cron branch validates Rust "',
            '"start response identity before reporting success, the default-on "',
            '"PYTHON_BACKUP_CRON_ENABLED gate provides a future old-emitter "',
            '"stop-writing control surface, the scheduler owner-flip guard requires "',
            '"job-semantics approval, live scheduler uniqueness proof, "',
            '"old-emitter shutdown proof, no-dual-scheduler evidence, rollback "',
            '"behavior, in-flight duplicate policy, and Python rollback target "',
            '"verification before any serial scheduler owner flip, and backup artifact "',
            '"creation/cleanup/storage ownership, "',
            '"production scheduler integration, and Python retirement remain out of "',
            '"scope until a later handoff."',
            '"The backup creation / cron owner-boundary truth audit is **not** backup runtime migration to Rust"',
            '"**not** backup artifact ownership handoff"',
            '"**not** scheduler owner transfer"',
            '"does **not** prove old-emitter shutdown"',
        )
    }


def audit_moments_diary_cron_audit(content: str) -> dict[str, bool]:
    return {
        "keeps_moments_diary_cron_lane_python_owned": _has_all(
            content,
            '"Moments/diary cron owner-boundary truth is explicit and executable "',
            '"stop-line, README index, and verification map. The repo keeps public "',
            '"diary/moments generation/write traffic, cron evaluation, "',
            '"auto-post/auto-generation semantics, and scheduler ownership on Python "',
            '"while default-on Python moments/diary cron gates provide future "',
            '"old-emitter stop-writing control surfaces, and "',
            '"moments_diary_cron_schedule.rs can only materialize candidate "',
            '"dispatch inputs plus scheduler lease input, and the lease-gated "',
            '"dispatch helper only allows candidate dispatch after an acquired "',
            '"scheduler lease decision; the scheduler owner-flip guard requires "',
            '"job-semantics approval, live scheduler uniqueness proof, "',
            '"old-emitter shutdown proof, no-dual-scheduler evidence, rollback "',
            '"behavior, in-flight duplicate policy, and Python rollback target "',
            '"verification before any serial scheduler owner flip; any Rust cron-runtime handoff remains out "',
            '"of scope."',
            '"The moments/diary cron owner-boundary truth audit is **not** moments cron runtime migration to Rust"',
            '"**not** auto-post or auto-generation handoff"',
            '"does **not** prove old-emitter shutdown"',
        )
    }


def audit_table_fill_auto_fill_audit(content: str) -> dict[str, bool]:
    return {
        "keeps_table_fill_auto_fill_lane_python_owned": _has_all(
            content,
            '"Table-fill / auto-fill orchestration owner-boundary truth is explicit "',
            '"verification map. The repo keeps table-fill application, auto-fill "',
            '"orchestration, and finalize follow-up on Python while Rust still owns "',
            '"only the approved generate-adjacent/text-execute primitives."',
            '"The table-fill / auto-fill orchestration owner-boundary truth audit is **not** Rust table-fill application migration"',
            '"**not** scheduler, schema, or storage owner handoff"',
        )
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_runtime_scheduler_blocker_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_runtime_scheduler_blocker_truth.py`",
            "`phase5-decommission-blockers-20260329.md`",
            "`audit_backend_rust_memory_rebuild_phase_c_truth.py`",
            "`audit_backend_rust_backup_creation_cron_owner_truth.py`",
            "`audit_backend_rust_moments_diary_cron_owner_truth.py`",
            "`audit_backend_rust_table_fill_auto_fill_owner_truth.py`",
            "job-runtime/scheduler blocker wording stays synchronized as aggregated still-Python-owned runtime/scheduler stop-line guidance rather than drifting into full runtime/scheduler handoff, direct live broker/scheduler/worker ownership proof, Phase 5 decommission, or Python retirement claims.",
        ),
        "keeps_runtime_scheduler_blocker_nonclaims_explicit": _has_all(
            normalized,
            "The runtime/scheduler blocker truth audit is **not** full runtime/scheduler handoff",
            "**not** backup runtime migration to Rust",
            "**not** moments/diary cron runtime migration to Rust",
            "**not** Rust table-fill / auto-fill orchestration migration",
            "**not** direct live broker/scheduler/worker ownership proof",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Runtime/scheduler blocker truth audit")
    normalized = _normalize(section)
    return {
        "indexes_runtime_scheduler_blocker_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py --artifacts-dir .omx/artifacts/runtime-scheduler-blocker-truth-audit",
            "phase5-decommission-blockers-20260329.md",
            "audit_backend_rust_memory_rebuild_phase_c_truth.py",
            "audit_backend_rust_backup_creation_cron_owner_truth.py",
            "audit_backend_rust_moments_diary_cron_owner_truth.py",
            "audit_backend_rust_table_fill_auto_fill_owner_truth.py",
            "job-runtime/scheduler blocker wording synchronized as top-level aggregated blocker consistency only",
            "landed Phase C memory/internal read parity slices",
            "backup creation / cron",
            "moments/diary cron",
            "table-fill / auto-fill",
            "still-Python-owned runtime/scheduler stop lines",
        ),
        "keeps_runtime_scheduler_blocker_verification_nonclaims_explicit": _has_all(
            section,
            "does **not** prove full runtime/scheduler handoff",
            "does **not** prove backup runtime migration to Rust",
            "does **not** prove moments/diary cron runtime migration to Rust",
            "does **not** prove Rust table-fill / auto-fill orchestration migration",
            "does **not** directly prove live runtime ownership in broker, scheduler, or worker implementation files",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
            "does **not** prove Phase 5 blocker closure",
        ),
    }


def build_summary(
    *,
    phase5_blockers: str,
    memory_rebuild_phase_c_audit: str,
    backup_creation_cron_audit: str,
    moments_diary_cron_audit: str,
    table_fill_auto_fill_audit: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, Any]:
    blockers = audit_phase5_blockers(phase5_blockers)
    memory_rebuild = audit_memory_rebuild_phase_c_audit(memory_rebuild_phase_c_audit)
    backup_creation = audit_backup_creation_cron_audit(backup_creation_cron_audit)
    moments_diary = audit_moments_diary_cron_audit(moments_diary_cron_audit)
    table_fill_auto_fill = audit_table_fill_auto_fill_audit(table_fill_auto_fill_audit)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)

    stop_line = {
        "phase5_blockers_ready": all(blockers.values()),
        "memory_rebuild_phase_c_audit_ready": all(memory_rebuild.values()),
        "backup_creation_cron_audit_ready": all(backup_creation.values()),
        "moments_diary_cron_audit_ready": all(moments_diary.values()),
        "table_fill_auto_fill_audit_ready": all(table_fill_auto_fill.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["runtime_scheduler_blocker_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "runtime_scheduler_blocker_truth_ready" and not ok
    ]
    if stop_line["runtime_scheduler_blocker_truth_ready"]:
        conclusion = (
            "Runtime/scheduler blocker wording consistency is now explicit and "
            "executable across the Phase 5 blocker matrix, the vectors-only memory "
            "rebuild cutover truth, backup creation / cron, moments/diary cron, "
            "and table-fill / auto-fill owner-boundary audits, plus the README "
            "index and verification map. This audit validates audit-layer "
            "consistency only; it does not directly prove live runtime ownership "
            "in broker, scheduler, or worker implementation files."
        )
    else:
        conclusion = (
            "Runtime/scheduler blocker truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "memory_rebuild_phase_c_audit": display_path(MEMORY_REBUILD_PHASE_C_AUDIT),
            "backup_creation_cron_audit": display_path(BACKUP_CREATION_CRON_AUDIT),
            "moments_diary_cron_audit": display_path(MOMENTS_DIARY_CRON_AUDIT),
            "table_fill_auto_fill_audit": display_path(TABLE_FILL_AUTO_FILL_AUDIT),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "phase5_blockers": blockers,
            "memory_rebuild_phase_c_audit": memory_rebuild,
            "backup_creation_cron_audit": backup_creation,
            "moments_diary_cron_audit": moments_diary,
            "table_fill_auto_fill_audit": table_fill_auto_fill,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
        },
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether the top-level runtime/scheduler blocker truth stays explicit "
            "and non-overclaiming across repo-facing artifacts."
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
        memory_rebuild_phase_c_audit=_read(MEMORY_REBUILD_PHASE_C_AUDIT),
        backup_creation_cron_audit=_read(BACKUP_CREATION_CRON_AUDIT),
        moments_diary_cron_audit=_read(MOMENTS_DIARY_CRON_AUDIT),
        table_fill_auto_fill_audit=_read(TABLE_FILL_AUTO_FILL_AUDIT),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[runtime-scheduler-blocker-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
