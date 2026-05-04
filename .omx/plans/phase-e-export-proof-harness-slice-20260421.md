<!-- markdownlint-disable MD013 -->

# Phase E Export Proof Harness Slice (2026-04-21)

Status: execution-prep only; does **not** claim shipped export handoff complete
Parents:

- `.omx/plans/phase-e-export-shipped-writer-gap-plan-20260419.md`
- `.omx/plans/phase-e-export-shipped-proof-checklist-20260421.md`

## Fresh verified baseline

Re-verified on 2026-04-21:

- Python API tests covering current export shipped-path parity passed:
  - `test_trigger_export`
  - `test_get_export_history_reads_rust_compatible_archive_from_normal_export_root`
  - `test_download_export_reads_rust_compatible_archive_from_normal_export_root`
  - `test_download_export_not_ready_returns_parameterized_400`
  - `test_download_export_missing_job_returns_async_job_not_found`
- Rust public API tests covering current public export contract passed:
  - `public_export_trigger_handler_materializes_public_contract`
  - `public_export_download_handler_serves_export_archive`
  - `public_export_download_handler_maps_missing_file_to_contract`
  - `public_export_download_handler_maps_not_ready_status_to_contract`
  - `public_export_history_handler_materializes_sanitized_public_shape`

This proves the current repo already has:

1. Rust exact-match export trigger/download public contract
2. repo-local compatibility-only archive/list/download parity
3. Python rollback-side history/download semantics for compatible archives under the normal export root
4. a narrower shipped-router non-Python-writer boundary on the public trigger path: when `rust_candidate_write_enabled()` is true, `backend/tests/api/test_backup_router.py::test_trigger_export_candidate_write_path_skips_python_async_job_creation_and_writer_enqueue` now proves the Python router does not create a local `AsyncJob` row and does not enqueue Python `export_user_task`
5. isolated local repo-head Rust export live proof at
   `.omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/summary.json`
6. isolated local repo-head rollback discoverability supplement at
   `.omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/summary-live.json`
7. published exact-match artifact-worker smoke audit at
   `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json`
8. published same-artifact rollback discoverability at
   `.omx/artifacts/phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json`
9. worker-down / rust-only exact-match candidate evidence for the same Batch A
   path, while the historical restore probe returned 502 outside the export lane before the current repo-head restore exact-match ingress/job-emitter cutover
10. published rust-only export/backup same-artifact writer-attribution audit at
    `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260428-export-backup-writer-attribution/summary.json`, which proves one export job id / filename / download byte count and one backup job id / target date / filename / size remain aligned across Rust trigger, job status, public read surfaces, and download/list checks while `blackbox-api` and `blackbox-worker` are absent from the running snapshot
11. published acceptance-gap audit at
    `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260429-acceptance-gap/summary.json`, which keeps rollback discoverability job ids (`9c21314f-9ada-4b8b-b0f9-fb867118ea04`, `ffa2a505-060b-494a-8b37-a236a1b44f49`) separate from rust-only writer-attribution job ids (`dec6b422-735a-4eb3-9287-f7130923f9e9`, `c6c83981-d287-4f81-a9f9-2467fbe7297a`) and records final stop-writing acceptance, cleanup-coupled handoff acceptance, external sign-off, restore/upload/media handoff, cleanup proof, and Phase E completion as still missing
12. export-only stop-writing acceptance audit at
    `.omx/artifacts/phase-e-export-stop-writing-acceptance-audit/summary.json`,
    produced by
    `scripts/audit_backend_rust_phase_e_export_stop_writing_acceptance.py`;
    export stop-writing acceptance is now closed only for the published
    rust-only exact-match export artifact while backup cleanup-coupled handoff
    acceptance, rollback handoff acceptance, external sign-off, and full Phase E
    remain open

The repo-head evidence bundle already preserves four artifact-level anchors for
that local rehearsal:

- `.omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/12-gateway-nginx-route-grep.txt` shows exact-match `/api/v1/data/export` and `/api/v1/data/export/{job_id}/download` proxying to `blackbox-rust-api`
- `.omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/db/rust_success_job_after_schema_fix.txt` shows the same export job id closed as `completed` with filename / size metadata
- `.omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/28-container-images-health-mounts-final.txt` shows local `blackbox-rust-api` and `blackbox-rust-export-worker` sharing the storage mount where the archive landed
- `.omx/artifacts/phase-e-local-rollback-discoverability-export-20260422/21-rollback-gateway-env.txt` plus `31-restored-gateway-env.txt` show the rollback drill only switched the gateway read lane between Rust and Python

