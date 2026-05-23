# Backup-creation cron live duplicate-suppression evidence — 2026-05-23 Rust scheduler lease probe

Status: recorded live duplicate-suppression evidence for Rust backup cron scheduler lease only; not cron ownership handoff
Date: 2026-05-23
Operator: `codex`
Observer: `codex`

## Scope and hard stop line

This artifact records a live `blackbox-rust-drill` Redis probe against the
backup cron scheduler lease key.

It does **not** approve or prove:

- backup cron ownership handoff
- scheduler ownership transfer
- old-emitter shutdown
- no-dual-scheduler production observation
- backup artifact ownership handoff
- storage/artifact ownership handoff
- Phase 5 decommission
- Python retirement

## Live probe environment

- compose project: `blackbox-rust-drill`
- live Redis container: `blackbox-rust-drill-redis-1`
- current Python scheduler container still present: `blackbox-rust-drill-blackbox-scheduler-1`
- probe domain: `backup_cron`
- probe schedule key: `backup:2026-05-23`
- probe run-at epoch ms: `1779506354694`
- probe lock key: `rust:scheduler-lock:backup_cron:backup-2026-05-23:1779506354694`
- first owner claim: `blackbox-rust-scheduler-1`
- second owner claim attempt: `blackbox-rust-drill-blackbox-scheduler-1`

## Observed results

Live Redis duplicate-probe commands returned:

```text
FIRST=OK
SECOND=<nil>
CURRENT=blackbox-rust-scheduler-1
PTTL=29933
```

The same lock key rejected the second owner claim while the first claim stayed
current and retained a positive TTL.

## Verdict

Pass for live scheduler duplicate-suppression observation only.

This recorded field evidence proves:

1. the live Redis lease path suppresses a second owner claim on the same backup
   cron scheduler key
2. the first lease holder remains the current owner while the TTL is active
3. the current Python scheduler container is still present, so no-dual-scheduler
   production observation is still not complete

This recorded field evidence does **not** prove:

- old-emitter shutdown
- no-dual-scheduler production observation
- backup cron ownership handoff
- scheduler ownership transfer
- backup artifact ownership handoff
- storage/artifact ownership handoff
- Phase 5 decommission
- Python retirement
