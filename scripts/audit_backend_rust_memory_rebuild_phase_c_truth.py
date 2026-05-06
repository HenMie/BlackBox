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
        if row["Blocker"] == "Job runtime and scheduler ownership still remain partly Python"
    )
    return {
        "keeps_vectors_only_runtime_blocker_narrow": _has_all(
            runtime_row["Current ownership truth"],
            "Phase C now records that `memory_rebuild_runtime` now has a Rust-owned vectors lane plus Rust internal read/control-plane parity for provider/model/prompt/conversation domains",
            "Phase C now includes a Rust-owned vectors-only `memory_rebuild_runtime` slice plus Rust internal read/control-plane parity for provider/model/prompt/conversation domains",
            "`table_fill` / `all`",
            "broad public memory route ownership still remain Python-owned",
        )
        and _has_all(
            runtime_row["Why Phase 5 is still blocked"],
            "landed Phase C read/control-plane slices do not change public runtime ownership",
            "`table_fill` / auto-fill orchestration",
            "broader job-runtime/scheduler ownership remain on Python",
        ),
        "links_phase_c_supporting_record": _has_all(
            normalized,
            "`docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md`",
            "still keep the remaining `table_fill` / `all` memory rebuild runtime scope on Python",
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
            "This audit is **not** broad public `/api/v1/memory` cutover",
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
            "does **not** prove broad public `/api/v1/memory` cutover",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Python retirement",
        ),
    }


def build_summary(
    *,
    phase_c_blockers: str,
    route_owner_approval_packet: str,
    job_semantics_adr: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, Any]:
    phase_c = audit_phase_c_blocker_doc(phase_c_blockers)
    packet = audit_route_owner_packet(route_owner_approval_packet)
    job_adr = audit_job_semantics_adr(job_semantics_adr)
    phase5 = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)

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
        },
        "checks": {
            "phase_c_blockers": phase_c,
            "route_owner_approval_packet": packet,
            "job_semantics_adr": job_adr,
            "phase5_blockers": phase5,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
        },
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
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[memory-rebuild-phase-c-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["memory_rebuild_phase_c_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