Those anchors are stronger than compatibility-only file-drop parity, and the
new router-level boundary now also proves the public trigger branch skips local
Python AsyncJob creation plus Python `export_user_task` enqueue when
candidate-write is enabled. But they still do **not** prove that Python
`export_user_task` was no longer available as a writer for the same tested
artifact on a claimed shipped handoff. The current rollback supplement also
uses a separate artifact/job from the local live proof job, so it cannot be
repackaged as same-artifact completion proof.
The newer published exact-match bundle materially strengthens the shipped-path
baseline and rollback side, and the new router-level boundary proves the Python
public trigger path skips local AsyncJob creation plus `export_user_task`
enqueue. The 2026-04-28 audit now also closes the narrower **export same-artifact
writer-attribution** slice for the rust-only exact-match drill: the same job id,
filename, and byte count are observed through trigger/status/history/download
while `blackbox-api` and `blackbox-worker` are absent from the running snapshot.
The 2026-04-29 acceptance-gap audit then prevents overclaiming that attribution:
rollback discoverability remains a separate published evidence layer with a
different export job id, and final Python stop-writing acceptance remains
explicitly missing.

It still does **not** prove a completion-grade export storage/artifact handoff.
The already-recorded local repo-head live proof, local rollback supplement,
published rollback, worker-down/rust-only drills, and same-artifact writer
attribution are useful baselines, but they still cannot substitute for final
Python stop-writing claim acceptance, cleanup-coupled handoff acceptance,
external storage sign-off, or non-Batch-A Phase E lanes.

## Minimal next slice

The smallest credible next implementation/proof slice has advanced once more:

- public shipped export trigger skips local Python AsyncJob creation
- public shipped export trigger does not enqueue Python `export_user_task`
- published rust-only exact-match export/backup now have same-artifact writer
  attribution for one export job id / filename / byte count and one backup job
  id / target date / filename / size while Python API/worker are absent
- the acceptance-gap audit now keeps that writer-attribution layer distinct from
  published rollback discoverability and records final acceptance gates as
  missing

So the next slice should move from same-artifact writer attribution /
acceptance-gap truth hardening to explicit **Python stop-writing claim
acceptance** and external handoff sign-off wording.

### H1. One shipped-path Rust-written export artifact

Status: narrower repo-local/published audit slice closed for export.

The current proof harness now shows one published rust-only export artifact was
produced without Python API/worker participation in the running snapshot.
Required evidence shape now present:

- Rust trigger entrypoint accepted the request
- Rust runtime / export-worker services were present and healthy on published `v0.2.13`
- Python API and Python worker were absent from the rust-only snapshot
- one job id / filename / byte count remained aligned across status, export history, and download

### H2. Pair the artifact with discoverability assertions

Status: closed for the published rust-only export/backup attribution slice.

For the exact same artifact from H1, the current audit proves the public
read/discoverability surfaces still:

- list it in export history
- report correct job status / `download_ready`
- download it with the same filename and byte count

Published same-artifact rollback discoverability remains recorded separately at
`.omx/artifacts/phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json`.

### H3. Distinguish this from compatibility-only tooling

Status: closed for the export attribution slice.

The proof now explicitly avoids relying only on:

- `storage_mixed_artifact_probe`
- manually dropped compatible files
- the already-recorded local repo-head live proof bundle by itself
- the already-recorded local rollback-discoverability supplement by itself
- same-stack “looks readable” checks without source-of-write proof

The remaining gap is therefore no longer same-artifact writer attribution or
export-only stop-writing acceptance; the 2026-04-29 audits also prove the repo
can keep writer attribution and rollback evidence separated. The remaining gap
is backup cleanup-coupled handoff acceptance, completion-grade rollback handoff
acceptance, external storage sign-off, and non-Batch-A Phase E lanes.

## Candidate existing tests to extend

### Python side (`backend/tests/api/test_backup_router.py`)

- `test_trigger_export`
- `test_trigger_export_candidate_write_path_skips_python_async_job_creation_and_writer_enqueue`
- `test_get_export_history_reads_rust_compatible_archive_from_normal_export_root`
- `test_download_export_reads_rust_compatible_archive_from_normal_export_root`

