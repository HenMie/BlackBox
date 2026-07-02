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
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
STORAGE_ARTIFACT_HANDOFF_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/storage-artifact-handoff-current/summary.json"
)
STORAGE_ARTIFACT_HANDOFF_MATRIX_CURRENT_RESTORE_PREREQS = (
    REPO_ROOT
    / ".omx/artifacts"
    / "storage-artifact-handoff-matrix-current-restore-prereqs"
    / "storage-artifact-handoff-matrix-truth-summary.json"
)
RESTORE_AFTER_EFFECTS_CURRENT_BOUND_PROOF_ROWS = (
    REPO_ROOT / ".omx/artifacts/restore-after-effects-current-bound-proof-rows/summary.json"
)
RESTORE_AFTER_EFFECTS_ROLLBACK_CURRENT = (
    REPO_ROOT / ".omx/artifacts/restore-after-effects-rollback-current/summary.json"
)
STORAGE_ARTIFACT_HANDOFF_CURRENT_SUMMARY_PROBE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/bin/storage_artifact_handoff_current_summary_probe.rs"
)
BACKUP_EXPORT_ARCHIVE_STORAGE_READINESS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/backup_export_archive_storage_readiness.rs"
)
BACKUP_EXPORT_ARCHIVE_STORAGE_READINESS_PROBE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/bin/backup_export_archive_storage_readiness_probe.rs"
)
MEDIA_GENERATED_IMAGE_STORAGE_READINESS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/media_generated_image_storage_readiness.rs"
)
MEDIA_GENERATED_IMAGE_STORAGE_READINESS_PROBE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/bin/media_generated_image_storage_readiness_probe.rs"
)
STORAGE_ARTIFACT_BLOCKER_READINESS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/storage_artifact_blocker_readiness.rs"
)
STORAGE_ARTIFACT_BLOCKER_READINESS_PROBE_RS = (
    REPO_ROOT
    / "rust/crates/api-shell/src/bin/storage_artifact_blocker_readiness_probe.rs"
)
EXPECTED_STORAGE_ARTIFACT_DOMAINS = (
    "export_artifact",
    "backup_artifact",
    "restore_artifact",
    "upload_media_generated_image",
    "cleanup_authority",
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
        / f"backend-rust-storage-artifact-blocker-truth-{now_utc_compact()}"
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
    ownership = _normalize(_section(content, "## Ownership truths that matter most"))
    truthful_statement = _normalize(_section(content, "## Truthful current statement"))
    matrix_rows = _table_rows(content, "## Current blocker matrix")
    storage_row = next(
        row
        for row in matrix_rows
        if row["Blocker"] == "Storage / artifact ownership still remains Python"
    )
    return {
        "indexes_storage_blocker_sub_audits": _has_all(
            storage_row["Exact repo evidence"],
            "scripts/audit_backend_rust_storage_compatibility_truth.py",
            "scripts/audit_backend_rust_cleanup_authority_truth.py",
            "scripts/audit_backend_rust_cleanup_authority_live_evidence.py",
            "scripts/audit_backend_rust_media_owner_truth.py",
            "scripts/audit_backend_rust_export_restore_owner_truth.py",
            "scripts/audit_backend_rust_backup_restore_followup_truth.py",
            "scripts/audit_backend_rust_backup_public_helper_truth.py",
            "scripts/audit_backend_rust_backup_public_read_review_evidence.py",
            "scripts/audit_backend_rust_backup_public_read_live_rollback.py",
            "scripts/audit_backend_rust_storage_approval_readiness_truth.py",
            "scripts/audit_backend_rust_cleanup_handoff_missing_primitives.py",
            "scripts/audit_backend_rust_batch_a_backup_writer_feasibility.py",
            "scripts/audit_backend_rust_phase_e_batch_b_prep_truth.py",
        ),
        "keeps_storage_blocker_as_python_only_stop_line": _has_all(
            storage_row["Current ownership truth"],
            "Generated images, backups, exports, restore side effects, cleanup authority, and broad storage/artifact ownership are still Python-owned/pending",
            "route-scoped user media upload/delete file effects now land on Rust for the public media gateway exceptions",
            "generated-image runtime, media auto-tag/Vision side effects, rollback discoverability, archive layout, restore safety, and cleanup authority remain Python-owned/pending",
        )
        and _has_all(
            storage_row["Why Phase 5 is still blocked"],
            "Python still owns discoverability, archive layout, restore safety, cleanup, generated-image runtime/storage side effects, and broad storage/artifact authority for storage-backed artifacts; exact import trigger routing plus Rust public media list/upload/file-serving/delete routing are route-scoped Rust exceptions only, not broad storage/runtime handoff, and helper materializers, live cleanup field evidence, reviewer-facing narrow backup public-read evidence, narrow public-read/import/media route evidence, and the live rollback drill do not equal owner transfer",
        )
        and _has_all(
            ownership,
            "compatibility, cleanup-authority, current worker-backed cleanup field evidence, media/image, export/restore, the landed `backup_restore_vector_rebuild_followup` anchor plus candidate_write restore-start job-emitter prep helper plus its route-level non-basename archive filename guard before service lookup plus internal restore archive preflight adapter plus internal restore closeout-plan adapter plus public restore trigger exact-match ingress/job-emitter helper plus its route-level invalid filename guard before backup-list lookup plus restore_archive readability/import/profile/normalization/preflight/stage prep (including Python import-row normalization for legacy sticker tags, AICharacter profile-field clears, default conversation profile backfill, and restorable user metadata fields) plus restore_closeout_plan completed/failed closeout shape plus user-status reset prep, the route-family-specific backup public-read live rollback proof",
            "approval-pending stop lines executable",
            "prose-only owner-transfer summary",
        )
        and _has_all(
            truthful_statement,
            "The cleanup-authority live field evidence now records current Python worker-backed cleanup execution against live storage mounts, but that evidence proves present Python ownership only, not cleaner-handoff / old-cleaner-disablement proof completion or storage/artifact handoff.",
            "That recorded probe is specific to the current `blackbox-rust-drill` tmp compose stack, whose worker bind-mounts `/tmp/blackbox-rust-drill/storage` into `/app/backend/storage`.",
            ".omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/",
            "A fresh same-stack refresh recorded under `.omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/`",
            "That same refresh also records the current Python storage-visible services",
            "`blackbox-rust-drill-blackbox-scheduler-1` still bind-mounted",
            "`/tmp/blackbox-rust-drill/storage` into `/app/backend/storage`",
            "the current Rust services",
            "`blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1` had no",
            "`/app/backend/storage` bind mount in `docker inspect`",
            "Rust public API now exposes the trigger contract, and exact-match shipped trigger + download ingress can now land on Rust while storage/artifact ownership still remains Python.",
            "gateway exact-match public trigger + download traffic can now land on Rust while storage/artifact ownership remains Python",
            "optional Rust cleanup-owner candidate scaffold, and the optional resolved compose storage visibility nested as preparation-only context and scaffold-only compose shape rather than live docker inspect evidence or owner-switch proof",
            "The top-level storage/artifact blocker therefore still treats the current same-stack Python cleanup probe as present-state operational context only, not rollback discoverability after a real handoff or a rollback-capable control plane.",
            "No truthful repo-side statement can currently claim:",
            "auth-specific Python rollback target (retired; keep nonclaims explicit)",
            "storage/artifact ownership handoff",
            "full scheduler/runtime ownership handoff",
            "Python retirement",
        )
        and _has_all(
            normalized,
            "This artifact does **not** approve Phase 5 decommission.",
            "completed Phase 5 Python decommission",
        ),
        "keeps_rollback_supplement_truth_separate": _has_all(
            normalized,
            "the separate rollback-supplement Rust-produced export job/list/download",
            "the rollback-supplement job/list/download checks at 200",
            "the separate rollback-supplement Rust-produced backup job/list/restore trigger",
            "the rollback-supplement job/list checks at 200",
        ),
    }


def audit_route_owner_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_storage_artifact_rows_python_owned": _has_all(
            normalized,
            "| `/api/v1/data` export trigger + download (`POST /export`, `GET /export/{job_id}/download`) | Rust-owned route-family (exact POST /export and download GET -> Rust; no mounted Python export public ingress rollback target) | production | Rust AsyncJob/export closeout for narrow runtime lane; Python export route is compatibility/reference only and not mounted; Python storage/archive residuals remain below ingress | Rust for export job emission | Rust worker lane only; no broad scheduler handoff | Python | No mounted Python POST /api/v1/data/export or export download rollback target",
            "| `/api/v1/data` backup trigger (`POST /backup`) | Rust-owned route-family (exact backup trigger exception -> Rust; no mounted Python backup public ingress rollback target) | production | Rust AsyncJob/backup closeout for the narrow runtime lane; Python route is compatibility/reference only and not mounted | Rust for manual and cron backup producer entrypoints when enabled | Python scheduler remains authoritative; Rust has no full scheduler handoff | Python | No mounted Python POST /api/v1/data/backup rollback target",
            "| `/api/v1/data` restore trigger (`POST /restore`) | Rust-owned route-family (exact restore trigger exception -> Rust; no mounted Python restore public ingress rollback target) | production | Rust for restore-start AsyncJob creation at public ingress; Python owns restore runtime/import closeout below ingress | Rust emits Python restore_user_task | Python | Python | No mounted Python POST /api/v1/data/restore rollback target",
            "| `/api/v1/data` import trigger (`POST /import`) | Rust-owned route-family (exact import trigger exception -> Rust; no mounted Python import public ingress rollback target) | production exact import trigger exception | Rust for exact import trigger replace import and AsyncJob closeout; restore runtime closeout beyond this route remains separate | Rust for import AsyncJob creation/closeout on the exact trigger only | Python outside route-scoped vector rebuild enqueue; no broad scheduler/runtime handoff | Python for broad backup/export/restore artifacts and cleanup authority; Rust owns only the exact import upload temp archive consumption/staging side effects for this route | No mounted Python POST /api/v1/data/import rollback target",
            "| `/api/v1/data` restore/import runtime closeout residuals | Python for restore/import runtime closeout residuals below public ingress; public /api/v1/data ingress routes are Rust-owned exact exceptions | production residual runtime/storage closeout | Python for restore runtime/status closeout residuals outside exact Rust public import replacement path | Python for restore worker/runtime residuals below exact Rust backup/export/restore/import public ingress exceptions | Python | Python | No mounted Python public /api/v1/data ingress rollback target; Python residual services remain below ingress |",
            "| `/api/v1/media` media/image pipeline | Rust-owned route-family (gateway exact/UUID media list/upload/file-serving/delete exceptions → Rust; no mounted Python media rollback target) |",
            "Rust route-scoped user media only; broad storage/artifact ownership handoff remains Python/pending",
            "storage/artifact ownership remains Python until storage ADR approval",
        )
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "indexes_storage_blocker_truth_audit": _has_all(
            normalized,
            "`audit_backend_rust_storage_artifact_blocker_truth.py`",
            "`audit_backend_rust_storage_compatibility_truth.py`",
            "`audit_backend_rust_cleanup_authority_truth.py`",
            "`audit_backend_rust_cleanup_authority_live_evidence.py`",
            "`audit_backend_rust_media_owner_truth.py`",
            "`audit_backend_rust_export_restore_owner_truth.py`",
            "`audit_backend_rust_backup_restore_followup_truth.py`",
            "`audit_backend_rust_backup_public_helper_truth.py`",
            "`audit_backend_rust_backup_public_read_review_evidence.py`",
            "`audit_backend_rust_backup_public_read_live_rollback.py`",
            "`audit_backend_rust_storage_approval_readiness_truth.py`",
            "`audit_backend_rust_batch_a_backup_writer_feasibility.py`",
            "`audit_backend_rust_phase_e_batch_b_prep_truth.py`",
            "same-stack repaired cleanup live boot/repair operational context without turning it into handoff proof",
            "optional Rust cleanup-owner candidate scaffold remains preparation-only context rather than live docker inspect evidence, the optional resolved compose storage visibility remains scaffold-only compose shape rather than live docker inspect evidence, and therefore there is still no truthful live cleanup-handoff proof runner.",
            "optional Rust cleanup-owner candidate mount scaffold, optional Rust artifact-worker storage scaffold, optional resolved compose storage visibility, and optional live docker inspect storage visibility remain preparation-only context / mount evidence rather than live owner-switch, artifact-write, Python stop-writing, or rollback proof",
            "fresh healthy-at-probe refresh now sits alongside that same-stack repaired context as additional operational context only",
            "current Python storage-visible services",
            "plus current Rust services",
            "all sharing the same `/app/backend/storage` bind mount source in `docker inspect`",
            "same-stack Python cleanup probe framed as present-state operational context only",
            "rollback discoverability after a real handoff",
            "rollback-capable control plane",
            "public Rust export trigger/download contracts exist in-repo",
            "exact-match public trigger/download ingress can land on Rust",
            "archive/discoverability/storage/cleanup still remain Python-owned",
            "not export handoff proof while the shipped path remains a narrow split",
            "public `POST /api/v1/data/backup` exact-match trigger can land on Rust",
            "`JobType.BACKUP` is present",
            "`backup_artifact` candidate domain plus internal backup start/execute queue/worker plumbing beneath `/_internal/candidate-write/backup/start`",
            "repo-local Rust-produced backup archive/list parity exists through",
            "the shared Rust archive writer",
            "remaining stop-line is live",
            "shipped-worker handoff proof plus storage/artifact proof rather than absence",
            "of a public trigger",
            "dedicated post-handoff cleanup rollback drill artifact",
            "candidate_write restore-start job-emitter prep helper",
            "rejects non-basename archive filenames before ownership gate/service lookup/enqueue",
            "Rust public restore trigger handler is exact-match ingress/job-emitter only",
            "restore_archive readability/import/profile/normalization/preflight/stage prep (including Python import-row normalization for legacy sticker tags, AICharacter profile-field clears, default conversation profile backfill, and restorable user metadata fields) plus restore_closeout_plan completed/failed closeout shape plus user-status reset prep",
            "restore remains Python worker/runtime plus archive/import closeout",
            "upload/media public list/upload/file-serving/delete is Rust-owned route-scoped media truth while generated-image runtime/storage side effects remain Python-owned/pending, with candidate_write list/lookup using Rust truth, with Rust lookup+visibility-gated serve and Rust lookup-gated delete, and with the direct Rust public upload route resolving common image/pdf/video/audio byte signatures before the DB boundary, and Rust metadata guard + storage-path materializer plus internal file write/delete/visibility, MediaAsset create/delete/list/lookup, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload create/delete composite prep primitives plus generated-image rollback visibility prepare evidence as prep-only delete-request materialization plus Rust dangerous-extension / allowed MIME-prefix rechecks, checksum/content SHA-256 guard, paired PNG/JPEG/GIF/WebP dimension metadata consistency guard, common image/pdf/video/audio byte-signature mismatch guard, and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool, candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership, user-upload/generated-image candidate_write upload-composite payload-return prep branches, user-upload candidate_write delete-composite prep branch, and generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool only",
            "backup_restore_vector_rebuild_followup",
            "Phase E Batch B restore/upload prep truth",
            "The Phase E Batch B restore/upload prep truth audit now freezes restore as",
            "not restore runtime ownership handoff",
            "not restore/import status closeout handoff",
            "not generated-image runtime or broad storage ownership handoff",
            "restore_artifact_partial_prerequisites_ready=true",
            "partial restore prerequisites only",
            "`storage_artifact_handoff_current_summary_probe.rs`",
            "storage artifact handoff current summary probe records blocked-current compact JSON",
            "not storage/artifact handoff",
        ),
        "keeps_storage_blocker_nonclaims_explicit": _has_all(
            normalized,
            "`audit_backend_rust_storage_artifact_blocker_truth.py`",
            "top-level Phase 5 storage/artifact blocker audit",
            "storage/artifact ownership handoff",
            "cleanup-handoff / old-cleaner-disablement proof completion",
            "media/image runtime or storage ownership handoff",
            "backup/export/restore runtime or archive/storage ownership handoff",
            "The backup/restore vector-rebuild follow-up truth audit is **not**",
            "storage/artifact rollback handoff",
            "The backup public-helper truth audit is **not** public `/api/v1/data`",
            "The reviewer-facing backup public-read evidence audit is **not** broad public `/api` cutover",
            "Phase 5 decommission",
            "Python retirement",
        )
        and _has_all(
            normalized,
            "The storage approval-readiness truth audit is **not** storage/artifact ownership handoff",
            "The cleanup-handoff missing-primitives audit is **not** cleanup-handoff / old-cleaner-disablement proof completion",
            "The export/restore owner-boundary truth audit is **not**",
            "The media/image owner-boundary truth audit is **not** image job runtime",
            "The Phase E Batch B restore/upload prep truth audit is **not** restore runtime ownership handoff",
            "**not** restore/import status closeout handoff",
            "**not** upload/media runtime or storage ownership handoff",
            "**not** cleanup handoff",
            "**not** route-owner manifest storage flip",
            "**not** generated-image storage ownership transfer",
            "**not** Rust-side stage-and-swap parity",
        ),
        "keeps_rollback_supplement_truth_separate": _has_all(
            normalized,
            "the separate rollback-supplement Rust-produced export job",
            "those rollback-supplement checks still returned 200",
            "the separate rollback-supplement Rust-produced backup job",
            "the rollback-supplement job status and backup list checks still returned 200",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Storage/artifact blocker truth audit")
    normalized = _normalize(section)
    full_normalized = _normalize(content)
    return {
        "indexes_storage_blocker_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_storage_artifact_blocker_truth.py",
            "--artifacts-dir .omx/artifacts/storage-artifact-blocker-truth-audit",
            "`audit_backend_rust_cleanup_authority_truth.py`, `audit_backend_rust_cleanup_authority_live_evidence.py`, `audit_backend_rust_media_owner_truth.py`,",
            "`audit_backend_rust_cleanup_authority_live_evidence.py`, `audit_backend_rust_media_owner_truth.py`,",
            "audit_backend_rust_backup_public_read_live_rollback.py",
            "audit_backend_rust_phase_e_batch_b_prep_truth.py",
            "including the recorded current worker-backed cleanup field evidence plus the later same-stack repaired live boot/repair operational context plus the fresh healthy-at-probe refresh",
            ".omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/",
            "backup-writer feasibility truth only, not live writer or handoff proof",
            "Batch B restore/upload Python-owner stop-line only",
            "with the restore-start helper rejecting non-basename archive filenames before ownership gate/service lookup/enqueue and Rust public upload resolving common image/pdf/video/audio byte signatures before the DB boundary",
            "direct Rust public upload sidecar now resolves common image/pdf/video/audio byte signatures before the DB boundary",
            "generated-image rollback visibility prepare evidence as prep-only delete-request materialization",
            "so the shipped storage/artifact handoff is still incomplete.",
            "present-state operational context only, not rollback discoverability after a real handoff or a rollback-capable control plane; that future claim still requires a dedicated post-handoff cleanup rollback drill artifact.",
            "It also keeps the current shared-storage visibility explicit: earlier live-field evidence recorded Python-visible storage mounts, and the tmp-drill helper can now materialize the optional Rust cleanup-owner / artifact-worker mount shape, emit resolved compose storage visibility, and emit live docker inspect shared-storage mount evidence after the tmp stack is recreated with that override.",
            "That live mount evidence remains mount visibility only, not live shipped-worker artifact proof, Python stop-writing proof, rollback discoverability after a real handoff, storage/artifact handoff, or owner-switch proof.",
            "The fresh healthy-at-probe refresh remains operational context only.",
            "restore_artifact_partial_prerequisites_ready=true",
            "partial restore prerequisites only",
            "storage_artifact_handoff_current_summary_probe.rs",
            "blocked-current compact JSON",
            "not storage/artifact handoff",
        ),
        "keeps_storage_blocker_verification_nonclaims_explicit": _has_all(
            normalized,
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove cleanup-handoff / old-cleaner-disablement proof completion",
            "does **not** prove a live Rust cleanup owner switch",
            "does **not** prove media/image runtime or storage ownership handoff",
            "does **not** prove backup/export/restore runtime or archive/storage ownership handoff",
            "does **not** prove external approver sign-off",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        )
        and "does **not** prove export/restore state" not in normalized,
        "keeps_rollback_supplement_truth_separate": _has_all(
            full_normalized,
            "the separate rollback-supplement Rust-produced export job returned 200 for job status, export list, and download",
            "those rollback-supplement checks still returned 200",
            "the separate rollback-supplement Rust-produced backup job returned 200 for job status, backup list, and restore trigger",
            "the rollback-supplement job status and backup list checks still returned 200",
        ),
        "keeps_shared_storage_and_cleanup_context_indexed": _has_all(
            normalized,
            "It also keeps the current shared-storage visibility explicit: the Python storage-visible services and the current Rust services all share `/app/backend/storage` from `/tmp/blackbox-rust-drill/storage` in `docker inspect`.",
            "The optional Rust cleanup-owner candidate scaffold remains preparation-only context, the optional resolved compose storage visibility remains scaffold-only compose shape rather than live docker inspect evidence, and the optional live docker inspect shared-storage mount evidence is mount evidence only rather than artifact-write proof, Python stop-writing proof, rollback proof, cleanup-handoff completion, or storage/artifact ownership transfer.",
            "The optional Rust cleanup owner candidate mount scaffold only makes the repo-side override shape express candidate Rust storage visibility for future drills.",
            "The optional Rust export/backup/restore artifact worker storage scaffold only makes the repo-side override shape express the shared-storage precondition across Rust public artifact serving, Rust artifact workers, and Python rollback/discoverability services for a later isolated shipped-worker artifact proof.",
            "The optional resolved compose storage visibility only records the scaffold-only compose shape for that generated pair; none of these options by itself flips owner truth, proves live shipped-worker artifact writes, proves Python stop-writing, disables Python cleanup, or creates rollback evidence.",
            "rollback discoverability after a real handoff or a rollback-capable control plane; that future claim still requires a dedicated post-handoff cleanup rollback drill artifact.",
        ),
    }


