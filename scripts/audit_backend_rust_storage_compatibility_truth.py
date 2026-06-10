#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
STORAGE_MIXED_DRILL = (
    REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
)
STORAGE_MIGRATION_ADR = (
    REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
)
ROUTE_OWNER_APPROVAL_PACKET = (
    REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
)
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
STORAGE_COMPATIBILITY_READINESS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/storage_compatibility_readiness.rs"
)
STORAGE_COMPATIBILITY_READINESS_PROBE_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/bin/storage_compatibility_readiness_probe.rs"
)
STORAGE_COMPATIBILITY_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/storage-compatibility-current/summary.json"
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
        / f"backend-rust-storage-compatibility-truth-{now_utc_compact()}"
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


def audit_storage_mixed_drill(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_drill_as_compatibility_only": _has_all(
            normalized,
            "Status: recorded repo-backed mixed old/new artifact compatibility drill",
            "Scope: storage/artifact compatibility evidence only; **not** an owner handoff approval",
            "This artifact does **not** approve any storage/artifact ownership transfer.",
            "Cleanup authority remains singular and Python-owned during the drill.",
        ),
        "keeps_python_ownership_and_nonclaims_explicit": _has_all(
            normalized,
            "Python public `/api` traffic owner remains unchanged.",
            "Python remains the only storage/artifact owner for backups, exports, restore, and cleanup.",
            "The probe does **not** update Python DB/runtime ownership and does **not** introduce a second cleaner.",
            "storage migration ADR is **not approved**",
            "no artifact-class handoff is approved",
            "no public `/api` cutover is implied",
            "no Phase 5 decommission claim is unlocked",
        ),
    }


