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
            "Uploads and generated images (except candidate_write-only path materialization plus internal media file write/delete/visibility, MediaAsset create/delete/list/lookup, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload create/delete composite prep, candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership, the user-upload/generated-image candidate_write upload-composite payload-return prep branches, the user-upload candidate_write delete-composite prep branch, the generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool, and the Rust upload-composite dangerous-extension / allowed MIME-prefix rechecks plus common image/pdf/video/audio byte-signature mismatch guard and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool), backups, exports, restore side effects, and cleanup authority are still Python-owned even though mixed old/new compatibility evidence now exists",
        )
        and _has_all(
            storage_row["Why Phase 5 is still blocked"],
            "Python still owns discoverability, archive layout, restore safety, cleanup, and public `/api/v1/data` route authority for storage-backed artifacts; helper materializers, live cleanup field evidence, reviewer-facing narrow backup public-read evidence, narrow public-read routing, and the live rollback drill do not equal owner transfer",
        )
        and _has_all(
            ownership,
            "compatibility, cleanup-authority, current worker-backed cleanup field evidence, media/image, export/restore, the landed `backup_restore_vector_rebuild_followup` anchor plus candidate_write restore-start job-emitter prep helper plus its route-level non-basename archive filename guard before service lookup plus internal restore archive preflight adapter plus internal restore closeout-plan adapter plus public restore trigger exact-match ingress/job-emitter helper plus its route-level invalid filename guard before backup-list lookup plus restore_archive readability/import/profile/normalization/preflight/stage prep (including Python import-row normalization for legacy sticker tags, AICharacter profile-field clears, default conversation profile backfill, and restorable user metadata fields) plus restore_closeout_plan completed/failed closeout shape plus user-status reset prep, the route-family-specific backup public-read live rollback proof",
            "approval-pending stop lines executable",
            "prose-only owner-transfer summary",
        )
        and _has_all(
            truthful_statement,
            "storage/artifact blocker now points back to executable compatibility, cleanup-authority, media/image, export/restore, and approval-readiness audits",
            "prose-only handoff summary",
            "Rust public API now exposes the trigger contract, and exact-match shipped trigger + download ingress can now land on Rust while storage/artifact ownership still remains Python.",
            "optional Rust cleanup-owner candidate scaffold, and the optional resolved compose storage visibility nested as preparation-only context and scaffold-only compose shape rather than live docker inspect evidence or owner-switch proof.",
            "`backup_restore_vector_rebuild_followup` anchor plus candidate_write restore-start job-emitter prep helper plus its route-level non-basename archive filename guard before service lookup plus internal restore archive preflight adapter plus internal restore closeout-plan adapter plus public restore trigger exact-match ingress/job-emitter helper plus its route-level invalid filename guard before backup-list lookup plus restore_archive readability/import/profile/normalization/preflight/stage prep (including Python import-row normalization for legacy sticker tags, AICharacter profile-field clears, default conversation profile backfill, and restorable user metadata fields) plus restore_closeout_plan completed/failed closeout shape plus user-status reset prep still stay beneath those Python-owned export/restore worker-closeout and storage/artifact stop lines",
            "storage/artifact rollback handoff",
            "Rust now serves the narrow public `/api/v1/data` backup public-read GET family (`/backups`, `/exports`, `/jobs/{job_id}`) through gateway-scoped hybrid routing",
            "Python retirement is still blocked",
            "storage/artifact ownership handoff",
            "The backup public-read live rollback drill now records a gateway-only Rust → Python rollback and Rust restore for the narrow GET-family hybrid",
            "route-family-specific live rollback confidence only, not write/download/storage handoff or Phase 5 proof",
            "The cleanup-authority live field evidence now records current Python worker-backed cleanup execution against live storage mounts, but that evidence proves present Python ownership only, not cleaner-handoff / old-cleaner-disablement proof completion or storage/artifact handoff.",
            "That recorded probe is specific to the current `blackbox-rust-drill` tmp compose stack, whose worker bind-mounts `/tmp/blackbox-rust-drill/storage` into `/app/backend/storage`.",
            ".omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/",
            "`Running database migrations...` and `/health` 200",
            ".omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/",
            "were both `running` with docker inspect health `healthy`",
            "current API tail no longer showed",
            "same-stack operational context only, not cleanup-handoff / storage-artifact handoff / Phase 5 proof.",
            "the current Python storage-visible services",
            "still bind-mounting `/app/backend/storage`",
            "the current Rust services",
            "have no `/app/backend/storage` bind mount in `docker inspect`",
            "The top-level storage/artifact blocker therefore still treats the current",
            "same-stack Python cleanup probe as present-state operational context only",
            "rollback discoverability after a real handoff",
            "rollback-capable control plane",
            "gateway exact-match public trigger + download traffic can now land on Rust while storage/artifact ownership remains Python",
            "Isolated local repo-head Rust export live proof now exists",
            ".omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/summary.json",
            "local Rust API/export-worker/gateway images complete a gateway exact-match export",
            "completed` / `download_ready=true`",
            "still not published/shipped release-path artifact-worker proof",
            "Python still owns",
            "rollback/current owner path.",
            "Backups remain the second Batch A class. The repo now has an internal backup runtime primitive:",
            "`backup_artifact` is in the Rust candidate-domain catalog,",
            "`rust/crates/api-shell/src/public_api/mod.rs` now registers public `POST /api/v1/data/backup`",
            "`nginx.conf` exact-match shipped backup trigger can now land on Rust",
            "`backend/app/constants.py` now includes `JobType.BACKUP`",
            "`rust/crates/api-shell/src/app.rs` now serves",
            "`/_internal/candidate-write/backup/start`, and the Rust runtime now has backup",
            "start/execute queue + worker plumbing in `rust/crates/api-shell/src/candidate_write.rs`.",
            "Python `backup_cron_task` now delegates to `create_candidate_backup_start(...)` in `candidate_write` mode rather than calling `create_backup(...)` plus",
            "`cleanup_old_backups_if_enabled(...)` directly, so the repo now proves **manual + cron backup producer transfer**: public/manual backup trigger can land on Rust and scheduled cron emission can also land on Rust.",
            "Repo-local Rust-produced archive/list",
            "parity now also exists because `storage_mixed_artifact_probe` reuses Rust",
            "`write_storage_archive(...)`",
            "Backup-writer work therefore remains producer-transfer plus",
            "repo-local archive/list parity truth, not storage/artifact handoff and not",
            "Phase 5 proof.",
            "The Phase E Batch B restore/upload prep truth audit now freezes restore as",
            "Rust internal candidate_write restore-start job-emitter prep helper plus its route-level non-basename archive filename guard before service lookup plus internal restore archive preflight adapter plus internal restore closeout-plan adapter plus public restore trigger exact-match ingress/job-emitter helper plus its route-level invalid filename guard before backup-list lookup plus restore_archive readability/import/profile/normalization/preflight/stage prep (including Python import-row normalization for legacy sticker tags, AICharacter profile-field clears, default conversation profile backfill, and restorable user metadata fields) plus restore_closeout_plan completed/failed closeout shape plus user-status reset prep plus Python worker/runtime archive/import closeout, upload/media as Python-mounted route-family/generated-image owner while candidate_write list/lookup uses Rust truth with Python byte-level MIME / dangerous-extension validation still gating uploads before Rust, plus Rust dangerous-extension / allowed MIME-prefix rechecks plus common image/pdf/video/audio byte-signature mismatch guard plus same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool around the upload/delete composite helpers, and Rust",
            "metadata guard + storage-path materializer plus internal file write/delete/visibility, MediaAsset create/delete/list/lookup, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload create/delete composite prep primitives plus Rust dangerous-extension / allowed MIME-prefix rechecks plus common image/pdf/video/audio byte-signature mismatch guard and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool, candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership, user-upload/generated-image candidate_write upload-composite payload-return prep branches, user-upload candidate_write delete-composite prep branch, and generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool only, and the landed",
            "`backup_restore_vector_rebuild_followup` helper plus candidate_write restore-start job-emitter prep helper plus its route-level non-basename archive filename guard before service lookup plus internal restore archive preflight adapter plus internal restore closeout-plan adapter plus public restore trigger exact-match ingress/job-emitter helper plus its route-level invalid filename guard before backup-list lookup plus restore_archive readability/import/profile/normalization/preflight/stage prep (including Python import-row normalization for legacy sticker tags, AICharacter profile-field clears, default conversation profile backfill, and restorable user metadata fields) plus restore_closeout_plan completed/failed closeout shape plus user-status reset prep as the restore-side",
            "Rust prep slices in that family; it is not restore runtime ownership",
            "restore/import status closeout handoff, not upload/media runtime or storage",
            "ownership handoff, not route-family-complete public-route-wired `MediaAsset` ownership, not `MessageMedia` ownership, and not generated-image storage ownership transfer.",
            "not restore runtime ownership handoff, not restore/import status closeout handoff, not upload/media runtime or storage ownership handoff, not route-family-complete public-route-wired `MediaAsset` ownership, not `MessageMedia` ownership, and not generated-image storage ownership transfer.",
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
            "restore worker/closeout) | "
            "Python | production | Python | Python | Python | Python | Python |",
            "| `/api/v1/media` media/image pipeline | hybrid (gateway exact-match "
            "GET/OPTIONS → Rust) | production metadata-list exception with candidate_write "
            "internal helpers | hybrid (Rust metadata-list read plus candidate_write "
            "MediaAsset upload/delete helpers and list/lookup truth; Python public "
            "writes/file-serving/generated-image runtime) | Python | n/a | Python "
            "(Rust candidate_write file write/delete/visibility prep only; no storage "
            "handoff) | Python |",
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
            "optional Rust cleanup-owner candidate mount scaffold remains preparation-only context and the optional resolved compose storage visibility remains scaffold-only compose shape rather than live docker inspect evidence or owner-switch proof",
            "fresh healthy-at-probe refresh now sits alongside that same-stack repaired context as additional operational context only",
            "current Python storage-visible services",
            "still bind-mounting `/app/backend/storage`",
            "current Rust services",
            "have no `/app/backend/storage` bind mount in `docker inspect`",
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
            "upload/media remains Python-mounted route-family/generated-image owner while candidate_write list/lookup uses Rust truth, with candidate_write serve Rust lookup+visibility-gated and delete Rust lookup-gated only, with Python byte-level MIME / dangerous-extension validation still gating uploads before Rust, and Rust metadata guard + storage-path materializer plus internal file write/delete/visibility, MediaAsset create/delete/list/lookup, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload create/delete composite prep primitives plus Rust dangerous-extension / allowed MIME-prefix rechecks plus common image/pdf/video/audio byte-signature mismatch guard and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool, candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership, user-upload/generated-image candidate_write upload-composite payload-return prep branches, user-upload candidate_write delete-composite prep branch, and generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool only",
            "backup_restore_vector_rebuild_followup",
            "Phase E Batch B restore/upload prep truth",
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
            "**not** route-family-complete public-route-wired `MediaAsset` ownership",
            "**not** `MessageMedia` ownership",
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
            "audit_backend_rust_storage_compatibility_truth.py",
            "audit_backend_rust_cleanup_authority_truth.py",
            "audit_backend_rust_cleanup_authority_live_evidence.py",
            "audit_backend_rust_media_owner_truth.py",
            "audit_backend_rust_export_restore_owner_truth.py",
            "audit_backend_rust_backup_restore_followup_truth.py",
            "audit_backend_rust_backup_public_read_review_evidence.py",
            "audit_backend_rust_backup_public_read_live_rollback.py",
            "audit_backend_rust_storage_approval_readiness_truth.py",
            "audit_backend_rust_cleanup_handoff_missing_primitives.py",
            "audit_backend_rust_batch_a_backup_writer_feasibility.py",
            "audit_backend_rust_phase_e_batch_b_prep_truth.py",
            "phase5-decommission-blockers-20260329.md",
            "later same-stack repaired live boot/repair operational context",
            "fresh healthy-at-probe refresh",
            ".omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/",
            "Python-vs-Rust storage visibility split",
            "Python storage-visible services still bind-mount `/app/backend/storage`",
            "Rust services have no `/app/backend/storage` bind mount in `docker inspect`",
            "the current Rust services have no `/app/backend/storage` bind mount in `docker inspect`",
            "same-stack Python cleanup probe framed as present-state operational context only",
            "rollback discoverability after a real handoff",
            "rollback-capable control plane",
            "gateway exact-match public trigger + download traffic can now land on Rust while storage/artifact ownership remains Python for the shipped export path",
            "shipped storage/artifact handoff is still incomplete",
            "so the shipped storage/artifact handoff is still incomplete.",
            "public/manual backup trigger transfer is now landed on the shipped exact-match path",
            "shipped `POST /api/v1/data/backup` route plus `JobType.BACKUP` now exist",
            "`backup_artifact` candidate domain plus backup start/execute queue/worker plumbing are landed",
            "repo-local Rust-produced backup archive/list parity exists through the shared Rust archive writer",
            "live shipped-worker archive handoff proof, storage/artifact handoff, and rollback discoverability after a real handoff remain missing",
            "dedicated post-handoff cleanup rollback drill artifact",
            "optional Rust cleanup-owner candidate mount scaffold and optional Rust artifact-worker storage scaffold as preparation-only context rather than live docker inspect evidence or owner-switch proof",
            "optional resolved compose storage visibility as scaffold-only compose shape",
            "cleanup-handoff missing-primitives audit",
            "Batch B restore/upload Python-owner stop-line only, with the restore-start helper rejecting non-basename archive filenames before ownership gate/service lookup/enqueue and Python byte-level MIME / dangerous-extension validation still gating uploads before Rust",
            "rollback discoverability after a real handoff or a rollback-capable control plane; that future claim still requires a dedicated post-handoff cleanup rollback drill artifact.",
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
    }


def build_summary(
    *,
    phase5_blockers: str,
    route_owner_manifest: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, Any]:
    blockers = audit_phase5_blockers(phase5_blockers)
    manifest = audit_route_owner_manifest(route_owner_manifest)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)

    stop_line = {
        "phase5_blockers_ready": all(blockers.values()),
        "route_owner_manifest_ready": all(manifest.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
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
            "authority, media/image, export/restore, and approval-readiness stop "
            "lines decomposed as Python-owned blockers instead of drifting into owner-transfer or "
            "decommission claims. The cleanup-handoff missing-primitives audit also keeps the optional Rust cleanup-owner candidate scaffold and optional resolved compose storage visibility nested as preparation-only context and scaffold-only compose shape rather than live docker inspect evidence or owner-switch proof."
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
        },
        "checks": {
            "phase5_blockers": blockers,
            "route_owner_manifest": manifest,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
        },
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
    )

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")

    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\nWrote {display_path(summary_path)}")
    return 0 if summary["stop_line"]["storage_artifact_blocker_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
