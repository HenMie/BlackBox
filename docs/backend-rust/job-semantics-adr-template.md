# ADR: Rust job semantics for BlackBox backend migration

Status: approval-ready draft
Date: 2026-03-26
Owner: worker-2
Related plan: `.omx/plans/ralplan-backend-rust-rewrite-deliberative-20260325.md`
Related execution addendum:
`docs/backend-rust/phase3-prereq-execution-plan.md`
Related rollback drill bundle:
`docs/backend-rust/rollback-drill-dry-run-template.md`
Related rollback/runbook evidence:
`docs/backend-rust/control-plane-rollback-runbook.md`

## Context

Current Python runtime evidence shows a single queue/runtime contract already
exists and must be preserved or explicitly replaced before any Rust production
job ownership begins.

### Runtime primitives in production today

- `backend/app/taskiq_broker.py:1-20` defines a single
  `ListQueueBroker(url=settings.REDIS_URL)` and eagerly imports all task
  modules, so queue discovery is code-import driven.
- `backend/app/taskiq_scheduler.py:1-9` defines a single `TaskiqScheduler`
  backed by `LabelScheduleSource(broker)`, so cron semantics are shared with the
  same broker/runtime.
- `backend/app/constants.py:79-112` defines the shared status vocabulary
  `pending -> running -> completed|failed|cancelled` and the explicit public job
  types `restore`, `export`, `import`, and `memory_rebuild`.
- `backend/app/models/token_usage.py:54-67` defines `AsyncJob` as the shared DB
  truth source for payload, result, attempts, max_attempts, and error message.

### Current job domains that already carry user or operator semantics

- chat memory writeback:
  `backend/app/services/chat.py:941-980`
- memory rebuild enqueue/status/cancel:
  `backend/app/routers/memory.py:631-689`,
  `backend/app/routers/memory.py:821-849`
- memory rebuild worker execution:
  `backend/app/services/memory_rebuild.py:148-162`,
  `backend/app/services/memory_rebuild.py:630-700`
- backup/export/restore worker jobs:
  `backend/app/services/backup.py:56-183`,
  `backend/app/routers/backup.py:63-167,242-259`
- scheduled moments and diary jobs:
  `backend/app/services/moments.py:495-524`,
  `backend/app/services/diary.py:382-456`
- admin cleanup enqueue path:
  `backend/app/routers/admin.py:195-200`,
  `backend/app/services/error_log.py:96-110`

## Problem statement

The current Python runtime already encodes durability, cancellation,
cron-trigger, retry-counter, and public job-status semantics. A Rust rewrite
cannot safely take over any production job domain unless the replacement
contract keeps the same externally visible guarantees or documents an explicit,
approved incompatibility.

## Decision

Before any Rust production job ownership is enabled, BlackBox will keep the
following job-runtime contract as the approval gate:

1. **Single owner per production job domain.** Python or Rust may own a domain,
   never both at the same time.
2. **`AsyncJob` remains the public truth source** for user-visible job status,
   result payload, attempts, and error messaging until a reviewed schema change
   replaces it.
3. **Enqueue success means durable queue persistence, not fire-and-forget.**
   Any Rust enqueue path must only return success after the message crosses the
   same persistence boundary now provided by Redis-backed TaskIQ.
4. **Cron uniqueness must be explicit.** Rust may not assume single-instance
   deployment; it must prove one-run-per-scheduled-window semantics for any cron
   domain before cutover.
5. **Rollback favors old-writer reactivation over dual-running.** If a Rust job
   domain rolls back, Python becomes the sole producer before user traffic is
   resumed for that domain.
6. **Failure must stay visible.** If Rust cannot enqueue or complete a job, the
   failure must surface in logs and `AsyncJob`, not via silent fallback or
   implicit success.

## Current Python semantics by domain

### 1. Enqueue durability contract

#### Memory writeback

- `backend/app/services/chat.py:950-970` bypasses `kiq()` inside the SSE
  generator and manually serializes `TaskiqMessage`, then uses direct Redis
  `LPUSH`.
- This is important evidence: current code treats broker persistence as the
  success boundary and documents that `kiq()` can silently fail in this call
  site.
- User-visible contract today:
  - on success, the stream can emit `memory_update: {"status":"enqueued"}`
  - on failure, the request does **not** fail, but a warning is logged and no
    fake success artifact is created

#### Memory rebuild / export / restore / admin cleanup

