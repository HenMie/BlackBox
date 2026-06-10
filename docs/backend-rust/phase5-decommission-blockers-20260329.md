# Phase 5 decommission blocker matrix — 2026-03-29

Status: evidence-grounding draft (not a decommission approval)
Date: 2026-03-29
Operator: `worker-1`

## Purpose

Freeze the exact repo-side blockers that still prevent any truthful “Phase 5
Python retirement” claim.

This artifact does **not** approve Phase 5 decommission. It exists so future
reviews can point at exact files and ownership truths instead of collapsing the
remaining stop-line into a vague “approval pending” summary.

## Current blocker matrix

<!-- markdownlint-disable MD013 -->
| Blocker | Current ownership truth | Exact repo evidence | Why Phase 5 is still blocked |
| --- | --- | --- | --- |
| Broad public `/api` route ownership still lands on Python | Python is still the default public traffic owner for the shipped API surface, even though `/api/v1/auth`, `/api/v1/usage/tokens/*` token usage public read/manual aggregate prefix, the character memory-toggle regex exception, the character list/detail exact/regex GET/OPTIONS plus exact DELETE exceptions, the calendar anniversary write regex exception, the calendar month/festival GET/OPTIONS regex exception, sticker CRUD/search/match exact/regex exceptions, sticker CRUD/search/match exact/regex exceptions with auto-tag Python fallback, diary/moments read-only exact/regex GET/OPTIONS exceptions, conversation read-only exact/regex GET/OPTIONS exceptions, memory GET/DELETE/OPTIONS vector-clear plus GET/OPTIONS read exact/regex exceptions, the media metadata-list exact GET/OPTIONS exception, the provider credential list/detail/create/delete/official-validation exact/regex exceptions, the prompt variables/templates/schemes exact/regex GET/OPTIONS exceptions, the model-preset/settings-model exact/regex GET/OPTIONS plus settings assignment PATCH exceptions, the admin GET/OPTIONS exact/regex plus task-default PATCH exception, the narrow backup public-read GET family, and exact backup/export/restore trigger exceptions are now gateway default/prefix/exact-match → Rust hybrid exceptions | `backend/app/main.py`, `nginx.conf`, `docker-entrypoint.sh`, `docs/backend-rust/route-owner-manifest-v0.md`, `docs/backend-rust/public-auth-gateway-verification.md`, `docs/backend-rust/public-backup-read-gateway-verification.md`, `scripts/audit_backend_rust_broad_public_api_blocker_truth.py` | Rust has not taken broad public route ownership, so Python cannot be retired |
| Auth route-family is hybrid, not retired | `/api/v1/auth` now routes to Rust by default at the gateway, but Python still remains mounted as the rollback target and final retirement evidence is not complete | `nginx.conf`, `docker-entrypoint.sh`, `rust/crates/api-shell/src/public_api/auth.rs`, `docs/backend-rust/route-owner-manifest-v0.md`, `docs/backend-rust/control-plane-rollback-runbook.md`, `docs/backend-rust/public-auth-gateway-verification.md`, `scripts/audit_backend_rust_auth_hybrid_truth.py`, `scripts/audit_backend_rust_auth_review_evidence.py`, `scripts/audit_backend_rust_auth_retirement_blocker_truth.py` | Auth is no longer Python-only, but it is also not yet a fully retired Python surface; this blocks truthful Phase 5 completion |
| Candidate-write routing is still narrow and hybrid | Rust only owns the reviewed internal candidate-write slice; the public route and rollback target remain Python | `backend/app/services/rust_candidate_write.py`, `rust/crates/api-shell/src/runtime_domain_ownership.rs`, `docs/backend-rust/route-owner-manifest-v0.md` | The current code proves a narrow hybrid cut, not full-route or full-runtime replacement |
| Job runtime and scheduler ownership still remain partly Python | TaskIQ broker discovery, scheduler execution, and multiple worker task domains still run through Python; Phase C now records that `memory_rebuild_runtime` now has a Rust-owned vectors lane plus Rust internal read/control-plane parity for provider/model/prompt/conversation domains; equivalently, Phase C now includes a Rust-owned vectors-only `memory_rebuild_runtime` slice plus Rust internal read/control-plane parity for provider/model/prompt/conversation domains, but backup creation / cron, moments/diary scheduled execution, `table_fill` / `all`, scheduler ownership, and broad public memory route ownership still remain Python-owned | `backend/app/taskiq_broker.py`, `backend/app/taskiq_scheduler.py`, `backend/app/routers/memory.py`, `backend/app/services/memory_rebuild.py`, `rust/crates/api-shell/src/candidate_write.rs`, `rust/crates/api-shell/src/app.rs`, `docs/backend-rust/job-semantics-adr-template.md`, `docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md`, `docs/backend-rust/phase-c-read-internalization-20260411.md`, `scripts/audit_backend_rust_memory_rebuild_phase_c_truth.py`, `scripts/audit_backend_rust_backup_creation_cron_owner_truth.py`, `scripts/audit_backend_rust_moments_diary_cron_owner_truth.py`, `scripts/audit_backend_rust_table_fill_auto_fill_owner_truth.py`, `scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py` | Python still owns real queue/runtime semantics for non-migrated domains, so removing it would orphan active job domains; the landed Phase C read/control-plane slices do not change public runtime ownership; the vectors-only memory rebuild lane is the only landed Rust runtime-owner slice, while backup creation / cron, moments/diary scheduled execution, `table_fill` / auto-fill orchestration, scheduler ownership, and broader job-runtime/scheduler ownership remain on Python |
| Storage / artifact ownership still remains Python | Uploads and generated images (except candidate_write-only path materialization plus internal media file write/delete/visibility, MediaAsset create/delete/list/lookup, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload create/delete composite prep, generated-image rollback visibility prepare evidence as prep-only delete-request materialization, direct Rust public upload sidecar common image/pdf/video/audio byte-signature resolution before the DB boundary, candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership, the user-upload/generated-image candidate_write upload-composite payload-return prep branches, the user-upload candidate_write delete-composite prep branch, the generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool, and the Rust upload-composite dangerous-extension / allowed MIME-prefix rechecks, checksum/content SHA-256 guard, paired PNG/JPEG/GIF/WebP dimension metadata consistency guard, common image/pdf/video/audio byte-signature mismatch guard, and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool), backups, exports, restore side effects, and cleanup authority are still Python-owned even though mixed old/new compatibility evidence now exists | `backend/app/services/backup_catalog.py`, `backend/app/services/backup_restore.py`, `backend/app/services/media.py`, `backend/app/routers/backup.py`, `backend/app/services/rust_candidate_write.py`, `docs/backend-rust/storage-migration-adr-template.md`, `docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md`, `docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md`, `docs/backend-rust/public-backup-read-gateway-verification.md`, `docs/backend-rust/backup-public-read-live-rollback-drill-20260406.md`, `scripts/audit_backend_rust_storage_compatibility_truth.py`, `scripts/audit_backend_rust_cleanup_authority_truth.py`, `scripts/audit_backend_rust_cleanup_authority_live_evidence.py`, `scripts/audit_backend_rust_media_owner_truth.py`, `scripts/audit_backend_rust_export_restore_owner_truth.py`, `scripts/audit_backend_rust_backup_restore_followup_truth.py`, `scripts/audit_backend_rust_backup_public_helper_truth.py`, `scripts/audit_backend_rust_backup_public_read_hybrid_truth.py`, `scripts/audit_backend_rust_backup_public_read_review_evidence.py`, `scripts/audit_backend_rust_backup_public_read_live_rollback.py`, `scripts/audit_backend_rust_storage_approval_readiness_truth.py`, `scripts/audit_backend_rust_phase_e_batch_a_plan_truth.py`, `scripts/audit_backend_rust_batch_a_live_candidate_selection.py`, `scripts/audit_backend_rust_batch_a_export_first_live_writer_feasibility.py`, `scripts/audit_backend_rust_batch_a_backup_writer_feasibility.py`, `scripts/audit_backend_rust_phase_e_batch_b_prep_truth.py`, `scripts/audit_backend_rust_phase_e_published_artifact_worker_smoke.py`, `scripts/audit_backend_rust_remaining_flow_plan_truth.py`, `scripts/audit_backend_rust_phase_e_g_gap_truth.py`, `scripts/audit_backend_rust_cleanup_handoff_feasibility_truth.py`, `scripts/audit_backend_rust_cleanup_handoff_missing_primitives.py`, `scripts/audit_backend_rust_storage_artifact_blocker_truth.py` | Python still owns discoverability, archive layout, restore safety, cleanup, and public `/api/v1/data` route authority for storage-backed artifacts; helper materializers do not equal owner transfer. Python still owns discoverability, archive layout, restore safety, cleanup, and public `/api/v1/data` route authority for storage-backed artifacts; helper materializers, live cleanup field evidence, reviewer-facing narrow backup public-read evidence, narrow public-read routing, and the live rollback drill do not equal owner transfer |
| Approval and shadow-review gates remain open | Required route-owner, job/runtime, storage, and shadow sample review sign-offs are still unchecked | `docs/backend-rust/route-owner-approval-packet-20260328.md`, `docs/backend-rust/shadow-mirror-policy.md`, `docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md`, `scripts/audit_backend_rust_phase_a_signoff_scaffolds.py`, `scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py`, `scripts/audit_backend_rust_shadow_review_truth.py`, `scripts/audit_backend_rust_storage_approval_readiness_truth.py`, `scripts/audit_backend_rust_approval_review_blocker_truth.py` | Even the current narrow candidate-write evidence is not yet fully approved for broader handoff decisions |
| Broader expansion beyond the reviewed narrow lanes is still unapproved | Recorded drills now cover both service-scoped runtime-unit restarts and the narrow `chat_message_stream`, `token_usage_ledger`, and `memory_writeback` candidate lanes, but not broad public route families; the new published-release audit now shows the truthful split-runtime pair `v0.2.9` and `v0.2.11` exists for the auth-lane trio and the recorded published-image rollback artifact proves that pair can be exercised for `blackbox-api`, `blackbox-rust-api`, and `blackbox-gateway`; artifact-worker lanes now also have their own truthful published baseline / rollback pair via `v0.2.12` / `v0.2.13`, with per-unit Docker manifests plus a recorded published-tag restart drill for `blackbox-rust-export-worker` / `blackbox-rust-backup-worker`, but that narrower closure still does not prove shipped-path write ownership, Python stop-writing, or real-handoff rollback discoverability | `docs/backend-rust/deploy-split-review.md`, `docs/backend-rust/deploy-unit-restart-drill-20260331.md`, `docs/backend-rust/published-release-image-audit-20260401.md`, `scripts/audit_backend_rust_gate_b5_release_proof.py`, `scripts/audit_backend_rust_published_release_images.py`, `docs/backend-rust/route-owner-switch-live-exercise-20260328.md`, `docs/backend-rust/chat-message-stream-rollback-drill-20260328.md`, `docs/backend-rust/token-usage-rollback-drill-20260328.md`, `docs/backend-rust/memory-writeback-rollback-drill-20260328.md` | The repo now has split-runtime restart confidence plus narrow internal-lane rollback confidence, and the published auth-lane rollback proof is now closed for the reviewed trio; it is still not broad public cutover or Python shutdown proof, and broader expansion remains unapproved because broad public route families, runtime/scheduler ownership, storage/artifact ownership, shipped-path write/stop-writing/real-handoff rollback proof, and approval/review gates remain open |
<!-- markdownlint-enable MD013 -->

