# Phase D prep — memory rebuild `table_fill` / `all` remaining modes — 2026-04-11

Status: prep-only stop-line record
Date: 2026-04-11
Owner: worker-1
Related plan:
`.omx/plans/phase-d-job-runtime-replacement-20260411.md`

## Purpose

Freeze the exact repo-backed Phase D prep truth for the remaining
`memory_rebuild_runtime` modes: `table_fill` and `all`.

This artifact exists to narrow D1 into a standalone prep lane: exact missing
primitives, exact Python-owned stop-lines, and exact non-claims before any
future owner flip is proposed.

This artifact does **not** claim:

- Rust `table_fill` runtime ownership
- Rust `all` runtime ownership
- broad public `/api/v1/memory` cutover
- scheduler/runtime retirement
- storage/artifact ownership handoff
- Phase 5 decommission
- Python retirement

## Current owner truth

The repo still keeps `table_fill` and `all` on Python-owned runtime semantics.

### 1. Start-time ownership remains Python for non-vectors modes

`backend/app/routers/memory.py` keeps the direct Rust return path scoped to
`vectors` only.

For `table_fill` / `all`, the router still owns:

- advisory lock via `pg_advisory_xact_lock`
- active-job conflict detection
- `AsyncJob(status=pending)` creation
- Python TaskIQ enqueue through `memory_rebuild_task.kiq(...)`

### 2. Runtime execution remains Python for `table_fill` / `all`

`backend/app/services/memory_rebuild.py` still owns:

- `rebuild_table_fill(...)`
- `rebuild_all(...)`
- worker-side `attempts += 1`
- `running -> completed|failed|cancelled` state transitions
- discard-cancel cleanup and partial-result persistence

### 3. Table-fill mutation + audit semantics remain Python

`backend/app/services/table_fill.py` still owns:

- prompt/context assembly before text generation
- `safe_record_usage(..., task_type="table_fill")`
- `apply_fill_instructions(...)`
- `create_record(...)` / `user_update_record(...)` / `delete_record(...)`
- `_write_audit_log(...)`
- per-instruction commit/rollback behavior

### 4. Auto-fill trigger/finalize semantics remain Python

`backend/app/services/table_fill.py::auto_fill_if_due(...)` still owns:

- trigger gating from `AutoFillConfig`
- message-count cadence
- `config.updated_at` mutation
- follow-up application after generated instructions

`backend/app/services/rag/writeback.py::memory_writeback_finalize_task(...)`
still owns the Python finalize follow-up after Rust execute and keeps
`auto_fill_if_due(...)` on the Python side.

### 5. Rust currently exposes status/read parity, not owner transfer

`rust/crates/api-shell/src/async_job_memory_rebuild_active.rs` already covers
`mode: "table_fill"` and `mode: "all"` contract shapes, but that is control-
plane/read parity only. It does **not** move start-time ownership, queue
ownership, worker ownership, or mutation/audit ownership.

## Exact missing primitives before any truthful owner flip

The repo-backed D1 prep gap is not “just one more start/cancel bridge”.
`table_fill` / `all` still need the following coupled primitives:

1. **Rust start/runtime ownership for non-vectors modes**
   - replace Python advisory-lock + active-job + `AsyncJob` + TaskIQ enqueue
     chain for `table_fill` / `all`
   - keep single-owner semantics with no dual producer / dual consumer window

2. **Rust table mutation + audit engine**
   - Rust equivalent for `apply_fill_instructions(...)`
   - preserve `create/update/delete` behavior
   - preserve `_write_audit_log(...)`
   - preserve per-instruction commit/rollback semantics

3. **Rust auto-fill trigger/finalize ownership**
   - replace Python `auto_fill_if_due(...)` cadence + config timestamp update
   - replace Python finalize follow-up in
     `memory_writeback_finalize_task(...)`
   - keep `table_fill` semantics aligned with post-chat writeback flow

4. **Rust token-usage attribution parity for table-fill flow**
   - today the candidate-text path still records usage from Python via
     `safe_record_usage(..., task_type="table_fill")`
   - any owner flip must prove attribution parity for generate/finalize path

5. **Queue partition + shutdown + rollback proof**
   - explicit queue/consumer split so vectors and remaining modes cannot dual-run
   - explicit shutdown proof for Python emitter/consumer before cutover
   - explicit rollback handling for in-flight `table_fill` / `all` jobs

## Why `all` is blocked by `table_fill`

`all` is not an independent easy lane. In the current repo it composes:

- `rebuild_vectors(...)`
- then `rebuild_table_fill(...)`

That means `all` cannot move truthfully until the `table_fill` runtime,
mutation/audit, trigger/finalize, token-attribution, and rollback primitives
exist in Rust as part of one owner-consistent chain.

## Stop-lines for Phase D prep

Phase D prep must keep these statements explicit:

- vectors-only Phase C landed; `table_fill` / `all` did not
- Rust read/control-plane parity for `table_fill` / `all` status is not runtime ownership
- Python still owns the real start/enqueue/worker/mutation/finalize chain
- no doc or test should describe `table_fill` / `all` as ready-now owner-flip domains
- no doc or test should imply scheduler retirement, storage handoff, or Python retirement

## Narrowest truthful next slice after this prep artifact

The next truthful D1 step is a standalone proof artifact or implementation
slice for **one missing primitive family**, not a broad owner-flip claim.

Best candidates:

1. mutation/audit foundation truth for `apply_fill_instructions(...)`
2. auto-fill/finalize owner-chain truth for post-writeback follow-up
3. start/runtime owner-chain proof target for `table_fill` / `all`

## Grounding sources

- `backend/app/routers/memory.py`
- `backend/app/services/memory_rebuild.py`
- `backend/app/services/table_fill.py`
- `backend/app/services/rag/writeback.py`
- `rust/crates/api-shell/src/async_job_memory_rebuild_active.rs`
- `docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md`
- `.omx/plans/phase-d-job-runtime-replacement-20260411.md`
