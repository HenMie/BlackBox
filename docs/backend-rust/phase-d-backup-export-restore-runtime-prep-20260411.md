# Phase D — Backup / export / restore runtime prep

Status: prep truth only (not an owner flip)
Date: 2026-04-11
Parent lane: task-5 / D2 backup-export-restore runtime prep

## Scope boundary

This note freezes the current repo-backed Phase D runtime-prep truth for the
backup/export/restore family only.

It is:

- runtime-prep truth only
- exact candidate ordering for the D2 lane
- a blocker-hardening note for what is still Python-owned

It is **not**:

- backup/export/restore runtime ownership handoff
- archive/storage ownership handoff
- public `/api/v1/data` cutover
- global backup storage/artifact owner flip
- Phase 5 decommission
- Python retirement

## Current repo-backed runtime topology

### 1. Export execution runtime is the first truthful D2 candidate

The current repo has one clear route-driven export runtime lane:

- `backend/app/routers/backup.py::trigger_export` creates `AsyncJob(job_type=EXPORT, status=PENDING)`
- that route then calls `export_user_task.kiq(str(user.id), str(job.id))`
- `backend/app/services/backup.py::export_user_task` owns:
  - `job.status = "running"`
  - archive creation under `export_file_path(...)`
  - `_write_archive(...)`
  - `cleanup_old_exports_if_enabled(...)`
  - terminal `completed` / `failed` AsyncJob closeout
- `backend/app/services/backup_catalog.py::public_job_result` and
  `public_job_error_message` keep the public result/error shaping Python-owned

This is the narrowest repo-backed runtime candidate because it is one
route-driven async lane with explicit AsyncJob/result payload semantics.

### 2. Restore execution runtime is the second truthful D2 candidate

The restore lane is also route-driven TaskIQ runtime, but it is more coupled:

- `backend/app/routers/backup.py::trigger_restore` creates `AsyncJob(job_type=RESTORE, status=PENDING)`
- that route calls `restore_user_task.kiq(str(user.id), body.filename)`
- `backend/app/services/backup.py::restore_user_task` owns the AsyncJob
  `running` / `completed` / `failed` closeout
- `backend/app/services/backup_restore.py::restore_from_backup` still owns:
  - `user.status = "restoring"` -> `user.status = "active"`
  - tar extraction and `_wipe_and_import(...)`
  - uploads extraction via `_extract_upload_files(...)`
  - post-restore vector rebuild enqueue via `enqueue_vector_rebuilds(...)`

Restore therefore remains a truthful second candidate only after export, because
the runtime path is still tied to user read-only state transitions, archive
materialization, and restore closeout semantics.

### 3. Import is request-scoped closeout, not a standalone TaskIQ runtime lane

`backend/app/routers/backup.py::trigger_import` creates an `AsyncJob`, but it
executes `import_user_data(...)` inline inside the request instead of delegating
to a TaskIQ worker.

The current repo therefore does **not** support describing import as a separate
Phase D job-runtime owner-flip candidate. It is a request-scoped closeout path
that still shares the same Python-owned restore/import semantics:

- `user.status = "restoring"` -> `user.status = "active"`
- tar extraction and `_wipe_and_import(...)`
- vector rebuild enqueue via `enqueue_vector_rebuilds(...)`
- final response/result shaping in Python

### 4. The only landed Rust slice here is the internal follow-up helper

The current narrow Rust landing slice for this family is still only:

- `backup_restore_vector_rebuild_followup`

Repo evidence:

- `backend/app/services/backup_restore.py::enqueue_vector_rebuilds(...)`
  delegates to `enqueue_candidate_backup_restore_vector_rebuilds(...)` only in
  `candidate_write` mode
- `backend/app/services/rust_candidate_write.py` keeps that helper on
  `/_internal/candidate-write/backup-restore/vector-rebuilds/enqueue`
- `rust/crates/api-shell/src/runtime_domain_ownership.rs` keeps
  `backup_restore_vector_rebuild_followup` as `internal_control_plane`

This slice is still beneath Python-owned export/restore runtime, archive I/O,
restore/import closeout, and storage/artifact rollback.

### 5. Backup creation runtime has producer transfer, not storage handoff

Inside the current repo:

- `backup_user_task` exists in `backend/app/services/backup.py`
- public `POST /api/v1/data/backup` can call
  `create_candidate_backup_start(...)` in `candidate_write` mode before the
  Python fallback creates a local `AsyncJob` and enqueues `backup_user_task.kiq(...)`
- `backup_cron_task()` can call `create_candidate_backup_start(...)` in
  `candidate_write` mode and skip Python `create_backup(...)` plus cleanup for
  that cron branch

That means backup creation has manual + cron producer transfer on the narrow
candidate path, but it is still below a global storage/artifact owner flip,
cleanup handoff, and Phase 5 completion claim.

## Candidate ordering inside the D2 lane

1. export execution runtime
   - single route-driven enqueue
   - explicit AsyncJob/result payload shaping
   - no restore/import user-status toggling
2. restore execution runtime
   - still route-driven TaskIQ execution
   - but coupled to archive extraction, user read-only state, and restore closeout
3. import closeout hardening only
   - request-scoped path, not a separate TaskIQ runtime lane
4. backup creation runtime
   - manual + cron producer transfer exists on the narrow candidate path
   - still not a global storage/artifact owner flip

## Current truthful stop line

If Phase D is reopened for this family today, the narrowest truthful repo-backed
statement is:

- the already-landed Rust slice remains only the internal
  `backup_restore_vector_rebuild_followup`
- export remains the first truthful D2 runtime candidate
- restore execution comes after export
- import remains request-scoped closeout
- the first D2 runtime owner transfer was export execution parity
- backup creation runtime now has manual + cron producer transfer but is not a
  global storage/artifact owner flip

## Non-claims

This prep note does **not** prove:

- backup/export/restore runtime ownership handoff
- archive/storage ownership handoff
- restore/import status closeout handoff
- public `/api/v1/data` cutover
- global backup storage/artifact owner flip
- storage/artifact rollback handoff
- Phase 5 decommission
- Python retirement
