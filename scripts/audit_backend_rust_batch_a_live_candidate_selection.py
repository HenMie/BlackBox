#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKUP_SERVICE = REPO_ROOT / "backend/app/services/backup.py"
BACKUP_ROUTER = REPO_ROOT / "backend/app/routers/backup.py"
IMPLEMENTATION_PLAN = (
    REPO_ROOT / "docs/backend-rust/p5-storage-artifact-handoff-implementation-plan-20260409.md"
)
INVENTORY_BOARD = (
    REPO_ROOT / "docs/backend-rust/p5-storage-artifact-inventory-board-20260409.md"
)
BATCH_A_APPENDIX = (
    REPO_ROOT / "docs/backend-rust/p5-storage-artifact-batch-a-exports-backups-20260409.md"
)
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
PACKET_HELPER = REPO_ROOT / "scripts/prepare_backend_rust_batch_a_evidence_packet.py"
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
        / f"backend-rust-batch-a-live-candidate-selection-{now_utc_compact()}"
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


def _subsection(markdown: str, heading: str) -> str:
    start = markdown.index(heading)
    next_heading = markdown.find("\n### ", start + len(heading))
    if next_heading == -1:
        return markdown[start:]
    return markdown[start:next_heading]


def audit_source_topology(backup_service: str, backup_router: str) -> dict[str, bool]:
    normalized_service = _normalize(backup_service)
    normalized_router = _normalize(backup_router)
    return {
        "export_lane_is_single_route_driven_write_path": _has_all(
            normalized_router,
            '@router.post("/export", response_model=ExportResponse)',
            "job = AsyncJob(",
            "job_type=JobType.EXPORT",
            "await export_user_task.kiq(str(user.id), str(job.id))",
        )
        and _has_all(
            normalized_service,
            "async def export_user_task(",
            "archive_path = export_file_path(uid, jid)",
            "size = await _write_archive(archive_path, payload, _uploads_dir(uid))",
            "cleaned = cleanup_old_exports_if_enabled(uid)",
        ),
        "backup_lane_keeps_producer_transfer_below_storage_handoff": _has_all(
            normalized_router,
            '@router.post("/backup", response_model=BackupCreateResponse)',
            "rust_payload = await create_candidate_backup_start(",
            "return await _materialize_backup_start_public_response(",
            "job_type=JobType.BACKUP",
            "await backup_user_task.kiq(str(user.id), target_date)",
        )
        and _has_all(
            normalized_service,
            "async def backup_user_task(",
            "path = await create_backup(db, uid, target)",
            "cleaned = cleanup_old_backups_if_enabled(uid)",
            "async def backup_cron_task(",
            "candidate_write_active = rust_candidate_write_enabled()",
            "rust_job = await create_candidate_backup_start(",
            "path = await create_backup(db, user.id, today)",
            "cleaned = cleanup_old_backups_if_enabled(user.id)",
        ),
    }


