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
RUNTIME_SCHEDULER_HANDOFF_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/runtime-scheduler-handoff-current/summary.json"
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
    runtime_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Runtime/scheduler ownership is source-bound Rust default"
    )
    return {
        "indexes_runtime_scheduler_blocker_subaudits": _has_all(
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
        ),
        "keeps_runtime_scheduler_blocker_pending_only": _has_all(
            runtime_row["Current ownership truth"],
            "Python TaskIQ worker and scheduler services are rollback-profile-only",
            "Python cron/worker/emitter gates default off",
            "persistent Rust scheduler/worker services default on",
            "memory rebuild, backup creation, backup/export/restore artifact execution",
            "scheduler_owner, and worker_owner to Rust default evidence",
        )
        and _has_all(
            runtime_row["Why Phase 5 is still blocked"],
            "Runtime/scheduler handoff no longer blocks Phase 5 readiness",
            "does not prove storage/artifact handoff",
            "approval/review closure",
            "Rust-only production verification",
            "completed Python retirement",
            "Python TaskIQ files remain rollback/reference and historical evidence",
        )
        and _has_all(
            truthful_statement,
            "The runtime/scheduler handoff now points back to executable G100 current packets for scheduler_owner and worker_owner source-bound Rust defaults instead of a prose-only runtime blocker summary.",
            "The runtime/scheduler handoff now also points back to executable `scripts/materialize_backend_rust_runtime_scheduler_handoff_current.py` truth",
            "runtime/scheduler handoff is now a completed source-bound readiness dependency for the runtime/scheduler lane only",
            "**not** storage/artifact handoff",
            "**not** completed Python retirement",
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
        "keeps_backup_cron_runtime_unit_below_owner_transfer": _has_all(
            content,
            '"Backup creation / cron owner-boundary truth is explicit and executable "',
            '"exact-match public backup trigger plus candidate_write cron producer "',
            '"delegation can land on Rust, backup_cron_schedule.rs can materialize "',
            '"scheduler owner-flip guard, guarded backup-cron scheduler-once role, "',
            '"gated persistent backup-cron scheduler runtime unit, "',
            '"the lease-gated dispatch helper only allows candidate dispatch after "',
            '"an acquired scheduler lease decision, the cron branch validates Rust "',
            '"start response identity before reporting success, the default-on "',
            '"PYTHON_BACKUP_CRON_ENABLED gate provides a future old-emitter "',
            '"stop-writing control surface, the Rust backup-cron scheduler-once role "',
            '"runs only when candidate_write is active and PYTHON_BACKUP_CRON_ENABLED "',
            '"is explicitly disabled, acquires a Rust scheduler lease before "',
            '"dispatching candidate backup starts, the persistent Rust backup-cron "',
            '"scheduler runtime unit runs only when candidate_write is active, "',
            '"PYTHON_BACKUP_CRON_ENABLED=false, and "',
            '"RUST_BACKUP_CRON_SCHEDULER_ENABLED=true, repeatedly invokes that "',
            '"lease-gated scheduler-once path with explicit interval and "',
            '"max-iteration controls, the scheduler owner-flip guard requires "',
            '"job-semantics approval, live scheduler uniqueness proof, "',
            '"old-emitter shutdown proof, no-dual-scheduler evidence, rollback "',
            '"behavior, in-flight duplicate policy, and Python rollback target "',
            '"verification before any serial scheduler owner flip, and backup artifact "',
            '"creation/cleanup/storage ownership, "',
            '"production scheduler integration, and Python retirement remain out of "',
            '"scope until a later handoff."',
            '"pub const BACKUP_CRON_SCHEDULER_RUNTIME_STOP_LINE: &str ="',
            "pub struct BackupCronSchedulerRuntimePlan",
            "pub struct BackupCronSchedulerRuntimeSummary",
            '"RUST_BACKUP_CRON_SCHEDULER_ENABLED"',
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
            '"prep plan, candidate scheduler preview, enqueue-once, and duplicate-probe roles, scheduler owner-flip guard, public route-family matrix row, route-owner manifest, Phase 3 "',
            '"stop-line, README index, and verification map. The repo keeps public "',
            '"manual HTTP generation is Rust-routed while cron generation, TaskIQ worker execution, AI-reply worker traffic, cron evaluation, "',
            '"auto-post/auto-generation semantics, and scheduler ownership on Python "',
            '"while default-on Python moments/diary cron gates provide future "',
            '"old-emitter stop-writing control surfaces, and "',
            '"default-on Python moments/diary worker gates provide future "',
            '"stop-consuming control surfaces without proving worker shutdown, "',
            '"moments_diary_cron_schedule.rs can only materialize candidate "',
            '"dispatch inputs plus scheduler lease input, and the lease-gated "',
            '"dispatch helper only allows candidate dispatch after an acquired "',
            '"scheduler lease decision. The candidate preview role can read "',
            '"candidate user/character pairs and acquire Rust scheduler leases "',
            '"only when both Python cron gates are explicitly disabled, but it "',
            '"returns previews plus Rust worker-message, worker-envelope, "',
            '"reliable-queue message, and reliable-queue enqueue command-shape "',
            '"previews without enqueueing workers, executing workers, or writing "',
            '"moments/diary records. The enqueue-once role requires candidate_write "',
            '"mode, explicit Python moments/diary cron disablement, and an explicit "',
            '"Rust enqueue gate before enqueueing only lease-gated reliable-queue "',
            '"messages to the configured Rust moments/diary queues; it does not "',
            '"execute workers, call LLMs, write AIMoment/AIDiaryEntry rows, prove "',
            '"Python worker or scheduler shutdown, prove no-dual-consumer/no-dual-scheduler "',
            '"production state, transfer scheduler/runtime ownership, broaden /api, "',
            '"or retire Python. The duplicate-probe role requires candidate_write "',
            '"mode, explicit Python moments/diary cron disablement, and an explicit "',
            '"Rust duplicate-probe gate before acquiring each Rust moments/diary "',
            '"scheduler lock once and immediately probing the same lock for Redis "',
            '"duplicate suppression; it does not read candidates, enqueue workers, "',
            '"call LLMs, write AIMoment/AIDiaryEntry rows, prove Python TaskIQ "',
            '"scheduler shutdown, prove no-dual-scheduler production state, "',
            '"transfer scheduler/runtime ownership, broaden /api, or retire Python. "',
            '"The scheduler owner-flip guard requires "',
            '"job-semantics approval, live scheduler uniqueness proof, "',
            '"old-emitter shutdown proof, no-dual-scheduler evidence, rollback "',
            '"behavior, in-flight duplicate policy, and Python rollback target "',
            '"verification before any serial scheduler owner flip; any production scheduler owner flip remains out "',
            '"of scope. "',
            '"The Rust moments/diary cron scheduler-preview summary now "',
            '"also carries explicit moments/diary schedule-key traceability so the "',
            '"lease keys are visible in emitted evidence instead of only being "',
            '"implicit in helper reconstruction. The three one-shot moments/diary cron scheduler "',
            '"roles now also have independently buildable/deployable one-shot Rust "',
            '"runtime units, compose services, entrypoint cases, Make run targets, "',
            '"env build/image variables, and CI/release publication targets. The persistent "',
            '"moments-diary-cron-scheduler runtime unit now also has a Rust runtime target, "',
            '"compose service, entrypoint case, Make target, env build/image variables, "',
            '"explicit RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED gate, interval control, "',
            '"and max-iteration control while repeatedly invoking enqueue-once only after "',
            '"candidate_write mode and explicit Python cron disablement. These deploy units "',
            '"are runtime-unit readiness evidence only and do not prove old-emitter "',
            '"shutdown, no-dual-scheduler production state, scheduler/runtime "',
            '"handoff, worker execution handoff, storage/artifact handoff, Phase 5 decommission, or Python "',
            '"retirement."',
            '"The moments/diary cron owner-boundary truth audit is **not** moments cron runtime migration to Rust"',
            '"**not** auto-post or auto-generation handoff"',
            '"does **not** prove old-emitter shutdown"',
            '"pub const MOMENTS_DIARY_CRON_SCHEDULER_PREVIEW_STOP_LINE: &str ="',
            '"pub const MOMENTS_DIARY_CRON_SCHEDULER_ENQUEUE_ONCE_STOP_LINE: &str ="',
            '"pub const MOMENTS_DIARY_CRON_SCHEDULER_DUPLICATE_PROBE_STOP_LINE: &str ="',
            '"pub const MOMENTS_DIARY_CRON_SCHEDULER_RUNTIME_STOP_LINE: &str ="',
            '"preview_role_declares_candidate_write_and_python_cron_guards"',
            '"preview_role_reads_candidates_and_acquires_leases_without_worker_enqueue"',
            '"preview_role_materializes_worker_envelope_and_queue_previews_without_enqueue"',
            '"preview_stop_line_keeps_nonclaims_explicit"',
            '"enqueue_once_role_is_explicitly_gated_and_nonclaiming"',
            '"enqueue_once_uses_reliable_queue_enqueue_only_after_gate"',
            '"duplicate_probe_role_is_explicitly_gated_and_nonclaiming"',
            '"RUST_MOMENTS_DIARY_CRON_SCHEDULER_ENABLED"',
            '"are runtime-unit readiness evidence only and do not prove old-emitter "',
        )
    }


def audit_table_fill_auto_fill_audit(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_table_fill_auto_fill_lane_python_owned": _has_all(
            normalized,
            '"Table-fill / auto-fill orchestration owner-boundary truth is explicit "',
            '"Python finalize rollback compatibility task, the Rust memory-writeback "',
            '"due auto-fill runtime closeout, the current unit-test truth sources, the "',
            '"verification map. The repo keeps broad table-fill application, "',
            '"broad auto-fill orchestration, and memory_rebuild table_fill/all runtime "',
            '"outside this slice while Rust owns memory-writeback due-case finalize "',
            '"closeout and Python finalize remains opt-in rollback compatibility."',
            '"The table-fill / auto-fill orchestration owner-boundary truth audit is **not** broad Rust table-fill application migration outside the Rust memory-writeback due-case finalize path"',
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
            "**not** broad Rust auto_fill_if_due orchestration migration",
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
            "runtime/scheduler handoff is source-bound ready for the runtime lane only",
            "does **not** prove backup runtime migration to Rust",
            "does **not** prove moments/diary cron runtime migration to Rust",
            "does **not** prove Rust table-fill / auto-fill orchestration migration",
            "does **not** directly prove live runtime ownership in broker, scheduler, or worker implementation files",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
            "does **not** prove Phase 5 blocker closure",
        ),
    }