def _artifact_domain_handoff_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("handoff_ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def storage_artifact_handoff_summary_gates(
    storage_artifact_handoff_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not storage_artifact_handoff_summary:
        return {
            "storage_artifact_handoff_current_ready": False,
            "all_storage_domains_handoff_ready": False,
            "handoff_dependency_chain_ready": False,
            "rollback_discoverability_ready": False,
            "storage_artifact_nonclaims_preserved": False,
        }

    domains = storage_artifact_handoff_summary.get("domains")
    if not isinstance(domains, dict):
        domains = storage_artifact_handoff_summary.get("artifact_domains")
    if not isinstance(domains, dict):
        domains = {}
    all_domains_ready = all(
        _artifact_domain_handoff_ready(domains.get(domain))
        for domain in EXPECTED_STORAGE_ARTIFACT_DOMAINS
    )

    stop_line = storage_artifact_handoff_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    rollback_ready = stop_line.get("rollback_discoverability_ready") is True
    dependency_ready = (
        stop_line.get("storage_artifact_handoff_ready") is True
        and stop_line.get("cleanup_handoff_evidence_summary_ready") is True
        and stop_line.get("route_owner_manifest_storage_flip_ready") is True
        and stop_line.get("storage_approval_verdict_ready") is True
        and rollback_ready
    )

    non_claims = " ".join(storage_artifact_handoff_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove broad public /api cutover." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = all_domains_ready and dependency_ready and nonclaims_preserved

    return {
        "storage_artifact_handoff_current_ready": current_ready,
        "all_storage_domains_handoff_ready": all_domains_ready,
        "handoff_dependency_chain_ready": dependency_ready,
        "rollback_discoverability_ready": rollback_ready,
        "storage_artifact_nonclaims_preserved": nonclaims_preserved,
    }


def audit_storage_artifact_handoff_current_summary_probe_source(
    source: str,
) -> dict[str, bool]:
    normalized = _normalize(source)
    return {
        "probe_materializes_current_storage_artifact_summary": _has_all(
            normalized,
            "storage_artifact_handoff_current_summary_probe [--compact]",
            "StorageArtifactHandoffCurrentSummary",
            "StorageArtifactHandoffCurrentSummaryRequest",
            "materialize_storage_artifact_handoff_current_summary(",
            "storage_artifact_handoff_contracts()",
            "fn materialize_probe_summary(",
            "fn materialize_probe_summary_json(",
            "serde_json::to_string_pretty(&summary)",
            "serde_json::to_string(&summary)",
        ),
        "probe_preserves_blocked_current_contract_checks": _has_all(
            normalized,
            "probe_materializes_blocked_storage_artifact_summary",
            "contracts_match_current_truth",
            "contracts_cover_expected_domains",
            "all_storage_domains_still_below_handoff",
            "cleanup_authority_missing_primitives_preserved",
            "restore_handoff_still_blocked",
            "media_generated_image_handoff_still_blocked",
            "non_claims_preserved",
            "summary.domains.len(), 5",
        ),
        "probe_keeps_handoff_dependency_gates_false": _has_all(
            normalized,
            "!summary.stop_line.storage_artifact_handoff_ready",
            "!summary.stop_line.cleanup_handoff_evidence_summary_ready",
            "!summary.stop_line.external_storage_signoff_verdict_ready",
            "!summary.stop_line.route_owner_manifest_storage_flip_ready",
            "!summary.stop_line.storage_approval_verdict_ready",
            "!summary.stop_line.rollback_discoverability_ready",
            "all(|domain| !domain.handoff_ready)",
            "all(|domain| domain.evidence_ref.is_empty())",
        ),
        "probe_compact_json_round_trips_without_handoff_claims": _has_all(
            normalized,
            "compact_probe_json_round_trips_and_preserves_nonclaims",
            "ProbeOptions { compact: true }",
            "let summary: blackbox_api_shell::StorageArtifactHandoffCurrentSummary =",
            "serde_json::from_str(&json).expect(\"summary json should parse\")",
            "value[\"summary_kind\"]",
            "value[\"stop_line\"][\"storage_artifact_handoff_ready\"]",
            "value[\"stop_line\"][\"external_storage_signoff_verdict_ready\"]",
            "value[\"stop_line\"][\"rollback_discoverability_ready\"]",
            "value[\"domains\"][\"cleanup_authority\"][\"source_handoff_ready\"]",
            "not a handoff authorization",
        ),
        "probe_has_no_live_io_or_python_runtime_integration": (
            "redis::" not in source
            and "sqlx" not in source
            and "PgPool" not in source
            and "TaskIQ" not in source
            and "docker" not in source.lower()
        ),
    }


def backup_export_archive_storage_readiness_gates(
    *,
    backup_export_archive_storage_readiness_rs: str,
    backup_export_archive_storage_readiness_probe_rs: str,
) -> dict[str, Any]:
    readiness_source = _normalize(backup_export_archive_storage_readiness_rs)
    probe_source = _normalize(backup_export_archive_storage_readiness_probe_rs)

    backup_artifact_write_discover_ready = _has_all(
        readiness_source,
        "current_backup_artifact_archive_evidence",
        "materialize_backup_artifact_cleanup_evidence",
        "BackupListFileContract",
        "backup_artifact",
        "rust_write_ready",
        "rust_discover_or_serve_ready",
    )
    export_artifact_write_discover_ready = _has_all(
        readiness_source,
        "current_export_artifact_archive_evidence",
        "materialize_export_artifact_cleanup_evidence",
        "ExportHistoryJobContract",
        "export_artifact",
        "rust_write_ready",
        "rust_discover_or_serve_ready",
        "export_file_exists: true",
    )
    backup_export_packet_ready = _has_all(
        readiness_source,
        "BackupExportArchiveStorageReadinessMaterializeRequest",
        "BackupExportArchiveStorageReadinessSummary",
        "backup_export_archive_storage_packet_ready",
        "backup_list_lookup_ref",
        "backup_start_ref",
        "export_start_ref",
        "export_history_ref",
        "export_download_ref",
        "cleanup_handoff_current_ref",
        "storage_artifact_handoff_current_ref",
        "storage_artifact_blocker_ref",
    )
    material_archive_refs_guard_ready = _has_all(
        readiness_source,
        "fn has_material_evidence(value: &str) -> bool",
        "has_material_evidence(&partial.observation.rust_write_evidence_ref)",
        "has_material_evidence(&partial.observation.rust_discover_or_serve_evidence_ref)",
        "fn reference_contains_all(reference: &str, expected_values: &[&str]) -> bool",
        "fn backup_artifact_refs_bind_identity(",
        "fn export_artifact_refs_bind_identity(",
        "backup_artifact_refs_bind_identity(evidence)",
        "export_artifact_refs_bind_identity(evidence)",
        "rejects_backup_archive_refs_without_matching_archive_identity",
        "rejects_export_archive_refs_without_matching_job_archive_identity",
        "has_material_evidence(&request.backup_list_lookup_ref)",
        "has_material_evidence(&request.backup_start_ref)",
        "has_material_evidence(&request.export_start_ref)",
        "has_material_evidence(&request.export_history_ref)",
        "has_material_evidence(&request.export_download_ref)",
        "restore_artifact_summary_ref_shape_ready(&request.cleanup_handoff_current_ref)",
        "restore_artifact_summary_ref_shape_ready(",
        "&request.storage_artifact_handoff_current_ref",
        "restore_artifact_summary_ref_shape_ready(&request.storage_artifact_blocker_ref)",
        "rejects_separator_only_archive_refs_as_hollow_evidence",
        "rejects_docs_path_cleanup_storage_blocker_refs_as_archive_evidence",
    )
    false_handoff_gates_preserved = _has_all(
        readiness_source,
        "old_python_backup_export_stop_writing_ready: false",
        "old_python_cleanup_disabled_ready: false",
        "cleanup_handoff_ready: false",
        "storage_artifact_handoff_ready: false",
        "route_owner_manifest_storage_flip_ready: false",
        "external_storage_signoff_verdict_ready: false",
        "rollback_discoverability_after_real_handoff_ready: false",
        "broad_public_api_cutover_ready: false",
        "phase5_decommission_ready: false",
        "python_retirement_ready: false",
    )
    nonclaims_preserved = _has_all(
        readiness_source,
        "Backup/export archive storage readiness is Rust materialized archive evidence only",
        "It does not prove backup/export storage-artifact ownership handoff.",
        "It does not prove old Python backup/export writer stop-writing.",
        "It does not prove old Python cleanup disablement.",
        "It does not prove cleanup handoff.",
        "It does not prove external storage approval or sign-off.",
        "It does not prove rollback discoverability after real handoff.",
        "It does not prove broad public /api cutover.",
        "It does not prove Phase 5 decommission.",
        "It does not prove Python retirement.",
    )
    probe_ready = _has_all(
        probe_source,
        "backup_export_archive_storage_readiness_probe",
        "--bind-evidence",
        "--bind-refs",
        "bound_evidence_and_refs_make_packet_ready_but_keep_handoff_false",
        "compact_probe_json_round_trips_and_preserves_false_gates",
        "backup_export_archive_storage_packet_ready",
        "cleanup_handoff_ready",
        "storage_artifact_handoff_ready",
        "python_retirement_ready",
    )
    readiness_ready = (
        backup_artifact_write_discover_ready
        and export_artifact_write_discover_ready
        and backup_export_packet_ready
        and material_archive_refs_guard_ready
        and false_handoff_gates_preserved
        and nonclaims_preserved
        and probe_ready
    )

    return {
        "backup_export_archive_storage_readiness_ready": readiness_ready,
        "backup_artifact_write_discover_ready": backup_artifact_write_discover_ready,
        "export_artifact_write_discover_ready": export_artifact_write_discover_ready,
        "backup_export_archive_storage_packet_ready": backup_export_packet_ready,
        "material_archive_refs_guard_ready": material_archive_refs_guard_ready,
        "false_handoff_gates_preserved": false_handoff_gates_preserved,
        "nonclaims_preserved": nonclaims_preserved,
        "probe_ready": probe_ready,
        "readiness_ref": display_path(BACKUP_EXPORT_ARCHIVE_STORAGE_READINESS_RS),
        "probe_ref": display_path(BACKUP_EXPORT_ARCHIVE_STORAGE_READINESS_PROBE_RS),
        "old_python_backup_export_stop_writing_ready": False,
        "old_python_cleanup_disabled_ready": False,
        "cleanup_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "external_storage_signoff_verdict_ready": False,
        "rollback_discoverability_after_real_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "phase5_decommission_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Backup/export archive storage readiness is Rust write/discover evidence "
            "only; it does not prove old Python stop-writing, old cleaner "
            "disablement, cleanup handoff, storage/artifact handoff, route-owner "
            "manifest storage flip, external sign-off, rollback after real handoff, "
            "broad /api, Phase 5, or Python retirement."
        ),
    }


def media_generated_image_storage_readiness_gates(
    *,
    media_generated_image_storage_readiness_rs: str,
    media_generated_image_storage_readiness_probe_rs: str,
) -> dict[str, Any]:
    readiness_source = _normalize(media_generated_image_storage_readiness_rs)
    probe_source = _normalize(media_generated_image_storage_readiness_probe_rs)

    media_upload_write_discover_ready = _has_all(
        readiness_source,
        "current_media_upload_write_visibility_evidence",
        "materialize_media_upload_write_visibility_evidence",
        "MEDIA_UPLOAD_WRITE_VISIBILITY_EVIDENCE_STOP_LINE",
        "media_upload_evidence_ready",
        "rust_write_evidence_ready",
        "rust_discover_or_serve_evidence_ready",
        "same_artifact_checked",
    )
    media_upload_delete_absence_ready = _has_all(
        readiness_source,
        "current_media_upload_delete_absence_evidence",
        "materialize_media_upload_delete_absence_evidence",
        "MEDIA_UPLOAD_DELETE_ABSENCE_EVIDENCE_STOP_LINE",
        "media_upload_delete_absence_evidence_ready",
        "media_upload_delete_absence_ready",
        "rust_delete_absence_evidence_ready",
        "delete_absence_binds_media_upload_evidence",
        "same_artifact_checked",
    )
    generated_image_write_link_discover_ready = _has_all(
        readiness_source,
        "current_generated_image_upload_link_visibility_evidence",
        "materialize_generated_image_upload_link_visibility_evidence",
        "GENERATED_IMAGE_UPLOAD_LINK_VISIBILITY_EVIDENCE_STOP_LINE",
        "generated_image_evidence_ready",
        "rust_generated_image_write_evidence_ready",
        "rust_message_media_link_evidence_ready",
        "rust_discover_or_serve_evidence_ready",
        "same_artifact_checked",
    )
    cleanup_evidence_ready = _has_all(
        readiness_source,
        "current_upload_media_generated_image_cleanup_evidence",
        "materialize_upload_media_generated_image_cleanup_evidence",
        "UPLOAD_MEDIA_GENERATED_IMAGE_CLEANUP_EVIDENCE_STOP_LINE",
        "upload_media_generated_image",
        "partial_artifact_evidence_is_readiness_only",
        "old_owner_stop_writing_evidence_ref",
        "old_owner_stop_writing_ready",
        "cleanup_handoff_ready",
    )
    rollback_prepare_ready = _has_all(
        readiness_source,
        "current_generated_image_rollback_visibility_prepare",
        "materialize_generated_image_rollback_visibility_prepare",
        "GENERATED_IMAGE_ROLLBACK_VISIBILITY_PREPARE_STOP_LINE",
        "rollback_targets_just_created_asset",
        "rollback_delete_request.asset_id",
        "rollback_delete_request.storage_path",
    )
    media_generated_image_packet_ready = _has_all(
        readiness_source,
        "MediaGeneratedImageStorageReadinessMaterializeRequest",
        "MediaGeneratedImageStorageReadinessSummary",
        "media_generated_image_storage_packet_ready",
        "media_upload_ref",
        "media_storage_path_ref",
        "media_asset_ref",
        "message_media_ref",
        "public_media_route_ref",
        "cleanup_handoff_current_ref",
        "storage_artifact_handoff_current_ref",
        "storage_artifact_blocker_ref",
    )
    material_media_generated_image_refs_guard_ready = _has_all(
        readiness_source,
        "fn has_material_evidence(value: &str) -> bool",
        "has_material_evidence(&evidence.storage_path)",
        "has_material_evidence(&evidence.content_checksum)",
        ".contains(&media.content_checksum)",
        ".contains(&generated.content_checksum)",
        "has_material_evidence( &cleanup",
        "has_material_evidence(&rollback.rollback_delete_request.storage_path)",
        "has_material_evidence(&request.media_upload_ref)",
        "has_material_evidence(&request.media_storage_path_ref)",
        "has_material_evidence(&request.media_asset_ref)",
        "has_material_evidence(&request.message_media_ref)",
        "has_material_evidence(&request.public_media_route_ref)",
        "restore_artifact_summary_ref_shape_ready(&request.cleanup_handoff_current_ref)",
        "restore_artifact_summary_ref_shape_ready(",
        "&request.storage_artifact_handoff_current_ref",
        "restore_artifact_summary_ref_shape_ready(&request.storage_artifact_blocker_ref)",
        "rejects_separator_only_media_generated_image_refs_as_hollow_evidence",
        "rejects_docs_path_cleanup_storage_blocker_refs_as_media_evidence",
    )
    false_handoff_gates_preserved = _has_all(
        readiness_source,
        "generated_image_runtime_owner_ready: false",
        "old_python_media_generated_image_stop_writing_ready: false",
        "old_python_cleanup_disabled_ready: false",
        "cleanup_handoff_ready: false",
        "storage_artifact_handoff_ready: false",
        "route_owner_manifest_storage_flip_ready: false",
        "external_storage_signoff_verdict_ready: false",
        "rollback_discoverability_after_real_handoff_ready: false",
        "broad_public_api_cutover_ready: false",
        "phase5_decommission_ready: false",
        "python_retirement_ready: false",
    )
    public_media_route_owner_source_bound = _has_all(
        readiness_source,
        "Rust public media route ownership for list/upload/file-serving/delete",
        "public_media_route_owner_ready: media_generated_image_refs_bound",
        "public_media_route_ref",
    )
    nonclaims_preserved = _has_all(
        readiness_source,
        "Media/generated-image storage readiness is Rust materialized current evidence only",
        "It does not transfer generated-image runtime ownership.",
        "It does not prove old Python generated-image stop-writing.",
        "It does not prove old Python cleanup disablement.",
        "It does not prove cleanup handoff.",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove route-owner manifest storage flip.",
        "It does not prove external storage approval or sign-off.",
        "It does not prove rollback discoverability after real handoff.",
        "It does not prove broad public /api cutover.",
        "It does not prove Phase 5 decommission.",
        "It does not prove Python retirement.",
    )
    probe_ready = _has_all(
        probe_source,
        "media_generated_image_storage_readiness_probe",
        "--bind-evidence",
        "--bind-refs",
        "bound_evidence_and_refs_make_packet_ready_but_keep_handoff_false",
        "compact_probe_json_round_trips_and_preserves_false_gates",
        "current_media_upload_delete_absence_evidence",
        "media_generated_image_storage_packet_ready",
        "media_upload_delete_absence_ready",
        "generated_image_runtime_owner_ready",
        "public_media_route_owner_ready",
        "storage_artifact_handoff_ready",
        "python_retirement_ready",
    )
    readiness_ready = (
        media_upload_write_discover_ready
        and media_upload_delete_absence_ready
        and generated_image_write_link_discover_ready
        and cleanup_evidence_ready
        and rollback_prepare_ready
        and media_generated_image_packet_ready
        and material_media_generated_image_refs_guard_ready
        and false_handoff_gates_preserved
        and public_media_route_owner_source_bound
        and nonclaims_preserved
        and probe_ready
    )

    return {
        "media_generated_image_storage_readiness_ready": readiness_ready,
        "media_upload_write_discover_ready": media_upload_write_discover_ready,
        "media_upload_delete_absence_ready": media_upload_delete_absence_ready,
        "generated_image_write_link_discover_ready": generated_image_write_link_discover_ready,
        "upload_media_generated_image_cleanup_evidence_ready": cleanup_evidence_ready,
        "generated_image_rollback_visibility_prepare_ready": rollback_prepare_ready,
        "media_generated_image_storage_packet_ready": media_generated_image_packet_ready,
        "material_media_generated_image_refs_guard_ready": material_media_generated_image_refs_guard_ready,
        "false_handoff_gates_preserved": false_handoff_gates_preserved,
        "public_media_route_owner_source_bound": public_media_route_owner_source_bound,
        "nonclaims_preserved": nonclaims_preserved,
        "probe_ready": probe_ready,
        "readiness_ref": display_path(MEDIA_GENERATED_IMAGE_STORAGE_READINESS_RS),
        "probe_ref": display_path(MEDIA_GENERATED_IMAGE_STORAGE_READINESS_PROBE_RS),
        "generated_image_runtime_owner_ready": False,
        "public_media_route_owner_ready": public_media_route_owner_source_bound,
        "old_python_media_generated_image_stop_writing_ready": False,
        "old_python_cleanup_disabled_ready": False,
        "cleanup_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "external_storage_signoff_verdict_ready": False,
        "rollback_discoverability_after_real_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "phase5_decommission_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Media/generated-image storage readiness is Rust current media route/storage "
            "evidence only; it does not transfer generated-image runtime "
            "ownership, old Python generated-image stop-writing, "
            "old cleaner disablement, cleanup handoff, storage/artifact handoff, "
            "route-owner manifest storage flip, external sign-off, rollback after "
            "real handoff, broad /api, Phase 5, or Python retirement."
        ),
    }


