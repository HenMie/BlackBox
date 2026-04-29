<!-- markdownlint-disable MD013 -->

# Phase E Export Touchpoint Map (2026-04-21)

Status: execution-prep only; does **not** claim export handoff complete
Parents:

- `.omx/plans/phase-e-export-shipped-writer-gap-plan-20260419.md`
- `.omx/plans/phase-e-export-proof-harness-slice-20260421.md`

## Fresh seam-level truth

Re-verified on 2026-04-21:

- Python shipped-path ingress still branches at
  `backend/app/routers/backup.py:1117-1145`
- Python fallback writer chain still lives at
  `backend/app/services/backup.py:237-266`
- Python archive/data path helpers still live at
  `backend/app/services/backup_catalog.py:156-243`
- Rust public shipped-path trigger lives at
  `rust/crates/api-shell/src/public_api/backup.rs:102-111`
- Rust internal export-start endpoint lives at
  `rust/crates/api-shell/src/app.rs:1204-1216`
- Rust candidate-write start/export enqueue seam lives at
  `rust/crates/api-shell/src/candidate_write.rs:3644-3667`
- Rust export-start queue tests live at
  `rust/crates/api-shell/src/candidate_write.rs:4939-5032`
- current local repo-head proof already anchors the Rust branch with
  `.omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/12-gateway-nginx-route-grep.txt`, and the shipped router tests now also prove the candidate-write branch skips local AsyncJob creation plus Python `export_user_task` enqueue, but explicit same-artifact non-Python-writer proof is still missing
- current published exact-match artifact-worker smoke / same-artifact rollback
  bundle now strengthens the Batch A baseline, but explicit non-Python-writer
  proof is still missing

## Exact touchpoint map

### P1. Python public ingress seam

`backend/app/routers/backup.py:1117-1145`

What it proves now:

- when `rust_candidate_write_enabled()` is true, Python public ingress calls
  `create_candidate_export_start(user_id=user.id)`
- the focused shipped-router test now also proves that this candidate-write branch skips local `AsyncJob` creation and does not enqueue Python `export_user_task`
- otherwise it creates `AsyncJob` locally and enqueues Python
  `export_user_task`

Why it matters:

- this is the top-level branch where the proof harness must demonstrate the
  shipped request went through the Rust lane rather than the Python lane

### P2. Python fallback writer seam

`backend/app/services/backup.py:237-266`

What it proves now:

- Python still owns `export_user_task`
- Python still updates running/completed job state
- Python still writes archive metadata/result fields after `_write_archive(...)`

Why it matters:

- the next proof slice must either bypass this seam or produce explicit evidence
  that this seam was not the writer for the tested artifact

### P3. Python archive/data helper seam

`backend/app/services/backup_catalog.py:156-243`

What it proves now:

- `export_file_path(...)` still defines the normal export root path
- `_export_user_data(...)` still materializes payload from DB-owned tables
- `_write_archive(...)` still performs Python tarball creation under the normal
  export root

Why it matters:

- a real Rust writer proof has to land in the same normal root without relying
  on these Python archive helpers as the actual producer

### R1. Rust public shipped trigger seam

`rust/crates/api-shell/src/public_api/backup.rs:102-111`

What it proves now:

- Rust public `trigger_export` calls
  `candidate_write_service(...).start_export_runtime(...)`
- response is materialized through `materialize_export_start_response(...)`

Why it matters:

- this is the shipped Rust trigger seam that the proof harness must attribute as
  the source of the export-start request

### R2. Rust internal export-start endpoint seam

`rust/crates/api-shell/src/app.rs:1204-1216`

What it proves now:

- internal `/candidate-write/export/start` path calls the same
  `start_export_runtime(...)`

Why it matters:

- this is the narrowest internal seam for harnessing/export-start attribution
  without pretending the full writer handoff is already done

### R3. Rust candidate-write enqueue seam

`rust/crates/api-shell/src/candidate_write.rs:3644-3667`

What it proves now:

- Rust export start:
  1. passes ownership gate
  2. calls `repo.begin_export_runtime(...)`
  3. parses returned job id
  4. enqueues `CandidateExportExecuteRequest`

Why it matters:

- this is the best current attribution seam for proving a shipped-path export
  artifact came from the Rust runtime lane rather than compatibility-only
  tooling

### R4. Rust start/export queue tests

`rust/crates/api-shell/src/candidate_write.rs:4939-5032`

What they prove now:

- Rust start path enqueues one export job
- queue-enqueue failure marks the job failed

Why they matter:

- these are the closest existing test anchors for extending attribution from
  “start was enqueued” toward “writer/runtime produced the tested archive”

## Fresh verification evidence

Ran on 2026-04-21 and refreshed on 2026-04-27:

- `cd rust && cargo test -p blackbox-api-shell start_export_runtime --quiet`
  - **2 passed**
- `cd backend && .venv/bin/pytest tests/api/test_backup_router.py -q -k 'trigger_export and not wrong_materialized'`
  - **3 passed** after adding the router-level non-Python-writer boundary test
- `cd rust && cargo test -p blackbox-api-shell public_export_ --quiet`
  - **10 passed**
- `cd backend && .venv/bin/pytest tests/api/test_backup_router.py -q -k 'trigger_export or get_export_history_reads_rust_compatible_archive_from_normal_export_root or download_export_reads_rust_compatible_archive_from_normal_export_root or download_export_not_ready_returns_parameterized_400 or download_export_missing_job_returns_async_job_not_found'`
  - **8 passed**

## Recommended next implementation slice

The next smallest credible slice should attach one proof harness to the seams in
this order:

1. start from `rust/crates/api-shell/src/candidate_write.rs:3644-3667`
2. extend existing Rust export-start tests around enqueue/runtime attribution
3. pair that artifact with Python-side discoverability assertions using the
   existing `get_export_history` / `download_export` tests
4. record explicit evidence that `backend/app/services/backup.py::export_user_task`
   did not write the tested artifact

## Stop-line

Until the slice above lands, keep stating:

- Rust trigger/start seams are real
- Python fallback writer seam is still present
- compatibility/parity coverage is real
- real shipped-path Rust writer attribution is still missing