## Ownership truths that matter most

1. **Python still owns broad public traffic ingress.**
   - `backend/app/main.py` still mounts the public routers on the Python app.
   - `nginx.conf` still sends `location /api/` to `DEFAULT_API_UPSTREAM`.
   - `docs/backend-rust/route-owner-manifest-v0.md` now lists `/api/v1/auth`,
     token usage, user profiles, media metadata-list GET/OPTIONS,
     prompt variables/templates/schemes GET/OPTIONS, model-preset/settings-model GET/OPTIONS reads plus settings assignment PATCH, character memory-toggle writes, character list/detail GET/OPTIONS plus exact DELETE, calendar anniversary writes, calendar month/festival GET/OPTIONS reads, sticker CRUD/search/match exact/regex exceptions with auto-tag Python fallback, diary/moments read-only exact/regex GET/OPTIONS exceptions, admin GET/OPTIONS exact/regex plus task-default PATCH exception, and narrow data
     surfaces as hybrid exceptions, but broad public route families still remain
     Python-owned.

2. **Auth is now a hybrid route-family, but not a retired Python surface.**
   - `nginx.conf` now sends `location ^~ /api/v1/auth/` to
     `AUTH_API_UPSTREAM`.
   - `docker-entrypoint.sh` defaults `AUTH_API_UPSTREAM` to the Rust API while
     broader public `/api/` stays on `DEFAULT_API_UPSTREAM`.
   - `rust/crates/api-shell/src/public_api/auth.rs` implements Rust public auth
     handlers.
   - `backend/app/routers/auth.py` still exists as the Python rollback target,
     and `docs/backend-rust/control-plane-rollback-runbook.md` still documents
     switching auth traffic back to Python.

