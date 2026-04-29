<!-- markdownlint-disable MD013 -->

# Phase E Export Runtime Attribution Map (2026-04-21)

Status: execution-prep only; does **not** claim export handoff complete
Parents:

- `.omx/plans/phase-e-export-touchpoint-map-20260421.md`
- `.omx/plans/phase-e-export-proof-harness-slice-20260421.md`

## Fresh runtime-level truth

Re-verified on 2026-04-21:

- repository trait seams for export start/execute/fail exist at
  `rust/crates/api-shell/src/candidate_write.rs:1004-1028`
- concrete SQLx export runtime implementation exists at
  `rust/crates/api-shell/src/candidate_write.rs:2353-2488`
- Rust storage archive helper exists at
  `rust/crates/api-shell/src/candidate_write.rs:1042-1068`
- service-level export start seam exists at
  `rust/crates/api-shell/src/candidate_write.rs:3644-3667`
- service-level export execute seam exists at
  `rust/crates/api-shell/src/candidate_write.rs:3683-3692`
- existing runtime tests already cover:
  - start enqueue success
  - start enqueue failure -> failed job mark
  - execute path via repo
  - read-only parity gate
  - archive writer packs `data.json` + uploads

## Artifact-backed anchors already captured

The current local repo-head export proof already ties one concrete job/artifact
to the runtime seams above:

- `.omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/12-gateway-nginx-route-grep.txt` shows exact-match export trigger/download proxying to `blackbox-rust-api`
- `.omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/18-gateway-local-rust-export-trigger-after-schema-fix.json`, `19-gateway-local-rust-export-poll-after-schema-fix.json`, and `23-gateway-local-rust-export-download-result-after-schema-fix.json` preserve one consistent public job id / download path
- `.omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/db/rust_success_job_after_schema_fix.txt` records that same job id as `completed` in `async_jobs`
- `.omx/artifacts/phase-e-local-artifact-worker-live-export-20260422/28-container-images-health-mounts-final.txt` records `blackbox-rust-api` and `blackbox-rust-export-worker` sharing the storage mount that contains the archive path
- `.omx/artifacts/phase-e-published-artifact-worker-smoke-audit-20260427b/summary.json` records the stronger published `v0.2.13` exact-match export/backup baseline, and `.omx/artifacts/phase-e-published-full-rollback-discoverability-v0213-20260427/summary.json` records same-artifact Python rollback discoverability for that Batch A lane

Why this matters:

- these anchors are already stronger than compatibility-only probe evidence
- they are the best current repo-local bridge from shipped ingress to runtime attribution
- the newer router-level boundary now separately proves the public trigger branch skips local Python AsyncJob creation plus Python `export_user_task` enqueue when candidate-write is enabled
- they still stop short of proving Python `export_user_task` did not write the same artifact
- even the newer published exact-match bundle plus router-level boundary remain below explicit same-artifact non-Python-writer proof and final handoff acceptance

## Exact runtime attribution chain

### R0. Repository seam contract

`rust/crates/api-shell/src/candidate_write.rs:1004-1028`

Current export-specific repository seam methods:

- `begin_export_runtime(...)`
- `execute_export_runtime(...)`
- `mark_export_runtime_failed(...)`

Why this matters:

- these are the narrowest persistence/runtime seams where a proof harness can
  attribute export artifact creation to Rust without involving Python writer
  helpers

### R1. SQLx begin-export runtime

`rust/crates/api-shell/src/candidate_write.rs:2353-2373`

Current truth:

- inserts `async_jobs` row with `job_type = 'export'`
- sets status to `pending`
- returns Rust-side export start contract

Why this matters:

- this is the first real Rust-owned persistence step behind shipped export start

### R2. SQLx execute-export runtime

`rust/crates/api-shell/src/candidate_write.rs:2375-2488`

Current truth:

- transitions matching export job to `running`
- computes normal export root:
  - `storage_path/exports/<user_id>/<job_id>.tar.gz`
- computes normal uploads root:
  - `storage_path/uploads/<user_id>`
- loads export archive data via Rust repo path
- writes archive via Rust `write_export_archive(...)`
- runs Rust cleanup of old exports
- writes completed `async_jobs.result`
- failure path calls `mark_export_runtime_failed(...)`

Why this matters:

- this is the strongest current seam for a real Rust-writer attribution proof
- if a proof harness can drive this path and pair it with Python-side
  discoverability checks, it gets much closer to a truthful shipped-path proof

### R3. Rust archive writer helper

`rust/crates/api-shell/src/candidate_write.rs:1042-1068`

Current truth:

- creates archive parent dirs
- writes `data.json`
- walks `uploads_root`
- packs uploads into the tarball

Why this matters:

- this is the actual Rust archive-producing primitive
- attribution evidence that stops here is still stronger than compatibility-only
  tooling, but still needs pairing with shipped-path/job/discoverability proof

### R4. Service start seam

`rust/crates/api-shell/src/candidate_write.rs:3644-3667`

Current truth:

- ownership gate for `"export artifact producer"`
- calls `repo.begin_export_runtime(...)`
- enqueues `CandidateExportExecuteRequest`
- failure marks job failed

Why this matters:

- this is the narrowest seam that connects public shipped start to runtime
  worker execution

### R5. Service execute seam

`rust/crates/api-shell/src/candidate_write.rs:3683-3692`

Current truth:

- ownership gate for `"export artifact worker"`
- delegates execution to repo `execute_export_runtime(...)`

Why this matters:

- this is the minimal service seam to extend for runtime-writer attribution

## Fresh runtime verification evidence

Ran on 2026-04-21:

- `cd rust && cargo test -p blackbox-api-shell start_export_runtime_enqueues_export_job --quiet`
  - **1 passed**
- `cd rust && cargo test -p blackbox-api-shell candidate_write_mode_executes_export_runtime_via_repo --quiet`
  - **1 passed**
- `cd rust && cargo test -p blackbox-api-shell read_only_parity_blocks_export_runtime_execution --quiet`
  - **1 passed**
- `cd rust && cargo test -p blackbox-api-shell write_export_archive_packs_data_json_and_upload_files --quiet`
  - **1 passed**

## What is now proven vs still missing

### Proven now

- Rust can create/export-start a job
- Rust can enqueue export execution
- Rust can execute export runtime through repo seam
- Rust archive helper can pack payload + uploads
- read-only parity blocks real export execution
- Python public trigger branch can now be shown to skip local AsyncJob creation and Python `export_user_task` enqueue when candidate-write is enabled

### Still missing

1. proof that a shipped-path public export request produced the tested artifact
   through this exact Rust runtime chain
2. proof that Python `export_user_task` did not write that same artifact
3. proof that Python rollback-side history/status/download can read that same
   Rust-produced artifact after the real handoff condition

## Recommended next implementation slice

Build the next proof harness against these runtime seams in this order:

1. `start_export_runtime(...)`
2. `execute_export_runtime(...)`
3. `write_export_archive(...)`
4. existing Python `get_export_history` / `download_export` assertions

The tested artifact should be the same artifact across all four layers.

## Stop-line

Until one artifact is traced through start -> execute -> archive write ->
Python discoverability, keep saying:

- Rust runtime attribution seams are real
- Rust execution tests are real
- Python fallback writer chain still exists
- full shipped-path Rust writer attribution is still not proven
