# P5 storage / artifact inventory board — 2026-04-09

## Purpose

Translate the Phase E implementation plan into a per-artifact execution board.
This board exists to show, for each artifact class:

- current owner
- target owner
- rollback target
- required evidence
- current blocker state

It does **not** claim storage / artifact ownership handoff, cleanup-handoff
completion, Phase 5 decommission, or Python retirement.

## Canonical blocker mapping

The current Phase E blocker set remains:

1. `new_owner_writes_every_artifact_class`
2. `old_owner_stops_creating_new_artifacts`
3. `old_cleanup_path_disabled`
4. `rollback_discoverability_after_real_handoff`
5. `external_storage_signoff_verdict`

## Per-artifact board

| Artifact class | Current owner | Target owner | Rollback target | Required evidence before handoff claim | Current blocker state |
| --- | --- | --- | --- | --- | --- |
| Exports (`storage/exports/<user_id>/`, export jobs, public-read listing) | Rust for exact-match public `POST /api/v1/data/export` + `GET /api/v1/data/export/{job_id}/download` ingress; Python for archive write / cleanup / discoverability; narrow public-read GET remains hybrid gateway→Rust with Python rollback target | Rust write + read owner after Phase E execution | Python backup/export router + Python storage helpers | Rust-produced export artifact evidence; truthful artifact-worker published baseline/rollback target for `blackbox-rust-export-worker`; Python stop-writing proof; export discoverability after rollback; external storage verdict | blocked by 4 remaining blocker primitives after the published pair closure; truthful artifact-worker published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-export-worker` |
| Backups (`storage/backups/<user_id>/`, archive creation/listing) | Rust for exact-match public `POST /api/v1/data/backup` ingress and public/manual + cron producers; Python for archive/list/discoverability and cleanup | Rust | Python backup router + Python archive helpers | Rust-produced backup archive evidence; truthful artifact-worker published baseline/rollback target for `blackbox-rust-backup-worker`; Python stop-writing proof; backup archive readability after rollback; external storage verdict | blocked by 4 remaining blocker primitives after the published pair closure; truthful artifact-worker published baseline/rollback pair `v0.2.12` / `v0.2.13` now exists for `blackbox-rust-backup-worker` |
| Restores (stage-and-swap, upload extraction, restore side effects) | Python | Rust | Python restore path | Rust restore execution evidence; Python stop-writing proof for restore side effects; restore readability/discoverability after rollback; external storage verdict | blocked by all 5 blocker primitives |
| Uploads / media (`storage/uploads/<user_id>/...`, media path semantics) | Python | Rust | Python media/upload path owner | Rust-produced upload/media evidence; Python stop-writing proof; upload path parity and rollback discoverability; external storage verdict | blocked by all 5 blocker primitives |
| Cleanup authority (`cleanup_old_backups_if_enabled`, `cleanup_old_exports_if_enabled`, old cleaner path) | Python | Rust only after all prior classes have real owner transfer evidence | Python cleanup path as current rollback target | Rust cleanup execution evidence; old cleaner disablement proof; post-handoff rollback discoverability; external storage verdict | blocked by all 5 blocker primitives, and must stay last |

## Grounding references by artifact class

### Exports
- `backend/app/services/backup_catalog.py`
- `backend/app/routers/backup.py`
- `docs/backend-rust/route-owner-manifest-v0.md`
- `docs/backend-rust/public-backup-read-gateway-verification.md`
- `docs/backend-rust/backup-public-read-live-rollback-drill-20260406.md`

### Backups
- `backend/app/services/backup_catalog.py`
- `backend/app/services/backup.py`
- `backend/app/routers/backup.py`
- `docs/backend-rust/storage-migration-adr-template.md`

### Restores
- `backend/app/services/backup_restore.py`
- `backend/app/routers/backup.py`
- `docs/backend-rust/storage-migration-adr-template.md`

### Uploads / media
- `backend/app/services/media.py`
- `backend/app/routers/media.py`
- `docs/backend-rust/storage-migration-adr-template.md`

### Cleanup authority
- `backend/app/services/backup.py`
- `backend/app/services/backup_catalog.py`
- `docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md`
- `docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md`

## Recommended execution order

### Batch A — exports + backups

Reason:
- lower coupling than cleanup authority
- strongest starting point for discoverability / archive evidence
- already have narrow public-read hybrid context that can support evidence prep

### Batch B — restores + uploads/media

Reason:
- more sensitive to path parity, visibility, and file lifecycle semantics
- should follow after archive/export ownership evidence becomes clearer

### Batch C — cleanup authority

Reason:
- must remain last
- cannot move before old-cleaner disablement proof
- cannot move before real rollback discoverability after handoff

## Evidence checklist by class

For any single class to move from "blocked" to "candidate ready", the board requires:

1. Rust write proof exists
2. Python stop-writing proof exists
3. rollback target remains explicit
4. rollback discoverability evidence exists for that class
5. external storage verdict does not contradict the handoff

For cleanup authority specifically, add:

6. old cleaner disablement proof exists
7. cleanup owner chain is single-owner

## Immediate next slice

The next executable slice should be:

1. freeze a detailed exports + backups appendix — completed in `docs/backend-rust/p5-storage-artifact-batch-a-exports-backups-20260409.md`
2. name exact evidence commands / artifact paths for that pair — completed in `docs/backend-rust/p5-storage-artifact-batch-a-evidence-command-board-20260409.md`
3. record what counts as Rust write proof vs Python stop-writing proof — completed in the Batch A appendix and command board
4. keep cleanup authority out of the first live owner flip attempt — still required
5. after that prep, keep exports as the first truthful Batch A live owner-flip candidate and backups second until a real Rust write proof exists

## Non-claims

This board is:

- **not** storage / artifact ownership handoff
- **not** cleanup-handoff completion
- **not** broad public `/api` cutover
- **not** Phase 5 decommission
- **not** Python retirement
