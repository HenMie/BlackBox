#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
PHASE_C_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
)
ROUTE_OWNER_APPROVAL_PACKET = (
    REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
)
JOB_SEMANTICS_ADR = REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
MEMORY_REBUILD_PHASE_C_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/memory-rebuild-phase-c-current/summary.json"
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
        / f"backend-rust-memory-rebuild-phase-c-truth-{now_utc_compact()}"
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


def audit_phase_c_blocker_doc(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_vectors_only_cutover_claim_narrow": _has_all(
            normalized,
            "Status: repo-backed vectors-only cutover record",
            "This artifact **does** claim Rust runtime ownership for the **vectors-only** memory rebuild lane.",
            "It does **not** claim full memory-domain migration",
            "broad public `/api/v1/memory` cutover",
            "Phase 5 Python retirement",
        ),
        "keeps_owner_chain_repo_backed": _has_all(
            content,
            "`backend/app/routers/memory.py`",
            "`backend/app/taskiq_broker.py`",
            "`backend/app/services/memory_rebuild.py`",
            "`rust/crates/api-shell/src/runtime_domain_ownership.rs`",
            "Rust queue emission to `rust-memory-rebuild`",
            "Rust-owned `completed` / `failed` terminal writes",
        ),
        "freezes_next_truthful_scope": _has_all(
            normalized,
            "highest-value repo targets are now",
            "vectors-only runtime truth explicit",
            "without overclaiming that `memory_rebuild_runtime` as a whole is finished",
        ),
    }