def audit_phase_e_docs(
    implementation_plan: str,
    inventory_board: str,
    batch_a_appendix: str,
) -> dict[str, bool]:
    normalized_plan = _normalize(implementation_plan)
    normalized_inventory = _normalize(inventory_board)
    normalized_appendix = _normalize(batch_a_appendix)
    batch_a_plan_section = _subsection(
        implementation_plan,
        "### Batch A — Lowest-risk artifact classes first",
    )
    try:
        exports_before_backups = batch_a_plan_section.index("1. exports") < batch_a_plan_section.index(
            "2. backups"
        )
    except ValueError:
        exports_before_backups = False
    return {
        "phase_e_plan_keeps_exports_before_backups": _has_all(
            normalized_plan,
            "Batch A — Lowest-risk artifact classes first",
            "4. implement Rust write proof for that set",
        )
        and exports_before_backups,
        "inventory_keeps_cleanup_outside_first_owner_flip": _has_all(
            normalized_inventory,
            "Batch A — exports + backups",
            "strongest starting point for discoverability / archive evidence",
            "keep cleanup authority out of the first live owner flip attempt",
        ),
        "batch_a_appendix_keeps_real_write_proof_boundary_explicit": _has_all(
            normalized_appendix,
            "Rust write proof | real Rust-produced export artifact under normal export root with repo-visible evidence",
            "repo-local Rust-produced backup archive/list parity is present; final proof still requires live shipped-worker backup archive evidence under normal backup root",
            "repo-local probe alone without shipped-worker handoff proof",
            "Until then, Batch A remains planning + evidence-prep truth only.",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "phase5_keeps_public_data_ingress_below_storage_handoff": _has_all(
            normalized,
            "Rust now serves the public `/api/v1/data` backup/export/restore/import/read ingress routes",
            "no mounted Python `/api/v1/data` public ingress rollback target",
            "Restore/import runtime closeout beyond exact trigger routes, scheduler/runtime, storage/artifact safety, and broad `/api` ownership stay below that public ingress boundary",
            "`GET /api/v1/data/export/{job_id}/download`",
            "The backup public-read hybrid now also has an explicit operator checklist and opt-in smoke coverage, but that evidence remains route-family-specific confidence only, not write/download/storage handoff or Phase 5 proof.",
            "The backup public-read live rollback drill now records a gateway-only Rust → Python rollback and Rust restore for the narrow GET-family hybrid, but that evidence remains route-family-specific live rollback confidence only, not write/download/storage handoff or Phase 5 proof.",
        ),
        "phase5_keeps_batch_a_scaffold_and_prep_below_handoff": _has_all(
            normalized,
            "The storage/artifact blocker also points back to executable Batch A scaffold-only truth",
            "scaffold-only prep",
            "cannot drift into implied handoff/readiness claims",
        ),
        "phase5_keeps_published_batch_a_truth_below_final_acceptance": _has_all(
            normalized,
            "published `v0.2.13` Rust API/gateway/export-worker/backup-worker image set can run exact-match export/backup green",
            "same-artifact Python rollback discoverability for that same Batch A path",
            "one rust-only export job id / filename / download byte count",
            "one backup job id / target date / filename / size",
            "final Phase E-wide Python stop-writing claim acceptance",
            "backup cleanup coupling acceptance",
            "external storage sign-off",
            "rather than missing published release-path smoke",
        ),
    }


def audit_packet_helper(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "helper_keeps_probe_grounding_below_live_flip": _has_all(
            normalized,
            "--populate-current-owner-baseline",
            "--populate-compatibility-probe",
            '"live_batch_a_evidence": False',
            '"rust_write_proof": False',
            'summary["current_owner_baseline_grounded"] = True',
            'summary["compatibility_probe_grounded"] = True',
            "without claiming a live owner flip",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_batch_a_live_candidate_selection_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_batch_a_live_candidate_selection.py`",
            "exports remain the first truthful Batch A live owner-flip candidate",
            "one route-driven Python export write path",
            "public/manual + cron producer transfer on the shipped path",
            "backup public-read hybrid still stays below write ownership",
        ),
        "keeps_batch_a_live_candidate_selection_nonclaims_explicit": _has_all(
            normalized,
            "The Batch A live candidate selection audit is **not** live Rust write proof",
            "**not** Python stop-writing proof",
            "**not** rollback discoverability after a real handoff",
            "**not** storage/artifact ownership handoff",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Batch A live candidate selection audit")
    normalized = _normalize(section)
    return {
        "indexes_batch_a_live_candidate_selection_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_batch_a_live_candidate_selection.py --artifacts-dir .omx/artifacts/batch-a-live-candidate-selection-audit",
            "exports as the first truthful Batch A live owner-flip candidate",
            "single route-driven export write path",
            "backups now have public/manual + cron producer transfer on the shipped path",
            "backup public-read hybrid remains read/control-plane context only",
        ),
        "keeps_batch_a_live_candidate_selection_nonclaims_explicit": _has_all(
            section,
            "does **not** prove live Rust write proof",
            "does **not** prove Python stop-writing proof",
            "does **not** prove rollback discoverability after a real handoff",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }


def build_summary(
    *,
    backup_service: str,
    backup_router: str,
    implementation_plan: str,
    inventory_board: str,
    batch_a_appendix: str,
    phase5_blockers: str,
    packet_helper: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, Any]:
    source_topology = audit_source_topology(backup_service, backup_router)
    phase_e_docs = audit_phase_e_docs(
        implementation_plan,
        inventory_board,
        batch_a_appendix,
    )
    phase5 = audit_phase5_blockers(phase5_blockers)
    helper = audit_packet_helper(packet_helper)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)

    stop_line = {
        "source_topology_ready": all(source_topology.values()),
        "phase_e_docs_ready": all(phase_e_docs.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "packet_helper_ready": all(helper.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["batch_a_live_candidate_selection_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "batch_a_live_candidate_selection_ready" and not ok
    ]
    if stop_line["batch_a_live_candidate_selection_ready"]:
        conclusion = (
            "Batch A live candidate selection is now explicit and executable across "
            "current Python source topology, Phase E planning artifacts, the Phase 5 "
            "blocker matrix, the packet-helper stop line, README index, and verification "
            "map. Exports remain the first truthful live owner-flip candidate because the "
            "repo currently shows one route-driven Python export write path. Backups now "
            "have public/manual + cron producer transfer, repo-local Rust-produced "
            "archive/list parity, published exact-match artifact-worker smoke, and "
            "rust-only writer-attribution evidence, but final Phase E-wide Python "
            "stop-writing acceptance, cleanup-coupled backup handoff acceptance, external "
            "storage sign-off, and non-Batch-A Phase E lanes remain below completion."
        )
    else:
        conclusion = (
            "Batch A live candidate selection truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "backup_service": display_path(BACKUP_SERVICE),
            "backup_router": display_path(BACKUP_ROUTER),
            "implementation_plan": display_path(IMPLEMENTATION_PLAN),
            "inventory_board": display_path(INVENTORY_BOARD),
            "batch_a_appendix": display_path(BATCH_A_APPENDIX),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "packet_helper": display_path(PACKET_HELPER),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "selection": {
            "selected_first_candidate": "exports",
            "selected_second_candidate": "backups",
            "why_exports_first": [
                "Current repo shows one route-driven export write path: `POST /api/v1/data/export` -> `export_user_task` -> `_write_archive(...)` plus Python export cleanup.",
                "Backups now have public/manual + cron producer transfer, repo-local Rust-produced archive/list parity, published exact-match artifact-worker smoke, and rust-only writer-attribution evidence, but final Phase E-wide stop-writing acceptance, cleanup-coupled backup handoff acceptance, external storage sign-off, and non-Batch-A Phase E lanes remain below completion.",
                "The landed `/api/v1/data` public ingress and backup public-read rollback evidence remain below storage/artifact ownership handoff and Phase 5 proof.",
            ],
            "export_minimum_missing_primitives": [
                "final Phase E-wide Python stop-writing acceptance for the export path",
                "storage/artifact handoff acceptance that binds writer attribution to owner flip",
                "external storage sign-off for the claimed transfer",
            ],
            "backup_minimum_missing_primitives": [
                "final Phase E-wide Python stop-writing acceptance for the backup path",
                "cleanup-coupled backup handoff acceptance",
                "external storage sign-off for the claimed transfer",
                "non-Batch-A Phase E lane closure before Phase E completion",
            ],
        },
        "checks": {
            "source_topology": source_topology,
            "phase_e_docs": phase_e_docs,
            "phase5_blockers": phase5,
            "packet_helper": helper,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
        },
        "stop_line": stop_line,
        "non_claims": [
            "not live Rust write proof",
            "not Python stop-writing proof",
            "not rollback discoverability after a real handoff",
            "not storage/artifact ownership handoff",
            "not Phase 5 decommission",
            "not Python retirement",
        ],
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether the current repo truth keeps the first Batch A live "
            "owner-flip candidate explicit and non-overclaiming."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        backup_service=_read(BACKUP_SERVICE),
        backup_router=_read(BACKUP_ROUTER),
        implementation_plan=_read(IMPLEMENTATION_PLAN),
        inventory_board=_read(INVENTORY_BOARD),
        batch_a_appendix=_read(BATCH_A_APPENDIX),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        packet_helper=_read(PACKET_HELPER),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[batch-a-live-candidate-selection] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["batch_a_live_candidate_selection_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
