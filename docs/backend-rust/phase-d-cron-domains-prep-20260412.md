# Phase D — Cron domains runtime prep

Status: prep truth only (not an owner flip)
Date: 2026-04-12
Parent lane: D3 cron domains prep

## Scope boundary

This note freezes the current repo-backed Phase D runtime-prep truth for the
cron domains only: backup cron, moments auto-post cron, and diary
auto-generation cron.

It is:

- runtime-prep truth only
- exact candidate ordering for the D3 lane
- a blocker-hardening note for what is still Python-owned
- a narrowing artifact for the required cron uniqueness-proof bundle

It is **not**:

- cron runtime ownership handoff
- scheduler ownership handoff
- backup/export/restore runtime handoff
- moments/diary feature migration
- public route cutover
- Phase 5 decommission
- Python retirement

## Current repo-backed runtime topology

### 1. TaskIQ scheduler ownership is still Python-global

The current repo still wires scheduled execution through Python:

- `backend/app/taskiq_scheduler.py` creates `TaskiqScheduler(broker=broker, sources=[LabelScheduleSource(broker)])`
- that scheduler is still attached to the Python `broker`
- no Rust scheduler/runtime surface is the current production cron owner

This means all cron-domain preparation must stay beneath the same Python-owned
scheduler stop line until a reviewed uniqueness-proof bundle exists.

### 2. Moments cron is the most explicit duplicate-aware Python cron lane

`backend/app/services/moments.py::moment_cron_task` remains a Python
`@broker.task(schedule=[{"cron": "* * * * *"}])` lane that:

- scans active users and characters every minute
- evaluates `_should_publish_now(...)`
- uses `_acquire_minute_publish_lock(...)` with Redis `SET ... nx=True` to
  suppress duplicate publication per user/character/minute window
- calls `_publish_tick_moment(...)` only after that minute lock succeeds

This is still Python-owned scheduled execution, but it is also the strongest
existing Python-side uniqueness primitive inside the cron family. The Rust side
also now has `BLACKBOX_RUST_ROLE=moments-diary-cron-scheduler-preview`, which
can build moments cron lease-gated preview plans only when
`PYTHON_MOMENTS_CRON_ENABLED` and `PYTHON_DIARY_CRON_ENABLED` are explicitly
disabled. That preview lane reads candidate user/character pairs and acquires
Rust scheduler leases, but it returns previews without enqueueing workers,
calling LLMs, writing `AIMoment` rows, replacing the Python scheduler, or
transferring runtime ownership.

### 3. Diary cron remains Python-owned and time-gated, with Rust preview prep below handoff

`backend/app/services/diary.py::diary_cron_task` remains a Python
`@broker.task(schedule=[{"cron": "* * * * *"}])` lane that:

- scans active users and characters every minute
- computes user-local time via `_safe_timezone(...)`
- gates work with `_is_fixed_time_hit(user_now, rule.time)`
- dispatches `generate_diary_for_user_character(...)` from Python runtime code

The Python production lane still shows time-based gating and Python ownership.
The Rust `moments-diary-cron-scheduler-preview` role can now build diary cron
lease-gated preview starts with `build_moments_diary_cron_lease_gated_dispatch_plan(...)`,
but this remains preview-only: it does not call `generate_diary_for_user_character(...)`,
does not write `AIDiaryEntry`, does not enqueue a Rust diary worker, and does not
prove production auto-generation ownership.

### 4. Backup cron remains Python-owned, with Rust lease-gated prep below handoff

`backend/app/services/backup.py::backup_cron_task` remains a Python
`@broker.task` scheduled lane that:

- selects active users
- gates Python execution through `PYTHON_BACKUP_CRON_ENABLED`
- can delegate candidate backup-start emission through `create_candidate_backup_start(...)`
  when `candidate_write` is active
- falls back to `create_backup(...)`
- performs `cleanup_old_backups_if_enabled(...)` on the Python fallback path
- returns per-user status/result payloads

The Python `backup_cron_task` path still does **not** show an explicit
cross-instance lease in the decorated Python scheduler lane. However, the Rust
side now has a bounded prep lane:

- `BLACKBOX_RUST_ROLE=backup-cron-scheduler-once`
- `run_backup_cron_scheduler_once(...)`
- `BACKUP_CRON_SCHEDULER_ONCE_STOP_LINE`
- `PYTHON_BACKUP_CRON_ENABLED` must be explicitly disabled
- `RedisSchedulerLeaseStore::new(&config.redis_url)`
- `acquire_or_suppress_duplicate(...)`
- `build_backup_cron_lease_gated_dispatch_plan(...)`