- `kiq()` is used directly from request handlers or service code.
- `backend/app/routers/memory.py:655-689` creates `AsyncJob` first, then marks
  that job `failed` if enqueue itself fails.
- `backend/app/routers/backup.py:75-117` creates the export/restore `AsyncJob`
  before enqueue and returns `pending` to the client.
- `backend/app/routers/admin.py:195-200` exposes cleanup as fire-and-poll
  operator work with no inline fallback path.

**Required Rust parity:** every migrated producer must document the exact
persistence boundary and whether the user sees synchronous failure,
`pending`, or best-effort background behavior.

### 2. Retry policy

Current evidence is partial and must therefore be preserved conservatively.

- `backend/app/models/token_usage.py:65-66` stores `attempts` and
  `max_attempts=3` on `AsyncJob`.
- `backend/app/services/memory_rebuild.py:636-638`,
  `backend/app/services/backup.py:124-125,152-153` increment `attempts` when a
  worker claims execution.
- No broader per-domain backoff matrix or DLQ policy is documented in code.

**Decision:** Rust must not invent a new retry policy during cutover. For any
migrated domain, it must explicitly map:

- max attempts
- retry trigger
- backoff behavior
- terminal failure state update in `AsyncJob`
- whether a retry can duplicate side effects

Until that mapping exists, Python remains the owner.

### 3. Cron single-run semantics

Current cron domains are minute-scheduled and rely on runtime-local duplicate
avoidance.

- `backend/app/services/moments.py:495-524` schedules `moment_cron_task()` every
  minute, then uses `_acquire_minute_publish_lock(...)` to suppress duplicate
  publication per user/character/minute window.
- `backend/app/services/diary.py:382-456` schedules `diary_cron_task()` every
  minute and relies on per-user timezone plus `_is_fixed_time_hit(...)` gating
  to decide whether work should fire. Current Rust prep now also includes
  `BLACKBOX_RUST_ROLE=moments-diary-cron-scheduler-preview`, which runs only in
  `candidate_write` mode when `PYTHON_MOMENTS_CRON_ENABLED` and
  `PYTHON_DIARY_CRON_ENABLED` are explicitly disabled and uses Rust scheduler
  leases plus `build_moments_diary_cron_lease_gated_dispatch_plan(...)` to
  return preview starts. This is preview/uniqueness prep only; it does not
  enqueue workers, call LLMs, write `AIMoment`/`AIDiaryEntry`, prove Python
  scheduler shutdown, or transfer scheduler/runtime ownership.
- `backend/app/services/backup.py:75-107` schedules `backup_cron_task()` and the
  decorated Python scheduler lane has no explicit cross-instance lease in the
  excerpted code. Current Rust prep now also includes
  `BLACKBOX_RUST_ROLE=backup-cron-scheduler-once`, which runs only in
  `candidate_write` mode when `PYTHON_BACKUP_CRON_ENABLED` is explicitly
  disabled and uses a Redis scheduler lease plus `build_backup_cron_lease_gated_dispatch_plan(...)`
  before candidate backup-start dispatch. This is uniqueness prep only; it does
  not prove Python scheduler shutdown, scheduler ownership transfer, or Python
  retirement.

**Decision:** any Rust takeover of cron domains requires explicit uniqueness
proof stronger than "one scheduler instance happened to run". The proof must
name the lease/lock owner, observation command, and rollback behavior.

### 4. Idempotency contract by domain

#### Memory rebuild

- `backend/app/routers/memory.py:631-653` takes a Postgres advisory transaction
  lock and refuses a second active rebuild for the same user/character.
- This is the strongest explicit duplicate-prevention rule in the current code.

#### Restore

- `backend/app/services/backup.py:114-123` searches for an existing pending or
  running restore job with the same filename before starting worker execution.
- `backend/app/deps.py:55-60` makes the user read-only during restore, reducing
  concurrent write conflicts during replay.

#### Export

- `backend/app/services/backup.py:144-183` ties output to a specific `job_id`
  and `export_file_path(user_id, job_id)`, so artifact naming is naturally
  idempotent per job record.

#### Chat memory writeback

- The enqueue payload in `backend/app/services/chat.py:948-965` is keyed by the
  message pair `{parent_message, assistant_message}` plus conversation/user
  identifiers, but no general dedupe lease is persisted today.

#### Moments / diary / cleanup

- Domain-specific guards exist (`_acquire_minute_publish_lock`, time-window
  checks, explicit delete filters), but there is no shared platform-wide
  idempotency layer.

**Decision:** Rust must preserve the existing per-domain idempotency boundary
rather than replacing it with a generic queue claim story.

