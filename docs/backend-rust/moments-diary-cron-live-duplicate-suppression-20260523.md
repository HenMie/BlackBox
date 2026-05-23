# Moments/diary cron live duplicate-suppression evidence — 2026-05-23 Rust scheduler lease probe

Status: recorded live duplicate-suppression evidence for Rust moments/diary cron scheduler leases only; not cron ownership handoff
Date: 2026-05-23
Operator: `codex`
Observer: `codex`

## Scope and hard stop line

This artifact records live `blackbox-rust-drill` Redis probes against the
moments and diary cron scheduler lease keys.

It does **not** approve or prove:

- moments cron ownership handoff
- diary cron ownership handoff
- scheduler ownership transfer
- old-emitter shutdown
- no-dual-scheduler production observation
- moments/diary worker shutdown
- auto-post or auto-generation ownership transfer
- Phase 5 decommission
- Python retirement

## Live probe environment

- compose project: `blackbox-rust-drill`
- live Redis container: `blackbox-rust-drill-redis-1`
- current Python scheduler container still present: `blackbox-rust-drill-blackbox-scheduler-1`
- probe owner ids:
  - first claim: `blackbox-rust-scheduler-1`
  - second claim attempt: `blackbox-rust-drill-blackbox-scheduler-1`
- moments probe:
  - schedule key: `moments:2026-05-23T12:30Z`
  - run-at epoch ms: `1779539400000`
  - lock key: `rust:scheduler-lock:moments_cron:moments-2026-05-23-12-30Z:1779539400000`
- diary probe:
  - schedule key: `diary:2026-05-23T15:00Z`
  - run-at epoch ms: `1779548400000`
  - lock key: `rust:scheduler-lock:diary_cron:diary-2026-05-23-15-00Z:1779548400000`

## Observed results

Live Redis duplicate-probe commands returned:

```text
domain=moments_cron
first_set=OK
second_set=<nil>
current_owner=blackbox-rust-scheduler-1
pttl_ms=29933
---
domain=diary_cron
first_set=OK
second_set=<nil>
current_owner=blackbox-rust-scheduler-1
pttl_ms=29938
```

Both lock keys rejected the second owner claim while the first claim stayed
current and retained a positive TTL.

## Verdict

Pass for live scheduler duplicate-suppression observation only.

This recorded field evidence proves:

1. the live Redis lease path suppresses a second owner claim for the same
   moments cron key
2. the live Redis lease path suppresses a second owner claim for the same diary
   cron key
3. the first lease holder remains current owner while the TTL is active
4. the current Python scheduler container is still present, so no-dual-scheduler
   production observation is still not complete

This recorded field evidence does **not** prove:

- old-emitter shutdown
- no-dual-scheduler production observation
- moments cron ownership handoff
- diary cron ownership handoff
- scheduler ownership transfer
- moments/diary worker shutdown
- auto-post or auto-generation ownership transfer
- Python retirement