def storage_artifact_blocker_readiness_gates(
    *,
    storage_artifact_blocker_readiness_rs: str,
    storage_artifact_blocker_readiness_probe_rs: str,
) -> dict[str, Any]:
    readiness_source = _normalize(storage_artifact_blocker_readiness_rs)
    probe_source = _normalize(storage_artifact_blocker_readiness_probe_rs)

    blocker_packet_shape_ready = _has_all(
        readiness_source,
        "StorageArtifactBlockerTruthPacket",
        "StorageArtifactBlockerReadinessMaterializeRequest",
        "StorageArtifactBlockerReadinessSummary",
        "StorageArtifactBlockerPacketChecks",
        "StorageArtifactBlockerStopLine",
        "required_blocker_packet_fields",
        "storage_artifact_blocker_packet_ready",
        "repo_facing_blocker_truth_ready",
        "media_upload_delete_absence_context_ready",
        "handoff_blocked_context_ready",
        "restore_partial_prerequisites_context_ready",
        "audit_refs_bound",
    )
    current_blocker_truth_fields_ready = _has_all(
        readiness_source,
        "phase5_blockers_ready",
        "route_owner_manifest_ready",
        "readme_ready",
        "verification_evidence_ready",
        "media_upload_delete_absence_ready",
        "storage_artifact_handoff_current_ready",
        "all_storage_domains_handoff_ready",
        "handoff_dependency_chain_ready",
        "rollback_discoverability_ready",
        "storage_artifact_nonclaims_preserved",
        "restore_artifact_partial_prerequisites_ready",
        "rust_restore_execution_effects_packet_ready",
        "same_effects_python_rollback_visibility_ready",
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready",
        "storage_artifact_handoff_still_blocked",
        "restore_partial_prereq_nonclaims_preserved",
    )
    media_upload_delete_absence_context_ready = _has_all(
        readiness_source,
        "media_upload_delete_absence_context_ready",
        "media_upload_delete_absence_ready",
    )
    material_audit_refs_guard_ready = _has_all(
        readiness_source,
        "fn has_material_evidence(value: &str) -> bool",
        "restore_artifact_summary_ref_shape_ready(&request.storage_artifact_blocker_audit_ref)",
        "restore_artifact_summary_ref_shape_ready(",
        "&request.storage_artifact_handoff_current_summary_ref",
        "has_material_evidence(&request.restore_artifact_partial_prerequisites_ref)",
        "rejects_separator_only_audit_refs_as_hollow_evidence",
        "rejects_docs_path_current_summary_refs_as_blocker_evidence",
    )
    false_handoff_gates_preserved = _has_all(
        readiness_source,
        "storage_artifact_handoff_ready: false",
        "cleanup_handoff_ready: false",
        "route_owner_manifest_storage_flip_ready: false",
        "storage_approval_verdict_ready: false",
        "rollback_discoverability_after_real_handoff_ready: false",
        "broad_public_api_cutover_ready: false",
        "python_retirement_ready: false",
    )
    nonclaims_preserved = _has_all(
        readiness_source,
        "Storage/artifact blocker readiness is Rust materialized proof-shape evidence only",
        "It does not prove storage/artifact ownership handoff.",
        "It does not prove cleanup handoff.",
        "It does not prove route-owner manifest storage flip.",
        "It does not prove external storage approval or sign-off.",
        "It does not prove rollback discoverability after real handoff.",
        "It does not prove broad public /api cutover.",
        "It does not prove Python retirement.",
    )
    probe_ready = _has_all(
        probe_source,
        "storage_artifact_blocker_readiness_probe",
        "--sample-blocker-packet",
        "sample_blocker_packet_stays_below_handoff_and_retirement",
        "compact_probe_json_round_trips_and_preserves_false_gates",
        "storage_artifact_blocker_packet_ready",
        "media_upload_delete_absence_ready",
        "storage_artifact_handoff_ready",
        "cleanup_handoff_ready",
        "route_owner_manifest_storage_flip_ready",
        "storage_approval_verdict_ready",
        "python_retirement_ready",
    )
    readiness_ready = (
        blocker_packet_shape_ready
        and current_blocker_truth_fields_ready
        and media_upload_delete_absence_context_ready
        and material_audit_refs_guard_ready
        and false_handoff_gates_preserved
        and nonclaims_preserved
        and probe_ready
    )

    return {
        "storage_artifact_blocker_readiness_ready": readiness_ready,
        "blocker_packet_shape_ready": blocker_packet_shape_ready,
        "current_blocker_truth_fields_ready": current_blocker_truth_fields_ready,
        "media_upload_delete_absence_context_ready": (
            media_upload_delete_absence_context_ready
        ),
        "material_audit_refs_guard_ready": material_audit_refs_guard_ready,
        "false_handoff_gates_preserved": false_handoff_gates_preserved,
        "nonclaims_preserved": nonclaims_preserved,
        "probe_ready": probe_ready,
        "readiness_ref": display_path(STORAGE_ARTIFACT_BLOCKER_READINESS_RS),
        "probe_ref": display_path(STORAGE_ARTIFACT_BLOCKER_READINESS_PROBE_RS),
        "storage_artifact_handoff_ready": False,
        "cleanup_handoff_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "storage_approval_verdict_ready": False,
        "rollback_discoverability_after_real_handoff_ready": False,
        "broad_public_api_cutover_ready": False,
        "python_retirement_ready": False,
        "non_claim": (
            "Storage/artifact blocker readiness is Rust blocker-packet evidence "
            "only; it does not prove storage/artifact handoff, cleanup handoff, "
            "route-owner manifest storage flip, external sign-off, rollback "
            "after real handoff, broad /api, or Python retirement."
        ),
    }