3. **Rust ownership is still explicitly hybrid, not global.**
   - `backend/app/services/rust_candidate_write.py` only routes selected
     `/_internal/candidate-write/*` paths through the domain-scoped switch envs.
   - that same client now also routes the backup public-read shadow lookup
     control-plane (`/_internal/backup/job-status/lookup`,
     `/_internal/backup/export-history/lookup`, `/_internal/backup/list/lookup`)
     through `BACKUP_READ_API_UPSTREAM`, and nginx now uses the same upstream
     for the narrow public `GET /api/v1/data/backups`, `GET /api/v1/data/exports`,
     and `GET /api/v1/data/jobs/{job_id}` family, but backup/export/restore writes, download/file-serving, storage ownership, and rollback target remain Python-owned. Exact export trigger/download, exact backup trigger, and exact restore trigger are now narrow Rust gateway exceptions only; exact restore trigger ingress/job emission is the only restore write exception, while import-closeout writes, restore runtime, storage ownership, and rollback target remain Python-owned.
   - `rust/crates/api-shell/src/runtime_domain_ownership.rs` still reports
     `runtime_state_write_owner(...) == "hybrid"` when candidate-write is enabled.
   - `docs/backend-rust/route-owner-manifest-v0.md` still keeps the rollback
     target as Python for all current candidate domains.
   - `docs/backend-rust/public-backup-read-gateway-verification.md` plus
     `scripts/audit_backend_rust_backup_public_read_hybrid_truth.py` now keep
     the narrow backup public-read GET family grounded as a gateway rollback
     surface only, not as write/download/storage handoff.

4. **Python still owns real job-runtime infrastructure.**
   - `backend/app/taskiq_broker.py` still defines the production `ListQueueBroker`
     and task discovery import surface.
   - `backend/app/taskiq_scheduler.py` still defines the production
     `TaskiqScheduler`.
   - `backend/app/services/backup.py` still exposes Python-owned `@broker.task`
     handlers for backup/export/restore execution.
    - `backend/app/routers/memory.py` plus `backend/app/services/memory_rebuild.py`
      still keep the remaining `table_fill` / `all` memory rebuild runtime scope
      on Python for advisory lock, active-job conflict check, `AsyncJob`
      create/update, TaskIQ enqueue, and worker execution; see
      `docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md`.
    - `scripts/audit_backend_rust_memory_rebuild_phase_c_truth.py`,
      `scripts/audit_backend_rust_backup_creation_cron_owner_truth.py`,
      `scripts/audit_backend_rust_moments_diary_cron_owner_truth.py`, and
      `scripts/audit_backend_rust_table_fill_auto_fill_owner_truth.py` now keep
      the landed Phase C memory/internal parity slices, backup creation / cron,
      moments/diary scheduled execution, and table-fill / auto-fill follow-up
      grounded as executable runtime-owner stop lines rather than a single
      prose-only job-runtime blocker summary.

