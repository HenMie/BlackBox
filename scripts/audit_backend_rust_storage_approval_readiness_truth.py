#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import re

REPO_ROOT = Path(__file__).resolve().parent.parent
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
LIVE_FIELD_EVIDENCE = (
    REPO_ROOT / "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md"
)
CLEANUP_AUTHORITY_TRUTH = (
    REPO_ROOT / "scripts/audit_backend_rust_cleanup_authority_truth.py"
)
CLEANUP_AUTHORITY_LIVE_EVIDENCE_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_cleanup_authority_live_evidence.py"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
STORAGE_APPROVAL_CURRENT_VERDICT = (
    REPO_ROOT / ".omx/artifacts/storage-approval-current/summary.json"
)
STORAGE_APPROVAL_READINESS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/storage_approval_readiness.rs"
)
STORAGE_APPROVAL_READINESS_PROBE_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/bin/storage_approval_readiness_probe.rs"
)


def _summary_ref_ready(value: Any) -> bool:
    return isinstance(value, str) and bool(
        re.fullmatch(r"\.omx/artifacts/[A-Za-z0-9._-]+/summary\.json", value)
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
        / f"backend-rust-storage-approval-readiness-truth-{now_utc_compact()}"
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
    return json.loads(path.read_text())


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


def audit_storage_adr(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "storage_adr_stays_approval_ready_only": _has_all(
            normalized,
            "Status: approval-ready draft",
            "approval owner: external approver (name not yet recorded in repo)",
            "current repo state: approval-ready draft for ownership mapping and compatibility rules",
            "remaining cleanup-handoff preconditions",
            "cleanup-authority stop-line confirmation",
            "same-stack degraded-service stop-line confirmation",
            "same-stack repaired boot/repair context confirmation",
            "same-stack shared-storage visibility confirmation",
            "`scripts/audit_backend_rust_cleanup_authority_truth.py`, `scripts/audit_backend_rust_cleanup_authority_live_evidence.py`, and `docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md` as the current present-state Python-owned cleanup stop line",
            "handoff blocked until cleaner-handoff proof exists",
            "keeps the current `blackbox-rust-drill` tmp compose stack plus its degraded-at-probe truth and later same-stack repaired boot/repair context framed as operational context only",
            "adds the fresh healthy-at-probe refresh plus the current shared-storage visibility evidence",
            "no artifact-class owner handoff is currently ready for sign-off",
            "That recorded probe is specific to the current `blackbox-rust-drill` tmp compose stack, whose Python and Rust storage-visible services all bind-mount `/app/backend/storage` from `/tmp/blackbox-rust-drill/storage` in `docker inspect`.",
            "That same refresh also now records that the current Python storage-visible services `blackbox-rust-drill-blackbox-api-1`, `blackbox-rust-drill-blackbox-worker-1`, and `blackbox-rust-drill-blackbox-scheduler-1` plus the current Rust services `blackbox-rust-drill-blackbox-rust-api-1`, `blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1`, and `blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1` all share the same `/app/backend/storage` bind mount source in `docker inspect`.",
            "`blackbox-rust-drill-postgres-1` kept restarting with `initdb: error: directory \"/var/lib/postgresql/data\" exists but is not empty`",
            "`blackbox-rust-drill-blackbox-api-1` kept restarting with `socket.gaierror: [Errno -2] Name or service not known` in the current log tail.",
            ".omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/",
            "re-materialized `/tmp/blackbox-rust-drill.env` and `/tmp/blackbox-rust-drill.override.yml`",
            "`Running database migrations...` and `/health` 200.",
            ".omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/",
            "were `running` with docker inspect health `healthy`",
            "current API tail no longer showed `socket.gaierror: [Errno -2] Name or service not known`",
            "That same refresh also now records that the current Python storage-visible services",
            "plus the current Rust services",
            "all share the same `/app/backend/storage` bind mount source in `docker inspect`",
            "same-stack operational context still does **not** prove cleaner-handoff completion, artifact ownership transfer, or approver sign-off.",
            "It also does **not** prove rollback discoverability after a real handoff; that",
            "future claim requires a dedicated post-handoff cleanup rollback drill artifact",
            "rather than reusing the current same-stack Python cleanup probe.",
        ),
    }


def audit_cleanup_authority_truth(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "cleanup_authority_truth_keeps_python_stop_line": _has_all(
            normalized,
            "PYTHON_STORAGE_CLEANUP_ENABLED: bool = True",
            "RUST_STORAGE_CLEANUP_OWNER_ENABLED: bool = False",
            "Cleanup handoff requires positive disablement of the old cleaner.",
            "keep cleanup authority excluded from any current sign-off until old-cleaner disablement and rollback discoverability proof are both recorded",
            "cleanup_authority_current_ready",
            "old_python_cleaner_disabled_ready",
            "rust_cleanup_execution_ready",
            "rollback_discoverability_ready",
            "cleanup_authority_nonclaims_preserved",
            "still Python-owned",
            "Python-only and still treats old-cleaner disablement as a missing future",
            "proof rather than a completed handoff.",
            "does **not** prove cleanup-handoff / old-cleaner-disablement proof completion",
        ),
    }


def audit_live_field_evidence(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "live_field_evidence_keeps_present_state_python_scope": _has_all(
            normalized,
            "Status: recorded live field evidence for Python-owned cleanup authority only",
            "current Python worker-backed cleanup execution against mounted storage",
            "This recorded field evidence does **not** prove:",
            "cleanup-handoff / old-cleaner-disablement proof completion",
            "storage/artifact ownership handoff",
            "external approver sign-off",
            "Phase 5 decommission",
            "Python retirement",
        ),
    }


def audit_live_evidence_audit(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "live_evidence_audit_keeps_storage_scope_truthful": _has_all(
            normalized,
            "cleanup-authority-live-field-evidence-20260407.md",
            "storage-migration-adr-template.md",
            "route-owner-approval-packet-20260328.md",
            "phase5-decommission-blockers-20260329.md",
            "README.md",
            "verification-evidence.md",
            "present-state Python-owned cleanup only",
            "cleanup-handoff / old-cleaner-disablement proof completion",
            "storage/artifact ownership handoff",
            "external approver sign-off",
            "Phase 5 decommission",
            "Python retirement",
        ),
    }


def audit_approval_packet(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    included_rows = _table_rows(content, "## Included artifacts")
    live_row = next(
        (
            row
            for row in included_rows
            if row["Artifact"] == "`cleanup-authority-live-field-evidence-20260407.md`"
        ),
        None,
    )
    readiness_rows = _table_rows(content, "## Current repo-side readiness summary")
    storage_ready_row = next(
        row for row in readiness_rows if row["Decision area"] == "Storage migration ADR"
    )
    signoff_rows = _table_rows(content, "## Sign-off tracking scaffold")
    storage_signoff_row = next(
        row for row in signoff_rows if row["Decision item"] == "Storage migration ADR"
    )
    return {
        "approval_packet_keeps_storage_pending": (
            live_row is not None
            and live_row["Current status"] == "recorded live field evidence"
            and _has_all(
                live_row["Purpose"],
                "current Python worker-backed cleanup execution",
                "without implying cleaner-handoff completion",
            )
        )
        and _has_all(
            storage_ready_row["Remaining repo-side blocker"],
            "mixed old/new artifact compatibility drill is now recorded",
            "cleaner-handoff proof and external verdict are still missing",
        )
        and _has_all(
            storage_signoff_row["Repo-side evidence bundle"],
            "`cleanup-authority-live-field-evidence-20260407.md`",
            "`scripts/audit_backend_rust_cleanup_authority_live_evidence.py`",
        )
        and _has_all(
            storage_signoff_row["Current status"],
            "Approval-ready draft",
            "compatibility drill recorded",
            "cleanup-authority truth stays executable and Python-owned",
            "live field evidence records current worker-backed cleanup execution",
            "current `blackbox-rust-drill` tmp compose stack",
            "degraded postgres/api siblings",
            "later same-stack repair attempt now records healthy postgres/api recovery for that tmp stack as operational context only",
            "cleaner-handoff proof and final external verdict still pending",
            "the current Python storage-visible services and the Rust services all bind-mounting `/app/backend/storage` from `/tmp/blackbox-rust-drill/storage` in `docker inspect`",
        )
        and _has_all(
            storage_signoff_row["Sign-off record to capture"],
            "approved artifact classes",
            "remaining cleanup-handoff preconditions",
            "cleanup-authority stop-line confirmation",
            "same-stack degraded-service stop-line confirmation",
            "same-stack repaired boot/repair context confirmation",
            "same-stack shared-storage visibility confirmation",
            "any extra artifact compatibility requirements",
        )
        and _has_all(
            storage_signoff_row["Exact next action"],
            "includes the new compatibility drill plus both cleanup-authority audits and the live field evidence in the packet",
            "degraded-at-probe truth and later same-stack repaired live boot/repair context",
            "fresh healthy-at-probe refresh plus the current shared-storage visibility evidence",
            "keeps the ADR pending until cleaner-handoff proof exists",
            "do not treat that same-stack probe bundle as rollback discoverability after a real handoff",
            "dedicated post-handoff cleanup rollback drill artifact",
        )
        and _has_all(
            normalized,
            "- [ ] storage migration ADR approved",
        ),
        "approval_packet_indexes_storage_scope_and_evidence": _has_all(
            normalized,
            "`storage-migration-adr-template.md`",
            "`storage-mixed-old-new-artifact-drill-20260331.md`",
            "`cleanup-authority-live-field-evidence-20260407.md`",
            "`scripts/audit_backend_rust_cleanup_authority_truth.py`",
            "`scripts/audit_backend_rust_cleanup_authority_live_evidence.py`",
            "approved artifact classes",
            "remaining cleanup-handoff preconditions",
            "cleanup-authority stop-line confirmation",
            "same-stack degraded-service stop-line confirmation",
            "same-stack repaired boot/repair context confirmation",
            "same-stack shared-storage visibility confirmation",
            "compatibility evidence now exists, but external sign-off still cannot unblock storage/artifact handoff without cleanup-authority proof",
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "route_owner_manifest_keeps_storage_columns_pending": _has_all(
            normalized,
            "| `/api/v1/data` export trigger + download (`POST /export`, `GET /export/{job_id}/download`) | Rust-owned route-family (exact POST /export and download GET -> Rust; no mounted Python export public ingress rollback target) | production | Rust AsyncJob/export closeout for narrow runtime lane; Python export route is compatibility/reference only and not mounted; Python storage/archive residuals remain below ingress | Rust for export job emission | Rust worker lane only; no broad scheduler handoff | Python |",
            "POST export trigger and download GET are Rust-owned public ingress; archive discoverability and storage owner chain remain Python-owned until later handoff",
            "| `/api/v1/data` backup trigger (`POST /backup`) | Rust-owned route-family (exact backup trigger exception -> Rust; no mounted Python backup public ingress rollback target) | production | Rust AsyncJob/backup closeout for the narrow runtime lane; Python route is compatibility/reference only and not mounted | Rust for manual and cron backup producer entrypoints when enabled | Python scheduler remains authoritative; Rust has no full scheduler handoff | Python |",
            "Rust-owned exact backup trigger public ingress; retention/cleanup/storage owner chain remains pending below the ingress boundary",
            "| `/api/v1/data` restore trigger (`POST /restore`) | Rust-owned route-family (exact restore trigger exception -> Rust; no mounted Python restore public ingress rollback target) | production | Rust for restore-start AsyncJob creation at public ingress; Python owns restore runtime/import closeout below ingress | Rust emits Python restore_user_task | Python | Python |",
            "Exact restore trigger public ingress is not mounted in Python FastAPI; this is not restore runtime, import closeout, uploads extraction, storage/artifact rollback, broad /api cutover, or Python retirement",
            "| `/api/v1/data` import trigger (`POST /import`) | Rust-owned route-family (exact import trigger exception -> Rust; no mounted Python import public ingress rollback target) | production exact import trigger exception | Rust for exact import trigger replace import and AsyncJob closeout; restore runtime closeout beyond this route remains separate | Rust for import AsyncJob creation/closeout on the exact trigger only | Python outside route-scoped vector rebuild enqueue; no broad scheduler/runtime handoff | Python for broad backup/export/restore artifacts and cleanup authority; Rust owns only the exact import upload temp archive consumption/staging side effects for this route |",
            "restore/import runtime closeout beyond this route, scheduler/runtime, storage/artifact handoff, broad /api, approval/review closure, and Python retirement remain nonclaims",
            "| `/api/v1/data` restore/import runtime closeout residuals | Python for restore/import runtime closeout residuals below public ingress; public /api/v1/data ingress routes are Rust-owned exact exceptions |",
            "Residual restore/import runtime closeout, archive/import follow-up, and storage/artifact cleanup remain Python-owned below exact Rust public ingress exceptions",
            "| `/api/v1/media` media/image pipeline | Rust-owned route-family (gateway exact/UUID media list/upload/file-serving/delete exceptions → Rust; no mounted Python media rollback target) | production media list/upload/file-serving/delete route-family retirement with generated-image/runtime residuals | Rust public upload MediaAsset create and public delete MediaAsset delete; Rust public media metadata-list/file-serving handlers own route-scoped user MediaAsset reads and file-serving lookup; Python generated-image runtime, media auto-tag/Vision side effects, and residual broad storage-backed flows remain outside this slice | Python/generated-image pipeline and media auto-tag/Vision side effects | n/a | Rust route-scoped user media only; broad storage/artifact ownership handoff remains Python/pending |",
            "without widening into generated-image runtime, media auto-tag/Vision side effects, broad storage/artifact owner handoff, broad `/api` cutover, or Python retirement",
            "storage/artifact ownership remains Python until storage ADR approval",
        )
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "phase5_keeps_storage_gate_open": _has_all(
            normalized,
            "Python retirement is also still blocked by open approval/review gates for the route-owner artifact set, job semantics ADR, storage migration ADR, and first live shadow sample-set review.",
            "storage/artifact ownership handoff",
            "completed Phase 5 Python decommission",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_storage_approval_readiness_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_storage_approval_readiness_truth.py`",
            "`storage-migration-adr-template.md`",
            "`route-owner-approval-packet-20260328.md`",
            "`cleanup-authority-live-field-evidence-20260407.md`",
            "`audit_backend_rust_cleanup_authority_truth.py`",
            "`audit_backend_rust_cleanup_authority_live_evidence.py`",
            "`phase5-decommission-blockers-20260329.md`",
            "`audit_backend_rust_cleanup_authority_live_evidence.py` now audits that recorded field evidence across the storage ADR, route-owner packet, Phase 5 blocker matrix, README, and verification map",
            "`storage_approval_readiness.rs`",
            "`storage_approval_readiness_probe.rs`",
            "storage_approval_rust_readiness_ready=true",
            "reviewer-facing cleanup-authority stop line plus recorded live worker-backed cleanup execution both stay explicitly Python-owned",
            "same-stack degraded-at-probe truth plus the later repaired live boot/repair context",
            ".omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/",
            "current Python storage-visible services",
            "plus current Rust services",
            "all sharing the same `/app/backend/storage` bind mount source in `docker inspect`",
        ),
        "keeps_storage_approval_nonclaims_explicit": _has_all(
            normalized,
            "The storage approval-readiness truth audit is **not** storage/artifact ownership handoff",
            "**not** external approver sign-off",
            "**not** cleanup-handoff / old-cleaner-disablement proof completion",
            "**not** broad `/api` cutover",
            "**not** Phase 5 decommission",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Storage approval-readiness truth audit")
    normalized = _normalize(section)
    return {
        "indexes_storage_approval_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_storage_approval_readiness_truth.py --artifacts-dir .omx/artifacts/storage-approval-readiness-truth-audit",
            "storage_approval_rust_readiness_ready=true",
            "rust/crates/api-shell/src/storage_approval_readiness.rs",
            "rust/crates/api-shell/src/bin/storage_approval_readiness_probe.rs",
            "storage-migration-adr-template.md",
            "route-owner-approval-packet-20260328.md",
            "cleanup-authority-live-field-evidence-20260407.md",
            "scripts/audit_backend_rust_cleanup_authority_truth.py",
            "scripts/audit_backend_rust_cleanup_authority_live_evidence.py",
            "phase5-decommission-blockers-20260329.md",
            "cleanup authority still frozen as a Python-owned stop line",
            "present-state Python ownership only",
            "Python storage-visible services and the current Rust services",
            "all share `/app/backend/storage` from `/tmp/blackbox-rust-drill/storage` in `docker inspect`",
            "present-state operational context only, not",
            "rollback discoverability after a real handoff or a rollback-capable",
            "control plane; that future claim still requires a dedicated post-handoff",
            "cleanup rollback drill artifact.",
            "degraded postgres and API siblings during that probe",
            "later same-stack repaired live boot/repair evidence remains operational context only rather than approval or handoff proof",
            "Python storage-visible services and the current Rust services",
            "all share `/app/backend/storage` from `/tmp/blackbox-rust-drill/storage` in `docker inspect`",
        ),
        "keeps_storage_approval_truth_stop_line": _has_all(
            section,
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove external approver sign-off",
            "does **not** prove cleanup-handoff / old-cleaner-disablement proof completion",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }


def required_storage_approval_verdict_fields() -> list[str]:
    return [
        "external_storage_approver_identity",
        "verdict",
        "verdict_date",
        "approved_artifact_classes",
        "cleanup_handoff_summary_ref",
        "route_owner_manifest_storage_flip_ref",
        "storage_migration_adr_approval_ref",
        "remaining_preconditions",
        "owner_handoff_claimed",
    ]


def storage_approval_verdict_gates(
    storage_approval_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not storage_approval_summary:
        return {
            "storage_approval_verdict_ready": False,
            "storage_approval_verdict_field_shape_ready": False,
            "storage_approval_verdict_nonclaims_preserved": False,
        }

    stop_line = storage_approval_summary.get("stop_line", {})
    verdict = storage_approval_summary.get("storage_approval_verdict")
    if not isinstance(verdict, dict):
        verdict = storage_approval_summary.get("verdict_packet")
    if not isinstance(verdict, dict):
        verdict = {}
    approved_classes = verdict.get("approved_artifact_classes")
    non_claims = " ".join(storage_approval_summary.get("non_claims", []))
    field_shape_ready = (
        all(field in verdict for field in required_storage_approval_verdict_fields())
        and isinstance(verdict.get("external_storage_approver_identity"), str)
        and any(ch.isalnum() for ch in verdict.get("external_storage_approver_identity"))
        and verdict.get("verdict") == "approved"
        and isinstance(verdict.get("verdict_date"), str)
        and any(ch.isalnum() for ch in verdict.get("verdict_date"))
        and isinstance(approved_classes, list)
        and set(approved_classes)
        >= {
            "backup_artifact",
            "export_artifact",
            "restore_artifact",
            "upload_media_generated_image",
        }
        and isinstance(verdict.get("cleanup_handoff_summary_ref"), str)
        and _summary_ref_ready(verdict.get("cleanup_handoff_summary_ref"))
        and isinstance(verdict.get("route_owner_manifest_storage_flip_ref"), str)
        and _summary_ref_ready(verdict.get("route_owner_manifest_storage_flip_ref"))
        and isinstance(verdict.get("storage_migration_adr_approval_ref"), str)
        and _summary_ref_ready(verdict.get("storage_migration_adr_approval_ref"))
        and verdict.get("remaining_preconditions") == []
        and verdict.get("owner_handoff_claimed") is False
    )
    nonclaims_preserved = (
        "It does not prove storage/artifact ownership handoff." in non_claims
        and "It does not prove live cleanup handoff." in non_claims
        and "It does not prove broad public /api cutover." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    verdict_ready = (
        stop_line.get("storage_approval_verdict_ready") is True
        and stop_line.get("cleanup_handoff_evidence_summary_ready") is True
        and stop_line.get("route_owner_manifest_storage_flip_ready") is True
        and field_shape_ready
        and nonclaims_preserved
    )
    return {
        "storage_approval_verdict_ready": verdict_ready,
        "storage_approval_verdict_field_shape_ready": field_shape_ready,
        "storage_approval_verdict_nonclaims_preserved": nonclaims_preserved,
    }


def storage_approval_readiness_gates(
    *,
    storage_approval_readiness_rs: str,
    storage_approval_readiness_probe_rs: str,
) -> dict[str, Any]:
    readiness_source = _normalize(storage_approval_readiness_rs)
    probe_source = _normalize(storage_approval_readiness_probe_rs)

    verdict_shape_ready = _has_all(
        readiness_source,
        "StorageApprovalVerdict",
        "StorageApprovalReadinessMaterializeRequest",
        "StorageApprovalReadinessSummary",
        "StorageApprovalVerdictGates",
        "StorageApprovalReadinessStopLine",
        "materialize_storage_approval_readiness_summary",
        "storage_approval_verdict_ready",
        "storage_approval_verdict_field_shape_ready",
        "storage_approval_verdict_nonclaims_preserved",
        "cleanup_handoff_evidence_summary_ready",
        "route_owner_manifest_storage_flip_ready",
    )
    required_fields_ready = _has_all(
        readiness_source,
        "external_storage_approver_identity",
        "verdict",
        "verdict_date",
        "approved_artifact_classes",
        "cleanup_handoff_summary_ref",
        "route_owner_manifest_storage_flip_ref",
        "storage_migration_adr_approval_ref",
        "remaining_preconditions",
        "owner_handoff_claimed",
    )
    approved_artifact_classes_ready = _has_all(
        readiness_source,
        '"backup_artifact"',
        '"export_artifact"',
        '"restore_artifact"',
        '"upload_media_generated_image"',
        "REQUIRED_APPROVED_ARTIFACT_CLASSES",
        "missing_approved_artifact_classes",
        "missing_classes.is_empty()",
    )
    verdict_validation_ready = _has_all(
        readiness_source,
        "fn has_material_evidence(value: &str) -> bool",
        "fn storage_approval_dependency_ref_shape_ready(reference: &str) -> bool",
        "has_material_evidence(&verdict.external_storage_approver_identity)",
        'verdict.verdict == "approved"',
        "has_material_evidence(&verdict.verdict_date)",
        "storage_approval_dependency_ref_shape_ready(",
        "verdict.cleanup_handoff_summary_ref",
        "verdict.route_owner_manifest_storage_flip_ref",
        "restore_artifact_summary_ref_shape_ready(",
        "verdict.storage_migration_adr_approval_ref",
        "storage_approval_verdict_rejects_separator_only_material_refs",
        "storage_approval_verdict_rejects_placeholder_cleanup_handoff_ref",
        "storage_approval_verdict_rejects_docs_path_storage_migration_adr_ref",
        "verdict.remaining_preconditions.is_empty()",
        "!verdict.owner_handoff_claimed",
    )
    false_handoff_gates_preserved = _has_all(
        readiness_source,
        "storage_artifact_handoff_ready: false",
        "broad_api_cutover_ready: false",
        "python_retirement_ready: false",
    )
    nonclaims_preserved = _has_all(
        readiness_source,
        "Storage approval readiness is approval-chain evidence only",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove live cleanup handoff.",
        "It does not prove broad public /api cutover.",
        "It does not prove Python retirement.",
    )
    probe_ready = _has_all(
        probe_source,
        "storage_approval_readiness_probe",
        "--sample-verdict",
        "probe_materializes_approver_pending_without_handoff_claims",
        "sample_verdict_probe_stays_approval_only",
        "compact_probe_json_round_trips_and_preserves_stop_lines",
        "storage_approval_readiness",
        "storage_approval_verdict_ready",
        "cleanup_handoff_evidence_summary_ready",
        "route_owner_manifest_storage_flip_ready",
        "storage_artifact_handoff_ready",
        "broad_api_cutover_ready",
        "python_retirement_ready",
    )
    readiness_ready = (
        verdict_shape_ready
        and required_fields_ready
        and approved_artifact_classes_ready
        and verdict_validation_ready
        and false_handoff_gates_preserved
        and nonclaims_preserved
        and probe_ready
    )

    return {
        "storage_approval_rust_readiness_ready": readiness_ready,
        "verdict_shape_ready": verdict_shape_ready,
        "required_fields_ready": required_fields_ready,
        "approved_artifact_classes_ready": approved_artifact_classes_ready,
        "verdict_validation_ready": verdict_validation_ready,
        "false_handoff_gates_preserved": false_handoff_gates_preserved,
        "nonclaims_preserved": nonclaims_preserved,
        "probe_ready": probe_ready,
        "readiness_ref": display_path(STORAGE_APPROVAL_READINESS_RS),
        "probe_ref": display_path(STORAGE_APPROVAL_READINESS_PROBE_RS),
        "storage_artifact_handoff_ready": False,
        "live_cleanup_handoff_ready": False,
        "broad_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Storage approval Rust readiness is approval-chain evidence only; "
            "it does not prove storage/artifact handoff, live cleanup handoff, "
            "broad /api cutover, or Python retirement."
        ),
    }


def build_summary(
    *,
    storage_migration_adr: str,
    route_owner_approval_packet: str,
    route_owner_manifest: str,
    phase5_blockers: str,
    live_field_evidence: str,
    cleanup_authority_truth: str,
    cleanup_authority_live_evidence_audit: str,
    storage_approval_readiness_rs: str,
    storage_approval_readiness_probe_rs: str,
    backend_rust_readme: str,
    verification_evidence: str,
    storage_approval_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    adr = audit_storage_adr(storage_migration_adr)
    packet = audit_approval_packet(route_owner_approval_packet)
    manifest = audit_route_owner_manifest(route_owner_manifest)
    phase5 = audit_phase5_blockers(phase5_blockers)
    live_evidence = audit_live_field_evidence(live_field_evidence)
    cleanup_truth = audit_cleanup_authority_truth(cleanup_authority_truth)
    live_evidence_audit = audit_live_evidence_audit(
        cleanup_authority_live_evidence_audit
    )
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    storage_approval_current_verdict = storage_approval_verdict_gates(
        storage_approval_summary
    )
    storage_approval_rust_readiness = storage_approval_readiness_gates(
        storage_approval_readiness_rs=storage_approval_readiness_rs,
        storage_approval_readiness_probe_rs=storage_approval_readiness_probe_rs,
    )

    stop_line = {
        "storage_migration_adr_ready": all(adr.values()),
        "route_owner_approval_packet_ready": all(packet.values()),
        "route_owner_manifest_ready": all(manifest.values()),
        "phase5_blockers_ready": all(phase5.values()),
        "live_field_evidence_ready": all(live_evidence.values()),
        "cleanup_authority_truth_ready": all(cleanup_truth.values()),
        "cleanup_authority_live_evidence_audit_ready": all(
            live_evidence_audit.values()
        ),
        "storage_approval_rust_readiness_ready": storage_approval_rust_readiness[
            "storage_approval_rust_readiness_ready"
        ],
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["storage_approval_readiness_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "storage_approval_readiness_truth_ready" and not ok
    ]
    if storage_approval_current_verdict["storage_approval_verdict_ready"]:
        conclusion = (
            "Storage approval-readiness truth is explicit and a current external "
            "storage approval verdict is bound. That approval remains separate from "
            "storage/artifact ownership handoff, broad /api cutover, and Python "
            "retirement."
        )
    elif stop_line["storage_approval_readiness_truth_ready"]:
        conclusion = (
            "Storage approval-readiness truth is now explicit and executable across the "
            "storage ADR, route-owner approval packet, route-owner manifest, Phase 5 "
            "blocker matrix, README index, and verification map. The repo keeps storage "
            "migration at approval-ready plus approver-pending state rather than drifting "
            "into owner handoff or decommission claims."
        )
    else:
        conclusion = (
            "Storage approval-readiness truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "storage_migration_adr": display_path(STORAGE_MIGRATION_ADR),
            "route_owner_approval_packet": display_path(ROUTE_OWNER_APPROVAL_PACKET),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "live_field_evidence": display_path(LIVE_FIELD_EVIDENCE),
            "cleanup_authority_truth": display_path(CLEANUP_AUTHORITY_TRUTH),
            "cleanup_authority_live_evidence_audit": display_path(
                CLEANUP_AUTHORITY_LIVE_EVIDENCE_AUDIT
            ),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "storage_approval_current_verdict": display_path(
                STORAGE_APPROVAL_CURRENT_VERDICT
            ),
            "storage_approval_readiness_rs": display_path(STORAGE_APPROVAL_READINESS_RS),
            "storage_approval_readiness_probe_rs": display_path(
                STORAGE_APPROVAL_READINESS_PROBE_RS
            ),
        },
        "checks": {
            "storage_migration_adr": adr,
            "route_owner_approval_packet": packet,
            "route_owner_manifest": manifest,
            "phase5_blockers": phase5,
            "live_field_evidence": live_evidence,
            "cleanup_authority_truth": cleanup_truth,
            "cleanup_authority_live_evidence_audit": live_evidence_audit,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "storage_approval_current_verdict": storage_approval_current_verdict,
            "storage_approval_rust_readiness": storage_approval_rust_readiness,
        },
        "stop_line": stop_line,
        "storage_approval_current_verdict": storage_approval_current_verdict,
        "storage_approval_rust_readiness": storage_approval_rust_readiness,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether storage approval-readiness truth stays explicit and "
            "non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        storage_migration_adr=_read(STORAGE_MIGRATION_ADR),
        route_owner_approval_packet=_read(ROUTE_OWNER_APPROVAL_PACKET),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        live_field_evidence=_read(LIVE_FIELD_EVIDENCE),
        cleanup_authority_truth=_read(CLEANUP_AUTHORITY_TRUTH),
        cleanup_authority_live_evidence_audit=_read(
            CLEANUP_AUTHORITY_LIVE_EVIDENCE_AUDIT
        ),
        storage_approval_readiness_rs=_read(STORAGE_APPROVAL_READINESS_RS),
        storage_approval_readiness_probe_rs=_read(STORAGE_APPROVAL_READINESS_PROBE_RS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        storage_approval_summary=_read_json_if_exists(STORAGE_APPROVAL_CURRENT_VERDICT),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[storage-approval-readiness-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["storage_approval_readiness_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
