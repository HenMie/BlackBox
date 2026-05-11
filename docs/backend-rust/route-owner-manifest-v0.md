# Route-owner manifest v0

Date: 2026-03-26
Status: draft v0
Related plan: `docs/backend-rust/phase3-prereq-execution-plan.md`

## Purpose

Make traffic ownership, write ownership, rollback target, and operational
authority explicit before any Rust production-write handoff.

## Current default rule

Until a domain is explicitly approved for migration:

- traffic owner = Python
- DB write owner = Python
- job emitter owner = Python
- scheduler owner = Python
- storage/artifact owner = Python
- rollback target = Python

## Manifest columns

- route prefix / domain
- current traffic owner
- current traffic mode
- DB write owner
- job emitter owner
- scheduler owner
- storage/artifact owner
- rollback target
- evidence

## Domain manifest v0

| Route prefix / domain | Traffic owner | Traffic mode | DB write owner | Job emitter owner | Scheduler owner | Storage / artifact owner | Rollback target | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `/api/v1/auth` auth/session | hybrid (gateway default → Rust) | production | hybrid (Rust public handlers; Python router still mounted) | Python | n/a | Python | Python | Gateway: `nginx.conf` `location ^~ /api/v1/auth/`, `AUTH_API_UPSTREAM`, `docker-entrypoint.sh`; broader public `/api/` remains on `DEFAULT_API_UPSTREAM` via `location /api/`. Rust: `rust/crates/api-shell/src/public_api/`. Rollback: point `AUTH_API_UPSTREAM` back to the Python API without widening auth hybrid into broad `/api` owner flip. Direct to FastAPI: `backend/app/routers/auth.py`, `backend/app/main.py:62` |
| `/api/v1/error-reports` frontend error report create | hybrid (gateway exact-match → Rust) | production | hybrid (Rust public create handler; Python router still mounted for rollback) | Python cleanup task remains separate | Python for error-log cleanup task | n/a | Python | Gateway: `nginx.conf` exact `location = /api/v1/error-reports` → `ERROR_REPORTS_API_UPSTREAM`; broader public `/api/` remains on `DEFAULT_API_UPSTREAM`. Rust: `rust/crates/api-shell/src/public_api/error_reports.rs`, `rust/crates/api-shell/src/public_api/mod.rs`. Python rollback/direct route owner: `backend/app/routers/error_reports.py`, `backend/app/services/error_log.py::report_error`, `backend/app/services/error_log.py::cleanup_error_logs_task`, `backend/app/main.py:84`. Rollback: point `ERROR_REPORTS_API_UPSTREAM` back to the Python API without widening into long-tail CRUD cutover, admin/error-log cleanup ownership, broad `/api` cutover, or Python retirement. |
| `/api/v1/providers/credentials` provider credentials + validation | Python | production | Python | Python | n/a | Python | Python | `backend/app/main.py:76`, `backend/app/routers/providers.py`; Rust has direct sidecar GET list/detail route registration in `rust/crates/api-shell/src/public_api/providers.rs` and `rust/crates/api-shell/src/public_api/mod.rs` but no nginx exception; provider credential create/delete/validate, custom `base_url` probing, and production traffic ownership remain Python-owned. |
| `/api/v1/conversations` chat + import + SSE | Python | production | Python | Python | n/a | Python | Python | `backend/app/main.py:70-71`, `backend/app/services/chat.py:222-231`, `backend/app/services/chat.py:318-434`; Rust has unmounted list/detail/messages/branches read handler prep in `rust/crates/api-shell/src/public_api/conversations.rs`, but there is no `/api/v1/conversations` Rust route registration or nginx exception; chat import, SSE, message write/regeneration, and public route ownership remain Python-owned |
| `/api/v1/memory` memory CRUD + rebuild + writeback status | Python | production | Python | Python for public ingress; Rust for the landed vectors-only internal rebuild slice | Python for rebuild-related cron remains global Python lane | Python | Python | `backend/app/main.py:74`, `backend/app/routers/memory.py`, `backend/app/services/rag/writeback.py:116-177`, `backend/app/services/memory_rebuild.py:610-700`, `rust/crates/api-shell/src/candidate_write.rs`, `rust/crates/api-shell/src/public_api/memory.rs`, `docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md`; Rust has direct sidecar vector list/page/detail, existing table-scheme list, and existing table-fill scheme list GET route registration in `rust/crates/api-shell/src/public_api/memory.rs` and `rust/crates/api-shell/src/public_api/mod.rs`, but there is no nginx exception; table_fill/all and public /api traffic remain Python-owned |
| `/api/v1/usage/tokens` token usage read + manual aggregate API | hybrid (gateway prefix → Rust) | production | hybrid (Rust public read/manual aggregate handler; Python router still mounted for rollback) | n/a | n/a | n/a | Python | Gateway: `nginx.conf` prefix `location ^~ /api/v1/usage/tokens/` → `TOKEN_USAGE_API_UPSTREAM`; broader public `/api/` remains on `DEFAULT_API_UPSTREAM`. Rust: `rust/crates/api-shell/src/public_api/token_usage.rs`, `rust/crates/api-shell/src/public_api/mod.rs`, plus prior token ledger candidate-write internals. Python rollback/direct route owner: `backend/app/routers/token_usage.py`, `backend/app/services/token_usage.py`, `backend/app/main.py:82`. Rollback: point `TOKEN_USAGE_API_UPSTREAM` back to the Python API without widening into conversations/chat ownership, remaining public route-family cutover, broad `/api` cutover, scheduler ownership, or Python retirement. |
| `/api/v1/data` backup public-read GET family (`/backups`, `/exports`, `/jobs/{job_id}`) | hybrid (gateway default → Rust) | production | hybrid (Rust public-read query handlers; Python router still mounted for rollback) | Python | Python | Python | Python | Gateway: `nginx.conf` exact backup public-read GET locations + `BACKUP_READ_API_UPSTREAM`; broader `/api/` default remains on `DEFAULT_API_UPSTREAM`. Rust: `rust/crates/api-shell/src/public_api/backup.rs`, `rust/crates/api-shell/src/public_api/mod.rs`, `rust/crates/api-shell/src/app.rs`. Python rollback/direct route owner: `backend/app/routers/backup.py:972-1078,1242-1371`, `backend/app/main.py:67`. Rollback: point `BACKUP_READ_API_UPSTREAM` back to Python API without widening into POST/download/file-serving cutover. |
| `/api/v1/data` export trigger + download (`POST /export`, `GET /export/{job_id}/download`) | hybrid (gateway exact-match → Rust) | production | hybrid (Rust public trigger/download handlers; Python router still mounted for rollback) | Rust | Rust | Python | Python | Gateway: `nginx.conf` exact `location = /api/v1/data/export` plus regex `GET /api/v1/data/export/{job_id}/download` → `RUST_API_UPSTREAM`; broader `/api/` default remains on `DEFAULT_API_UPSTREAM`. Rust: `rust/crates/api-shell/src/public_api/backup.rs::trigger_export`, `rust/crates/api-shell/src/public_api/backup.rs::download_export`, `rust/crates/api-shell/src/app.rs`, `rust/crates/api-shell/src/candidate_write.rs`. Python rollback/direct route owner: `backend/app/routers/backup.py:1032-1148`, `backend/app/main.py:67`. Rollback: point the exact export-trigger + download routes back to the Python API without widening into broad `/api` cutover or storage/artifact owner handoff. |
| `/api/v1/data` backup trigger (`POST /backup`) | hybrid (gateway exact-match → Rust) | production | hybrid (Rust public trigger handler; Python router still mounted for rollback) | Rust | Rust | Python | Python | Gateway: `nginx.conf` exact `location = /api/v1/data/backup` → `RUST_API_UPSTREAM`; broader `/api/` default remains on `DEFAULT_API_UPSTREAM`. Rust: `rust/crates/api-shell/src/public_api/backup.rs::trigger_backup`, `rust/crates/api-shell/src/public_api/mod.rs`, `rust/crates/api-shell/src/app.rs`, `rust/crates/api-shell/src/candidate_write.rs`. Python rollback/direct route owner: `backend/app/routers/backup.py::trigger_backup`, `backend/app/main.py:67`. Rollback: point the exact backup-trigger route back to the Python API without widening into broad `/api` cutover or storage/artifact owner handoff. |
| `/api/v1/data` restore trigger (`POST /restore`) | hybrid (gateway exact-match → Rust) | production | hybrid (Rust restore-start AsyncJob creation; Python restore worker still owns running/completed/failed closeout) | Rust | Python | Python | Python | Gateway: `nginx.conf` exact `location = /api/v1/data/restore` → `RUST_API_UPSTREAM`; broader `/api/` default remains on `DEFAULT_API_UPSTREAM`. Rust: `rust/crates/api-shell/src/public_api/backup.rs::trigger_restore`, `rust/crates/api-shell/src/public_api/mod.rs`, `rust/crates/api-shell/src/candidate_write.rs::start_restore_runtime`. Python runtime/closeout owner: `backend/app/services/backup.py::restore_user_task`, `backend/app/services/backup_restore.py`, `backend/app/main.py:67`. Rollback: point the exact restore-trigger route back to the Python API without widening into broad `/api` cutover, restore execution handoff, import/status closeout handoff, or storage/artifact owner handoff. |
| `/api/v1/data` restore/import writes except trigger (`POST /import`; restore worker/closeout) | Python | production | Python | Python | Python | Python | Python | `backend/app/main.py:67`, `backend/app/routers/backup.py::import_backup`, `backend/app/services/backup.py::restore_user_task`, `backend/app/services/backup_restore.py`; restore execution/import closeout, archive read/write, uploads extraction, post-restore follow-up, and storage/artifact rollback remain Python-owned even though the exact restore trigger can now land on Rust |
| `/api/v1/media` media/image pipeline | Python | production with candidate_write internal helpers | hybrid (Rust candidate_write MediaAsset upload/delete helpers plus list/lookup truth; Python fallback/generated-image runtime) | Python | n/a | Python (Rust candidate_write file write/delete/visibility prep only; no storage handoff) | Python | `backend/app/main.py:73`, `backend/app/routers/media.py`, `backend/app/services/media.py`, `backend/app/services/image_gen.py`, `backend/app/services/rust_candidate_write.py`, `rust/crates/api-shell/src/media_asset.rs`, `rust/crates/api-shell/src/media_upload.rs`, `rust/crates/api-shell/src/media_storage_path.rs`; Rust also has direct sidecar GET `/api/v1/media` list and GET `/api/v1/media/{media_id}` lookup metadata route registration in `rust/crates/api-shell/src/public_api/media.rs` and `rust/crates/api-shell/src/public_api/mod.rs`, but there is no nginx exception and no Rust upload/delete/serve route owner |
| `/api/v1/moments` social moments API + tasks | Python | production | Python | Python | Python | Python | Python | `backend/app/main.py:77`, `backend/app/routers/moments.py`, `backend/app/services/moments.py:434-558`; Rust has unmounted feed/interactions read handler prep in `rust/crates/api-shell/src/public_api/moments.rs`, but there is no `/api/v1/moments` Rust route registration or nginx exception; like/comment/generate and scheduler/cron ownership remain Python-owned. |
| `/api/v1/diary` diary API + tasks | Python | production | Python | Python | Python | Python | Python | `backend/app/main.py:73`, `backend/app/routers/diary.py`, `backend/app/services/diary.py:352-430`; Rust has unmounted read handler prep in `rust/crates/api-shell/src/public_api/diary.rs`, but there is no `/api/v1/diary` Rust route registration or nginx exception; diary generation and scheduler/cron ownership remain Python-owned. |
| `/api/v1/admin*` admin surfaces | Python | production | Python | Python | Python | Python | Python | `backend/app/main.py:63-66`, `backend/app/routers/admin*.py`; Rust has unmounted admin system-settings, admin stats, admin user-list/detail, admin model-preset list/detail, admin model-task-default list/detail, admin audit-log, admin error-log stats, admin error-log detail, and admin error-log list read prep in `rust/crates/api-shell/src/public_api/admin.rs`, but there is no `/api/v1/admin*` Rust route registration or nginx exception; admin authz, audit, and settings writes remain Python-owned. |
| `/api/v1/user-profiles` user profile CRUD/default | hybrid (gateway prefix → Rust) | production | hybrid (Rust public CRUD/default handler; Python router still mounted for rollback) | n/a | n/a | n/a | Python | Gateway: `nginx.conf` prefix `location ^~ /api/v1/user-profiles` → `RUST_API_UPSTREAM`; broader public `/api/` remains on `DEFAULT_API_UPSTREAM`. Rust: `rust/crates/api-shell/src/public_api/user_profiles.rs`, `rust/crates/api-shell/src/public_api/mod.rs`. Python rollback/direct route owner: `backend/app/routers/user_profiles.py`, `backend/app/services/user_profile.py`, `backend/app/main.py:83`. Rollback: point/remove the exact prefix exception back to Python without widening into calendar/stickers/characters/prompt/model route-family cutover, conversations/chat ownership, broad `/api` cutover, or Python retirement. |
| `/api/v1/characters`, `/api/v1/calendar`, `/api/v1/stickers`, `/api/v1/prompts`, `/api/v1/prompt-schemes`, `/api/v1/model-presets`, `/api/v1/settings/models` | Python | production | Python | Python | Python where background tasks are referenced indirectly; otherwise n/a | Python | Python | `backend/app/main.py:68-82`; `/api/v1/error-reports` create and `/api/v1/user-profiles` are now separate hybrid rows and do not migrate these remaining long-tail CRUD families. Characters have direct Rust sidecar GET list/detail route registration in `rust/crates/api-shell/src/public_api/characters.rs` and `rust/crates/api-shell/src/public_api/mod.rs` but no nginx exception, calendar has direct Rust sidecar month/anniversary route registration in `rust/crates/api-shell/src/public_api/calendar.rs` and `rust/crates/api-shell/src/public_api/mod.rs` but no nginx exception, stickers have direct Rust sidecar pack/sticker/search/match route registration in `rust/crates/api-shell/src/public_api/stickers.rs` and `rust/crates/api-shell/src/public_api/mod.rs` but no nginx exception, provider credentials have direct Rust sidecar GET list/detail route registration in `rust/crates/api-shell/src/public_api/providers.rs` and `rust/crates/api-shell/src/public_api/mod.rs`, and prompts/model/settings have direct Rust sidecar variable-catalog/template/scheme/model-preset/settings-model GET route registration in `rust/crates/api-shell/src/public_api/prompts.rs` and `rust/crates/api-shell/src/public_api/mod.rs` while render-preview prep remains unmounted, but there is no `/api/v1/characters`, `/api/v1/calendar`, `/api/v1/stickers`, `/api/v1/prompts`, `/api/v1/prompt-schemes`, `/api/v1/model-presets`, or `/api/v1/settings/models` nginx exception, no character write route registration, and no prompt/provider/model/settings write/preview Rust route registration; character CRUD writes, memory-write side effects, anniversary MemoryEvent production writes, festival calculation, MediaAsset production ownership, Vision auto-tag generation, prompt CRUD/preview, provider validation, model preset CRUD, and settings assignment writes remain Python-owned. |