5. **Python still owns storage and artifact safety boundaries.**
   - `backend/app/services/backup_catalog.py` still defines the live backup,
     export, and uploads directory helpers plus export visibility rules.
   - `backend/app/services/backup_restore.py` still owns restore extraction,
     stage-and-swap safety, and import/restore status closeout; only the
     narrow post-import vectors-only rebuild follow-up is now delegated to Rust.
   - `backend/app/services/media.py` still owns libmagic MIME detection for production/candidate_write upload composites, public filesystem boundary enforcement, public fallback file save/delete, media DB write boundaries, upload/delete/file-serving, and route-family-complete ownership while exact GET/OPTIONS `/api/v1/media` metadata-list can land on Rust and the direct Rust public upload sidecar resolves common image/pdf/video/audio byte signatures before its DB boundary below gateway owner transfer; the Rust media metadata guard + storage-path materializer plus internal file write/delete/visibility, MediaAsset create/delete/list/lookup, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload create/delete composite helpers, and Rust dangerous-extension / allowed MIME-prefix rechecks, checksum/content SHA-256 guard, paired PNG/JPEG/GIF/WebP dimension metadata consistency guard, common image/pdf/video/audio byte-signature mismatch guard, and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool are candidate_write prep only.
   - `scripts/audit_backend_rust_storage_compatibility_truth.py`,
     `scripts/audit_backend_rust_cleanup_authority_truth.py`,
     `scripts/audit_backend_rust_cleanup_authority_live_evidence.py`,
     `scripts/audit_backend_rust_media_owner_truth.py`,
     `scripts/audit_backend_rust_export_restore_owner_truth.py`,
     `scripts/audit_backend_rust_backup_restore_followup_truth.py`,
     `scripts/audit_backend_rust_backup_public_read_live_rollback.py`,
     `scripts/audit_backend_rust_storage_approval_readiness_truth.py`,
     `scripts/audit_backend_rust_phase_e_batch_b_prep_truth.py`, and
     `scripts/audit_backend_rust_cleanup_handoff_missing_primitives.py` now keep
     compatibility, cleanup-authority, current worker-backed cleanup field
     evidence, media/image, export/restore, the landed
     `backup_restore_vector_rebuild_followup` anchor plus candidate_write restore-start job-emitter prep helper plus its route-level non-basename archive filename guard before service lookup plus internal restore archive preflight adapter plus internal restore closeout-plan adapter plus public restore trigger exact-match ingress/job-emitter helper plus its route-level invalid filename guard before backup-list lookup plus restore_archive readability/import/profile/normalization/preflight/stage prep (including Python import-row normalization for legacy sticker tags, AICharacter profile-field clears, default conversation profile backfill, and restorable user metadata fields) plus restore_closeout_plan completed/failed closeout shape plus user-status reset prep, the route-family-specific
     backup public-read live rollback proof, the Batch B restore/upload prep
     stop-line, and approval-pending stop lines executable so this blocker
     cannot collapse back into a prose-only owner-transfer summary. The optional Rust cleanup-owner candidate
     scaffold remains preparation-only context beneath that same stop-line
     chain, not owner-transfer proof.

6. **The remaining stop-line is both operational and approval-bound.**
   - `docs/backend-rust/route-owner-approval-packet-20260328.md` still leaves
     route-owner, job semantics, storage migration, and shadow review
     sign-offs open.
   - `docs/backend-rust/deploy-split-review.md` still says broad Rust
     production-write ownership is not ready.
   - `docs/backend-rust/route-owner-switch-live-exercise-20260328.md` still
     stops short of broad public `/api` cutover or Python retirement.

## Truthful current statement

- The narrow Phase 3 candidate-write slice is materially implemented.
- The broad public `/api` blocker now also points back to executable
  `scripts/audit_backend_rust_broad_public_api_blocker_truth.py` truth only:
  the default public `/api` gateway surface still lands on Python, while auth,
  the token usage public read/manual aggregate prefix, the media metadata-list
  GET/OPTIONS exact exception, the provider credential list/detail/create/delete/official-validation exact/regex exceptions, the prompt variables/templates/schemes GET/OPTIONS exact/regex exceptions, the model-preset/settings-model GET/OPTIONS plus settings assignment PATCH exact/regex exceptions, the narrow backup public-read GET family, exact
  export trigger/download plus exact backup/restore triggers remain route-family-specific exceptions, and
  character memory-toggle writes now land on Rust as a rollback-scoped regex
  exception, character list/detail GET/OPTIONS plus exact DELETE now land on Rust as rollback-scoped read-only exceptions, provider credential list/detail/create/delete/official-validation now lands on Rust as a rollback-scoped exception, model-preset/settings-model GET/OPTIONS reads plus settings assignment PATCH now land on Rust as
  rollback-scoped exceptions, admin GET/OPTIONS reads plus the system-settings PATCH, error-log DELETE, cleanup trigger POST, and task-default assignment PATCH now land on
  Rust as rollback-scoped exceptions, prompt variables/templates/schemes
  GET/OPTIONS reads now land on Rust as rollback-scoped read-only exceptions, and calendar anniversary write routes now
  land on Rust as a rollback-scoped regex exception, calendar month/festival GET/OPTIONS reads now land on Rust as a rollback-scoped read-only exception, sticker CRUD/search/match routes now land on Rust as rollback-scoped exact/regex exceptions while auto-tag remains Python-owned, and diary/moments GET/OPTIONS reads now land on Rust as rollback-scoped read-only exceptions, conversation GET/OPTIONS reads now land on Rust as rollback-scoped read-only exceptions, and memory GET/OPTIONS reads plus exact vector-clear DELETE now land on Rust as rollback-scoped hybrid exceptions. These are route-family-specific exceptions only, not broad public
  `/api` ownership.
- The auth route-family is materially in hybrid operation, but still has Python
  rollback dependency and lacks final retirement proof; treat the executable
  auth truth audit as route-family-specific confidence only, not as approval
  for auth retirement, broader route-owner expansion, or Phase 5 decommission.
- The auth retirement blocker now also points back to executable
  `scripts/audit_backend_rust_auth_retirement_blocker_truth.py` blocker
  truth only: it keeps the route-family-specific auth hybrid, Python
  rollback dependency, reviewer-facing auth packet/blocker evidence, README
  index, and verification map synchronized as auth retirement blocked by
  current repo truth rather than drifting into broad public `/api` cutover,
  live approver sign-off, Phase 5 decommission, or Python retirement.
- Auth, approval/shadow-review, and broader expansion blockers now point back
  to executable repo-backed audits rather than prose-only summaries.
- The job-runtime/scheduler blocker now points back to executable Phase C
  memory-runtime / internal-read parity truth plus backup creation / cron,
  moments/diary cron, and table-fill / auto-fill owner-boundary audits instead
  of a single prose-only runtime blocker summary.
- The job-runtime/scheduler blocker now also points back to executable
  `scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py` consistency
  audit only: it keeps the landed Phase C memory-runtime / internal-read
  parity, backup creation / cron, moments/diary cron, and table-fill /
  auto-fill blocker wording synchronized
  across the blocker matrix, sub-audits, README, and verification map, and
  does not by itself directly prove live runtime ownership in broker,
  scheduler, or worker implementation files.
