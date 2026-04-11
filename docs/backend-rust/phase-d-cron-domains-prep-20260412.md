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
existing repo-backed uniqueness primitive inside the cron family.

### 3. Diary cron remains Python-owned and time-gated, but lacks an explicit cross-instance lease

`backend/app/services/diary.py::diary_cron_task` remains a Python
`@broker.task(schedule=[{"cron": "* * * * *"}])` lane that:

- scans active users and characters every minute
- computes user-local time via `_safe_timezone(...)`
- gates work with `_is_fixed_time_hit(user_now, rule.time)`
- dispatches `generate_diary_for_user_character(...)` from Python runtime code

The current repo evidence shows time-based gating and Python ownership, but it
does **not** show a dedicated cross-instance lease/lock equivalent to the
moments minute lock.

### 4. Backup cron remains Python-owned and is the weakest uniqueness-proof candidate today

`backend/app/services/backup.py::backup_cron_task` remains a Python
`@broker.task` scheduled lane that:

- selects active users
- calls `create_backup(...)`
- performs `cleanup_old_backups_if_enabled(...)`
- returns per-user status/result payloads

The current repo does **not** show an explicit cross-instance lease in this
backup cron path, and `docs/backend-rust/job-semantics-adr-template.md` already
records that backup cron currently has no explicit cross-instance lease in the
excerpted code.

Backup cron therefore remains part of D3 prep, but it is not the first truthful
serial owner-flip candidate until its uniqueness story is strengthened.

## Candidate ordering inside the D3 lane

1. moments cron uniqueness-proof bundle
   - already minute-scheduled
   - already has explicit Redis minute lock owner in Python
   - still needs observation command + rollback behavior before any owner flip
2. diary cron uniqueness-proof bundle
   - minute-scheduled and timezone-gated in Python
   - but still missing an explicit cross-instance lease owner in repo evidence
3. backup cron uniqueness-proof bundle
   - Python-owned scheduled execution
   - no explicit cross-instance lease in current repo evidence
   - stays behind the scheduler/uniqueness hardening boundary
4. full scheduler handoff
   - blocked on ADR-reviewed single-owner semantics
   - not a standalone ready-now Phase D candidate

## Current truthful stop line

If Phase D is reopened for cron domains today, the narrowest truthful
repo-backed statement is:

- Python still owns the scheduler and all three cron runtime lanes
- `moment_cron_task` is the only cron lane with an explicit repo-backed lock
  primitive today
- `diary_cron_task` and `backup_cron_task` still lack equivalent explicit
  cross-instance lease evidence in current repo truth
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
2. diary cron uniqueness bundle
   - after an explicit lease/lock owner is designed or evidenced
3. backup cron uniqueness bundle
   - after explicit duplicate-prevention semantics are added or documented

## Grounding sources

- `backend/app/taskiq_scheduler.py`
- `backend/app/services/moments.py`
- `backend/app/services/diary.py`
- `backend/app/services/backup.py`
- `docs/backend-rust/job-semantics-adr-template.md`
- `docs/backend-rust/route-owner-manifest-v0.md`
- `docs/backend-rust/phase3-prereq-execution-plan.md`
- `.omx/plans/phase-d-job-runtime-replacement-20260411.md`
