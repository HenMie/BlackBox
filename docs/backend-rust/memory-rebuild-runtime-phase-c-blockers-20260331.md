# Memory rebuild runtime Phase C blocker burn-down — 2026-03-31

Status: repo-backed blocker grounding
Date: 2026-03-31
Owner: worker-1
Related plan:
`.omx/plans/ralplan-backend-rust-full-replacement-remaining-flow-20260331.md`
Related context:
`.omx/context/backend-rust-phase-c-memory-rebuild-runtime-replacement-20260331T055004Z.md`

## Purpose

Freeze the exact repo-backed reason why `memory_rebuild_runtime` cannot yet make
an honest Phase C owner flip claim after Gate B.5.

This artifact does **not** claim Rust runtime ownership for memory rebuild. It
exists to keep the next step truthful: either land a real single-owner runtime
replacement, or stay on blocker-burn-down and approval work.

## Current verdict

- Full `memory_rebuild_runtime` owner flip is **blocked** in the current repo.
- The narrowest truthful next slice is **not** a partial router/service split.
- The strongest repo-backed next step is to keep the current Python runtime
  owner chain explicit and only queue a runtime cutover when a single Rust
  producer/consumer lane plus rollback proof exists.

## Current owner chain in repo

### 1. Python router still owns start-time serialization and job creation

`backend/app/routers/memory.py:644-730` still performs all of the following in
Python:

- candidate-write control-plane orchestration payload lookup
- Postgres advisory lock acquisition
- active rebuild conflict check against `AsyncJob`
- `AsyncJob` creation with `job_type="memory_rebuild"`
- TaskIQ enqueue via `memory_rebuild_task.kiq(...)`
- enqueue failure handling that marks the Python-owned `AsyncJob` failed

### 2. Python router still owns active/status/cancel job semantics

`backend/app/routers/memory.py:734-927` still reads and mutates the live
`AsyncJob` rows for:

- latest active job lookup
- status materialization
- cancel payload updates
- cancellable state transition to `cancelled`

Rust candidate-write only helps with control-plane lookup/orchestration payloads
here; it does not take over runtime completion or cancellation ownership.

### 3. Python broker still owns task discovery for memory rebuild runtime

`backend/app/taskiq_broker.py:1-20` still defines the production
`ListQueueBroker` and imports `app.services.memory_rebuild`, which means the
live `memory_rebuild_task` runtime is still registered through Python TaskIQ
worker discovery.

### 4. Python worker still owns execution and final status writes

`backend/app/services/memory_rebuild.py:610-700` still defines
`@broker.task async def memory_rebuild_task(...)` and performs all runtime-side
ownership steps in Python:

- mark `AsyncJob` as `running`
- increment `attempts`
- execute vectors / table-fill / full rebuild branches
- honour discard-cancel cleanup
- write final `completed` / `cancelled` / `failed` status and result payloads

### 5. Rust still documents memory rebuild runtime as Python-owned

`rust/crates/api-shell/src/runtime_domain_ownership.rs:37-54` and
`backend/tests/fixtures/rust_parity/runtime_domain_ownership_contracts.json`
keep two separate truths explicit:

- `memory_rebuild_control_plane` → Rust-owned internal control-plane only
- `memory_rebuild_runtime` → Python-owned `job_runtime`

The runtime ownership notes still name Python as the owner for advisory lock,
active-conflict check, `AsyncJob` create, TaskIQ enqueue, final status write,
and worker execution.

### 6. Deploy topology still lacks a Rust memory rebuild worker lane

`docker-compose.yml:170-228` and `docker-entrypoint.sh:93-103` expose only:

- `blackbox-rust-api`
- `blackbox-rust-memory-writeback-worker`

There is no dedicated Rust `memory_rebuild` worker service, queue consumer, or
runtime role in the shipped topology.

## Why a full owner flip is blocked

### Missing runtime implementation boundary

The repo has Rust control-plane helpers for memory rebuild, but it does not yet
have a Rust runtime owner for enqueue plus execution. Flipping only part of the
current chain would create an untruthful mixed owner story.

### Missing single-owner cutover proof

`docs/backend-rust/job-semantics-adr-template.md` is still marked
`approval-ready draft`. The repo does not yet record the domain-specific
old-emitter shutdown proof, rollback drill, or queue uniqueness proof needed to
move `memory_rebuild` off Python without dual producer / dual consumer risk.

### Manifest truth still points at Python

`docs/backend-rust/route-owner-manifest-v0.md:42-44,84` still keeps
`/api/v1/memory` traffic owner, DB write owner, job emitter owner, scheduler
owner, storage owner, and rollback target on Python, and it explicitly excludes
memory rebuild from the current Phase 3 candidate domains.

### Phase 5 stop-lines still apply

`docs/backend-rust/phase5-decommission-blockers-20260329.md` already says job
runtime and scheduler ownership still remain Python. `memory_rebuild_runtime` is
one of the concrete reasons that statement is still true.

## Narrowest truthful next slice after Gate B.5

No safe code-only micro-slice exists inside the current
`router -> AsyncJob -> TaskIQ -> worker runtime` chain.

A partial move of only one of these steps would either:

- split enqueue from execution across Python and Rust without a shutdown proof,
- leave two runtimes able to claim the same domain, or
- overclaim a Rust runtime owner that does not exist in deploy topology.

The narrowest truthful next slice is therefore:

1. keep `memory_rebuild_runtime` explicitly Python-owned in truth-source docs
   and fixtures;
2. record this blocker artifact so Phase C does not overclaim code progress;
3. only start implementation when one bounded cutover can land together:
   - Rust memory rebuild runtime service/role exists,
   - Python emitter/consumer shutdown path is explicit,
   - rollback proof is defined before activation.

## Exact next artifact and file targets

If the leader keeps this on the blocker-burn-down path, the next highest-value
repo targets are:

1. `docs/backend-rust/job-semantics-adr-template.md`
   - add `memory_rebuild`-specific old-emitter shutdown, rollback, and
     single-owner acceptance wording.
2. `docs/backend-rust/route-owner-manifest-v0.md`
   - keep the `memory` row explicitly Python-owned until a real Rust runtime
     lane exists; do not narrow the wording to imply a runtime flip.
3. `docs/backend-rust/phase5-decommission-blockers-20260329.md`
   - cite this artifact as concrete evidence that Python still owns a live job
     runtime domain.

If the leader later chooses implementation instead of blocker-burn-down, the
minimum code-bearing target set must be treated as one coupled runtime slice:

- `docker-compose.yml`
- `docker-entrypoint.sh`
- Rust worker/runtime files under `rust/crates/api-shell/**` or a new Rust job
  runtime crate
- `backend/app/routers/memory.py`
- `backend/app/services/memory_rebuild.py`
- `backend/app/taskiq_broker.py`

That cutover must remove Python runtime ownership for the domain rather than
adding a second producer/consumer path beside it.
