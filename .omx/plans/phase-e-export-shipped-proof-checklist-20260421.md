<!-- markdownlint-disable MD013 -->

# Phase E Export Shipped Proof Checklist (2026-04-21)

Status: planning artifact only; does **not** claim export handoff complete
Parent plan: `.omx/plans/phase-e-export-shipped-writer-gap-plan-20260419.md`

## Fresh repo-backed baseline

Verified on 2026-04-21:

- Rust exact-match public ingress exists for:
  - `POST /api/v1/data/export`
  - `GET /api/v1/data/export/{job_id}/download`
- Rust internal export runtime start exists
- repo-local compatibility-only export archive/list/download parity exists
- artifact-worker published baseline / rollback pair for
  `blackbox-rust-export-worker` is now closed via `v0.2.12` / `v0.2.13`
- a published-tag restart drill now records image-tag rollback proof on that
  released pair
- published `v0.2.13` exact-match artifact-worker smoke audit now records the
  stronger shipped-path baseline on the running published drill
- published same-artifact rollback discoverability and worker-down / rust-only
  exact-match candidate evidence are now also recorded for that same Batch A
  lane
- published rust-only writer-attribution now records export job
  `dec6b422-735a-4eb3-9287-f7130923f9e9` with matching filename and byte count
  across trigger/status/history/download while Python API/worker are absent
- the 2026-04-29 acceptance-gap audit keeps rollback job
  `9c21314f-9ada-4b8b-b0f9-fb867118ea04` distinct from rust-only writer
  attribution job `dec6b422-735a-4eb3-9287-f7130923f9e9`, so this remains
  baseline evidence rather than final Python stop-writing acceptance
- `scripts/audit_backend_rust_phase_e_export_stop_writing_acceptance.py` now
  closes the next narrow acceptance step: export stop-writing acceptance is now
  closed only for the published rust-only exact-match export artifact, not for
  backup cleanup coupling, rollback handoff acceptance, external sign-off, or
  full Phase E
- export-first feasibility audit passes as a **blocked candidate** rather than a
  completed handoff
- the shipped-router trigger tests now also prove a narrower non-Python-writer
  boundary: candidate-write trigger skips local AsyncJob creation and does not
  enqueue Python `export_user_task`

## Current shipped-path Python owner chain to replace

The remaining shipped-path Python export writer chain is still:

1. `backend/app/routers/backup.py::trigger_export`
2. `backend/app/services/backup.py::export_user_task`
3. `backend/app/services/backup_catalog.py::_export_user_data`
4. `backend/app/services/backup_catalog.py::_write_archive`
5. `backend/app/services/backup_catalog.py::export_file_path`

This is the exact chain the next real export proof must either replace or prove
is no longer the active artifact-writing path.

## Already-landed Rust surfaces

- `rust/crates/api-shell/src/public_api/mod.rs`
- `rust/crates/api-shell/src/public_api/backup.rs::trigger_export`
- `rust/crates/api-shell/src/public_api/backup.rs::download_export`
- `rust/crates/api-shell/src/app.rs`
- `rust/crates/runtime-kernel/src/candidate_write.rs`
- `rust/crates/api-shell/src/async_job_export_history_lookup.rs`
- `rust/crates/api-shell/src/async_job_export_history.rs`
- `rust/crates/api-shell/src/async_job_backup_job_status_lookup.rs`

## Exact proof items still missing

### P1. Shipped-path Rust artifact creation proof

Need one evidence bundle showing:

- request entered via the shipped Rust exact-match export trigger
- Rust runtime produced the archive under the normal export root
- related async job reached the expected terminal state

### P2. Python stop-writing proof

Closed only for the published rust-only exact-match export artifact by
`scripts/audit_backend_rust_phase_e_export_stop_writing_acceptance.py`.
That audit accepts the export stop-writing boundary because:

- the published `v0.2.13` rust-only exact-match runtime snapshot has
  `blackbox-gateway`, `blackbox-rust-api`, and `blackbox-rust-export-worker`
  healthy while `blackbox-api` and `blackbox-worker` are absent
- export job `dec6b422-735a-4eb3-9287-f7130923f9e9` is observed through
  trigger, job status, export history, and download as
  `dec6b422-735a-4eb3-9287-f7130923f9e9.tar.gz` / 747 bytes