EXPECTED_RUNTIME_SCHEDULER_DOMAINS = (
    "memory_rebuild_runtime",
    "backup_creation_runtime",
    "backup_cron_scheduler",
    "moments_diary_cron_scheduler",
    "table_fill_auto_fill_runtime",
    "scheduler_owner",
    "worker_owner",
)


def _runtime_domain_handoff_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("handoff_ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def runtime_scheduler_handoff_summary_gates(
    runtime_scheduler_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not runtime_scheduler_summary:
        return {
            "runtime_scheduler_handoff_current_ready": False,
            "all_runtime_domains_handoff_ready": False,
            "live_runtime_ownership_ready": False,
            "runtime_handoff_dependency_chain_ready": False,
            "runtime_scheduler_nonclaims_preserved": False,
        }

    domains = runtime_scheduler_summary.get("runtime_domains")
    if not isinstance(domains, dict):
        domains = runtime_scheduler_summary.get("domains")
    if not isinstance(domains, dict):
        domains = {}

    all_domains_ready = all(
        _runtime_domain_handoff_ready(domains.get(domain))
        for domain in EXPECTED_RUNTIME_SCHEDULER_DOMAINS
    )
    live_runtime_ownership_ready = _runtime_domain_handoff_ready(
        runtime_scheduler_summary.get("live_runtime_ownership")
    )

    stop_line = runtime_scheduler_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("full_runtime_scheduler_handoff_ready") is True
        and stop_line.get("old_emitters_shutdown_ready") is True
        and stop_line.get("old_consumers_shutdown_ready") is True
        and stop_line.get("no_dual_scheduler_ready") is True
        and stop_line.get("runtime_rollback_ready") is True
        and stop_line.get("live_broker_worker_scheduler_ready") is True
    )

    non_claims = " ".join(runtime_scheduler_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove storage/artifact handoff." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        all_domains_ready
        and live_runtime_ownership_ready
        and dependency_ready
        and nonclaims_preserved
    )
    return {
        "runtime_scheduler_handoff_current_ready": current_ready,
        "all_runtime_domains_handoff_ready": all_domains_ready,
        "live_runtime_ownership_ready": live_runtime_ownership_ready,
        "runtime_handoff_dependency_chain_ready": dependency_ready,
        "runtime_scheduler_nonclaims_preserved": nonclaims_preserved,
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
    runtime_scheduler_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    blockers = audit_phase5_blockers(phase5_blockers)
    memory_rebuild = audit_memory_rebuild_phase_c_audit(memory_rebuild_phase_c_audit)
    backup_creation = audit_backup_creation_cron_audit(backup_creation_cron_audit)
    moments_diary = audit_moments_diary_cron_audit(moments_diary_cron_audit)
    table_fill_auto_fill = audit_table_fill_auto_fill_audit(table_fill_auto_fill_audit)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    runtime_scheduler_current = runtime_scheduler_handoff_summary_gates(
        runtime_scheduler_summary
    )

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
            "runtime_scheduler_handoff_current_summary": display_path(
                RUNTIME_SCHEDULER_HANDOFF_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "phase5_blockers": blockers,
            "memory_rebuild_phase_c_audit": memory_rebuild,
            "backup_creation_cron_audit": backup_creation,
            "moments_diary_cron_audit": moments_diary,
            "table_fill_auto_fill_audit": table_fill_auto_fill,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "runtime_scheduler_current": runtime_scheduler_current,
        },
        "runtime_scheduler_current": runtime_scheduler_current,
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
        runtime_scheduler_summary=_read_json_if_exists(
            RUNTIME_SCHEDULER_HANDOFF_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[runtime-scheduler-blocker-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["runtime_scheduler_blocker_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