- In Phase 5 closeout wording, that same runtime/scheduler blocker now also
  points back to executable vectors-only memory-rebuild, backup creation /
  cron, moments/diary cron, and table-fill / auto-fill owner-boundary audits
  instead of a single prose-only runtime blocker summary.
- In Phase 5 closeout wording, that same runtime/scheduler blocker now also
  points back to executable
  `scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py` consistency
  audit only: it keeps the vectors-only memory-rebuild, backup creation /
  cron, moments/diary cron, and table-fill / auto-fill blocker wording
  synchronized across the blocker matrix, sub-audits, README, and verification
  map, and does not by itself directly prove live runtime ownership in broker,
  scheduler, or worker implementation files.
- The landed Phase C slices still stay boundary-limited; backup creation
  runtime, moments/diary scheduled execution, table-fill / auto-fill
  orchestration, and broader scheduler/runtime ownership remain Python-owned.
- Current Phase D cron-domain work therefore stays prep-only beneath that same
  runtime/scheduler stop line: `docs/backend-rust/job-semantics-adr-template.md`
  already freezes the minute-scheduled duplicate-avoidance semantics for
  backup/moments/diary cron and requires takeover proof that names the
  lease/lock owner, observation command, and rollback behavior before any Rust
  cron-domain handoff.
- Shared D3 sync in this lane is therefore limited to tightening that proof
  shape in repo-facing summaries; it is **not** a serial owner flip, **not** a
  scheduler handoff, and **not** additional Phase 5 progress.
- The storage/artifact blocker now points back to executable compatibility,
  cleanup-authority, media/image, export/restore, and approval-readiness audits
  instead of a single prose-only handoff summary.
- The storage/artifact blocker also points back to executable Batch A
  scaffold-only truth, remaining-flow planning truth, Phase E/G exact
  remaining-gap truth, and cleanup-handoff feasibility truth, so scaffold-only
  prep, exact remaining gaps, and the current no-proof-runner state cannot
  drift into implied handoff/readiness claims.
- Rust public API now exposes the trigger contract, and exact-match shipped
  trigger + download ingress can now land on Rust while storage/artifact
  ownership still remains Python.
- The storage/artifact blocker now also points back to executable Batch A live
  candidate selection truth, export-first live writer feasibility truth,
  backup-writer feasibility truth,
  remaining-flow planning truth, Phase E/G exact remaining-gap truth, and
  cleanup-handoff feasibility truth, so the first truthful candidate, current
  missing-primitives state, and export-first feasibility stay below live
  writer/handoff/readiness claims. Exports may now be the first truthful Batch A live owner-flip candidate, and the repo now has an internal Rust export runtime primitive: `rust/crates/runtime-kernel/src/candidate_write.rs` now exposes `export_artifact`, `rust/crates/api-shell/src/app.rs` now adds `/_internal/candidate-write/export/start`, and the Rust runtime now has a dedicated export worker lane that can create compatible export archives plus close `async_jobs`. `rust/crates/api-shell/src/public_api/mod.rs` now exposes public Rust
  `POST /api/v1/data/export` plus
  `GET /api/v1/data/export/{job_id}/download`, but that new primitive is still not the public
  owner flip: export download/file-serving can now land on Rust on the exact-match route, but storage/artifact owner flip remains Python-owned; gateway exact-match public trigger + download traffic can now land on Rust while storage/artifact ownership remains Python. Isolated local repo-head Rust export live proof now exists in
  `.omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/summary.json`, where local Rust API/export-worker/gateway images complete a gateway exact-match export and expose it through job/list/download as `completed` / `download_ready=true`. Local repo-head export rollback discoverability proof now also exists in `.omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json`, where switching the gateway to the Python rollback target still returned 200 for the separate rollback-supplement Rust-produced export job/list/download and restoring the gateway baseline kept the rollback-supplement job/list/download checks at 200. Those local proofs are still not published/shipped release-path artifact-worker proof, Python stop-writing proof, completion-grade published/shipped rollback proof, public owner-flip, or handoff proof. truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-export-worker`, published release tags and per-unit Docker manifests are both present for the audited set, and the recorded published-tag restart drill proves image-tag rollback across that artifact-worker pair, but this narrower release-path closure is still not published/shipped release-path artifact-worker proof and still does not satisfy shipped-path Rust write proof, Python stop-writing proof, or rollback discoverability after a real handoff. Python still owns `backend/app/routers/backup.py::trigger_export` -> `backend/app/services/backup.py::export_user_task` -> `backend/app/services/backup_catalog.py::_export_user_data` / `_write_archive` / `_uploads_dir` on the rollback/current owner path.
- Backups remain the second Batch A class. The repo now has an internal backup
  runtime primitive: `backup_artifact` is in the Rust candidate-domain catalog,
  `rust/crates/api-shell/src/public_api/mod.rs` now registers public
  `POST /api/v1/data/backup`, `nginx.conf` exact-match shipped backup trigger
  can now land on Rust, `backend/app/constants.py` now includes `JobType.BACKUP`,
  `rust/crates/api-shell/src/app.rs` now serves
  `/_internal/candidate-write/backup/start`, and the Rust runtime now has backup
  start/execute queue + worker plumbing in `rust/crates/api-shell/src/candidate_write.rs`.
  Python `backup_cron_task` now delegates to `create_candidate_backup_start(...)` in `candidate_write` mode rather than calling `create_backup(...)` plus
  `cleanup_old_backups_if_enabled(...)` directly, so the repo now proves **manual + cron backup
  producer transfer**: public/manual backup trigger can land on Rust and scheduled
  cron emission can also land on Rust. Focused API/unit regressions now further guard that the public/manual candidate branch skips local Python `AsyncJob` creation plus `backup_user_task.kiq(...)`, and that the cron candidate branch skips Python `create_backup(...)` plus backup cleanup. Repo-local Rust-produced archive/list
  parity now also exists because `storage_mixed_artifact_probe` reuses Rust
  `write_storage_archive(...)` to create a compatible backup archive under the
  normal backup root and Python `list_backups(...)` can discover it. Isolated
  local repo-head backup live proof now also exists in
  `.omx/artifacts/phase-e-local-artifact-worker-live-backup-20260422/summary.json`,
  where local Rust API/backup-worker/gateway images complete a gateway
  exact-match backup trigger, write `2026-04-22.tar.gz` under the shared normal
  backup root, and expose it through `GET /api/v1/data/jobs/{job_id}` plus
  `GET /api/v1/data/backups` as `completed` / listed. That same local proof
  also required a narrow repo fix: Rust public job-status lookup had been
  wrongly filtering `backup` jobs, so
  `rust/crates/api-shell/src/async_job_backup_job_status_lookup.rs` now includes
  `backup` in the supported public job-type set instead of falsely returning
  `Async Job not found`. Local repo-head backup rollback discoverability proof now also exists in `.omx/artifacts/phase-e-local-rollback-discoverability-backup-20260422/summary-live.json`, where switching the gateway to the Python rollback target still returned 200 for the separate rollback-supplement Rust-produced backup job/list/restore trigger and restoring the gateway baseline kept the rollback-supplement job/list checks at 200. truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-backup-worker`, published release tags and per-unit Docker manifests are both present for the audited set, and the recorded published-tag restart drill proves image-tag rollback across that artifact-worker pair. But final Python stop-writing acceptance, live shipped-worker handoff proof, storage/artifact handoff, rollback
  discoverability after a real handoff, and full handoff proof are still
  missing. Completion-grade published/shipped rollback proof also remains open. Backup-writer work therefore remains producer-transfer plus
  repo-local archive/list parity truth, not storage/artifact handoff and not
  Phase 5 proof.
