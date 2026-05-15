# Phase D memory_rebuild `table_fill` / `all` runtime prep — 2026-04-12

Status: repo-backed prep stop-line
Date: 2026-04-12
Owner: worker-4
Related plan:
`.omx/plans/phase-d-job-runtime-replacement-20260411.md`

## Purpose

Freeze the exact repo-backed prep truth for the remaining
`memory_rebuild_runtime` modes (`table_fill` / `all`) without overclaiming a
runtime owner flip.

This artifact **does** claim that D1 now has an executable prep record for the
remaining `table_fill` / `all` runtime scope.

It does **not** claim Rust table-fill runtime ownership, Rust `all` runtime
ownership, public `/api/v1/memory` cutover, scheduler handoff, storage/schema
handoff, Phase 5 decommission, or Python retirement.

## Current repo-backed owner chain

### 1. Generate-adjacent transport is narrow and does not move runtime ownership

`backend/app/services/table_fill.py` still keeps prompt construction, user
context loading, and response parsing on the Python side even when
`candidate_write` is enabled. Rust supplies the narrow
`generate_candidate_text(...)` primitive for `task_type="table_fill"` and that
Rust primitive writes the candidate-mode `table_fill` token-usage ledger entry;
Python no longer performs a duplicate `safe_record_usage(...)` call in this
candidate path. The default/non-candidate table-fill generate path still records
usage through Python.

### 2. Table-fill mutation and audit semantics still live in Python

`backend/app/services/table_fill.py::apply_fill_instructions(...)` still owns
the live create/update/delete mutation path, typed-field extraction, chat
summary metadata merge, source-message propagation, and `_write_audit_log(...)`
calls for the table-fill lane.

`rust/crates/api-shell/src/memory_table_fill_apply_plan.rs` now mirrors those
semantics as a Rust **plan contract** only: typed-field extraction, chat-summary
metadata merge, source-message union, per-instruction create/update/delete
action planning, audit patch shape, skipped-instruction errors, and
rollback-on-error expectations. It also records a prep-only embedding text
parity contract for the Python vectorized table builders (`characters`,
`tasks`, `events`) so a later Rust embedding hook has the same input text shape
as Python's current `_EMBED_TEXT_BUILDERS`. `rust/crates/api-shell/src/memory_table_fill_response_parser.rs`
adds a prep-only legacy JSON / CoAT `<tableEdit>` response parser and
apply-request assembler for that contract; `candidate_write.rs` / `app.rs` now
expose the same parser as an internal
`/_internal/candidate-write/memory-table-fill-parse` primitive. In
`RUST_RUNTIME_MODE=candidate_write`, Python `generate_fill_instructions(...)`
now calls that internal parse primitive after Rust text generation, but Python
still owns prompt/context orchestration, token recording, and production
rebuild flow. Python `apply_fill_instructions(...)` now also has a
candidate-write-only bridge to
`/_internal/candidate-write/memory-table-fill-apply`, so candidate mode can
exercise Rust SQLx table-fill mutation/audit semantics under the explicit
Rust gate. The default/non-candidate path is still the Python mutation loop,
and the production `memory_rebuild` `table_fill` / `all` owner flip is still
not claimed. These Rust contracts deliberately do not call LLMs from the
parser, generate embeddings, enqueue work, change public memory routes, or
replace the Python runtime owner.

### 3. The remaining rebuild runtime loop is still Python-owned

`backend/app/services/memory_rebuild.py::rebuild_table_fill(...)` still runs
the production batch loop for the remaining modes: it loads message batches,
calls Python `generate_fill_instructions(...)`, then calls Python
`apply_fill_instructions(...)`, and `rebuild_all(...)` still composes the
vectors lane plus this Python-owned table-fill pass. The batch cadence now has
a candidate-write-only Rust mirror:
`rust/crates/api-shell/src/memory_table_fill_batch_plan.rs` and
`/_internal/candidate-write/memory-table-fill-batch-plan` can materialize the
same `_build_table_fill_batches(...)` warm-up/window ranges, while Python
validates the Rust payload against its local fallback cadence before using it.
Malformed, unavailable, or drifted Rust batch plans fall back to Python. The
batch loop now passes source-message ids into `apply_fill_instructions(...)`
only for single-conversation windows, which lets the existing candidate-write
bridge use Rust apply + embedding side effects when attribution is
unambiguous; mixed conversation windows still withhold ids and remain on the
Python fallback.

### 4. Python still owns the follow-up auto-fill/result-shaping path

`backend/app/services/rag/writeback.py::memory_writeback_finalize_task(...)`
still runs Python `auto_fill_if_due(...)`, writes `auto_filling` progress, and
shapes the final result payload for the subset of writeback results that still
need table-fill semantics after the Rust execute core returns.

### 5. Runtime ownership remains vectors-only on Rust

`rust/crates/api-shell/src/runtime_domain_ownership.rs` and
`docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md` still
keep the runtime handoff intentionally narrow: vectors-mode is Rust-owned, but
`table_fill` / `all` remain Python-owned.

`rust/crates/api-shell/src/memory_rebuild_queue_partition_plan.rs` now records
the prep-only queue partition shape for that boundary: vectors stays on the
current `rust-memory-rebuild` lane, while future `table_fill` and `all` lanes
must use dedicated Rust queue names, explicit Python old-emitter shutdown
evidence, no-dual-consumer queue inspection, rollback targets, and in-flight job
handling before any owner flip.

## Exact missing primitives before a truthful `table_fill` / `all` owner flip

