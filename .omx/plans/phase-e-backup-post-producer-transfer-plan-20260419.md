# Phase E Backup Post-Producer-Transfer Plan (2026-04-19)

Status: execution-prep only; does **not** claim backup storage/artifact handoff complete
Source of truth: `.omx/plans/phase-e-storage-artifact-handoff-20260411.md`, `docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md`, `docs/backend-rust/route-owner-manifest-v0.md`, `docs/backend-rust/phase5-decommission-blockers-20260329.md`

## Goal

在 backup lane 上，接受“public/manual + cron producer transfer 已 landed”的当前 truth，不再倒退到旧口径；后续只聚焦 **archive/storage/discoverability ownership proof**。

## Current truth

- exact-match public `POST /api/v1/data/backup` ingress: Rust
- manual/public backup trigger producer: Rust; branch-level regression now proves the candidate-write branch skips local Python `AsyncJob` creation and `backup_user_task.kiq(...)` enqueue
- `backup_cron_task()` 在 `candidate_write` 模式下已委托到 Rust backup start；branch-level regression now proves it skips Python `create_backup(...)` and `cleanup_old_backups_if_enabled(...)` on that branch
- repo-local Rust-produced archive/list visibility parity now exists for a compatible archive under the normal backup root (`storage_mixed_artifact_probe` reuses Rust `write_storage_archive(...)`; Python `list_backups(...)` + `GET /api/v1/data/backups` can see the produced archive)
- branch-level non-Python-writer guards now exist for public/manual backup trigger and candidate-write cron producer; backup archive/list/discoverability owner: Python until final handoff acceptance
- backup cleanup owner: Python
- rollback target: Python
- truthful artifact-worker published baseline / rollback pair for
  `blackbox-rust-backup-worker` 已通过 `v0.2.12` / `v0.2.13` 闭合，且对应
  published-tag restart drill 已记录 image-tag rollback target
- isolated local repo-head Rust backup live proof 已记录
- isolated local repo-head backup rollback discoverability supplement 已记录
- published `v0.2.13` exact-match artifact-worker smoke / same-artifact rollback
  truth 已记录：`.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json`
  证明 published exact-match export/backup green，
  `.omx/artifacts/phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json`
  记录 same-artifact Python rollback discoverability，且 worker-down /
  rust-only exact-match candidate evidence 也已记录；restore 仍在该 rust-only
  drill 中返回 502
- published rust-only writer-attribution truth 已记录：
  `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260428-export-backup-writer-attribution/summary.json`
  证明 backup job `c6c83981-d287-4f81-a9f9-2467fbe7297a` 的 target date /
  filename / size 在 Rust trigger、job status、backup list 之间对齐，且
  Python API/worker 不在运行 snapshot 中
- 2026-04-29 acceptance-gap truth 已记录：
  `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260429-acceptance-gap/summary.json`
  明确 published rollback backup job `ffa2a505-060b-494a-8b37-a236a1b44f49`
  与 rust-only writer-attribution backup job
  `c6c83981-d287-4f81-a9f9-2467fbe7297a` 是分层证据，不能合并成
  cleanup-coupled handoff acceptance 或 final Python stop-writing proof
- 2026-04-29 backup stop-writing acceptance 已记录：
  `scripts/audit_backend_rust_phase_e_backup_stop_writing_acceptance.py`
  证明 backup stop-writing acceptance is now closed only for the published
  rust-only exact-match backup artifact (`c6c83981-d287-4f81-a9f9-2467fbe7297a`
  / `2026-04-27.tar.gz`, 747 bytes)，同时明确 backup cleanup-coupled handoff
  acceptance remains pending
- 2026-04-30 backup cleanup-coupled acceptance shape 已继续收窄但未闭合：
  `scripts/audit_backend_rust_phase_e_backup_cleanup_coupled_handoff_acceptance.py`
  记录 same accepted backup artifact is now Python-rollback discoverable via
  `.omx/artifacts/phase-e-backup-same-artifact-python-rollback-v0213-20260430/summary.json`，
  且 old cleanup disabled after backup owner transfer is now proved via
  `.omx/artifacts/phase-e-backup-cleanup-disabled-window-v0213-20260430/summary.json`；
  no duplicate deletion or orphaned metadata across the cleanup window is now
  proved，但 backup cleanup-coupled handoff acceptance remains blocked by
  external sign-off；external storage sign-off still pending unless actually
  received