- The Phase E Batch B restore/upload prep truth audit now freezes restore as
  Rust internal candidate_write restore-start job-emitter prep helper plus its route-level non-basename archive filename guard before service lookup plus internal restore archive preflight adapter plus internal restore closeout-plan adapter plus public restore trigger exact-match ingress/job-emitter helper plus its route-level invalid filename guard before backup-list lookup plus restore_archive readability/import/profile/normalization/preflight/stage prep (including Python import-row normalization for legacy sticker tags, AICharacter profile-field clears, default conversation profile backfill, and restorable user metadata fields) plus restore_closeout_plan completed/failed closeout shape plus user-status reset prep plus Python worker/runtime archive/import closeout, upload/media as Python-mounted route-family/generated-image owner while candidate_write list/lookup uses Rust truth with Python byte-level MIME / dangerous-extension validation still gating production/candidate_write upload composites before Rust, while the direct Rust public upload sidecar now resolves common image/pdf/video/audio byte signatures before the DB boundary, plus Rust dangerous-extension / allowed MIME-prefix rechecks plus checksum/content SHA-256 guard plus paired PNG/JPEG/GIF/WebP dimension metadata consistency guard plus common image/pdf/video/audio byte-signature mismatch guard plus same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool around the upload/delete composite helpers, and Rust
  metadata guard + storage-path materializer plus internal file write/delete/visibility, MediaAsset create/delete/list/lookup, MessageMedia link with same-user owner gate prep plus display-order validation before the message-media route requires a database pool, upload create/delete composite prep primitives plus generated-image rollback visibility prepare evidence as prep-only delete-request materialization plus Rust dangerous-extension / allowed MIME-prefix rechecks, checksum/content SHA-256 guard, paired PNG/JPEG/GIF/WebP dimension metadata consistency guard, common image/pdf/video/audio byte-signature mismatch guard, and same-user public-route candidate upload/delete gates before the upload-create/upload-delete routes require a database pool, candidate_write public list/lookup Rust truth with owner guard plus Rust lookup+visibility-gated serve and Rust lookup-gated delete below route-family ownership, user-upload/generated-image candidate_write upload-composite payload-return prep branches, user-upload candidate_write delete-composite prep branch, and generated-image candidate_write MessageMedia-link prep branch with same-user owner gate enforcement and display-order validation before the message-media route requires a database pool only, and the landed
  `backup_restore_vector_rebuild_followup` helper plus candidate_write restore-start job-emitter prep helper plus its route-level non-basename archive filename guard before service lookup plus internal restore archive preflight adapter plus internal restore closeout-plan adapter plus public restore trigger exact-match ingress/job-emitter helper plus its route-level invalid filename guard before backup-list lookup plus restore_archive readability/import/profile/normalization/preflight/stage prep (including Python import-row normalization for legacy sticker tags, AICharacter profile-field clears, default conversation profile backfill, and restorable user metadata fields) plus restore_closeout_plan completed/failed closeout shape plus user-status reset prep as the restore-side
  Rust prep slices in that family; it is not restore runtime ownership
  handoff, not restore/import status closeout handoff, not upload/media runtime
  or storage ownership handoff, not route-family-complete public-route-wired `MediaAsset` ownership,
  not `MessageMedia` ownership, and not generated-image storage ownership
  transfer.
- The published Phase E artifact-worker smoke audit now also keeps the stronger
  Batch A published truth explicit: `scripts/audit_backend_rust_phase_e_published_artifact_worker_smoke.py` plus `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json` record that the published `v0.2.13` Rust API/gateway/export-worker/backup-worker image set can run exact-match export/backup green, `.omx/artifacts/phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json` records same-artifact Python rollback discoverability for that same Batch A path, and the worker-down / rust-only exact-match drills keep the remaining gap below Phase E completion as historical published `v0.2.13` evidence: export/backup stayed green while `07-restore-trigger-for-backup.json` returned 502 before the current repo-head restore exact-match ingress/job-emitter cutover. The 2026-04-28 attribution rerun at `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260428-export-backup-writer-attribution/summary.json` now also proves one rust-only export job id / filename / download byte count and one backup job id / target date / filename / size stay aligned through the public read surfaces while Python API/worker are absent. That newer bundle sharpens the remaining Batch A stop-line to final Phase E-wide Python stop-writing claim acceptance, backup cleanup coupling acceptance, external storage sign-off, and the non-Batch-A Phase E lanes rather than missing published release-path smoke.