1. **Rust mutation/audit equivalent for table-fill apply semantics**
   - The repo now has a Rust prep-only apply-plan contract,
     `memory_table_fill_response_parser.rs` legacy JSON / CoAT `<tableEdit>`
     parser plus internal candidate_write parse/apply-request assembler, a repository-neutral
     `memory_table_fill_apply_runtime.rs` service, a
     `memory_table_fill_sql_repository.rs` SQLx repository for builtin/custom
     table-fill mutations and audit rows, and internal
     `/_internal/candidate-write/memory-table-fill-parse` plus
     `/_internal/candidate-write/memory-table-fill-apply` primitives, and the
     Python candidate-write apply path can now invoke the Rust apply primitive
     for non-vectorized instructions and for vectorized `characters` / `tasks` /
     `events` when source-message metadata provides conversation attribution for
     the follow-up embedding call. Rust also has a prep-only embedding text
     parity contract for Python's vectorized builders plus a repository-neutral
     `memory_table_fill_embedding_runtime.rs` side-effect service for provider
     embedding calls, embedding dimension lock, `token_usage_ledger` writes, and
     embedding column update commands; `candidate_write.rs` / `app.rs` expose it
     through an internal candidate-write primitive. Rust apply responses now
     return write-side `typed_fields`, so Python can pass post-write field values
     to the embedding primitive. The Python memory rebuild table-fill loop now
     forwards source-message ids for single-conversation batches so that
     candidate-write mode can exercise this Rust apply + embedding path during
     attributed table-fill rebuild batches. Rust also exposes a candidate-write
     batch-plan primitive that mirrors Python `_build_table_fill_batches(...)`
     cadence, and Python only uses it after validating it matches the local
     fallback. When vectorized apply lacks
     conversation attribution, Python still falls back to the existing
     `create_record(...)` / `user_update_record(...)` path. Python
     `generate_fill_instructions(...)` remains orchestration owner and the
     default/non-candidate `apply_fill_instructions(...)` path remains mutation
     owner.
2. **Rust per-instruction commit / rollback / partial-failure semantics**
   - The Rust service records per-instruction continuation, rollback hooks, SQL
     query shapes, Python-compatible failure result shaping that leaves failed
     instruction `record_id` empty, and an internal candidate_write-gated apply
     primitive, but the repo does not yet have production memory_rebuild table_fill/all
     integration or live transaction proof that matches the current
     per-instruction commit/rollback behavior and partial-result semantics
     used by the Python table-fill apply loop.
3. **Rust token-usage and finalize-follow-up parity for the remaining modes**
   - The repo now has a prep-only `memory_table_fill_finalize_plan.rs` contract
     for `table_fill` token attribution and writeback-finalize/auto-fill
     progress/result shape, and `candidate_write.rs` / `app.rs` now expose that
     shape through an internal candidate_write finalize-plan primitive. Python
     `memory_writeback_finalize_task(...)` can call the Rust plan after its
     Python-owned auto-fill step to shape progress/result status. Rust candidate
     text generation now writes the candidate-mode `table_fill`
     `token_usage_ledger` entry and Python avoids a duplicate candidate-path
     write, but Rust does not run
     `auto_fill_if_due(...)` or replace Python
     `memory_writeback_finalize_task(...)`; Python remains production owner for
     table-fill-adjacent follow-up semantics outside the candidate text ledger
     write.
4. **Queue partition / old-emitter shutdown / rollback target for `table_fill` / `all`**
   - The repo now has a prep-only queue-partition map, but it still does not
     expose a live Rust runtime topology or old-emitter shutdown proof for the
     remaining `table_fill` / `all` modes; `job-semantics-adr-template.md`
     still keeps the broader `memory_rebuild_runtime` scope excluded and
     requires explicit rollback/producer-shutdown evidence before any widened
     sign-off.

## Narrowest truthful landing slice now

The narrowest truthful D1 landing slice is still **prep only**:

- keep the current vectors-only runtime handoff explicit,
- keep `table_fill` / `all` recorded as Python-owned runtime scope,
- freeze the exact missing primitives for the remaining modes, and
- avoid describing any one-file or one-helper tweak as a runtime owner flip.

If implementation work is chosen later, the smallest truthful coupled slice is
**not** a full `table_fill` / `all` owner flip. It is a narrower foundation
slice: a Rust mutation/audit equivalent beneath the still-Python-owned runtime,
followed by explicit parity proof for rollback, token usage, and queue/runtime
ownership.

## Ready-now next steps

1. Keep `memory_rebuild_runtime` sign-off scoped to the landed vectors-only
   lane; do not widen review scope to `table_fill` / `all` yet.
2. Continue from the prep-only `memory_table_fill_response_parser.rs` parser,
   repository-neutral `memory_table_fill_apply_runtime.rs` service,
   `memory_table_fill_sql_repository.rs` repository, and internal
   candidate_write table-fill parse/apply primitives toward production
   `memory_rebuild` table_fill/all integration for the current
   `apply_fill_instructions(...)` mutation/audit runtime path, using the
   prep-only `memory_table_fill_apply_plan.rs` contract plus
   `memory_table_fill_batch_plan.rs` cadence primitive as shape sources before
   attempting any `table_fill` / `all` runtime handoff claim.
3. Continue from `memory_table_fill_finalize_plan.rs` toward mounted Rust
   token-usage attribution and finalize-follow-up execution for the remaining
   modes instead of assuming the current vectors lane already covers them.
4. Record a real queue/runtime partition, old-emitter shutdown plan, and
   rollback evidence for `table_fill` / `all` using the prep-only
   `memory_rebuild_queue_partition_plan.rs` contract before any owner-flip
   language is used.

## Non-claims

- not Rust `table_fill` runtime ownership
- not Rust `all` runtime ownership
- not public `/api/v1/memory` cutover
- not scheduler owner transfer
- not storage/schema owner handoff
- not Phase 5 decommission
- not Python retirement