### 5. Queue naming and partitioning

- The active Python runtime uses one broker object and default broker queue
  naming. `backend/app/services/chat.py:967-970` reads the queue name from the
  formatted broker message or falls back to `_broker.queue_name`.
- No stable public multi-queue partition map exists in the repo today.

**Decision:** Phase 3 may not introduce hidden queue partitioning as a behavior
change. Any new Rust queue topology must be documented per domain and must not
create a state where Python and Rust both consume the same production domain.

### 6. Failure visibility

Current visibility rules are explicit enough to preserve:

- rebuild enqueue failure marks `AsyncJob.failed` and returns HTTP 500:
  `backend/app/routers/memory.py:682-689`
- rebuild execution failure writes `status=failed` and truncated
  `error_message`: `backend/app/services/memory_rebuild.py:688-700`
- export/restore failure writes failed status and error text:
  `backend/app/services/backup.py:136-139,177-183`
- export public status is sanitized through `public_job_result` and
  `public_job_error_message`: `backend/app/services/backup_catalog.py:299-348`
- chat writeback logs failure as warning and does not fabricate an enqueued
  event: `backend/app/services/chat.py:979-980`

**Decision:** Rust failure handling must update operator evidence and public job
status with the same or stricter explicitness. Silent retry loops or mock
success are forbidden.

### 7. In-flight rollback policy

Current Python code gives one concrete model to preserve:

- rebuild jobs can be cancelled while pending/running via
  `backend/app/routers/memory.py:821-849`
- workers poll cancellation via `_check_cancelled(...)` and keep partial result
  state instead of pretending the job completed:
  `backend/app/services/memory_rebuild.py:156-162,650-680`
- discard-cancel can additionally wipe rebuilt memory, which is a real side
  effect and must stay single-owner:
  `backend/app/services/memory_rebuild.py:656-675`

**Decision:** a Rust rollback for any owned domain must choose one explicit
strategy per domain:

- drain Rust claims to completion
- fail remaining claims visibly
- or requeue work onto Python with duplicate prevention proof

No dual-completion window is acceptable.

### 8. Old-emitter shutdown rule

Current code proves job producers are scattered across routers, SSE handlers,
and cron decorators, so a cutover needs positive shutdown evidence.

Minimum proof before Rust owns a domain:

- Python enqueue call sites for that domain are disabled or unreachable
- cron decorators for the same domain are not active on Python
- queue inspection or logs show no new Python-originated messages after the cut
- `AsyncJob.attempts/status` for fresh work reflect only one active runtime

## Options considered

### Option A — Preserve TaskIQ-compatible semantics during early Rust cutover

Pros:

- smallest semantic jump
- easiest to audit against existing queue and `AsyncJob` behavior
- lowers rollback ambiguity

Cons:

- may slow adoption of a Rust-native runtime

### Option B — Adopt a Rust-native job runtime only after full parity mapping

Pros:

- can optimize long-term runtime design

Cons:

- unsafe if done before the above domain-by-domain semantics are written and
  verified

## Chosen direction

Adopt **Option A as the Phase 3 gate**: preserve current TaskIQ/Redis/AsyncJob
semantics at the contract boundary first, then allow a later ADR to justify any
intentional deviation.

## Consequences

- Phase 3 first-slice domains must stay narrow and exclude broad cron migration.
- `AsyncJob` compatibility is now a hard review item, not an implementation
  detail.
- Cutover readiness depends on proving producer shutdown, cancellation behavior,
  and rollback ownership per domain.
- Any Rust domain that cannot prove the above remains on Python.

## Phase A approval metadata scaffold

- approval owner: external approver (name not yet recorded in repo)
- current repo state: approval-ready draft with repo-linked narrow candidate
  evidence; no external verdict has been recorded
- sign-off record to capture: approver name, verdict, date, approved job
  domains, remaining exclusions, and any required rollback/producer-shutdown
  follow-ups
- exact next action: leader records the approver identity, then requests an
  explicit approve/block decision on this ADR after reviewing the linked narrow
  candidate evidence below

### Current review scope and explicit exclusions

- current reviewed job-domain scope: the narrow `memory_writeback` candidate
  lane only
- keep broader `memory_rebuild_runtime` scope excluded from the current sign-off
  record; `docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md`
  now proves a landed narrow memory-runtime slice, but `table_fill` / `all`,
  broad public memory traffic, and broader Phase 5 implications are still not
  approved