- The storage/artifact blocker now also keeps the cleanup-handoff
  missing-primitives audit, the optional Rust cleanup-owner candidate scaffold,
  and the optional resolved compose storage visibility nested as
  preparation-only context and scaffold-only compose shape rather than live
  docker inspect evidence or owner-switch proof.
  The optional Rust cleanup-owner candidate scaffold remains
  preparation-only context rather than live docker inspect evidence or
  owner-switch proof, and the optional resolved
  compose storage visibility remains scaffold-only compose shape rather than
  live docker inspect evidence or owner-switch proof.
- The landed `backup_restore_vector_rebuild_followup` anchor plus candidate_write restore-start job-emitter prep helper plus its route-level non-basename archive filename guard before service lookup plus internal restore archive preflight adapter plus internal restore closeout-plan adapter plus public restore trigger exact-match ingress/job-emitter helper plus its route-level invalid filename guard before backup-list lookup plus restore_archive readability/import/profile/normalization/preflight/stage prep (including Python import-row normalization for legacy sticker tags, AICharacter profile-field clears, default conversation profile backfill, and restorable user metadata fields) plus restore_closeout_plan completed/failed closeout shape plus user-status reset prep still stay
  beneath those Python-owned export/restore worker-closeout and storage/artifact stop lines; they
  are internal prep reductions only, not restore execution handoff, public `/api/v1/data` cutover, or
  storage/artifact rollback handoff.
- Shared Phase D backup/export/restore runtime prep likewise stays beneath
  those same stop lines: `backend/app/routers/backup.py::trigger_export` still
  creates the public export `AsyncJob` and queues Python `export_user_task`,
  `backend/app/services/backup.py::export_user_task` still owns export
  running/completed/failed state plus archive creation, and
  `backend/app/services/backup_restore.py` still owns restore/import status
  closeout. This shared sync work is therefore **not** backup/export/restore
  runtime handoff, **not** storage/artifact handoff, and **not** public
  `/api/v1/data` cutover.
- Rust now serves the public `/api/v1/usage/tokens/*` read/manual aggregate
  prefix as a rollback-scoped exception through `TOKEN_USAGE_API_UPSTREAM`,
  while conversations/chat ownership, remaining public route families, scheduler
  ownership, broad `/api` cutover, and Python retirement remain blocked.
- Rust now serves the narrow public `/api/v1/data` backup public-read GET
  family (`/backups`, `/exports`, `/jobs/{job_id}`) through gateway-scoped
  hybrid routing, while Python still owns backup/export/restore writes, `GET /api/v1/data/export/{job_id}/download`, file-serving, storage/artifact safety, and rollback target. Exact export download/file-serving and exact restore trigger ingress are narrow route-specific exceptions, but import-closeout writes, restore runtime, storage/artifact safety, and rollback target stay Python-owned.
- The backup public-read hybrid now also has an explicit operator checklist and
  opt-in smoke coverage, but that evidence remains route-family-specific
  confidence only, not write/download/storage handoff or Phase 5 proof.
- The backup public-read reviewer-facing evidence audit now keeps the
  route-owner packet, blocker matrix, README index, and verification map
  synchronized around that same narrow GET-family hybrid, but it is still
  review evidence only, not write/download/storage handoff, broad public
  `/api` cutover, or Phase 5 proof.
- The backup public-read live rollback drill now records a gateway-only Rust →
  Python rollback and Rust restore for the narrow GET-family hybrid, but that
  evidence remains route-family-specific live rollback confidence only, not
  write/download/storage handoff or Phase 5 proof.
- That rollback record is the dedicated artifact-local
  `blackbox-backup-read-rollback-drill` compose stack using
  `compose-effective-baseline.env` / `compose-effective-rollback.env` at
  gateway origin `http://127.0.0.1:4301`, distinct from the current
  `blackbox-rust-drill` tmp cleanup probe.
- The Phase 4 review/approval packet set is materially prepared.
- The approval/review blocker now also points back to executable
  `scripts/audit_backend_rust_approval_review_blocker_truth.py` blocker truth
  only: the Phase A scaffold, route-owner readiness, storage
  approval-readiness, and shadow review lanes all remain pending-state repo
  truth rather than implied sign-off closure, live shadow enablement, or
  handoff readiness.
- The route-owner / rollback-owner artifact set now also points back to
  executable `scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py`
  readiness truth only: approval-ready with external verdict pending only,
  while the route-owner / storage sign-off row remains pending-state repo
  truth beneath the storage/artifact blocker decomposition.
- The storage migration ADR still remains approval-ready plus approver-pending
  only: mixed old/new compatibility evidence exists, but cleanup authority
  stays Python-owned and cleaner-handoff proof is still missing.
- The shadow review lane now also points back to executable
  `scripts/audit_backend_rust_shadow_review_truth.py` review truth only:
  review-ready + approver-pending only beneath that same approval/review
  blocker chain, not live shadow enablement or approval closure.
- The cleanup-authority live field evidence now records current Python
  worker-backed cleanup execution against live storage mounts, but that
  evidence proves present Python ownership only, not cleaner-handoff /
  old-cleaner-disablement proof completion or storage/artifact handoff.
  That recorded probe is specific to the current `blackbox-rust-drill` tmp
  compose stack, whose Python and Rust storage-visible services all
  bind-mount `/app/backend/storage` from `/tmp/blackbox-rust-drill/storage`
  in `docker inspect`.
