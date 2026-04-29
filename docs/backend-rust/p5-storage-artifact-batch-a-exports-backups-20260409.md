# P5 Batch A execution appendix — exports + backups — 2026-04-09

## Purpose

Turn the Phase E inventory board into the first batch-level execution appendix.
This appendix covers only:

- exports
- backups

It exists to freeze what counts as:

- current owner truth
- target Rust owner scope
- rollback target
- acceptable Rust write proof
- acceptable Python stop-writing proof
- acceptable rollback discoverability proof

It does **not** claim that exports or backups are already handed off.

## Batch boundary

Included:

- export artifact write / list visibility
- backup archive write / list visibility
- narrow public-read GET rollback context for `/api/v1/data/backups`,
  `/api/v1/data/exports`, and `/api/v1/data/jobs/{job_id}`

Excluded:

- `GET /api/v1/data/export/{job_id}/download` file-serving handoff
- restore execution ownership handoff
- uploads/media ownership handoff
- cleanup authority handoff
- broad public `/api` cutover

## Current owner truth

### Exports

Current repo truth:

- exact-match public `POST /api/v1/data/export` ingress: Rust
- exact-match public `GET /api/v1/data/export/{job_id}/download` ingress: Rust
- archive write/discoverability owner: Python
- cleanup owner: Python
- narrow public-read GET route family (`/api/v1/data/exports`, `/api/v1/data/jobs/{job_id}`): hybrid gateway default → Rust
- repo-side public Rust trigger + download contract exists for `POST /api/v1/data/export` and `GET /api/v1/data/export/{job_id}/download`, and shipped exact-match trigger + download ownership is now Rust while storage/artifact ownership still remains Python
- rollback target: Python backup/export router + Python storage helpers
- truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` now extends to `blackbox-rust-export-worker`: `.omx/artifacts/ralph-artifact-worker-published-release-v0212-v0213-20260423/summary.json` records release tags, workflow success, and per-unit Docker manifests, and `.omx/artifacts/ralph-artifact-worker-published-tag-restart-drill-v0212-v0213-amd64-prepulled-20260423/summary.json` records the corresponding image-tag restart drill

Grounding:

- `docs/backend-rust/route-owner-manifest-v0.md`
- `backend/app/routers/backup.py`
- `backend/app/services/backup.py`
- `backend/app/services/backup_catalog.py`

### Backups

Current repo truth:

- exact-match public `POST /api/v1/data/backup` ingress: Rust
- public/manual + cron producer entrypoints on the active shipped path: Rust
- archive/list/discoverability owner: Python
- cleanup owner: Python
- rollback target: Python backup router + Python archive helpers
- truthful published baseline/rollback pair `v0.2.12` / `v0.2.13` now extends to `blackbox-rust-backup-worker`: `.omx/artifacts/ralph-artifact-worker-published-release-v0212-v0213-20260423/summary.json` records release tags, workflow success, and per-unit Docker manifests, and `.omx/artifacts/ralph-artifact-worker-published-tag-restart-drill-v0212-v0213-amd64-prepulled-20260423/summary.json` records the corresponding image-tag restart drill

Grounding:

- `docs/backend-rust/route-owner-manifest-v0.md`
- `docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md`
- `backend/app/routers/backup.py`
- `backend/app/services/backup.py`
- `backend/app/services/backup_catalog.py`
- `docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md`

## Existing evidence we can reuse

### Evidence already available

1. mixed old/new compatibility drill
   - proves Python can discover and consume Rust-compatible archive shapes
   - does **not** prove Rust is the live write owner

2. narrow backup public-read live rollback drill
   - proves route-family-specific Rust → Python rollback / restore for
     `GET /api/v1/data/backups`, `GET /api/v1/data/exports`, and
     `GET /api/v1/data/jobs/{job_id}`
   - does **not** prove export/backup write handoff

3. route-owner manifest hybrid row for backup public-read GET family
   - proves narrow public-read ingress is already hybrid-scoped
   - does **not** move write, cleanup, or download/file-serving ownership

4. export-first repo-side feasibility audit
   - proves the repo now has public Rust trigger/download surfaces plus repo-side export runtime/helper proof
   - does **not** prove Python stop-writing proof, full storage/artifact handoff, or rollback discoverability after a real handoff

5. backup repo-local Rust archive/list parity regression
   - proves `storage_mixed_artifact_probe` reuses Rust `write_storage_archive(...)`
     to produce a compatible backup archive under the normal shipped backup root
   - proves Python `list_backups(...)` and `GET /api/v1/data/backups` can surface
     that compatible archive shape
   - does **not** prove Rust is the live shipped-worker write owner
   - does **not** prove Python stop-writing proof, full storage/artifact handoff,
     or rollback discoverability after a real handoff

6. local repo-head export rollback discoverability proof
   - `.omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json`
     records 200 responses for Rust-produced export job/list/download after
     switching the gateway to the Python rollback target and again after
     restoring the baseline
   - proves local repo-head rollback discoverability for export only
   - does **not** prove published/shipped release-path artifact-worker proof,
     Python stop-writing proof, full storage/artifact handoff, or external
     sign-off

7. local repo-head backup rollback discoverability proof
   - `.omx/artifacts/phase-e-local-rollback-discoverability-backup-20260422/summary-live.json`
     records 200 responses for Rust-produced backup job/list/restore trigger
     after switching the gateway to the Python rollback target, plus restored
     job/list visibility after returning to baseline
   - proves local repo-head rollback discoverability for backup only
   - does **not** prove published/shipped release-path artifact-worker proof,
     Python stop-writing proof, full storage/artifact handoff, cleanup-coupling,
     or external sign-off

## Required proof mapping

| Requirement | Exports | Backups | What is not enough |
| --- | --- | --- | --- |
| Rust write proof | real Rust-produced export artifact under normal export root with repo-visible evidence; shipped-path claims also require a truthful published baseline/rollback pair for `blackbox-rust-export-worker` | repo-local Rust-produced backup archive/list parity is present; final proof still requires live shipped-worker backup archive evidence under normal backup root plus a truthful published baseline/rollback pair for `blackbox-rust-backup-worker` | gateway read-only probes only; repo-side trigger/download contract presence only; repo-local probe alone without shipped-worker handoff proof; published pair / restart drill alone without shipped-path Rust write proof, Python stop-writing proof, or real-handoff rollback discoverability |
| Python stop-writing proof | proof Python no longer creates new export artifacts for the selected class | proof Python no longer creates new backup archives for the selected class | docs intent, TODO notes, or target-owner wording only |
| rollback target explicit | Python rollback target still documented and runnable | Python rollback target still documented and runnable | vague "can roll back later" wording |
| rollback discoverability proof | local repo-head proof now shows Python rollback target can still list/read/download one Rust-produced export; completion-grade proof still needs published/shipped baseline coverage and stop-writing/sign-off context | local repo-head proof now shows Python rollback target can still list/read/restore-trigger one Rust-produced backup; completion-grade proof still needs published/shipped baseline coverage, stop-writing, cleanup-coupling, and sign-off context | same-stack operational context only; public-read rollback drill alone; local repo-head proof presented as published/shipped completion proof |
| external sign-off | storage-facing verdict accepts export owner transfer | storage-facing verdict accepts backup owner transfer | approval-ready only / approver pending |

## Candidate evidence commands

These are the command categories Batch A must eventually satisfy.
They are execution targets, not completion claims.

### Rust write proof candidates

- focused Rust-side artifact production command for exports
- focused Rust-side artifact production command for backups
- artifact capture under a dedicated Batch A evidence directory

### Python stop-writing proof candidates

- compare pre/post switch artifact production source
- runtime or job trace showing selected class no longer originates from Python
- exact owner-chain update in manifest / verification docs after proof exists

### Rollback discoverability proof candidates

- Python rollback list/read probe against Batch A Rust-produced exports/backups
- artifact metadata capture before switch, after switch, after rollback
- explicit proof that no duplicate deletion or visibility orphaning occurred

## Artifact expectations

### Export evidence bundle should capture

- produced export path under `storage/exports/<user_id>/<job_id>.tar.gz`
- producer identity / codepath
- list visibility before and after owner flip
- rollback read/list behavior

### Backup evidence bundle should capture

- produced backup path under `storage/backups/<user_id>/<date>.tar.gz`
- producer identity / codepath
- list visibility before and after owner flip
- rollback archive discoverability

## Stop-lines for Batch A

Batch A must still stop if any of these are true:

- Rust proof remains repo-local probe parity only and does not include live shipped-worker production artifacts
- artifact-worker published baseline/rollback pair `v0.2.12` / `v0.2.13` is now closed for `blackbox-rust-export-worker` / `blackbox-rust-backup-worker`, but live shipped-worker Rust write proof remains required
- Python still creates new export/backup artifacts after the supposed handoff
- rollback proof is presented as completion-grade published/shipped handoff proof when it is only local repo-head artifact discoverability
- external storage verdict is still pending
- cleanup authority would need to move early to make Batch A look complete

## Completion definition for Batch A

Batch A is candidate-ready only when:

1. exports have real Rust write proof
2. backups have real Rust write proof
3. Python stop-writing proof exists for both classes
4. Python rollback can still discover both classes at completion-grade published/shipped scope, not only local repo-head scope
5. external storage verdict does not leave the transfer pending

Until then, Batch A remains planning + evidence-prep truth only.

## Non-claims

This appendix is:

- **not** export ownership handoff
- **not** backup ownership handoff
- **not** full storage/artifact handoff
- **not** cleanup authority handoff
- **not** Phase 5 decommission
- **not** Python retirement