def restore_partial_prerequisites_from_handoff_matrix(
    handoff_matrix_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(handoff_matrix_summary, dict):
        return {
            "restore_artifact_partial_prerequisites_ready": False,
            "rust_restore_execution_effects_packet_ready": False,
            "same_effects_python_rollback_visibility_ready": False,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False,
            "storage_artifact_handoff_still_blocked": False,
            "restore_partial_prereq_nonclaims_preserved": False,
        }

    partial = handoff_matrix_summary.get("restore_artifact_partial_prerequisites")
    if not isinstance(partial, dict):
        partial = {}
    rows = partial.get("rows")
    if not isinstance(rows, dict):
        rows = {}

    def row_ready(name: str, ready_key: str) -> bool:
        row = rows.get(name)
        return (
            isinstance(row, dict)
            and row.get("ready") is True
            and row.get("status") == "ready"
            and row.get("ready_key") == ready_key
        )

    rust_execution_ready = row_ready(
        "rust_restore_execution_effects_packet",
        "rust_restore_execution_effects_packet_ready",
    )
    same_effects_ready = row_ready(
        "same_effects_python_rollback_visibility",
        "same_effects_python_rollback_visibility_ready",
    )
    no_dual_closeout_ready = row_ready(
        "no_dual_consumer_or_duplicate_closeout_after_rollback",
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready",
    )
    handoff_current = handoff_matrix_summary.get("storage_artifact_handoff_current")
    storage_handoff_blocked = (
        isinstance(handoff_current, dict)
        and handoff_current.get("storage_artifact_handoff_current_ready") is False
    )
    non_claims = " ".join(partial.get("non_claims", []))
    nonclaims_preserved = (
        "Partial restore prerequisites do not prove storage/artifact handoff."
        in non_claims
        and "Partial restore prerequisites do not prove route-owner manifest storage flip."
        in non_claims
        and "Partial restore prerequisites do not prove Python retirement."
        in non_claims
    )
    partial_ready = (
        partial.get("restore_artifact_partial_prerequisites_ready") is True
        and rust_execution_ready
        and same_effects_ready
        and no_dual_closeout_ready
        and storage_handoff_blocked
        and nonclaims_preserved
    )

    return {
        "restore_artifact_partial_prerequisites_ready": partial_ready,
        "rust_restore_execution_effects_packet_ready": rust_execution_ready,
        "same_effects_python_rollback_visibility_ready": same_effects_ready,
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": no_dual_closeout_ready,
        "storage_artifact_handoff_still_blocked": storage_handoff_blocked,
        "restore_partial_prereq_nonclaims_preserved": nonclaims_preserved,
    }


def restore_after_effects_current_from_summary(
    restore_after_effects_summary: dict[str, Any] | None,
    restore_after_effects_rollback_summary: dict[str, Any] | None = None,
) -> dict[str, bool]:
    if not isinstance(restore_after_effects_summary, dict):
        return {
            "restore_after_effects_current_bound": False,
            "restore_after_effects_current_partial_progress_ready": False,
            "official_restore_worker_image_proof_ready": False,
            "rust_restore_execution_effects_packet_ready": False,
            "same_effects_python_rollback_visibility_ready": False,
            "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": False,
            "external_storage_signoff_for_restore_transfer_ready": False,
            "route_owner_manifest_restore_storage_flip_ready": False,
            "rollback_after_rust_restore_effects_ready": False,
            "rollback_after_rust_restore_effects_still_blocked": False,
            "restore_after_effects_rollback_current_ready": False,
            "uploads_extraction_owner_transfer_ready": False,
            "storage_artifact_handoff_still_blocked": False,
            "python_retirement_still_blocked": False,
            "restore_after_effects_nonclaims_preserved": False,
        }

    source_summary = restore_after_effects_summary
    rollback_current_packet = False
    if isinstance(restore_after_effects_rollback_summary, dict):
        source_summary = restore_after_effects_rollback_summary
        rollback_current_packet = (
            restore_after_effects_rollback_summary.get("packet_kind")
            == "restore_after_effects_rollback_current"
        )

    stop_line = source_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    gates = source_summary.get("restore_after_effects_gates")
    if not isinstance(gates, dict):
        gates = {}
    non_claims = " ".join(source_summary.get("non_claims", []))
    common_nonclaims_preserved = (
        "It does not prove uploads extraction owner transfer." in non_claims
        and "It does not prove storage/artifact ownership handoff." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    old_shape_nonclaims_preserved = (
        "It does not prove rollback after Rust restore effects." in non_claims
        and common_nonclaims_preserved
    )
    rollback_current_nonclaims_preserved = (
        "It proves only rollback after Rust restore effects for this source-bound restore drill."
        in non_claims
        and "It does not prove external storage sign-off." in non_claims
        and "It does not prove route-owner manifest storage flip." in non_claims
        and "It does not prove restore runtime handoff." in non_claims
        and common_nonclaims_preserved
    )
    nonclaims_preserved = (
        rollback_current_nonclaims_preserved
        if rollback_current_packet
        else old_shape_nonclaims_preserved
    )
    current_bound = (
        (
            stop_line.get("restore_after_effects_rollback_acceptance_shape_ready") is True
            and gates.get("restore_after_effects_rollback_acceptance_shape_ready") is True
            and gates.get("proof_shape_audit_coverage_ready") is True
        )
        or (
            rollback_current_packet
            and gates.get("restore_after_effects_rollback_current_ready") is True
        )
    )
    first_rows_ready = (
        gates.get("official_restore_worker_image_proof_ready") is True
        and gates.get("rust_restore_execution_effects_packet_ready") is True
        and gates.get("same_effects_python_rollback_visibility_ready") is True
        and gates.get("no_dual_consumer_or_duplicate_closeout_after_rollback_ready")
        is True
    )
    external_signoff_ready = (
        gates.get("external_storage_signoff_for_restore_transfer_ready") is True
    )
    manifest_flip_ready = (
        gates.get("route_owner_manifest_restore_storage_flip_ready") is True
    )
    rollback_after_effects_ready = (
        gates.get("rollback_after_rust_restore_effects_ready") is True
    )
    rollback_current_ready = rollback_current_packet and rollback_after_effects_ready
    rollback_after_effects_overclaim = (
        rollback_after_effects_ready and not rollback_current_ready
    )
    uploads_transfer_ready = gates.get("uploads_extraction_owner_transfer_ready") is True
    storage_handoff_blocked = gates.get("storage_artifact_handoff_ready") is False
    python_retirement_blocked = gates.get("python_retirement_ready") is False
    rollback_after_effects_blocked = rollback_after_effects_ready is False

    partial_ready = (
        current_bound
        and first_rows_ready
        and not external_signoff_ready
        and not manifest_flip_ready
        and not rollback_after_effects_overclaim
        and not uploads_transfer_ready
        and storage_handoff_blocked
        and python_retirement_blocked
        and nonclaims_preserved
    )

    return {
        "restore_after_effects_current_bound": current_bound,
        "restore_after_effects_current_partial_progress_ready": partial_ready,
        "official_restore_worker_image_proof_ready": (
            gates.get("official_restore_worker_image_proof_ready") is True
        ),
        "rust_restore_execution_effects_packet_ready": (
            gates.get("rust_restore_execution_effects_packet_ready") is True
        ),
        "same_effects_python_rollback_visibility_ready": (
            gates.get("same_effects_python_rollback_visibility_ready") is True
        ),
        "no_dual_consumer_or_duplicate_closeout_after_rollback_ready": (
            gates.get("no_dual_consumer_or_duplicate_closeout_after_rollback_ready")
            is True
        ),
        "external_storage_signoff_for_restore_transfer_ready": external_signoff_ready,
        "route_owner_manifest_restore_storage_flip_ready": manifest_flip_ready,
        "rollback_after_rust_restore_effects_ready": rollback_after_effects_ready,
        "rollback_after_rust_restore_effects_still_blocked": (
            rollback_after_effects_blocked
        ),
        "restore_after_effects_rollback_current_ready": rollback_current_ready,
        "uploads_extraction_owner_transfer_ready": uploads_transfer_ready,
        "storage_artifact_handoff_still_blocked": storage_handoff_blocked,
        "python_retirement_still_blocked": python_retirement_blocked,
        "restore_after_effects_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    phase5_blockers: str,
    route_owner_manifest: str,
    backend_rust_readme: str,
    verification_evidence: str,
    storage_artifact_handoff_current_summary_probe_rs: str,
    backup_export_archive_storage_readiness_rs: str,
    backup_export_archive_storage_readiness_probe_rs: str,
    media_generated_image_storage_readiness_rs: str,
    media_generated_image_storage_readiness_probe_rs: str,
    storage_artifact_blocker_readiness_rs: str,
    storage_artifact_blocker_readiness_probe_rs: str,
    storage_artifact_handoff_summary: dict[str, Any] | None = None,
    handoff_matrix_summary: dict[str, Any] | None = None,
    restore_after_effects_summary: dict[str, Any] | None = None,
    restore_after_effects_rollback_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    blockers = audit_phase5_blockers(phase5_blockers)
    manifest = audit_route_owner_manifest(route_owner_manifest)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    storage_artifact_handoff_current = storage_artifact_handoff_summary_gates(
        storage_artifact_handoff_summary
    )
    storage_artifact_handoff_current_summary_probe = (
        audit_storage_artifact_handoff_current_summary_probe_source(
            storage_artifact_handoff_current_summary_probe_rs
        )
    )
    backup_export_archive_storage_readiness = (
        backup_export_archive_storage_readiness_gates(
            backup_export_archive_storage_readiness_rs=(
                backup_export_archive_storage_readiness_rs
            ),
            backup_export_archive_storage_readiness_probe_rs=(
                backup_export_archive_storage_readiness_probe_rs
            ),
        )
    )
    media_generated_image_storage_readiness = (
        media_generated_image_storage_readiness_gates(
            media_generated_image_storage_readiness_rs=(
                media_generated_image_storage_readiness_rs
            ),
            media_generated_image_storage_readiness_probe_rs=(
                media_generated_image_storage_readiness_probe_rs
            ),
        )
    )
    storage_artifact_blocker_readiness = storage_artifact_blocker_readiness_gates(
        storage_artifact_blocker_readiness_rs=storage_artifact_blocker_readiness_rs,
        storage_artifact_blocker_readiness_probe_rs=(
            storage_artifact_blocker_readiness_probe_rs
        ),
    )
    restore_partial_prerequisites_current = (
        restore_partial_prerequisites_from_handoff_matrix(handoff_matrix_summary)
    )
    restore_after_effects_current = restore_after_effects_current_from_summary(
        restore_after_effects_summary,
        restore_after_effects_rollback_summary,
    )

    stop_line = {
        "phase5_blockers_ready": all(blockers.values()),
        "route_owner_manifest_ready": all(manifest.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
        "storage_artifact_handoff_current_summary_probe_ready": all(
            storage_artifact_handoff_current_summary_probe.values()
        ),
        "backup_export_archive_storage_readiness_ready": (
            backup_export_archive_storage_readiness[
                "backup_export_archive_storage_readiness_ready"
            ]
        ),
        "media_generated_image_storage_readiness_ready": (
            media_generated_image_storage_readiness[
                "media_generated_image_storage_readiness_ready"
            ]
        ),
        "storage_artifact_blocker_readiness_ready": (
            storage_artifact_blocker_readiness[
                "storage_artifact_blocker_readiness_ready"
            ]
        ),
    }
    stop_line["storage_artifact_blocker_truth_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "storage_artifact_blocker_truth_ready" and not ok
    ]
    if stop_line["storage_artifact_blocker_truth_ready"]:
        conclusion = (
            "Storage/artifact blocker truth is now explicit and executable across "
            "the Phase 5 blocker matrix, route-owner manifest, README index, and "
            "verification map. The repo keeps storage compatibility, cleanup "
            "authority, media/image, backup/export archive readiness, export/restore, and approval-readiness stop "
            "lines decomposed as Python-owned blockers instead of drifting into owner-transfer or "
            "decommission claims. Media/generated-image storage readiness is "
            "included as Rust current media route/storage evidence only, below generated-image "
            "runtime ownership, storage/artifact "
            "handoff, broad /api, Phase 5, and Python retirement. Storage/artifact "
            "blocker readiness is included as Rust blocker-packet evidence only, "
            "below storage/artifact handoff, cleanup handoff, manifest flip, "
            "external sign-off, rollback after real handoff, broad /api, and "
            "Python retirement. The "
            "cleanup-handoff missing-primitives audit also keeps the optional Rust cleanup-owner candidate scaffold and optional resolved compose storage visibility nested as preparation-only context and scaffold-only compose shape rather than live docker inspect evidence or owner-switch proof."
        )
    else:
        conclusion = (
            "Storage/artifact blocker truth still drifts across repo-facing artifacts: "
            + ", ".join(failing_checks)
            + "."
        )

    return {
        "files": {
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "storage_artifact_handoff_current_summary": display_path(
                STORAGE_ARTIFACT_HANDOFF_CURRENT_SUMMARY
            ),
            "storage_artifact_handoff_matrix_current_restore_prereqs": display_path(
                STORAGE_ARTIFACT_HANDOFF_MATRIX_CURRENT_RESTORE_PREREQS
            ),
            "restore_after_effects_current_bound_proof_rows": display_path(
                RESTORE_AFTER_EFFECTS_CURRENT_BOUND_PROOF_ROWS
            ),
            "restore_after_effects_rollback_current": display_path(
                RESTORE_AFTER_EFFECTS_ROLLBACK_CURRENT
            ),
            "storage_artifact_handoff_current_summary_probe_rs": display_path(
                STORAGE_ARTIFACT_HANDOFF_CURRENT_SUMMARY_PROBE_RS
            ),
            "backup_export_archive_storage_readiness_rs": display_path(
                BACKUP_EXPORT_ARCHIVE_STORAGE_READINESS_RS
            ),
            "backup_export_archive_storage_readiness_probe_rs": display_path(
                BACKUP_EXPORT_ARCHIVE_STORAGE_READINESS_PROBE_RS
            ),
            "media_generated_image_storage_readiness_rs": display_path(
                MEDIA_GENERATED_IMAGE_STORAGE_READINESS_RS
            ),
            "media_generated_image_storage_readiness_probe_rs": display_path(
                MEDIA_GENERATED_IMAGE_STORAGE_READINESS_PROBE_RS
            ),
            "storage_artifact_blocker_readiness_rs": display_path(
                STORAGE_ARTIFACT_BLOCKER_READINESS_RS
            ),
            "storage_artifact_blocker_readiness_probe_rs": display_path(
                STORAGE_ARTIFACT_BLOCKER_READINESS_PROBE_RS
            ),
        },
        "checks": {
            "phase5_blockers": blockers,
            "route_owner_manifest": manifest,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "storage_artifact_handoff_current": storage_artifact_handoff_current,
            "storage_artifact_handoff_current_summary_probe": (
                storage_artifact_handoff_current_summary_probe
            ),
            "backup_export_archive_storage_readiness": (
                backup_export_archive_storage_readiness
            ),
            "media_generated_image_storage_readiness": (
                media_generated_image_storage_readiness
            ),
            "storage_artifact_blocker_readiness": (
                storage_artifact_blocker_readiness
            ),
            "restore_artifact_partial_prerequisites_current": restore_partial_prerequisites_current,
            "restore_after_effects_current": restore_after_effects_current,
        },
        "storage_artifact_handoff_current": storage_artifact_handoff_current,
        "backup_export_archive_storage_readiness": backup_export_archive_storage_readiness,
        "media_generated_image_storage_readiness": media_generated_image_storage_readiness,
        "storage_artifact_blocker_readiness": storage_artifact_blocker_readiness,
        "restore_artifact_partial_prerequisites_current": restore_partial_prerequisites_current,
        "restore_after_effects_current": restore_after_effects_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether the Phase 5 storage/artifact blocker stays grounded in "
            "the executable compatibility, cleanup, media, export/restore, and "
            "approval-readiness stop lines."
        )
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=None,
        help="Optional directory for the generated summary.json artifact.",
    )
    args = parser.parse_args()

    summary = build_summary(
        phase5_blockers=_read(PHASE5_BLOCKERS),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        storage_artifact_handoff_current_summary_probe_rs=_read(
            STORAGE_ARTIFACT_HANDOFF_CURRENT_SUMMARY_PROBE_RS
        ),
        backup_export_archive_storage_readiness_rs=_read(
            BACKUP_EXPORT_ARCHIVE_STORAGE_READINESS_RS
        ),
        backup_export_archive_storage_readiness_probe_rs=_read(
            BACKUP_EXPORT_ARCHIVE_STORAGE_READINESS_PROBE_RS
        ),
        media_generated_image_storage_readiness_rs=_read(
            MEDIA_GENERATED_IMAGE_STORAGE_READINESS_RS
        ),
        media_generated_image_storage_readiness_probe_rs=_read(
            MEDIA_GENERATED_IMAGE_STORAGE_READINESS_PROBE_RS
        ),
        storage_artifact_blocker_readiness_rs=_read(
            STORAGE_ARTIFACT_BLOCKER_READINESS_RS
        ),
        storage_artifact_blocker_readiness_probe_rs=_read(
            STORAGE_ARTIFACT_BLOCKER_READINESS_PROBE_RS
        ),
        storage_artifact_handoff_summary=_read_json_if_exists(
            STORAGE_ARTIFACT_HANDOFF_CURRENT_SUMMARY
        ),
        handoff_matrix_summary=_read_json_if_exists(
            STORAGE_ARTIFACT_HANDOFF_MATRIX_CURRENT_RESTORE_PREREQS
        ),
        restore_after_effects_summary=_read_json_if_exists(
            RESTORE_AFTER_EFFECTS_CURRENT_BOUND_PROOF_ROWS
        ),
        restore_after_effects_rollback_summary=_read_json_if_exists(
            RESTORE_AFTER_EFFECTS_ROLLBACK_CURRENT
        ),
    )

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")

    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nWrote {display_path(summary_path)}")
    return 0 if summary["stop_line"]["storage_artifact_blocker_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