- That same tmp stack previously recorded degraded siblings during the original
  probe:
  `blackbox-rust-drill-postgres-1` kept restarting with
  `initdb: error: directory "/var/lib/postgresql/data" exists but is not empty`,
  and `blackbox-rust-drill-blackbox-api-1` kept restarting with
  `socket.gaierror: [Errno -2] Name or service not known` in the current log
  tail.
- A later same-stack repair attempt recorded under
  `.omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/`
  re-materialized `/tmp/blackbox-rust-drill.env` and
  `/tmp/blackbox-rust-drill.override.yml`; the helper summary itself still kept
  `postgres_bootstrap_recovery`, `same_stack_api_recovery`,
  `cleanup_handoff_proof`, `storage_artifact_handoff`,
  `phase5_decommission`, and `python_retirement` false, while the repair log
  still converged `blackbox-rust-drill-postgres-1` and
  `blackbox-rust-drill-blackbox-api-1` back to healthy with
  `Running database migrations...` and `/health` 200. That repaired live
  boot/repair evidence remains same-stack operational context only, not
  cleanup-handoff / storage-artifact handoff / Phase 5 proof.
- A fresh same-stack refresh recorded under
  `.omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/`
  reran the cleanup probe while `blackbox-rust-drill-postgres-1` and
  `blackbox-rust-drill-blackbox-api-1` were both `running` with docker inspect
  health `healthy`; postgres logs still retained the historical
  `initdb: error: directory "/var/lib/postgresql/data" exists but is not empty`,
  while the current API tail no longer showed
  `socket.gaierror: [Errno -2] Name or service not known`. That fresher
  operational context is still cleanup-authority evidence only, not
  cleanup-handoff / storage-artifact handoff / Phase 5 proof.
  That same refresh also records the current Python storage-visible services
  `blackbox-rust-drill-blackbox-api-1`,
  `blackbox-rust-drill-blackbox-worker-1`, and
  `blackbox-rust-drill-blackbox-scheduler-1` plus current Rust services
  `blackbox-rust-drill-blackbox-rust-api-1`,
  `blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1`, and
  `blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1` all sharing
  the same `/app/backend/storage` bind mount source in `docker inspect`.
- Rust cleanup candidate collection now narrows backup cleanup to `YYYY-MM-DD.tar.gz` archives
  and export cleanup to `{job_id}.tar.gz` UUID archives while also covering restore staging
  scratch dirs plus generated-image upload candidates. Rust candidate backup/export/restore-stage/generated-image
  retention execution remains candidate_write-gated prep. `backend/app/config.py` now exposes
  `RUST_STORAGE_CLEANUP_OWNER_ENABLED` with default `False` as a standalone cleanup owner
  switch; `backend/app/services/backup.py` only skips the old Python backup/export cleaner
  when that switch is enabled in `candidate_write` mode. No cleanup-handoff runner is
  recorded yet.
  `backend/app/config.py` still exposes `PYTHON_STORAGE_CLEANUP_ENABLED` with
  default `True`, and `backend/app/services/backup.py` routes cleanup through
  `cleanup_old_backups_if_enabled(...)` / `cleanup_old_exports_if_enabled(...)`
  before delegating to Python `backup_catalog.py`; unit tests lock the disabled
  path so `backup_user_task`, `backup_cron_task`, and `export_user_task` still
  succeed with zero cleaned artifacts without calling the old cleaner;
  the optional resolved compose storage visibility only records the generated
  env/override pair as scaffold-only compose shape rather than live docker
  inspect evidence;
  `storage-mixed-old-new-artifact-drill-20260331.md` still says it does **not**
  enable any Rust cleanup path. Those Rust cleanup primitives are preparation-only and are not old-cleaner disablement proof or cleanup-handoff completion.
  `route-owner-manifest-v0.md` still keeps
  storage/artifact owner = Python.
  That default-enabled scaffold is not old-cleaner disablement proof or
  cleanup-handoff completion. The current same-stack Python cleanup probe is
  also not rollback discoverability after a real handoff or a
  rollback-capable control plane; that future claim requires a dedicated
  post-handoff cleanup rollback drill artifact.
  The top-level storage/artifact blocker therefore still treats the current
  same-stack Python cleanup probe as present-state operational context only,
  not rollback discoverability after a real handoff or a
  rollback-capable control plane.
  No truthful live cleanup-handoff proof runner can be claimed yet.
- The simple “is Phase 5 actually complete?” answer now also points back to
  executable `scripts/audit_backend_rust_phase5_completion_readiness_truth.py`
  blocker truth only: no. Broad public `/api`, auth retirement, runtime/scheduler ownership, storage/artifact ownership, approval/review closure, and Python retirement all remain blocked by current repo truth.
- Python retirement is still blocked by active Python ownership in public route
  ingress, job runtime, scheduler, and storage/artifact surfaces.
- Python retirement is also still blocked by open approval/review gates for the
  route-owner artifact set, job semantics ADR, storage migration ADR, and first
  live shadow sample-set review.
- The Python retirement blocker now also points back to executable
  `scripts/audit_backend_rust_python_retirement_blocker_truth.py` blocker
  truth only: it keeps the active Python ownership surfaces, open
  approval/review gates, Phase E/G exact remaining gaps, Phase 5
  completion-readiness answer, README index, and verification map synchronized
  as Python retirement blocked by current repo truth rather than drifting into
  implied owner-handoff closure or Phase 5 decommission.
- The recorded narrow switch/drill evidence is still not approval for broader
  route-owner expansion beyond the reviewed candidate-write lanes.

No truthful repo-side statement can currently claim:

- broad public `/api` cutover to Rust
- auth retirement
- storage/artifact ownership handoff
- full scheduler/runtime ownership handoff
- Python retirement
- completed Phase 5 Python decommission