- keep `backup` / `export` / `restore` worker domains excluded until the storage
  ADR has a real mixed old/new artifact drill record and the reviewed runtime
  cutover scope is widened deliberately
- keep cron-heavy domains (`moments`, `diary`, scheduler-owned backup cron) and
  admin cleanup excluded until domain-specific uniqueness and old-emitter
  shutdown proof are recorded

### Memory rebuild runtime cutover prerequisites (not yet satisfied)

`memory_rebuild_runtime` was the first planned Phase C runtime-replacement
domain. The repo now has one coupled narrow memory-runtime cutover bundle, but
any broader sign-off must still point at explicit scope boundaries and
remaining proof requirements:

1. **Rust runtime lane exists in shipped topology.**
   - compose / entrypoint / binary role now expose a dedicated Rust
     memory-rebuild runtime service for the landed narrow memory-runtime slice
   - grounding files: `docker-compose.yml`, `docker-entrypoint.sh`,
     `rust/crates/api-shell/src/main.rs`
2. **Python old-emitter shutdown is explicit for vectors mode.**
   - the Python router no longer creates/enqueues vectors-mode rebuild jobs
   - the Python broker still discovers `memory_rebuild_task`, but only the
     remaining `table_fill` / `all` modes continue to use that consumer path
   - grounding files: `backend/app/routers/memory.py`, `backend/app/taskiq_broker.py`,
     `backend/app/services/memory_rebuild.py`
3. **Rust worker owns vectors-mode terminal runtime semantics.**
   - the migrated lane updates `AsyncJob.status`, `attempts`, progress/result
     payloads, cancellation checks, and discard-cancel cleanup from one Rust
     runtime path
   - grounding files: `rust/crates/api-shell/src/**` plus the shared `AsyncJob` contract fixtures
4. **Remaining proof is now scope-specific rather than existence proof.**
   - queue inspection, old-emitter shutdown evidence, rollback target, and
     reactivation steps must still be recorded if approval is widened beyond the
     current landed slice

#### Exact minimal coupled file set for a real `memory_rebuild_runtime` owner flip

If the repo chooses implementation over blocker-burn-down, the smallest
truthful coupled slice is still:

- `backend/app/routers/memory.py`
- `backend/app/services/memory_rebuild.py`
- `backend/app/taskiq_broker.py`
- `docker-compose.yml`
- `docker-entrypoint.sh`
- `rust/crates/api-shell/src/main.rs`
- Rust runtime implementation files under `rust/crates/api-shell/src/**`

Any attempt that changes only one subset of the files above risks leaving dual
producer / dual consumer ambiguity and therefore must not be described as a
runtime owner flip.

### Linked repo-side evidence for the first reviewed migrated-job candidate

- `docs/backend-rust/memory-writeback-rollback-drill-20260328.md` records one
  live gateway-only rollback drill for the narrow `memory_writeback`
  candidate-write lane
- `docs/backend-rust/route-owner-switch-live-exercise-20260328.md` records the
  live switch-scaffold exercise across the current narrow candidate domains
- `backend/tests/fixtures/rust_parity/async_job_contracts.json` is the frozen
  `AsyncJob` contract corpus for status/result/transition review
- `docs/backend-rust/deploy-split-review.md` records the current narrow
  rollback drill set and keeps the stop line against broad public `/api`
  ownership claims
- `docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md`
  freezes the repo-backed reason broader `memory_rebuild_runtime` scope is still
  excluded from the current review scope

### Old-emitter shutdown proof linkage

- `docs/backend-rust/control-plane-rollback-runbook.md` names **emitter shutdown
  proof** in the minimum evidence bundle for each cutover
- `docs/backend-rust/rollback-drill-plan.md` defines the rollback evidence
  bundle shape and links the generated dry-run bundle scaffold
- `docs/backend-rust/rollback-drill-dry-run-template.md` is the concrete
  rollback bundle scaffold where old-emitter shutdown evidence must be recorded
  for a reviewed cutover

## Approval checklist

- [x] current Python producer/worker/status semantics are mapped by domain
- [x] enqueue durability boundary is explicit
- [x] failure visibility requirements are explicit
- [x] cron uniqueness requirement is explicit
- [x] in-flight rollback rule is explicit
- [x] parity or replay evidence is linked for the first reviewed
  migrated-job candidate domain
- [x] old-emitter shutdown proof linkage is present in the rollback drill bundle
- [x] current exclusions for blocked job domains are explicit
- [ ] approver names and sign-off recorded