## Non-claims

This plan is **not**:

- backup runtime migration complete
- backup artifact ownership handoff
- scheduler ownership transfer
- Phase E-wide Python stop-writing proof
- backup cleanup-coupled handoff acceptance
- rollback discoverability after a real handoff
- Phase 5 decommission
- Python retirement

## Still missing

1. Rust-produced backup archive visibility parity on the shipped path
2. Python no-longer-writes proof for backup archive/storage ownership beyond the
   narrowly accepted rust-only exact-match backup artifact
3. post-handoff rollback discoverability for Rust-produced backups
4. cleanup coupling proof after backup artifact owner transfer
5. external storage sign-off for the claimed backup transfer

## Execution slices

### B1. Freeze the producer-transfer boundary

Keep the current truth explicit:

- producer transfer landed
- branch-level non-Python-writer guards landed for public/manual candidate trigger and candidate-write cron producer
- storage/artifact owner not landed
- cleanup owner not landed
- rollback discoverability not landed

Do not reopen producer-transfer work unless a regression disproves the current truth.

### B2. Prove backup archive/list visibility parity

Repo-local target already landed:

- one Rust-produced backup archive under `storage/backups/<user_id>/<date>.tar.gz`
- Python `list_backups(...)` or equivalent shipped-path list/read semantics can see it
- evidence distinguishes producer transfer from archive/storage owner handoff

Remaining live/shipped-worker target:

- prove the live Rust backup worker path, not only the repo-local probe, the already-closed published pair, or the local rollback supplement, produced the archive
- prove Python stopped creating new backup archives after the owner flip
- record rollback discoverability after that real handoff

Likely touchpoints:

- `rust/crates/api-shell/src/candidate_write.rs`
- `backend/app/services/backup_catalog.py`
- `backend/app/services/backup.py`
- `backend/app/routers/backup.py`

### B3. Define stop-writing proof for backup artifacts

Closed only for the published rust-only exact-match backup artifact by
`scripts/audit_backend_rust_phase_e_backup_stop_writing_acceptance.py`.
The audit pairs published rust-only backup writer attribution with branch-level
manual and cron non-Python producer guards, while keeping cleanup coupling and
full handoff open.

Future broader claims still need evidence that once the claimed backup artifact
owner flip is active:

- new backup archives no longer originate from Python
- no undeclared dual-write path remains beyond the already-guarded public/manual trigger and cron producer branches
- cron and manual producer paths both stay under the same owner chain at completion-grade shipped scope, not only branch-level unit/API regressions

### B4. Define rollback/discoverability proof

Need a real rollback drill proving Python can still:

- discover Rust-produced backup archives
- list/read/restore against them correctly
- avoid duplicate deletion or orphaned metadata

## Verification targets

- focused backup contract tests
- `python3 scripts/audit_backend_rust_batch_a_backup_writer_feasibility.py --artifacts-dir <dir>`
- `python3 scripts/audit_backend_rust_phase_e_backup_stop_writing_acceptance.py --artifacts-dir <dir>`
- `python3 scripts/audit_backend_rust_phase_e_backup_cleanup_coupled_handoff_acceptance.py --artifacts-dir <dir>` (expected green for the missing-proof-shape audit while `phase_e_backup_cleanup_coupled_handoff_acceptance_ready` remains false)
- `python3 scripts/audit_backend_rust_backup_creation_cron_owner_truth.py --artifacts-dir <dir>`
- `python3 scripts/audit_backend_rust_storage_artifact_blocker_truth.py --artifacts-dir <dir>`
- `git diff --check`

## Exit conditions for this subplan

This subplan is only truly complete when all are true:

1. one Rust-produced backup archive is evidenced on the shipped path
2. rollback discoverability after a real handoff is recorded
3. cleanup coupling does not contradict the claimed transfer
4. external storage verdict does not leave the backup transfer pending

Until then, this file remains execution prep only.