## Phase 3 candidate domains only

These are the only domains that may be considered for first Rust
production-write ownership after all hard gates pass.

| Candidate domain | Scope boundary | Allowed in Phase 3 | Notes |
| --- | --- | --- | --- |
| chat message stream write path | the write-producing chat stream path, not the whole conversations router | yes | must keep SSE event contract exact |
| token usage ledger write path | ledger writes tied to migrated chat flow | yes | read API may remain Python initially |
| memory writeback producer / consumer primitives | post-chat writeback enqueue + execution primitives only | yes | rebuild and other memory admin flows stay Python |

## Current implemented candidate-write owner snapshot

This snapshot describes the **implemented narrow candidate-write slice** in the
current branch. It is a code/evidence snapshot, not a statement that the full
route has already been globally approved for production ownership transfer.

| Candidate domain | Traffic owner | DB write owner | Job emitter owner | Scheduler owner | Rollback target | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| chat message stream write path | Python conversations SSE route | Rust in `candidate_write` mode for assistant message start/finalize/content internals | n/a | n/a | Python | user-facing `/api/v1/conversations` traffic still lands on Python; only the write-producing internals delegate to Rust |
| token usage ledger write path | Python chat flow | Rust in `candidate_write` mode | n/a | n/a | Python | token ledger write is delegated through `/_internal/candidate-write/token-usage`; read API remains Python |
| memory writeback producer / consumer primitives | Python chat-triggered flow and Python writeback-status SSE | Rust in `candidate_write` mode for enqueue + dedicated dequeue/execute core | Rust for dedicated writeback queue emission; Python only for out-of-scope auto-fill/result-shaping follow-up when terminal statuses still need table-fill semantics | n/a | Python | Rust now closes terminal skipped/error statuses directly; table-fill application / auto-fill orchestration remain Python-owned outside current approved Phase 3 scope, while broader Phase C read/control-plane internalization still stays beneath Python public ingress |
| export artifact internal runtime primitive | hybrid exact-match gateway route for public `POST /api/v1/data/export` plus `GET /api/v1/data/export/{job_id}/download`; Python still owns broader `/api/v1/data` write traffic | Rust in `candidate_write` mode for export start + worker execution primitive | Rust for export job emission | rust | Python | gateway exact-match `POST /api/v1/data/export` and export download/file-serving can now land on Rust while archive discoverability, storage/artifact owner chain, and rollback target remain Python-owned until a later handoff. |
| backup artifact internal runtime primitive | hybrid exact-match gateway route for public `POST /api/v1/data/backup`; Rust now owns manual + cron backup producer entrypoints while Python still owns broader `/api/v1/data` write traffic | Rust in `candidate_write` mode for backup start + worker execution primitive | Rust for backup job emission | rust | Python | gateway exact-match `POST /api/v1/data/backup` can now land on Rust, cron now delegates to Rust backup start in `candidate_write`, and repo-local Rust archive/list parity exists through `write_storage_archive(...)`; live shipped-worker archive/storage/cleanup owner chain and rollback target remain Python-owned until a later handoff. |
| restore trigger internal runtime primitive | hybrid exact-match gateway route for public `POST /api/v1/data/restore`; Python still owns restore worker/runtime, import closeout, and broader storage-backed restore semantics | Rust in `candidate_write` mode for restore-start AsyncJob creation only | Rust for restore-start job emission to Python `restore_user_task` | python | Python | gateway exact-match `POST /api/v1/data/restore` can now land on Rust for trigger/job-emitter ingress only; `restore_user_task`, `restore_from_backup(...)`, `import_user_data(...)`, archive/import closeout, uploads extraction, and storage/artifact rollback remain Python-owned until a later handoff. |
## Explicitly excluded from Phase 3

| Domain | Reason |
| --- | --- |
| media/image pipeline | async jobs + storage semantics are wider than first cutover scope |
| backup/export/restore | storage/artifact ownership remains Python until storage ADR approval |
| admin | low-value, broad blast radius |
| long-tail CRUD | not part of first write-owner proof |
| full cron runtime | blocked on job semantics ADR and scheduler uniqueness proof |
| moments / diary cron domains | cron and auto-post semantics still Python-owned |
| memory rebuild beyond vectors-only runtime | `table_fill` / `all`, broad public route ownership, and broader approval scope remain wider than the landed vectors-only cutover |
| table-fill application / auto-fill orchestration | not part of post-chat memory-writeback producer / consumer primitives; remains Python-owned outside current Phase 3 allowed-domain scope |

## Owner chain rules for future edits

1. A domain row must not list both Python and Rust as production write owner.
2. If traffic owner becomes Rust for a domain, rollback target must remain
   explicit and operator-rehearsable.
3. If job emitter owner becomes Rust, proof of Python emitter shutdown must be
   linked before the cutover is approved.
4. If storage/artifact owner changes, the storage migration ADR must be linked
   in the evidence column.