That Rust lane strengthens backup cron uniqueness-prep evidence, but remains
below owner transfer: it does not prove Python TaskIQ scheduler shutdown,
global scheduler ownership transfer, backup storage/artifact ownership handoff,
broad `/api` cutover, or Python retirement.

## Candidate ordering inside the D3 lane

1. moments cron uniqueness-proof bundle
   - already minute-scheduled
   - already has explicit Redis minute lock owner in Python
   - still needs observation command + rollback behavior before any owner flip
2. backup cron uniqueness-proof bundle
   - Python-owned scheduled execution
   - Rust now has a `candidate_write`-only scheduler-once lane with Redis
     scheduler lease acquisition before candidate dispatch
   - still lacks Python scheduler shutdown, no-dual-scheduler proof, and
     owner-flip approval
3. diary cron uniqueness-proof bundle
   - minute-scheduled and timezone-gated in Python
   - Rust now has a candidate preview lease plan, but still lacks production
     auto-generation/runtime ownership evidence
4. full scheduler handoff
   - blocked on ADR-reviewed single-owner semantics
   - not a standalone ready-now Phase D candidate

## Current truthful stop line

If Phase D is reopened for cron domains today, the narrowest truthful
repo-backed statement is:

- Python still owns the scheduler and all three cron runtime lanes
- `moment_cron_task` has an explicit Python Redis minute lock
- `backup-cron-scheduler-once` now has a candidate_write-only Rust scheduler
  lease prep lane, but not Python scheduler shutdown or scheduler owner transfer
- `moments-diary-cron-scheduler-preview` now has candidate_write-only Rust
  scheduler lease prep lanes for both moments and diary, but not worker enqueue,
  LLM generation, `AIMoment`/`AIDiaryEntry` writes, or scheduler/runtime transfer
- `diary_cron_task` still lacks production auto-generation ownership evidence
- the next truthful D3 deliverable is a reviewable uniqueness-proof bundle that
  names the lease/lock owner, observation command, and rollback behavior for a
  single cron domain before any serial owner flip is reviewed
- no current cron-domain artifact proves Rust scheduler ownership, Rust cron
  runtime ownership, or dual-run-safe cutover

## Exact missing primitives before any truthful owner flip

The repo-backed D3 prep gap is not “just move cron registration to Rust”.
Cron-domain owner transfer still needs the following coupled primitives:

1. **Domain-specific uniqueness proof**
   - explicit lease/lock owner for the chosen cron domain
   - evidence that duplicate execution is suppressed across instances
   - proof stronger than “only one scheduler happened to run”

2. **Observation command + operator proof surface**
   - a concrete operator-visible way to observe the active lease/lock state
   - a concrete command/log surface to distinguish owner vs standby behavior

3. **Rollback behavior for scheduled in-flight work**
   - what happens if Rust ownership is reverted after a cron tick is claimed
   - how pending/in-flight scheduled work avoids double publication/generation/backup

4. **Old Python scheduler/emitter shutdown proof**
   - explicit proof that the Python scheduler no longer fires the chosen target domain
   - no dual producer / dual consumer window during cutover

5. **Scheduler boundary decision**
   - whether the first serial owner flip uses a narrow domain-specific bridge or
     waits for a broader scheduler ownership decision
   - that decision must remain consistent with the job semantics ADR

## Narrowest truthful next slice after this prep artifact

The next truthful D3 step is a standalone proof artifact for **one cron
domain's uniqueness bundle**, not a broad scheduler handoff.

Best candidate ordering:

1. moments cron uniqueness bundle
   - strongest current repo-backed lock story (`_acquire_minute_publish_lock`)
2. backup cron uniqueness bundle
   - after the Rust scheduler-once lease prep is wrapped in observation and
     rollback evidence without claiming scheduler handoff
3. diary cron uniqueness bundle
   - after the Rust preview lease prep is wrapped in observation/rollback
     evidence and production generation ownership is separately proven

## Grounding sources

- `backend/app/taskiq_scheduler.py`
- `backend/app/services/moments.py`
- `backend/app/services/diary.py`
- `backend/app/services/backup.py`
- `docs/backend-rust/job-semantics-adr-template.md`
- `docs/backend-rust/route-owner-manifest-v0.md`
- `docs/backend-rust/phase3-prereq-execution-plan.md`
- `.omx/plans/phase-d-job-runtime-replacement-20260411.md`