def audit_storage_migration_adr(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    recorded = _normalize(
        _section(content, "### Recorded mixed old/new artifact compatibility evidence")
    )
    return {
        "keeps_mixed_drill_as_supporting_evidence_only": _has_all(
            normalized,
            "the compatibility portion of that drill is now repo-backed in `storage-mixed-old-new-artifact-drill-20260331.md`, while cleaner-handoff proof still remains pending",
            "leader records the approver identity, keeps artifact-class handoff blocked until cleaner-handoff proof exists, and presents the new compatibility drill as supporting evidence rather than as an ownership claim",
            "current reviewed scope: storage ownership mapping, compatibility rules, and mixed old/new compatibility evidence only; no artifact-class owner handoff is currently ready for sign-off",
        ),
        "keeps_cleaner_handoff_and_owner_transfer_blocked": _has_all(
            recorded,
            "What the drill intentionally does **not** prove yet:",
            "the old cleaner is disabled before the new cleaner becomes authoritative",
            "any storage/artifact owner transfer approval",
        )
        and _has_all(
            normalized,
            "keep cleanup authority excluded from any current sign-off until old-cleaner disablement and rollback discoverability proof are both recorded",
            "cleaner-handoff / approver sign-off evidence still remain pending",
        ),
    }


def audit_route_owner_packet(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    artifact_rows = _table_rows(content, "## Included artifacts")
    storage_row = next(
        row
        for row in artifact_rows
        if row["Artifact"] == "`storage-mixed-old-new-artifact-drill-20260331.md`"
    )
    readiness_rows = _table_rows(content, "## Current repo-side readiness summary")
    storage_readiness = next(
        row
        for row in readiness_rows
        if row["Decision area"] == "Storage migration ADR"
    )
    tracking_rows = _table_rows(content, "## Sign-off tracking scaffold")
    storage_tracking = next(
        row
        for row in tracking_rows
        if row["Decision item"] == "Storage migration ADR"
    )
    return {
        "indexes_storage_drill_without_owner_transfer": _has_all(
            storage_row["Current status"],
            "recorded repo-backed compatibility drill",
        )
        and _has_all(
            storage_row["Purpose"],
            "Python discoverability/restore still work against Rust-compatible artifact layout",
            "without implying owner transfer",
        ),
        "keeps_storage_signoff_pending_on_cleaner_handoff": _has_all(
            storage_readiness["Remaining repo-side blocker"],
            "mixed old/new artifact compatibility drill is now recorded",
            "cleaner-handoff proof and external verdict are still missing",
        )
        and _has_all(
            storage_tracking["Current status"],
            "Approval-ready draft; compatibility drill recorded",
            "cleanup-authority truth stays executable and Python-owned",
            "live field evidence records current worker-backed cleanup execution",
            "cleaner-handoff proof and final external verdict still pending",
        )
        and _has_all(
            storage_tracking["Exact next action"],
            "includes the new compatibility drill in the packet",
            "keeps the ADR pending until cleaner-handoff proof exists",
        )
        and _has_all(
            normalized,
            "confirm that the storage migration ADR remains pending until cleaner-handoff proof exists",
            "using the recorded mixed old/new compatibility drill as supporting evidence",
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_storage_artifact_chain_python_owned_until_adr": _has_all(
            normalized,
            "| `/api/v1/data` export trigger + download (`POST /export`, "
            "`GET /export/{job_id}/download`) | hybrid (gateway exact-match → Rust) | "
            "production | hybrid (Rust public trigger/download handlers; Python router "
            "still mounted for rollback) | Rust | Rust | Python | Python | Gateway:",
            "| `/api/v1/data` backup trigger (`POST /backup`) | hybrid "
            "(gateway exact-match → Rust) | production | hybrid (Rust public "
            "trigger handler; Python router still mounted for rollback) | Rust | "
            "Rust | Python | Python | Gateway:",
            "| `/api/v1/data` restore trigger (`POST /restore`) | hybrid "
            "(gateway exact-match → Rust) | production | hybrid (Rust "
            "restore-start AsyncJob creation; Python restore worker still owns "
            "running/completed/failed closeout) | Rust | Python | Python | "
            "Python | Gateway:",
            "| `/api/v1/data` restore/import writes except trigger (`POST /import`; "
            "restore worker/closeout) | Python | production | Python | Python | "
            "Python | Python | Python |",
            "| `/api/v1/media` media/image pipeline | hybrid (gateway exact-match GET/OPTIONS → Rust) | production metadata-list exception with candidate_write internal helpers | hybrid (Rust metadata-list read plus direct upload/delete sidecars and candidate_write MediaAsset upload/delete helpers and list/lookup truth; Python production public writes/file-serving/generated-image runtime) | Python | n/a | Python (Rust direct upload/delete sidecars and candidate_write file write/delete/visibility prep only; no storage handoff) | Python | Gateway:",
            "/api/v1/media/{media_id}` file-serving, `/api/v1/media/upload`, `DELETE /api/v1/media/{media_id}`, and broader `/api/` remain on `DEFAULT_API_UPSTREAM`",
            "without widening into upload/delete/file-serving, generated-image storage, storage/artifact owner handoff, broad `/api` cutover, or Python retirement",
            "storage/artifact ownership remains Python until storage ADR approval",
        )
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    matrix_rows = _table_rows(content, "## Current blocker matrix")
    storage_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Storage / artifact ownership still remains Python"
    )
    normalized = _normalize(content)
    return {
        "keeps_storage_blocker_python_owned": _has_all(
            storage_row["Current ownership truth"],
            "Uploads and generated images",
            "backups, exports, restore side effects, and cleanup authority are still Python-owned",
            "mixed old/new compatibility evidence now exists",
        )
        and _has_all(
            storage_row["Why Phase 5 is still blocked"],
            "Python still owns discoverability, archive layout, restore safety, cleanup",
            "public `/api/v1/data` route authority for storage-backed artifacts",
            "helper materializers",
            "do not equal owner transfer",
        ),
        "keeps_storage_nonclaim_in_truthful_statement": _has_all(
            normalized,
            "Python retirement is still blocked by active Python ownership in public route ingress, job runtime, scheduler, and storage/artifact surfaces.",
            "storage/artifact ownership handoff",
            "completed Phase 5 Python decommission",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_storage_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_storage_compatibility_truth.py`",
            "`storage-mixed-old-new-artifact-drill-20260331.md`",
            "`storage-migration-adr-template.md`",
            "`route-owner-approval-packet-20260328.md`",
            "`storage_compatibility_readiness.rs`",
            "`storage_compatibility_readiness_probe.rs`",
            "storage_compatibility_rust_readiness_ready=true",
            "`phase5-decommission-blockers-20260329.md`",
        ),
        "keeps_storage_audit_nonclaims_explicit": _has_all(
            normalized,
            "The storage compatibility truth audit is **not** storage/artifact ownership handoff",
            "**not** cleanup-handoff proof",
            "**not** external storage sign-off",
            "**not** route-owner manifest storage flip",
            "**not** broad public `/api` cutover",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Storage compatibility truth audit")
    normalized = _normalize(section)
    return {
        "indexes_storage_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_storage_compatibility_truth.py --artifacts-dir .omx/artifacts/storage-compatibility-truth-audit",
            "storage-mixed-old-new-artifact-drill-20260331.md",
            "storage-migration-adr-template.md",
            "route-owner-approval-packet-20260328.md",
            "storage_compatibility_rust_readiness_ready=true",
            "rust/crates/api-shell/src/storage_compatibility_readiness.rs",
            "rust/crates/api-shell/src/bin/storage_compatibility_readiness_probe.rs",
            "phase5-decommission-blockers-20260329.md",
        ),
        "keeps_storage_truth_stop_line": _has_all(
            section,
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove cleanup-handoff / old-cleaner-disablement proof",
            "does **not** prove external storage sign-off",
            "does **not** prove route-owner manifest storage flip",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }


def storage_compatibility_readiness_gates(
    *,
    storage_compatibility_readiness_rs: str,
    storage_compatibility_readiness_probe_rs: str,
) -> dict[str, Any]:
    readiness_source = _normalize(storage_compatibility_readiness_rs)
    probe_source = _normalize(storage_compatibility_readiness_probe_rs)

    materializer_shape_ready = _has_all(
        readiness_source,
        "STORAGE_COMPATIBILITY_READINESS_STOP_LINE",
        "StorageCompatibilityTruthStopLine",
        "StorageCompatibilityReadinessMaterializeRequest",
        "StorageCompatibilityReadinessChecks",
        "StorageCompatibilityReadyRef",
        "StorageCompatibilityCleanupBoundaryRef",
        "StorageCompatibilityReadinessStopLine",
        "StorageCompatibilityReadinessSummary",
        "materialize_storage_compatibility_readiness_summary",
        "current_storage_compatibility_truth_stop_line",
        "storage_compatibility_required_stop_line_fields",
        "storage_compatibility_non_claims",
    )
    required_fields_ready = _has_all(
        readiness_source,
        "storage_mixed_drill_ready",
        "storage_migration_adr_ready",
        "route_owner_approval_packet_ready",
        "storage_compatibility_truth_ready",
        "REQUIRED_STOP_LINE_FIELDS",
    )
    refs_bound_ready = _has_all(
        readiness_source,
        "mixed_artifact_drill_ref",
        "python_rollback_visibility_ref",
        "python_cleanup_boundary_ref",
        "storage_compatibility_audit_ref",
        "storage_migration_adr_ref",
        "route_owner_approval_packet_ref",
        "has_evidence(&request.mixed_artifact_drill_ref)",
        "has_evidence(&request.python_rollback_visibility_ref)",
        "has_evidence(&request.python_cleanup_boundary_ref)",
        "has_evidence(&request.storage_compatibility_audit_ref)",
        "has_evidence(&request.storage_migration_adr_ref)",
        "has_evidence(&request.route_owner_approval_packet_ref)",
        "has_identity_material",
        "is_ascii_alphanumeric",
        "rejects_separator_only_refs_without_owner_transfer_claims",
    )
    python_boundary_ready = _has_all(
        readiness_source,
        "python_cleanup_boundary",
        "cleanup_owner",
        '"Python".to_string()',
        "python_cleanup_boundary_bound",
        "request.truth_stop_line.storage_migration_adr_ready",
        "request.truth_stop_line.route_owner_approval_packet_ready",
    )
    false_handoff_gates_preserved = _has_all(
        readiness_source,
        "storage_artifact_handoff_ready: false",
        "cleanup_handoff_ready: false",
        "external_storage_signoff_verdict_ready: false",
        "route_owner_manifest_storage_flip_ready: false",
        "broad_public_api_cutover_ready: false",
        "phase5_decommission_ready: false",
        "python_retirement_ready: false",
    )
    nonclaims_preserved = _has_all(
        readiness_source,
        "Storage compatibility readiness is Rust materialized compatibility-only evidence",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove cleanup-handoff proof.",
        "It does not prove external storage sign-off.",
        "It does not prove route-owner manifest storage flip.",
        "It does not prove broad public /api cutover.",
        "It does not prove Phase 5 decommission.",
        "It does not prove Python retirement.",
    )
    probe_ready = _has_all(
        probe_source,
        "storage_compatibility_readiness_probe",
        "--bind-refs",
        "probe_materializes_unbound_compatibility_without_handoff_claims",
        "bound_refs_make_current_ready_but_keep_handoff_false",
        "compact_probe_json_round_trips_and_preserves_false_gates",
        "storage_compatibility_readiness",
        "storage_compatibility_current_ready",
        "storage_artifact_handoff_ready",
        "cleanup_handoff_ready",
        "route_owner_manifest_storage_flip_ready",
        "broad_public_api_cutover_ready",
        "phase5_decommission_ready",
        "python_retirement_ready",
    )
    readiness_ready = (
        materializer_shape_ready
        and required_fields_ready
        and refs_bound_ready
        and python_boundary_ready
        and false_handoff_gates_preserved
        and nonclaims_preserved
        and probe_ready
    )

    return {
        "storage_compatibility_rust_readiness_ready": readiness_ready,
        "materializer_shape_ready": materializer_shape_ready,
        "required_fields_ready": required_fields_ready,
        "refs_bound_ready": refs_bound_ready,
        "python_boundary_ready": python_boundary_ready,
        "false_handoff_gates_preserved": false_handoff_gates_preserved,
        "nonclaims_preserved": nonclaims_preserved,
        "probe_ready": probe_ready,
        "readiness_ref": display_path(STORAGE_COMPATIBILITY_READINESS_RS),
        "probe_ref": display_path(STORAGE_COMPATIBILITY_READINESS_PROBE_RS),
        "storage_artifact_handoff_ready": False,
        "cleanup_handoff_ready": False,
        "external_storage_signoff_verdict_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "broad_public_api_cutover_ready": False,
        "phase5_decommission_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Storage compatibility Rust readiness is compatibility-only "
            "evidence; it does not prove storage/artifact handoff, cleanup "
            "handoff, external storage signoff, route-owner manifest storage "
            "flip, broad /api cutover, Phase 5 decommission, or Python "
            "retirement."
        ),
    }


def _evidence_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    evidence_ref = status.get("evidence_ref")
    return (
        status.get("ready") is True
        and isinstance(evidence_ref, str)
        and bool(evidence_ref)
        and _has_identity_material(evidence_ref)
    )


def _has_identity_material(value: str) -> bool:
    return any(character.isascii() and character.isalnum() for character in value)


def storage_compatibility_current_summary_gates(
    compatibility_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not compatibility_summary:
        return {
            "storage_compatibility_current_ready": False,
            "mixed_artifact_drill_current_ready": False,
            "python_rollback_visibility_current_ready": False,
            "python_cleanup_boundary_current_ready": False,
            "storage_compatibility_dependency_chain_ready": False,
            "storage_compatibility_nonclaims_preserved": False,
        }

    drill_ready = _evidence_ref_ready(compatibility_summary.get("mixed_artifact_drill"))
    rollback_ready = _evidence_ref_ready(
        compatibility_summary.get("python_rollback_visibility")
    )
    cleanup_boundary = compatibility_summary.get("python_cleanup_boundary")
    cleanup_ready = (
        _evidence_ref_ready(cleanup_boundary)
        and isinstance(cleanup_boundary, dict)
        and cleanup_boundary.get("cleanup_owner") == "Python"
    )

    stop_line = compatibility_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("storage_mixed_drill_ready") is True
        and stop_line.get("storage_migration_adr_ready") is True
        and stop_line.get("route_owner_approval_packet_ready") is True
        and stop_line.get("storage_compatibility_truth_ready") is True
    )

    non_claims = " ".join(compatibility_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove storage/artifact ownership handoff." in non_claims
        and "It does not prove cleanup-handoff proof." in non_claims
        and "It does not prove external storage sign-off." in non_claims
        and "It does not prove route-owner manifest storage flip." in non_claims
        and "It does not prove broad public /api cutover." in non_claims
        and "It does not prove Phase 5 decommission." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        drill_ready
        and rollback_ready
        and cleanup_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "storage_compatibility_current_ready": current_ready,
        "mixed_artifact_drill_current_ready": drill_ready,
        "python_rollback_visibility_current_ready": rollback_ready,
        "python_cleanup_boundary_current_ready": cleanup_ready,
        "storage_compatibility_dependency_chain_ready": dependency_ready,
        "storage_compatibility_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    storage_mixed_drill: str,
    storage_migration_adr: str,
    route_owner_approval_packet: str,
    route_owner_manifest: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
    storage_compatibility_readiness_rs: str,
    storage_compatibility_readiness_probe_rs: str,
    storage_compatibility_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    drill = audit_storage_mixed_drill(storage_mixed_drill)
    storage_adr = audit_storage_migration_adr(storage_migration_adr)
    approval_packet = audit_route_owner_packet(route_owner_approval_packet)
    manifest = audit_route_owner_manifest(route_owner_manifest)
    phase5 = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    storage_compatibility_current = storage_compatibility_current_summary_gates(
        storage_compatibility_summary
    )
    storage_compatibility_rust_readiness = storage_compatibility_readiness_gates(
        storage_compatibility_readiness_rs=storage_compatibility_readiness_rs,
        storage_compatibility_readiness_probe_rs=storage_compatibility_readiness_probe_rs,
    )
    stop_line = {
        "storage_mixed_drill_ready": all(drill.values()),
        "storage_migration_adr_ready": all(storage_adr.values()),
        "route_owner_approval_packet_ready": all(approval_packet.values()),
        "route_owner_manifest_ready": all(manifest.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
        "storage_compatibility_rust_readiness_ready": (
            storage_compatibility_rust_readiness[
                "storage_compatibility_rust_readiness_ready"
            ]
        ),
    }
    stop_line["storage_compatibility_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "storage_compatibility_truth_ready" and not ok
    ]
    if stop_line["storage_compatibility_truth_ready"]:
        conclusion = (
            "Storage mixed old/new artifact compatibility truth is now explicit and executable "
            "across the recorded drill, storage ADR, route-owner approval packet, "
            "route-owner manifest, Phase 5 blocker matrix, README index, and verification "
            "map. The repo keeps this evidence as compatibility-only support for a "
            "still-Python-owned storage chain; cleanup-handoff, artifact owner transfer, "
            "external storage signoff, route-owner manifest storage flip, broad public "
            "`/api` cutover, Phase 5 decommission, and Python retirement "
            "remain outside the current scope."
        )
    else:
        conclusion = (
            "Storage mixed old/new artifact compatibility truth still drifts across "
            "repo-facing artifacts: " + ", ".join(failing_checks) + "."
        )

    return {
        "files": {
            "storage_mixed_drill": display_path(STORAGE_MIXED_DRILL),
            "storage_migration_adr": display_path(STORAGE_MIGRATION_ADR),
            "route_owner_approval_packet": display_path(ROUTE_OWNER_APPROVAL_PACKET),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "storage_compatibility_readiness_rs": display_path(
                STORAGE_COMPATIBILITY_READINESS_RS
            ),
            "storage_compatibility_readiness_probe_rs": display_path(
                STORAGE_COMPATIBILITY_READINESS_PROBE_RS
            ),
            "storage_compatibility_current_summary": display_path(
                STORAGE_COMPATIBILITY_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "storage_mixed_drill": drill,
            "storage_migration_adr": storage_adr,
            "route_owner_approval_packet": approval_packet,
            "route_owner_manifest": manifest,
            "phase5_blockers": phase5,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "storage_compatibility_current": storage_compatibility_current,
            "storage_compatibility_rust_readiness": storage_compatibility_rust_readiness,
        },
        "storage_compatibility_current": storage_compatibility_current,
        "storage_compatibility_rust_readiness": storage_compatibility_rust_readiness,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether storage mixed old/new artifact compatibility truth stays "
            "explicit and non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        storage_mixed_drill=_read(STORAGE_MIXED_DRILL),
        storage_migration_adr=_read(STORAGE_MIGRATION_ADR),
        route_owner_approval_packet=_read(ROUTE_OWNER_APPROVAL_PACKET),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        storage_compatibility_readiness_rs=_read(STORAGE_COMPATIBILITY_READINESS_RS),
        storage_compatibility_readiness_probe_rs=_read(
            STORAGE_COMPATIBILITY_READINESS_PROBE_RS
        ),
        storage_compatibility_summary=_read_json_if_exists(
            STORAGE_COMPATIBILITY_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[storage-compatibility-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["storage_compatibility_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
