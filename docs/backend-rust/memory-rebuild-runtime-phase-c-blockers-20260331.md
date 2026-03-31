# Memory rebuild runtime Phase C cutover record — 2026-03-31 / 2026-04-01

Status: repo-backed vectors-only cutover record
Date: 2026-04-01
Owner: leader
Related plan:
`.omx/plans/ralplan-backend-rust-full-replacement-remaining-flow-20260331.md`
Related context:
`.omx/context/backend-rust-phase-c-memory-rebuild-runtime-replacement-20260331T055004Z.md`

## Purpose

Freeze the exact repo-backed truth for the current `memory_rebuild_runtime`
state after the first real Phase C runtime-owner transfer.

This artifact **does** claim Rust runtime ownership for the **vectors-only**
memory rebuild lane. It does **not** claim full memory-domain migration,
`table_fill` / `all` migration, broad public `/api/v1/memory` cutover, or
Phase 5 Python retirement.

## Current verdict

- The `vectors` mode of `memory_rebuild_runtime` is now Rust-owned.
- The cutover is still intentionally narrow: `table_fill` / `all` remain
  Python-owned, and public `/api/v1/memory` traffic still lands on Python.
- The remaining truthful next step is **not** to reopen a fake “full blocker”
  story; it is to keep scope boundaries explicit while planning the next job
  runtime or public-route handoff.

## Current owner chain in repo

### 1. Python router now delegates vectors-mode start directly to Rust

`backend/app/routers/memory.py` now splits the start path by mode:

- `vectors` → direct Rust start orchestration return, with no Python advisory
  lock, active-job check, `AsyncJob` create, or TaskIQ enqueue in the router
- `table_fill` / `all` → existing Python advisory-lock + `AsyncJob` + TaskIQ
  ownership remains intact

This is the key owner-boundary change that removed Python start-time ownership
for the migrated vectors lane.

### 2. Python cancel path no longer overwrites vectors-mode terminal semantics

`backend/app/routers/memory.py` now returns the Rust vectors cancel response
(`{"ok": true, "discard": ...}`) directly when that lane owns the request.

That removes the old Python-side `AsyncJob.status/payload` overwrite for the
vectors lane while preserving the Python fallback path for non-vectors modes.

### 3. Python broker still discovers memory rebuild tasks, but only the
remaining Python-owned modes need them

`backend/app/taskiq_broker.py` still imports `app.services.memory_rebuild`.
That is now intentional and truthful:

- `table_fill` / `all` still rely on Python TaskIQ discovery and execution
- `vectors` no longer depends on Python producer ownership

The broker therefore remains Python-owned for the non-migrated modes without
re-introducing dual-producer semantics for vectors.

### 4. Rust now owns vectors runtime execution and terminal `AsyncJob` writes

The vectors runtime lane is now grounded by the coupled Rust implementation in:

- `rust/crates/api-shell/src/candidate_write.rs`
- `rust/crates/api-shell/src/app.rs`
- `rust/crates/api-shell/src/main.rs`

The landed runtime owner chain now includes:

- vectors-mode `AsyncJob` creation in Rust start orchestration
- Rust queue emission to `rust-memory-rebuild`
- dedicated Rust worker role / queue consumer
- Rust-owned `running` transition and `attempts` increment
- Rust-owned progress/result writes
- Rust-owned cancel checks and discard-cancel cleanup
- Rust-owned `completed` / `failed` terminal writes for the migrated vectors lane

### 5. Deploy topology now ships a dedicated Rust memory rebuild worker lane

`docker-compose.yml` and `docker-entrypoint.sh` now expose:

- `blackbox-rust-memory-rebuild-worker`
- `BLACKBOX_RUST_ROLE=memory-rebuild-worker`
- dedicated role startup inside `all`

This means the migrated vectors lane is no longer a docs-only or API-only
claim; it has a real runtime topology lane.

### 6. Runtime truth sources now describe the vectors-only boundary explicitly

`rust/crates/api-shell/src/runtime_domain_ownership.rs` and
`backend/tests/fixtures/rust_parity/runtime_domain_ownership_contracts.json`
now say:

- `memory_rebuild_control_plane` → Rust-owned internal control-plane
- `memory_rebuild_runtime` → Rust-owned `job_runtime`, but only for
  vectors-mode enqueue / worker / terminal semantics
- `table_fill` / `all` and public `/api` traffic remain Python-owned

## What is still **not** migrated

The following remain explicitly outside this cutover:

1. `table_fill` runtime ownership
2. `all` runtime ownership
3. broad public `/api/v1/memory` route ownership
4. broader scheduler/runtime retirement claims
5. storage/artifact owner transfer
6. Phase 5 Python retirement

## Why the repo is still only partially migrated

### Remaining public route owner is still Python

`docs/backend-rust/route-owner-manifest-v0.md` still keeps `/api/v1/memory`
traffic owner and rollback target on Python.

### Remaining non-vectors rebuild modes still use Python runtime

`backend/app/services/memory_rebuild.py` remains the production TaskIQ consumer
for `table_fill` / `all`.

### Approval scope is still narrower than Phase 5

`docs/backend-rust/route-owner-approval-packet-20260328.md` and
`docs/backend-rust/job-semantics-adr-template.md` still stop short of approving
broad public route transfer, storage handoff, or Python retirement.

## Narrowest truthful next slice after this vectors-only cutover

No rollback to the old “everything is blocked” narrative is needed. The repo is
past that point.

The narrowest truthful next slice is now one of:

1. keep this vectors-only runtime truth explicit while preparing approval/
   rollback evidence for widening job semantics scope; or
2. pick the next bounded runtime/public-route domain without overclaiming that
   `memory_rebuild_runtime` as a whole is finished.

## Exact next artifact and file targets

If the leader keeps scope on truthful closeout, the highest-value repo targets
are now:

1. `docs/backend-rust/route-owner-manifest-v0.md`
   - keep the `/api/v1/memory` row Python-owned while adding explicit wording
     that vectors-only runtime is migrated beneath the public ingress boundary.
2. `docs/backend-rust/phase5-decommission-blockers-20260329.md`
   - stop claiming the entire memory rebuild runtime is still fully Python-owned;
     narrow the blocker wording to the remaining Python-owned modes and broader
     route/scheduler/public ownership.
3. `docs/backend-rust/job-semantics-adr-template.md`
   - update the memory rebuild section from “missing existence proof” to
     “vectors-only landed, broader scope still unapproved”.

## Verification hooks linked to this artifact

The vectors-only cutover is repo-backed by targeted verification over:

- Rust: `cargo check`, `cargo test`, `cargo clippy -D warnings`
- Python: focused `pytest` for memory rebuild API / candidate-write bridge /
  runtime ownership contracts
- deploy guards: `tests.test_runtime_healthchecks`, `bash -n docker-entrypoint.sh`,
  `git diff --check`