- the Python router candidate-write test proves the shipped trigger branch does
  not create a local Python `AsyncJob` or enqueue `export_user_task`

This is still narrower than full handoff. Future broader claims still need
evidence that after the claimed owner flip:

- Python `export_user_task` is no longer the artifact-writing lane
- no undeclared dual-write path remains on the shipped path

Already closed as a narrower precursor only:

- candidate-write public trigger skips local AsyncJob creation
- candidate-write public trigger does not enqueue Python `export_user_task`

Still missing for full Phase E:

- backup Python stop-writing proof
- backup cleanup-coupled handoff acceptance
- external storage sign-off remains pending
- restore/upload/media and cleanup-owner proof

### P3. Post-handoff rollback discoverability proof

Need evidence that after a real handoff and rollback:

- Python export history can still see the Rust-produced artifact
- Python job status still reports correct `download_ready`
- Python download path can still serve the artifact

The existing local repo-head rollback supplement is useful baseline evidence, but
it does **not** satisfy this item by itself.
The published same-artifact rollback bundle is also useful baseline evidence,
but it still does **not** by itself close Python stop-writing proof or
completion-grade handoff acceptance.
The 2026-04-29 acceptance-gap audit now makes that separation executable by
recording rollback discoverability and rust-only writer attribution as distinct
job-id layers instead of letting them collapse into a final handoff claim.

### P4. External storage verdict

Need explicit sign-off or blocking verdict; without it, export handoff remains
non-final even if repo-side proof exists.

## Suggested execution order

1. Add the minimum shipped-path proof harness for one Rust-produced export artifact.
2. Add a paired assertion/evidence point proving Python did not write that artifact.
3. Add completion-grade rollback/discoverability proof against that same artifact.
4. Keep the already-closed published pair as rollback baseline only; do not
   re-open that lane unless the release truth regresses.
5. Only then update blocker/readme/verification truth.

Current status after the 2026-04-29 stop-writing audit:

1. the export stop-writing acceptance item is closed only for the published
   rust-only exact-match export artifact
2. completion-grade rollback/discoverability handoff acceptance and external
   storage sign-off remain pending
3. full Phase E storage/artifact handoff remains blocked

Current proof-shape audit after the 2026-04-30 rollback handoff guard:

`scripts/audit_backend_rust_phase_e_export_rollback_handoff_acceptance.py`
records that the same accepted export artifact is now Python-rollback
discoverable via `.omx/artifacts/phase-e-export-same-artifact-python-rollback-v0213-20260430/summary.json`.
export rollback/discoverability handoff acceptance remains blocked by external
sign-off and route-owner manifest flip: external storage sign-off for export
transfer remains pending until a real verdict is recorded, and the route-owner
manifest updates only after those gates align.

## Fresh verification commands

- `python3 scripts/audit_backend_rust_phase_e_export_stop_writing_acceptance.py --artifacts-dir .omx/artifacts/phase-e-export-stop-writing-acceptance-audit`
- `python3 scripts/audit_backend_rust_phase_e_export_rollback_handoff_acceptance.py --artifacts-dir .omx/artifacts/phase-e-export-rollback-handoff-acceptance-audit`
- `python3 scripts/audit_backend_rust_batch_a_export_first_live_writer_feasibility.py --artifacts-dir .omx/artifacts/batch-a-export-first-live-writer-feasibility-live-20260421`
- `cd backend && .venv/bin/pytest tests/docs/test_audit_backend_rust_batch_a_export_first_live_writer_feasibility.py -q`
- `rg -n "trigger_export|export_user_task|_export_user_data|_write_archive|export_file_path|download_export|load_export_history|load_backup_job_status" backend rust`
- `git diff --check`

## Stop-line reminder

Until P1-P4 all exist, keep saying:

- export is the **first truthful live owner-flip candidate**
- the published artifact-worker baseline / rollback pair and the export-only
  stop-writing acceptance are already closed for the published rust-only
  exact-match artifact, but are still insufficient without completion-grade
  rollback proof and external sign-off
- not yet a shipped storage/artifact handoff
- not yet Phase E-wide Python stop-writing proof
- not yet rollback discoverability after a real handoff
- not yet external sign-off