These prove rollback-side/public-shape compatibility plus the narrower router
branch exclusion that prevents local Python AsyncJob creation / `export_user_task`
enqueue on the candidate-write trigger path.

### Rust / published artifact side

- `rust/crates/api-shell/src/candidate_write.rs::export_runtime_traces_start_queue_and_execute_for_same_artifact`
- `rust/crates/api-shell/src/candidate_write.rs::candidate_write_mode_executes_export_runtime_via_repo`
- `rust/crates/api-shell/src/candidate_write.rs::write_export_archive_packs_data_json_and_upload_files`
- `scripts/audit_backend_rust_phase_e_published_artifact_worker_smoke.py::audit_rust_only_export_same_artifact_writer_attribution`

These now cover the source-of-write boundary for one published rust-only exact-match
export artifact below final handoff acceptance.

## Exact boundary that remains unproven

The final unaccepted export handoff boundary is no longer writer attribution or
export-only Python stop-writing acceptance. The next proof must turn the existing
published same-artifact rollback and rust-only attribution pair into accepted
handoff truth by closing:

1. completion-grade rollback/discoverability acceptance using the published
   same-artifact rollback bundle,
2. external storage sign-off for the export transfer.

Anything weaker remains below full Phase E storage/artifact handoff.
The current acceptance-gap audit is intentionally weaker: it is a guard against
evidence-layer collapse, not acceptance of the full handoff.

The follow-up
`scripts/audit_backend_rust_phase_e_export_rollback_handoff_acceptance.py`
now records that the same accepted export artifact is Python-rollback
discoverable, while export rollback/discoverability handoff acceptance remains
blocked by external sign-off and route-owner manifest flip. The published
rollback job stays prerequisite-only and distinct from the stop-writing artifact;
external storage sign-off is still required before any route-owner manifest flip.

## Suggested implementation order

1. Promote the published rust-only export/backup attribution plus export-only
   stop-writing acceptance into the canonical export proof checklist without
   overclaiming full handoff.
2. Add the missing acceptance criteria for rollback handoff acceptance and
   external storage sign-off.
3. Then repeat the same owner-proof shape for backup cleanup coupling and the
   Batch B restore/upload/media lanes.

## Fresh verification commands

- `python3 scripts/audit_backend_rust_phase_e_published_artifact_worker_smoke.py --artifacts-dir .omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260428-export-backup-writer-attribution` (**green**, adds published rust-only export/backup same-artifact writer attribution)
- `python3 scripts/audit_backend_rust_phase_e_published_artifact_worker_smoke.py --artifacts-dir .omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260429-acceptance-gap` (**green**, adds evidence-layer separation and final-acceptance missing-state checks)
- `python3 scripts/audit_backend_rust_phase_e_export_stop_writing_acceptance.py --artifacts-dir .omx/artifacts/phase-e-export-stop-writing-acceptance-audit` (**green**, closes export stop-writing acceptance only for the published rust-only exact-match export artifact)
- `python3 scripts/audit_backend_rust_batch_a_export_first_live_writer_feasibility.py --artifacts-dir .omx/artifacts/batch-a-export-first-live-writer-feasibility-live-20260421`
- `cd backend && .venv/bin/pytest tests/api/test_backup_router.py -q -k 'trigger_export and not wrong_materialized'` (**3 passed** after adding the router-level non-Python-writer boundary test)
- `cd backend && .venv/bin/pytest tests/api/test_backup_router.py -q -k 'trigger_export or get_export_history_reads_rust_compatible_archive_from_normal_export_root or download_export_reads_rust_compatible_archive_from_normal_export_root or download_export_not_ready_returns_parameterized_400 or download_export_missing_job_returns_async_job_not_found'`
- `cd rust && cargo test -p blackbox-api-shell public_export_ --quiet`
- `git diff --check`

## Stop-line

After H1-H3, keep stating:

- export remains the first truthful live owner-flip candidate
- current proof now includes published rust-only export/backup same-artifact writer attribution
- export stop-writing acceptance is now closed only for the published rust-only exact-match export artifact
- not yet full storage/artifact handoff
- not yet external storage sign-off
- not yet restore/upload/media or cleanup authority handoff