def audit_route_owner_packet(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    artifact_rows = _table_rows(content, "## Included artifacts")
    artifact_row = next(
        row
        for row in artifact_rows
        if row["Artifact"] == "`memory-rebuild-runtime-phase-c-blockers-20260331.md`"
    )
    stop_line = _normalize(
        _section(content, "## Phase C stop-line clarification")
        if "## Phase C stop-line clarification" in content
        else _section(content, "## Memory rebuild runtime stop-line clarification")
    )
    return {
        "indexes_phase_c_cutover_record": _has_all(
            artifact_row["Current status"],
            "repo-backed Phase C cutover record",
        )
        and _has_all(
            artifact_row["Purpose"],
            "vectors-only runtime lane moved to Rust",
            "`table_fill` / `all`",
            "broader public memory ownership remain outside",
        ),
        "keeps_broader_memory_scope_excluded": _has_all(
            stop_line,
            "landed memory-runtime slice stays narrow",
            "provider/model/prompt/conversation read parity slices stay on",
            "do **not** authorize public",
        )
        and _has_all(
            normalized,
            "broad public `/api/v1/memory` ownership transfer",
            "public route ownership remains excluded pending separate proof",
        ),
    }


def audit_job_semantics_adr(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    scope = _normalize(_section(content, "### Current review scope and explicit exclusions"))
    prereqs = _normalize(_section(content, "### Memory rebuild runtime cutover prerequisites (not yet satisfied)"))
    return {
        "keeps_broader_memory_scope_unapproved": _has_all(
            scope,
            "keep broader `memory_rebuild_runtime` scope excluded from the current sign-off record",
            "landed narrow memory-runtime slice",
            "`table_fill` / `all`",
            "broad public memory traffic",
        ),
        "keeps_vectors_only_prereqs_truthful": _has_all(
            prereqs,
            "one coupled narrow memory-runtime cutover bundle",
            "dedicated Rust memory-rebuild runtime service for the landed narrow memory-runtime slice",
            "the Python router no longer creates/enqueues vectors-mode rebuild jobs",
            "remaining `table_fill` / `all` modes continue to use that consumer path",
            "if approval is widened beyond the current landed slice",
        )
        and _has_all(
            normalized,
            "`docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md` freezes the repo-backed reason broader `memory_rebuild_runtime` scope is still excluded from the current review scope",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    matrix_rows = _table_rows(content, "## Current blocker matrix")
    runtime_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Runtime/scheduler ownership is source-bound Rust default"
    )
    return {
        "keeps_runtime_scheduler_current_source_bound": _has_all(
            runtime_row["Current ownership truth"],
            "Python TaskIQ worker and scheduler services are rollback-profile-only",
            "Python cron/worker/emitter gates default off",
            "persistent Rust scheduler/worker services default on",
            "bind memory rebuild, backup creation, backup/export/restore artifact execution, maintenance cleanup, table-fill/auto-fill, moments publish/AI-reply, diary generation, scheduler_owner, and worker_owner to Rust default evidence",
        )
        and _has_all(
            runtime_row["Why Phase 5 is still blocked"],
            "Runtime/scheduler handoff no longer blocks Phase 5 readiness",
            "does not prove storage/artifact handoff",
            "approval/review closure",
            "Rust-only production verification",
            "completed Python retirement",
            "Python TaskIQ files remain rollback/reference and historical evidence",
        ),
        "links_phase_c_supporting_record": _has_all(
            normalized,
            "`docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md`",
            "`scripts/audit_backend_rust_memory_rebuild_phase_c_truth.py`",
            "current evidence records `table_fill` / `all` as a Rust-owned default runtime lane",
            "broad `auto_fill_if_due` orchestration and full runtime/scheduler handoff remain separate blockers",
        ),
        "keeps_phase_c_below_storage_artifact_blocker_decomposition": _has_all(
            normalized,
            "The storage/artifact blocker now points back to executable compatibility,",
            "cleanup-authority, media/image, export/restore, and approval-readiness audits",
            "instead of a single prose-only handoff summary.",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    documents = _normalize(_section(content, "## Documents"))
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_phase_c_cutover_record": _has_all(
            documents,
            "memory-rebuild-runtime-phase-c-blockers-20260331.md",
            "narrow C1",
        ) and _has_all(
            documents,
            "phase-c-read-internalization-20260411.md",
            "full Phase C",
            "read/control-plane internalization record",
        ),
        "indexes_phase_c_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_memory_rebuild_phase_c_truth.py`",
            "`memory-rebuild-runtime-phase-c-blockers-20260331.md`",
            "`route-owner-approval-packet-20260328.md`",
            "`job-semantics-adr-template.md`",
            "`phase5-decommission-blockers-20260329.md`",
            "summary layers stay beneath the executable storage/artifact blocker decomposition instead of drifting back into either “full blocker” prose or full-domain handoff overclaim.",
        ),
        "keeps_phase_c_index_truthful": _has_all(
            normalized,
            "This audit is **not** full public `/api/v1/memory` route-family cutover",
            "**not** storage/artifact ownership handoff",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    phase_c_section = _section(content, "## Memory rebuild Phase C truth audit")
    normalized = _normalize(phase_c_section)
    return {
        "tracks_phase_c_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_memory_rebuild_phase_c_truth.py --artifacts-dir .omx/artifacts/memory-rebuild-phase-c-truth-audit",
            "memory-rebuild-runtime-phase-c-blockers-20260331.md",
            "route-owner-approval-packet-20260328.md",
            "job-semantics-adr-template.md",
            "phase5-decommission-blockers-20260329.md",
            "still keeps the vectors-only runtime cutover narrow across `route-owner-approval-packet-20260328.md`, `job-semantics-adr-template.md`, and `phase5-decommission-blockers-20260329.md` beneath the executable storage/artifact blocker decomposition.",
        ),
        "keeps_phase_c_verification_stop_line_truthful": _has_all(
            phase_c_section,
            "does **not** prove full `memory_rebuild_runtime` domain handoff",
            "does **not** prove full public `/api/v1/memory` route-family cutover",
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


def memory_rebuild_phase_c_current_gates(
    phase_c_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not phase_c_summary:
        return {
            "memory_rebuild_phase_c_current_ready": False,
            "vectors_runtime_evidence_ready": False,
            "read_control_plane_evidence_ready": False,
            "table_fill_all_boundary_evidence_ready": False,
            "phase_c_dependency_chain_ready": False,
            "phase_c_nonclaims_preserved": False,
        }

    vectors_ready = _evidence_ref_ready(
        phase_c_summary.get("vectors_runtime_evidence")
    )
    read_control_ready = _evidence_ref_ready(
        phase_c_summary.get("read_control_plane_evidence")
    )
    table_fill_boundary_ready = _evidence_ref_ready(
        phase_c_summary.get("table_fill_all_boundary_evidence")
    )

    stop_line = phase_c_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("memory_rebuild_phase_c_truth_ready") is True
        and stop_line.get("storage_artifact_blocker_truth_ready") is True
        and stop_line.get("route_owner_manifest_schema_truth_ready") is True
        and stop_line.get("phase5_completion_truth_ready") is True
        and stop_line.get("full_memory_rebuild_runtime_handoff_ready") is False
        and stop_line.get("broad_public_memory_cutover_ready") is False
        and stop_line.get("storage_artifact_handoff_ready") is False
        and stop_line.get("python_retirement_ready") is False
    )

    non_claims = " ".join(phase_c_summary.get("non_claims", []))
    nonclaims_preserved = (
        "not full `memory_rebuild_runtime` domain handoff" in non_claims
        and "not full public `/api/v1/memory` route-family cutover" in non_claims
        and "not storage/artifact ownership handoff" in non_claims
        and "not Python retirement" in non_claims
    )
    current_ready = (
        vectors_ready
        and read_control_ready
        and table_fill_boundary_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "memory_rebuild_phase_c_current_ready": current_ready,
        "vectors_runtime_evidence_ready": vectors_ready,
        "read_control_plane_evidence_ready": read_control_ready,
        "table_fill_all_boundary_evidence_ready": table_fill_boundary_ready,
        "phase_c_dependency_chain_ready": dependency_ready,
        "phase_c_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    phase_c_blockers: str,
    route_owner_approval_packet: str,
    job_semantics_adr: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
    phase_c_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    phase_c = audit_phase_c_blocker_doc(phase_c_blockers)
    packet = audit_route_owner_packet(route_owner_approval_packet)
    job_adr = audit_job_semantics_adr(job_semantics_adr)
    phase5 = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    phase_c_current = memory_rebuild_phase_c_current_gates(phase_c_summary)

    stop_line = {
        "phase_c_blocker_doc_ready": all(phase_c.values()),
        "route_owner_packet_ready": all(packet.values()),
        "job_semantics_adr_ready": all(job_adr.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["memory_rebuild_phase_c_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "memory_rebuild_phase_c_truth_ready" and not ok
    ]
    if stop_line["memory_rebuild_phase_c_truth_ready"]:
        conclusion = (
            "Memory rebuild Phase C truth is now explicit and executable across "
            "the narrow memory-runtime cutover record, route-owner packet, job "
            "semantics ADR, Phase 5 blocker matrix, README index, and "
            "verification map. The repo keeps this lane narrow: the landed "
            "memory-runtime slice stays boundary-limited while the Phase 5 blocker matrix still "
            "points back to executable storage/artifact blocker decomposition "
            "rather than implied handoff readiness. Full `memory_rebuild_runtime` "
            "handoff, broad public `/api/v1/memory` cutover, storage/artifact "
            "handoff, and Python retirement remain outside the current scope."
        )
    else:
        conclusion = (
            "Memory rebuild Phase C truth still drifts across repo-facing "
            "artifacts: " + ", ".join(failing_checks) + "."
        )

    return {
        "files": {
            "phase_c_blockers": display_path(PHASE_C_BLOCKERS),
            "route_owner_approval_packet": display_path(ROUTE_OWNER_APPROVAL_PACKET),
            "job_semantics_adr": display_path(JOB_SEMANTICS_ADR),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "memory_rebuild_phase_c_current_summary": display_path(
                MEMORY_REBUILD_PHASE_C_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "phase_c_blockers": phase_c,
            "route_owner_approval_packet": packet,
            "job_semantics_adr": job_adr,
            "phase5_blockers": phase5,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "memory_rebuild_phase_c_current": phase_c_current,
        },
        "memory_rebuild_phase_c_current": phase_c_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether the vectors-only memory rebuild Phase C truth remains "
            "explicit and non-overclaiming across repo-facing artifacts."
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
        phase_c_blockers=_read(PHASE_C_BLOCKERS),
        route_owner_approval_packet=_read(ROUTE_OWNER_APPROVAL_PACKET),
        job_semantics_adr=_read(JOB_SEMANTICS_ADR),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        phase_c_summary=_read_json_if_exists(MEMORY_REBUILD_PHASE_C_CURRENT_SUMMARY),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[memory-rebuild-phase-c-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["memory_rebuild_phase_c_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
