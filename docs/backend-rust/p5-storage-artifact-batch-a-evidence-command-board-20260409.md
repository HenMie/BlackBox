# P5 Batch A evidence command board — exports + backups — 2026-04-09

## Purpose

Convert the Batch A execution appendix into a command-level evidence board for:

- exports
- backups

This board defines what command families and artifact captures must exist before
Batch A can move from planning truth to live evidence collection.

It does **not** claim Rust write ownership, Python stop-writing proof,
rollback discoverability after real handoff, storage/artifact ownership
transfer, Phase 5 decommission, or Python retirement.

## Batch A scope

Included:

- export write evidence
- backup archive write evidence
- export/backups Python stop-writing evidence
- export/backups rollback discoverability evidence

Excluded:

- download/file-serving handoff
- restore ownership handoff
- uploads/media ownership handoff
- cleanup authority handoff
- broad public `/api` cutover

## Evidence directory convention

Batch A evidence should live under a dedicated directory such as:

- `.omx/artifacts/p5-batch-a-exports-backups-<timestamp>/`

Recommended subpaths:

- `exports/`
- `backups/`
- `rollback/`
- `summary.json`

## Command board

### 0. Published baseline / rollback target proof — export/backups

Required command categories:

1. verify whether a truthful published baseline/rollback pair exists for `blackbox-rust-export-worker`
2. verify whether a truthful published baseline/rollback pair exists for `blackbox-rust-backup-worker`
3. capture manifest-backed rollback target status for each
4. record the current published artifact-worker baseline/rollback pair (`v0.2.12` / `v0.2.13`) plus the matching published-tag restart-drill artifact so shipped-path write proof is separated from release-pair proof

Not enough:

- auth-lane published pair for `blackbox-api`, `blackbox-rust-api`, and `blackbox-gateway` only
- repo-head local live proof without released artifact-worker rollback target

### 1. Rust write proof — exports

Required command categories:

1. trigger a Rust-side export artifact creation path
2. capture produced artifact path under `storage/exports/<user_id>/...`
3. capture producer identity / codepath
4. capture post-write list visibility

Minimum artifact outputs:

- export artifact path
- timestamp
- owner/producer identity
- list/read evidence

Not enough:

- compatibility-shaped archive generation only
- route-family GET success only
- repo-side public trigger/download contract presence only
- docs-only owner update

### 2. Rust write proof — backups

Required command categories:

1. trigger a Rust-side backup archive creation path
2. capture produced artifact path under `storage/backups/<user_id>/...`
3. capture producer identity / codepath
4. capture post-write list visibility

Minimum artifact outputs:

- backup archive path
- timestamp
- owner/producer identity
- list/read evidence

Not enough:

- archive layout compatibility only
- public-read route success only
- target-owner wording only

### 3. Python stop-writing proof

Required command categories:

1. capture pre-switch Python producer state for exports/backups
2. perform selected owner flip for Batch A class only
3. capture post-switch artifact creation evidence
4. show no new selected-class artifacts originate from Python

Minimum artifact outputs:

- before/after producer comparison
- selected class owner-chain statement
- evidence that Python did not emit the new artifact

Not enough:

- config presence only
- route-owner doc edits without runtime evidence
- "intended Rust owner" wording only

### 4. Rollback target proof

Required command categories:

1. capture explicit Python rollback target for exports/backups
2. record exact rollback command / operator step
3. record rollback target list/read behavior after rollback

Minimum artifact outputs:

- rollback command or operator-ready step list
- target endpoint / helper / codepath identity
- rollback read/list evidence

Not enough:

- vague rollback narrative
- gateway-only rollback statement without artifact discoverability proof

### 5. Rollback discoverability proof after real handoff

Required command categories:

1. capture artifact metadata before owner flip
2. capture artifact metadata after Rust write
3. perform rollback to Python target
4. verify Python can still discover/list/read the Rust-produced export/backups
5. verify no duplicate deletion or visibility orphaning occurred

Minimum artifact outputs:

- pre-switch metadata capture
- post-Rust-write metadata capture
- post-rollback metadata capture
- list/read success evidence
- duplicate/orphan checks

Not enough:

- same-stack operational context only
- mixed old/new compatibility drill only
- narrow public-read rollback drill alone

## Acceptance checklist

Batch A evidence collection is only candidate-ready when all checks below are
true for both exports and backups:

- [ ] Rust write proof exists
- [ ] export/backup shipped-path claim is backed by a truthful artifact-worker published baseline/rollback pair
- [ ] Python stop-writing proof exists
- [ ] rollback target is explicit and operator-runnable
- [ ] rollback discoverability proof exists after real handoff
- [ ] local repo-head export/backup rollback discoverability, if present, is not overclaimed as completion-grade published/shipped proof
- [ ] evidence is stored under a dedicated Batch A artifact directory
- [ ] external storage sign-off does not remain pending for the claimed transfer

## Current blocker mapping

At the time this board is written:

- `new_owner_writes_every_artifact_class` = missing
- `artifact_worker_published_baseline_rollback_target` = closed for export/backup shipped-path claims via `v0.2.12` / `v0.2.13` published releases plus the published-tag restart drill
- `old_owner_stops_creating_new_artifacts` = missing
- `rollback_discoverability_after_real_handoff` = missing
- local repo-head export/backup rollback discoverability evidence is present but does not satisfy the completion-grade gate by itself
- `external_storage_signoff_verdict` = missing

And cleanup-specific gates still remain outside Batch A closeout:

- `old_cleanup_path_disabled`

## Recommended next implementation slice

The next slice after this board should be:

1. pick one exact export evidence path
2. pick one exact backup evidence path
3. define the first real Rust write command for each
4. define the paired Python stop-writing capture
5. define the rollback discoverability capture sequence

## Non-claims

This board is:

- **not** Rust write proof itself
- **not** Python stop-writing proof itself
- **not** rollback discoverability proof itself
- **not** completion-grade published/shipped rollback proof itself
- **not** storage/artifact ownership handoff
- **not** Phase 5 decommission
- **not** Python retirement
